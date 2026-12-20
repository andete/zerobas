# Clean-room / BSD-2-Clause (zerobas). The RAM cells C-BIOS's chkram probes (each page start, $8000-$F000),
# read once after boot (1 s), and with a disk in drive A whether the boot loader reaches $B000, how often the
# machine resets, and SCRMOD at 20 / 45 s. Values only: work-area RAM, breakpoints at $0000 and at the
# loader's own entry. Env: M (a label), OUTF (appended), DISK (1 = the disk timeline too).
set renderer none
set throttle off
catch { set sound_driver null }
set ::f [open $::env(OUTF) a]
set ::b 0; set ::r 0
after time 1.0 {
  set s ""; for {set p 0x80} {$p <= 0xF0} {incr p 8} { append s [format "%02X " [debug read memory [expr {$p * 256}]]] }
  puts $::f "$::env(M) at 1 s, \$8000 / \$8800 / ... / \$F000: $s"
  if {!$::env(DISK)} { close $::f; exit }
}
debug set_bp 0xB000 {[machine_info time] > 1.5 && !$::b} { set ::b 1; puts $::f "$::env(M) loader reaches \$B000 at [format %.2f [machine_info time]] s" }
debug set_bp 0x0000 {[machine_info time] > 1.0} { incr ::r }
proc snap {t} { puts $::f "$::env(M) $t s: SCRMOD=[debug read memory 0xFCAF] resets=$::r" }
foreach t {20 45} { after time $t [list snap $t] }
after time 46 { close $::f; exit }
