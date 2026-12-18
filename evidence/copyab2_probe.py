#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys in, the work-area cell $F33F (the current logical drive) watched, the diskette images
# read back as files afterwards; no ROM code read.
# command: python3 -u evidence/copyab2_probe.py 1 8 64 100 > evidence/AE_copyab2_twodisks.out
"""D-DSKIBCOPY: Disk BASIC's `COPY "A:BIG" TO "B:B2"` on a one-drive machine with TWO diskettes.

Each case boots with diskette A (a fresh copy of disk/test720.dsk) in the drive and writes BIG on it from BASIC
(K records of 254 bytes, each record a different letter). Diskette B is another fresh copy, without BIG. Every write
to $F33F (0 = A:, 1 = B:) puts the matching diskette in the drive, as a user answering the swap prompt would; the
spaces typed slowly answer the prompts. Afterwards both images are read as files: B2 on diskette B must hold BIG's
bytes from diskette A, A must have no B2 and B no BIG.

    python3 -u evidence/copyab2_probe.py [K ...]          (default 1 8 64 100)
"""
import os, shutil, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
from omsx_session import OmsxRun  # noqa: E402
from copyab_probe import tcl  # noqa: E402

MACHINES = (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK"))
ARM = r"""
set ::ins 0
set ::nsw 0
proc ::drvsel {v} {
  if {$v > 1 || $v == $::ins} return
  set ::ins $v
  incr ::nsw
  if {$v == 0} { diska DISKA } else { diska DISKB }
}
debug set_watchpoint write_mem 0xF33F {} {::drvsel $::wp_last_value}
"""
BODY = r"""
emit "INSERTS $::nsw"
exit
"""


def run(machine, k):
    tmpd = tempfile.mkdtemp(prefix="copyab2_")
    da, db = os.path.join(tmpd, "a.dsk"), os.path.join(tmpd, "b.dsk")
    for d in (da, db):
        shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), d)
    make = (f'CLEAR 1000:OPEN"A:BIG" FOR OUTPUT AS 1:FOR I=1 TO {k}:PRINT#1,STRING$(254,65+(I MOD 26));:NEXT'
            ':CLOSE\\r')
    copy = 'CLOSE:COPY "A:BIG" TO "B:B2"\\r' + " " * 600
    at = max(60.0, 20.0 + 1.2 * k)
    arm = ARM.replace("DISKA", da).replace("DISKB", db)
    raw = OmsxRun(machine=machine, diska=da).run_job_raw(
        BODY, settle=at + 110.0, timeout=900.0, arm=arm, keys="\\r" + tcl(make), keys_at=15.0, keys2=tcl(copy),
        keys2_at=at)
    fa, fb = files(da), files(db)
    shutil.rmtree(tmpd, ignore_errors=True)
    ins = next((l for l in raw if l.startswith("INSERTS")), "INSERTS ?")
    return ins, fa, fb


def files(dsk):
    """{name: bytes} of the root directory's files, read through the first FAT."""
    img = open(dsk, "rb").read()
    spc, rsv, nfat = img[13], img[14] | img[15] << 8, img[16]
    nroot, spf = img[17] | img[18] << 8, img[22] | img[23] << 8
    fat = img[rsv * 512:(rsv + spf) * 512]
    root = (rsv + nfat * spf) * 512
    data = root + nroot * 32

    def link(c):
        v = fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF

    out = {}
    for i in range(nroot):
        e = img[root + 32 * i: root + 32 * i + 32]
        if e[0] in (0, 0xE5) or e[11] & 0x18:
            continue
        name = e[0:8].decode("latin-1").strip()
        size, c, body = int.from_bytes(e[28:32], "little"), e[26] | e[27] << 8, b""
        while 2 <= c < 0xFF8 and len(body) < size:
            off = data + (c - 2) * spc * 512
            body += img[off: off + spc * 512]
            c = link(c)
        out[name] = body[:size]
    return out


def main():
    ks = [int(x) for x in sys.argv[1:]] or [1, 8, 64, 100]
    for k in ks:
        for side, m in MACHINES:
            ins, fa, fb = run(m, k)
            big, b2 = fa.get("BIG"), fb.get("B2")
            ok = big is not None and b2 == big and "B2" not in fa and "BIG" not in fb
            print(f"{side} K={k:3d} ({254 * k:6d} B)  {ins}  A: BIG {len(big) if big else None} B2 {'B2' in fa}"
                  f"  B: B2 {len(b2) if b2 is not None else None} BIG {'BIG' in fb}"
                  f"  {'SAME BYTES' if ok else 'DIFFER'}", flush=True)


if __name__ == "__main__":
    main()
