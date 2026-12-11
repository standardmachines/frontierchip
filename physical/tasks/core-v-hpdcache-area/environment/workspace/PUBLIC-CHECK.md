# CORE-V HPDcache Public Gate Replay

Run `python3 check.py` from the assignment directory. The command uses Icarus Verilog and VVP to compile the published mapped circuit and run the supplied traffic at a 10 ns clock period with public seed 21. It writes temporary simulation files outside the assignment.

The two requesters exercise refills, dirty writebacks and an atomic add. The scoreboard checks response IDs and data.
