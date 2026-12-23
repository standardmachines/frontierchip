# Evaluate one SDC without a timing engine and print its clocks and I/O delays.
# Usage: tclsh sdc_probe.tcl <sdc>   (FC_PRIMARY_PERIOD_PS sets the primary period)
#
# Output, tab separated:
#   clock  <name> <period>
#   delay  <input|output> <clock> <max|min> <value>
#
# Design queries return their arguments or one placeholder, so port counts and
# connectivity are not checked here. OpenROAD signoff checks them.

foreach {name value} {
    DESIGN_NAME probe OUTPUT_CAP_LOAD 1 CLOCK_UNCERTAINTY_CONSTRAINT 0
    CLOCK_TRANSITION_CONSTRAINT 0 TIME_DERATING_CONSTRAINT 0
} { if {![info exists ::env($name)]} { set ::env($name) $value } }

rename puts probe_puts
proc puts {args} {}
# Count checks compare against real ports, which are absent here.
rename error probe_error
proc error {args} {}
# Groups that an SDC builds from port names are empty here.
rename dict probe_dict
proc dict {command args} {
    if {$command eq "get" && ![uplevel 1 [list probe_dict exists {*}$args]]} { return {} }
    if {$command in {lappend set incr append unset}} {
        return [uplevel 1 [list probe_dict $command {*}$args]]
    }
    return [probe_dict $command {*}$args]
}

# Names of clocks passed as a bare name or through get_clock(s).
proc clock_names {value} {
    if {[llength $value] > 1 && [lindex $value 0] in {get_clock get_clocks}} {
        set value [lrange $value 1 end]
    }
    return [string trim [join $value]]
}
foreach query {get_clock get_clocks} { proc $query {args} { return [join $args] } }
foreach query {get_ports get_pins get_cells get_net get_nets get_lib_pins get_lib_cells
               get_fanin get_fanout all_inputs all_outputs all_clocks all_registers} {
    proc $query {args} { return {} }
}
foreach query {get_name get_full_name get_property current_design} {
    proc $query {args} { return {} }
}

proc option {arguments name} {
    set index [lsearch -exact $arguments $name]
    return [expr {$index < 0 ? "" : [lindex $arguments [expr {$index + 1}]]}]
}
proc create_clock {args} {
    set name [option $args -name]
    if {$name eq ""} { set name [string trim [join [lindex $args end]]] }
    probe_puts "clock\t$name\t[expr {double([option $args -period])}]"
    return $name
}
proc create_generated_clock {args} {
    # A generated clock follows its master, so its period is not needed.
    probe_puts "generated\t[option $args -name]"
}
proc io_delay {kind arguments} {
    set clock [clock_names [option $arguments -clock]]
    set skip 0
    set value ""
    foreach word $arguments {
        if {$skip} { set skip 0; continue }
        if {$word in {-clock -reference_pin}} { set skip 1; continue }
        if {[string is double -strict $word]} { set value $word; break }
    }
    if {$value eq ""} { probe_error "no delay value in set_${kind}_delay $arguments" }
    set bounds {}
    foreach bound {max min} { if {"-$bound" in $arguments} { lappend bounds $bound } }
    if {![llength $bounds]} { set bounds {max min} }
    foreach bound $bounds { probe_puts "delay\t$kind\t$clock\t$bound\t[expr {double($value)}]" }
}
proc set_input_delay {args} { io_delay input $args }
proc set_output_delay {args} { io_delay output $args }

# Every other SDC command has no effect on I/O delays.
proc unknown {command args} {
    if {[regexp {^(set|unset|group|report|read|write)_} $command] || $command eq "group_path"} {
        return {}
    }
    probe_error "unsupported SDC command $command"
}
source [lindex $argv 0]
