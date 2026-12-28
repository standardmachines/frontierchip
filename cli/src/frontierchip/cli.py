from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import httpx

from frontierchip import __version__
from frontierchip.api import DEFAULT_WAIT_SECONDS, ApiError, HostedGradingClient
from frontierchip.artifacts import (
    ArtifactDiscoveryError,
    SubmissionCandidate,
    cleanup_candidates,
    discover_submission_batch,
    find_repo_root,
    hash_file_streaming,
    parse_positive_int,
    set_receipt_aside,
    write_harbor_rewards,
    write_json_atomic,
    write_receipt,
)
from frontierchip.contract import (
    CURRENT_RELEASE,
    RELEASE_API_URLS,
    RUN_ID_RE,
    SUBMISSION_TERMINAL_STATUSES,
    minor_version,
    release_spec,
)
from frontierchip.crypto import (
    PINNED_VERIFYING_KEYS,
    ReceiptVerificationError,
    VerifyingKeyEntry,
    strict_json_loads,
    verify_signed_document,
    verify_submission_receipt,
)
from frontierchip.doctor import format_doctor_report, run_doctor

DEFAULT_POLL_INTERVAL_SEC = 5.0
INFRA_ERROR_NOTE = (
    "An infrastructure error is not a verdict on the layout, and it has no score. If grading had "
    "started, it counts as an attempt at the task, whatever the cause. In a run it also uses one "
    "of the task's three tries and stops the run from being official.\n"
    "Nothing is submitted again by itself. To submit the layout again, add --resubmit. That uses "
    "another try.\n"
    "Public tasks: if you think the fault is ours, send us the submission ID before you certify "
    "the run. We can clear the attempt.\n"
    "Private tasks: an attempt that ends without a score still uses a try. For each private task, "
    "you can ask us once to clear such an attempt, whatever the cause. We don't share the cause. "
    "Ask before you certify the run."
)
UNDER_REVIEW_NOTE = (
    "Under review: Standard Machines is checking a measurement in this result, usually because the "
    "layout measured better than its area or energy reference. This is not a verdict on the "
    "layout, but it counts as an attempt at the task until we clear it. Send us the submission ID, "
    "and submit it again with --resubmit only once we ask you to."
)


def _emit_json(data: Any) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def _checkout_release(args: argparse.Namespace) -> str:
    """Return --release, then the release of the enclosing checkout, then the current one."""
    if args.release is not None:
        return args.release
    root = find_repo_root(Path.cwd())
    marker = root / "pd" / "RELEASE" if root is not None else None
    if marker is not None and marker.is_file():
        release = marker.read_text(encoding="utf-8").strip()
        if minor_version(release) not in RELEASE_API_URLS:
            raise ArtifactDiscoveryError(
                f"{marker} specifies unsupported release {release!r}; "
                "upgrade the frontierchip CLI or pass --release"
            )
        return release
    return CURRENT_RELEASE


def _release_argument(value: str) -> str:
    if minor_version(value) not in RELEASE_API_URLS:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a release that this CLI knows "
            f"({', '.join(f'{minor}.x' for minor in RELEASE_API_URLS)})"
        )
    return value


def _submission_release(candidates: list[SubmissionCandidate], requested: str | None) -> str:
    """Return a release of the one major.minor version that every layout was built for.

    Never guess it. A layout graded under another version gets a score that means nothing,
    because the timing constraints and bounds differ. Patch releases share them.
    """
    recorded = {item.release_version for item in candidates if item.release_version is not None}
    if len({minor_version(release) for release in recorded}) > 1:
        raise ArtifactDiscoveryError(
            f"trials come from releases {', '.join(sorted(recorded))}; submit each separately"
        )
    release = requested or next(iter(sorted(recorded)), None)
    if any(minor_version(built) != minor_version(release) for built in recorded):
        raise ArtifactDiscoveryError(
            f"--release {requested} conflicts with trials built for {', '.join(sorted(recorded))}"
        )
    if release is None or (
        requested is None and any(item.release_version is None for item in candidates)
    ):
        raise ArtifactDiscoveryError(
            "layout does not record its benchmark release; pass --release "
            f"(for example {CURRENT_RELEASE})"
        )
    return release


def _state_file_for_candidate(candidate: SubmissionCandidate) -> Path:
    name = candidate.receipt_path.name
    if (
        name != "receipt.json"
        and name != f"{candidate.task_id}.receipt.json"
        and name.endswith(".receipt.json")
    ):
        stem = name.removesuffix(".receipt.json")
        return candidate.receipt_path.parent / f".{stem}.submission_state.json"
    return candidate.receipt_path.parent / f".{candidate.task_id}.submission_state.json"


def _try_reuse_existing_receipt(
    candidate: SubmissionCandidate,
    expected_sha256: str,
    *,
    verifying_keys: list[VerifyingKeyEntry] | None = None,
    run_id: str | None = None,
    expected_org_id: str | None = None,
    expected_verifier_digest: str | None = None,
    expected_release: str | None = None,
    expected_attempt_id: str | None = None,
) -> dict[str, Any] | None:
    if not verifying_keys:
        return None
    path = candidate.receipt_path
    if path.is_symlink() or not path.is_file():
        return None
    try:
        doc = strict_json_loads(path.read_text(encoding="utf-8"))
        verified = verify_signed_document(
            doc,
            verifying_keys,
            expected_kind="receipt",
            trust_source="cache",
        )
    except (OSError, ValueError, ReceiptVerificationError):
        return None
    payload = verified.payload
    if expected_org_id is not None and payload.get("org_id") != expected_org_id:
        return None
    # Releases can share a verifier image, so the digest alone does not identify the release.
    # A receipt of an earlier patch release stays valid: a layout isn't graded again by itself.
    if expected_release is not None:
        exp_minor = minor_version(expected_release)
        if minor_version(payload.get("release_version")) != exp_minor:
            return None
        bench_rel = payload.get("benchmark_release")
        if bench_rel is not None and minor_version(bench_rel) != exp_minor:
            return None
    if (
        expected_verifier_digest is not None
        and payload.get("verifier_digest") != expected_verifier_digest
    ):
        return None
    if expected_attempt_id is not None and payload.get("attempt_id") != expected_attempt_id:
        return None
    if (
        payload.get("task_id") == candidate.task_id
        and payload.get("artifact_sha256") == expected_sha256
        and payload.get("clock_period_ps") == candidate.clock_period_ps
        and payload.get("run_id") == run_id
    ):
        return {
            "submission_id": payload.get("submission_id"),
            "task_id": payload.get("task_id"),
            "attempt_id": payload.get("attempt_id"),
            "status": "completed",
            "passed": payload.get("passed"),
            "failed_gate": payload.get("failed_gate"),
            "score_ticks": payload.get("score_ticks"),
            "score": payload.get("score"),
            "points": payload.get("points"),
            "metrics": payload.get("metrics"),
            "verifier_digest": payload.get("verifier_digest"),
            "receipt": doc,
            "resumed_from_receipt": True,
        }
    return None


def _try_load_pending_submission_id(
    candidate: SubmissionCandidate,
    expected_sha256: str,
    *,
    run_id: str | None = None,
    expected_attempt_id: str | None = None,
) -> str | None:
    state_path = _state_file_for_candidate(candidate)
    if state_path.is_symlink() or not state_path.is_file():
        return None
    try:
        state = strict_json_loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, ReceiptVerificationError):
        return None
    if not isinstance(state, dict):
        return None
    if expected_attempt_id is not None and state.get("attempt_id") != expected_attempt_id:
        return None
    if (
        state.get("task_id") == candidate.task_id
        and state.get("artifact_sha256") == expected_sha256
        and state.get("clock_period_ps") == candidate.clock_period_ps
        and state.get("run_id") == run_id
        and isinstance(state.get("submission_id"), str)
    ):
        return state["submission_id"]
    return None


def _verified_submission_view(
    submission: dict[str, Any],
    verifying_keys: list[VerifyingKeyEntry],
    *,
    pinned: bool,
    allow_sealed_private: bool = False,
    expected_task_id: str | None = None,
    expected_attempt_id: str | None = None,
    expected_artifact_sha256: str | None = None,
    expected_clock_period_ps: int | None = None,
    expected_run_id: str | None = None,
    expected_release: str | None = None,
) -> dict[str, Any]:
    if submission.get("status") != "completed":
        if submission.get("receipt") is not None:
            raise ReceiptVerificationError(
                f"non-completed submission ({submission.get('status')!r}) "
                "unexpectedly carried a receipt"
            )
        return submission
    if (
        allow_sealed_private
        and submission.get("receipt") is None
        and submission.get("score") is None
        and submission.get("score_ticks") is None
        and submission.get("points") is None
        and submission.get("metrics") is None
    ):
        return submission
    if not verifying_keys:
        raise ReceiptVerificationError(
            "cannot verify server receipt: no verifying keys available from pinned keys or /v1/meta"
        )
    verified = verify_submission_receipt(
        submission,
        verifying_keys,
        expected_task_id=expected_task_id,
        expected_attempt_id=expected_attempt_id,
        expected_artifact_sha256=expected_artifact_sha256,
        expected_clock_period_ps=expected_clock_period_ps,
        expected_run_id=expected_run_id,
        expected_release=expected_release,
        trust_source="pinned" if pinned else "server-meta",
        pinned=pinned,
    )
    payload = verified.payload
    bound = dict(submission)
    for key in (
        "passed",
        "failed_gate",
        "score_ticks",
        "score",
        "points",
        "metrics",
        "verifier_digest",
    ):
        bound[key] = payload[key]
    return bound


def _is_infra_error(submission: dict[str, Any]) -> bool:
    return submission.get("status") == "failed" or submission.get("failed_gate") == "infra_error"


def _is_under_review(submission: dict[str, Any]) -> bool:
    """Whether the grader holds this result because it measured better than a reference."""
    return submission.get("status") == "failed" and submission.get("under_review") is True


def _submit_one(
    client: HostedGradingClient,
    candidate: SubmissionCandidate,
    *,
    run_id: str | None,
    verifying_keys: list[VerifyingKeyEntry],
    keys_pinned: bool,
    expected_org_id: str | None,
    expected_verifier_digest: str | None,
    expected_release: str,
    poll_interval_sec: float,
    timeout_sec: float,
    wait: bool,
    force: bool,
    harbor_reward_dir: Path | None,
    allow_sealed_private: bool = False,
    resubmit: bool = False,
) -> dict[str, Any]:
    try:
        digest = hash_file_streaming(candidate.artifact_path)
        if candidate.expected_bytes is not None and digest.size_bytes != candidate.expected_bytes:
            raise ArtifactDiscoveryError(
                f"{candidate.task_id}: byte size {digest.size_bytes} "
                f"!= manifest {candidate.expected_bytes}"
            )
        if (
            candidate.expected_sha256 is not None
            and digest.sha256_prefixed != candidate.expected_sha256
        ):
            raise ArtifactDiscoveryError(
                f"{candidate.task_id}: sha256 {digest.sha256_prefixed} "
                f"!= manifest {candidate.expected_sha256}"
            )

        effective_reward_dir = (
            harbor_reward_dir if harbor_reward_dir is not None else candidate.harbor_verifier_dir
        )
        spec = release_spec(expected_release)
        is_multi_attempt = spec is not None and spec.attempts_per_task > 1
        if is_multi_attempt and (
            not isinstance(candidate.attempt_id, str) or not candidate.attempt_id.strip()
        ):
            raise ArtifactDiscoveryError(
                f"{candidate.task_id}: release {expected_release} (k={spec.attempts_per_task}) "
                "requires a non-empty attempt_id (submit a Harbor trial directory or set "
                "FC_ATTEMPT_ID)"
            )
        bind_attempt_id = candidate.attempt_id if is_multi_attempt else None

        if not force:
            reused = _try_reuse_existing_receipt(
                candidate,
                digest.sha256_prefixed,
                verifying_keys=verifying_keys,
                run_id=run_id,
                expected_org_id=expected_org_id,
                expected_verifier_digest=expected_verifier_digest,
                expected_release=expected_release,
                expected_attempt_id=bind_attempt_id,
            )
            if reused is not None:
                if effective_reward_dir is not None:
                    write_harbor_rewards(effective_reward_dir, reused)
                return reused

        state_path = _state_file_for_candidate(candidate)
        submission: dict[str, Any] | None = None
        if not force:
            existing_sub_id = _try_load_pending_submission_id(
                candidate,
                digest.sha256_prefixed,
                run_id=run_id,
                expected_attempt_id=bind_attempt_id,
            )
            if existing_sub_id:
                try:
                    existing = client.get_submission(existing_sub_id)
                    # A failure is reported again, and never replaced by itself: that uses a try.
                    if existing.get("status") in ("queued", "running", "completed") or (
                        existing.get("status") == "failed" and not resubmit
                    ):
                        submission = existing
                except ApiError as exc:
                    # Only a missing submission may be replaced. After any other error, a new
                    # upload could repeat a grade that is running, finished or held.
                    if exc.status_code != 404:
                        raise ApiError(
                            f"cannot check the earlier submission {existing_sub_id}, so "
                            f"nothing was uploaded: {exc}",
                            status_code=exc.status_code,
                            code=exc.code,
                            retry_after_seconds=exc.retry_after_seconds,
                        ) from exc

        if submission is None:
            init_resp = client.init_submission(
                task_id=candidate.task_id,
                artifact_sha256=digest.sha256_prefixed,
                artifact_bytes=digest.size_bytes,
                clock_period_ps=candidate.clock_period_ps,
                run_id=run_id,
                attempt_id=candidate.attempt_id,
                model_label=candidate.model_label,
                built_for=candidate.release_version or expected_release,
            )
            submission_id = str(init_resp["submission_id"])
            write_json_atomic(
                state_path,
                {
                    "task_id": candidate.task_id,
                    "attempt_id": candidate.attempt_id,
                    "submission_id": submission_id,
                    "run_id": run_id,
                    "artifact_sha256": digest.sha256_prefixed,
                    "clock_period_ps": candidate.clock_period_ps,
                },
            )
            upload_spec = init_resp["upload"]
            client.upload_artifact(upload_spec, candidate.artifact_path, digest)
            try:
                submission = client.finalize_submission(submission_id)
            except ApiError:
                try:
                    reconciled = client.get_submission(submission_id)
                except ApiError:
                    reconciled = None
                if reconciled is not None and reconciled.get("status") in (
                    "queued",
                    "running",
                    "completed",
                ):
                    submission = reconciled
                else:
                    raise

        if wait and submission.get("status") not in SUBMISSION_TERMINAL_STATUSES:
            submission = client.poll_submission(
                str(submission["submission_id"]),
                poll_interval_sec=poll_interval_sec,
                timeout_sec=timeout_sec,
            )

        assert submission is not None
        submission = _verified_submission_view(
            submission,
            verifying_keys,
            pinned=keys_pinned,
            allow_sealed_private=allow_sealed_private,
            expected_task_id=candidate.task_id,
            expected_attempt_id=bind_attempt_id,
            expected_artifact_sha256=digest.sha256_prefixed,
            expected_clock_period_ps=candidate.clock_period_ps,
            expected_run_id=run_id,
            expected_release=expected_release,
        )

        receipt = submission.get("receipt")
        if submission.get("status") == "completed" and isinstance(receipt, dict):
            write_receipt(candidate.receipt_path, receipt)
            state_path.unlink(missing_ok=True)
        elif submission.get("status") in SUBMISSION_TERMINAL_STATUSES:
            set_receipt_aside(candidate.receipt_path)
        if submission.get("status") == "completed" and not isinstance(receipt, dict):
            write_json_atomic(
                state_path,
                {
                    "task_id": candidate.task_id,
                    "attempt_id": candidate.attempt_id,
                    "submission_id": str(submission["submission_id"]),
                    "run_id": run_id,
                    "artifact_sha256": digest.sha256_prefixed,
                    "clock_period_ps": candidate.clock_period_ps,
                    "status": "completed",
                    "sealed_private": True,
                },
            )

        if (
            effective_reward_dir is not None
            and submission.get("status") in SUBMISSION_TERMINAL_STATUSES
        ):
            write_harbor_rewards(effective_reward_dir, submission)

        return submission
    finally:
        if candidate.temp_artifact:
            candidate.artifact_path.unlink(missing_ok=True)


def _resolve_server_trust_context(
    client: HostedGradingClient,
    *,
    expected_release: str | None = None,
) -> tuple[list[VerifyingKeyEntry], bool, str | None, str | None]:
    if not PINNED_VERIFYING_KEYS:
        raise ReceiptVerificationError("no pinned verifying keys configured")
    keys = list(PINNED_VERIFYING_KEYS)

    verifier_digest: str | None = None
    org_id: str | None = None
    try:
        meta = client.meta()
        served = meta.get("benchmark_release")
        if (
            expected_release is not None
            and isinstance(served, str)
            and minor_version(served) != minor_version(expected_release)
        ):
            raise ReceiptVerificationError(
                f"{client.base_url} grades release {served}, but the layouts were built "
                f"for {expected_release}"
            )
        if isinstance(meta.get("certified_verifier_digest"), str):
            verifier_digest = meta["certified_verifier_digest"]
    except ApiError:
        pass

    try:
        who = client.whoami()
        if isinstance(who.get("org_id"), str):
            org_id = who["org_id"]
        if verifier_digest is None and isinstance(who.get("certified_verifier_digest"), str):
            verifier_digest = who["certified_verifier_digest"]
    except ApiError:
        pass
    return keys, True, org_id, verifier_digest


def _cmd_run(
    args: argparse.Namespace,
    *,
    transport: httpx.BaseTransport | None = None,
) -> int:
    release = _checkout_release(args)
    spec = release_spec(release)
    default_attempts = spec.attempts_per_task if spec is not None else 1
    with HostedGradingClient(
        base_url=args.api_url,
        release=release,
        api_key=args.api_key,
        transport=transport,
    ) as client:
        if args.run_command == "create":
            requested_attempts = getattr(args, "attempts_per_task", None)
            attempts = requested_attempts if requested_attempts is not None else default_attempts
            run_doc = client.create_run(
                model_label=args.model_label,
                split="public",
                single_attempt_policy=(attempts == 1),
                attempts_per_task=(
                    attempts if (attempts != 1 or requested_attempts is not None) else None
                ),
            )
            if args.json:
                _emit_json(run_doc)
            else:
                print(f"Run ID:      {run_doc['run_id']}")
                print(f"Grader:      {client.base_url}")
                print(f"Model:       {run_doc['model_label']}")
                print(
                    f"Split:       {run_doc['split']} "
                    f"(expected {run_doc['expected_task_count']} tasks)"
                )
                policy = f"single_attempt={run_doc['single_attempt_policy']}"
                if run_doc.get("attempts_per_task") is not None:
                    policy += f", attempts_per_task={run_doc['attempts_per_task']}"
                print(f"Policy:      {policy}")
            return 0

        if args.run_command == "show":
            data = client.get_run(args.run_id.strip())
            if args.json:
                _emit_json(data)
            else:
                _print_run_status(data)
            return 0

        if args.run_command == "certify":
            requested_run_id = args.run_id.strip()
            # Older runs remain certifiable even after the API moves to a newer release,
            # so do not reject /v1/meta for serving a newer benchmark_release here.
            verifying_keys, keys_pinned, _org, _dig = _resolve_server_trust_context(client)
            cert = client.issue_run_certificate(requested_run_id)
            verified = verify_signed_document(
                cert,
                verifying_keys,
                expected_kind="run_certificate",
                trust_source="pinned",
                pinned=keys_pinned,
            )
            cp = verified.payload
            if cp.get("run_id") != requested_run_id:
                raise ReceiptVerificationError(
                    f"Run Certificate run_id {cp.get('run_id')!r} disagrees with "
                    f"requested run {requested_run_id!r}"
                )
            if args.release is not None and minor_version(
                cp.get("release_version")
            ) != minor_version(args.release):
                raise ReceiptVerificationError(
                    f"Run Certificate release {cp.get('release_version')!r} disagrees with "
                    f"--release {args.release!r}"
                )
            if args.out:
                write_json_atomic(Path(args.out), cert)
            if args.json:
                _emit_json(cert)
            else:
                print(f"Certificate: {cp['certificate_id']} ({cp['certification_class']})")
                print(f"Run ID:      {cp['run_id']}")
                print(f"Public:      {cp['public_30_mean_points']:.2f} pts")
            return 0

    return 2


def _cmd_submit(
    args: argparse.Namespace,
    *,
    transport: httpx.BaseTransport | None = None,
    upload_transport: httpx.BaseTransport | None = None,
) -> int:
    clock_ps = (
        parse_positive_int(args.clock_period_ps, "--clock-period-ps")
        if args.clock_period_ps is not None
        else None
    )
    target = Path(args.path)
    out_dir = Path(args.out_dir) if args.out_dir else None

    batch = discover_submission_batch(
        target,
        task_id=args.task,
        clock_period_ps=clock_ps,
        out_dir=out_dir,
        release=args.release,
    )
    candidates = batch.candidates
    skipped = [
        {
            "task_id": item.task_id,
            "trial_dir": str(item.trial_dir),
            "reason": item.reason,
            "score": item.score,
            "detail": item.detail,
        }
        for item in batch.skipped
    ]
    errors: list[dict[str, str]] = [
        {
            "task_id": item.task_id,
            "trial_dir": str(item.trial_dir),
            "error": item.error,
        }
        for item in batch.errors
    ]

    run_id = args.run_id
    results: list[dict[str, Any]] = []

    try:
        if args.concurrency < 1:
            raise ArtifactDiscoveryError("--concurrency must be >= 1")

        if candidates:
            release = _submission_release(candidates, args.release)
            with HostedGradingClient(
                base_url=args.api_url,
                release=release,
                api_key=args.api_key,
                transport=transport,
                upload_transport=upload_transport,
            ) as client:
                verifying_keys, keys_pinned, expected_org_id, expected_verifier_digest = (
                    _resolve_server_trust_context(client, expected_release=release)
                )

                max_workers = min(args.concurrency, len(candidates))

                if max_workers == 1:
                    for candidate in candidates:
                        try:
                            results.append(
                                _submit_one(
                                    client,
                                    candidate,
                                    run_id=run_id,
                                    verifying_keys=verifying_keys,
                                    keys_pinned=keys_pinned,
                                    expected_org_id=expected_org_id,
                                    expected_verifier_digest=expected_verifier_digest,
                                    expected_release=release,
                                    poll_interval_sec=DEFAULT_POLL_INTERVAL_SEC,
                                    timeout_sec=args.timeout,
                                    wait=not args.no_wait,
                                    force=False,
                                    harbor_reward_dir=None,
                                    allow_sealed_private=False,
                                    resubmit=args.resubmit,
                                )
                            )
                        except (
                            ApiError,
                            ArtifactDiscoveryError,
                            ReceiptVerificationError,
                            OSError,
                        ) as exc:
                            err_item: dict[str, str] = {
                                "task_id": candidate.task_id,
                                "error": str(exc),
                            }
                            if candidate.attempt_id is not None:
                                err_item["attempt_id"] = candidate.attempt_id
                            errors.append(err_item)
                else:
                    with ThreadPoolExecutor(max_workers=max_workers) as pool:
                        future_map = {
                            pool.submit(
                                _submit_one,
                                client,
                                candidate,
                                run_id=run_id,
                                verifying_keys=verifying_keys,
                                keys_pinned=keys_pinned,
                                expected_org_id=expected_org_id,
                                expected_verifier_digest=expected_verifier_digest,
                                expected_release=release,
                                poll_interval_sec=DEFAULT_POLL_INTERVAL_SEC,
                                timeout_sec=args.timeout,
                                wait=not args.no_wait,
                                force=False,
                                harbor_reward_dir=None,
                                allow_sealed_private=False,
                                resubmit=args.resubmit,
                            ): candidate
                            for candidate in candidates
                        }
                        for future in as_completed(future_map):
                            candidate = future_map[future]
                            try:
                                results.append(future.result())
                            except (
                                ApiError,
                                ArtifactDiscoveryError,
                                ReceiptVerificationError,
                                OSError,
                            ) as exc:
                                err_item = {"task_id": candidate.task_id, "error": str(exc)}
                                if candidate.attempt_id is not None:
                                    err_item["attempt_id"] = candidate.attempt_id
                                errors.append(err_item)
    finally:
        cleanup_candidates(candidates)

    results.sort(
        key=lambda r: (
            str(r.get("task_id", "")),
            str(r.get("attempt_id") or r.get("submission_id") or ""),
        )
    )
    skipped.sort(key=lambda s: str(s["task_id"]))
    errors.sort(key=lambda e: e["task_id"])

    output = {
        "run_id": run_id,
        "submitted_count": len(results),
        "skipped_count": len(skipped),
        "error_count": len(errors),
        "submissions": results,
        "skipped": skipped,
        "errors": errors,
    }
    if args.json:
        _emit_json(output)
    else:
        if run_id:
            print(f"Run ID: {run_id}")
        for sub in results:
            status = sub.get("status")
            score = sub.get("score")
            gate = sub.get("failed_gate")
            passed = sub.get("passed")
            score_str = f"{float(score) * 100.0:.2f} pts ({score})" if score is not None else "n/a"
            if passed:
                verdict = "PASS"
            elif _is_under_review(sub):
                verdict = "UNDER REVIEW"
            elif status in SUBMISSION_TERMINAL_STATUSES:
                verdict = f"FAIL ({gate})"
            else:
                verdict = str(status)
            resumed = ""
            if sub.get("resumed_from_receipt"):
                resumed = f" [cached, graded with {sub['receipt']['payload']['release_version']}]"
            tid = sub.get("task_id")
            sid = sub.get("submission_id")
            att = sub.get("attempt_id") or (
                sub["receipt"]["payload"].get("attempt_id")
                if isinstance(sub.get("receipt"), dict)
                else None
            )
            att_str = f" | attempt={att}" if att and len(results) > 1 else ""
            print(f"  {tid}: {verdict} | score={score_str} | id={sid}{att_str}{resumed}")
        if any(_is_under_review(sub) for sub in results):
            print(UNDER_REVIEW_NOTE)
        if any(_is_infra_error(sub) and not _is_under_review(sub) for sub in results):
            print(INFRA_ERROR_NOTE)
        for item in skipped:
            print(f"  {item['task_id']}: SKIP (NO_SUBMISSION, score=0.0) | {item['detail']}")
        for err in errors:
            att_tag = f" ({err['attempt_id']})" if err.get("attempt_id") else ""
            print(f"  {err['task_id']}{att_tag}: ERROR {err['error']}", file=sys.stderr)
    has_infra_failure = any(_is_infra_error(sub) for sub in results)
    return 1 if (errors or has_infra_failure) else 0


def _print_run_status(data: dict[str, Any]) -> None:
    print(f"Run ID:      {data.get('run_id')}")
    print(f"Model:       {data.get('model_label')}")
    print(f"Split:       {data.get('split')} (expected {data.get('expected_task_count')} tasks)")
    print(f"Status:      {data.get('status')}")
    done = data.get("completed_count")
    k = int(data.get("attempts_per_task") or 1)
    exp_attempts = data.get("expected_attempt_count")
    if k > 1 and isinstance(exp_attempts, int) and exp_attempts > 0:
        passed = data.get("passed_count")
        print(f"Progress:    {done}/{exp_attempts} attempts completed, {passed} passed")
    else:
        exp = data.get("expected_task_count")
        print(f"Progress:    {done}/{exp} completed, {data.get('passed_count')} passed")
    if isinstance(data.get("certificate"), dict):
        cp = data["certificate"]["payload"]
        print(
            f"Certificate: {cp.get('certificate_id')} ({cp.get('certification_class')}) "
            f"public={cp.get('public_30_mean_points')} pts"
        )


def _cmd_status(
    args: argparse.Namespace,
    *,
    transport: httpx.BaseTransport | None = None,
) -> int:
    target_id = args.id.strip()
    kind = "run" if target_id.startswith("run_") or RUN_ID_RE.match(target_id) else "submission"
    with HostedGradingClient(
        base_url=args.api_url,
        release=_checkout_release(args),
        api_key=args.api_key,
        transport=transport,
    ) as client:
        data = client.get_run(target_id) if kind == "run" else client.get_submission(target_id)
    if args.json:
        _emit_json(data)
        return 0
    if kind == "run":
        _print_run_status(data)
        return 0
    print(f"Submission:  {data.get('submission_id')}")
    print(f"Task:        {data.get('task_id')}")
    print(f"Status:      {data.get('status')}")
    print(f"Passed:      {data.get('passed')}")
    if data.get("failed_gate"):
        print(f"Failed gate: {data.get('failed_gate')}")
    if _is_infra_error(data):
        print(UNDER_REVIEW_NOTE if _is_under_review(data) else INFRA_ERROR_NOTE)
    if data.get("score") is not None:
        print(f"Score:       {float(data['score']) * 100.0:.2f} pts (reward={data['score']})")
    if isinstance(data.get("metrics"), dict):
        m = data["metrics"]
        print(
            f"Metrics:     die_area_um2={m.get('die_area_um2')} | "
            f"fmax_mhz={m.get('fmax_mhz')} | power_mw={m.get('power_mw')}"
        )
    print(f"Verifier:    {data.get('verifier_digest')}")
    return 0


def _cmd_doctor(
    args: argparse.Namespace,
    *,
    transport: httpx.BaseTransport | None = None,
) -> int:
    report = run_doctor(
        task_id=args.task,
        api_url=args.api_url,
        release=_checkout_release(args),
        api_key=args.api_key,
        transport=transport,
    )
    if args.json:
        _emit_json(report)
    else:
        print(format_doctor_report(report))
    return 0 if report["ok"] else 1


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--api-key", default=None, help="API key (env: FC_API_KEY)")
    parser.add_argument("--api-url", default=None, help="API URL (env: FC_API_URL)")
    parser.add_argument(
        "--release",
        type=_release_argument,
        default=None,
        help="Benchmark release (default: the trial's release, then the checkout's)",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="frontierchip",
        description="FrontierChip API.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_submit = sub.add_parser(
        "submit",
        help="Submit a Harbor Episode for grading",
        description="Submit a Harbor Episode for grading.",
    )
    p_submit.add_argument("path", help="Harbor trial directory")
    p_submit.add_argument("--run-id", default=None, help="Attach to an evaluation run")
    p_submit.add_argument("--task", default=None, help="Task ID (single-file mode)")
    p_submit.add_argument(
        "--clock-period-ps", default=None, help="Clock period in ps (single-file mode)"
    )
    p_submit.add_argument(
        "--concurrency", type=int, default=4, help="Concurrent uploads (default: 4)"
    )
    p_submit.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_WAIT_SECONDS,
        help="How long to wait for the result, in seconds. Grading continues after the wait ends.",
    )
    p_submit.add_argument("--out-dir", default=None, help="Directory for saved receipts")
    p_submit.add_argument(
        "--no-wait", action="store_true", help="Return without waiting for results"
    )
    p_submit.add_argument(
        "--resubmit",
        action="store_true",
        help="Submit layouts again whose last submission ended without a score. This uses a try",
    )
    _add_common_args(p_submit)

    p_status = sub.add_parser(
        "status",
        help="Check status of a submission",
        description="Check status of a submission.",
    )
    p_status.add_argument("id", help="Submission ID")
    _add_common_args(p_status)

    p_run = sub.add_parser(
        "run",
        help="Manage evaluation runs",
        description="Manage evaluation runs.",
    )
    run_sub = p_run.add_subparsers(dest="run_command", required=True)

    p_run_create = run_sub.add_parser("create", help="Create a run", description="Create a run.")
    p_run_create.add_argument("--model-label", required=True, help="Model identifier")
    p_run_create.add_argument(
        "--attempts-per-task",
        type=int,
        default=None,
        help="Scored attempts per task (default: release contract, e.g. 1 for v1.2, 2 for v1.5)",
    )
    _add_common_args(p_run_create)

    p_run_show = run_sub.add_parser("show", help="Show run status", description="Show run status.")
    p_run_show.add_argument("run_id", help="Run ID")
    _add_common_args(p_run_show)

    p_run_cert = run_sub.add_parser(
        "certify",
        help="Issue a signed Run Certificate",
        description="Issue a signed Run Certificate.",
    )
    p_run_cert.add_argument("run_id", help="Run ID")
    p_run_cert.add_argument("--out", default=None, help="Certificate output path")
    _add_common_args(p_run_cert)

    p_doctor = sub.add_parser(
        "doctor",
        help="Check local setup and API connectivity",
        description="Check local setup and API connectivity.",
    )
    p_doctor.add_argument("--task", default=None, help="Task ID to check materialized blobs")
    _add_common_args(p_doctor)

    return parser


def main(
    argv: list[str] | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
    upload_transport: httpx.BaseTransport | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "submit":
            return _cmd_submit(args, transport=transport, upload_transport=upload_transport)
        if args.command == "status":
            return _cmd_status(args, transport=transport)
        if args.command == "run":
            return _cmd_run(args, transport=transport)
        if args.command == "doctor":
            return _cmd_doctor(args, transport=transport)
        parser.error(f"unknown command: {args.command}")
    except (ApiError, ArtifactDiscoveryError, ReceiptVerificationError) as exc:
        if getattr(args, "json", False):
            err_payload: dict[str, Any] = {"ok": False, "error": str(exc)}
            if isinstance(exc, ApiError):
                err_payload["code"] = exc.code
                err_payload["status_code"] = exc.status_code
            _emit_json(err_payload)
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
