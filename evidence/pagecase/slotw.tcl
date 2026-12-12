# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: per page-case marker, every slot-register write (port $A8, address $FFFF) with the PC that made it,
# and every arrival of PC at the BIOS slot entries ($000C RDSLT, $0014 WRSLT, $001C CALSLT, $0024 ENASLT) and at the
# FDC's command register writes -- the first 400 rows per marker; addresses and register values only.
set ::sk boot
set ::sn [dict create]
set ::srows {}
proc ::srow {txt} {
  dict incr ::sn $::sk
  if {[dict get $::sn $::sk] <= 400} {lappend ::srows "$::sk [format %.6f [machine_info time]] $txt"}
}
debug set_watchpoint write_io 0x2E {} {set ::sk $::wp_last_value; lappend ::srows "MARK $::sk"}
debug set_watchpoint write_io 0xA8 {[string is integer $::sk]} {::srow "A8:=[format %02X $::wp_last_value] PC=[format %04X [reg PC]]"}
debug set_watchpoint write_mem 0xFFFF {[string is integer $::sk]} {::srow "FFFF:=[format %02X $::wp_last_value] PC=[format %04X [reg PC]] p3=[join [get_selected_slot 3] -]"}
foreach a {0x000C 0x0014 0x001C 0x0024} {
  debug set_bp $a {[string is integer $::sk]} "::srow \"PC=[format %04X $a] p0=\[join \[get_selected_slot 0\] -\]\""
}
foreach a {0x7F80 0x7FB8 0xBF80 0xBFB8 0x7FF8 0xBFF8} {
  debug set_watchpoint write_mem $a {[string is integer $::sk]} {::srow "CMD@[format %04X $::wp_last_address]:=[format %02X $::wp_last_value] PC=[format %04X [reg PC]]"}
}
proc ::sdump {fn} {set f [open $fn w]; foreach x $::srows {puts $f $x}; close $f}
