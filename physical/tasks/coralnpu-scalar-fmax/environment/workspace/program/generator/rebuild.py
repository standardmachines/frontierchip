"""Rebuild Google's scalar CoralNPU from authenticated source archives and JVM tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK_SHA256 = "34e8540021c1da7c03d9017e3f021525194feda91f74e20bbb52ca34da466f75"
RTL_SHA256 = "c742a388feaa9b60e812bb0c6a28fd743b8cbbdf23a2e2285608dd23601225af"
MAVEN = "https://repo.maven.apache.org/maven2/"
MAX_DOWNLOAD = 90 * 1024**2


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_lock() -> dict:
    raw = (HERE / "inputs.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != LOCK_SHA256:
        raise ValueError(
            "Coral source input declaration differs from the reviewed revision"
        )
    return json.loads(raw)


def cached(cache: Path, expected: str, url: str, offline: bool) -> Path:
    path = cache / expected
    if not path.exists():
        if offline:
            raise FileNotFoundError(
                f"missing verified upstream object {expected} from {url}"
            )
        if not url.startswith("https://"):
            raise ValueError("expected an HTTPS upstream source")
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as sink:
            partial = Path(sink.name)
            try:
                with urllib.request.urlopen(url, timeout=60) as source:
                    while chunk := source.read(1024**2):
                        sink.write(chunk)
                        if sink.tell() > MAX_DOWNLOAD:
                            raise ValueError(f"unexpectedly large download from {url}")
                sink.close()
                if digest(partial) != expected:
                    raise ValueError(f"wrong SHA256 from {url}")
                os.replace(partial, path)
            finally:
                partial.unlink(missing_ok=True)
    if not path.is_file() or path.is_symlink() or digest(path) != expected:
        raise ValueError(f"wrong cached input {expected} from {url}")
    return path


def copy_inputs(lock: dict, blobs: dict[str, Path], destination: Path) -> None:
    """Select only the committed file paths. The corrected LZC has its own upstream source."""
    with ExitStack() as stack:
        readers = {}
        for name, spec in lock["archives"].items():
            if spec["type"] == "tgz":
                archived = stack.enter_context(tarfile.open(blobs[name], "r:gz"))
                readers[name] = (
                    archived,
                    archived.getmembers()[0].name.rstrip("/") + "/",
                )
            elif spec["type"] == "zip":
                archived = stack.enter_context(zipfile.ZipFile(blobs[name]))
                readers[name] = (
                    archived,
                    archived.namelist()[0].split("/", 1)[0] + "/",
                )
        for name, (source, path, expected_git_blob) in lock["inputs"].items():
            if source == "lzc":
                raw = blobs[source].read_bytes()
            else:
                archive, prefix = readers[source]
                if isinstance(archive, tarfile.TarFile):
                    member = archive.getmember(prefix + path)
                    if not member.isfile():
                        raise ValueError(
                            f"expected a regular upstream source file at {path}"
                        )
                    with archive.extractfile(member) as stream:
                        raw = stream.read()
                else:
                    raw = archive.read(prefix + path)
            actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            if actual != expected_git_blob:
                raise ValueError(f"upstream Git blob mismatch at {name}")
            output = destination / name
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as stream:
                stream.write(raw)


def prepare(
    lock: dict, cache: Path, out: Path, offline: bool
) -> tuple[list[Path], Path]:
    downloads = {
        name: cached(cache, arch["sha256"], arch["url"], offline)
        for name, arch in lock["archives"].items()
    }
    out.mkdir(parents=True, mode=0o700)
    tree = out / "source"
    copy_inputs(lock, downloads, tree)
    for name in lock["cvfpu_patches"]:
        patch = git_source(tree / name, lock["inputs"][name][2])
        subprocess.run(
            ["git", "apply", "--whitespace=nowarn", "-"],
            input=patch,
            cwd=tree / "cvfpu",
            env=os.environ | {"GIT_CEILING_DIRECTORIES": str(tree)},
            check=True,
        )
    for name, (src, expected) in lock["resources"].items():
        source = tree / src
        content = source.read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f"post-patch hardware resource mismatch at {name}")
        output = out / "resources" / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)
    stamp = out / "workspace-status.txt"
    stamp.write_text(f"CORALNPU_BUILD_GIT_VERSION {lock['google']}\n")
    version = tree / "gen/ScmInfo.scala"
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            git_source(
                tree / "google/utils/scm_info.py",
                lock["inputs"]["google/utils/scm_info.py"][2],
            ),
            "-i",
            stamp,
            "-o",
            version,
        ],
        check=True,
    )
    if digest(version) != lock["revision_source_sha256"]:
        raise ValueError("source version stamp differs from Google's generator")
    (out / "jars").mkdir()
    jars = []
    for artifact, expected in lock["tools"]["jars"].values():
        src = cached(cache, expected, MAVEN + artifact, offline)
        jar = out / "jars" / artifact.rsplit("/", 1)[1]
        shutil.copyfile(src, jar)
        if digest(jar) != expected:
            raise ValueError(f"wrong staged compiler archive {jar.name}")
        jars.append(jar)
    member, expected = native_firtool(lock)
    tool = out / "tools/firtool"
    tool.parent.mkdir()
    with (
        zipfile.ZipFile(downloads["firtool"]) as archive,
        tool.open("xb") as sink,
        archive.open(member) as stream,
    ):
        shutil.copyfileobj(stream, sink)
    if digest(tool) != expected:
        raise ValueError(
            "native firtool differs from the verified upstream distribution"
        )
    tool.chmod(0o755)
    verify_staged(lock, out, tool)
    return jars, tool


def git_source(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != expected:
        raise ValueError(f"upstream Git blob mismatch at {path.name}")
    return data


def native_firtool(lock: dict) -> tuple[str, str]:
    system = {"Darwin": "macos", "Linux": "linux"}.get(platform.system())
    if system == "linux" and platform.machine() != "x86_64":
        raise ValueError(
            "Google's pinned archive supplies an x86-64 native Linux compiler"
        )
    if system is None:
        raise ValueError(f"unsupported firtool host {platform.system()}")
    return lock["tools"]["firtool"][system + "-x64"]


def verify_staged(lock: dict, out: Path, firtool: Path) -> None:
    expected_jars = {Path(a).name: h for a, h in lock["tools"]["jars"].values()}
    files = out / "jars"
    if {p.name for p in files.iterdir()} != expected_jars.keys():
        raise ValueError("unexpected JVM classpath archive set")
    for name, expected in expected_jars.items():
        if digest(files / name) != expected:
            raise ValueError(f"wrong staged compiler archive {name}")
    for name in lock["scala"]:
        path = out / "source" / name
        if name == "gen/ScmInfo.scala":
            if digest(path) != lock["revision_source_sha256"]:
                raise ValueError("wrong staged compiler revision source")
        else:
            git_source(path, lock["inputs"][name][2])
    resources = out / "resources"
    names = {
        p.relative_to(resources).as_posix() for p in resources.rglob("*") if p.is_file()
    }
    if names != lock["resources"].keys():
        raise ValueError("unexpected hardware resource set on the JVM classpath")
    for name, (_, expected) in lock["resources"].items():
        if digest(resources / name) != expected:
            raise ValueError(f"wrong staged hardware resource {name}")
    if digest(firtool) != native_firtool(lock)[1]:
        raise ValueError("wrong staged native firtool")


def issued_rtl(path: Path) -> tuple[str, int]:
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != RTL_SHA256:
        raise ValueError(
            "regenerated Coral RTL differs from the published scalar source"
        )
    return actual, len(raw)


def compile_and_emit(
    lock: dict, out: Path, java: Path, jars: list[Path], firtool: Path
) -> None:
    classes = out / "classes"
    home = out / "compiler-home"
    temp = out / "tmp"
    target = out / "rtl"
    for part in (classes, home, temp, target):
        part.mkdir()
    options = [
        "-Xmx1024m",
        "-XX:ActiveProcessorCount=1",
        "-XX:+UseSerialGC",
        f"-Duser.home={home}",
        f"-Djava.io.tmpdir={temp}",
    ]
    cp = os.pathsep.join(map(str, jars))
    plugin, _ = lock["tools"]["jars"]["org_chipsalliance_chisel_plugin"]
    compile_args = [
        java,
        *options,
        "-cp",
        cp,
        "scala.tools.nsc.Main",
        "-classpath",
        cp,
        "-d",
        classes,
        "-Ymacro-annotations",
        "-Xplugin:" + str(out / "jars" / Path(plugin).name),
        "-explaintypes",
        "-feature",
        "-language:reflectiveCalls",
        "-unchecked",
        "-deprecation",
        "-Xcheckinit",
        "-Xlint:infer-any",
        "-Xlint:unused",
        *(out / "source" / name for name in lock["scala"]),
    ]
    emit_args = [
        java,
        *options,
        "-cp",
        os.pathsep.join((str(classes), str(out / "resources"), cp)),
        lock["target"]["main"],
        f"--target-dir={target}",
        *lock["target"]["flags"],
    ]
    for phase, argv in (("compile", compile_args), ("emit", emit_args)):
        verify_staged(lock, out, firtool)
        with (out / f"{phase}.log").open("xb") as log:
            result = subprocess.run(
                argv,
                check=False,
                cwd=out,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=os.environ
                | {"CHISEL_FIRTOOL_PATH": str(firtool.parent), "TMPDIR": str(temp)},
            )
        if result.returncode:
            raise ValueError(
                f"Google {phase} exited {result.returncode}, see {out / (phase + '.log')}"
            )
    identity, length = issued_rtl(target / "CoreMiniAxi.sv")
    report = {
        "google_commit": lock["google"],
        "source_lock": LOCK_SHA256,
        "java_sha256": digest(java),
        "firtool_sha256": digest(firtool),
        "scalar_target": lock["target"],
        "rtl_sha256": identity,
        "rtl_bytes": length,
    }
    (out / "emission.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache",
        required=True,
        type=Path,
        help="SHA256-addressed upstream artifact cache",
    )
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    parser.add_argument("--java", type=Path, help="OpenJDK 17 Java executable")
    parser.add_argument(
        "--offline", action="store_true", help="use only matching local cache objects"
    )
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="authenticate and stage the compiler inputs",
    )
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"expected a fresh output directory: {out}")
    if not (args.prepare_only or args.java):
        parser.error("--java is required for compilation")
    lock = load_lock()
    jars, firtool = prepare(lock, args.cache.resolve(), out, args.offline)
    if not args.prepare_only:
        compile_and_emit(lock, out, args.java.resolve(strict=True), jars, firtool)


if __name__ == "__main__":
    main()
