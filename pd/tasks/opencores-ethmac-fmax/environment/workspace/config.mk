bc07_root := $(abspath $(dir $(DESIGN_CONFIG)))
export PLATFORM = asap7
# ORFS reads its platform defaults after this design configuration.
override TECH_LEF := $(bc07_root)/asap7_tech_1x_201209.lef
override SC_LEF := $(bc07_root)/asap7sc7p5t_28_R_1x_220121a.lef
override LIB_FILES := $(sort $(wildcard $(bc07_root)/lib/*.lib))
override RCX_RULES := $(bc07_root)/rcx_patterns.rules
override LAYER_PARASITICS_FILE := $(bc07_root)/setRC.tcl
override PRE_DETAIL_PLACE_TCL := $(bc07_root)/verify_platform_rc.tcl
export PRE_DETAIL_PLACE_TCL TECH_LEF SC_LEF LIB_FILES RCX_RULES LAYER_PARASITICS_FILE
export CORNER = TC
export DESIGN_NAME = ethmac
export DESIGN_NICKNAME = bc07
export SYNTH_NETLIST_FILES = $(bc07_root)/mapped.v
export SDC_FILE ?= $(bc07_root)/constraints/2000ps.sdc
export FLOORPLAN_DEF ?= $(bc07_root)/layout-100.def
override CORE_UTILIZATION :=
export PLACE_DENSITY = 0.75
