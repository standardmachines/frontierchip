# Extended-GCD Public Workload

Run `sh workload/replay.sh` from the public input directory. The check clocks the frozen SKY130HD map through six JTAG transactions with the supplied functional cell models. It samples two signed coefficients and a completion bit for each result and verifies the full-precision Bézout identity.
