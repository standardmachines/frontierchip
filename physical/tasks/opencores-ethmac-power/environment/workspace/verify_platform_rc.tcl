# Stock detailed placement sources PLATFORM_DIR/setRC.tcl after its normal RC setup.
apply {{} {
  set inputs [list $::env(LAYER_PARASITICS_FILE) [file join $::env(PLATFORM_DIR) setRC.tcl]]
  foreach path $inputs {
    set stream [open $path rb]
    try {lappend contents [read $stream]} finally {close $stream}
  }
  lassign $contents supplied platform
  if {$supplied eq "" || $supplied ne $platform} {
    error "The active ORFS platform wire RC differs from the supplied technology file"
  }
}}
