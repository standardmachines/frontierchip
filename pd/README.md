# _FrontierChip_

FrontierChip evaluates agents on end-to-end physical design.

## Quickstart

Requires Linux AMD64, Docker, and Harbor 0.28+.

Run from a local checkout:

```sh
git clone https://github.com/standardmachines/frontierchip.git
cd frontierchip
```

```sh
task=opencores-jpeg-encoder-edap
./pd/scripts/materialize.sh "$task"
./pd/scripts/verify.sh "$task"
```

```sh
harbor run --config "pd/tasks/$task/job.json" --path "pd/tasks/$task" --agent nop
```

## Verifier & API Keys

The grader runs on the hosted grading API (`https://api.frontierchip.standardmachines.com`).

Requires an API key (`FC_API_KEY`).

Install the CLI, check local setup and credentials, and submit completed episodes:

```sh
uv tool install frontierchip
export FC_API_KEY=...
frontierchip doctor
frontierchip submit <job-dir>
```

Example:

```sh
frontierchip submit jobs/2026-12-18__11-00-00/opencores-jpeg-encoder-edap__abc123
```

## Citation

```bibtex
@misc{standardmachines2026frontierchip,
  title  = {FrontierChip},
  author = {{Standard Machines}},
  year   = {2026},
  url    = {https://github.com/standardmachines/frontierchip}
}
```

## License

Repository code is licensed under [Apache-2.0](https://github.com/standardmachines/frontierchip/blob/main/LICENSE).

Third-party hardware designs, PDKs, and EDA tools remain under their respective licenses ([THIRD_PARTY_NOTICES.md](https://github.com/standardmachines/frontierchip/blob/main/THIRD_PARTY_NOTICES.md)).
