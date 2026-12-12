# Public workload

Build and run the published NVIDIA nv_small Verilator model at 1700 ps core and 3700 ps CSB. Each host workload checks the completion interrupt, register status and every output DMA byte.

Run from the project root with Python 3, a C++ compiler and Verilator.

```sh
python3 workload/check.py
```
