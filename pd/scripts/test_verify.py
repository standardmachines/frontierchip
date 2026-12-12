#!/usr/bin/env python3
"""Check PD catalog and seal integrity in a private, unmaterialized checkout."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PD = Path(__file__).resolve().parents[1]
FIXED = "riscboy-180-power"
VARIABLE = "verigpu-four-core-edap"
OTBN = "opentitan-otbn-area"


class VerifyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.index = json.loads((PD / "index.json").read_bytes())
        for row in cls.index["tasks"]:
            (cls.root / "tasks" / row["task_id"]).mkdir(parents=True)
        # Copy only committed bytes. These tests never require downloads or copy hydrated inputs.
        prefixes = tuple(f"tasks/{task}/" for task in (FIXED, VARIABLE, OTBN))
        for line in (PD / "SHA256SUMS").read_text().splitlines():
            name = line[66:]
            if (
                name.startswith(prefixes)
                or name.startswith("licenses/")
                or name in ("RELEASE", "index.json", "scripts/verify.sh")
            ):
                (cls.root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(PD / name, cls.root / name)
        shutil.copy(PD / "SHA256SUMS", cls.root)

    def failures(self, *tasks: str) -> str:
        result = subprocess.run(
            ["bash", "scripts/verify.sh", *tasks],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def replace(self, name: str, data: bytes) -> None:
        path = self.root / name
        self.addCleanup(path.write_bytes, path.read_bytes())
        path.write_bytes(data)

    def mutate_index(self, task: str, **changes) -> str:
        doc = json.loads((PD / "index.json").read_bytes())
        row = next(item for item in doc["tasks"] if item["task_id"] == task)
        row.update(changes)
        self.replace("index.json", json.dumps(doc).encode())
        return self.failures(task)

    def test_unmaterialized_tasks_pass_metadata_checks(self) -> None:
        tasks = (FIXED, VARIABLE, OTBN)
        errors = self.failures(*tasks)
        self.assertEqual(errors.count("FAIL:"), len(tasks), errors)
        self.assertEqual(errors.count("blobs not materialized"), len(tasks), errors)

    def test_closure_and_nominal_replay(self) -> None:
        rows = {row["task_id"]: row for row in self.index["tasks"]}
        for task, key, closure, replay in (
            (FIXED, "target_period_fs", 41_666_667, 41_667_000),
            (VARIABLE, "default_period_fs", 1_200_000, 1_200_000),
            ("quadrocket-cluster-area", "target_period_fs", 10_000_000, 10_000_000),
            ("quadrocket-cluster-fmax", "default_period_fs", 2_000_000, 2_000_000),
        ):
            self.assertEqual(rows[task][key], closure)
            self.assertEqual(rows[task]["nominal_replay_period_fs"], replay)
        self.assertIn(
            "target_period_fs mismatch", self.mutate_index(FIXED, target_period_fs=41_667_000)
        )
        self.assertIn(
            "nominal_replay_period_fs mismatch",
            self.mutate_index(FIXED, nominal_replay_period_fs=41_666_667),
        )
        self.assertIn(
            "default_period_fs mismatch", self.mutate_index(VARIABLE, default_period_fs=3_000_000)
        )
        self.assertIn(
            "expected clock fields", self.mutate_index(VARIABLE, target_period_fs=1_200_000)
        )

    def test_identity_counts_and_calibration_match_export(self) -> None:
        for key in (
            "tier",
            "block_id",
            "pdk",
            "objective",
            "export_id",
            "calibration_id",
            "package_id",
            "route_recipe",
            "blob_count",
            "logical_blob_bytes",
        ):
            with self.subTest(field=key):
                self.assertIn(key + " mismatch", self.mutate_index(FIXED, **{key: "wrong"}))
        wrong = {"kind": "physical_bounds", "e0": 0.001}
        self.assertIn("calibration mismatch", self.mutate_index(FIXED, calibration=wrong))

    def test_missing_or_misdirected_licenses(self) -> None:
        doc = json.loads((PD / "index.json").read_bytes())
        block = next(b for b in doc["blocks"] if b["id"] == "riscboy-180")
        block["license_file"] = "licenses/missing"
        self.replace("index.json", json.dumps(doc).encode())
        self.assertIn("license_file absent from task seal", self.failures(FIXED))
        block["license_root"] = "unknown"
        self.replace("index.json", json.dumps(doc).encode())
        self.assertIn("unknown license_root", self.failures(FIXED))
        self.replace("licenses/opentitan.txt", b"incorrect notice")
        self.assertIn("mismatched pd license_file", self.failures(OTBN))

    def test_unmaterialized_blob_manifest_matches_seal(self) -> None:
        name = f"tasks/{FIXED}/blobs.json"
        for key, value in (
            ("mode", "0755"),
            ("size", 1),
            ("sha256", "0" * 64),
            ("path", "../outside"),
        ):
            with self.subTest(field=key):
                doc = json.loads((PD / name).read_bytes())
                entry = next(item for item in doc["files"] if item[key] != value)
                entry[key] = value
                self.replace(name, json.dumps(doc).encode())
                message = "invalid path" if key == "path" else "blobs.json vs seal"
                self.assertIn(message, self.failures(FIXED))
        doc = json.loads((PD / name).read_bytes())
        entry = doc["files"].pop()
        self.replace(name, json.dumps(doc).encode())
        self.assertIn("task seal must cover", self.failures(FIXED))
        doc["files"].extend([entry, entry])
        self.replace(name, json.dumps(doc).encode())
        self.assertIn("duplicate path", self.failures(FIXED))

    def test_summary_and_unique_blocks(self) -> None:
        doc = json.loads((PD / "index.json").read_bytes())
        doc["summary"]["tiers"]["small"] += 1
        self.replace("index.json", json.dumps(doc).encode())
        self.assertIn("tiers mismatch", self.failures(FIXED))
        doc["blocks"][0] = doc["blocks"][1]
        self.replace("index.json", json.dumps(doc).encode())
        self.assertIn("30 unique blocks", self.failures(FIXED))

    def test_rejects_added_directory_and_file_symlinks_in_task(self) -> None:
        external = tempfile.TemporaryDirectory()
        self.addCleanup(external.cleanup)
        ext_dir = Path(external.name)
        ext_file = ext_dir / "payload.txt"
        ext_file.write_text("outside")

        dir_link = self.root / "tasks" / FIXED / "evil_dir_link"
        dir_link.symlink_to(ext_dir)
        self.addCleanup(lambda: dir_link.unlink(missing_ok=True))
        self.assertIn(f"symlink not allowed: tasks/{FIXED}/evil_dir_link", self.failures(FIXED))
        dir_link.unlink()

        file_link = self.root / "tasks" / FIXED / "evil_file_link"
        file_link.symlink_to(ext_file)
        self.addCleanup(lambda: file_link.unlink(missing_ok=True))
        self.assertIn(f"symlink not allowed: tasks/{FIXED}/evil_file_link", self.failures(FIXED))
        file_link.unlink()

        manifest = self.root / "tasks" / FIXED / "harbor-portable.json"
        saved = manifest.read_bytes()
        copy = ext_dir / "harbor-portable.json"
        copy.write_bytes(saved)
        manifest.unlink()
        manifest.symlink_to(copy)
        try:
            err = self.failures(FIXED)
            self.assertIn(f"symlink not allowed: tasks/{FIXED}/harbor-portable.json", err)
        finally:
            manifest.unlink(missing_ok=True)
            manifest.write_bytes(saved)

    def test_rejects_unexpected_empty_directories_in_task_and_root(self) -> None:
        for rel in (
            f"tasks/{FIXED}/unexpected_empty",
            f"tasks/{FIXED}/environment/unexpected_nested_empty",
        ):
            extra_dir = self.root / rel
            extra_dir.mkdir(mode=0o755)
            try:
                self.assertIn(f"unexpected directory: {rel}", self.failures(FIXED))
            finally:
                extra_dir.rmdir()

        top_empty = self.root / "unexpected_top_empty"
        top_empty.mkdir(mode=0o755)
        top_link = self.root / "scripts" / "evil_dir_link"
        top_link.symlink_to(self.root / "licenses")
        try:
            err = self.failures("--all")
            self.assertIn("unexpected directory: unexpected_top_empty", err)
            self.assertIn("symlink not allowed: scripts/evil_dir_link", err)
        finally:
            top_link.unlink(missing_ok=True)
            top_empty.rmdir()


if __name__ == "__main__":
    unittest.main()
