# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: during a COPY on our own disk ROM, every RDBLK ($47B2) and WRBLK ($47BE) call with the DTA cell
# (BDOS_DTA $F2FB) and HL (the record count), and every DSKIO ($424F, this build's address) with HL, B and Cy.
set ::drows {}
proc ::dt_on {what} {
  if {[lindex [get_selected_slot 1] 0] != 3} return
  set dta [expr {[peek 0xF2FB] + 256 * [peek 0xF2FC]}]
  lappend ::drows [format "%.6f %s DTA=%04X HL=%04X DE=%04X B=%02X F=%02X" [machine_info time] $what $dta [reg HL] [reg DE] [reg B] [reg F]]
}
debug set_bp 0x47B2 {} {::dt_on RDBLK}
debug set_bp 0x47BE {} {::dt_on WRBLK}
debug set_bp 0x424F {} {::dt_on DSKIO}
proc ::ddump {fn} {set f [open $fn w]; foreach x $::drows {puts $f $x}; close $f}
