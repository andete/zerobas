#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- a BASIC program and our own USR routine call $F37D; typed keys in, the screen out. No ROM
# code read.
# command: python3 -u evidence/basctlc_probe.py > evidence/AE_basctlc_fns.out
"""D-CONINCTLC: Ctrl-C at BDOS 01h (CONIN), 07h (DIRIN) and 08h (INNOE) called through $F37D from Disk BASIC.

Each case boots the machine with a fresh copy of disk/test720.dsk and types a program whose USR routine (our own:
ld c,FN / call $F37D / ld ($D010),a / ret, at $D000 above a CLEAR) waits in the BDOS; the program prints WAIT before
and `GOT n` after, then END. Ctrl-C is typed while it waits (CTRL held in the keyboard matrix, row 6 bit 1). The screen
is read at the end: a key returned shows GOT 3 and END; a break shows whatever BASIC prints instead.
Each function runs a second time with `a` typed instead, to show the program works (GOT 97).

    python3 -u evidence/basctlc_probe.py
"""
import os, shutil, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
from omsx_session import OmsxRun  # noqa: E402
from copyab_probe import tcl  # noqa: E402

MACHINES = (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK"))
ARM = r"""
after time KEYAT {
  if {"KEY" eq "c"} {
    keymatrixdown 6 2
    after time 0.1 {type c}
    after time 0.6 {keymatrixup 6 2}
  } else { type KEY }
}
"""
BODY = r"""
set scrmod [debug read memory 0xFCAF]
set base [expr {([debug read "VDP regs" 2] & 0x7F) << 10}]
set cols [expr {$scrmod == 1 ? 32 : 40}]
for {set row 0} {$row < 24} {incr row} {
  set t ""
  for {set c 0} {$c < $cols} {incr c} {
    set b [debug read "VRAM" [expr {$base + $row*$cols + $c}]]
    if {$b >= 32 && $b < 127} { append t [format %c $b] } else { append t "." }
  }
  emit "ROW [string trimright $t]"
}
exit
"""


def run(machine, fn, key):
    tmpd = tempfile.mkdtemp(prefix="basctlc_")
    dsk = os.path.join(tmpd, "a.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    prog = ("5 CLEAR 200,&HD000\\r"
            "10 FOR I=0 TO 8:READ A:POKE &HD000+I,A:NEXT\\r"
            f"20 DATA 14,{fn},205,125,243,50,16,208,201\\r"
            '30 POKE &HD010,255:DEFUSR=&HD000:PRINT "WAIT":X=USR(0):PRINT "GOT";PEEK(&HD010)\\r'
            '40 PRINT "END"\\r'
            "RUN\\r")
    arm = ARM.replace("KEYAT", "45").replace("KEY", key)
    raw = OmsxRun(machine=machine, diska=dsk).run_job_raw(
        BODY, settle=55.0, timeout=300.0, arm=arm, keys="\\r" + tcl(prog), keys_at=15.0)
    shutil.rmtree(tmpd, ignore_errors=True)
    return [l[4:] for l in raw if l.startswith("ROW") and l[4:].strip()]


def main():
    for fn in (1, 7, 8):
        for key in ("a", "c"):
            for side, m in MACHINES:
                rows = run(m, fn, key)
                tail = rows[rows.index("WAIT"):] if "WAIT" in rows else rows[-5:]
                print(f"{side} fn {fn:02X}h {'Ctrl-C' if key == 'c' else 'a':6s} | " + " / ".join(tail), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
