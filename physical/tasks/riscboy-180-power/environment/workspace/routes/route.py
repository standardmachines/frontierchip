"""Run an editable OpenROAD route from the issued ODB to a new detailed-route checkpoint."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from participant_clock import bind_sdc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["openroad"])
    parser.add_argument("--period-ps", help="primary Fmax period in whole picoseconds")
    parser.add_argument(
        "--jobs",
        type=int,
        default=int(os.environ.get("NUM_CORES", "2")),
        help="OpenROAD worker threads",
    )
    parser.add_argument(
        "--check-spec",
        action="store_true",
        help="load stock OpenROAD inputs without routing",
    )
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    seed = Path(Path("routes/seed").read_text().strip()).resolve(strict=True)
    sdc = Path(Path("routes/sdc").read_text().strip()).resolve(strict=True)
    work = Path(tempfile.mkdtemp(prefix=args.tool + "-work-", dir=Path.cwd()))
    try:
        sdc = bind_sdc(sdc, work, args.period_ps)
        env = os.environ | {
            "COLLECTION_SDC": str(sdc),
            "COLLECTION_WORK": str(work),
            "COLLECTION_CHECK": str(int(args.check_spec)),
        }
        subprocess.run(
            [
                "openroad",
                "-no_init",
                "-exit",
                "-threads",
                str(args.jobs),
                "routes/openroad.tcl",
            ],
            env=env,
            check=True,
        )
        if not args.check_spec:
            result = work / "6_final.odb"
            if not result.is_file() or not result.stat().st_size:
                raise RuntimeError("OpenROAD route did not write a final ODB")
            result.replace("routed.odb")
    finally:
        if args.check_spec:
            shutil.rmtree(work)


if __name__ == "__main__":
    main()
