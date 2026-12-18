# The issuer installs this file outside the participant's editable project.
override _fc_actions := route check submit status
override _fc_runner := $(dir $(realpath $(lastword $(MAKEFILE_LIST))))episode.py

ifeq ($(if $(_fc_project),$(if $(filter $(_fc_actions),$(MAKECMDGOALS)),,project)),project)
# Preserve the design's default goal, variables, includes and dependency graph.
include $(_fc_project)
else
.DEFAULT_GOAL := route
.NOTPARALLEL:
.PHONY: $(_fc_actions)
$(_fc_actions):
	@/usr/bin/python3 -I "$(_fc_runner)" $@

# Mixed calls such as "make route reports" still run the design's own reports.
ifneq ($(_fc_project),)
override _fc_other_goals := $(filter-out $(_fc_actions),$(MAKECMDGOALS))
ifneq ($(_fc_other_goals),)
.PHONY: $(_fc_other_goals)
$(_fc_other_goals):
	+@$(MAKE) -f "$(_fc_project)" -- "$@"
endif
endif
endif
