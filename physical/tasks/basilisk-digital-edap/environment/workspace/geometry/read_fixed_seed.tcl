# Load the geometry over the already-linked mapped netlist. OpenROAD 943a4d2c
# skips missing supply nets and BTerms during a floorplan-only DEF read.
namespace eval fixed_seed {
  variable expected [dict create \
    ChipTop [dict create signals 363 macros 261 VDD 638468 VSS 638468] \
    basilisk_digital_core [dict create signals 119 macros 26 VDD 674265 VSS 674241]]
}

proc fixed_seed::prepare {} {
  variable expected
  set block [ord::get_db_block]
  set top [$block getName]
  if {![dict exists $expected $top]} {
    error "expected linked ChipTop or basilisk_digital_core; found $top"
  }
  set signals 0
  foreach term [$block getBTerms] {
    if {[$term getSigType] ni {POWER GROUND}} {
      incr signals
    }
  }
  if {$signals != [dict get $expected $top signals]} {
    error "wrong mapped signal boundary on $top: $signals ports"
  }
  foreach {rail use} {VDD POWER VSS GROUND} {
    set net [$block findNet $rail]
    if {$net eq "NULL"} {
      set net [odb::dbNet_create $block $rail]
      $net setSigType $use
    } elseif {[$net getSigType] ne $use || [llength [$net getSWires]]} {
      error "expected an empty $use net for $rail on $top"
    }
    $net setSpecial
    set term [$block findBTerm $rail]
    if {$term eq "NULL"} {
      set term [odb::dbBTerm_create $net $rail]
      $term setSigType $use
      $term setIoType INOUT
    } elseif {[[$term getNet] getName] ne $rail || [$term getSigType] ne $use ||
              [$term getIoType] ne "INOUT" || [llength [$term getBPins]]} {
      error "unexpected pre-existing $rail supply port on $top"
    }
    $term setSpecial
  }
}

proc fixed_seed::check {path} {
  variable expected
  set block [ord::get_db_block]
  set top [$block getName]
  foreach {rail use} {VDD POWER VSS GROUND} {
    set net [$block findNet $rail]
    set term [$block findBTerm $rail]
    if {$net eq "NULL" || $term eq "NULL" || [$net getSigType] ne $use ||
        [[$term getNet] getName] ne $rail || [$net getBTermCount] != 1 ||
        [$net getITermCount] != [dict get $expected $top $rail] ||
        ![llength [$net getSWires]] || ![llength [$term getBPins]]} {
      error "missing supply contacts, fixed wires or pin shapes on $top/$rail"
    }
  }
  foreach term [$block getBTerms] {
    if {![llength [$term getBPins]]} {
      error "missing issued pin geometry on $top/[$term getName]"
    }
  }
  set rows 0
  set macros 0
  set orientations [dict create N R0 S R180 W R90 E R270]
  set file [open $path r]
  try {
    while {[gets $file line] >= 0} {
      if {[string trim $line] eq "END COMPONENTS"} {
        break
      }
      if {[regexp {^\s*ROW\s+} $line]} {
        incr rows
      }
      if {![regexp {^\s*-\s+(\S+)\s+(\S+)\s+\+ FIXED\s+\(\s*(\d+)\s+(\d+)\s*\)\s+(\w+)\s} \
          $line unused name master x y orient]} {
        continue
      }
      incr macros
      set inst [$block findInst $name]
      if {$inst eq "NULL"} {
        set inst [$block findInst [string map [list {\[} {[} {\]} {]}] $name]]
      }
      if {$inst eq "NULL" || [[$inst getMaster] getName] ne $master ||
          [$inst getPlacementStatus] ne "FIRM" ||
          [$inst getOrient] ne [dict get $orientations $orient] ||
          [[$inst getBBox] xMin] != $x || [[$inst getBBox] yMin] != $y} {
        error "missing or displaced $master in fixed DEF: $name"
      }
    }
  } finally {
    close $file
  }
  if {$macros != [dict get $expected $top macros] || $rows == 0 ||
      $rows != [llength [$block getRows]]} {
    error "incomplete hard-macro or row import on $top"
  }
}

proc fixed_seed::read {path} {
  fixed_seed::prepare
  read_def -floorplan_initialize $path
  fixed_seed::check $path
}
