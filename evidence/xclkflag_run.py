#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: only the RAM cell $F338 (each value written to it, and its value at 25 s) and the screen are read; no ROM byte.
"""The disk ROM's "there is a clock chip" cell, $F338, after a start-up without a disk, on machines as they are, with the chip
taken out (-RTC) and with one added (+RTC).

    python3 evidence/xclkflag_run.py > evidence/AE_xclkflag_ref.out"""
from concurrent.futures import ThreadPoolExecutor

import xdiskclock_run as dc

dc.TCL = r'''set throttle off
set o [open {@OUT@} w]
debug set_watchpoint write_mem 0xF338 {} {puts $::o [format "%.1f:%02X" [machine_info time] $::wp_last_value]}
after time 25 {
  set s ""
  set b [expr {[debug read memory 0xFCAF] == 0 ? 0 : 0x1800}]
  for {set i 0} {$i < 960} {incr i} {
    set c [debug read VRAM [expr {$b + $i}]]; append s [expr {$c > 31 && $c < 127 ? [format %c $c] : " "}] }
  puts $o "F338 [format %02X [debug read memory 0xF338]]"
  puts $o "ASKS [expr {[string match -nocase {*enter date*} $s] ? {yes} : {no}}]"; close $o; exit
}
'''


def main():
    print("# command: python3 evidence/xclkflag_run.py")
    print("# machine, the clock chip, $F338 at 25 s, whether the date is asked, the values written to $F338 (second:value)")
    with ThreadPoolExecutor(5) as pool:
        for (m, r, e), lines in zip(dc.CASES, pool.map(dc.run, dc.CASES)):
            v = dict(ln.split(" ", 1) for ln in lines if " " in ln)
            print(f"{m + (' + ' + e if e else ''):32} {r + 'RTC' if r else 'as it is':9} {v.get('F338', '?'):3} "
                  f"{v.get('ASKS', '?'):4} {' '.join(ln for ln in lines if ':' in ln)}")


main()
