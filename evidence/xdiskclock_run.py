#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: only the clock chip's I/O ports ($B4 / $B5), the PC of each access and the screen are read; no ROM byte.
# R5 = a read of the selected register (its value is not logged), W4 = register selected, W5 = value written.
"""How a disk ROM finds the clock chip: its $B4 / $B5 accesses during a start-up without a disk, on machines as they are, with
the chip taken out (-RTC) and with one added (+RTC).

    python3 evidence/xdiskclock_run.py > evidence/AE_xdiskclock.out"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import omsx_preflight  # noqa: E402
import openmsx_paths  # noqa: E402

RTC = '<RTC id="Real time clock"><io base="0xB4" num="2" type="O"/><io base="0xB5" num="1" type="I"/>' \
      '<sramname>t.cmos</sramname></RTC>'
CASES = [("Philips_NMS_8250", "", None), ("Philips_NMS_8250", "-", None), ("Sony_HB-F900", "", None),
         ("Sony_HB-F900", "-", None), ("Panasonic_FS-A1WSX", "", None), ("Panasonic_FS-A1WSX", "-", None),
         ("National_CF-3300", "", None), ("National_CF-3300", "+", None), ("Philips_VG_8020", "", "Sony_HBD-F1"),
         ("Philips_VG_8020", "+", "Sony_HBD-F1")]
TCL = r'''set throttle off
set o [open {@OUT@} w]
set n 0
proc hit {k} {
  set pc [reg pc]
  if {$pc >= 0x4000 && $pc < 0xC000 && $::n < 4000} { incr ::n; puts $::o "$k [format %04X $pc] [expr {$k eq "R5" ? "--" : [format %02X $::wp_last_value]}]" }
}
debug set_watchpoint write_io 0xB4 {} {hit W4}
debug set_watchpoint write_io 0xB5 {} {hit W5}
debug set_watchpoint read_io 0xB5 {} {hit R5}
after time 25 {
  set s ""
  foreach b [expr {[debug read memory 0xFCAF] == 0 ? {0} : {0x1800}}] { for {set i 0} {$i < 960} {incr i} {
    set c [debug read VRAM [expr {$b + $i}]]; append s [expr {$c > 31 && $c < 127 ? [format %c $c] : " "}] } }
  puts $o "SCREEN [regsub -all { +} $s { }]"; close $o; exit
}
'''


def run(case):
    machine, rtc, ext = case
    share, user = openmsx_paths.find_share(None), openmsx_paths.find_user_share(None)
    with tempfile.TemporaryDirectory(prefix="diskclock_") as d:
        ud = os.path.join(d, "ud")
        os.makedirs(os.path.join(ud, "machines"))
        os.symlink(os.path.join(user, "systemroms"), os.path.join(ud, "systemroms"))
        x = open(os.path.join(share, "machines", machine + ".xml")).read()
        if rtc == "-":
            x, k = re.subn(r"<RTC .*?</RTC>", "", x, flags=re.S)
            assert k == 1, machine
        elif rtc == "+":
            assert "<RTC" not in x, machine
            x = x.replace("</devices>", RTC + "</devices>")
        open(os.path.join(ud, "machines", "case.xml"), "w").write(x)
        out, tcl = os.path.join(d, "out"), os.path.join(d, "t.tcl")
        open(tcl, "w").write(TCL.replace("@OUT@", out))
        env = dict(os.environ, OPENMSX_HOME=os.path.join(d, "home"), OPENMSX_USER_DATA=ud)
        cmd = [omsx_preflight.find_omsx(), "-machine", "case"] + (["-ext", ext] if ext else []) + [
            "-command", "set renderer none; set sound_driver null", "-script", tcl]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
        return open(out).read().splitlines() if os.path.exists(out) else ["NO READING " + r.stderr[-200:].replace(d, "")]


def main():
    print("# command: python3 evidence/xdiskclock_run.py")
    with ThreadPoolExecutor(4) as pool:
        for (m, r, e), lines in zip(CASES, pool.map(run, CASES)):
            print(f"== {m} {r + 'RTC' if r else 'as it is'}{' + ' + e if e else ''}")
            io = [ln for ln in lines if ln[:2] in ("W4", "W5", "R5")]
            print(f"  {len(io)} accesses from $4000-$BFFF")
            for i in range(0, len(io), 10):
                print("  " + "; ".join(io[i:i + 10]))
            print("  " + next((ln for ln in lines if ln[:2] not in ("W4", "W5", "R5")), "no screen")[:400])


if __name__ == "__main__":
    main()
