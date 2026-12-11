# Preserve the resolved Basilisk constraints whose flags OpenSTA's writer omits.
# Leave traces observe successful stock commands without changing their Tcl call scope.
namespace eval ::basilisk_source {
    variable output [file join [file dirname $::env(FC_STA_OUTPUT)] basilisk-source-constraints.sdc]
    close [open $output w]
}

proc ::basilisk_source::selection {getter name} {
    # Ordinary bus and hierarchical names stay readable. For arbitrary Tcl
    # characters quote both the pattern list and the command argument.
    if {[regexp {[\\{}[:space:]]} $name]} {
        return [format {[%s %s]} $getter [list [list $name]]]
    }
    return [format {[%s {%s}]} $getter $name]
}

proc ::basilisk_source::word {value} {
    if {![sta::is_object $value]} { return [list $value] }
    switch -- [sta::object_type $value] {
        Port {set getter get_ports}
        Pin {
            if {[get_property $value is_port]} {set getter get_ports} else {set getter get_pins}
        }
        Clock {set getter get_clocks}
        default {error "unexpected Basilisk constraint object [sta::object_type $value]"}
    }
    return [selection $getter [get_full_name $value]]
}

proc ::basilisk_source::capture {invocation code result operation} {
    if {$code != 0} { return }
    variable output
    set command [namespace tail [lindex $invocation 0]]
    set prefix [list $command]
    set previous ""
    foreach value [lrange $invocation 1 end-1] {
        if {$previous eq "-clock" && ![sta::is_object $value]} {
            lappend prefix [selection get_clocks $value]
        } else {
            lappend prefix [word $value]
        }
        set previous $value
    }
    # IO and sense accept a collection of targets. A data check ends with
    # its scalar margin. Emit each target independently using exact names.
    set sink [open $output a]
    try {
        foreach value [lindex $invocation end] {
            puts $sink [join [concat $prefix [list [word $value]]] " "]
        }
    } finally {
        close $sink
    }
}

namespace eval ::basilisk_source {
    foreach command {set_input_delay set_output_delay set_data_check set_sense} {
        trace add execution ::$command leave ::basilisk_source::capture
    }
    unset command
}
