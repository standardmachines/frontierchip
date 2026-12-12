# Releases

## FrontierChip PD v1.0.0 candidate

The [30 public designs](pd/README.md) span 120 Harbor tasks. Treat [local scores](docs/RUNNING.md#scoring-results) as exploratory. The following issues prevent a comparable Public-30 result.

### Signoff limitations

- The declared verifier's library check rejects 27 active macro types without internal power tables. This affects all four tasks on `basilisk-digital`, `coralnpu-scalar`, `microwatt-fp64`, `nvdla-small`, `opencores-vga-lcd` and `verigpu-four-core`. One VGA macro also lacks timing groups. A run with no submission skips this check.
- Basilisk Fmax and EDAP vary the return strobe with the primary period, but the verifier expects 11,000 ps on `hyper_rwds_i`. Off-nominal periods conflict. The return path also uses a fixed transmit delay pending routed timing validation.
- The declared verifier can accept missing IR reports. A passing verdict alone cannot establish complete rail coverage. A missing or corrupt archive in the checkpoint service can also appear as a candidate rejection. A history export error can interrupt collection after the final archive is copied. These cases require operator review.

### Energy calibration

The following [catalog](pd/README.md) values of `E_0` need recalibration for power and EDAP. Area and frequency scores omit the energy ratio.

| Block | Reference count | Graded work per replay |
|---|---:|---|
| `basilisk-digital` | 1 workload | 4,608 DMA bytes |
| `caliptra-p384` | 1 workload | 8 P-384 operations |
| `coralnpu-scalar` | 1 workload | 42 elements |
| `nvdla-small` | 1 workload | 3 layer workloads |
| `opencores-ethmac` | 1 frame | 60 frame bytes |
| `vortex-simt` | 1 workload | 16 results per checked category |
| `fftgen-four-butterfly` | 4,096 bins across four seeds | 1,024 bins at seed 3 |
| `mempool-tile` | 784 inferred units from a matrix workload | 64 remote reads |

The first six compare total workload energy with measured energy per unit. FFTgen and MemPool also use different traces. MemPool grades remote traffic only. A count adjustment alone cannot establish comparable energy. Calibration needs the graded program, assets, seed, netlist, clock schedule, activity window and completion count.

Some `bounds.work_unit` labels also describe whole workloads where the counts match finer units. The kits count 5,377 gzip input bytes, 384 TPU elements, 1,030 UDP payload bytes, 1,024 JPEG decoder pixels and 6,144 ZipCPU FFT bins.

### Release evidence

The [index](pd/index.json) pins base image digests and declares Environment revision `633b93aaea10b2013eb63d988bc4373cfee98045`. No build attestation yet links the pinned verifier image digest to that source revision. The [methodology](docs/METHODOLOGY.md) describes the declared source.

Scores produced by this release candidate are not directly comparable to previously published leaderboard results (which were graded under earlier verifier images) until rebuilt packages and a unified single-judge regrade land.

Before official evaluation, the release needs a fixed repository and dataset revision, rebuilt packages with verified image provenance, a unified single-judge regrade, and native Linux AMD64 results with [runtime records](docs/SUBMITTING.md#run-requirements). Checks include anonymous setup, [offline smoke checks](docs/RUNNING.md#operator-smoke-checks) across objectives and PDKs, a rejected route and an infrastructure failure without reward.
