#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WPFILE (2026-12-02): WHICH call makes which failing write on a write-protected disk -- BDOSXW with records
dropped (build_bdosxw_disk.py --steps), both machines. Prints, per variant, each side's handler calls as the BDOS
function in progress (slot +7) and the BDOS returns' A. Black box: our program, its own capture block.
    python3 -u scratchpad/wpfile_steps.py [STEPS[:N] ...]  (default 1,1,0,1 1,0,1,1 1,0,0,1 1,1,1,1; N WRSEQs; OP2 = FN[:DE[:HL]], see --op2)
"""
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
NAMES = {0x0F: "FOPEN", 0x15: "WRSEQ", 0x26: "WRBLK", 0x10: "FCLOSE", 0x14: "RDSEQ", 0x11: "SFIRST",
         0x2F: "RDABS", 0x21: "RDRND", 0x27: "RDBLK", 0x0D: "DSKRST", 0x1A: "SETDTA", 0x0E: "SELDSK"}


def calls(head: bytes) -> str:
    recs = [head[i * 8:(i + 1) * 8] for i in range(4)]
    rets = " ".join(f"{NAMES.get(r[0], '-')}:A={r[1]:02X}" for r in recs if r[0])
    slots = [head[32 + i * 8:32 + (i + 1) * 8] for i in range(6)]
    hc = [NAMES.get(s[7], f"?{s[7]:02X}") for s in slots if any(s)]
    return f"handler {len(hc)}: {', '.join(hc) or '-'}   returns {rets}"


for arg in sys.argv[1:] or ["1,1,0,1", "1,0,1,1", "1,0,0,1", "1,1,1,1"]:
    steps, _, rest = arg.partition(":")            # STEPS[:N[:OP2]] -- N WRSEQs in record 1, record 2 = OP2
    n, _, op2 = rest.partition(":")
    pre = op2.startswith("pre+")                   # OP2 = pre+FN:... -> FOPEN COMMAND.COM first (--op2pre 1)
    op2 = op2[4:] if pre else op2
    out = f"/tmp/zerobas_wpfile_{steps.replace(',', '')}_{n or 1}_{'pre' if pre else ''}{op2.replace(':', '_') or 'wrblk'}.dsk"
    b = subprocess.run([sys.executable, os.path.join(REPO, "probes", "disk", "build_bdosxw_disk.py"),
                        "--dos-disk", DOS, "--out", out, "--steps", steps, "--wrseq-n", n or "1"] + (["--op2", op2] if op2 else []) + (["--op2pre", "1"] if pre else []),
                       capture_output=True, text=True, check=True)
    cmd = re.search(r"python3 (probes/disk/disk_probe_diff\.py capture .*)$", b.stdout, re.M).group(1).split()
    r = subprocess.run([sys.executable, "-u"] + cmd, cwd=REPO, capture_output=True, text=True, timeout=900)
    heads = dict(re.findall(r"head (stock|ours)\s*:\s*([0-9A-F ]+)", r.stdout))
    print(f"== steps {steps}, {n or 1} WRSEQ(s), record 2 {op2 or 'WRBLK'}")
    for side in ("stock", "ours"):
        h = bytes.fromhex(heads.get(side, "").replace(" ", ""))
        print(f"   {side:5s} " + (calls(h) if len(h) >= 64 else "NO READING"))
