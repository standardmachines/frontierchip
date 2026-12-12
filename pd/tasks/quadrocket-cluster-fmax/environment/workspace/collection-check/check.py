"""Run the source-port checker with the board timer declared before its first use."""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE_SHA256 = "077d8ca77a97d1cccfec5b3d34f1654ab1a5fc539e0e5bc465e493c34debd438"
BOARD_SHA256 = "ead2f15e87ad5bafc2621f5f0da4c2c1fff15539906133f56291ad9fdf82dd7b"


def portable_board(source: bytes) -> bytes:
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("QuadRocket public board differs from the source port")
    board = source.replace(
        b"status; time start_time; integer", b"status; integer"
    ).replace(
        b"  task automatic reject_response(",
        b"  time start_time;\n  task automatic reject_response(",
    )
    if hashlib.sha256(board).hexdigest() != BOARD_SHA256:
        raise ValueError("QuadRocket declaration move produced an unexpected board")
    return board


def main() -> int:
    root = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="quadrocket-board-") as directory:
        work = Path(directory)
        (work / "public-check").mkdir()
        for name in ("mapped.v", "public-check/cells.v", "public-check/sram.sv"):
            (work / name).symlink_to(root / name)
        board = Path("public-check/board.sv")
        (work / board).write_bytes(portable_board((root / board).read_bytes()))
        return subprocess.call(
            [sys.executable, root / "public-check/check.py"], cwd=work
        )


if __name__ == "__main__":
    sys.exit(main())
