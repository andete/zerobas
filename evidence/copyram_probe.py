#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys in; WHICH RAM addresses are written during the COPY (a write watchpoint counting
# hits per address, no byte values recorded) and the published BASIC pointers. No ROM or RAM code read.
# command: python3 -u evidence/copyram_probe.py 100 > evidence/AE_copyram_cf.out
"""D-DSKIBCOPY: where the CF-3300 keeps a cross-drive COPY's buffer and state.

Boots a fresh copy of disk/test720.dsk, writes BIG (K records of 254 bytes) on A: from BASIC, then types
`COPY "A:BIG" TO "B:B2"` with spaces for the swap prompts. From the COPY's start every write to $8000-$FFFF is
counted per address; the written addresses are printed as runs (start-end, bytes, writes), with the BASIC
pointers STREND ($F6C6), STKTOP ($F674), MEMSIZ ($F672), HIMEM ($FC4A) read at the end.

    python3 -u evidence/copyram_probe.py [K] [MACHINE]      (default 100, National_CF-3300)
"""
import os, shutil, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
from omsx_session import OmsxRun  # noqa: E402
from copyab_probe import tcl  # noqa: E402

ARM = r"""
array set ::w {}
debug set_watchpoint write_mem {0x8000 0xFFFF} {[machine_info time] > COPYAT} {incr ::w($::wp_last_address)}
"""
BODY = r"""
set addrs [lsort -integer [array names ::w]]
set s -1; set p -1; set n 0
foreach a $addrs {
  if {$s >= 0 && $a != $p + 1} { emit [format "RUN %04X-%04X %5d B %6d writes" $s $p [expr {$p - $s + 1}] $n]; set s -1 }
  if {$s < 0} { set s $a; set n 0 }
  incr n $::w($a)
  set p $a
}
if {$s >= 0} { emit [format "RUN %04X-%04X %5d B %6d writes" $s $p [expr {$p - $s + 1}] $n] }
proc w16 {a} { expr {[debug read memory $a] | ([debug read memory [expr {$a + 1}]] << 8)} }
emit [format "PTR STREND=%04X STKTOP=%04X MEMSIZ=%04X HIMEM=%04X" [w16 0xF6C6] [w16 0xF674] [w16 0xF672] [w16 0xFC4A]]
exit
"""


def main():
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    machine = sys.argv[2] if len(sys.argv) > 2 else "National_CF-3300"
    tmpd = tempfile.mkdtemp(prefix="copyram_")
    dsk = os.path.join(tmpd, "a.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    make = f'CLEAR 1000:OPEN"A:BIG" FOR OUTPUT AS 1:FOR I=1 TO {k}:PRINT#1,STRING$(254,65);:NEXT:CLOSE\\r'
    copy = 'CLOSE:COPY "A:BIG" TO "B:B2"\\r' + " " * 600
    at = max(60.0, 20.0 + 1.2 * k)
    raw = OmsxRun(machine=machine, diska=dsk).run_job_raw(
        BODY, settle=at + 110.0, timeout=1800.0, arm=ARM.replace("COPYAT", f"{at:.1f}"),
        keys="\\r" + tcl(make), keys_at=15.0, keys2=tcl(copy), keys2_at=at)
    shutil.rmtree(tmpd, ignore_errors=True)
    print(f"# {machine}, K={k} ({254 * k} B), COPY typed at {at:.0f} s")
    for l in raw:
        if l.startswith(("RUN", "PTR")):
            print(l, flush=True)


if __name__ == "__main__":
    main()
