"""Replay published P-384 vectors through Caliptra's AHB bus and key-vault interface."""

import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from verify_vectors import VECTOR_PATH, check

root = Path(__file__).resolve().parents[1]
source = root / "rtl"
vector = source / VECTOR_PATH
if check(vector.read_bytes())["vectors"] != 10:
    raise ValueError("expected all ten published P-384 hardware vectors")
environment = os.environ | {
    "CALIPTRA_ROOT": str(source),
    "CALIPTRA_PRIM_ROOT": str(source / "src/caliptra_prim_generic"),
    "CALIPTRA_PRIM_MODULE_PREFIX": "caliptra_prim_generic",
}
with TemporaryDirectory(prefix="caliptra-p384-") as temporary:
    work = Path(temporary)
    listing = (source / "src/ecc/config/ecc_top_tb.vf").read_text()
    listing = listing.replace("${CALIPTRA_ROOT}/src/ecc/tb/ecc_top_tb.sv", str(root / "workload/ecc_top_tb.sv"))
    for key in ("CALIPTRA_ROOT", "CALIPTRA_PRIM_ROOT", "CALIPTRA_PRIM_MODULE_PREFIX"):
        listing = listing.replace("${" + key + "}", environment[key])
    (work / "rtl.f").write_text(listing)
    subprocess.run(
        ["verilator", "--binary", "--timing", "--top-module", "ecc_top_tb",
         "-Wno-fatal", "-j", "2", "--Mdir", "obj", "-f", "rtl.f"],
        cwd=work, env=environment, check=True,
    )
    result = subprocess.run(
        [work / "obj/Vecc_top_tb", "+ECC_TEST_VECTOR_FILE=" + str(vector)],
        cwd=work, check=True, text=True, stdout=subprocess.PIPE,
    )
    marker = "CALIPTRA_P384_PASS keypairs=2 signatures=2 verified=2 rejected=2 vault_words=24 interrupts=8"
    hits = [line for line in result.stdout.splitlines() if line.startswith("CALIPTRA_P384_PASS ")]
    if len(hits) != 1 or not re.fullmatch(re.escape(marker) + r" cycles=[1-9][0-9]*", hits[0]):
        raise RuntimeError("missing hardware completion: " + result.stdout[-2000:])
    print(hits[0])
    print("Caliptra passed both P-384 hardware suites and all ten independent vector checks.")
