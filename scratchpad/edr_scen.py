#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-EMPTYDRV (2026-12-02): which BDOS calls on an EMPTIED drive does Ignore end, and which re-ask forever?

BDOSXW (build_bdosxw_disk.py) with record 0 = FOPEN WPFILE.DAT (disk in), `--waitkey 1` (CONIN before record 2), the
drive emptied at 25 s (disk_probe_diff --swap-image eject), a key at 27 s, record 2 = the call under test; the
program's DISKVE handler answers Ignore, Abort only from call 200 (--hguard 200). Per side, one run each:
    RETURNED n   the call came back: n handler calls (hcount), record 2's A
    RE-ASKS      the program never reached `done` within the settle (the handler kept being entered)
    python3 -u scratchpad/edr_scen.py [MACHINE ...]      (default stock ours)
"""
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
SCEN = (("SFIRST COMMAND.COM (directory)", "0x11:fcb2"), ("FOPEN COMMAND.COM (directory)", "0x0F:fcb2"),
        ("RDSEQ WPFILE.DAT (data, opened before)", "0x14:fcb"), ("RDABS sector 20 (a FAT / directory sector)", "0x2F:20:0x0100"),
        ("RDABS sector 700 (data area)", "0x2F:700:0x0100"))
sides = sys.argv[1:] or ["stock", "ours"]
for title, op2 in SCEN:
    out = f"/tmp/zerobas_edr_{op2.replace(':', '_')}.dsk"
    b = subprocess.run([sys.executable, os.path.join(REPO, "probes", "disk", "build_bdosxw_disk.py"), "--dos-disk", DOS,
                        "--out", out, "--steps", "1,0,1,0", "--op2", op2, "--waitkey", "1", "--hguard", "200"],
                       capture_output=True, text=True, check=True)
    at = re.search(r"--at (0x[0-9a-f]+)", b.stdout).group(1)
    mem = re.search(r"--mem (0x[0-9a-f]+:0x[0-9a-f]+)", b.stdout).group(1)
    print(f"== {title}")
    for side in sides:
        r = subprocess.run([sys.executable, "-u", "probes/disk/disk_probe_diff.py", "capture", "--at", at,
                            "--arm-check-val", "0xf3", "--settle", "60", "--machine", side, "--mem", mem,
                            "--diska", out, "--swap-image", "eject", "--swap-at", "25", "--keys", "x",
                            "--keys-at", "27"], cwd=REPO, capture_output=True, text=True, timeout=900)
        m = re.search(r"memory 0x[0-9a-fA-F]+\+\d+:\s*([0-9A-F ]+)", r.stdout)
        if not m:
            print(f"   {side:5s} RE-ASKS (no `done` within the settle)")
            continue
        d = bytes.fromhex(m.group(1).replace(" ", ""))
        rec2a, hcount = d[2 * 8 + 1], d[4 * 8 + 6 * 8]     # regs = 4 records x 8, hrec = 6 slots x 8, then hcount
        print(f"   {side:5s} RETURNED  {hcount} handler call(s), record 2's A = ${rec2a:02X}")
