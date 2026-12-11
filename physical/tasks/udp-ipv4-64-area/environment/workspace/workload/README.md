# 64-bit UDP/IPv4 public diagnostic

From the public kit root, run

```sh
python3 workload/check.py
```

The diagnostic checks 1030 UDP payload bytes, twelve transmit and twelve receive datagrams, one ARP request. It compiles the shipped upstream RTL and compares the activity window with the checked completion time.
