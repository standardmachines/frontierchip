"""Replay the public Basilisk board and verify its result and two negative controls."""

import json
import resource
import shutil
import subprocess
import tempfile
from pathlib import Path

COUNTERS = {
    "transfers": 3,
    "checked_memory_words": 2304,
    "checked_guards": 6,
    "cache_loads": 864,
    "hyperram_read_halfwords": 24,
}

NOMINAL = (
    "Basilisk checked 4608 DMA bytes, 2304 memory words, 6 guards, "
    "864 CPU loads and 24 external HyperRAM halfwords"
)

def verify_result(result: dict, schedule: dict, negative: bool) -> None:
    """Check actual test completion and independent device-issued word timing."""
    reference = COUNTERS | {"units": 0 if negative else 4608}
    if any(
        type(result.get(key)) is not int or result[key] != value
        for key, value in reference.items()
    ):
        raise ValueError("incomplete Basilisk hardware transactions")
    if result.get("status") != ("fail" if negative else "pass") or result.get(
        "reason"
    ) != ("wrong physical workload result" if negative else "ok"):
        raise ValueError("unexpected Basilisk workload verdict")
    if type(result.get("duration_ps")) is not int or result["duration_ps"] <= 0:
        raise ValueError("absent physical workload duration")
    if schedule.keys() != {"hyper_rwds_i"} or len(schedule["hyper_rwds_i"]) != 3:
        raise ValueError("expected three external memory read transactions")
    following_continuous_issue = -1
    last_fall = -1
    for row in schedule["hyper_rwds_i"]:
        if not isinstance(row, dict) or row.keys() != {
            "cycles",
            "issue_ps",
            "start_ps",
        }:
            raise ValueError("invalid external HyperRAM word record")
        issues = row["issue_ps"]
        if (
            type(row["cycles"]) is not int
            or row["cycles"] != 8
            or type(row["start_ps"]) is not int
            or not isinstance(issues, list)
            or len(issues) != 8
            or any(type(t) is not int for t in issues)
            or issues[0] <= following_continuous_issue
            or row["start_ps"] != issues[0] + 1000
            or any(b - a != 11000 for a, b in zip(issues, issues[1:], strict=False))
        ):
            raise ValueError("invalid external HyperRAM word launches")
        following_continuous_issue = issues[-1] + 11000
        last_fall = issues[-1] + 6500
    if last_fall >= result["duration_ps"]:
        raise ValueError("external memory burst outside workload")

def replay(work: Path, sources: Path) -> None:
    """Boot the public program and exercise two independent on-wire/on-bus mutations."""
    command = [
        "verilator",
        "--binary",
        "--timing",
        "--timescale",
        "1ns/1ps",
        "-j",
        "1",
        "--output-groups",
        "64",
        "-MAKEFLAGS",
        "OPT_FAST=-O0 OPT_SLOW=-O0",
        "-DBASILISK_SOURCE_CLOCK_RECEIPT",
        "--top-module",
        "tb",
        "--Mdir",
        work / "obj",
        "-Wno-fatal",
        "-I" + str(work),
        "-f",
        sources,
        work / "basilisk_digital_core.sv",
        work / "hyperram_x8_board.sv",
        work / "board.sv",
    ]
    with (work / "compile.log").open("wb") as log:
        built = subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT)
    if built.returncode:
        error = next(
            (
                line
                for line in (work / "compile.log").read_text().splitlines()
                if line.startswith("%Error")
            ),
            "tool exited unsuccessfully",
        )
        raise RuntimeError(f"Verilator compilation failed: {error}")
    for label, flags in [
        ("nominal", []),
        ("external DQ corruption", ["+wrong_external"]),
        ("DMA address corruption", ["+wrong_dma"]),
    ]:
        output = work / label
        output.mkdir()
        with (output / "replay.log").open("wb") as log:
            completed = subprocess.run(
                [
                    work / "obj/Vtb",
                    "+seed=17",
                    "+period_ps=11000",
                    "+max_cycles=1600000",
                    *flags,
                ],
                cwd=output,
                stdout=log,
                stderr=subprocess.STDOUT,
                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)),
            )
        if (completed.returncode != 0) != bool(flags):
            raise ValueError(f"unexpected native exit in {label}")
        verify_result(
            json.loads((output / "completion.json").read_bytes()),
            json.loads((output / "burst_schedule.json").read_bytes()),
            bool(flags),
        )
        print(f"Basilisk rejected {label}" if flags else NOMINAL, flush=True)

if __name__ == "__main__":
    root = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="basilisk-workload-") as directory:
        work = Path(directory)
        files = []
        for line in (root / "workload/reference.f").read_text().splitlines():
            if line.startswith("+incdir+"):
                files.append("+incdir+" + str(root / line.removeprefix("+incdir+")))
            elif line.startswith("+define+"):
                files.append(line)
            elif line != "basilisk_digital_core.sv":
                files.append(str(root / line))
        filelist = work / "source.f"
        filelist.write_text("\n".join(files) + "\n")
        shutil.copyfile(root / "basilisk_digital_core.sv", work / "basilisk_digital_core.sv")
        for name in ("board.sv", "hyperram_x8_board.sv", "program_words.svh", "rom-words.hex"):
            shutil.copyfile(root / "workload" / name, work / name)
        replay(work, filelist)
