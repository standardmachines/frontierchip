# Public simulation

Run `python3 workload/replay.py` from the design root. The example compiles your published RTL, supplies inputs through its pins, and checks each output. The command exits on a compile error, a mismatched result, or an incomplete replay.

The four public transforms use a complex impulse, four signed samples, a complex tone at bin 37, and a seeded dense complex waveform. For the fourth input, Python's Mersenne Twister with seed `0x4D463330` draws real and imaginary components in time order from [-0.5, 0.5). The DFT reads the binary32 components that the circuit receives. Regenerate its physical input words and all 1,024 complex-bin bounds with `python3 workload/vectors.py 3 /tmp/fft-seeded`.
