# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

# per-marker address maps over $EF95-$F1C8 (addresses only): W = written, X = fetched as code (the read at PC .. PC+3)
set ::mk boot
set ::mw [dict create]
set ::mx [dict create]
set ::ord {}
debug set_watchpoint write_io 0x2E {} {set ::mk $::wp_last_value; lappend ::ord "[format %.3f [machine_info time]] $::mk"}
debug set_watchpoint write_mem {0xEF95 0xF1C8} {} {dict set ::mw "$::mk:$::wp_last_address" 1}
debug set_watchpoint read_mem {0xEF95 0xF1C8} {} {set d [expr {$::wp_last_address - [reg PC]}]; if {$d >= 0 && $d <= 3} {dict set ::mx "$::mk:$::wp_last_address" 1}}
proc ::mkdump {fn} {set f [open $fn w]; puts $f "ORD $::ord"; puts $f "MW [dict keys $::mw]"; puts $f "MX [dict keys $::mx]"; close $f}
