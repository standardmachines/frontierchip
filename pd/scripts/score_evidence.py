"""Validate Harbor trial evidence against the routed verifier and release catalog."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Any
from uuid import UUID

Record = dict[str, Any]
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
FAILED_GATES = ("geometry", "equivalence", "physical", "operating_point", "workload")
OBJECTIVES = ("fmax", "power", "area", "edap")
PRUNED_DIRS = frozenset({"agent", "user-agent", "artifacts", "verifier"})


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def record(value: Any, label: str) -> Record:
    require(isinstance(value, dict), f"expected {label} object")
    return value


def identifier(value: Any, label: str) -> str:
    require(isinstance(value, str) and bool(value.strip()), f"invalid {label}")
    return value


def digest(value: Any) -> str:
    require(isinstance(value, str) and DIGEST.fullmatch(value) is not None, "invalid SHA-256 digest")
    return value


def attempt_id(value: Any) -> str:
    try:
        require(str(UUID(identifier(value, "attempt_id"))) == value, "invalid attempt UUID")
    except ValueError:
        raise ValueError("invalid attempt UUID") from None
    return value


def sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _object(pairs: list[tuple[str, Any]]) -> Record:
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def _number(token: str) -> Decimal:
    value = Decimal(token)
    # The verifier only serializes finite Python floats. Bound exponents before
    # conversion to exact rational numbers.
    require(value.is_finite() and -324 <= value.adjusted() <= 308, "invalid JSON number")
    return value


def decode(data: bytes) -> Any:
    try:
        return json.loads(
            data.decode(), parse_float=_number, parse_constant=_number, object_pairs_hook=_object
        )
    except (ValueError, InvalidOperation, RecursionError) as error:
        raise ValueError("invalid JSON") from error


def _check_not_symlink(path: Path, label: str) -> None:
    try:
        st = path.lstat()
    except FileNotFoundError:
        return
    require(not stat.S_ISLNK(st.st_mode), f"symlink not allowed: {label}")


def _require_regular_file(path: Path, label: str) -> Path:
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise ValueError(f"missing {label}") from None
    require(not stat.S_ISLNK(st.st_mode), f"symlink not allowed: {label}")
    require(stat.S_ISREG(st.st_mode), f"expected regular file: {label}")
    return path


def _require_real_dir(path: Path, label: str) -> Path:
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise ValueError(f"missing {label}") from None
    require(not stat.S_ISLNK(st.st_mode), f"symlink not allowed: {label}")
    require(stat.S_ISDIR(st.st_mode), f"expected directory: {label}")
    return path


def read_record(path: Path, label: str | None = None) -> Record:
    name = label or path.name
    _require_regular_file(path, name)
    try:
        return record(decode(path.read_bytes()), name)
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {name}") from error


def _fraction(value: Any) -> Fraction:
    require(type(value) in (int, float, Decimal), "expected numeric value")
    number = _number(str(value))
    return Fraction(number)


def _positive(value: Any) -> Fraction:
    number = _fraction(value)
    require(number > 0, "expected positive metric or bound")
    return number


def reward_ticks(value: Any) -> int:
    ticks = _fraction(value) * 1000
    require(0 <= ticks <= 1000 and ticks.denominator == 1, "invalid reward thousandths")
    return int(ticks)


def metric_ticks(objective: str, bounds: Record, metrics: Record) -> int:
    """Floor the single capped ratio, taking the EDAP root before flooring."""
    require(objective in OBJECTIVES, "unsupported objective")
    ratio = Fraction(1)
    if objective in ("area", "edap"):
        ratio *= _positive(bounds.get("a0")) / _positive(metrics.get("footprint_um2"))
    if objective in ("power", "edap"):
        ratio *= _positive(bounds.get("e0")) / _positive(metrics.get("energy_per_work_pj"))
    if objective in ("fmax", "edap"):
        ratio *= _positive(metrics.get("frequency_mhz")) / _positive(bounds.get("fmax0"))
    if objective != "edap":
        return min(1000, int(ratio * 1000))
    # Compare cubes exactly, including points on a tick boundary.
    low, high = 0, 1001
    limit = int(ratio * 1000**3)
    while high - low > 1:
        mid = (low + high) // 2
        if mid**3 <= limit:
            low = mid
        else:
            high = mid
    return low


@dataclass
class TaskResult:
    trial_dir: str
    task_id: str | None = None
    block_id: str | None = None
    objective: str | None = None
    pdk: str | None = None
    attempt_id: str | None = None
    submission_digest: str | None = None
    package_id: str | None = None
    status: str = "invalid"
    ticks: int | None = None
    failed_gate: str | None = None
    error: str | None = None

    @property
    def score(self) -> float | None:
        return self.ticks / 10 if self.ticks is not None else None


def discover_trial_dirs(roots: list[Path]) -> list[Path]:
    """Resolve root aliases and prune candidate/verifier subtrees unconditionally."""
    found: set[Path] = set()

    def fail(error: OSError) -> None:
        raise error

    for root in sorted({path.resolve() for path in roots}):
        require(root.is_dir(), f"expected a trial or job directory: {root}")
        for dirname, dirs, files in os.walk(root, onerror=fail):
            path = Path(dirname)
            has_verifier = "verifier" in dirs or "verifier" in files
            # Unconditionally prune candidate-controlled, artifact, verifier,
            # and symlinked subtrees in every branch (even when verifier/ is absent).
            dirs[:] = [
                d for d in dirs if d not in PRUNED_DIRS and not (path / d).is_symlink()
            ]
            if has_verifier:
                found.add(path)
                dirs.clear()
            elif "result.json" in files or "config.json" in files:
                # Harbor jobs also have a result.json. Only trial records carry
                # a task identity or verifier result.
                for filename in ("result.json", "config.json"):
                    if filename not in files:
                        continue
                    try:
                        data = read_record(path / filename)
                    except ValueError:
                        found.add(path)
                        dirs.clear()
                        break
                    if data.keys() & {"task", "task_name", "task_id", "verifier_result", "trial_name"}:
                        found.add(path)
                        dirs.clear()
                        break
    return sorted(found)


def _task_name(raw: Any) -> str:
    if isinstance(raw, dict):
        require((raw.get("path") is None) != (raw.get("name") is None), "ambiguous task config")
        if raw.get("path") is not None:
            raw = Path(identifier(raw["path"], "task path")).name
        else:
            require(raw.get("org", "standardmachines") == "standardmachines", "invalid task org")
            raw = raw.get("name")
    return identifier(raw, "task name").removeprefix("standardmachines/")


def _identify(result: TaskResult, tasks: Record, blocks: Record, docs: list[Record]) -> None:
    names = {
        _task_name(doc[key]) for doc in docs for key in ("task_name", "task_id", "task") if key in doc
    }
    folder = Path(result.trial_dir).name
    for task in tasks:
        if folder == task or folder.startswith(task + "_"):
            names.add(task)
    require(len(names) <= 1, "conflicting task identities")
    require(bool(names), "unresolved task identity")
    result.task_id = names.pop()
    require(result.task_id in tasks, "unknown task")
    task = tasks[result.task_id]
    result.block_id = task["block_id"]
    result.objective = task["objective"]
    result.pdk = blocks[result.block_id]["pdk"]
    result.package_id = task.get("package_id")


def _gate(gate: Any, name: str, stage: str, passed: bool, reason: str | None = None) -> None:
    doc = record(gate, "gate")
    require(
        doc.get("name") == name
        and doc.get("passed") is passed
        and doc.get("reason") == reason
        and doc.get("stage") == stage,
        "conflicting gate",
    )


def _verdict(doc: Record, ticks: int) -> tuple[str, str | None]:
    gates = doc.get("gates")
    require(isinstance(gates, list) and len(gates) in (1, 2), "invalid gates")
    classification = doc.get("classification")
    outcome = doc.get("terminal_outcome")
    if classification == "scored":
        require(
            outcome == "accepted" and len(gates) == 2 and "failed_gate" not in doc,
            "invalid scored verdict",
        )
        _gate(gates[0], "handoff", "handoff", True)
        _gate(gates[1], "physical_signoff", "physical_judge", True)
        return "passed", None

    require(ticks == 0, "nonzero reward for failed candidate")
    if classification == "budget_exhausted_candidate":
        require(
            outcome == "budget_exhausted" and len(gates) == 1 and "failed_gate" not in doc,
            "invalid candidate budget verdict",
        )
        _gate(gates[0], "handoff", "handoff", True)
        budget = record(doc.get("budget_exhaustion"), "budget_exhaustion")
        require(
            budget.get("code") == "memory_limit_exceeded"
            and budget.get("phase") == "physical-judge"
            and budget.get("stage") == "physical",
            "invalid candidate budget evidence",
        )
        return "rejected", budget["code"]

    require(classification == outcome == "candidate_rejected", "invalid rejection verdict")
    if len(gates) == 1:
        reason = record(doc.get("submission_rejection"), "submission_rejection").get("code")
        require(
            reason in ("handoff_no_submission", "handoff_checkpoint_invalid", "handoff_missing_entry")
            and "failed_gate" not in doc
            and "submission_digest" not in doc,
            "invalid handoff rejection",
        )
        _gate(gates[0], "handoff", "handoff", False, reason)
    else:
        reason = doc.get("failed_gate")
        require(reason in FAILED_GATES, "invalid failed gate")
        _gate(gates[0], "handoff", "handoff", True)
        _gate(gates[1], reason, "physical_judge", False, reason)
    return "rejected", reason


def _measurement(doc: Record, task: Record, config: Record, ticks: int) -> None:
    evidence = record(doc.get("terminal_evidence"), "terminal_evidence")
    for key in ("common_input_id", "judge_id", "calibration_id"):
        require(evidence.get(key) == config[key], f"mismatched {key}")
    measurement = record(evidence.get("physical_measurement"), "physical_measurement")
    require(
        type(measurement.get("schema_version")) is int and measurement["schema_version"] == 1,
        "invalid measurement version",
    )
    route = digest(measurement.get("route_sha256"))
    objective = task["objective"]
    submission = route
    if objective in ("fmax", "edap"):
        period = measurement.get("period_ps")
        require(type(period) is int and 1 <= period < 2**63, "invalid submitted period")
        claim = {"period_ps": period, "route_sha256": route}
        submission = sha256(json.dumps(claim, sort_keys=True, separators=(",", ":")).encode())
    require(doc["submission_digest"] == submission, "mismatched submission digest")
    if doc["classification"] == "candidate_rejected":
        require(
            measurement.get("status") == "rejected" and measurement.get("reason") == doc["failed_gate"],
            "conflicting measurement rejection",
        )
        return

    require(
        measurement.get("status") == "passed" and "reason" not in measurement, "conflicting measurement"
    )
    metrics = record(measurement.get("metrics"), "metrics")
    _positive(metrics.get("footprint_um2"))
    _positive(metrics.get("frequency_mhz"))
    if objective != "fmax" or "energy_per_work_pj" in metrics or "workload_power_mw" in metrics:
        _positive(metrics.get("energy_per_work_pj"))
        _positive(metrics.get("workload_power_mw"))
    if objective in ("fmax", "edap"):
        replay = record(measurement.get("diagnostics"), "diagnostics").get("workload_period_ps")
        require(type(replay) is int and replay > 0, "invalid workload period")
        require(
            metrics["frequency_mhz"] == Decimal(str(1_000_000 / period)),
            "frequency differs from period",
        )
    require(
        metric_ticks(objective, task["calibration"], metrics) == ticks, "reward differs from metrics"
    )


def _validate_design(doc: Record, task: Record, ticks: int, official: bool) -> tuple[str, str | None]:
    require(
        type(doc.get("scalar_reward")) is int and doc["scalar_reward"] == ticks,
        "conflicting scalar_reward",
    )
    if "reward_numerator" in doc:
        require(
            type(doc.get("reward_numerator")) is int and doc["reward_numerator"] == ticks,
            "conflicting reward_numerator",
        )
    require(
        type(doc.get("reward_maximum")) is int and doc["reward_maximum"] == 1000,
        "invalid reward_maximum",
    )
    expected = {
        "domain": "physical_routed",
        "grading_tier": "full",
        "task_id": task["task_id"],
        "package_id": task.get("package_id"),
        "episode_tool": "openroad",
        "judge_tool": "openroad",
        "environment_id": task.get("environment_id"),
        "terminated": True,
        "truncated": False,
    }
    for key, value in expected.items():
        if official or key in doc:
            require(type(doc.get(key)) is type(value) and doc[key] == value, f"mismatched {key}")

    status, failed = _verdict(doc, ticks)
    measured = len(doc["gates"]) == 2
    handoff_rejected = doc["gates"][0]["passed"] is False
    if measured and "grade_status" in doc:
        require(doc["grade_status"] == "complete", "incomplete grade")
    require(
        ("submission_rejection" in doc) == handoff_rejected
        and ("budget_exhaustion" in doc) == (doc["classification"] == "budget_exhausted_candidate"),
        "conflicting verdict detail",
    )
    if official or "episode_provenance" in doc:
        provenance = record(doc.get("episode_provenance"), "episode_provenance")
        seq = provenance.get("checkpoint_sequence")
        size = provenance.get("collected_bytes")
        require(
            "checkpoint_sequence" in provenance
            and type(size) is int
            and size >= 0
            and (
                (seq is None and size == 0 and handoff_rejected)
                or (
                    type(seq) is int
                    and seq > 0
                    and (size > 0 or handoff_rejected)
                    and failed != "handoff_no_submission"
                )
            ),
            "invalid checkpoint provenance",
        )
    if not handoff_rejected and (official or "submission_digest" in doc):
        digest(doc.get("submission_digest"))
    if not measured:
        require("terminal_evidence" not in doc and "grade_status" not in doc, "unexpected measurement")
    if official or "terminal_evidence" in doc or "public_task_id" in doc or (measured and "config" in task):
        config = task["config"]
        require(doc.get("public_task_id") == config["common_input_id"], "mismatched public_task_id")
        if measured:
            require(doc.get("grade_status") == "complete", "incomplete grade")
            _measurement(doc, task, config, ticks)
    return status, failed


@dataclass
class Manifest:
    run_id: str
    model_config: Record
    attempts: Record
    digest: str
    agent: Record | None = None

    @classmethod
    def load(cls, path: Path, tasks: Record) -> Manifest:
        data = path.read_bytes()
        doc = record(decode(data), "manifest")
        require(doc.keys() == {"run_id", "model_config", "attempts"}, "invalid manifest fields")
        model = record(doc["model_config"], "model_config")
        require(model.keys() == {"agent", "model_name"}, "invalid model_config fields")
        for key in model:
            identifier(model[key], key)
        require(isinstance(doc["attempts"], list), "expected attempts array")
        attempts = {}
        seen = set()
        for entry in doc["attempts"]:
            item = record(entry, "attempt")
            require(
                item.keys() == {"task_id", "attempt_id", "submission_digest"}, "invalid attempt fields"
            )
            task = identifier(item["task_id"], "task_id")
            require(task in tasks, f"unknown manifest task {task}")
            require(task not in attempts, f"duplicate manifest task {task}")
            uid = attempt_id(item["attempt_id"])
            require(uid not in seen, f"duplicate manifest attempt {uid}")
            seen.add(uid)
            if item["submission_digest"] is not None:
                digest(item["submission_digest"])
            attempts[task] = item
        missing = sorted(tasks.keys() - attempts.keys())
        require(not missing, f"missing manifest tasks: {', '.join(missing)}")
        return cls(identifier(doc["run_id"], "run_id"), model, attempts, sha256(data))

    def check(self, result: TaskResult, harbor: Record, config: Record | None) -> None:
        expected = self.attempts[result.task_id]
        require(result.attempt_id == expected["attempt_id"], "mismatched Harbor attempt ID")
        require(
            result.submission_digest == expected["submission_digest"], "mismatched manifest submission"
        )
        require("task_name" in harbor and "task_id" in harbor, "missing Harbor task identity")
        configs = [record(harbor.get("config"), "Harbor config")]
        if config is not None:
            configs.append(config)
        for cfg in configs:
            require("task" in cfg, "missing Harbor task config")
            agent = record(cfg.get("agent"), "Harbor agent")
            record(agent.get("kwargs"), "Harbor agent kwargs")
            require(
                agent.get("name") == self.model_config["agent"]
                and agent.get("model_name") == self.model_config["model_name"],
                "mismatched agent or model",
            )
            # Compare settings in memory. Keep credentials and kwargs out of reports.
            settings = {key: value for key, value in agent.items() if key != "env"}
            if self.agent is None:
                self.agent = settings
            require(settings == self.agent, "inconsistent Harbor agent configuration")


def _rewards(
    directory: Path, harbor: Record, official: bool, *, require_reward_json: bool = True
) -> list[int]:
    values = []
    path = directory / "reward.json"
    _check_not_symlink(path, "verifier/reward.json")
    if path.exists() or require_reward_json or official:
        reward = read_record(path, "verifier/reward.json")
        require(reward.keys() == {"reward"}, "invalid reward.json fields")
        values.append(reward_ticks(reward["reward"]))
    text = directory / "reward.txt"
    _check_not_symlink(text, "verifier/reward.txt")
    if text.exists():
        _require_regular_file(text, "verifier/reward.txt")
        values.append(reward_ticks(decode(text.read_bytes())))
    if harbor.get("verifier_result") is not None or official:
        result = record(harbor.get("verifier_result"), "Harbor verifier_result")
        nested = record(result.get("rewards"), "Harbor rewards")
        require(nested.keys() == {"reward"}, "invalid Harbor reward fields")
        values.append(reward_ticks(nested["reward"]))
    require(len(set(values)) <= 1, "conflicting rewards")
    return values


def parse_trial(
    trial_dir: Path, blocks: Record, tasks: Record, manifest: Manifest | None = None
) -> TaskResult:
    """Keep every attempted trial in the report, even if it cannot be scored."""
    result = TaskResult(str(trial_dir))
    directory = trial_dir / "verifier"
    official = manifest is not None
    try:
        _check_not_symlink(directory, "verifier")
        config_path = trial_dir / "config.json"
        harbor_path = trial_dir / "result.json"
        _check_not_symlink(config_path, "config.json")
        _check_not_symlink(harbor_path, "result.json")

        infra_path = directory / "infrastructure-error.json"
        if directory.exists():
            _require_real_dir(directory, "verifier")
            _check_not_symlink(infra_path, "verifier/infrastructure-error.json")

        if infra_path.exists():
            result.status = "infra_error"
            infra = read_record(infra_path, "verifier/infrastructure-error.json")
            failure = record(infra.get("terminal_failure", {}), "terminal_failure")
            result.failed_gate = identifier(
                failure.get("code", infra.get("error_type")), "failure code"
            )
            config = read_record(config_path, "config.json") if config_path.exists() else None
            harbor = read_record(harbor_path, "result.json") if harbor_path.exists() else {}
            if "id" in harbor:
                result.attempt_id = attempt_id(harbor["id"])
            embedded = record(harbor.get("config", {}), "Harbor config")
            _identify(result, tasks, blocks, [harbor, config or {}, embedded])
            for name in ("design-result.json", "result.json"):
                verdict_path = directory / name
                _check_not_symlink(verdict_path, f"verifier/{name}")
                require(not verdict_path.exists(), "conflicting infrastructure outputs")
            require(
                not _rewards(directory, harbor, False, require_reward_json=False),
                "conflicting infrastructure outputs",
            )
            return result

        # Require a direct Harbor trial root: real verifier/ plus regular
        # config.json, result.json, and verifier/design-result.json.
        config = read_record(config_path, "config.json") if config_path.exists() else None
        harbor = read_record(harbor_path, "result.json") if harbor_path.exists() else None
        if harbor is not None and "id" in harbor:
            result.attempt_id = attempt_id(harbor["id"])
        embedded = record(harbor.get("config", {}), "Harbor config") if harbor is not None else {}

        design = None
        if directory.exists():
            legacy_result = directory / "result.json"
            _check_not_symlink(legacy_result, "verifier/result.json")
            require(not legacy_result.exists(), "unexpected verifier/result.json")

            judge_fault = directory / "judge-fault.json"
            _check_not_symlink(judge_fault, "verifier/judge-fault.json")
            require(not judge_fault.exists(), "unexpected judge fault")

            design_path = directory / "design-result.json"
            _check_not_symlink(design_path, "verifier/design-result.json")
            if design_path.exists():
                design = read_record(design_path, "verifier/design-result.json")

        docs = [harbor or {}, config or {}, embedded]
        if design is not None:
            docs.append(design)
        _identify(result, tasks, blocks, docs)

        _require_real_dir(directory, "verifier")
        require(config is not None, "missing config.json")
        require(harbor is not None, "missing result.json")
        require(design is not None, "missing verifier/design-result.json")

        values = _rewards(directory, harbor, official, require_reward_json=True)
        require(bool(values), "missing reward")
        require(harbor.get("reward_valid", True) is True, "Harbor marked reward invalid")
        ticks = values[0]
        if "submission_digest" in design:
            result.submission_digest = digest(design["submission_digest"])
        status, failed = _validate_design(design, tasks[result.task_id], ticks, official)
        if manifest is not None:
            manifest.check(result, harbor, config)
        result.ticks, result.status, result.failed_gate = ticks, status, failed
    except (ValueError, OSError, KeyError) as error:
        result.error = str(error) if not isinstance(error, OSError) else "unreadable trial output"
    return result
