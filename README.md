# FrontierChip

FrontierChip is a benchmark suite for AI-driven hardware engineering evaluated with real electronic design automation (EDA) signoff tools and physical roofline bounds.

Live leaderboard and technical analysis: [standardmachines.com/fc](https://standardmachines.com/fc).

## Benchmark Roadmap

FrontierChip spans the chip design flow. Each domain lives in its own top-level directory with self-contained Harbor tasks, pinned containers, and deterministic verifiers.

| Domain | Directory | Status | Scope |
|---|---|---|---|
| Physical Design | [`physical/`](physical/README.md) | v1.0 live | 30 public blocks × 4 PPA objectives = 120 Harbor tasks (5 open PDKs, 49k–766k cells, up to 261 macros) |
| Spec-to-RTL | — | Upcoming | Specification-driven RTL synthesis and verification against physical PPA |
| Verification | — | Upcoming | Formal, simulation, and coverage closure on real hardware blocks |
| RTL Optimization | — | Upcoming | Architecture and microarchitecture PPA optimization preserving cycle-exact or transaction-level contracts |

## FrontierChip-Physical v1.0

A Physical Design task starts from a frozen post-synthesis mapped netlist, starting floorplan (`seed.odb`), timing constraints, PDK technology views, and a functional verification workload. The agent runs open-source OpenROAD inside a Linux container under an 8-hour wall-clock protocol and submits a signoff-clean `routed.odb` checkpoint.

A separate, network-isolated verifier grades the final accepted checkpoint through five deterministic gates (geometry/PDN, formal equivalence, physical DRC/antenna/IR-drop, extracted-RC static timing, and post-route functional workload replay) and scores clean submissions on a 0–100 scale against certified physical roofline bounds `(A_0, E_0, f_max,0)`.

```text
mapped netlist + seed.odb + PDK views
                 │
                 ▼  agent container (OpenROAD, 8h, make submit)
           routed.odb
                 │
                 ▼  separate no-network verifier (5 signoff gates)
       0 (gate fail) or 0..100 score against (A_0, E_0, f_max,0)
```

## Quick Start

Requires a native Linux `amd64` host with Docker Engine, Docker Compose v2.17+, Python 3.11+, and stock [Harbor](https://harborframework.com).

```sh
git clone https://github.com/standardmachines/frontierchip.git && cd frontierchip
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap
harbor run --config physical/tasks/opencores-jpeg-encoder-edap/job.json \
  --path physical/tasks/opencores-jpeg-encoder-edap --agent nop
```

`materialize.sh` fetches SHA-256-verified binary blobs (netlists, `seed.odb`, PDK libraries) on demand from the companion HuggingFace dataset (`standardmachines/frontierchip-physical`). After running a job directory across tasks, compute official 0–100 scores and block-clustered 95% confidence intervals:

```sh
python3 physical/scripts/score.py jobs/<run-dir>
```

## Public-30 and Held-Out Private-15

FrontierChip-Physical evaluates models across two complementary splits:

- **Public-30** (`120` tasks, this repository): 30 open-source hardware designs spanning 5 open PDKs (`gf180mcuD`, `sky130hd`, `ihp-sg13g2`, `nangate45`, `asap7`) and 7 architectural domains. Fully open and reproducible for local evaluation, research, and ablation.
- **Private-15** (`60` tasks, held out): 15 closed, unseen physical designs maintained strictly outside this repository and evaluated by Standard Machines to detect contamination and verify out-of-distribution generalization on the official leaderboard.

## Documentation

- [Physical Block Catalog](physical/README.md) — all 30 blocks, PDKs, cell/macro counts, upstream repositories, licenses, and certified bounds.
- [Methodology](docs/METHODOLOGY.md) — 5-gate signoff verifier, physical roofline bounds `(A_0, E_0, f_max,0)`, 8-hour OpenROAD protocol, and contamination policy.
- [Running Tasks](docs/RUNNING.md) — Harbor execution, hardware tiers, HuggingFace hydration, offline mirrors, and container setup.
- [Submitting to the Leaderboard](docs/SUBMITTING.md) — official Public-30 + Private-15 evaluation requirements and reproducibility protocol.
- [Third-Party Notices](THIRD_PARTY_NOTICES.md) — full attribution for all 30 open-source hardware designs, 5 PDKs, and EDA toolchains.

## Citation

```bibtex
@misc{standardmachines2026frontierchip,
  title  = {FrontierChip: A Physical Design Benchmark Grounded in Signoff Verification and Roofline Bounds},
  author = {{Standard Machines}},
  year   = {2026},
  url    = {https://github.com/standardmachines/frontierchip},
  note   = {FrontierChip-Physical v1.0, live leaderboard at https://standardmachines.com/fc}
}
```

## License

Benchmark harness, task definitions, documentation, and scripts are licensed under the [Apache License 2.0](LICENSE). Third-party open-source hardware designs, PDKs, and EDA toolchains remain under their respective upstream licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
