# Microwatt Public FP64 Workload

From the public projection root, boot the same SPI image on the reference RTL and the issued gates with Icarus Verilog.

```sh
python3 workload/check.py
```

The program squares 1 + 2⁻⁵² and multiplies it by 1 − 2⁻⁵². It stores both rounded binary64 results through the data cache, reads them back and compares all 64 bits before returning the GPIO signature derived from input 257. The SPI responder checks the instruction fetch addresses and bus ownership. The program uses the four MPW5 behavioral hard-block models for both implementations.
