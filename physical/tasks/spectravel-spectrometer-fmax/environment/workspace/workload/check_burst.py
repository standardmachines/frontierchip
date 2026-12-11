"""Run the native RTL and mapped checkers on the finite five-frame spectrum burst."""

from pathlib import Path
from tempfile import TemporaryDirectory

from replay import replay


def check(public: Path) -> None:
    """Select the burst testbench for both executions of the issued spectrum oracle."""
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for name in ("rtl", "mapped", "technology"):
            (root / name).symlink_to(public / name, target_is_directory=True)
        source = public / "workload"
        workload = root / "workload"
        workload.mkdir()
        for name in (
            "user_proj_example_sim.v",
            "configuration.svh",
            "input.txt",
            "GoldenData.txt",
        ):
            (workload / name).symlink_to(source / name)
        (workload / "replay_tb.sv").symlink_to(source / "spectrum_burst.sv")
        replay(root, mapped=False)
        replay(root, mapped=True)


if __name__ == "__main__":
    check(Path(__file__).resolve().parents[1])
