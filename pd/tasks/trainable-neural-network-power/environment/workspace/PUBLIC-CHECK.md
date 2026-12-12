# Trainable Neural Network Workload

Run `python3 workload/check.py` at the projected kit root with Python 3, Icarus Verilog and vvp available. The Wishbone driver sets twelve weights and two inputs, runs forward and backward propagation, reads the updated weights, and runs inference on both input axes. Forty-four checks compare the bus results with the expected fixed-point values. Acknowledgment must rise and fall with every transaction.
