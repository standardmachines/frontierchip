"""Build the native clock-interface view from OpenSTA's resolved Basilisk queries."""

import re
from pathlib import Path

INTERFACES = re.compile(
    r"^(set_input_delay|set_output_delay|set_sense|set_clock_sense|set_data_check)\b"
)
REFERENCE = re.compile(r" -reference_pin \[get_(?:ports|pins) \{[^{}\n]+\}\]")


def project_clock_interfaces(work: Path, canonical: Path) -> Path:
    """Preserve original I/O delays and account for native unsupported clock relations."""
    # The stock writer omits I/O latency flags and data-check clock selectors.
    # Use the source calls already evaluated against the frozen mapped design.
    from timing_view import statements

    calls = work / "basilisk-source-constraints.sdc"
    output = work / "basilisk-route-interfaces.sdc"
    omissions = work / "unsupported-interfaces.sdc"
    selected = []
    with omissions.open("w") as omitted:
        for statement in statements(calls.read_text()):
            match = INTERFACES.match(statement)
            if not match:
                raise ValueError(f"unexpected captured timing command: {statement!r}")
            if match[1] in {"set_sense", "set_clock_sense", "set_data_check"}:
                omitted.write(statement)
                continue
            if " -reference_pin " in statement:
                projected, removed = REFERENCE.subn("", statement)
                if removed != 1:
                    raise ValueError(f"unresolved I/O reference pin in {statement!r}")
                omitted.write(statement)
                statement = projected
            selected.append(statement)

    replaced = False
    with output.open("w") as stream:
        for statement in statements(canonical.read_text()):
            if INTERFACES.match(statement):
                if not replaced:
                    stream.writelines(selected)
                    replaced = True
            else:
                stream.write(statement)
    if not selected or not replaced:
        raise ValueError("expected resolved Basilisk I/O constraints")
    print(
        f"Resolved source constraints: {calls}. Native interface changes: {omissions}.",
        flush=True,
    )
    return output
