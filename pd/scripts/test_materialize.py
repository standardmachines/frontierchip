#!/usr/bin/env python3
"""Exercise dataset revision selection and verified downloads without network access."""

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class DownloadTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pd = self.root / "pd"
        self.script = self.pd / "scripts/materialize.sh"
        self.script.parent.mkdir(parents=True)
        shutil.copy(Path(__file__).with_name("materialize.sh"), self.script)
        self.task = self.pd / "tasks/demo-area"
        self.task.mkdir(parents=True)
        self.payload = b"design"
        self.digest = hashlib.sha256(self.payload).hexdigest()
        self.destination = self.task / "inputs/demo.odb"
        record = {"path": "inputs/demo.odb", "size": len(self.payload), "sha256": self.digest}
        (self.task / "blobs.json").write_text(json.dumps({"files": [record]}))

    def catalog(self, url: str) -> None:
        index = {
            "blocks": [{"id": "demo", "tier": "small", "pdk": "demo-pdk"}],
            "tasks": [{"task_id": "demo-area", "block_id": "demo"}],
            "blob_store": {"default_base_url": url},
        }
        (self.pd / "index.json").write_text(json.dumps(index))

    def invoke(self, *args: str, status: int = 0) -> str:
        result = subprocess.run(
            ["pd/scripts/materialize.sh", *args], cwd=self.root, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stderr if status else result.stdout

    def test_revision_replaces_only_the_catalog_ref(self) -> None:
        dataset = "https://huggingface.co/datasets/example/designs/resolve/"
        commit = "abcd" * 10
        for ref in ("main", "12" * 20):
            with self.subTest(ref=ref):
                url = f"{dataset}{ref}/blobs/sha256"
                self.catalog(url)
                self.assertIn(url, self.invoke("--dry-run", "--all"))
                preview = self.invoke("--revision", commit.upper(), "--dry-run", "--all")
                self.assertIn(f"{dataset}{commit}/blobs/sha256", preview)
        self.assertFalse((self.pd / ".blob-cache").exists())
        self.assertFalse(self.destination.exists())

    def test_rejects_invalid_or_ambiguous_revision(self) -> None:
        self.catalog("https://huggingface.co/datasets/example/designs/resolve/main/blobs/sha256")
        for ref in ("", "main", "a" * 39, "a" * 41, "z" * 40, "../other"):
            with self.subTest(ref=ref):
                error = self.invoke("--dry-run", "--all", f"--revision={ref}", status=2)
                self.assertIn("40-hex-digit", error)
        for option in ("--blob-dir=.", "--blob-base-url=file:///mirror"):
            with self.subTest(option=option):
                error = self.invoke("--dry-run", "--all", "--revision", "a" * 40, option, status=2)
                self.assertIn("not allowed", error)
        self.catalog("file:///mirror")
        error = self.invoke("--dry-run", "--all", "--revision", "a" * 40, status=2)
        self.assertIn("Hugging Face dataset URL", error)

    def test_catalog_download_verifies_bytes_before_cache_and_reuse(self) -> None:
        mirror = self.root / "mirror"
        mirror.mkdir()
        self.catalog(mirror.as_uri())
        source = mirror / self.digest
        cache = self.pd / ".blob-cache/sha256"
        source.write_bytes(self.payload)
        self.invoke("--tier", "small", "--pdk=demo-pdk")
        self.assertEqual(self.destination.read_bytes(), self.payload)
        cached = cache / self.digest
        self.assertEqual(cached.read_bytes(), self.payload)
        self.invoke("--remove", "--all")
        source.unlink()
        self.invoke("--block", "demo")
        self.assertEqual(self.destination.read_bytes(), self.payload)
        self.invoke("--remove", "--all")
        cached.write_bytes(b"broken")
        source.write_bytes(b"broken")
        error = self.invoke("demo-area", status=1)
        self.assertIn("failed verification", error)
        self.assertFalse(self.destination.exists())
        self.assertEqual(list(cache.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
