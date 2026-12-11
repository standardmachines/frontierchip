# CoralNPU scalar program

Run the compiled RV32F software on the original processor from this workspace.

```sh
python3 program/replay.py --firmware program/kernels.bin
```

The program checks the 21-element dot product, the strided output and untouched bytes in the 800-byte memory image. The simulation reports the kernel cycles when the processor halts. The assembly, host oracle, build instructions and upstream notices are in [the program directory](program/README.md).
