# Clean-room / BSD-2-Clause (zerobas). A disk whose AUTOEXEC runs MemMan's installer (BLOAD ... ,R), which calls the
# disk ROM's $4022 on a machine with no mapper. At 30 s: H.TIMI ($FD9F) and SP, and on zerobas DRVINT ($FB29, the
# slot and address of the H.TIMI its INIT found), plus two verdicts read off the name table: MemMan's "No free segment" line, and a prompt on the last
# non-blank line. Values and screen text only. Env: M (a label), OUTF (appended), ZB (1 = zerobas: read DRVINT).
set renderer none
set throttle off
catch { set sound_driver null }
proc hex5 {a} { set s ""; for {set i 0} {$i < 5} {incr i} { append s [format "%02X " [debug read memory [expr {$a + $i}]]] }; string trim $s }
after time 30 {
  set f [open $::env(OUTF) a]
  # The name table straight from VRAM (40-column text, at R2 * $400): openMSX's get_screen stops on the cursor cell.
  set base [expr {([debug read {VDP regs} 2] & 0x0F) * 0x400}]
  set scr ""; set lines {}
  for {set r 0} {$r < 24} {incr r} {
    set l ""; for {set c 0} {$c < 40} {incr c} { set ch [debug read VRAM [expr {$base + $r * 40 + $c}]]; append l [expr {$ch >= 32 && $ch < 127 ? [format %c $ch] : " "}] }
    append scr $l "\n"; if {[string trim $l] ne ""} { lappend lines [string trim $l] }
  }
  set memman [expr {[string first "No free segment for MemMan" $scr] >= 0 ? "yes" : "no"}]
  set last [lindex $lines end]
  set prompt [expr {($last eq "Ok" || $last eq "ZB" || [string match "color*" $last]) ? "yes" : "no"}]
  set ts [expr {$::env(ZB) ? " DRVINT=[hex5 0xFB29]" : ""}]
  puts $f "$::env(M) 30 s: H.TIMI=[hex5 0xFD9F]$ts SP=[format %04X [reg sp]] MemMan-no-segment-line=$memman prompt-or-keyline-last=$prompt"
  close $f; exit
}
