# Public workload

Run both hardware test cases over AHB and the key vault, covering positive and corrupted signature verification, key generation and signing. OpenSSL independently checks all ten published sets. Install OpenSSL alongside the tools below.

Run from the project root with Python 3, a C++ compiler and Verilator.

```sh
python3 workload/check.py
```
