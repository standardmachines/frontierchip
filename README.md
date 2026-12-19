# _FrontierChip_

FrontierChip evaluates agents on end-to-end PD.

## Quickstart

Requires Linux AMD64, Docker, and Harbor 0.28+.

Run directly from Harbor Hub (blobs auto-fetch and verify against pinned SHA-256 digests during container build):

```sh
harbor run -d standardmachines/frontierchip-pd@1.1.0 -i '*opencores-jpeg-encoder-edap' --agent nop
```

Or run from a local checkout (with optional local blob cache via `materialize.sh`):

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

Inside the agent container, check remaining wall-clock budget at any time with `sandbox-timer remaining` (or `sandbox-timer status --json`).

## Verifier

The verifier & grading run on a hosted API.

Set `FC_API_KEY` & submit completed episodes via the API:

```sh
uv tool install frontierchip
export FC_API_KEY=...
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

Repository code is licensed under [Apache-2.0](LICENSE).

The third-party hardware designs, PDKs, and EDA tools remain under their respective licenses ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
