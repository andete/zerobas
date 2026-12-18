#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- a BASIC program typed in, the screen read out. No ROM code read.
# command: python3 -u evidence/basfcbhid_probe.py > evidence/AE_basfcbhid.out
"""D-FCBHIDDEN: does Disk BASIC see hidden (02h) and system (04h) files? CF-3300 against ours.

A copy of disk/test720.dsk gets five files, each holding its own name: PLAIN.TXT (20h), RO.TXT (01h), HID.TXT (02h),
SYS.TXT (04h), HS.TXT (06h). A program lists them with FILES, OPENs each FOR INPUT (its line, or the error number),
KILLs SYS.TXT, NAMEs HID.TXT AS H2.TXT (the error number, 0 when it worked), and lists again.

    python3 -u evidence/basfcbhid_probe.py
"""
import os
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
from omsx_session import OmsxRun  # noqa: E402
from copyab_probe import tcl  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402
from fcbhid_probe import FILES, _set_attr  # noqa: E402

MACHINES = (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK"))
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
PROG = ("10 ON ERROR GOTO 100\\r"
        "20 FILES:PRINT\\r"
        "30 FOR I=1 TO 5:READ F$:E=0:OPEN F$ FOR INPUT AS #1\\r"
        '40 IF E THEN PRINT F$;" ERR";E ELSE LINE INPUT #1,L$:PRINT L$:CLOSE\\r'
        "50 NEXT\\r"
        '60 E=0:KILL "SYS.TXT":PRINT "KILL SYS";E\\r'
        '70 E=0:NAME "HID.TXT" AS "H2.TXT":PRINT "NAME HID";E\\r'
        "80 FILES:END\\r"
        "90 DATA PLAIN.TXT,RO.TXT,HID.TXT,SYS.TXT,HS.TXT\\r"
        "100 E=ERR:RESUME NEXT\\r"
        "CLS:RUN\\r")


def run(machine):
    tmpd = tempfile.mkdtemp(prefix="basfcbhid_")
    dsk = os.path.join(tmpd, "a.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    for n, attr in FILES:
        fat12_add(img, n, "TXT", f"THIS IS {n}.TXT\r\n".encode())
        _set_attr(img, n, attr)
    open(dsk, "wb").write(img)
    raw = OmsxRun(machine=machine, diska=dsk).run_job_raw(
        BODY, settle=60.0, timeout=300.0, keys="\\r" + tcl(PROG), keys_at=15.0)
    shutil.rmtree(tmpd, ignore_errors=True)
    return [l[4:] for l in raw if l.startswith("ROW") and l[4:].strip()]


def main():
    for side, m in MACHINES:
        print(f"=== {side} {m}", flush=True)
        for r in run(m):
            print(f"   {r}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
