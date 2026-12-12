# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: for pagecase2.com -- per marker, the PC and the slot in each page at each access to the 100-byte DTAs
# ($1000 / $5000 / $9000: a write for RDBLK, a read for WRBLK; the first 3 per marker and access kind), and the code
# fetched / addresses written in $EF95-$F1C8 (addresses only, never a value).
set ::bk boot
set ::bn [dict create]
set ::brows {}
set ::bw [dict create]
set ::bx [dict create]
debug set_watchpoint write_io 0x2E {} {set ::bk $::wp_last_value; lappend ::brows "MARK $::bk"}
proc ::bacc {kind} {
  set k "$::bk:$kind"; dict incr ::bn $k
  if {[dict get $::bn $k] <= 3} {lappend ::brows "$::bk $kind @[format %04X $::wp_last_address] PC=[format %04X [reg PC]] p0=[join [get_selected_slot 0] -] p1=[join [get_selected_slot 1] -] p2=[join [get_selected_slot 2] -] p3=[join [get_selected_slot 3] -]"}
}
foreach b {0x1000 0x5000 0x9000} {
  debug set_watchpoint write_mem [list $b [expr {$b + 99}]] {[string is integer $::bk] && $::bk >= 21} {::bacc W}
  debug set_watchpoint read_mem  [list $b [expr {$b + 99}]] {[string is integer $::bk] && $::bk >= 21} {set d [expr {$::wp_last_address - [reg PC]}]; if {$d < 0 || $d > 3} {::bacc R}}
}
debug set_watchpoint write_mem {0xEF95 0xF1C8} {} {dict set ::bw "$::bk:$::wp_last_address" 1}
debug set_watchpoint read_mem {0xEF95 0xF1C8} {} {set d [expr {$::wp_last_address - [reg PC]}]; if {$d >= 0 && $d <= 3} {dict set ::bx "$::bk:$::wp_last_address" 1}}
proc ::bdump {fn} {set f [open $fn w]; foreach x $::brows {puts $f "ROW $x"}; puts $f "MW [dict keys $::bw]"; puts $f "MX [dict keys $::bx]"; puts $f "ORD"; close $f}
