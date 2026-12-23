#!/usr/bin/env python3
"""Check that the services a task run depends on still serve what this repository pins.

Covers every blob on Hugging Face, the agent image on GHCR, and the hosted grader's
release and task list. Needs no credentials.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

PD = Path(__file__).resolve().parents[1]
GRADER_META = "https://api.frontierchip.standardmachines.com/v1/meta"
MANIFEST_TYPES = ", ".join(
    f"application/vnd.{kind}+json"
    for kind in (
        "oci.image.index.v1",
        "oci.image.manifest.v1",
        "docker.distribution.manifest.list.v2",
        "docker.distribution.manifest.v2",
    )
)


class KeepRedirect(urllib.request.HTTPRedirectHandler):
    """Leave redirects unfollowed. Hugging Face puts the blob digest on the first reply."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def fetch(
    url: str, *, method: str = "GET", headers: dict[str, str] | None = None, follow: bool = True
) -> tuple[Any, bytes]:
    """Return (headers, body), retrying connection failures, 429s and server errors."""
    opener = urllib.request.build_opener(*(() if follow else (KeepRedirect(),)))
    agent = {"User-Agent": "frontierchip-ci/1.0", **(headers or {})}
    for attempt in range(5):
        try:
            request = urllib.request.Request(url, method=method, headers=agent)
            with opener.open(request, timeout=60) as reply:
                return reply.headers, reply.read()
        except urllib.error.HTTPError as exc:
            if not follow and exc.code in (301, 302, 303, 307, 308):
                return exc.headers, b""
            if (exc.code != 429 and exc.code < 500) or attempt == 4:
                raise
        except OSError:
            if attempt == 4:
                raise
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def check_blob(base_url: str, digest: str, size: int) -> str | None:
    url = f"{base_url}/{digest}"
    try:
        headers, _ = fetch(url, method="HEAD", follow=False)
        etag = (headers.get("X-Linked-ETag") or "").strip('"')
        found = int(headers.get("X-Linked-Size") or -1)
        if not re.fullmatch("[0-9a-f]{64}", etag):
            # Small files are stored in Git, whose ETag is not a SHA-256.
            body = fetch(url)[1]
            etag, found = hashlib.sha256(body).hexdigest(), len(body)
    except OSError as exc:
        return f"blob {digest}: {exc}"
    return None if (etag, found) == (digest, size) else f"blob {digest}: got {etag}, {found} bytes"


def check_blobs(index: dict[str, Any]) -> list[str]:
    sizes = {
        entry["sha256"]: entry["size"]
        for path in PD.glob("tasks/*/blobs.json")
        for entry in json.loads(path.read_bytes())["files"]
    }
    base_url = index["blob_store"]["default_base_url"]
    with ThreadPoolExecutor(8) as pool:
        results = pool.map(lambda item: check_blob(base_url, *item), sorted(sizes.items()))
        errors = [error for error in results if error]
    print(f"blobs: {len(sizes) - len(errors)}/{len(sizes)} available with the pinned digest")
    return errors


def check_image(index: dict[str, Any]) -> list[str]:
    image = index["images"]["agent"]
    match = re.fullmatch(r"ghcr\.io/([^:@]+)(?::[^@]+)?@(sha256:[0-9a-f]{64})", image)
    if not match:
        return [f"agent image is not a digest-pinned ghcr.io reference: {image}"]
    name, digest = match.groups()
    try:
        token = json.loads(fetch(f"https://ghcr.io/token?scope=repository:{name}:pull")[1])["token"]
        headers = {"Authorization": f"Bearer {token}", "Accept": MANIFEST_TYPES}
        body = fetch(f"https://ghcr.io/v2/{name}/manifests/{digest}", headers=headers)[1]
    except (OSError, KeyError, ValueError) as exc:
        return [f"agent image {image}: {exc}"]
    if f"sha256:{hashlib.sha256(body).hexdigest()}" != digest:
        return [f"agent image {image}: manifest digest mismatch"]
    print("agent image: public and matches its digest")
    return []


def check_grader(index: dict[str, Any]) -> list[str]:
    try:
        meta = json.loads(fetch(GRADER_META)[1])
        live = {task["task_id"]: task["task_input_sha256"] for task in meta["tasks"]}
        release = meta["benchmark_release"]
    except (OSError, KeyError, ValueError) as exc:
        return [f"grader {GRADER_META}: {exc}"]
    errors = []
    if release != index["benchmark_release"]:
        errors.append(f"grader serves release {release}, not {index['benchmark_release']}")
    pinned = {task["task_id"]: task["task_input_sha256"] for task in index["tasks"]}
    errors += [
        f"grader input digest differs for {task}"
        for task in sorted(pinned.keys() | live.keys())
        if pinned.get(task) != live.get(task)
    ]
    if not errors:
        print(f"grader: release {release}, {len(live)} task inputs match")
    return errors


def main() -> int:
    index = json.loads((PD / "index.json").read_bytes())
    errors = check_blobs(index) + check_image(index) + check_grader(index)
    for error in errors:
        print(f"FAIL: {error}", file=sys.stderr)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
