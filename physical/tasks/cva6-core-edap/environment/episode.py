"""Run the selected route or public workload from the physical task's working directory."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

SETTINGS = json.loads("{\"brief\": \"cva6-core\", \"episode_tool\": \"openroad\", \"public_check_argv\": [\"python3\", \"workload/replay.py\", \"--work\", \"/tmp/cva6-boot\", \"--jobs\", \"2\"], \"public_check_entrypoint\": \"workload/replay.py\", \"route_recipe\": \"example-routes/asap7/openroad.sh\"}")


def workspace_file(name: str) -> Path:
    """Require an ordinary local file, with no path component redirected by a symlink."""
    path = Path.cwd() / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"expected a regular workspace file at {name}")
    return path


def route_stamp(path: Path) -> tuple[int, int, int, int, int] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("routed.odb must be a regular file")
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def install_makefile() -> None:
    """Reserve public episode goals on the actor copy and retain the project's original entry."""
    # Docker COPY preserves read-only source modes. Participants own and edit this copy.
    for directory, _, files in os.walk("."):
        for name in (".", *files):
            path = Path(directory, name)
            mode = path.lstat().st_mode
            if (stat.S_ISDIR(mode) or stat.S_ISREG(mode)) and not mode & stat.S_IWUSR:
                path.chmod(mode | stat.S_IWUSR)
    dispatcher = Path("GNUmakefile")
    original = next(
        (name for name in ("GNUmakefile", "makefile", "Makefile") if Path(name).is_file()), ""
    )
    if original == dispatcher.name:
        original = ".frontierchip-project-GNUmakefile"
        index = 0
        while os.path.lexists(original):
            index += 1
            original = f".frontierchip-project-GNUmakefile-{index}"
        dispatcher.rename(original)
    installed = Path(__file__).resolve().with_name("episode.mk")
    # GNU Make handles the project filename as a literal (all candidates above are fixed).
    with dispatcher.open("x", encoding="utf-8") as stream:
        stream.write(f"override _fc_project := {original}\ninclude {installed}\n")


def main(action: str) -> int:
    objective = json.loads(workspace_file("objective.json").read_bytes())
    if objective.get("design_id") != SETTINGS["brief"]:
        raise ValueError("run make from the issued project root")
    if action == "check":
        workspace_file(SETTINGS["public_check_entrypoint"])
        argv = SETTINGS["public_check_argv"]
        os.execvp(argv[0], argv)
    if action in {"submit", "status"}:
        os.execvp("submit", ["submit"] if action == "submit" else ["submit", "--status"])
    if action != "route":
        raise ValueError(f"unknown episode action: {action}")
    recipe = SETTINGS["route_recipe"]
    workspace_file(recipe)
    if not shutil.which(SETTINGS["episode_tool"]):
        raise ValueError(f"selected native tool is unavailable: {SETTINGS['episode_tool']}")
    route = Path("routed.odb")
    before = route_stamp(route)
    result = subprocess.run(["/bin/bash", "--", recipe], check=False)
    if result.returncode:
        return result.returncode if result.returncode > 0 else 128 - result.returncode
    after = route_stamp(route)
    if after is None or after[2] == 0 or after == before:
        raise ValueError("route recipe did not produce a new nonempty routed.odb")
    return 0


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("expected one of route, check, submit or status")
        if sys.argv[1] == "--install-makefile":
            install_makefile()
        else:
            sys.exit(main(sys.argv[1]))
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(f"physical episode: {exc}")
