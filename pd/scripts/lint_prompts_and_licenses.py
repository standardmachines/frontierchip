#!/usr/bin/env python3
"""Validate FrontierChip PD prompts against active SDCs, corners, EDAP formula, and licenses.

Checks every block and task in pd/index.json for:
1. Prompt-vs-SDC consistency (units, clocks & generated clocks, waveforms,
   I/O min/max delays, active vs commented port constraints, set_ideal_network,
   set_false_path, and set_max_delay disclosures).
2. Timing-corner disclosures (fast-corner FF libraries explicitly disclosed).
3. Signoff disclosure: the single graded corner, what routing DRC covers, and checks not run.
4. Signoff rules: each task's signoff-rules.md is current, matches the starting layout it
   was measured on, and is referenced by the prompt, which states the same well-tap limits.
5. EDAP per-axis cap formula in every -edap task.
6. Copyleft corresponding source and full license text completeness across all
   blocks and THIRD_PARTY_NOTICES.md.

Prompts must also state Liberty fanout defaults, say what sets environment values that the SDC
reads, call the workload checks in their openings hosted, and say that the supplied route may not
pass signoff. No workspace SDC may disagree with the graded constraints, except upstream sources
that the prompt names.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signoff_rules

WORKSPACE = "environment/workspace"
OBJECTIVES = ("area", "edap", "fmax", "power")
EDAP_ONLY_OBJECTIVES = ("edap",)
RELEASE_OBJECTIVES: dict[str, tuple[str, ...]] = {
    "1.0": OBJECTIVES,
    "1.1": OBJECTIVES,
    "1.2": OBJECTIVES,
    "1.5": EDAP_ONLY_OBJECTIVES,
}


def active_objectives(release: str | None) -> tuple[str, ...]:
    """Return the required objectives for a FrontierChip release version."""
    if release is None:
        return OBJECTIVES
    match = re.fullmatch(r"([0-9]+\.[0-9]+)\.[0-9]+(?:-regraded)?", release.strip())
    if not match or match.group(1) not in RELEASE_OBJECTIVES:
        raise ValueError(f"unsupported or invalid release version: {release!r}")
    return RELEASE_OBJECTIVES[match.group(1)]

# Minimum full-text sizes (bytes) to distinguish real license texts from short headers.
MIN_LGPL21_BYTES = 20_000
MIN_GPL3_BYTES = 30_000
MIN_SHL051_BYTES = 9_500
MIN_APACHE2_BYTES = 10_000

# Unmodified upstream trees, which keep their own constraints.
UPSTREAM_SOURCES = ("console/", "dataset/", "reference/")

# Verified SHA-256 digests of canonical full license texts for unmaterialized blobs.json entries.
KNOWN_LICENSE_SHA256: dict[str, frozenset[str]] = {
    "LGPL-2.1": frozenset(
        {"20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95"}
    ),
    "GPL-3.0": frozenset(
        {"81cbae84a29ce7e770bf2bc7b178e50bda0ce8de6067aba661b0bc7b05b562f8"}
    ),
    "SHL-0.51": frozenset(
        {
            "6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7",
            "0b41106a9d0de1cf6ab4ea56bedf677503085c0570248f37fe2cdf657a5e72601",
        }
    ),
    "Apache-2.0": frozenset(
        {"cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"}
    ),
}

# `default_max_fanout` of Liberty files that are only in blobs.json.
# OpenSTA applies it whenever it is stricter than the SDC limit.
KNOWN_DEFAULT_MAX_FANOUT: dict[str, int] = {
    # IHP sg13g2_stdcell_typ_1p20V_25C
    "968b0cfdcefc49a88d9a5c48874769eaad9aba3509e1240b5e14a821bb07a3c4": 8,
}

# Names a workload check, as opposed to a replay period or a local signoff check.
WORKLOAD_CHECK = re.compile(
    r"\b(?:replay(?! (?:period|rate|cycle))|simulation|oracle|verification|verified"
    r"|(?<!connectivity )checks)\b"
)

BASILISK_REQUIRED_APBUART_FILES: tuple[str, ...] = (
    "source/apb_uart/Bender.yml",
    "source/apb_uart/COPYING.LESSER",
    "source/apb_uart/src/apb_uart.sv",
    "source/apb_uart/src/apb_uart_wrap.sv",
    "source/apb_uart/src/reg_uart_wrap.sv",
    "source/apb_uart/src/slib_clock_div.sv",
    "source/apb_uart/src/slib_counter.sv",
    "source/apb_uart/src/slib_edge_detect.sv",
    "source/apb_uart/src/slib_fifo.sv",
    "source/apb_uart/src/slib_input_filter.sv",
    "source/apb_uart/src/slib_input_sync.sv",
    "source/apb_uart/src/slib_mv_filter.sv",
    "source/apb_uart/src/uart_baudgen.sv",
    "source/apb_uart/src/uart_interrupt.sv",
    "source/apb_uart/src/uart_receiver.sv",
    "source/apb_uart/src/uart_transmitter.sv",
)

COPYLEFT_SOURCE_BLOCKS: dict[str, tuple[str, ...]] = {
    "basilisk-digital": ("source/apb_uart/src/",),
    "streaming-gzip-compressor": ("source/RTL/",),
    "opencores-ethmac": ("rtl/",),
    "opencores-vga-lcd": ("chipbench/",),
    "zipcpu-fft2048": ("rtl/",),
    "microwatt-fp64": ("reference/",),
}

GZIP_SYNTHESIS_SCRIPTS: tuple[str, ...] = (
    "source/REBUILD.md",
    "source/infer.ys",
    "source/map_memories.py",
    "source/memory.sv",
    "source/synth.ys",
    "source/cells.ys",
    "source/fakeram.cfg",
)


# Facts every prompt must state about signoff, as label -> pattern.
SIGNOFF_DISCLOSURE: dict[str, str] = {
    "technology LEF rules": r"technology LEF rules",
    "single graded corner": (
        r"at one corner only \((?:typical|fast|slow), \d\.\d\d V, -?\d+ °C[^)]*\)"
    ),
    "no device-level LVS": r"does not run [^.]*device-level LVS",
    "no foundry DRC decks": r"does not run [^.]*foundry DRC decks",
    "no noise or crosstalk analysis": r"does not run [^.]*noise and crosstalk analysis",
}


@dataclass(frozen=True)
class Finding:
    """Single prompt, timing-corner, or license validation failure."""

    category: str
    scope: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.category}] {self.scope}: {self.detail}"


def _join_tcl_lines(sdc_text: str) -> list[str]:
    """Return uncommented Tcl statements with backslash line continuations joined."""
    statements: list[str] = []
    buf = ""
    for raw in sdc_text.splitlines():
        line = raw.strip()
        if not buf and (not line or line.startswith("#")):
            continue
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        if buf.strip() and not buf.strip().startswith("#"):
            statements.append(buf.strip())
        buf = ""
    if buf.strip() and not buf.strip().startswith("#"):
        statements.append(buf.strip())
    return statements


def _parse_tcl_vars(statements: list[str]) -> dict[str, str]:
    """Extract simple scalar `set var value` assignments from SDC statements."""
    env: dict[str, str] = {}
    for stmt in statements:
        m = re.match(r'^set\s+([A-Za-z_][A-Za-z0-9_]*)\s+([^\s\[\{"]+|"[^"]+")$', stmt)
        if m:
            var, val = m.group(1), m.group(2).strip('"')
            for k, v in env.items():
                val = val.replace(f"${k}", v).replace(f"${{{k}}}", v)
            env[var] = val
    return env


def _expand_vars(token: str, env: dict[str, str]) -> str:
    out = token.strip('"{}')
    for k, v in env.items():
        out = out.replace(f"${k}", v).replace(f"${{{k}}}", v)
    return out


def _extract_sdc_clocks(statements: list[str], env: dict[str, str]) -> tuple[list[str], list[str]]:
    """Return (primary_clocks, generated_clocks) defined by active SDC commands."""
    primary: list[str] = []
    generated: list[str] = []
    for stmt in statements:
        if stmt.startswith("create_clock "):
            m = re.search(r"-name\s+(\S+)", stmt)
            if m:
                name = _expand_vars(m.group(1), env)
                if name not in primary:
                    primary.append(name)
        elif stmt.startswith("create_generated_clock "):
            m = re.search(r"-name\s+(\S+)", stmt)
            if m:
                name = _expand_vars(m.group(1), env)
                if name not in generated:
                    generated.append(name)
    return primary, generated


def _extract_uniform_io_delays(
    statements: list[str], env: dict[str, str]
) -> dict[str, float]:
    """Extract uniform [all_inputs -no_clocks] / [all_outputs] min/max delays."""
    delays: dict[str, float] = {}
    for stmt in statements:
        for cmd, key_prefix, target_pat in (
            ("set_input_delay", "in", r"\[all_inputs\s+-no_clocks\]"),
            ("set_output_delay", "out", r"\[all_outputs\]"),
        ):
            if not stmt.startswith(cmd + " "):
                continue
            if not re.search(target_pat, stmt):
                continue
            for flag in ("-max", "-min"):
                m = re.search(rf"{flag}\s+([^\s\[]+)", stmt)
                if m:
                    raw = _expand_vars(m.group(1), env)
                    try:
                        delays[f"{key_prefix}_{flag[1:]}"] = float(raw)
                    except ValueError:
                        pass
    return delays


def _read_workspace_file(
    ws_dir: Path,
    rel: str,
    blob_map: dict[str, dict[str, Any]],
    blob_dir: Path | None,
) -> bytes | None:
    """Read a workspace file from disk or an optional local blob cache."""
    disk_path = ws_dir / rel
    if disk_path.is_file():
        return disk_path.read_bytes()
    if blob_dir is not None and rel in blob_map:
        candidate = blob_dir / blob_map[rel]["sha256"]
        if candidate.is_file():
            return candidate.read_bytes()
    return None


def _check_prompt_vs_sdc(
    task_id: str,
    block: dict[str, Any],
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, dict[str, Any]],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Validate prompt statements against the active SDC constraints."""
    inputs = objective.get("inputs", {})
    sdc_paths = sorted(
        set(inputs.get("timing_constraints", ())) | set(inputs.get("route_constraints", ()))
    )
    if not sdc_paths:
        findings.append(Finding("sdc", task_id, "no active SDC declared in objective.json"))
        return

    combined_statements: list[str] = []
    combined_raw = ""
    for rel in sdc_paths:
        data = _read_workspace_file(ws_dir, rel, blob_map, blob_dir)
        if data is None:
            continue
        text = data.decode("utf-8", errors="replace")
        combined_raw += "\n" + text
        combined_statements.extend(_join_tcl_lines(text))

    if not combined_statements:
        return

    env = _parse_tcl_vars(combined_statements)
    primary_clocks, generated_clocks = _extract_sdc_clocks(combined_statements, env)
    all_clocks = primary_clocks + generated_clocks

    # 1. Units contradiction check (e.g. ASAP7 native ps/fF claimed as ns/fF).
    declares_ns = bool(
        re.search(r"\bset_(?:cmd_)?units\b.*-time\s+ns\b", combined_raw)
    )
    if block["pdk"] == "asap7" and not declares_ns:
        if re.search(r"sets command units to ns", instruction, re.IGNORECASE):
            findings.append(
                Finding(
                    "prompt_sdc",
                    task_id,
                    "prompt claims SDC sets command units to ns, but ASAP7 SDC uses native ps/fF",
                )
            )

    # 2. Clock count and clock-name coverage (including create_generated_clock).
    for clk in all_clocks:
        if clk not in instruction:
            findings.append(
                Finding(
                    "prompt_sdc",
                    task_id,
                    f"active SDC clock {clk!r} is not mentioned in instruction.md",
                )
            )
    if len(all_clocks) >= 2 and re.search(r"\bSingle clock\b", instruction):
        findings.append(
            Finding(
                "prompt_sdc",
                task_id,
                f"prompt claims 'Single clock' but active SDC defines {len(all_clocks)} clocks: {all_clocks}",
            )
        )

    # 3. set_ideal_network false-claim check.
    has_ideal_network = any(
        stmt.startswith("set_ideal_network ") for stmt in combined_statements
    )
    if "set_ideal_network" in instruction and not has_ideal_network:
        findings.append(
            Finding(
                "prompt_sdc",
                task_id,
                "prompt claims set_ideal_network, but active SDC has no active set_ideal_network command",
            )
        )

    # 4. set_false_path and set_max_delay disclosure checks.
    has_false_path = any(
        stmt.startswith("set_false_path ") for stmt in combined_statements
    )
    if has_false_path and not re.search(
        r"set_false_path|false[\s-]path", instruction, re.IGNORECASE
    ):
        findings.append(
            Finding(
                "prompt_sdc",
                task_id,
                "active SDC contains set_false_path exceptions not mentioned in instruction.md",
            )
        )
    has_max_delay = any(
        stmt.startswith("set_max_delay ") for stmt in combined_statements
    )
    if has_max_delay and not re.search(
        r"set_max_delay|max[\s-]delay", instruction, re.IGNORECASE
    ):
        findings.append(
            Finding(
                "prompt_sdc",
                task_id,
                "active SDC contains set_max_delay constraints not mentioned in instruction.md",
            )
        )

    # 5. Uniform I/O min/max delay numeric consistency check.
    io_delays = _extract_uniform_io_delays(combined_statements, env)
    for label, key_max, key_min, pat in (
        (
            "input delay",
            "in_max",
            "in_min",
            r"(-?\d+(?:\.\d+)?)\s*ns\s+max\s*/\s*(-?\d+(?:\.\d+)?)\s*ns\s+min(?:\s+input)?\s+delay",
        ),
        (
            "output delay",
            "out_max",
            "out_min",
            r"outputs?\s+take\s+(-?\d+(?:\.\d+)?)\s*ns\s+max\s*/\s*(-?\d+(?:\.\d+)?)\s*ns\s+min(?:\s+output)?\s+delay",
        ),
    ):
        if key_max in io_delays and key_min in io_delays:
            m = re.search(pat, instruction, re.IGNORECASE)
            if m:
                p_max, p_min = float(m.group(1)), float(m.group(2))
                if abs(p_max - io_delays[key_max]) > 1e-6 or abs(p_min - io_delays[key_min]) > 1e-6:
                    findings.append(
                        Finding(
                            "prompt_sdc",
                            task_id,
                            f"prompt {label} ({p_max}/{p_min} ns) contradicts SDC ({io_delays[key_max]}/{io_delays[key_min]} ns)",
                        )
                    )

    # 6. Active vs default-0 port-group input delay check (e.g. mempool-tile swapped master/slave).
    active_input_patterns: set[str] = set()
    for stmt in combined_statements:
        if stmt.startswith("set_input_delay "):
            m = re.search(r"name\s*=~\s*([A-Za-z0-9_*]+)", stmt)
            if m:
                active_input_patterns.add(m.group(1))
    for m in re.finditer(
        r"`([A-Za-z0-9_*]+)`\s+inputs?\s+keeping\s+the\s+0\s*ns\s+default",
        instruction,
    ):
        pat_name = m.group(1)
        if pat_name in active_input_patterns:
            findings.append(
                Finding(
                    "prompt_sdc",
                    task_id,
                    f"prompt claims {pat_name!r} keeps 0 ns default, but active SDC constrains it with set_input_delay",
                )
            )

    # 7. Basilisk clk_hyp_rwdsi nominal falling-edge arithmetic check.
    if block["id"] == "basilisk-digital" and "clk_hyp_rwdsi" in combined_raw:
        m_period = re.search(
            r"set\s+TCK_SYS\s+(?:\[expr\s+\{[^}]*:\s*([0-9.]+)\}\]|([0-9.]+))",
            combined_raw,
        )
        if m_period:
            period_ps = round(float(m_period.group(1) or m_period.group(2)) * 1000)
            high_ps = period_ps - (period_ps // 2)
            rise_ps = (833 + 1000) % period_ps
            fall_ns = (rise_ps + high_ps) * 0.001
            rise_ns = rise_ps * 0.001
            m_wave = re.search(
                r"clk_hyp_rwdsi.*?rising at ([0-9.]+)\s*ns and falling at ([0-9.]+)\s*ns",
                instruction,
            )
            if m_wave:
                p_rise, p_fall = float(m_wave.group(1)), float(m_wave.group(2))
                if abs(p_rise - rise_ns) > 1e-4 or abs(p_fall - fall_ns) > 1e-4:
                    findings.append(
                        Finding(
                            "prompt_sdc",
                            task_id,
                            f"prompt clk_hyp_rwdsi edges ({p_rise}/{p_fall} ns) contradict nominal SDC ({rise_ns:.3f}/{fall_ns:.3f} ns)",
                        )
                    )


def _check_timing_corner(
    task_id: str,
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, dict[str, Any]],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Ensure fast-corner (FF) standard-cell libraries are explicitly disclosed in prompts."""
    tech = objective.get("inputs", {}).get("technology", ())
    std_libs = [
        p
        for p in tech
        if ".lib" in p
        and not any(
            tok in p.lower()
            for tok in (
                "sram", "fakeram", "ram", "rom", "mem", "delay",
                "plate", "logo", "id", "io", "multiply", "permutation", "dffr",
            )
        )
    ]
    ff_libs = [p for p in std_libs if re.search(r"[_-]FF[_.-]", Path(p).name)]
    tt_libs = [
        p for p in std_libs if re.search(r"[_-](?:TT|tt|typ)[_.-]", Path(p).name)
    ]
    # Also inspect Liberty headers when local blobs are available.
    if not ff_libs and blob_dir is not None:
        for lp in std_libs[:2]:
            raw = _read_workspace_file(ws_dir, lp, blob_map, blob_dir)
            if raw is None:
                continue
            head = (
                gzip.decompress(raw)[:4096].decode("utf-8", errors="replace")
                if lp.endswith(".gz")
                else raw[:4096].decode("utf-8", errors="replace")
            )
            if "PVT_0P77V_0C" in head or re.search(r"library\s*\([^)]*_FF_", head):
                ff_libs.append(lp)

    disclosed = re.search(r"at one corner only \((typical|fast|slow),", instruction)
    if disclosed and (disclosed[1] == "fast") != bool(ff_libs):
        findings.append(
            Finding("corner", task_id, f"prompt says {disclosed[1]} corner, libraries disagree")
        )
    if ff_libs and not tt_libs:
        required_tokens = ("FF", "PVT_0P77V_0C", "0.77 V")
        missing = [tok for tok in required_tokens if tok not in instruction]
        if missing:
            findings.append(
                Finding(
                    "corner",
                    task_id,
                    f"fast-corner standard-cell libs used ({Path(ff_libs[0]).name}) "
                    f"but instruction.md omits corner disclosure token(s): {missing}",
                )
            )


def _check_signoff_disclosure(task_id: str, instruction: str, findings: list[Finding]) -> None:
    """Require one disclosure of the graded corner and of the checks signoff does not run."""
    lines = [
        line for line in instruction.splitlines() if line.startswith("Zero routing DRC means ")
    ]
    if len(lines) != 1:
        findings.append(
            Finding(
                "disclosure",
                task_id,
                f"instruction.md needs one signoff disclosure paragraph, found {len(lines)}",
            )
        )
        return
    missing = [
        label
        for label, pattern in SIGNOFF_DISCLOSURE.items()
        if not re.search(pattern, lines[0])
    ]
    if missing:
        findings.append(
            Finding("disclosure", task_id, f"signoff disclosure does not state: {missing}")
        )


def _check_timing_derates(
    task_id: str,
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, Any],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Require the prompt to mention timing derates that the graded SDC applies."""
    derated = any(
        re.search(rb"^\s*set_timing_derate\b", raw, re.M)
        for path in objective.get("inputs", {}).get("timing_constraints", [])
        if (raw := _read_workspace_file(ws_dir, path, blob_map, blob_dir)) is not None
    )
    if derated and not re.search(r"\bderat", instruction):
        findings.append(
            Finding("disclosure", task_id, "prompt does not mention the SDC's timing derates")
        )


def _check_default_fanout(
    task_id: str,
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, Any],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Require the prompt to state a Liberty fanout default, which the SDC does not show."""
    for path in objective.get("inputs", {}).get("technology", []):
        if not path.endswith(".lib"):
            continue
        limit = KNOWN_DEFAULT_MAX_FANOUT.get(blob_map.get(path, {}).get("sha256", ""))
        if limit is None:
            raw = _read_workspace_file(ws_dir, path, blob_map, blob_dir) or b""
            match = re.search(rb"^\s*default_max_fanout\s*:\s*([\d.]+)", raw, re.M)
            # Pad-ring supply cells carry a default but have no output to limit.
            if not match or not re.search(rb"\bdirection\s*:\s*\"?output\b", raw):
                continue
            limit = int(float(match[1]))
        if not re.search(rf"Liberty default of {limit}\b|to {limit} loads\b", instruction):
            findings.append(
                Finding(
                    "fanout",
                    task_id,
                    f"prompt does not state default_max_fanout {limit} from {Path(path).name}",
                )
            )


def _check_sdc_environment(
    task_id: str,
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, Any],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Require the prompt to say what sets the environment values an SDC cannot run without."""
    for path in objective.get("inputs", {}).get("timing_constraints", []):
        raw = _read_workspace_file(ws_dir, path, blob_map, blob_dir) or b""
        active = re.sub(r"^\s*#.*$", "", raw.decode("utf-8", errors="replace"), flags=re.M)
        needed = set(re.findall(r"\$::env\((\w+)\)", active))
        needed -= set(re.findall(r"info exists ::env\((\w+)\)", active))
        if needed and "routes/inputs.tcl" not in instruction:
            findings.append(
                Finding(
                    "environment",
                    task_id,
                    f"{path} reads {sorted(needed)} but the prompt does not name routes/inputs.tcl",
                )
            )


def _check_opening(task_id: str, instruction: str, findings: list[Finding]) -> None:
    """Require the opening to say that workload checks are hosted, since agents cannot run them."""
    opening = instruction.split("\nWork in ")[0]
    for sentence in re.split(r"(?<=[.;?!])\s+", opening):
        if WORKLOAD_CHECK.search(sentence) and not re.search(
            r"\bhosted\b|only after submission", sentence
        ):
            findings.append(
                Finding("opening", task_id, f"workload check is not called hosted: {sentence}")
            )


def _check_supplied_route(task_id: str, instruction: str, findings: list[Finding]) -> None:
    """Require the prompt to say that the supplied route is not a ready submission."""
    if "`make route`" in instruction and "may not pass signoff" not in instruction:
        findings.append(
            Finding("route", task_id, "prompt does not say that the supplied route may not pass signoff")
        )


def _check_extra_constraints(
    task_id: str,
    instruction: str,
    objective: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, Any],
    findings: list[Finding],
) -> None:
    """Reject SDC files that disagree with the graded ones, except named upstream sources."""
    digests = {
        path.relative_to(ws_dir).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in ws_dir.rglob("*.sdc")
    } | {path: entry["sha256"] for path, entry in blob_map.items() if path.endswith(".sdc")}
    graded = objective.get("inputs", {}).get("timing_constraints", [])
    accepted = {digests[path] for path in graded if path in digests}
    for path, digest in sorted(digests.items()):
        if path in graded or digest in accepted:
            continue
        if not path.startswith(UPSTREAM_SOURCES):
            problem = f"{path} differs from the graded constraints; remove it"
        elif f"`{path}`" not in instruction:
            problem = f"prompt does not say that signoff ignores {path}"
        else:
            continue
        findings.append(Finding("constraints", task_id, problem))


def _check_edap_prompt(task_id: str, instruction: str, findings: list[Finding]) -> None:
    """Verify per-axis cap at 1.0 in -edap prompts."""
    if re.search(
        r"\(\(\s*A_0\s*/\s*A\s*\)\s*\*\s*\(\s*E_0\s*/\s*E\s*\)\s*\*\s*\(\s*f\s*/\s*f_max_0\s*\)\)\s*\^\s*\(1/3\)",
        instruction,
    ):
        findings.append(
            Finding(
                "edap",
                task_id,
                "instruction.md still states uncapped EDAP formula without min(1, ...) per-axis cap",
            )
        )
    capped_re = re.compile(
        r"\(\s*min\(\s*1\s*,\s*A_0\s*/\s*A\s*\)\s*\*\s*min\(\s*1\s*,\s*E_0\s*/\s*E\s*\)\s*\*\s*min\(\s*1\s*,\s*f\s*/\s*f_max,0\s*\)\s*\)\s*\^\s*\(1/3\)"
    )
    if not capped_re.search(instruction):
        findings.append(
            Finding(
                "edap",
                task_id,
                "instruction.md missing capped EDAP formula (min(1, A_0/A) * min(1, E_0/E) * min(1, f/f_max,0))^(1/3)",
            )
        )


def _find_full_license(
    ws_dir: Path,
    blob_map: dict[str, dict[str, Any]],
    blob_dir: Path | None,
    *,
    min_bytes: int,
    required_substrings: tuple[str, ...],
    known_sha256: frozenset[str] = frozenset(),
    name_filter: re.Pattern[str] | None = None,
) -> bool:
    """Return True if any committed (or cached/verified-digest blob) file matches the full license."""
    candidates: list[str] = [
        p.relative_to(ws_dir).as_posix() for p in ws_dir.rglob("*") if p.is_file()
    ]
    candidates.extend(rel for rel in blob_map if rel not in candidates)
    for rel in sorted(candidates):
        if name_filter is not None and not name_filter.search(rel):
            continue
        size = (
            (ws_dir / rel).stat().st_size
            if (ws_dir / rel).is_file()
            else int(blob_map[rel]["size"])
        )
        if size < min_bytes:
            continue
        data = _read_workspace_file(ws_dir, rel, blob_map, blob_dir)
        if data is None:
            if rel in blob_map and blob_map[rel].get("sha256") in known_sha256:
                return True
            continue
        text = data.decode("utf-8", errors="replace")
        if all(sub.lower() in text.lower() for sub in required_substrings):
            return True
    return False


def _check_licenses(
    task_id: str,
    block: dict[str, Any],
    ws_dir: Path,
    blob_map: dict[str, dict[str, Any]],
    blob_dir: Path | None,
    findings: list[Finding],
) -> None:
    """Verify full copyleft/SHL license texts and non-empty corresponding source."""
    bid = block["id"]
    lic_decl = f"{block.get('license', '')} {block.get('license_full', '')}"
    all_ws = {
        p.relative_to(ws_dir).as_posix() for p in ws_dir.rglob("*") if p.is_file()
    } | set(blob_map)

    # 1. LGPL-2.1 full text check.
    if "LGPL-2.1" in lic_decl:
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_LGPL21_BYTES,
            required_substrings=("GNU LESSER GENERAL PUBLIC LICENSE", "Version 2.1"),
            known_sha256=KNOWN_LICENSE_SHA256["LGPL-2.1"],
        ):
            findings.append(
                Finding("license", task_id, "missing full LGPL-2.1 license text (>=20 KB)")
            )

    # 2. LGPL-3.0 requires both LGPL-3.0 and full GPL-3.0 text (LGPL-3.0 §3(b)/§4(b)).
    if "LGPL-3.0" in lic_decl:
        has_lgpl3 = any("lgpl-3.0" in p.lower() for p in all_ws)
        if not has_lgpl3:
            findings.append(
                Finding("license", task_id, "missing LGPL-3.0 notice file")
            )
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_GPL3_BYTES,
            required_substrings=("GNU GENERAL PUBLIC LICENSE", "Version 3"),
            known_sha256=KNOWN_LICENSE_SHA256["GPL-3.0"],
        ):
            findings.append(
                Finding(
                    "license",
                    task_id,
                    "LGPL-3.0 block missing accompanying full GPL-3.0 text (>=30 KB)",
                )
            )

    # 3. GPL-3.0 full text check.
    if re.search(r"(?<!L)GPL-3\.0", lic_decl):
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_GPL3_BYTES,
            required_substrings=("GNU GENERAL PUBLIC LICENSE", "Version 3"),
            known_sha256=KNOWN_LICENSE_SHA256["GPL-3.0"],
        ):
            findings.append(
                Finding("license", task_id, "missing full GPL-3.0 license text (>=30 KB)")
            )

    # 4. SHL-0.51 full text check (and explicit SHL-0.51.txt + Apache-2.0.txt for cva6-core).
    if "SHL-0.51" in lic_decl:
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_SHL051_BYTES,
            required_substrings=("SOLDERPAD HARDWARE LICENSE", "0.51"),
            known_sha256=KNOWN_LICENSE_SHA256["SHL-0.51"],
        ):
            findings.append(
                Finding("license", task_id, "missing full SHL-0.51 license text (>=9.5 KB)")
            )
    if bid == "cva6-core":
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_SHL051_BYTES,
            required_substrings=("SOLDERPAD HARDWARE LICENSE", "0.51"),
            known_sha256=KNOWN_LICENSE_SHA256["SHL-0.51"],
            name_filter=re.compile(r"(?:^|/)SHL-0\.51\.txt$"),
        ):
            findings.append(
                Finding("license", task_id, "cva6-core missing explicit SHL-0.51.txt")
            )
        if not _find_full_license(
            ws_dir,
            blob_map,
            blob_dir,
            min_bytes=MIN_APACHE2_BYTES,
            required_substrings=("Apache License", "Version 2.0"),
            known_sha256=KNOWN_LICENSE_SHA256["Apache-2.0"],
            name_filter=re.compile(r"(?:^|/)Apache-2\.0\.txt$"),
        ):
            findings.append(
                Finding("license", task_id, "cva6-core missing explicit Apache-2.0.txt")
            )

    # 5. Non-empty copyleft corresponding source check.
    if bid in COPYLEFT_SOURCE_BLOCKS:
        prefixes = COPYLEFT_SOURCE_BLOCKS[bid]
        rtl_files = [
            p
            for p in all_ws
            if p.startswith(prefixes) and p.endswith((".v", ".sv", ".vhdl", ".vhd"))
        ]
        if not rtl_files:
            findings.append(
                Finding(
                    "license",
                    task_id,
                    f"copyleft block missing corresponding RTL under {prefixes}",
                )
            )
    if bid == "basilisk-digital":
        for req in BASILISK_REQUIRED_APBUART_FILES:
            if req not in all_ws:
                findings.append(
                    Finding(
                        "license",
                        task_id,
                        f"basilisk-digital missing LGPL-2.1 file {req}",
                    )
                )
            else:
                size = (
                    (ws_dir / req).stat().st_size
                    if (ws_dir / req).is_file()
                    else int(blob_map[req]["size"])
                )
                if size == 0:
                    findings.append(
                        Finding("license", task_id, f"empty copyleft source file {req}")
                    )
    if bid == "streaming-gzip-compressor":
        for req in GZIP_SYNTHESIS_SCRIPTS:
            if req not in all_ws:
                findings.append(
                    Finding(
                        "license",
                        task_id,
                        f"streaming-gzip-compressor missing GPL-3.0 synthesis script {req}",
                    )
                )


def _check_third_party_notices(
    repo_root: Path, blocks: list[dict[str, Any]], findings: list[Finding]
) -> None:
    """Validate THIRD_PARTY_NOTICES.md coverage for every block and copyleft entries."""
    notices_path = repo_root / "THIRD_PARTY_NOTICES.md"
    if not notices_path.is_file():
        findings.append(Finding("notices", "THIRD_PARTY_NOTICES.md", "file not found"))
        return
    text = notices_path.read_text(encoding="utf-8")
    for block in blocks:
        if f"`{block['id']}`" not in text:
            findings.append(
                Finding(
                    "notices",
                    "THIRD_PARTY_NOTICES.md",
                    f"block `{block['id']}` missing from THIRD_PARTY_NOTICES.md",
                )
            )
    copyleft_idx = text.find("### Copyleft Corresponding Source")
    if copyleft_idx < 0:
        findings.append(
            Finding(
                "notices",
                "THIRD_PARTY_NOTICES.md",
                "missing '### Copyleft Corresponding Source' section",
            )
        )
        return
    copyleft_section = text[copyleft_idx:]
    released = {block["id"] for block in blocks}
    for req_block in (
        "basilisk-digital",
        "streaming-gzip-compressor",
        "opencores-ethmac",
        "opencores-vga-lcd",
        "zipcpu-fft2048",
        "microwatt-fp64",
    ):
        if req_block in released and f"`{req_block}`" not in copyleft_section:
            findings.append(
                Finding(
                    "notices",
                    "THIRD_PARTY_NOTICES.md",
                    f"copyleft block `{req_block}` missing from Copyleft Corresponding Source section",
                )
            )


def lint_repo(
    repo_root: Path,
    *,
    blob_dir: Path | None = None,
) -> list[Finding]:
    """Run all prompt-vs-SDC, corner, EDAP, and license checks across a FrontierChip repo."""
    repo_root = repo_root.resolve()
    pd_dir = repo_root / "pd"
    index_path = pd_dir / "index.json"
    if not index_path.is_file():
        return [Finding("catalog", str(index_path), "pd/index.json not found")]

    index_doc = json.loads(index_path.read_text(encoding="utf-8"))
    blocks = index_doc.get("blocks", [])
    tasks = index_doc.get("tasks", [])
    blocks_by_id = {b["id"]: b for b in blocks}

    findings: list[Finding] = []
    release_path = pd_dir / "RELEASE"
    release = (
        release_path.read_text(encoding="utf-8").strip()
        if release_path.is_file()
        else index_doc.get("release")
    )
    if release is not None and not isinstance(release, str):
        findings.append(
            Finding("catalog", "pd/index.json", f"unsupported or invalid release version: {release!r}")
        )
        objectives = OBJECTIVES
    else:
        try:
            objectives = active_objectives(release)
        except ValueError as exc:
            findings.append(Finding("catalog", "pd/index.json", str(exc)))
            objectives = OBJECTIVES
    expected = sorted(f"{name}-{goal}" for name in blocks_by_id for goal in objectives)
    if not blocks or len(blocks_by_id) != len(blocks) or sorted(t["task_id"] for t in tasks) != expected:
        findings.append(
            Finding(
                "catalog",
                "pd/index.json",
                f"every block needs exactly its {len(objectives)} task(s) ({', '.join(objectives)})",
            )
        )

    _check_third_party_notices(repo_root, blocks, findings)
    signoff_facts = signoff_rules.load_facts()

    for row in sorted(tasks, key=lambda r: r["task_id"]):
        task_id = row["task_id"]
        block = blocks_by_id[row["block_id"]]
        task_dir = pd_dir / "tasks" / task_id
        ws_dir = task_dir / WORKSPACE
        inst_path = task_dir / "instruction.md"
        obj_path = ws_dir / "objective.json"
        blobs_path = task_dir / "blobs.json"

        if not inst_path.is_file():
            findings.append(Finding("structure", task_id, "missing instruction.md"))
            continue
        if not obj_path.is_file():
            findings.append(Finding("structure", task_id, "missing objective.json"))
            continue

        instruction = inst_path.read_text(encoding="utf-8")
        objective = json.loads(obj_path.read_text(encoding="utf-8"))
        blob_entries = (
            json.loads(blobs_path.read_text(encoding="utf-8")).get("files", [])
            if blobs_path.is_file()
            else []
        )
        blob_map = {
            e["path"].removeprefix(WORKSPACE + "/"): e
            for e in blob_entries
            if e["path"].startswith(WORKSPACE + "/")
        }

        _check_prompt_vs_sdc(
            task_id, block, instruction, objective, ws_dir, blob_map, blob_dir, findings
        )
        for check in (_check_default_fanout, _check_sdc_environment):
            check(task_id, instruction, objective, ws_dir, blob_map, blob_dir, findings)
        _check_opening(task_id, instruction, findings)
        _check_supplied_route(task_id, instruction, findings)
        _check_extra_constraints(task_id, instruction, objective, ws_dir, blob_map, findings)
        _check_timing_corner(
            task_id, instruction, objective, ws_dir, blob_map, blob_dir, findings
        )
        _check_signoff_disclosure(task_id, instruction, findings)
        _check_timing_derates(
            task_id, instruction, objective, ws_dir, blob_map, blob_dir, findings
        )
        findings.extend(
            Finding("signoff-rules", task_id, problem)
            for problem in signoff_rules.check_task(task_dir, row["block_id"], signoff_facts)
        )
        if row["objective"] == "edap":
            _check_edap_prompt(task_id, instruction, findings)
        _check_licenses(task_id, block, ws_dir, blob_map, blob_dir, findings)

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Path to FrontierChip repository root (default: auto-detected).",
    )
    parser.add_argument(
        "--blob-dir",
        type=Path,
        default=None,
        help="Optional local sha256 blob cache directory for checking deduplicated SDCs/Liberty headers.",
    )
    args = parser.parse_args(argv)
    findings = lint_repo(args.repo_root, blob_dir=args.blob_dir)
    if findings:
        for finding in findings:
            print(f"FAIL: {finding}", file=sys.stderr)
        print(
            f"FAIL: {len(findings)} prompt/corner/license finding(s) detected",
            file=sys.stderr,
        )
        return 1
    print(
        "OK: every block and task passed prompt-vs-SDC, corner, disclosure, "
        "signoff-rules, EDAP, and license checks"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
