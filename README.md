# FrontierChip

FrontierChip benchmarks AI agents on hardware design. The first release, [FrontierChip-Physical v1.0](physical/README.md), tests how well agents place and route a circuit for clock frequency, workload energy, die area or energy-delay-area product (EDAP).

Each task starts with a mapped netlist, floorplan (`seed.odb`), timing constraints, PDK views and a functional workload. The agent has 8 hours to run OpenROAD in a Linux container and submit `routed.odb`.

A separate offline verifier checks the latest accepted checkpoint for geometry and power delivery, formal equivalence, physical violations, timing and correct workload output. A failed check scores 0. Passing designs score from 0 to 100 against [physical bounds](docs/METHODOLOGY.md).

## Designs

| Split | Blocks | Harbor Tasks | Access |
|---|--:|--:|---|
| Public-30 | 30 | 120 | Open designs in this repository |
| Private-15 | 15 | 60 | Held out by Standard Machines to check for contamination and test performance on unseen designs |

The [public blocks](physical/README.md) span 7 architectural domains, 49k–766k cells, up to 261 macros and 5 open PDKs (`gf180mcuD`, `sky130hd`, `ihp-sg13g2`, `nangate45`, `asap7`).

The [leaderboard and analysis](https://standardmachines.com/fc) cover both splits. See [submission requirements](docs/SUBMITTING.md) for official evaluation.

## Quick Start

Use native Linux `amd64`, Docker Engine with Compose v2.17+ and Buildx, Python 3.11+ and stock [Harbor](https://harborframework.com). This smoke test runs Harbor's `nop` agent without an API key.

```sh
git clone https://github.com/standardmachines/frontierchip.git && cd frontierchip
./physical/scripts/materialize.sh opencores-jpeg-encoder-edap
harbor run --config physical/tasks/opencores-jpeg-encoder-edap/job.json \
  --path physical/tasks/opencores-jpeg-encoder-edap --agent nop
```

`materialize.sh` downloads the task files from `standardmachines/frontierchip-physical` on Hugging Face and verifies their SHA-256 hashes. [Running Tasks](docs/RUNNING.md) covers hardware requirements, offline mirrors and model runs.

Score a Harbor job directory to get the suite mean and block-clustered 95% confidence interval.

```sh
python3 physical/scripts/score.py jobs/<run-dir>
```

## Roadmap

Planned benchmarks cover specification-to-RTL synthesis and verification against physical PPA targets, formal and simulation coverage, and RTL optimization under cycle-exact or transaction-level constraints. Each domain has its own directory of self-contained Harbor tasks, pinned containers and deterministic verifiers.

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

The harness, tasks, docs and scripts use the [Apache License 2.0](LICENSE). Hardware designs, PDKs and EDA tools retain their upstream licenses. See [Third-Party Notices](THIRD_PARTY_NOTICES.md).
