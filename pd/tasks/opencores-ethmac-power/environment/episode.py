"""Run OpenROAD route and submit commands from the workspace."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

SETTINGS = json.loads("{\"brief\": \"opencores-ethmac\", \"episode_tool\": \"openroad\", \"fmax_period\": false, \"route_recipe\": \"example-routes/asap7/openroad.sh\"}")
MAX_PERIOD_PS = (1 << 63) - 1


def workspace_file(name: str) -> Path:
    """Require an ordinary local file with no symlink redirection."""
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
    """Reserve public episode goals on the actor copy and retain any project Makefile."""
    for directory, _, files in os.walk("."):
        for name in (".", *files):
            path = Path(directory, name)
            mode = path.lstat().st_mode
            if (stat.S_ISDIR(mode) or stat.S_ISREG(mode)) and not mode & stat.S_IWUSR:
                path.chmod(mode | stat.S_IWUSR)
    dispatcher = Path("GNUmakefile")
    original = next(
        (name for name in ("GNUmakefile", "makefile", "Makefile") if Path(name).is_file()),
        "",
    )
    if original == dispatcher.name:
        original = ".frontierchip-project-GNUmakefile"
        index = 0
        while os.path.lexists(original):
            index += 1
            original = f".frontierchip-project-GNUmakefile-{index}"
        dispatcher.rename(original)
    installed = Path(__file__).resolve().with_name("episode.mk")
    with dispatcher.open("x", encoding="utf-8") as stream:
        stream.write(f"override _fc_project := {original}\ninclude {installed}\n")


def _route_env() -> dict[str, str]:
    """Validate PERIOD_PS and propagate it to FC_PRIMARY_PERIOD_PS on variable-period tasks."""
    env = os.environ.copy()
    fmax_period = bool(SETTINGS.get("fmax_period"))
    if not fmax_period:
        if "PERIOD_PS" in env:
            raise ValueError(
                "PERIOD_PS is only valid for variable-period (fmax/edap) tasks; "
                "this task has a fixed clock period"
            )
        return env
    raw_period = env.get("PERIOD_PS")
    if raw_period is None:
        return env
    if not re.fullmatch(r"[1-9][0-9]{0,18}", raw_period) or int(raw_period) > MAX_PERIOD_PS:
        raise ValueError(
            "PERIOD_PS must be a positive integer picosecond value within signed 64-bit range"
        )
    raw_fc_period = env.get("FC_PRIMARY_PERIOD_PS")
    if raw_fc_period:
        if raw_fc_period != raw_period:
            raise ValueError(
                f"PERIOD_PS ({raw_period}) disagrees with FC_PRIMARY_PERIOD_PS ({raw_fc_period}); "
                "pass only one or set both to the same positive integer value"
            )
    else:
        env["FC_PRIMARY_PERIOD_PS"] = raw_period
    return env


def main(action: str) -> int:
    objective = json.loads(workspace_file("objective.json").read_bytes())
    if objective.get("design_id") != SETTINGS["brief"]:
        raise ValueError("run make from the issued project root")
    if action == "check":
        print(
            "Hosted grading mode: functional equivalence, signoff checks, and scoring "
            "run server-side via the FrontierChip Hosted Grading API (`frontierchip submit`)."
        )
        return 0
    if action in {"submit", "status"}:
        os.execvp("submit", ["submit"] if action == "submit" else ["submit", "--status"])
    if action != "route":
        raise ValueError(f"unknown episode action: {action}")
    recipe = SETTINGS["route_recipe"]
    workspace_file(recipe)
    if not shutil.which(SETTINGS["episode_tool"]):
        raise ValueError(f"selected native tool is unavailable: {SETTINGS['episode_tool']}")
    route_env = _route_env()
    route = Path("routed.odb")
    before = route_stamp(route)
    result = subprocess.run(["/bin/bash", "--", recipe], env=route_env, check=False)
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
        sys.exit(f"episode: {exc}")
