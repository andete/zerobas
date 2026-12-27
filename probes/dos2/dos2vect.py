#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2vect.py -- which addresses above HIMEM ASCII's MSXDOS2.SYS writes to, and the values, on kernels 2.20, 2.30 and 2.31.

    DOS2DISK=... [DOS2SYS=...] python3 probes/dos2/dos2vect.py [220 230 231]          (the variables: dos2entry.py)
--cells: watch only the cells the full run found; much lighter, to repeat it.
System Specification 2.00, 2.4: MSXDOS2.SYS gets disk errors and program ends through KDSK_VECT and KAB_VECT in page 3, whose addresses are not published.
CLEAN-ROOM (Joost, 2026-12-26: "Yes, record them", the addresses above HIMEM MSXDOS2.SYS writes to and the values): a write counts only when MSXDOS2.SYS itself
makes it, that is, from its resident part below HIMEM, or from page 0 before its first call at $F37A. Pushes on the stack are left out. Writes by
the kernel, the BIOS or COMMAND2.COM are dropped, no code address is noted, and nothing is read from MSXDOS2.SYS or the kernel.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dos2entry as E  # noqa: E402  (puts probes/lib on the path)
import probe_tmp  # noqa: E402,F401

TCL = r"""
set throttle off
set ::phase start; set ::order {}
proc w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc mine {} {
  set pc [reg pc]; set d [expr {$::wp_last_address - [reg sp]}]
  if {$d >= -2 && $d <= 1} { return 0 }
  if {$pc >= 0xD600 && $pc < $::himem} { return 1 }
  expr {$::phase eq "start" && $pc >= 0x100 && $pc < 0x1500 && ([debug read ioports 0xFC] & %(mask)d) == 3} }
proc wrote {} {
  set k [format "%%s %%04X" $::phase $::wp_last_address]; set v [format %%02X $::wp_last_value]
  if {![info exists ::val($k)]} { set ::val($k) {}; lappend ::order $k }
  if {$v ni $::val($k)} { lappend ::val($k) $v } }
debug set_bp 0x100 {} { if {![info exists ::himem] && ([debug read ioports 0xFC] & %(mask)d) == 3} {
  set ::himem [w16 0xFC4A]; foreach {a b} {%(range)s} {
    debug set_watchpoint write_mem [list [expr $a] $b] {[reg pc] < $::himem && [mine]} wrote } } }
debug set_bp 0xF37A {} { set ::phase running }
after time 60 {diska eject}
after time 61 {__key "DIR\r"}
after time 66 {__key "A"}
after time 72 { set f [open {%(out)s} w]
  foreach k $::order { puts $f "$k [lrange $::val($k) 0 7] ([llength $::val($k)])" }
  puts $f "SCREEN [string map {\n /} [get_screen]]"; close $f; exit }
"""


def main():
    ks = [a for a in sys.argv[1:] if a[0] != "-"] or list(E.KERNELS)
    ranges = "0xF300 0xF303 0xF323 0xF326 0xF340 0xF340" if "--cells" in sys.argv else "{$::himem} 0xFFFF"
    td = tempfile.mkdtemp(prefix="dos2vect_")
    com = os.path.join(td, "c")
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), os.path.join(HERE, "dos2fns.asm"), com], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("pasmo: " + p.stdout + p.stderr)
    img, said = E.disk(open(com, "rb").read())
    print("\n".join(said))
    E.TCL = TCL.replace("%(range)s", ranges)
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for k, lines in zip(ks, ex.map(lambda k: E.run(k, img, td), ks)):
            print(f"\n===== kernel {k[0]}.{k[1:]}: when, address, the different values (how many)")
            for x in lines:
                print(x, file=sys.stderr if x.startswith("SCREEN") else sys.stdout)


if __name__ == "__main__":
    main()
