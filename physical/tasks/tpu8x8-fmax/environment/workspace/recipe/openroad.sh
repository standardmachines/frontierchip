#!/usr/bin/env bash
set -euo pipefail
exec python3 - "$@" <<'TPU_STOCK_DRIVER'
"""Route one issued IHP TPU seed through the stock fill and final power connection."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--seed", default="seed.odb", choices=("seed.odb", "seed-large.odb"))
cli.add_argument("--plan", default="columns", choices=("columns", "bands"))
cli.add_argument("--period-ps", help="primary Fmax period in picoseconds")
args = cli.parse_args()
root = Path.cwd()
objective = json.loads((root / "objective.json").read_bytes())
if (objective["top"], objective["platform"]) != ("tpu_top", "ihp-sg13g2"):
    raise ValueError("expected the issued IHP tpu_top objective")
fixed = objective["objective"] in ("fixed", "fmax")
if not fixed and (objective["objective"] != "floorplan" or args.seed != "seed.odb"):
    raise ValueError("invalid seed for the TPU macro placement objective")
if args.seed not in objective["inputs"]["floorplan"]:
    raise ValueError("selected seed was not issued")
cpus = int(os.environ.get("TPU_CPUS", "4"))
if cpus <= 0:
    raise ValueError("TPU_CPUS must be positive")
with tempfile.TemporaryDirectory(prefix=".stock-tpu-", dir=root) as name:
    work = Path(name)
    from runpy import run_path
    bind_sdc = run_path("recipe/participant_clock.py")["bind_sdc"]
    issued_sdc = bind_sdc(root / "constraints.sdc", work, args.period_ps)
    (work / "constraints.sdc").symlink_to(issued_sdc)
    for path in (root / args.seed, root / "cells.lib", *sorted(root.glob("RM_IHP*.lib"))):
        (work / path.name).symlink_to(path)
    for script in ("pdn.tcl", "route.tcl"):
        (work / script).symlink_to(root / "recipe" / script)
    env = dict(os.environ, TPU_CPUS=str(cpus), TPU_PLAN=args.plan)
    seed = args.seed
    if not fixed:
        subprocess.run(["openroad", "-no_init", "-exit", root / "recipe/layout.tcl"], cwd=work, env=env, check=True)
        seed = args.plan + ".odb"
    env["TPU_START_ODB"] = seed
    subprocess.run(["openroad", "-no_init", "-exit", work / "route.tcl"], cwd=work, env=env, check=True)
    result = work / "routed.odb"
    if not result.is_file() or result.is_symlink() or result.stat().st_size == 0:
        raise ValueError("OpenROAD did not write a final routed database")
    os.replace(result, root / "routed.odb")
TPU_STOCK_DRIVER
