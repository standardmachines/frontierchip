# Route an ASAP7 design from its issued floorplan

Run from the participant workspace containing `objective.json`. Both commands read the selected floorplan ODB and SDC, all issued Liberty files, wire RC and extraction rules. The issued ODB contains the physical boundary, pins, placed macros and power grid. A successful native route writes `routed.odb` in the workspace.

```sh
sh example-routes/asap7/openroad.sh --check-spec
sh example-routes/asap7/openroad.sh
```

Supply `--seed <offered.odb>` and `--sdc <offered.sdc>` to select from `objective.json`. The defaults are the first offered ODB and the last route SDC, or the last timing SDC when the handoff declares only timing constraints. Use `--work <new-directory>` to name the native stage directory. The OpenROAD command accepts `--orfs <flow-directory>` and `--jobs <positive-integer>`. Its defaults are the participant image's `/OpenROAD-flow-scripts/flow` and every CPU available to the process, up to the container's CPU limit. `NUM_CORES` or `OPENROAD_THREADS` changes the default thread count.

For Fmax and EDAP, the route accepts `--period-ps N` or the `FC_PRIMARY_PERIOD_PS` environment variable. The command-line value takes precedence. Without either, the route uses the nominal period from `objective.json`. Submit the result with `make submit PERIOD_PS=N` using the same period in whole picoseconds.
