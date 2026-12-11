"""Command-driver judge workload for nvdla-small (NV_nvdla)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MULTI_CASE_MAIN = r"""
#include <unistd.h>

int main(int argc, const char **argv, char **env) {
    (void)env;
    Verilated::commandArgs(argc, argv);
    if (argc < 4 || ((argc - 1) % 3) != 0) {
        fprintf(stderr, "usage: VNV_nvdla <name> <commands.bin> <case_dir> ...\n");
        return 2;
    }

    auto period = [](const char *name, unsigned fallback) -> unsigned {
        const char *v = std::getenv(name);
        if (!v) return fallback;
        char *end = nullptr;
        unsigned long value = std::strtoul(v, &end, 10);
        if (*v == '\0' || *end != '\0' || value < 2 || value > 10000000) {
            std::fprintf(stderr, "invalid clock period for %s\n", name);
            std::exit(2);
        }
        return static_cast<unsigned>(value);
    };

    const unsigned core_period = period("NVDLA_CORE_PS", 5000);
    const unsigned csb_period = period("NVDLA_CSB_PS", 3700);
    const unsigned core_lo = core_period / 2;
    const unsigned core_hi = core_period - core_lo;
    const unsigned csb_lo = csb_period / 2;
    const unsigned csb_hi = csb_period - csb_lo;
    const uint64_t t0 = core_lo < csb_lo ? core_lo : csb_lo;

    const char *trace_path = std::getenv("FC_TRACE_PATH");
    if (!trace_path || !*trace_path) {
        std::fprintf(stderr, "missing FC_TRACE_PATH\n");
        return 2;
    }

    VNV_nvdla *dla = new VNV_nvdla;
    Verilated::traceEverOn(true);
    tfp = new VerilatedVcdC;
    tfp->set_time_unit("1ps");
    tfp->set_time_resolution("1ps");
    dla->trace(tfp, 2);
    tfp->open(trace_path);

    dla->global_clk_ovr_on = 0;
    dla->tmc2slcg_disable_clock_gating = 0;
    dla->test_mode = 0;
    dla->nvdla_pwrbus_ram_c_pd = 0;
    dla->nvdla_pwrbus_ram_ma_pd = 0;
    dla->nvdla_pwrbus_ram_mb_pd = 0;
    dla->nvdla_pwrbus_ram_p_pd = 0;
    dla->nvdla_pwrbus_ram_o_pd = 0;
    dla->nvdla_pwrbus_ram_a_pd = 0;
    dla->dla_core_clk = 0;
    dla->dla_csb_clk = 0;
    dla->dla_reset_rstn = 1;
    dla->direct_reset_ = 1;

    if (Verilated::threadContextp()->timeprecision() != -12) {
        std::fprintf(stderr, "expected 1ps simulation precision\n");
        return 2;
    }

    ticks = 0;
    Verilated::time(ticks);
    dla->eval();
    tfp->dump(ticks);

    uint64_t core_next = t0;
    uint64_t csb_next = t0;

    for (int ci = 1; ci < argc; ci += 3) {
        const char *case_name = argv[ci];
        const char *cmd_path = argv[ci + 1];
        const char *case_dir = argv[ci + 2];
        if (chdir(case_dir) != 0) {
            perror("chdir");
            return 2;
        }

        CSBMaster *csb = new CSBMaster(dla);
        AXIResponder::connections dbbconn = {
            .aw_awvalid = &dla->nvdla_core2dbb_aw_awvalid,
            .aw_awready = &dla->nvdla_core2dbb_aw_awready,
            .aw_awid = &dla->nvdla_core2dbb_aw_awid,
            .aw_awlen = &dla->nvdla_core2dbb_aw_awlen,
            .aw_awaddr = &dla->nvdla_core2dbb_aw_awaddr,
            .w_wvalid = &dla->nvdla_core2dbb_w_wvalid,
            .w_wready = &dla->nvdla_core2dbb_w_wready,
            .w_wdata = AXI_WDATA_MKPTR dla->nvdla_core2dbb_w_wdata,
            .w_wstrb = &dla->nvdla_core2dbb_w_wstrb,
            .w_wlast = &dla->nvdla_core2dbb_w_wlast,
            .b_bvalid = &dla->nvdla_core2dbb_b_bvalid,
            .b_bready = &dla->nvdla_core2dbb_b_bready,
            .b_bid = &dla->nvdla_core2dbb_b_bid,
            .ar_arvalid = &dla->nvdla_core2dbb_ar_arvalid,
            .ar_arready = &dla->nvdla_core2dbb_ar_arready,
            .ar_arid = &dla->nvdla_core2dbb_ar_arid,
            .ar_arlen = &dla->nvdla_core2dbb_ar_arlen,
            .ar_araddr = &dla->nvdla_core2dbb_ar_araddr,
            .r_rvalid = &dla->nvdla_core2dbb_r_rvalid,
            .r_rready = &dla->nvdla_core2dbb_r_rready,
            .r_rid = &dla->nvdla_core2dbb_r_rid,
            .r_rlast = &dla->nvdla_core2dbb_r_rlast,
            .r_rdata = AXI_WDATA_MKPTR dla->nvdla_core2dbb_r_rdata,
        };
        AXIResponder *axi_dbb = new AXIResponder(dbbconn, "DBB");
        AXIResponder *axi_cvsram = NULL;
        TraceLoader *trace = new TraceLoader(csb, axi_dbb, axi_cvsram);
        trace->load(cmd_path);

        unsigned core_edges = 0, csb_edges = 0, idle = 0;
        bool saw_interrupt = false;
        int waiting = 0;

        while (idle < 200 && core_edges < 200000) {
            const uint64_t next_edge = core_next < csb_next ? core_next : csb_next;
            while (dla->eventsPending() && dla->nextTimeSlot() < next_edge) {
                ticks = dla->nextTimeSlot();
                Verilated::time(ticks);
                dla->eval();
                tfp->dump(ticks);
            }
            ticks = next_edge;
            Verilated::time(ticks);
            const bool core_event = ticks == core_next;
            const bool csb_event = ticks == csb_next;
            const bool core_rise = core_event && !dla->dla_core_clk;
            const bool csb_rise = csb_event && !dla->dla_csb_clk;
            const bool active = core_edges >= 8232;
            if (core_event && !core_rise && (core_edges == 20 || core_edges == 40)) {
                dla->dla_reset_rstn = core_edges == 40;
                dla->direct_reset_ = core_edges == 40;
            }
            if (active && csb_rise) {
                int event = csb->eval(waiting);
                if (event == TraceLoader::TRACE_AXIEVENT) trace->axievent();
                else if (event == TraceLoader::TRACE_WFI) waiting = 1;
                else if (event & TraceLoader::TRACE_SYNCPT_MASK) trace->syncpt(event);
                if (waiting && dla->dla_intr) {
                    waiting = 0;
                    saw_interrupt = true;
                }
            }
            if (active && core_rise) {
                axi_dbb->eval();
                if (csb->done() && !waiting) ++idle;
            }
            if (core_event) {
                dla->dla_core_clk = !dla->dla_core_clk;
                core_next += core_rise ? core_hi : core_lo;
            }
            if (csb_event) {
                dla->dla_csb_clk = !dla->dla_csb_clk;
                csb_next += csb_rise ? csb_hi : csb_lo;
            }
            dla->eval();
            tfp->dump(ticks);
            core_edges += core_rise;
            csb_edges += csb_rise;
        }
        if (idle != 200 || !saw_interrupt || !trace->test_passed() || !csb->test_passed()) {
            std::fprintf(stderr, "NVDLA case %s failed (idle=%u intr=%d trace=%d csb=%d)\n",
                         case_name, idle, (int)saw_interrupt, trace->test_passed(), csb->test_passed());
            tfp->close();
            return 1;
        }
        std::printf("NVDLA_%s_PASS core_edges=%u csb_edges=%u\n", case_name, core_edges, csb_edges);
        delete trace;
        delete axi_dbb;
        delete csb;
    }

    // Advance to a clean falling edge of dla_core_clk so the VCD ends cleanly.
    while (dla->dla_core_clk != 0) {
        const uint64_t next_edge = core_next < csb_next ? core_next : csb_next;
        ticks = next_edge;
        Verilated::time(ticks);
        const bool core_event = ticks == core_next;
        const bool csb_event = ticks == csb_next;
        const bool core_rise = core_event && !dla->dla_core_clk;
        const bool csb_rise = csb_event && !dla->dla_csb_clk;
        if (core_event) {
            dla->dla_core_clk = !dla->dla_core_clk;
            core_next += core_rise ? core_hi : core_lo;
        }
        if (csb_event) {
            dla->dla_csb_clk = !dla->dla_csb_clk;
            csb_next += csb_rise ? csb_hi : csb_lo;
        }
        dla->eval();
        tfp->dump(ticks);
    }
    tfp->close();
    delete tfp;
    tfp = nullptr;
    delete dla;
    std::printf("FC_DURATION_PS=%llu\n", static_cast<unsigned long long>(ticks));
    return 0;
}
"""


def _write_completion(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, sort_keys=True) + "\n")


def _generate_cells(libs: list[str], work: Path) -> Path:
    script = work / "cells.ys"
    lines = [
        "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch " + json.dumps(lib)
        for lib in libs
    ]
    lines.append("write_verilog -noattr -norename cells.v")
    script.write_text("\n".join(lines) + "\n")
    subprocess.run(["yosys", "-Q", "-q", "-s", str(script)], cwd=work, check=True)
    return work / "cells.v"


def _patch_host_cpp(source: str) -> str:
    idx = source.find("int main(")
    if idx < 0:
        raise RuntimeError("missing int main() in workload/host.cpp")
    return source[:idx] + MULTI_CASE_MAIN


def main() -> int:
    kit_root = Path(os.environ["FC_KIT_ROOT"])
    netlist = Path(os.environ["FC_NETLIST"])
    core_ps = int(os.environ["FC_PERIOD_PS"])
    clock_periods = json.loads(os.environ["FC_CLOCK_PERIODS_JSON"])
    csb_ps = int(clock_periods["dla_csb_clk"])
    libs = json.loads(os.environ["FC_LIBS_JSON"])
    trace_path = Path(os.environ["FC_TRACE_PATH"])
    completion_path = Path(os.environ["FC_COMPLETION_PATH"])

    sys.path.insert(0, str(kit_root / "workload"))
    from convolution import FEATURES, WEIGHTS, make_trace
    from pooling import make_trace as pooling_trace

    hw = kit_root / "rtl"
    cases = [
        ("CONVOLUTION", *make_trace(hw, FEATURES, WEIGHTS)),
        ("SCALE", *make_trace(hw, FEATURES, WEIGHTS, scale=3)),
        ("POOLING", *pooling_trace(hw)),
    ]

    with tempfile.TemporaryDirectory(prefix="fc-nvdla-") as tmp:
        work = Path(tmp)
        cells = _generate_cells(libs, work)
        host_cpp = work / "judge_host.cpp"
        host_cpp.write_text(_patch_host_cpp((kit_root / "workload/host.cpp").read_text()))
        mdir = work / "obj"
        subprocess.run(
            [
                "sh",
                "-c",
                'ulimit -s unlimited 2>/dev/null || ulimit -s 65520 2>/dev/null || true; exec "$@"',
                "sh",
                "verilator",
                "--cc",
                "--exe",
                "--build",
                "--trace", "--trace-underscore",
                "-fno-var-split",
                "--timing",
                "--timescale",
                "1ps/1ps",
                "-j",
                "4",
                "-Wno-fatal",
                "-Wno-moddup",
                "-DNO_PLI_OR_EMU",
                "-DNO_PLI",
                "-DDESIGNWARE_NOEXIST",
                "-DSYNTHESIS",
                "--top-module",
                "NV_nvdla",
                "--Mdir",
                str(mdir),
                "-y",
                str(hw / "outdir/nv_small/vmod/rams/model"),
                "-CFLAGS",
                f"-I{hw / 'outdir/nv_small/spec/defs'}",
                str(cells),
                str(netlist),
                str(host_cpp),
            ],
            cwd=work,
            check=True,
        )
        argv = [str(mdir / "VNV_nvdla")]
        case_dirs: list[tuple[str, Path, bytes]] = []
        for name, tx, expected in cases:
            cdir = work / name.lower()
            cdir.mkdir()
            cmd_bin = cdir / "commands.bin"
            cmd_bin.write_bytes(tx)
            argv.extend([name, str(cmd_bin), str(cdir)])
            case_dirs.append((name, cdir, expected))

        env = os.environ | {
            "NVDLA_CORE_PS": str(core_ps),
            "NVDLA_CSB_PS": str(csb_ps),
            "FC_TRACE_PATH": str(trace_path),
        }
        proc = subprocess.run(
            argv,
            cwd=work,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        out = proc.stdout
        if proc.returncode != 0:
            _write_completion(
                completion_path,
                {
                    "status": "fail",
                    "reason": f"nvdla-small simulation failed (rc={proc.returncode})",
                    "stdout": out[-2000:],
                },
            )
            return 1
        for name, cdir, expected in case_dirs:
            tensor_file = cdir / "tensor.bin"
            if not tensor_file.is_file() or tensor_file.read_bytes() != expected:
                _write_completion(
                    completion_path,
                    {
                        "status": "fail",
                        "reason": f"nvdla-small {name.lower()} tensor mismatch",
                        "stdout": out[-2000:],
                    },
                )
                return 1
        m = re.search(r"^FC_DURATION_PS=(\d+)$", out, re.M)
        if not m:
            raise RuntimeError("missing FC_DURATION_PS from nvdla-small simulation")
        _write_completion(
            completion_path,
            {
                "status": "pass",
                "units": 3,
                "workloads": 3,
                "duration_ps": int(m.group(1)),
                "stdout": out[-4000:],
            },
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
