# FrontierChip

FrontierChip measures how well AI agents design chips. In [FrontierChip PD](pd/README.md), an agent has 8 hours to place and route a circuit in OpenROAD.

FrontierChip PD v1.0.0 is a [release candidate](RELEASES.md). Library, clock and energy calibration issues limit score comparisons.

Each design starts with a mapped netlist and floorplan. Four tasks use the same circuit to optimize clock frequency, workload energy, die area or energy × delay × area (EDAP).

The verifier grades the latest accepted checkpoint. A design that fails any [signoff check](docs/METHODOLOGY.md#signoff) scores zero. Passing designs earn up to 100 points against block-specific scoring references.

[Leaderboard](https://standardmachines.com/fc) · [Designs](pd/README.md) · [Scoring](docs/METHODOLOGY.md) · [Evaluation protocol](docs/SUBMITTING.md)

## Try one task

Run the JPEG encoder with Harbor's `nop` agent to check your setup without a model or API key. See the [Linux AMD64 prerequisites](docs/RUNNING.md#prerequisites). For a repeat run, check out the recorded Git commit before downloading inputs.

```sh
git clone https://github.com/standardmachines/frontierchip.git
cd frontierchip
git rev-parse HEAD
task=opencores-jpeg-encoder-edap
./pd/scripts/materialize.sh "$task"
./pd/scripts/verify.sh "$task"
harbor run --config "pd/tasks/$task/job.json" --path "pd/tasks/$task" --agent nop
```

The script downloads 55 MB of design files. Docker pulls the images separately. A successful check yields a judged `handoff_no_submission` zero and no infrastructure error. This checks setup and collection only. A routed submission is required to exercise signoff.

[Run a model](docs/RUNNING.md) or [score a job](docs/RUNNING.md#scoring-results).

## Designs

| Split | Designs | Tasks | Access |
|---|---:|---:|---|
| Public-30 | 30 | 120 | Included in this repository |
| Private-15 | 15 | 60 | Held out by Standard Machines for evaluation on unseen designs |

The public designs span seven domains and five open process design kits (PDKs). They range from 49k to 766k cells and include up to 261 hard macros. The [catalog](pd/README.md) lists each design's source, license and scoring bounds.

## Citation

```bibtex
@misc{standardmachines2026frontierchip,
  title  = {FrontierChip: A Physical Design Benchmark Grounded in Signoff Verification and Roofline Bounds},
  author = {{Standard Machines}},
  year   = {2026},
  url    = {https://github.com/standardmachines/frontierchip},
  note   = {FrontierChip PD v1.0.0 release candidate}
}
```

## License

The harness, tasks, docs and scripts use the [Apache License 2.0](LICENSE). Hardware designs, PDKs and EDA tools retain their upstream licenses. See [Third-Party Notices](THIRD_PARTY_NOTICES.md).
