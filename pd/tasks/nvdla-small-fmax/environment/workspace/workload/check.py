"""Run the open nv_small host's convolution, signed scaling and 2x2 max-pooling workloads."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from convolution import FEATURES, WEIGHTS, make_trace
from pooling import make_trace as pooling_trace

root = Path(__file__).resolve().parents[1]
hw = root / "rtl"
generated = hw / "outdir/nv_small"
ports = hw / "verif/verilator"
with TemporaryDirectory(prefix="nvdla-small-") as directory:
    work = Path(directory)
    command = [
        "verilator", "--cc", "--exe", "--build", "--timing", "--timescale", "1ns/1ps",
        "-j", "2", "--Mdir", str(work / "obj"), "-f", "verilator_nv_small.f",
        "-y", "../../outdir/nv_small/vmod/rams/model",
    ]
    for fifo in sorted((generated / "vmod/fifos").glob("*.v")):
        command.extend(["-v", str(fifo)])
    command.extend(["-CFLAGS", "-I" + str(generated / "spec/defs"), str(root / "workload/host.cpp")])
    subprocess.run(command, cwd=ports, check=True)
    cases = {
        "convolution": make_trace(hw, FEATURES, WEIGHTS),
        "scale": make_trace(hw, FEATURES, WEIGHTS, scale=3),
        "pooling": pooling_trace(hw),
    }
    for name, (transactions, expected) in cases.items():
        case = work / name
        case.mkdir()
        stimulus = case / "commands.bin"
        stimulus.write_bytes(transactions)
        subprocess.run(
            [work / "obj/VNV_nvdla", stimulus], cwd=case,
            env=os.environ | {"NVDLA_CORE_PS": "1700", "NVDLA_CSB_PS": "3700"},
            check=True,
        )
        if (case / "tensor.bin").read_bytes() != expected:
            raise ValueError(f"{name} tensor differs from the signed software result")
        print("NVDLA_" + name.upper() + "_PASS")
