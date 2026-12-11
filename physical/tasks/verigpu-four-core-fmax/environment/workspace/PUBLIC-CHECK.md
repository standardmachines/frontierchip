# VeriGPU public kernel check

From the assignment root, compile the supplied Nangate45 GPU and run the four-core arithmetic and memory kernel.

```sh
python3 workload/check.py
```

The host writes distinct operands across eight of the twelve hard memory banks. The four processors share memory through the chip controller, compute their own results and store them in the other four banks. The checker reads both results back for every lane and compares the chip output events. A passing run prints `VeriGPU four-core arithmetic and 12 bank readbacks verified`.
