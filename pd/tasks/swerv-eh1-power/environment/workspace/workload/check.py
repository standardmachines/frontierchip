"""Boot the public DCCM signature firmware on the SweRV reference RTL."""

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path.cwd()
FLOW = ROOT / "chipbench/flow"
GATE = ROOT / "gate"


def main() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        # The published sv2v file redeclares four scalar output ports as wires.
        # Leave their original output declarations, drivers and consumers intact.
        reference = (FLOW / "designs/src/swerv/swerv_wrapper.sv2v.v").read_text()
        repeated = {
            "dec_tlu_debug_mode": "N56,dec_tlu_debug_mode,",
            "exu_rets_e4_pkt_pc1_pc4_": "exu_mp_pkt_18,exu_rets_e4_pkt_pc1_pc4_,",
            "exu_pmu_i1_br_misp": "exu_pmu_i1_br_misp,N38,N39,",
            "lsu_nonblock_load_data_error": "N152,lsu_nonblock_load_data_error,",
        }
        for name, declaration in repeated.items():
            if reference.count(declaration) != 1 or not re.search(
                r"\boutput\s+" + name + r"\s*;", reference
            ):
                raise ValueError(f"unexpected duplicate declaration for {name}")
            reference = reference.replace(
                declaration, declaration.replace(name + ",", "")
            )
        rtl = work / "swerv_wrapper.v"
        rtl.write_text(reference)
        subprocess.run(
            [
                "verilator",
                "--binary",
                "--timing",
                "--top-module",
                "mf10_example",
                "--Mdir",
                work,
                "-j",
                "2",
                "-Wno-fatal",
                "+define+OPENROAD_CLKGATE",
                "+1364-2005ext+v",
                GATE / "traffic.sv",
                GATE / "example.sv",
                rtl,
                FLOW / "designs/nangate45/swerv/macros.v",
                FLOW / "platforms/nangate45/cells_clkgate.v",
                ROOT / "nangate/Front_End/Verilog/NangateOpenCellLibrary.v",
                *sorted(GATE.glob("fakeram45_*.v")),
            ],
            check=True,
        )
        subprocess.run([work / "Vmf10_example", f"+rom={GATE / 'rom.hex'}"], check=True)


if __name__ == "__main__":
    main()
