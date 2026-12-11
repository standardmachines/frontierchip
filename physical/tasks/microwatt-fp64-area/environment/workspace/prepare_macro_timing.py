"""Extract four signal timing models from the public Microwatt MPW5 hard blocks.

Gate Verilog, routed SPEF and SDC come from antonblanchard/microwatt-mpw5
b207c13383642fce3e79ac8df7f65bca35f90574 (Apache-2.0). The cell library
is SkyWater SKY130 HD TT 1.8 V, 25 C (Apache-2.0). The extraction tool is
The-OpenROAD-Project/OpenSTA a98ddb073fd8ed81c61d55a97aa4ed118aa48608
(OpenSTA 3.1.0, GPLv3). The two RAM templates rely on OpenLane environment
settings. Their extraction uses the 15 ns core clock from ORFS revision
bc334a4aa4093a61080a56f4eb50087bd185dd23, flow/designs/sky130hd/microwatt/constraint.sdc.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple


class Digests(NamedTuple):
    gates: str
    spef: str
    sdc: str
    timing_model: str


CELLS_SHA256 = "ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9"
RAM_SDC = "b95f171a5428bc604eab3852a8da39da805eeb1b26e878bdb71eb723a7338148"
MODELS = {
    "Microwatt_FP_DFFRFile": Digests(
        "cbb9b0746cf92c8f235e6e74fa61401b4ac3d1fc929614418438e3219927e189",
        "4da3b874357eb07a4070956e76460b72cbecd411f7cf91133d1a9062cd489459",
        "adb58623a249dd9380c64166f1b2edd411193153e5fb5b6192774280132a6430",
        "60da7c26af24d482669f3e46ee45ff99e89b8bf69c76158b921491b87cd98ffb",
    ),
    "RAM32_1RW1R": Digests(
        "20cdc9fb0d7cd063c8ad0fede71ea65eb255002674fe8e96a77ec508978bb744",
        "03f9b1a7b8d4dad37749119136ce5a9183cd5d8d67a70a5c3f9748333499cf8b",
        RAM_SDC,
        "0ebd10d5f4e70c4ce79ffeb95a2ad1d47b0ee39a73dd2037e43e32386a44dfe4",
    ),
    "RAM512": Digests(
        "c8acb4259c1cc5d0432c70ffbe034298b639335e7aef532554e086bf1594d9a8",
        "741589c88c6bdd8a230672533e90032e8671dd09a911825a9798ddcde37989c8",
        RAM_SDC,
        "e38f47d24eff49ae1074e62e11ebf584b99d24f8bbf3a4793bb4dfd55193a33b",
    ),
    "multiply_add_64x64": Digests(
        "617aed92a7e59de71772bdf0d3868f9576308b59cf3299798e7fe889f667d40e",
        "d8af9d74bdc040be3e972fe85e4cdf4c42cee270b5d83c6a8e12e33fd3f66174",
        "fbb0093bbacab9304f5157647769d0311a98c816f864e7efe2d66696e1c9d248",
        "efb85e798a9193e5b2f68dc17a3e485fb7ab6b51886c19a93ae385857ab5796e",
    ),
}
GATE = re.compile(
    r"^\s*(sky130_(?:fd|ef)_sc_hd__\w+)\s+(\S+)\s+\((.*?\)\s*);", re.M | re.S
)
SUPPLIES = {"VPWR", "VGND", "VPB", "VNB"}


def require_digest(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"{path}: expected {expected}, got {digest}")


def signal_instance(match: re.Match[str]) -> str:
    """Drop supply pins and supply-only physical instances from a flat gate record."""
    master, instance, connections = match.groups()
    ports = re.findall(r"\.(\w+)\s*\(([^()]*)\)", connections)
    names = {name for name, _ in ports}
    if len(ports) != len(names) or not {"VPWR", "VGND"} <= names:
        raise ValueError(f"unexpected terminal list on {instance}")
    signals = [f".{name}({net})" for name, net in ports if name not in SUPPLIES]
    return f" {master} {instance} ( {', '.join(signals)} );" if signals else ""


def extraction_tcl(master: str) -> str:
    clock = (
        "create_clock -name CLK -period 15.0 [get_ports CLK]"
        if master in {"RAM32_1RW1R", "RAM512"}
        else "read_sdc $::env(MACRO_SDC)"
    )
    return f"""read_liberty $::env(CELLS_LIB)
read_verilog signals.v
if {{![link_design -no_black_boxes {master}]}} {{error "missing physical gates"}}
{clock}
read_spef $::env(MACRO_SPEF)
set_propagated_clock [all_clocks]
report_parasitic_annotation -report_unannotated > rc.rpt
check_setup -verbose > setup.rpt
report_checks -path_delay min_max -fields {{cap slew fanout}} > paths.rpt
write_timing_model -library_name {master}_tt1p8v25c -cell_name {master} {master}.lib
exit
"""


def extract(mpw5: Path, cells_lib: Path, output: Path, sta: str) -> None:
    require_digest(cells_lib, CELLS_SHA256)
    binary = shutil.which(sta)
    if binary is None:
        raise FileNotFoundError(f"cannot find OpenSTA executable {sta}")
    binary = str(Path(binary).resolve())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        staging = Path(temporary)
        for master, digests in MODELS.items():
            gates = mpw5 / "verilog/gl" / f"{master}.v"
            spef = mpw5 / "spef" / f"{master}.spef"
            sdc = mpw5 / "sdc" / f"{master}.sdc"
            require_digest(gates, digests.gates)
            require_digest(spef, digests.spef)
            require_digest(sdc, digests.sdc)
            work = staging / master
            work.mkdir()
            signals = GATE.sub(signal_instance, gates.read_text(encoding="ascii"))
            (work / "signals.v").write_bytes(signals.encode("ascii"))
            (work / "run.tcl").write_text(extraction_tcl(master), encoding="ascii")
            run = subprocess.run(
                [binary, "-no_init", "-exit", "run.tcl"],
                cwd=work,
                env=os.environ
                | {
                    "CELLS_LIB": str(cells_lib.resolve()),
                    "MACRO_SDC": str(sdc.resolve()),
                    "MACRO_SPEF": str(spef.resolve()),
                },
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if run.returncode or re.search(r"^Error:", run.stdout, re.M):
                raise RuntimeError(f"OpenSTA failed for {master}:\n{run.stdout}")
            require_digest(work / f"{master}.lib", digests.timing_model)
        for master in MODELS:
            (staging / master / f"{master}.lib").replace(output / f"{master}.lib")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mpw5", type=Path, required=True)
    parser.add_argument("--cells-lib", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sta", default="sta", help="OpenSTA executable")
    args = parser.parse_args()
    extract(args.mpw5, args.cells_lib, args.output, args.sta)
