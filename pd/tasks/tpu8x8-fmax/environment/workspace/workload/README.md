# Public matrix check

From the task workspace root, run the signed INT8 matrix workload on the frozen mapped circuit and the IHP cell and SRAM models.

```sh
python3 workload/check.py
```

The checker verifies all 384 signed, saturated INT16 results in six output SRAMs and the untouched addresses in each bank. It uses a 40,000 ps simulated clock and checks the 3,920,000 ps activity window. Compilation and simulation use a temporary directory.
