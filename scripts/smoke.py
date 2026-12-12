#!/usr/bin/env python3
"""Run an isolated Harbor 0.28.0 PD trial and retain a redacted smoke receipt."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from importlib.metadata import version
from pathlib import Path

from harbor.environments.docker.docker import DockerEnvironment

PD = Path(__file__).resolve().parents[1] / "pd"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()


def output(*args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def preflight():
    require(
        platform.system() == "Linux" and platform.machine() == "x86_64", "requires native Linux AMD64"
    )
    require(version("harbor") == "0.28.0", "install harbor==0.28.0 in this Python environment")
    endpoint = os.environ.get("DOCKER_HOST") or output(
        "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    require(
        endpoint.startswith("unix://")
        and not (os.environ.get("DOCKER_HOST") and os.environ.get("DOCKER_CONTEXT")),
        "requires a local Docker socket",
    )
    info = json.loads(output("docker", "info", "--format", "{{json .}}"))
    require(
        info["OSType"] == "linux" and info["Architecture"] == "x86_64" and info["Driver"] == "overlay2",
        "requires local Linux AMD64 Docker with overlay2",
    )
    mount = output("findmnt", "-no", "FSTYPE,OPTIONS", "-T", info["DockerRootDir"])
    filesystem, options = mount.split()
    require(
        filesystem == "xfs" and {"pquota", "prjquota"} & set(options.split(",")),
        "Docker data root requires XFS project quotas for writable layer limits",
    )
    compose = output("docker", "compose", "version", "--short")
    match = re.match(r"v?(\d+)\.(\d+)", compose)
    require(match and tuple(map(int, match.groups())) >= (2, 30), "requires Compose 2.30+")
    return {
        "harbor": version("harbor"),
        "python": platform.python_version(),
        "docker": info["ServerVersion"],
        "compose": compose,
        "buildx": output("docker", "buildx", "version"),
    }


def inspect_image(reference):
    (image,) = json.loads(output("docker", "image", "inspect", reference))
    require((image["Os"], image["Architecture"]) == ("linux", "amd64"), "expected a Linux AMD64 image")
    return image


def inventory(role, container, base, built, config):
    host = container["HostConfig"]
    require(
        host["NetworkMode"] == "none"
        and not host["Privileged"]
        and any(
            option.replace("=", ":") == "no-new-privileges:true" for option in host["SecurityOpt"] or []
        ),
        "unexpected isolation settings",
    )
    limits = {
        "NanoCpus": config.cpus * 10**9,
        "Memory": config.memory_mb * 2**20,
        "StorageOpt": {"size": f"{config.storage_mb}m"},
    }
    if role == "agent":
        limits["PidsLimit"] = 4096
    for key, expected in limits.items():
        require(host[key] == expected, f"{role} {key} differs from the task limit")
    volumes = {}
    for mount in container["Mounts"]:
        require(mount["Type"] == "volume", "unexpected host mount")
        volumes[mount["Destination"]] = mount["Name"]
    targets = {"/var/lib/handoff", "/logs/verifier"} if role == "agent" else set()
    require(
        set(volumes) == targets and len(set(volumes.values())) == len(targets),
        "unexpected volume layout",
    )
    layers = base["RootFS"]["Layers"]
    require(
        layers
        and built["RootFS"]["Layers"][: len(layers)] == layers
        and len(built["RootFS"]["Layers"]) > len(layers)
        and container["Image"] == built["Id"],
        "task image does not extend the pinned base",
    )
    return {
        "container_id": container["Id"],
        "base_id": base["Id"],
        "image_id": built["Id"],
        "network": host["NetworkMode"],
        "volumes": volumes,
        "limits": {key: host[key] for key in limits},
        "security_opt": host["SecurityOpt"],
    }


def compose_value(result, pattern, message):
    """Harbor merges Compose diagnostics into stdout. Require one unambiguous value."""
    lines = (result.stdout or "").splitlines()
    values = [line for line in lines if re.fullmatch(pattern, line)]
    require(result.return_code == 0 and len(values) == 1, message)
    return values[0]


class ObservedDocker(DockerEnvironment):
    """Keep Harbor's lifecycle and collect Docker evidence before its normal teardown."""

    async def start(self, force_build):
        role = {"environment": "agent", "tests": "verifier"}[self.environment_dir.name]
        trial = self.trial_paths.trial_dir
        # Harbor's Docker backend sets CPU and RAM limits but omits storage_mb.
        policy = {"storage_opt": {"size": f"{self.task_env_config.storage_mb}m"}}
        if role == "agent":
            policy["network_mode"] = "none"
        overlay = trial / f"{role}-compose.json"
        overlay.write_text(json.dumps({"services": {"main": policy}}))
        self.extra_docker_compose_paths.append(overlay)
        await super().start(force_build)
        listing = await self._run_docker_compose_command(["ps", "-q", "main"])
        cid = compose_value(listing, r"[a-f0-9]{12,64}", "expected one running main container")
        (container,) = json.loads(output("docker", "container", "inspect", cid))
        reference = read(PD / "index.json")["images"][role]
        record = inventory(
            role,
            container,
            inspect_image(reference),
            inspect_image(container["Image"]),
            self.task_env_config,
        )
        record["base"] = reference
        record["dockerfile_sha256"] = digest(self.environment_dir / "Dockerfile")
        if role == "verifier":
            probe = await self.exec("id -u")
            record["uid"] = int(compose_value(probe, r"[0-9]+", "verifier UID probe failed"))
            require(record["uid"] == 0, "expected root verifier")
        (trial / f"{role}-runtime.json").write_text(json.dumps(record))

    async def service_exec(self, command, **kwargs):
        # Check the custodian immediately before Harbor's hook stops it.
        task = tomllib.loads((self.environment_dir.parent / "task.toml").read_text())
        (hook,) = task["verifier"]["collect"]
        if command != hook["command"]:
            return await super().service_exec(command, **kwargs)
        require(
            kwargs["user"] == "root" and kwargs["timeout_sec"] == hook["timeout_sec"],
            "incorrect collector user or timeout",
        )
        probe = await self.exec(
            'test "$(id -un)" = agent && test ! -w /var/lib/checkpoints && '
            "test ! -x /var/lib/handoff && submit --status >/dev/null && id -u",
            user="agent",
        )
        uid = int(compose_value(probe, r"[0-9]+", "agent custody probe failed"))
        check = await self.exec(
            'test "$(stat -c %u:%a /var/lib/handoff)" = 0:700 && '
            'test "$(stat -c %U:%a /var/lib/checkpoints)" = routed-custodian:711 && '
            'test "$(stat -c %U /var/lib/checkpoints/accept.sock)" = routed-custodian && '
            "id -u routed-custodian",
            user="root",
        )
        custodian = int(compose_value(check, r"[0-9]+", "invalid custodian or handoff permissions"))
        require(uid > 0 and custodian > 0 and uid != custodian, "invalid account separation")
        result = await super().service_exec('test "$(id -u)" = 0 || exit 1\n' + command, **kwargs)
        if result.return_code == 0:
            (self.trial_paths.trial_dir / "collection.json").write_text(
                json.dumps(
                    {
                        "agent_probe_uid": uid,
                        "custodian_uid": custodian,
                        "collector_uid": 0,
                        "timeout_sec": kwargs["timeout_sec"],
                    }
                )
            )
        return result


def check_result(trial, config, route_digest, period):
    harbor = read(trial / "result.json")
    logs = trial / "verifier"
    require(
        harbor["exception_info"] is None
        and harbor["finished_at"]
        and harbor["verifier_environment_mode"] == "separate"
        and harbor["task_name"] == "standardmachines/" + config["task_id"]
        and harbor["agent_info"]["name"] == ("oracle" if route_digest else "nop")
        and not (logs / "infrastructure-error.json").exists(),
        "invalid Harbor trial",
    )
    design = read(logs / "design-result.json")
    # Delegate verdict, submitted period digest, judge and metric checks to the release scorer.
    score = subprocess.run(
        [sys.executable, "-B", PD / "scripts/score.py", "--json", trial],
        stdout=subprocess.PIPE,
        check=False,
        timeout=30,
    )
    report = json.loads(score.stdout)
    (row,) = report["tasks"]
    require(
        score.returncode == 0 and report["overall"]["infra_errors"] == 0,
        row["error"] or "verifier evidence failed scoring",
    )
    reward = read(logs / "reward.json")["reward"]
    require(
        row["task_id"] == config["task_id"]
        and design["package_id"] == config["package_id"]
        and design["public_task_id"] == config["common_input_id"]
        and design["environment_id"] == config["settings"]["verifier_image"].split("@")[1]
        and design["scalar_reward"] == row["ticks"]
        and design["reward_maximum"] == 1000
        and harbor["verifier_result"]["rewards"] == {"reward": reward},
        "verifier identity or reward mismatch",
    )
    provenance = design["episode_provenance"]
    if route_digest:
        measurement = design["terminal_evidence"]["physical_measurement"]
        require(
            row["status"] == "passed"
            and provenance["checkpoint_sequence"] == 1
            and measurement["route_sha256"] == route_digest
            and (config["objective"] not in ("fmax", "edap") or measurement["period_ps"] == period),
            "expected signoff for the supplied checkpoint",
        )
    else:
        require(
            row["status"] == "rejected"
            and row["failed_gate"] == "handoff_no_submission"
            and provenance == {"checkpoint_sequence": None, "collected_bytes": 0}
            and reward == 0,
            "expected a judged no-submission zero",
        )
    return {
        "trial_id": harbor["id"],
        "started_at": harbor["started_at"],
        "finished_at": harbor["finished_at"],
        "task_checksum": harbor["task_checksum"],
        "checkpoint": provenance,
        "submission_digest": row["submission_digest"],
        "outcome": design["terminal_outcome"],
        "reward": reward,
        "result_sha256": digest(logs / "design-result.json"),
        "route_sha256": route_digest,
        "period_ps": period,
    }


def prepare_oracle(task, destination, route, period):
    copy = shutil.copytree(task, destination / task.name)
    solution = copy / "solution"
    solution.mkdir()
    odb = solution / "routed.odb"
    shutil.copyfile(route, odb)
    odb.chmod(0o644)
    claim = f" PERIOD_PS={period}" if period is not None else ""
    solution.chmod(0o755)
    (solution / "solve.sh").write_text(
        '#!/bin/sh\nset -eu\ntest "$(id -un)" = agent\ncp /solution/routed.odb routed.odb\n'
        f"make submit{claim}\n"
    )
    (solution / "solve.sh").chmod(0o755)
    return copy, digest(odb)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    index = read(PD / "index.json")
    parser.add_argument("task", choices=[t["task_id"] for t in index["tasks"]], metavar="TASK")
    parser.add_argument("output", type=Path)
    parser.add_argument("--route", type=Path, help="known passing routed.odb for the oracle")
    parser.add_argument("--period-ps", type=int, help="required for Fmax and EDAP routes only")
    args = parser.parse_args()
    period = args.period_ps
    if (period is not None) != bool(args.route and args.task.endswith(("-fmax", "-edap"))) or (
        period is not None and not 1 <= period < 2**63
    ):
        parser.error("supply a positive 63-bit --period-ps only with Fmax and EDAP routes")
    # Use the local Engine only. Do not forward inherited API keys or hosted-job settings.
    allowed = {"PATH", "HOME", "LANG", "LC_ALL", "XDG_RUNTIME_DIR", "DOCKER_HOST", "DOCKER_CONTEXT"}
    for name in set(os.environ) - allowed:
        del os.environ[name]
    versions = preflight()
    task = PD / "tasks" / args.task
    subprocess.run([PD / "scripts/verify.sh", args.task], check=True)
    config = read(task / "tests/frontierchip-physical.json")
    for role in ("agent", "verifier"):
        reference = index["images"][role]
        directory = task / ("environment" if role == "agent" else "tests")
        require(
            (directory / "Dockerfile").read_text().splitlines()[0] == f"FROM {reference}"
            and config["settings"][role + "_image"] == reference,
            "image pin mismatch",
        )
        inspect_image(reference)
    root = args.output.resolve()
    require(not root.is_relative_to(PD), "keep smoke outputs outside the release tree")
    if args.route:
        require(
            args.route.is_file() and 0 < args.route.stat().st_size <= config["settings"]["max_bytes"],
            "expected a nonempty route within the task's byte limit",
        )
    root.mkdir(mode=0o700, parents=True)
    route_digest = None
    with tempfile.TemporaryDirectory() as temp:
        if args.route:
            task, route_digest = prepare_oracle(task, Path(temp), args.route, period)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "harbor.cli.main",
                "run",
                "--config",
                task / "job.json",
                "--path",
                task,
                "--agent",
                "oracle" if args.route else "nop",
                "--env",
                "smoke:ObservedDocker",
                "--jobs-dir",
                root,
                "--job-name",
                "smoke",
            ],
            check=True,
            # Harbor loads .env.local from its working directory before resolving the job.
            cwd=temp,
            env={
                **os.environ,
                "PYTHONPATH": str(Path(__file__).resolve().parent),
                "PYTHONDONTWRITEBYTECODE": "1",
                "HARBOR_TELEMETRY": "0",
            },
        )
    job = root / "smoke"
    result = read(job / "result.json")
    stats = result["stats"]
    require(
        result["n_total_trials"] == stats["n_completed_trials"] == 1
        and stats["n_errored_trials"] == stats["n_retries"] == 0,
        "expected one clean trial",
    )
    (trial,) = [path.parent for path in job.glob("*/result.json")]
    agents = {role: read(trial / f"{role}-runtime.json") for role in ("agent", "verifier")}
    require(
        agents["agent"]["container_id"] != agents["verifier"]["container_id"],
        "agent and verifier shared a container",
    )
    deadlines = {
        key: value for key, value in config["settings"].items() if key.endswith("_timeout_sec")
    }
    receipt = dict(
        task_id=args.task,
        versions=versions,
        containers=agents,
        configured_deadlines=deadlines,
        environment_commit=config["environment_commit"],
        collection=read(trial / "collection.json"),
        package_id=config["package_id"],
        configured_judge_id=config["judge_id"],
        manifest_sha256=digest(PD / "tasks" / args.task / "harbor-portable.json"),
        **check_result(trial, config, route_digest, period),
    )
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(root / "receipt.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"smoke failed: {exc}")
