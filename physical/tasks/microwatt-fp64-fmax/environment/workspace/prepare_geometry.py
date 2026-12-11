"""Project the public MPW5 die, cut rows, tracks and six hard poses onto Microwatt.

The MPW5 wrapper has different top-level ports. The core uses its own grouped
pin assignment on the same SKY130 grid. Only the geometry selected below
enters the seed. All ordinary cells and connectivity come from the issued map.
"""

import argparse
import gzip
import hashlib
import re
from pathlib import Path

# antonblanchard/microwatt-mpw5, b207c13383642fce3e79ac8df7f65bca35f90574,
# def/user_project_wrapper.def.gz.
WRAPPER_SHA256 = "12e1bc991635c97c498383c2692b4499395e023094cd9e109542dae7abcc5a48"
MASTERS = "RAM512|RAM32_1RW1R|multiply_add_64x64|Microwatt_FP_DFFRFile"


def mapped_interface(mapped: Path) -> tuple[dict[str, str], set[tuple[str, str]]]:
    text = mapped.read_text(encoding="ascii")
    if re.findall(r"^module (\w+)\(", text, re.M) != ["microwatt"]:
        raise ValueError("expected the flat mapped Microwatt core")
    declarations = re.findall(
        r"^  (input|output|inout) (?:\[(\d+):(\d+)\] )?(\w+);$", text, re.M
    )
    pins = {}
    for direction, msb, lsb, name in declarations:
        if msb:
            low, high = sorted((int(lsb), int(msb)))
            for bit in range(low, high + 1):
                pins[f"{name}[{bit}]"] = direction.upper()
        else:
            pins[name] = direction.upper()
    macros = set(re.findall(rf"^  ({MASTERS}) \\(\S+) +\(", text, re.M))
    if len(pins) != 141 or len(macros) != 6:
        raise ValueError("expected 141 scalar signal pins and six hard instances")
    return pins, macros


def bus_lanes(width: int, *names: str) -> list[str]:
    return [f"{name}[{bit}]" for bit in range(width) for name in names]


def core_pin_records(
    directions: dict[str, str],
    tracks: dict[tuple[str, str], range],
    width: int,
    height: int,
) -> list[str]:
    # Percentages reserve space around corners and separate interfaces on the
    # west edge. Related signals in each GPIO, SPI and simplebus lane stay adjacent.
    groups = [
        ("north", 10, 90, bus_lanes(32, "gpio_in", "gpio_out", "gpio_dir")),
        (
            "east",
            25,
            75,
            [
                "spi_flash_clk",
                "spi_flash_cs_n",
                *bus_lanes(
                    4, "spi_flash_sdat_i", "spi_flash_sdat_o", "spi_flash_sdat_oe"
                ),
            ],
        ),
        (
            "south",
            15,
            85,
            [
                "simplebus_clk",
                "simplebus_enabled",
                "simplebus_irq",
                *bus_lanes(8, "simplebus_bus_in", "simplebus_bus_out"),
                "simplebus_parity_in",
                "simplebus_parity_out",
            ],
        ),
        ("west", 17, 23, ["ext_clk", "ext_rst", "alt_reset"]),
        ("west", 46, 50, ["uart0_rxd", "uart0_txd"]),
        ("west", 75, 83, ["jtag_tck", "jtag_trst", "jtag_tms", "jtag_tdi", "jtag_tdo"]),
    ]
    names = [name for _, _, _, group in groups for name in group]
    if len(names) != len(set(names)) or set(names) != directions.keys():
        raise ValueError("the assignment must cover each mapped port bit exactly once")
    # Widths follow the technology LEF. Each rectangle extends 1 um into the die.
    shapes = {
        "north": "( -70 -1000 ) ( 70 0 )",
        "south": "( -70 0 ) ( 70 1000 )",
        "east": "( -1000 -150 ) ( 0 150 )",
        "west": "( 0 -150 ) ( 1000 150 )",
    }
    records = []
    for edge, start, stop, group in groups:
        vertical = edge in {"north", "south"}
        axis, layer, span = ("X", "met2", width) if vertical else ("Y", "met3", height)
        grid = tracks[axis, layer]
        legal = [pos for pos in grid if span * start <= 100 * pos <= span * stop]
        if len(legal) < len(group):
            raise ValueError(f"too few legal {layer} tracks on {edge} edge")
        for index, name in enumerate(group):
            pos = legal[index * (len(legal) - 1) // (len(group) - 1)]
            if vertical:
                x, y = pos, height if edge == "north" else 0
            else:
                x, y = width if edge == "east" else 0, pos
            records.append(
                f"- {name} + NET {name} + DIRECTION {directions[name]} + USE SIGNAL\n"
                f"  + PORT + LAYER {layer} {shapes[edge]} + FIXED ( {x} {y} ) N ;"
            )
    return records


def prepare(wrapper: Path, mapped: Path) -> str:
    with wrapper.open("rb") as stream:
        observed = hashlib.file_digest(stream, "sha256").hexdigest()
    if observed != WRAPPER_SHA256:
        raise ValueError(f"unexpected SHA-256 for {wrapper}: {observed}")
    directions, expected_macros = mapped_interface(mapped)
    macro = re.compile(
        rf"\s*- microwatt_0\.(\S+) ({MASTERS}) (\+ FIXED \( \d+ \d+ \) N ;)$"
    )
    header, components, tracks = [], {}, {}
    width = height = 0
    with gzip.open(wrapper, "rt", encoding="ascii") as stream:
        for line in stream:
            line = line.rstrip()
            if line.startswith(
                ("VERSION ", "DIVIDERCHAR ", "BUSBITCHARS ", "UNITS ", "ROW ")
            ):
                header.append(line)
            elif line == "DESIGN user_project_wrapper ;":
                header.append("DESIGN microwatt ;")
            elif line.startswith("DIEAREA "):
                _, _, width, height = map(int, re.findall(r"\d+", line))
                header.append(line)
            elif line.startswith("TRACKS "):
                _, axis, origin, _, count, _, pitch, _, layer, _ = line.split()
                start, length, step = int(origin), int(count), int(pitch)
                tracks[axis, layer] = range(start, start + length * step, step)
                header.append(line)
            elif match := macro.fullmatch(line):
                name, master, pose = match.groups()
                components[master, name] = f"- {name} {master} {pose}"
            elif line == "END COMPONENTS":
                break
    if components.keys() != expected_macros:
        raise ValueError(
            "the published and mapped hard-instance names or masters differ"
        )
    pins = core_pin_records(directions, tracks, width, height)
    return "\n".join(
        [
            *header,
            f"COMPONENTS {len(components)} ;",
            *components.values(),
            "END COMPONENTS",
            f"PINS {len(pins)} ;",
            *pins,
            "END PINS",
            "END DESIGN",
            "",
        ]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wrapper-def", required=True, type=Path)
    parser.add_argument("--mapped", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = prepare(args.wrapper_def, args.mapped)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output.encode("ascii"))
