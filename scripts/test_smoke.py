"""Offline checks using the installed Harbor API and synthetic Docker and judge data."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import smoke
from harbor.environments.docker.docker import DockerEnvironment
from harbor.environments.factory import EnvironmentFactory
from harbor.models.task.task import Task
from harbor.models.trial.config import EnvironmentConfig
from harbor.models.trial.paths import TrialPaths

TASK = smoke.PD / "tasks/opencores-jpeg-encoder-edap"
CONFIG = smoke.read(TASK / "tests/frontierchip-physical.json")


class Smoke(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.task = Task(TASK)
        self.logs = self.root / "verifier"
        self.logs.mkdir()
        self.config = EnvironmentConfig(
            type=None,
            import_path="smoke:ObservedDocker",
            mounts=smoke.read(TASK / "job.json")["environment"]["mounts"],
        )
        self.base = {"RootFS": {"Layers": ["base"]}, "Id": "base-id"}
        self.image = {"RootFS": {"Layers": ["base", "task"]}, "Id": "task-id"}
        self.host = {
            "NetworkMode": "none",
            "Privileged": False,
            "SecurityOpt": ["no-new-privileges:true"],
            "NanoCpus": 4_000_000_000,
            "Memory": 16 * 2**30,
            "StorageOpt": {"size": "65536m"},
            "PidsLimit": 4096,
        }
        self.container = {
            "HostConfig": self.host,
            "Image": "task-id",
            "Id": "test",
            "Mounts": [
                {"Type": "volume", "Name": "handoff", "Destination": "/var/lib/handoff"},
                {"Type": "volume", "Name": "empty", "Destination": "/logs/verifier"},
            ],
        }

    def environment(self, agent):
        return EnvironmentFactory.create_environment_from_config(
            config=self.config,
            environment_dir=TASK / ("environment" if agent else "tests"),
            environment_name=self.task.short_name,
            session_id="test",
            trial_paths=TrialPaths(trial_dir=self.root),
            task_env_config=self.task.config.environment
            if agent
            else self.task.config.verifier.environment,
            mounts=self.config.mounts if agent else None,
        )

    def test_preflight_rejects_missing_quota(self):
        info = json.dumps(
            {
                "OSType": "linux",
                "Architecture": "x86_64",
                "Driver": "overlay2",
                "DockerRootDir": "/var/lib/docker",
            }
        )
        with (
            patch.object(smoke.platform, "system", return_value="Linux"),
            patch.object(smoke.platform, "machine", return_value="x86_64"),
            patch.dict(smoke.os.environ, clear=True),
            patch.object(
                smoke, "output", side_effect=["unix:///var/run/docker.sock", info, "xfs rw,noquota"]
            ),
            self.assertRaisesRegex(ValueError, "XFS project quotas"),
        ):
            smoke.preflight()

    def test_runtime_drift(self):
        def inspect():
            smoke.inventory(
                "agent", self.container, self.base, self.image, self.task.config.environment
            )

        inspect()
        for key, value in [
            ("StorageOpt", {}),
            ("NetworkMode", "bridge"),
            ("Memory", 0),
            ("NanoCpus", 0),
            ("PidsLimit", 0),
            ("Privileged", True),
        ]:
            with (
                self.subTest(key=key),
                patch.dict(self.host, {key: value}),
                self.assertRaises(ValueError),
            ):
                inspect()
        with (
            patch.dict(self.container["Mounts"][1], Type="bind"),
            self.assertRaises(ValueError),
        ):
            inspect()
        with (
            patch.dict(self.container["Mounts"][1], Name="handoff"),
            self.assertRaises(ValueError),
        ):
            inspect()
        self.base["RootFS"]["Layers"] = ["different"]
        with self.assertRaises(ValueError):
            inspect()

    async def test_harbor_docker_hook(self):
        for agent in (True, False):
            env = self.environment(agent)
            self.assertFalse(env.auto_mounting)
            self.assertEqual(len(env._host_mounts), int(agent))
            if not agent:
                self.container["Mounts"] = []
            with (
                patch.object(DockerEnvironment, "start", new_callable=AsyncMock),
                patch.object(
                    env,
                    "_run_docker_compose_command",
                    return_value=SimpleNamespace(stdout="WARN: compose\n" + "a" * 64, return_code=0),
                ),
                patch.object(
                    env, "exec", return_value=SimpleNamespace(return_code=0, stdout="WARN: compose\n0")
                ),
                patch.object(smoke, "output", return_value=json.dumps([self.container])) as output,
                patch.object(smoke, "inspect_image", side_effect=[self.base, self.image]),
            ):
                await env.start(False)
            output.assert_called_once_with("docker", "container", "inspect", "a" * 64)
            overlay = smoke.read(env.extra_docker_compose_paths[-1])["services"]["main"]
            self.assertEqual(overlay["storage_opt"], self.host["StorageOpt"])
            self.assertEqual("network_mode" in overlay, agent)

    def test_probe_requires_one_value_and_success(self):
        for status, stdout in [(0, None), (0, "warning"), (0, "0\n1000"), (1, "0")]:
            with self.subTest(status=status, stdout=stdout), self.assertRaisesRegex(ValueError, "UID"):
                result = SimpleNamespace(return_code=status, stdout=stdout)
                smoke.compose_value(result, r"[0-9]+", "UID probe failed")

    def test_cli_config_without_starting_a_job(self):
        run = subprocess.run
        output = self.root / "jobs"

        def resolve(command, **kwargs):
            if command[0] == smoke.PD / "scripts/verify.sh":
                return
            self.assertEqual(command[1:4], ["-m", "harbor.cli.main", "run"])
            self.assertEqual(kwargs["env"]["HARBOR_TELEMETRY"], "0")
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            self.assertFalse((Path(kwargs["cwd"]) / ".env.local").exists())
            self.assertEqual(Path(kwargs["env"]["PYTHONPATH"]), Path(smoke.__file__).parent)
            # Exercise the installed parser only. No job or Docker command runs.
            result = run([*command, "--print-config"], capture_output=True, timeout=60, **kwargs)
            job = json.loads(result.stdout)
            self.assertEqual([task["path"] for task in job["tasks"]], [str(TASK)])
            self.assertEqual([agent["name"] for agent in job["agents"]], ["nop"])
            self.assertEqual(job["environment"]["import_path"], "smoke:ObservedDocker")
            self.assertEqual(job["environment"]["mounts"], self.config.mounts)
            self.assertEqual(job["jobs_dir"], str(output.resolve()))
            raise StopIteration

        with (
            patch.dict(smoke.os.environ, OPENAI_API_KEY="fixture"),
            patch.object(smoke.sys, "argv", ["smoke", TASK.name, str(output)]),
            patch.object(smoke, "preflight"),
            patch.object(smoke, "inspect_image"),
            patch.object(subprocess, "run", side_effect=resolve),
            self.assertRaises(StopIteration),
        ):
            smoke.main()
        self.assertFalse((output / "smoke").exists())

    async def test_collection_requires_success(self):
        env = self.environment(True)
        (hook,) = self.task.config.verifier.collect
        for status in (1, 0):
            with (
                patch.object(
                    env,
                    "exec",
                    side_effect=[
                        SimpleNamespace(stdout=str(uid), return_code=0) for uid in (1000, 100)
                    ],
                ),
                patch.object(
                    DockerEnvironment, "service_exec", return_value=SimpleNamespace(return_code=status)
                ),
            ):
                await env.service_exec(hook.command, user=hook.user, timeout_sec=int(hook.timeout_sec))
            self.assertEqual((self.root / "collection.json").exists(), status == 0)

    def write_trial(self, routed=False):
        design = {
            "task_id": CONFIG["task_id"],
            "package_id": CONFIG["package_id"],
            "public_task_id": CONFIG["common_input_id"],
            "reward_maximum": 1000,
            "environment_id": CONFIG["settings"]["verifier_image"].split("@")[1],
        }
        if routed:
            route = "sha256:" + "1" * 64
            design.update(
                classification="scored",
                terminal_outcome="accepted",
                scalar_reward=1000,
                grade_status="complete",
                gates=[
                    {"name": "handoff", "stage": "handoff", "passed": True},
                    {"name": "physical_signoff", "stage": "physical_judge", "passed": True},
                ],
                episode_provenance={"checkpoint_sequence": 1, "collected_bytes": 250},
                submission_digest="sha256:6ea4bd599e16a65d84074f996c0d63d9a3c5b097b0b97fc90575dd0a0fa50f3e",
                terminal_evidence={
                    "judge_id": CONFIG["judge_id"],
                    "calibration_id": CONFIG["calibration_id"],
                    "common_input_id": CONFIG["common_input_id"],
                    "physical_measurement": {
                        "route_sha256": route,
                        "schema_version": 1,
                        "status": "passed",
                        "period_ps": 500,
                        "metrics": {
                            "footprint_um2": 1,
                            "energy_per_work_pj": 1,
                            "workload_power_mw": 1,
                            "frequency_mhz": 2000,
                        },
                        "diagnostics": {"workload_period_ps": 500},
                    },
                },
            )
        else:
            design.update(
                classification="candidate_rejected",
                terminal_outcome="candidate_rejected",
                scalar_reward=0,
                gates=[
                    {
                        "name": "handoff",
                        "stage": "handoff",
                        "passed": False,
                        "reason": "handoff_no_submission",
                    }
                ],
                submission_rejection={"code": "handoff_no_submission"},
                episode_provenance={"checkpoint_sequence": None, "collected_bytes": 0},
            )
        rewards = {"reward": design["scalar_reward"] / 1000}
        harbor = {
            "id": "11223344-1122-4123-9123-112233445566",
            "task_name": self.task.name,
            "agent_info": {"name": "oracle" if routed else "nop"},
            "verifier_environment_mode": "separate",
            "started_at": "test",
            "finished_at": "test",
            "task_checksum": "fixture",
            "exception_info": None,
            "verifier_result": {"rewards": rewards},
        }
        (self.root / "config.json").write_text(
            json.dumps(
                {
                    "task": {"path": str(TASK)},
                    "agent": {"name": "oracle" if routed else "nop"},
                }
            )
        )
        (self.root / "result.json").write_text(json.dumps(harbor))
        (self.logs / "design-result.json").write_text(json.dumps(design))
        (self.logs / "reward.json").write_text(json.dumps(rewards))
        return design

    def test_no_submission(self):
        design = self.write_trial()
        self.assertEqual(smoke.check_result(self.root, CONFIG, None, None)["reward"], 0)
        for key, value in [
            ("package_id", "wrong"),
            ("submission_rejection", {"code": "other"}),
            ("scalar_reward", 1),
            ("classification", "infra_failure"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                (self.logs / "design-result.json").write_text(json.dumps({**design, key: value}))
                smoke.check_result(self.root, CONFIG, None, None)
        self.write_trial()
        (self.logs / "infrastructure-error.json").write_text("{}")
        with self.assertRaises(ValueError):
            smoke.check_result(self.root, CONFIG, None, None)

    def test_signoff_bound_to_route_period_and_judge(self):
        route = "sha256:" + "1" * 64
        design = self.write_trial(routed=True)
        self.assertEqual(smoke.check_result(self.root, CONFIG, route, 500)["reward"], 1.0)
        for wrong in (None, 499):
            with self.assertRaises(ValueError):
                smoke.check_result(self.root, CONFIG, route, wrong)
        design["terminal_evidence"]["judge_id"] = "wrong"
        (self.logs / "design-result.json").write_text(json.dumps(design))
        with self.assertRaises(ValueError):
            smoke.check_result(self.root, CONFIG, route, 500)

    def test_fixture_only_adds_solution(self):
        route = self.root / "example.odb"
        route.write_bytes(b"fixture")
        copy, digest = smoke.prepare_oracle(TASK, self.root, route, 500)
        self.assertEqual(digest, smoke.digest(route))
        self.assertEqual(Task(copy).name, self.task.name)
        self.assertIn("make submit PERIOD_PS=500", (copy / "solution/solve.sh").read_text())
        self.assertEqual(
            smoke.digest(copy / "tests/Dockerfile"), smoke.digest(TASK / "tests/Dockerfile")
        )
        self.assertFalse((TASK / "solution").exists())


if __name__ == "__main__":
    unittest.main()
