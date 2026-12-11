"""Run the issued Wishbone test with the reference RTL expressed in Icarus syntax."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def replace_once(source: str, original: str, replacement: str) -> str:
    if source.count(original) != 1:
        raise ValueError(f"unexpected reference RTL at {original!r}")
    return source.replace(original, replacement)


def prepare(root: Path, work: Path) -> None:
    """Preserve the authored files and give Icarus a separate compilation tree."""
    shutil.copytree(root / "rtl", work / "rtl")
    shutil.copytree(root / "workload", work / "workload")
    shutil.copyfile(root / "rtl.f", work / "rtl.f")
    network = work / "rtl/network.v"
    # SystemVerilog already permits module-scope generate loops. The array
    # macros expand their own explicit regions, which cannot be nested.
    text = replace_once(
        network.read_text(), "generate genvar g; genvar h;", "genvar g; genvar h;"
    )
    network.write_text(replace_once(text, "endgenerate\n", "\n"))

    top = work / "rtl/trainable_nn.v"
    text = top.read_text()
    for bus in ("la_oenb[31:8]", "la_oenb[95:32]"):
        text = replace_once(text, f"&~{bus}", f"&(~{bus})")
    top.write_text(text)


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        prepare(Path(__file__).resolve().parents[1], work)
        subprocess.run([sys.executable, "workload/check.py"], cwd=work, check=True)


if __name__ == "__main__":
    main()
