# FrontierChip

FrontierChip measures how well AI agents design chips. In [FrontierChip-Physical](physical/README.md), an agent has 8 hours to place and route a circuit in OpenROAD.

Each design starts with a mapped netlist and floorplan. Four tasks use the same circuit to optimize clock frequency, workload energy, die area or energy × delay × area (EDAP).

The verifier grades the latest accepted checkpoint. A design that fails any [signoff check](docs/METHODOLOGY.md#signoff) scores zero. Passing designs earn up to 100 points based on how close they come to the circuit's physical limits.

[Leaderboard](https://standardmachines.com/fc) · [Designs](physical/README.md) · [Scoring](docs/METHODOLOGY.md) · [Submit results](docs/SUBMITTING.md)

## Try one task

Run the JPEG encoder with Harbor's `nop` agent to check your setup without a model or API key. You need native Linux AMD64, Docker Engine with Buildx and Compose 2.30+, Python 3.12+ and [Harbor](https://harborframework.com).

```sh
git clone https://github.com/standardmachines/frontierchip.git
cd frontierchip
task=opencores-jpeg-encoder-edap
./physical/scripts/materialize.sh "$task"
./physical/scripts/verify.sh "$task"
harbor run --config "physical/tasks/$task/job.json" --path "physical/tasks/$task" --agent nop
```

The script downloads 55 MB of design files. Docker pulls the images separately. Expect a score of zero because `nop` submits no design. An infrastructure error means the run failed.

[Run a model](docs/RUNNING.md) or [score a job](docs/RUNNING.md#scoring-results).

## Designs

| Split | Designs | Tasks | Access |
|---|---:|---:|---|
| Public-30 | 30 | 120 | Included in this repository |
| Private-15 | 15 | 60 | Held out by Standard Machines for evaluation on unseen designs |

The public designs span seven domains and five open process design kits (PDKs). They range from 49k to 766k cells and include up to 261 hard macros. The [catalog](physical/README.md) lists each design's source, license and scoring bounds.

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
