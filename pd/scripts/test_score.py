#!/usr/bin/env python3
"""Exercise FrontierChip PD scoring and command-line paths offline."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
PD_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import score  # noqa: E402


class ScoreFormulaTests(unittest.TestCase):
    """Verify exact 0-100 physical roofline bound scoring across all four objectives."""

    def test_fmax_power_area_edap(self) -> None:
        # Matches certified OpenCores JPEG Encoder bounds (a0=77238.7, e0=1992.88, fmax0=3687.7)
        s_fmax = score.score_from_metrics("fmax", fmax_mhz=1843.85, fmax0_mhz=3687.7)
        self.assertAlmostEqual(s_fmax, 50.0, places=2)

        s_power = score.score_from_metrics("power", energy_per_work_pj=3985.76, e0_pj_per_work=1992.88)
        self.assertAlmostEqual(s_power, 50.0, places=2)

        s_area = score.score_from_metrics("area", area_um2=154477.4, a0_um2=77238.7)
        self.assertAlmostEqual(s_area, 50.0, places=2)

        s_edap = score.score_from_metrics(
            "edap",
            a0_um2=77238.7,
            e0_pj_per_work=1992.88,
            fmax0_mhz=3687.7,
            area_um2=99705.31,
            energy_per_work_pj=8998.43,
            fmax_mhz=883.392,
        )
        self.assertAlmostEqual(s_edap, 34.51, places=2)

    def test_clamping_at_100(self) -> None:
        self.assertEqual(score.score_from_metrics("fmax", fmax_mhz=5000.0, fmax0_mhz=3000.0), 100.0)
        self.assertEqual(score.score_from_metrics("area", area_um2=50.0, a0_um2=100.0), 100.0)
        self.assertEqual(score.score_from_metrics("power", energy_per_work_pj=10.0, e0_pj_per_work=20.0), 100.0)

    def test_invalid_inputs_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            score.score_from_metrics("fmax", fmax_mhz=0.0, fmax0_mhz=1000.0)
        with self.assertRaises(ValueError):
            score.score_from_metrics("unknown", fmax_mhz=100.0, fmax0_mhz=1000.0)


class ScoreCliAndBootstrapTests(unittest.TestCase):
    """Verify Harbor trial parsing, infra-fault isolation, and block-clustered CIs."""

    def _make_fake_index(self, tmp: Path) -> Path:
        idx = {
            "blocks": [
                {"id": "opencores-jpeg-encoder", "pdk": "nangate45", "tier": "small"},
                {"id": "tpu8x8", "pdk": "ihp-sg13g2", "tier": "small"},
            ],
            "tasks": [
                {"task_id": "opencores-jpeg-encoder-fmax", "block_id": "opencores-jpeg-encoder", "objective": "fmax"},
                {"task_id": "opencores-jpeg-encoder-edap", "block_id": "opencores-jpeg-encoder", "objective": "edap"},
                {"task_id": "tpu8x8-area", "block_id": "tpu8x8", "objective": "area"},
                {"task_id": "tpu8x8-power", "block_id": "tpu8x8", "objective": "power"},
            ],
        }
        p = tmp / "index.json"
        p.write_text(json.dumps(idx), encoding="utf-8")
        return p

    def test_job_dir_scoring_and_infra_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            idx_path = self._make_fake_index(root)
            jobs = root / "jobs"

            # 1. Clean pass (Harbor verifier/reward.json + design-result.json: 0.345 -> 34.5)
            t1 = jobs / "opencores-jpeg-encoder-edap__abc123"
            (t1 / "verifier").mkdir(parents=True)
            (t1 / "verifier" / "reward.json").write_text('{"reward":0.345}\n', encoding="utf-8")
            (t1 / "verifier" / "design-result.json").write_text(
                json.dumps({"task_id": "opencores-jpeg-encoder-edap", "classification": "passed"}),
                encoding="utf-8",
            )

            # 2. Deterministic gate rejection (reward 0.0 -> 0.0)
            t2 = jobs / "tpu8x8-area__def456"
            (t2 / "verifier").mkdir(parents=True)
            (t2 / "verifier" / "reward.txt").write_text("0.0\n", encoding="utf-8")
            (t2 / "verifier" / "result.json").write_text(
                json.dumps({
                    "task_id": "tpu8x8-area",
                    "classification": "candidate_rejected",
                    "gates": [{"name": "handoff", "passed": False, "reason": "missing_checkpoint"}],
                }),
                encoding="utf-8",
            )

            # 3. Infrastructure error (missing reward.txt + verifier_fault) -> excluded from mean
            t3 = jobs / "tpu8x8-power__ghi789"
            (t3 / "verifier").mkdir(parents=True)
            (t3 / "verifier" / "result.json").write_text(
                json.dumps({"task_id": "tpu8x8-power", "classification": "infrastructure_error"}),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "score.py"), "--index", str(idx_path), "--json", str(jobs)],
                capture_output=True,
                text=True,
                check=True,
            )
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["suite"], "frontierchip-pd-v1.0")
            ov = summary["overall"]
            self.assertEqual(ov["judged"], 2)
            self.assertEqual(ov["passed"], 1)
            self.assertEqual(ov["rejected"], 1)
            self.assertEqual(ov["infra_errors"], 1)
            self.assertAlmostEqual(ov["mean_score"], 17.25, places=2)
            self.assertEqual(summary["infra_error_tasks"], ["tpu8x8-power"])
            self.assertIsNotNone(ov["ci95_low"])
            self.assertLessEqual(ov["ci95_low"], ov["mean_score"])
            self.assertGreaterEqual(ov["ci95_high"], ov["mean_score"])

            # --strict exits non-zero when infra errors exist
            strict_proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "score.py"), "--index", str(idx_path), "--strict", str(jobs)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(strict_proc.returncode, 2)
            self.assertIn("FrontierChip PD v1.0 Score Summary", strict_proc.stdout)


class ScriptTests(unittest.TestCase):
    """Check repository-relative invocations and local blob verification."""

    def test_help_from_repository_root(self) -> None:
        for script in ("pd/scripts/materialize.sh", "pd/scripts/verify.sh"):
            with self.subTest(script=script):
                help_text = subprocess.check_output(
                    [script, "--help"], cwd=PD_DIR.parent, text=True
                )
                self.assertIn(script, help_text)
                self.assertNotIn("set -euo", help_text)

    def test_dry_run_on_real_catalog(self) -> None:
        if not (PD_DIR / "index.json").is_file():
            self.skipTest("pd/index.json not generated yet")
        proc = subprocess.run(
            [str(SCRIPTS_DIR / "materialize.sh"), "--dry-run", "opencores-jpeg-encoder-edap", "tpu8x8-area"],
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
                json.dumps({
                    "blocks": [{"id": "demo", "pdk": "nangate45", "tier": "small"}],
                    "tasks": [{"task_id": "demo-area", "block_id": "demo", "objective": "area"}],
                }),
                encoding="utf-8",
            )
            tdir = root / "tasks" / "demo-area"
            tdir.mkdir(parents=True)
            (tdir / "blobs.json").write_text(
                json.dumps({"files": [{"path": "environment/workspace/seed.odb", "sha256": sha, "size": len(payload), "mode": "0644"}]}),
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
                cwd=td, check=True, capture_output=True,
            )
            self.assertEqual((Path(td) / "local cache" / sha).read_bytes(), payload)
            self.assertEqual(out_file.read_bytes(), payload)

            # Corrupt blob must fail closed
            out_file.unlink()
            (blobs / sha).write_bytes(b"corrupted-odb-payload-xx\n")
            bad = subprocess.run([str(mat), "--blob-dir", str(blobs), "demo-area"], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(out_file.exists())


if __name__ == "__main__":
    unittest.main()
