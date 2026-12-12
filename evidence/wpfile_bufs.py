#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WPFILE (a) (Joost 2026-12-02: "Investigate what reference does"): WHICH of the CF-3300's three sector buffers
holds a WRSEQ's dirty sector, and where FOPEN / SFIRST / RDABS / RDSEQ put theirs -- both machines.

BDOSXW (probes/disk/bdosxw.asm) on a WRITABLE copy of its disk, records dropped / record 2 chosen with --steps /
--op2 (no FCLOSE, so a dirty sector is still dirty at the `done` anchor); at the anchor the span $EB95..$F194 (the
CF-3300's three 512 B buffers; work-area RAM -- readable, never a ROM byte) is read and each buffer classified:
    WRSEQ-DATA    WRSEQ's record pattern (bdosxw wrpat: (i*3+1) & $FF) at its start
    OLD-DATA      WPFILE.DAT's own bytes ((i*7+5) & $FF) at its start
    DIR(...)      a directory sector (the 8.3 names found in it)
    FAT           starts F9 FF FF            BOOT   starts EB / E9
    other         none of these (NO bytes shown: the span may hold the reference's RAM-resident code, which is
                  never read or recorded -- clean room)
    python3 -u scratchpad/wpfile_bufs.py
"""
import os
import re
import stat
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
BUFS = ((0xEB95, "$EB95"), (0xED95, "$ED95"), (0xEF95, "$EF95"))
SCEN = (("FOPEN only", "1,0,0,0", None, 1), ("FOPEN, WRSEQ", "1,1,0,0", None, 1),
        (".. then FOPEN COMMAND.COM", "1,1,1,0", "0x0F:fcb2", 1), (".. then SFIRST", "1,1,1,0", "0x11:fcb2", 1),
        (".. then RDABS sector 0", "1,1,1,0", "0x2F:0:0x0100", 1), (".. then RDSEQ (same file)", "1,1,1,0", "0x14:fcb", 1),
        ("FOPEN, WRSEQ x5 (2nd sector)", "1,1,0,0", None, 5))
WRP = bytes((i * 3 + 1) & 0xFF for i in range(16))
OLD = bytes((i * 7 + 5) & 0xFF for i in range(16))


def cls(b: bytes) -> str:
    if b[:16] == WRP:
        return "WRSEQ-DATA"
    if b[:16] == OLD:
        return "OLD-DATA"
    if b[128:144] == WRP[:16] or b[256:272] == WRP:
        return "WRSEQ-DATA(at +128/+256)"
    names = sorted({m.decode() for m in re.findall(rb"[A-Z0-9 ]{8}[A-Z0-9 ]{3}(?=[\x00-\x3f])", b[:512])
                    if m.strip() and m[0:1] != b" " and b[:512].index(m) % 32 == 0})
    if names:
        return "DIR(" + ",".join(n[:8].strip() + "." + n[8:].strip() for n in names[:4]) + ")"
    if b[:3] == b"\xF9\xFF\xFF":
        return "FAT"
    if b[:1] in (b"\xEB", b"\xE9"):
        return "BOOT"
    return "other"     # CLEAN-ROOM: no bytes shown -- a buffer span may hold the reference's RAM-resident code


for title, steps, op2, n in SCEN:
    out = f"/tmp/zerobas_wpbufs_{steps.replace(',', '')}_{(op2 or 'x').replace(':', '_')}_{n}.dsk"
    if os.path.exists(out):
        os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
    b = subprocess.run([sys.executable, os.path.join(REPO, "probes", "disk", "build_bdosxw_disk.py"), "--dos-disk", DOS,
                        "--out", out, "--steps", steps, "--wrseq-n", str(n)] + (["--op2", op2] if op2 else []),
                       capture_output=True, text=True, check=True)
    os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)                     # WRITABLE: no error handler in the way
    at = re.search(r"--at (0x[0-9a-f]+)", b.stdout).group(1)
    print(f"== {title}")
    got = {}
    for side in ("stock", "ours"):                  # one side at a time: the one-sided dump prints the whole span
        r = subprocess.run([sys.executable, "-u", "probes/disk/disk_probe_diff.py", "capture", "--at", at,
                            "--arm-check-val", "0xf3", "--settle", "90", "--machine", side, "--mem", "0xEB95:0x600",
                            "--diska", out], cwd=REPO, capture_output=True, text=True, timeout=900)
        m = re.search(r"memory 0x[0-9a-fA-F]+\+\d+:\s*([0-9A-F ]+)", r.stdout)
        got[side] = bytes.fromhex(m.group(1).replace(" ", "")) if m else None
        if not got[side] or len(got[side]) < 0x600:
            print(f"   {side:5s} NO FULL DUMP ({len(got[side] or b'')} B): " + " | ".join(r.stdout.splitlines()[-3:]))
            got[side] = None
    for side in ("stock", "ours"):
        d = got[side]
        if d is None:
            continue
        print(f"   {side:5s} " + "   ".join(f"{name}: {cls(d[a - 0xEB95:a - 0xEB95 + 512])}" for a, name in BUFS))
