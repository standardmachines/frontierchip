"""Continue either native physical-design tool from the same issued ASAP7 boundary."""

from __future__ import annotations

import argparse
import dataclasses
import errno
import itertools
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from asap7_geometry import digest
from asap7_inputs import Inputs, load
from asap7_macros import PLATFORM_FASTROUTE
from participant_clock import bind_sdc

PLACE = ("do-3_3_place_gp", "do-3_4_place_resized", "do-3_5_place_dp", "do-3_place")
FINISH = ("do-cts", "do-route", "do-6_1_fill", "do-6_1_fill.sdc", "do-6_report")


def stock(i: Inputs, work: Path, check: bool, flow: Path, jobs: int) -> Path:
    platform = flow / "platforms/asap7"
    # ORFS detail_place.tcl opens the platform copy directly.
    if i.setrc.read_bytes() != (platform / "setRC.tcl").read_bytes():
        raise ValueError(
            "issued wire RC model differs from this stock ASAP7 installation"
        )
    env = {
        **os.environ,
        "ASAP7_SELECTED_ODB": str(i.seed),
        "ASAP7_SELECTED_SDC": str(i.sdc),
        "ASAP7_LIB_COUNT": str(len(i.libs)),
        **{f"ASAP7_LIB_{n}": str(lib) for n, lib in enumerate(i.libs)},
        "ASAP7_SELECTED_RC": str(i.setrc),
        "ASAP7_EXPECTED_TOP": i.top,
    }
    if i.macro:
        # ORFS configures routing layers before the native macro stage. Starting
        # from an issued seed must explicitly restore that same routing setup.
        fastroute = i.macro.fastroute or platform / "fastroute.tcl"
        if digest(fastroute) != PLATFORM_FASTROUTE:
            raise ValueError("wrong stock ASAP7 routing-layer source")
        staged = work / "routable-seed.odb"
        env.update(
            ASAP7_FASTROUTE=str(fastroute),
            ASAP7_ROUTABLE_SEED=str(staged),
            MIN_ROUTING_LAYER="M2",
            MIN_CLK_ROUTING_LAYER="M4",
            MAX_ROUTING_LAYER="M7",
            ROUTING_LAYER_ADJUSTMENT="0.25",
        )
        prepare = work / "routing-layers.tcl"
        prepare.write_text(
            "read_db $::env(ASAP7_SELECTED_ODB)\n"
            "source $::env(ASAP7_FASTROUTE)\n"
            "write_db $::env(ASAP7_ROUTABLE_SEED)\n"
        )
        subprocess.run(
            ["openroad", "-no_init", "-exit", "-threads", str(jobs), prepare],
            env=env,
            check=True,
        )
    if check:
        script = work / "check.tcl"
        script.write_text(
            "for {set n 0} {$n < $::env(ASAP7_LIB_COUNT)} {incr n} {\n"
            "    read_liberty $::env(ASAP7_LIB_$n)\n}\n"
            "read_db $::env(ASAP7_SELECTED_ODB)\nread_sdc $::env(ASAP7_SELECTED_SDC)\n"
            "source $::env(ASAP7_SELECTED_RC)\n"
            "set actual_top [[ord::get_db_block] getName]\n"
            'if {$actual_top ne $::env(ASAP7_EXPECTED_TOP)} {error "wrong physical top"}\n'
            'if {![llength [get_clocks *]]} {error "no clock in chosen constraints"}\n'
            'puts "ASAP7_OPENROAD_INPUTS_PASS"\n'
        )
        subprocess.run(
            ["openroad", "-no_init", "-exit", "-threads", str(jobs), script],
            env=env,
            check=True,
        )
        return work / "routed.odb"

    # ORFS consumes Tcl/Make word lists. Keep incoming filenames opaque by
    # linking them to stable safe names under the new run directory.
    if not re.fullmatch(r"[A-Za-z0-9_+./-]+", str(work)) or not re.fullmatch(
        r"[A-Za-z0-9_+./-]+", str(flow)
    ):
        raise ValueError(
            "choose an ORFS work and installation path with Make-safe characters"
        )
    views = work / "views"
    views.mkdir()
    ids = itertools.count()

    def bind(path: Path) -> str:
        suffix = "".join(path.suffixes)
        dest = views / f"{next(ids)}{suffix}"
        dest.symlink_to(path)
        return str(dest)

    values = {
        "PLATFORM": "asap7",
        "DESIGN_NAME": i.top,
        "DESIGN_NICKNAME": i.top,
        "ASAP7_USE_VT": " ".join(vt + "VT" for vt in i.vts),
        "CORNER": i.corner,
        "TECH_LEF": bind(i.tech_lef),
        "SC_LEF": bind(i.cell_lefs[0]),
        "ADDITIONAL_LEFS": " ".join(map(bind, [*i.cell_lefs[1:], *i.macro_lefs])),
        "LIB_FILES": " ".join(map(bind, i.libs)),
        "LAYER_PARASITICS_FILE": bind(i.setrc),
        "RCX_RULES": bind(i.rcx),
        "SYNTH_NETLIST_FILES": bind(i.mapped),
        "SDC_FILE": bind(i.sdc),
        "FILL_CELLS": " ".join(i.fills),
        # ORFS computes density from the actual issued rows and cell area.
        "PLACE_DENSITY_LB_ADDON": "0",
        # Clusters fill to the SDC fanout limit, so a dummy load would exceed it.
        "CTS_ARGS": (
            "-sink_clustering_enable -repair_clock_nets -dont_use_dummy_load"
        ),
    }
    if i.macro:
        values["PDN_TCL"] = bind(i.macro.pdn)
    config = work / "config.mk"
    config.write_text(
        "".join(f"override export {k} := {v}\n" for k, v in values.items())
    )
    result = work / "results/asap7" / i.top / "base"
    result.mkdir(parents=True)
    anchors = [(i.sdc, "2_floorplan.sdc"), (i.mapped, "1_synth_lec.v")]
    if i.macro:
        anchors.extend(
            [
                (staged, "2_1_floorplan.odb"),
                (i.sdc, "2_1_floorplan.sdc"),
                (i.sdc, "1_synth.sdc"),
            ]
        )
    else:
        anchors.append((i.seed, "3_2_place_iop.odb"))
    for path, anchor in anchors:
        shutil.copyfile(path, result / anchor)
    early = (
        ("do-2_2_floorplan_macro", "do-2_3_floorplan_tapcell", "do-2_4_floorplan_pdn")
        if i.macro
        else ()
    )
    # `make route` runs this script, so drop the outer make's settings.
    make_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    }
    for stage in early + PLACE + FINISH:
        subprocess.run(
            [
                "make",
                "-j1",
                "-C",
                flow,
                f"PLATFORM_DIR={platform}",
                f"DESIGN_CONFIG={config}",
                f"WORK_HOME={work}",
                f"NUM_CORES={jobs}",
                stage,
            ],
            env=make_env,
            check=True,
        )
        if stage == "do-2_4_floorplan_pdn":
            # The geometry seed already fixes the package pins. Preserve them.
            shutil.copyfile(
                result / "2_4_floorplan_pdn.odb", result / "3_2_place_iop.odb"
            )
    return result / "6_final.odb"


CGROUP = Path("/sys/fs/cgroup")


def _starter_jobs() -> str:
    override = os.environ.get("NUM_CORES") or os.environ.get("OPENROAD_THREADS")
    if override:
        return override
    if hasattr(os, "sched_getaffinity"):
        cpus = len(os.sched_getaffinity(0))
    else:
        cpus = os.cpu_count() or 1
    # A container's CPU limit is a time quota, which the CPU list does not show.
    for files in ("cpu.max",), ("cpu/cpu.cfs_quota_us", "cpu/cpu.cfs_period_us"):
        try:
            quota, period = " ".join((CGROUP / f).read_text() for f in files).split()
            limit = -(-int(quota) // int(period))
        except (OSError, ValueError, ZeroDivisionError):
            continue
        if limit > 0:
            cpus = min(cpus, limit)
    return str(cpus)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["openroad"])
    parser.add_argument("--seed", help="relative path to an issued floorplan ODB")
    parser.add_argument("--sdc", help="relative path to issued timing constraints")
    parser.add_argument(
        "--period-ps", help="Fmax primary clock period in whole picoseconds"
    )
    parser.add_argument(
        "--geometry-def", help="issued geometry-only DEF for a movable-macro task"
    )
    parser.add_argument("--pdn", help="issued grid Tcl for a movable-macro task")
    parser.add_argument(
        "--check-spec",
        action="store_true",
        help="run the selected installed tool's input check",
    )
    parser.add_argument(
        "--work", type=Path, help="create this new directory for stage outputs"
    )
    parser.add_argument(
        "--orfs", type=Path, default=Path("/OpenROAD-flow-scripts/flow")
    )
    parser.add_argument("--jobs", type=int, default=_starter_jobs())
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    root = Path.cwd()
    i = load(root, args.seed, args.sdc, overlay=args.geometry_def, pdn=args.pdn)
    if args.work is None:
        work = Path(tempfile.mkdtemp(prefix=f"asap7-{args.tool}-", dir=root))
    else:
        work = args.work.resolve()
        work.mkdir(parents=True)
    i = dataclasses.replace(i, sdc=bind_sdc(i.sdc, work, args.period_ps))
    result = (
        stock(i, work, args.check_spec, args.orfs.resolve(strict=True), args.jobs)
    )
    if not args.check_spec:
        if not result.is_file() or result.stat().st_size == 0:
            raise ValueError("no final routed ODB from the native tool")
        destination = root / "routed.odb"
        try:
            result.replace(destination)
        except OSError as error:
            if error.errno != errno.EXDEV:
                raise
            with tempfile.TemporaryDirectory(dir=root) as stage:
                target = Path(stage) / "routed.odb"
                shutil.copyfile(result, target)
                target.replace(destination)


if __name__ == "__main__":
    main()
