from __future__ import annotations

import json
import platform
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

from frontierchip.api import ApiError, HostedGradingClient, resolve_api_key
from frontierchip.artifacts import find_repo_root
from frontierchip.contract import CURRENT_RELEASE, minor_version
from frontierchip.crypto import (
    PINNED_VERIFYING_KEYS,
    ReceiptVerificationError,
    parse_verifying_keys_json,
)

CheckStatus = Literal["pass", "warn", "fail"]
CommandRunner = Callable[[list[str], float], tuple[int, str]]

_VERSION_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
_MIN_COMPOSE = (2, 30)
_MIN_HARBOR = (0, 28)


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: CheckStatus
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


def _default_run_cmd(argv: list[str], timeout: float) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return 127, ""
    except (subprocess.TimeoutExpired, OSError) as exc:
        return 124, str(exc)
    output = (proc.stdout or proc.stderr or "").strip()
    return proc.returncode, output


def _parse_version(text: str) -> tuple[int, int, str] | None:
    match = _VERSION_RE.search(text)
    if not match:
        return None
    major, minor = int(match.group(1)), int(match.group(2))
    raw = match.group(0)
    return major, minor, raw


def _check_platform(system_name: str, machine: str) -> CheckResult:
    arch = machine.lower()
    if system_name == "Linux" and arch in ("x86_64", "amd64"):
        return CheckResult("platform", "pass", f"{system_name} {machine}")
    return CheckResult(
        "platform",
        "warn",
        f"{system_name} {machine} (Harbor PD tasks require Linux x86_64)",
    )


def _check_docker(run_cmd: CommandRunner) -> CheckResult:
    rc, out = run_cmd(["docker", "info", "--format", "{{.ServerVersion}}"], 3.0)
    if rc == 127:
        return CheckResult("docker", "fail", "docker not found in PATH")
    if rc != 0 or not out:
        return CheckResult("docker", "fail", "docker daemon not reachable")
    return CheckResult("docker", "pass", f"Docker {out.splitlines()[0]}")


def _check_docker_compose(run_cmd: CommandRunner) -> CheckResult:
    rc, out = run_cmd(["docker", "compose", "version", "--short"], 3.0)
    if rc != 0 or not out:
        rc, out = run_cmd(["docker", "compose", "version"], 3.0)
    if rc != 0 or not out:
        return CheckResult("docker_compose", "fail", "docker compose not available (>= 2.30)")
    parsed = _parse_version(out)
    if parsed is None:
        return CheckResult("docker_compose", "pass", out.splitlines()[0])
    major, minor, raw = parsed
    if (major, minor) < _MIN_COMPOSE:
        return CheckResult("docker_compose", "warn", f"Docker Compose {raw} (requires >= 2.30)")
    return CheckResult("docker_compose", "pass", f"Docker Compose {raw}")


def _check_docker_buildx(run_cmd: CommandRunner) -> CheckResult:
    rc, out = run_cmd(["docker", "buildx", "version"], 3.0)
    if rc != 0 or not out:
        return CheckResult("docker_buildx", "warn", "docker buildx not available")
    parsed = _parse_version(out)
    detail = f"buildx {parsed[2]}" if parsed else out.splitlines()[0]
    return CheckResult("docker_buildx", "pass", detail)


def _check_harbor(run_cmd: CommandRunner) -> CheckResult:
    rc, out = run_cmd(["harbor", "--version"], 3.0)
    if rc == 127:
        return CheckResult("harbor", "fail", "harbor not found in PATH (requires >= 0.28)")
    if rc != 0:
        return CheckResult("harbor", "fail", f"harbor check failed: {out or f'exit {rc}'}")
    parsed = _parse_version(out)
    if parsed is None:
        return CheckResult("harbor", "pass", out.splitlines()[0] if out else "installed")
    major, minor, raw = parsed
    if (major, minor) < _MIN_HARBOR:
        return CheckResult("harbor", "warn", f"harbor {raw} (requires >= 0.28)")
    return CheckResult("harbor", "pass", f"harbor {raw}")


def _check_api_and_auth(
    *,
    api_url: str | None,
    api_key: str | None,
    release: str,
    transport: httpx.BaseTransport | None,
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    resolved_key = resolve_api_key(api_key)
    try:
        with HostedGradingClient(
            base_url=api_url,
            release=release,
            api_key=resolved_key,
            timeout_sec=5.0,
            max_retries=0,
            transport=transport,
        ) as client:
            base = client.base_url
            try:
                client.health()
                meta = client.meta()
                live_keys = parse_verifying_keys_json(meta)
                served = meta.get("benchmark_release")
                matched = next(
                    (
                        p
                        for p in PINNED_VERIFYING_KEYS
                        if any(
                            k.key_id == p.key_id and k.public_key_b64 == p.public_key_b64
                            for k in live_keys
                        )
                    ),
                    None,
                )
                if matched is None:
                    checks.append(
                        CheckResult("api", "fail", f"{base} pinned verifying key mismatch")
                    )
                elif minor_version(served) != minor_version(release):
                    checks.append(
                        CheckResult("api", "fail", f"{base} grades release {served}, not {release}")
                    )
                else:
                    checks.append(
                        CheckResult(
                            "api",
                            "pass",
                            f"{base} (release {served}, key {matched.key_id} verified)",
                        )
                    )
            except (ApiError, ReceiptVerificationError) as exc:
                checks.append(CheckResult("api", "fail", f"{base}: {exc}"))
                if not resolved_key:
                    checks.append(CheckResult("auth", "warn", "FC_API_KEY not set"))
                return checks

            if not resolved_key:
                checks.append(CheckResult("auth", "warn", "FC_API_KEY not set"))
            else:
                try:
                    info = client.whoami()
                    org = info.get("org_id", "unknown")
                    tier = info.get("tier", "unknown")
                    rem = info.get("usage", {}).get("window_requests_remaining")
                    cap = info.get("limits", {}).get("requests_per_hour")
                    quota = f"{rem}/{cap} req/h" if rem is not None and cap is not None else "ok"
                    checks.append(CheckResult("auth", "pass", f"org={org} tier={tier} ({quota})"))
                except ApiError as exc:
                    checks.append(CheckResult("auth", "fail", f"{exc.code}: {exc}"))
    except ApiError as exc:
        checks.append(CheckResult("api", "fail", str(exc)))
    return checks


def _task_blob_counts(task_dir: Path) -> tuple[int, int]:
    doc = json.loads((task_dir / "blobs.json").read_bytes())
    entries = doc.get("files", [])
    present = 0
    for entry in entries:
        target = task_dir / str(entry["path"])
        if (
            target.is_file()
            and not target.is_symlink()
            and target.stat().st_size == int(entry["size"])
        ):
            present += 1
    return present, len(entries)


def _check_blobs(cwd: Path, task_id: str | None) -> CheckResult | None:
    repo_root = find_repo_root(cwd.resolve())
    if repo_root is None:
        if task_id is None:
            return None
        return CheckResult("blobs", "fail", "not inside a FrontierChip repository")

    tasks_dir = repo_root / "pd" / "tasks"
    if task_id is not None:
        task_dir = tasks_dir / task_id
        if not (task_dir / "blobs.json").is_file():
            return CheckResult("blobs", "fail", f"unknown task: {task_id}")
        present, total = _task_blob_counts(task_dir)
        if present == total:
            return CheckResult("blobs", "pass", f"{task_id}: {present}/{total} blobs materialized")
        return CheckResult(
            "blobs",
            "warn",
            f"{task_id}: {present}/{total} blobs materialized "
            f"(run ./pd/scripts/materialize.sh {task_id})",
        )

    task_dirs = sorted(p for p in tasks_dir.iterdir() if (p / "blobs.json").is_file())
    materialized = 0
    for tdir in task_dirs:
        present, total = _task_blob_counts(tdir)
        if total > 0 and present == total:
            materialized += 1
    if materialized > 0:
        return CheckResult("blobs", "pass", f"{materialized}/{len(task_dirs)} tasks materialized")
    return CheckResult(
        "blobs",
        "warn",
        f"0/{len(task_dirs)} tasks materialized (run ./pd/scripts/materialize.sh <task-id>)",
    )


def run_doctor(
    *,
    task_id: str | None = None,
    api_url: str | None = None,
    api_key: str | None = None,
    release: str = CURRENT_RELEASE,
    cwd: Path | None = None,
    system_name: str | None = None,
    machine: str | None = None,
    run_cmd: CommandRunner | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    runner = run_cmd or _default_run_cmd
    checks: list[CheckResult] = [
        _check_platform(system_name or platform.system(), machine or platform.machine()),
        _check_docker(runner),
        _check_docker_compose(runner),
        _check_docker_buildx(runner),
        _check_harbor(runner),
        *_check_api_and_auth(
            api_url=api_url, api_key=api_key, release=release, transport=transport
        ),
    ]
    blob_check = _check_blobs(cwd or Path.cwd(), task_id)
    if blob_check is not None:
        checks.append(blob_check)
    ok = all(item.status != "fail" for item in checks)
    return {"ok": ok, "checks": [item.to_dict() for item in checks]}


def format_doctor_report(report: dict[str, Any]) -> str:
    lines = []
    for item in report["checks"]:
        tag = item["status"].upper()
        lines.append(f"[{tag:<4}] {item['name']:<14} {item['detail']}")
    return "\n".join(lines)
