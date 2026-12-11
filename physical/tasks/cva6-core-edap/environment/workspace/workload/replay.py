"""Boot the public RV32 sample on the CVA6 RTL or a routed gate netlist."""

import argparse
import json
import re
import subprocess
from pathlib import Path


def rtl_sources(project: Path, work: Path) -> list[str | Path]:
    cfg = json.loads((project / "workload/sources.json").read_text())
    work.mkdir(parents=True, exist_ok=True)
    core = project / "rtl"
    source = []
    for name in cfg["rtl"]:
        raw = (core / name).read_text()
        text = re.sub(
            r"(?ms)^[ \t]*//[ \t]*(?:pragma|synopsys|synthesis)[ \t]+translate_off\b.*?"
            r"^[ \t]*//[ \t]*(?:pragma|synopsys|synthesis)[ \t]+translate_on\b[^\n]*",
            lambda m: "\n" * m[0].count("\n"),
            raw,
        )
        path = core / name
        if text != raw:
            path = work / "rtl" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        source.append(path)
    options = ["+incdir+" + str(core / p) for p in cfg["includes"]]
    options.extend("+define+" + d for d in cfg["defines"])
    return [*options, *source]


def gate_sources(project: Path, work: Path, netlist: Path, yosys: str) -> list[Path]:
    libraries = sorted(
        (project / "technology/lib/NLDM").glob("asap7sc*_FF_nldm_*.lib*")
    )
    if len(libraries) != 15:
        raise ValueError("expected the 15 standard-cell Liberty views")
    # Verilator must resolve every instantiated master against the linked fast-corner views.
    script = work / "cells.ys"
    script.write_text(
        "".join(
            "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch "
            + json.dumps(str(lib))
            + "\n"
            for lib in libraries
        )
        # Yosys' writer combines simultaneous clear/preset incorrectly for this master.
        + "delete DFFASRHQNx1_ASAP7_75t_*\nwrite_verilog -noattr cells.v\n"
    )
    with (work / "cells.log").open("w") as log:
        subprocess.run(
            [yosys, "-Q", "-s", script],
            cwd=work,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    return [
        work / "cells.v",
        project / "workload/asap7_async.sv",
        netlist.resolve(strict=True),
    ]


def replay(
    project: Path,
    work: Path,
    verilator: str,
    jobs: int,
    netlist: Path | None,
    yosys: str,
) -> None:
    work.mkdir(parents=True, exist_ok=True)
    source = (
        gate_sources(project, work, netlist, yosys)
        if netlist is not None
        else rtl_sources(project, work)
    )
    args = [
        verilator,
        "--binary",
        "--timing",
        "--top-module",
        "bc05_system",
        "-Wno-fatal",
        "+define+SYNTHESIS",
        "--Mdir",
        work / "obj",
        "-j",
        str(jobs),
    ]
    args += [
        *source,
        project / "technology/verilog/fakeram7.sv",
        project / "workload/system.sv",
    ]
    with (work / "build.log").open("w") as fp:
        subprocess.run(args, stdout=fp, stderr=subprocess.STDOUT, check=True)
    result = subprocess.run(
        [work / "obj/Vbc05_system", "+image=" + str(project / "workload/boot.bin")],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode or "CVA6_BOOT_PASS" not in result.stdout:
        raise RuntimeError(
            f"firmware simulation exited {result.returncode}\n{result.stdout}{result.stderr}"
        )
    print(result.stdout, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--netlist", type=Path, help="run this mapped or routed CVA6 Verilog"
    )
    parser.add_argument("--yosys", default="yosys")
    args = parser.parse_args()
    replay(
        args.project.resolve(),
        args.work.resolve(),
        args.verilator,
        args.jobs,
        args.netlist,
        args.yosys,
    )
