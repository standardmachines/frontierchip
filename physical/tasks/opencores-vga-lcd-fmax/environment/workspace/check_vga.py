"""Check the complete OpenCores regression transcript and count exercised display frames."""

import argparse
import re
from collections.abc import Iterable
from pathlib import Path


def checked_frames(lines: Iterable[str]) -> int:
    sections = []
    frames = []
    for line in lines:
        summary = re.search(r"\bTotal ERRORS:\s*(\d+)\b", line)
        if summary:
            if int(summary[1]):
                raise ValueError(line.strip())
        elif re.search(r"\berrors?\b|\bfatal\b", line, re.IGNORECASE):
            raise ValueError(line.strip())
        if match := re.fullmatch(
            r"VGA_CHECKED (reg_test|tim_test|pd1_test|pd2_test|ur_test)\s*", line
        ):
            sections.append(match[1])
        if match := re.fullmatch(r"VGA_PIXEL_FRAMES (\d+)\s*", line):
            frames.append(int(match[1]))
    if sections != ["reg_test", "tim_test", "pd1_test", "pd2_test", "ur_test"]:
        raise ValueError("incomplete or repeated VGA regression")
    if len(frames) != 1 or frames[0] <= 0:
        raise ValueError("missing positive display frame count")
    return frames[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", type=Path)
    with parser.parse_args().transcript.open() as stream:
        print(checked_frames(stream))
