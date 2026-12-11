"""Simulate the frozen SKY130 map with its declared polarity wires in scope."""

import hashlib
import json
import os
import runpy
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path


def prepare(source: Path, receipt: dict, output: Path) -> None:
    """Move the normalized wires, preserving all remaining netlist bytes and their order."""
    count = receipt["required_polarity_inverters"]
    declarations = [b"  wire normalized_inv_%d;\n" % i for i in range(count)]
    marker = b"   // Internal wires\n"
    moved = 0
    inserted = False
    digest = hashlib.sha256()
    with source.open("rb") as netlist, output.open("xb") as simulation:
        for line in netlist:
            digest.update(line)
            if line == marker:
                if inserted:
                    raise ValueError("repeated wire section")
                inserted = True
                simulation.write(line)
                simulation.writelines(declarations)
            elif line.startswith(b"  wire normalized_inv_"):
                if not inserted or moved >= count or line != declarations[moved]:
                    raise ValueError("unexpected polarity wire declaration")
                moved += 1
            else:
                simulation.write(line)
    if digest.hexdigest() != receipt["mapped_sha256"]:
        raise ValueError("netlist differs from its normalization receipt")
    if not inserted or moved != count:
        raise ValueError("incomplete polarity wire declarations")


def check_responses(
    inputs: Path, trace: Path, verify: Callable[[int, int, int], None]
) -> None:
    """Check the observed order, completion bit and signed identity of every input pair."""
    jobs = inputs.read_text().splitlines()
    rows = trace.read_text().splitlines()
    if len(jobs) != 6 or len(rows) != len(jobs):
        raise ValueError("expected six input pairs and six JTAG observations")
    for index, (job, row) in enumerate(zip(jobs, rows, strict=True)):
        operand_a, operand_b = (int(field, 16) for field in job.split())
        position, encoded = row.split()
        if int(position) != index:
            raise ValueError("missing or reordered JTAG observation")
        verify(operand_a, operand_b, int(encoded, 16))


def replay(public: Path) -> None:
    """Drive the six published cases through the complete mapped accelerator's JTAG pins."""
    workload = public / "workload"
    inputs = workload / "collection_inputs.hex"
    verify = runpy.run_path(str(workload / "workload.py"))["verify"]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        mapped = root / "netlist.v"
        executable = root / "replay"
        trace = root / "output.hex"
        receipt = json.loads((public / "normalization.json").read_text())
        prepare(public / "mapped/netlist.v", receipt, mapped)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-grelative-include",
                "-DFUNCTIONAL",
                "-DUNIT_DELAY=",
                "-s",
                "xgcd_workload",
                "-P",
                f"xgcd_workload.CORE_HALF_NS={os.environ.get('CORE_HALF_NS', '50')}",
                "-o",
                executable,
                "-f",
                "workload/cell-models.f",
                mapped,
                "workload/jtag_workload.sv",
            ],
            cwd=public,
            check=True,
        )
        subprocess.run(
            [
                "vvp",
                executable,
                "+inputs=workload/collection_inputs.hex",
                f"+trace={trace}",
            ],
            cwd=public,
            check=True,
        )
        check_responses(inputs, trace, verify)
    print("XGCD verified six JTAG completions and signed Bezout identities")


if __name__ == "__main__":
    replay(Path.cwd())
