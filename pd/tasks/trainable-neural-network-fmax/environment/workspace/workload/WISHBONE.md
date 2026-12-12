# Wishbone reference replay

From the project root, run `python3 workload/replay.py` with Icarus Verilog and vvp on the path.

The checker runs the reference RTL and checks 44 Wishbone readbacks covering forward propagation, training, the updated weights and inference on both input axes. Each transaction must assert and release its acknowledgment. The runner uses a temporary compilation tree to express the original generate loops and reduction operators in SystemVerilog syntax accepted by Icarus.

A passing run prints `Trainable neural network Wishbone inference and weight updates verified`.
