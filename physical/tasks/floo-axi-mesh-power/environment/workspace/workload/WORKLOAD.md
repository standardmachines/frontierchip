# FlooNoC Public Workload

From the public projection root run the reference RTL and mapped Nangate45 design with the same Verilator scoreboards.

```sh
python3 workload/check.py
```

The uniform distribution completes 768 writes and 768 ordered reads. Transpose completes 24 of each, and hotspot completes 30 of each. The scoreboard checks data, strobes, addresses, IDs and same-ID response ordering while independently stalling AXI channels. Each run must finish with the expected transaction counts and a positive cycle count.
