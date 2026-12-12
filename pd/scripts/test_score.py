#!/usr/bin/env python3
"""Exercise FrontierChip PD scoring and command-line paths offline."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from uuid import UUID

SCRIPTS_DIR = Path(__file__).resolve().parent
PD_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import score
from score_evidence import Manifest


class ScoreFormulaTests(unittest.TestCase):
    def test_exact_tick_boundaries(self) -> None:
        for measured, expected in (
            (0.999, 0),
            (1, 0.1),
            (332.99999, 33.2),
            (333, 33.3),
            (333.001, 33.3),
            (999.99, 99.9),
            (1000, 100),
            (2000, 100),
        ):
            with self.subTest(measured=measured):
                self.assertEqual(
                    score.score_from_metrics("fmax", fmax_mhz=measured, fmax0_mhz=1000), expected
                )
                self.assertEqual(
                    score.score_from_metrics("area", a0_um2=measured, area_um2=1000), expected
                )
                self.assertEqual(
                    score.score_from_metrics("power", e0_pj_per_work=measured, energy_per_work_pj=1000),
                    expected,
                )
        self.assertEqual(
            score.score_from_metrics("power", e0_pj_per_work=1992.88, energy_per_work_pj=5978.64), 33.3
        )

    def test_exact_edap_cubes_and_final_cap(self) -> None:
        for ratio, expected in (
            (1, 0.1),
            (333**3 - 1, 33.2),
            (333**3, 33.3),
            (333**3 + 1, 33.3),
            (999999999, 99.9),
            (10**9, 100),
            (20**9, 100),
        ):
            with self.subTest(ratio=ratio):
                self.assertEqual(
                    score.score_from_metrics(
                        "edap",
                        a0_um2=2,
                        area_um2=1,
                        e0_pj_per_work=1,
                        energy_per_work_pj=2,
                        fmax_mhz=ratio,
                        fmax0_mhz=10**9,
                    ),
                    expected,
                )

    def test_invalid_inputs(self) -> None:
        for value in (0, -1, False, None, "9", float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                score.score_from_metrics("fmax", fmax_mhz=value, fmax0_mhz=1000)
        with self.assertRaises(ValueError):
            score.score_from_metrics("unknown")

    def test_bootstrap_replay(self) -> None:
        trials = [
            score.TaskResult("", block_id=f"{i:02d}", ticks=10 * i + j)
            for i in range(30)
            for j in range(4)
        ]
        first = score.block_clustered_bootstrap_ci(trials)
        self.assertEqual(first, score.block_clustered_bootstrap_ci(trials[::-1]))
        self.assertEqual(first, (11.32, 17.85))
        self.assertEqual(score.block_clustered_bootstrap_ci(trials[:4]), (0.15, 0.15))


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def gate(name: str, passed: bool = True, reason: str | None = None) -> dict:
    return {
        "name": name,
        "passed": passed,
        "reason": reason,
        "diagnostics": {},
        "stage": "handoff" if name == "handoff" else "physical_judge",
    }


class EvidenceTests(unittest.TestCase):
    """Construct the recorded fields from Harbor TrialResult and grade_route."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.blocks, cls.tasks, cls.identity = score.load_catalog(score.DEFAULT_INDEX)

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.jobs = self.root / "jobs"
        self.jobs.mkdir()
        self.manifest = self.root / "run.json"
        self.run_doc = {
            "run_id": "public-1",
            "model_config": {"agent": "runner", "model_name": "provider/model"},
            "attempts": [],
        }
        self.task = "opencores-jpeg-encoder-fmax"

    def trial(
        self,
        name: str,
        *,
        outcome: str = "accepted",
        period: int = 1,
        n: int = 1,
        target_ticks: int | None = None,
    ) -> Path:
        task = self.tasks[name]
        config = task["config"]
        uid = str(UUID(int=n))
        path = self.jobs / f"{name}__{n}"
        verifier = path / "verifier"
        verifier.mkdir(parents=True)
        trial_config = {
            "task": {"path": f"pd/tasks/{name}", "name": None},
            "agent": {
                "name": "runner",
                "model_name": "provider/model",
                "kwargs": {"reasoning": "high", "private": "never-print-me"},
                "env": {"SECRET": "no-output"},
            },
        }
        route = "sha256:" + hashlib.sha256(name.encode()).hexdigest()
        submission = route
        measurement = {"schema_version": 1, "route_sha256": route, "status": "passed"}
        if task["objective"] in ("fmax", "edap"):
            if target_ticks is not None and task["objective"] == "fmax":
                # Pick integer period_ps so floor(1000 * (1e6 / period) / fmax0) == target_ticks.
                fmax0 = float(task["calibration"]["fmax0"])
                period = max(1, int(1_000_000 * 1000 / ((target_ticks + 0.5) * fmax0)))
            measurement["period_ps"] = period
            claim = f'{{"period_ps":{period},"route_sha256":"{route}"}}'
            submission = "sha256:" + hashlib.sha256(claim.encode()).hexdigest()
        design = {
            "task_id": name,
            "domain": "physical_routed",
            "grading_tier": "full",
            "episode_tool": "openroad",
            "judge_tool": "openroad",
            "package_id": task["package_id"],
            "public_task_id": config["common_input_id"],
            "environment_id": task["environment_id"],
            "terminated": True,
            "truncated": False,
            "episode_provenance": {"checkpoint_sequence": 3, "collected_bytes": 2048},
            "reward_maximum": 1000,
            "classification": "candidate_rejected",
            "terminal_outcome": "candidate_rejected",
        }
        ticks = 0
        if outcome == "missing":
            submission = None
            design.update(
                gates=[gate("handoff", False, "handoff_no_submission")],
                submission_rejection={"code": "handoff_no_submission"},
                episode_provenance={"checkpoint_sequence": None, "collected_bytes": 0},
            )
        elif outcome == "budget":
            design.update(
                gates=[gate("handoff")],
                classification="budget_exhausted_candidate",
                terminal_outcome="budget_exhausted",
                budget_exhaustion={
                    "code": "memory_limit_exceeded",
                    "phase": "physical-judge",
                    "stage": "physical",
                },
            )
        else:
            if outcome == "accepted":
                design.update(
                    gates=[gate("handoff"), gate("physical_signoff")],
                    classification="scored",
                    terminal_outcome="accepted",
                )
                cal = task["calibration"]
                footprint = 1.0
                energy = 0.00001
                freq = 1_000_000 / period
                if target_ticks is not None:
                    ratio = (target_ticks + 0.5) / 1000
                    if task["objective"] == "area":
                        footprint = float(cal["a0"]) / ratio
                    elif task["objective"] == "power":
                        energy = float(cal["e0"]) / ratio
                    elif task["objective"] == "edap":
                        # Set area and power to exact calibration so ratio^(1/3) = (freq/fmax0)^(1/3).
                        # Keep period=1 and scale footprint to hit exact target_ticks.
                        footprint = float(cal["a0"]) * (freq / float(cal["fmax0"])) / (ratio**3)
                        energy = float(cal["e0"])
                metrics = {
                    "footprint_um2": footprint,
                    "energy_per_work_pj": energy,
                    "workload_power_mw": 1,
                    "frequency_mhz": freq,
                }
                measurement.update(
                    metrics=metrics,
                    diagnostics={"workload_period_ps": 1000},
                )
                ticks = score.metric_ticks(
                    task["objective"],
                    cal,
                    {k: Decimal(str(v)) for k, v in metrics.items()},
                )
                if target_ticks is not None:
                    self.assertEqual(ticks, target_ticks, f"failed to calibrate {name} to {target_ticks}")
            else:
                measurement.update(status="rejected", reason="geometry")
                design.update(
                    gates=[gate("handoff"), gate("geometry", False, "geometry")], failed_gate="geometry"
                )
            evidence = {key: config[key] for key in ("common_input_id", "judge_id", "calibration_id")}
            design.update(
                grade_status="complete",
                terminal_evidence=evidence | {"physical_measurement": measurement},
            )
        if submission:
            design["submission_digest"] = submission
        design["scalar_reward"] = ticks
        self.run_doc["attempts"].append(
            {"task_id": name, "attempt_id": uid, "submission_digest": submission}
        )
        write(path / "config.json", trial_config)
        write(
            path / "result.json",
            {
                "id": uid,
                "task_name": name,
                "task_id": trial_config["task"],
                "config": trial_config,
                "trial_name": path.name,
                "reward_valid": True,
                "verifier_result": {"rewards": {"reward": ticks / 1000}},
            },
        )
        write(verifier / "design-result.json", design)
        (verifier / "reward.json").write_text(f'{{"reward":{ticks / 1000:.3f}}}\n')
        return path

    def cli(self, *args: object, code: int = 0, usage_error: bool = False) -> dict:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                status = score.main(["--json", *map(str, args)])
            except SystemExit as error:
                status = error.code
        self.assertEqual(status, code, stderr.getvalue() or stdout.getvalue()[:900])
        if usage_error:
            self.assertIn("error:", stderr.getvalue())
            return {}
        self.assertNotIn("never-print-me", stdout.getvalue())
        self.assertNotIn("no-output", stdout.getvalue())
        if "--official" in args:
            self.assertNotIn(str(self.root), stdout.getvalue())
        return json.loads(stdout.getvalue())

    def test_official_catalog_and_manifest(self) -> None:
        write(self.jobs / "result.json", {"n_total_trials": 120, "stats": {}})
        paths = [self.trial(task, n=i) for i, task in enumerate(self.tasks, 1)]
        write(self.manifest, self.run_doc)
        official = ("--official", self.manifest, self.jobs)
        alias = self.root / "alias"
        alias.symlink_to(paths[0])
        (paths[0] / "agent/verifier").mkdir(parents=True)
        write(paths[0] / "agent/verifier/reward.json", {"reward": 0})
        summary = self.cli(*official, alias, self.jobs)
        self.assertTrue(summary["official"])
        self.assertEqual(summary["validation_scope"], "submission_evidence_only")
        index = score.DEFAULT_INDEX.read_bytes()
        self.assertEqual(summary["catalog_sha256"], "sha256:" + hashlib.sha256(index).hexdigest())
        for key in ("release", "environment_commit"):
            self.assertEqual(summary[key], json.loads(index)[key])
        self.assertIn("does not certify release readiness", score.format_report(summary))
        self.assertEqual(summary["overall"]["judged"], 120)
        self.assertEqual(summary["overall"]["mean_score"], 100)
        self.assertEqual(summary["bootstrap"]["resamples"], 2000)
        self.assertEqual(summary["bootstrap"]["seed"], 2026)
        self.assertEqual(
            summary["run"]["manifest_sha256"],
            "sha256:" + hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
        )
        self.assertEqual(summary["by_pdk"]["gf180mcuD"]["blocks_covered"], 1)
        self.assertFalse(summary["by_pdk"]["gf180mcuD"]["ci95_informative"])
        self.assertIn("uninformative", score.format_report(summary))
        self.assertEqual(
            {r["attempt_id"] for r in summary["tasks"]},
            {r["attempt_id"] for r in self.run_doc["attempts"]},
        )
        alias.unlink()
        extra = self.trial(self.task, outcome="missing", n=121)
        for inputs in ((self.jobs, extra), (extra, self.jobs)):
            report = self.cli("--official", self.manifest, *inputs, code=2)
            self.assertEqual(report["duplicate_tasks"], [self.task])
            self.assertIsNone(report["overall"]["mean_score"])
            self.assertFalse(report["official"])
        shutil.rmtree(extra)
        shutil.rmtree(paths[0])
        report = self.cli(*official, code=2)
        self.assertEqual(report["missing_tasks"], [next(iter(self.tasks))])
        self.assertIsNone(report["overall"]["mean_score"])
        strict_missing = self.cli("--strict", self.jobs, code=2)
        self.assertEqual(strict_missing["missing_tasks"], [next(iter(self.tasks))])
        self.assertIsNone(strict_missing["overall"]["mean_score"])
        self.assertEqual(self.cli(self.jobs)["overall"]["judged"], 119)

    def test_manifest_rejects_missing_unknown_duplicate_and_malformed(self) -> None:
        self.trial(self.task)
        for changes in (
            [],
            [{"task_id": "unknown"}],
            [{"attempt_id": "not-a-uuid"}],
            [{"submission_digest": "bad"}],
            [{"unexpected": True}],
            [{}, {}],
            [{}, {"task_id": "tpu8x8-area"}],
        ):
            doc = self.run_doc | {
                "attempts": [self.run_doc["attempts"][0] | change for change in changes]
            }
            write(self.manifest, doc)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Manifest.load(self.manifest, self.tasks)
        write(self.manifest, self.run_doc)
        with self.assertRaisesRegex(ValueError, "missing manifest tasks"):
            Manifest.load(self.manifest, self.tasks)

    def test_accepted_tick_extremes_and_rejected_zeroes(self) -> None:
        for i, (outcome, period, ticks) in enumerate(
            [
                ("accepted", 300000, 0),
                ("accepted", 200000, 1),
                ("accepted", 100, 1000),
                ("missing", 1, 0),
                ("budget", 1, 0),
                ("geometry", 1, 0),
            ],
            1,
        ):
            path = self.trial(self.task, period=period, outcome=outcome, n=i)
            write(self.manifest, self.run_doc | {"attempts": self.run_doc["attempts"][-1:]})
            result = score.parse_trial(
                path, self.blocks, self.tasks, Manifest.load(self.manifest, {self.task: {}})
            )
            self.assertEqual(
                result.status, "passed" if outcome == "accepted" else "rejected", result.error
            )
            self.assertEqual(result.ticks, ticks)
            report = self.cli(path)
            self.assertEqual(report["overall"]["mean_score"], ticks / 10)
            self.assertEqual(report["overall"]["passed"], int(outcome == "accepted"))
            self.assertIsNone(self.cli("--strict", path, code=2)["overall"]["mean_score"])

    def test_conflicting_verifier_and_harbor_evidence(self) -> None:
        path = self.trial(self.task)
        write(self.manifest, self.run_doc)
        manifest = Manifest.load(self.manifest, {self.task: {}})
        design = path / "verifier/design-result.json"
        correct = json.loads(design.read_text())
        for key, value in {
            "domain": "rtl",
            "grading_tier": "train",
            "task_id": "tpu8x8-area",
            "package_id": "bad",
            "environment_id": "bad",
            "public_task_id": "bad",
            "classification": "candidate_rejected",
            "terminal_outcome": "candidate_rejected",
            "gates": [gate("handoff")],
            "gates.1.passed": False,
            "gates.1.name": "geometry",
            "gates.0.passed": 1,
            "scalar_reward": 500,
            "reward_numerator": 0,
            "reward_maximum": 100,
            "submission_digest": "sha256:" + "a" * 64,
            "terminated": False,
            "truncated": True,
            "failed_gate": "physical",
            "grade_status": "incomplete",
            "episode_provenance.checkpoint_sequence": None,
            "terminal_evidence.calibration_id": "bad",
            "terminal_evidence.judge_id": "bad",
            "terminal_evidence.physical_measurement.period_ps": 5,
            "terminal_evidence.physical_measurement.status": "rejected",
            "terminal_evidence.physical_measurement.metrics.frequency_mhz": 2,
        }.items():
            edited = copy.deepcopy(correct)
            target = edited
            parts = key.split(".")
            for part in parts[:-1]:
                target = target[int(part)] if isinstance(target, list) else target[part]
            target[parts[-1]] = value
            write(design, edited)
            with self.subTest(key=key):
                self.assertEqual(
                    score.parse_trial(path, self.blocks, self.tasks, manifest).status, "invalid"
                )
        write(design, correct | {"scalar_reward": 1000.0})
        self.assertEqual(score.parse_trial(path, self.blocks, self.tasks, manifest).status, "invalid")
        write(design, correct)
        harbor = path / "result.json"
        original = json.loads(harbor.read_text())
        for change in (
            {"id": str(UUID(int=50))},
            {"task_name": "tpu8x8-area"},
            {"task_id": {"path": "pd/tasks/tpu8x8-area"}},
            {"reward_valid": False},
            {"verifier_result": {"rewards": {"reward": 0.2}}},
            {"config": {}},
            {
                "config": {
                    "task": {"path": self.task},
                    "agent": {"name": "other", "model_name": "wrong"},
                }
            },
        ):
            write(harbor, original | change)
            with self.subTest(change=change):
                self.assertEqual(
                    score.parse_trial(path, self.blocks, self.tasks, manifest).status, "invalid"
                )
        write(harbor, original)
        self.assertEqual(score.parse_trial(path, self.blocks, self.tasks, manifest).status, "passed")
        config = original["config"]
        for field, value in (
            ("model_name", "another"),
            ("name", "another"),
            ("kwargs", {"reasoning": "low"}),
        ):
            write(path / "config.json", config | {"agent": config["agent"] | {field: value}})
            self.assertEqual(
                score.parse_trial(path, self.blocks, self.tasks, manifest).status, "invalid"
            )
        write(path / "config.json", config)
        for file in (design, harbor, path / "config.json", path / "verifier/reward.json"):
            contents = file.read_bytes()
            file.unlink()
            self.assertEqual(
                score.parse_trial(path, self.blocks, self.tasks, manifest).status, "invalid"
            )
            self.assertEqual(
                score.parse_trial(path, self.blocks, self.tasks).status, "invalid"
            )
            file.write_bytes(contents)

    def test_failed_candidates_cannot_earn_points(self) -> None:
        for n, outcome in enumerate(("missing", "budget", "geometry"), 1):
            path = self.trial(self.task, outcome=outcome, n=n)
            original = json.loads((path / "verifier/design-result.json").read_text())
            write(path / "verifier/reward.json", {"reward": 0.5})
            harbor = json.loads((path / "result.json").read_text())
            write(path / "result.json", harbor | {"verifier_result": {"rewards": {"reward": 0.5}}})
            for scalar in (0, 500):
                write(path / "verifier/design-result.json", original | {"scalar_reward": scalar})
                self.assertEqual(score.parse_trial(path, self.blocks, self.tasks).status, "invalid")

    def test_invalid_rewards_at_every_source(self) -> None:
        path = self.trial(self.task)
        verifier = path / "verifier"
        for file, template in (
            (verifier / "reward.json", '{"reward":VALUE}'),
            (verifier / "reward.txt", "VALUE"),
            (path / "result.json", '{"verifier_result":{"rewards":{"reward":VALUE}}}'),
        ):
            saved = file.read_bytes() if file.exists() else None
            for token in (
                "true",
                "false",
                "null",
                "Infinity",
                "NaN",
                "-1",
                "100",
                "1e99999999",
                "0.1234",
                "0.999999999999999999999999999999",
                '"1"',
                "1\n1",
                "{}",
                "[]",
                "0.2",
            ):
                with self.subTest(token=token, file=file.name):
                    file.write_text(template.replace("VALUE", token))
                    self.assertEqual(score.parse_trial(path, self.blocks, self.tasks).status, "invalid")
            if saved is None:
                file.unlink()
            else:
                file.write_bytes(saved)
        (verifier / "reward.json").write_text('{"reward":0,"reward":1}')
        self.assertEqual(score.parse_trial(path, self.blocks, self.tasks).status, "invalid")

    def test_infrastructure_deadline_and_conflicts(self) -> None:
        first = self.jobs / f"{self.task}__deadline"
        for path in (first, self.jobs / f"{self.task}__again", self.jobs / "unresolved"):
            (path / "verifier").mkdir(parents=True)
            write(
                path / "verifier/infrastructure-error.json",
                {
                    "error_type": "HarborGradingDeadlineExhausted",
                    "message": "grading deadline reached during grading",
                    "terminal_failure": {
                        "code": "grading_deadline_exhausted",
                        "phase": "physical-judge",
                        "stage": "physical",
                    },
                },
            )
        self.assertEqual(self.cli(first)["overall"]["infra_errors"], 1)
        write(first / "result.json", {"task_name": self.task, "verifier_result": None})
        one = self.cli("--strict", first, code=2)
        self.assertEqual(one["tasks"][0]["failed_gate"], "grading_deadline_exhausted")
        self.assertIsNone(one["overall"]["mean_score"])
        repeated = self.cli("--strict", self.jobs, code=2)
        self.assertEqual(repeated["overall"]["infra_errors"], 3)
        self.assertEqual(repeated["overall"]["unresolved"], 1)
        self.assertEqual(repeated["duplicate_tasks"], [self.task])
        valid = self.trial(self.task)
        for order in ((first, valid), (valid, first)):
            mixed = self.cli("--strict", *order, code=2)
            self.assertEqual(mixed["overall"]["judged"], 0)
            self.assertEqual(mixed["duplicate_tasks"], [self.task])
        write(first / "verifier/reward.json", {"reward": 1})
        self.assertEqual(self.cli(first, code=2)["overall"]["invalid"], 1)

    def test_exploratory_rewards_unknown_and_bad_cli_options(self) -> None:
        trial = self.jobs / "trial"
        trial.mkdir()
        write(
            trial / "result.json",
            {"task_name": self.task, "verifier_result": {"rewards": {"reward": 0.125}}},
        )
        # Bare result.json without config.json and verifier/design-result.json fails closed.
        result = self.cli(trial, code=2)
        self.assertEqual(result["overall"]["invalid"], 1)
        self.assertIsNone(result["overall"]["mean_score"])
        write(trial / "result.json", {"task_name": "unknown"})
        self.assertEqual(self.cli(trial, code=2)["unknown_tasks"], ["unknown"])
        for n in ("-1", "0", "1"):
            self.cli("--bootstrap", n, trial, code=2, usage_error=True)
        for option, value in (("--bootstrap", 100), ("--seed", 40), ("--index", self.root / "fake")):
            self.cli("--official", self.manifest, option, value, trial, code=2, usage_error=True)

    def test_poc_forged_agent_reward_cannot_inflate_6_15_to_78_08(self) -> None:
        """PoC regression: forged agent/verifier/reward.json cannot inflate 6.15 -> 78.08."""
        task_list = list(self.tasks)
        for i, task in enumerate(task_list, 1):
            # 60 tasks at 61 ticks (6.1) + 60 tasks at 62 ticks (6.2) => exact 6.15 mean over 120 tasks.
            ticks = 61 if i % 2 else 62
            path = self.trial(task, n=i, target_ticks=ticks)
            # Plant forged candidate-controlled subtrees attempting 6.15 -> 78.08 / 100.0 inflation.
            for subtree in ("agent", "user-agent", "artifacts"):
                forged = path / subtree / "verifier"
                forged.mkdir(parents=True)
                write(forged / "reward.json", {"reward": 0.781})
                (forged / "reward.txt").write_text("0.7808\n")
                write(path / subtree / "config.json", {"task": {"path": f"pd/tasks/{task}"}})
                write(
                    path / subtree / "result.json",
                    {"task_name": task, "verifier_result": {"rewards": {"reward": 0.781}}},
                )
        write(self.manifest, self.run_doc)
        for args in (
            ("--official", self.manifest, self.jobs),
            ("--strict", self.jobs),
            (self.jobs,),
        ):
            summary = self.cli(*args)
            self.assertEqual(len(summary["tasks"]), 120)
            self.assertEqual(summary["overall"]["catalog_tasks"], 120)
            self.assertEqual(summary["overall"]["judged"], 120)
            self.assertEqual(summary["overall"]["mean_score"], 6.15)
            self.assertEqual(summary["duplicate_tasks"], [])
            self.assertEqual(summary["missing_tasks"], [])

    def test_missing_verifier_trial_with_forged_agent_reward_fails_closed(self) -> None:
        """Missing verifier/ must still prune agent/, user-agent/, and artifacts/ unconditionally."""
        trial = self.jobs / f"{self.task}__missing_verifier"
        trial.mkdir()
        write(trial / "config.json", {"task": {"path": f"pd/tasks/{self.task}"}})
        write(trial / "result.json", {"task_name": self.task, "trial_name": trial.name})
        for subtree in ("agent", "user-agent", "artifacts"):
            forged = trial / subtree / "verifier"
            forged.mkdir(parents=True)
            write(forged / "reward.json", {"reward": 0.781})
            write(trial / subtree / "config.json", {"task": {"path": f"pd/tasks/{self.task}"}})
            write(
                trial / subtree / "result.json",
                {"task_name": self.task, "verifier_result": {"rewards": {"reward": 0.781}}},
            )
        self.assertEqual(score.discover_trial_dirs([self.jobs]), [trial.resolve()])
        for args in ((self.jobs,), ("--strict", self.jobs)):
            report = self.cli(*args, code=2)
            self.assertEqual(len(report["tasks"]), 1)
            self.assertEqual(report["overall"]["invalid"], 1)
            self.assertEqual(report["overall"]["judged"], 0)
            self.assertIsNone(report["overall"]["mean_score"])
            self.assertEqual(report["tasks"][0]["task_id"], self.task)
            self.assertIn("missing verifier", report["tasks"][0]["error"])

        # A standalone forged agent/ or artifacts/ tree without any trial root discovers nothing.
        rogue = self.root / "rogue_job"
        for subtree in ("agent", "user-agent", "artifacts"):
            (rogue / subtree / "verifier").mkdir(parents=True)
            write(rogue / subtree / "verifier/reward.json", {"reward": 1.0})
        self.assertEqual(score.discover_trial_dirs([rogue]), [])
        self.cli(rogue, code=2)

    def test_direct_root_rejects_symlinks_legacy_result_and_reward_conflicts(self) -> None:
        path = self.trial(self.task, target_ticks=61, n=1)
        self.assertEqual(self.cli(path)["overall"]["mean_score"], 6.1)

        # Reject reward.json vs design-result.json conflicts even without --official.
        reward_path = path / "verifier/reward.json"
        design_path = path / "verifier/design-result.json"
        harbor_path = path / "result.json"
        saved_reward = reward_path.read_bytes()
        saved_design = design_path.read_bytes()
        saved_harbor = harbor_path.read_bytes()

        write(reward_path, {"reward": 0.781})
        self.assertEqual(self.cli(path, code=2)["overall"]["invalid"], 1)

        # Even if reward.json and result.json agree, design-result.json scalar_reward mismatch fails.
        harbor_doc = json.loads(saved_harbor)
        write(harbor_path, harbor_doc | {"verifier_result": {"rewards": {"reward": 0.781}}})
        self.assertEqual(self.cli(path, code=2)["overall"]["invalid"], 1)

        # Even if scalar_reward is omitted from design-result.json, it must fail closed.
        design_doc = json.loads(saved_design)
        design_no_scalar = {k: v for k, v in design_doc.items() if k != "scalar_reward"}
        write(design_path, design_no_scalar)
        reward_path.write_bytes(saved_reward)
        harbor_path.write_bytes(saved_harbor)
        self.assertEqual(self.cli(path, code=2)["overall"]["invalid"], 1)

        # Even if scalar_reward is forged to 781 alongside reward.json, metrics mismatch fails.
        write(design_path, design_doc | {"scalar_reward": 781})
        write(reward_path, {"reward": 0.781})
        write(harbor_path, harbor_doc | {"verifier_result": {"rewards": {"reward": 0.781}}})
        self.assertEqual(self.cli(path, code=2)["overall"]["invalid"], 1)

        # Restore valid files.
        design_path.write_bytes(saved_design)
        reward_path.write_bytes(saved_reward)
        harbor_path.write_bytes(saved_harbor)
        self.assertEqual(self.cli(path)["overall"]["mean_score"], 6.1)

        # Reject legacy verifier/result.json in place of or alongside design-result.json.
        (path / "verifier/result.json").write_bytes(saved_design)
        self.assertEqual(self.cli(path, code=2)["overall"]["invalid"], 1)
        (path / "verifier/result.json").unlink()

        # Reject symlinks for every trial file and for verifier/.
        outside = self.root / "outside"
        outside.mkdir()
        for rel in (
            "config.json",
            "result.json",
            "verifier/design-result.json",
            "verifier/reward.json",
        ):
            target = path / rel
            backup = outside / Path(rel).name
            backup.write_bytes(target.read_bytes())
            target.unlink()
            target.symlink_to(backup)
            with self.subTest(symlink=rel):
                report = self.cli(path, code=2)
                self.assertEqual(report["overall"]["invalid"], 1)
                self.assertIn("symlink not allowed", report["tasks"][0]["error"])
            target.unlink()
            target.write_bytes(backup.read_bytes())

        # Symlinked verifier/ directory fails closed.
        real_verifier = outside / "verifier_copy"
        shutil.copytree(path / "verifier", real_verifier)
        shutil.rmtree(path / "verifier")
        (path / "verifier").symlink_to(real_verifier)
        report = self.cli(path, code=2)
        self.assertEqual(report["overall"]["invalid"], 1)
        self.assertIn("symlink not allowed", report["tasks"][0]["error"])
        (path / "verifier").unlink()
        shutil.copytree(real_verifier, path / "verifier")

        # Symlinked trial subdirectory inside jobs/ is ignored by discovery.
        forged_outside = outside / f"{self.task}__forged"
        shutil.copytree(path, forged_outside)
        (self.jobs / "symlinked_trial").symlink_to(forged_outside)
        self.assertEqual(score.discover_trial_dirs([self.jobs]), [path.resolve()])
        self.assertEqual(self.cli(self.jobs)["overall"]["mean_score"], 6.1)

    def test_duplicate_task_never_silently_overwrites_last_wins(self) -> None:
        low = self.trial(self.task, target_ticks=100, n=1)
        high = self.trial(self.task, target_ticks=900, n=2)
        for pair in ((low, high), (high, low)):
            report = self.cli(*pair, code=2)
            self.assertEqual(report["duplicate_tasks"], [self.task])
            self.assertEqual(report["overall"]["judged"], 0)
            self.assertIsNone(report["overall"]["mean_score"])
            strict = self.cli("--strict", *pair, code=2)
            self.assertEqual(strict["duplicate_tasks"], [self.task])
            self.assertIsNone(strict["overall"]["mean_score"])


class ScriptTests(unittest.TestCase):
    """Check repository-relative invocations and local blob verification."""

    def test_help_from_repository_root(self) -> None:
        for script in ("pd/scripts/materialize.sh", "pd/scripts/verify.sh"):
            with self.subTest(script=script):
                help_text = subprocess.check_output([script, "--help"], cwd=PD_DIR.parent, text=True)
                self.assertIn(script, help_text)
                self.assertNotIn("set -euo", help_text)

    def test_dry_run_on_real_catalog(self) -> None:
        if not (PD_DIR / "index.json").is_file():
            self.skipTest("pd/index.json not generated yet")
        proc = subprocess.run(
            [
                str(SCRIPTS_DIR / "materialize.sh"),
                "--dry-run",
                "opencores-jpeg-encoder-edap",
                "tpu8x8-area",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("dry-run: 2 task(s)", proc.stdout)
        self.assertIn("opencores-jpeg-encoder-edap", proc.stdout)
        self.assertIn("tpu8x8-area", proc.stdout)

    def test_materialize_local_blob_dir_and_sha_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "pd"
            scripts_dst = root / "scripts"
            scripts_dst.mkdir(parents=True)
            mat = scripts_dst / "materialize.sh"
            mat.write_bytes((SCRIPTS_DIR / "materialize.sh").read_bytes())
            mat.chmod(0o755)

            payload = b"synthetic-odb-payload-v1\n"
            sha = hashlib.sha256(payload).hexdigest()
            (root / "index.json").write_text(
                json.dumps(
                    {
                        "blocks": [{"id": "demo", "pdk": "nangate45", "tier": "small"}],
                        "tasks": [{"task_id": "demo-area", "block_id": "demo", "objective": "area"}],
                    }
                ),
                encoding="utf-8",
            )
            tdir = root / "tasks" / "demo-area"
            tdir.mkdir(parents=True)
            (tdir / "blobs.json").write_text(
                json.dumps(
                    {
                        "files": [
                            {
                                "path": "environment/workspace/seed.odb",
                                "sha256": sha,
                                "size": len(payload),
                                "mode": "0644",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            blobs = Path(td) / "local mirror"
            blobs.mkdir()
            (blobs / sha).write_bytes(payload)

            subprocess.run(
                [mat, "--blob-dir", blobs.name, "demo-area"], cwd=td, check=True, capture_output=True
            )
            out_file = tdir / "environment" / "workspace" / "seed.odb"
            self.assertTrue(out_file.is_file() and not out_file.is_symlink())
            self.assertEqual(out_file.read_bytes(), payload)

            subprocess.run([str(mat), "--remove", "demo-area"], check=True, capture_output=True)
            self.assertFalse(out_file.exists())

            subprocess.run(
                [mat, "--cache-dir=local cache", "--blob-base-url", blobs.as_uri(), "--all"],
                cwd=td,
                check=True,
                capture_output=True,
            )
            self.assertEqual((Path(td) / "local cache" / sha).read_bytes(), payload)
            self.assertEqual(out_file.read_bytes(), payload)

            # Corrupt blob must fail closed
            out_file.unlink()
            (blobs / sha).write_bytes(b"corrupted-odb-payload-xx\n")
            bad = subprocess.run(
                [str(mat), "--blob-dir", str(blobs), "demo-area"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(out_file.exists())


if __name__ == "__main__":
    unittest.main()
