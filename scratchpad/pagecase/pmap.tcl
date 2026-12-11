# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: per page-case marker, which addresses of $E000-$F37F are written (W) and read as data (R: not a code
# fetch, i.e. not at PC .. PC+3) -- addresses only, never a value. The marker is what the probe program OUTs to $2E.
set ::pk boot
set ::pw [dict create]
set ::pr [dict create]
set ::pord {}
debug set_watchpoint write_io 0x2E {} {set ::pk $::wp_last_value; lappend ::pord $::pk}
debug set_watchpoint write_mem {0xE000 0xF37F} {} {dict set ::pw "$::pk:$::wp_last_address" 1}
debug set_watchpoint read_mem {0xE000 0xF37F} {} {set d [expr {$::wp_last_address - [reg PC]}]; if {$d < 0 || $d > 3} {dict set ::pr "$::pk:$::wp_last_address" 1}}
proc ::pdump {fn} {set f [open $fn w]; puts $f "ORD $::pord"; puts $f "W [dict keys $::pw]"; puts $f "R [dict keys $::pr]"; close $f}
