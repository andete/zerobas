#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the WRITE-PROTECTED disk for the BDOSXW.COM exerciser (D-DISKCONTRACT gap 2, 2026-12-02: write-protect
on the FILE writes -- WRSEQ, WRBLK, FCLOSE -- through the BDOS and DISKVE; BDOSXE covers FMAKE / WRABS / RDABS).

Assembles bdosxw.asm, injects BDOSXW.COM, a 1024-byte WPFILE.DAT for it to open, and an AUTOEXEC.BAT that runs it
into a copy of a DOS disk, then makes the image file READ-ONLY (openMSX mounts it write-protected on both machines,
as for BDOSXE). Prints the `done` anchor and the capture block (regs + hrec + hcount + dv0 + bv0 + abmark + absp),
read from the .sym -- never hand-guessed.

Usage:
  python3 probes/disk/build_bdosxw_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk [--out PATH] [--answers 1,0]
"""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # sibling probes
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
from disk_probe_bdos import fat12_add  # noqa: E402  (reuse, don't duplicate)
import probe_tmp  # noqa: E402  (every scratch file under the project's temp root)

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "bdosxw.asm")
SYM_NAMES = ("done", "regs", "hcount", "answers", "dv0", "steps", "wrseq_n", "op2", "op2de", "op2hl", "fcb", "fcb2", "op2pre", "waitkey", "hguard", "op2_ret", "op2dta")


def assemble(tmp_dir: str) -> tuple[bytes, dict]:
    com = os.path.join(tmp_dir, "bdosxw.com")
    sym = os.path.join(tmp_dir, "bdosxw.sym")
    subprocess.run(["pasmo", "--bin", ASM, com, sym], check=True)
    addrs: dict = {}
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        name = name.strip()
        if name in SYM_NAMES:
            addrs[name] = int(rest.strip().split()[-1].rstrip("H"), 16)
    missing = [n for n in SYM_NAMES if n not in addrs]
    if missing:
        sys.exit(f"could not find symbol(s) {missing} in bdosxw.sym")
    return open(com, "rb").read(), addrs


def build(dos_src: str, out: str, tmp_dir: str, answers=(), steps=(), wrseq_n=1, op2=None, op2pre=0, waitkey=0, hguard=6, fcb2name=None, fcb2b36=None, op2dta=0) -> dict:
    com_bytes, addrs = assemble(tmp_dir)
    com = bytearray(com_bytes)
    for i, a in enumerate(answers):             # the handler's answer per call (0 / 1)
        com[addrs["answers"] - 0x100 + i] = a
    for i, a in enumerate(steps):               # 0 = skip record i (D-WPFILE: which call makes which write)
        com[addrs["steps"] - 0x100 + i] = a
    com[addrs["wrseq_n"] - 0x100] = wrseq_n     # D-WPFILE (a): WRSEQs in record 1
    com[addrs["op2pre"] - 0x100] = op2pre       # 1: FOPEN fcb2 before record 2's call
    com[addrs["waitkey"] - 0x100] = waitkey     # 1: CONIN before record 2 (an eject in between)
    com[addrs["hguard"] - 0x100] = hguard       # the handler answers Abort from this call on
    com[addrs["op2dta"] - 0x100:addrs["op2dta"] - 0x100 + 2] = op2dta.to_bytes(2, "little")
    if fcb2b36 is not None:                     # D-SETRNDR36: a byte at the 2nd FCB's +36 (and +33..35 $FF)
        o = addrs["fcb2"] - 0x100
        com[o + 33:o + 36] = b"\xff\xff\xff"
        com[o + 36] = fcb2b36
    if fcb2name:                                # gap 6: a name the disk does NOT hold (SFIRST / FDEL "not found")
        n = fcb2name.upper().ljust(11)[:11].encode("ascii")
        com[addrs["fcb2"] - 0x100 + 1:addrs["fcb2"] - 0x100 + 12] = n
    if op2:                                     # D-WPFILE (a): record 2 = FN[:DE[:HL]], DE / HL a number or fcb / fcb2
        parts = op2.split(":")
        val = lambda t: addrs[t] if t in ("fcb", "fcb2") else int(t, 0)
        com[addrs["op2"] - 0x100] = int(parts[0], 0)
        for k, name in ((1, "op2de"), (2, "op2hl")):
            if len(parts) > k:
                v = val(parts[k])
                com[addrs[name] - 0x100:addrs[name] - 0x100 + 2] = bytes((v & 0xFF, v >> 8))
    com_bytes = bytes(com)
    if os.path.exists(out):                       # a previous run left it read-only
        os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
    shutil.copyfile(dos_src, out)
    img = bytearray(open(out, "rb").read())
    fat12_add(img, "BDOSXW", "COM", com_bytes)
    fat12_add(img, "WPFILE", "DAT", bytes((i * 7 + 5) & 0xFF for i in range(1024)))
    fat12_add(img, "AUTOEXEC", "BAT", b"BDOSXW\r\n")
    open(out, "wb").write(img)
    os.chmod(out, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)   # write-protected mount
    addrs["sig"] = com_bytes[2]                   # byte at $0102 (resident-program arm)
    addrs["len"] = addrs["dv0"] + 4 + 5 - addrs["regs"]
    if addrs["len"] != 4 * 8 + 6 * 8 + 1 + 4 + 5:
        sys.exit(f"regs / hrec / hcount are not contiguous ({addrs['len']} B)")
    return addrs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True, help="source MSX-DOS 1 disk (e.g. test.dsk)")
    # under the temp ROOT, not probe_tmp.tmp(): this process's own directory is removed at
    # exit, and the printed command uses the image from ANOTHER process
    os.makedirs(probe_tmp.BASE, exist_ok=True)
    ap.add_argument("--out", default=os.path.join(probe_tmp.BASE, "zerobas_bdosxw.dsk"))
    ap.add_argument("--tmp-dir", default=probe_tmp.BASE)
    ap.add_argument("--answers", default="", help="the handler's answer per call, e.g. 1,0")
    ap.add_argument("--steps", default="", help="per record 1 = run / 0 = skip, e.g. 1,1,0,1")
    ap.add_argument("--wrseq-n", type=int, default=1, help="WRSEQs in record 1 (1..255)")
    ap.add_argument("--hguard", type=int, default=6, help="the handler answers Abort from this call on (count past 6)")
    ap.add_argument("--waitkey", type=int, default=0, help="1 = CONIN before record 2 (empty the drive meanwhile)")
    ap.add_argument("--op2pre", type=int, default=0, help="1 = FOPEN the 2nd FCB (COMMAND.COM) before record 2")
    ap.add_argument("--op2", default=None, help="record 2 as FN[:DE[:HL]], e.g. 0x14:fcb (RDSEQ) or 0x2F:0:0x0100 (RDABS)")
    ap.add_argument("--op2dta", type=lambda x: int(x, 0), default=0, help="SETDTA to this address before record 2 (0: none)")
    ap.add_argument("--fcb2b36", type=lambda x: int(x, 0), default=None, help="the 2nd FCB's +36 (+33..35 := $FF)")
    ap.add_argument("--fcb2name", default=None, help="the 2nd FCB's 11-char name instead of COMMAND COM, e.g. NOSUCH  COM")
    args = ap.parse_args()
    addrs = build(args.dos_disk, args.out, args.tmp_dir,
                  [int(x) for x in args.answers.split(",") if x != ""],
                  [int(x) for x in args.steps.split(",") if x != ""], args.wrseq_n, args.op2, args.op2pre, args.waitkey, args.hguard, args.fcb2name, args.fcb2b36, args.op2dta)
    print(f"built {args.out} (read-only)")
    print(f"done = {addrs['done']:#06x}")
    print(f"op2_ret = {addrs['op2_ret']:#06x}   (right after record 2's BDOS call: capture --at it for F)")
    print(f"regs = {addrs['regs']:#06x} ({addrs['len']} B: 4 BDOS returns, 6 handler slots, the count)")
    print()
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {addrs['done']:#06x} --arm-check-val {addrs['sig']:#04x} --settle 90 "
          f"--machine both --mem {addrs['regs']:#06x}:{addrs['len']:#04x} --diska {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
