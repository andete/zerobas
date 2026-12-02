#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WPFILE (2026-12-02): the FDC commands each BDOS call of BDOSXW issues on the WRITE-PROTECTED disk, both
machines -- so the extra handler call of ours at FCLOSE can be named (data / FAT / directory sector).

A write watchpoint on the WD2793 command register ($7FB8, memory-mapped on both machines, as
scratchpad/fdcseq_probe.py) logs each command byte with the track ($7FB9), sector ($7FBA) and side latch ($7FBC)
registers and the program's own `curfn` cell (bdosxw.asm: the BDOS function a record is calling; read from the
.sym). Clean-room: I/O registers and our program's RAM; no ROM byte is read.
    python3 -u scratchpad/wpfile_fdc.py [STEPS] [--rw]     (default 1,0,1,1: FOPEN, WRBLK, FCLOSE; --rw: writable)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402

DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
RW = "--rw" in sys.argv                            # a WRITABLE image: the same calls with no error
args = [x for x in sys.argv[1:] if x != "--rw"]
steps = args[0] if args else "1,0,1,1"
td = tempfile.mkdtemp(prefix="wpfdc_")
img = os.path.join(td, "wp.dsk")
subprocess.run([sys.executable, os.path.join(REPO, "probes", "disk", "build_bdosxw_disk.py"), "--dos-disk", DOS,
                "--out", img, "--tmp-dir", td, "--steps", steps], check=True, capture_output=True)
sym = {}
for ln in open(os.path.join(td, "bdosxw.sym")):
    p = ln.split()
    if len(p) >= 3 and p[1] == "EQU":
        sym[p[0]] = int(p[2].rstrip("H"), 16)
NAMES = {0x0F: "FOPEN", 0x15: "WRSEQ", 0x26: "WRBLK", 0x10: "FCLOSE", 0: "boot"}


def kind(b):
    return ("READ" if (b & 0xE0) == 0x80 else "WRITE" if (b & 0xE0) == 0xA0 else
            "force-int" if (b & 0xF0) == 0xD0 else "seek" if (b >> 5) == 0 else "other")


for side, m in (("CF-3300", "National_CF-3300"), ("ours", "National_CF-3300_ZEROBASDISK")):
    log = os.path.join(td, f"{side}.log")
    sf = os.path.join(td, f"{side}.tcl")
    open(sf, "w").write("\n".join([
        "set throttle off", f"set __cf [open {{{log}}} w]",
        "proc __fdc {} { puts $::__cf [format {%02X:%d:%d:%02X:%02X} $::wp_last_value "
        "[debug read memory 0x7FB9] [debug read memory 0x7FBA] [debug read memory 0x7FBC] "
        f"[debug read memory {sym['curfn']:#06x}]]; flush $::__cf }}",
        "debug set_watchpoint write_mem 0x7FB8 {} { __fdc }",
        "after time 40 { close $::__cf; exit }"]) + "\n")
    dsk = os.path.join(td, f"{side}.dsk")
    shutil.copy2(img, dsk)                          # keeps the read-only mode: a protected mount
    if RW:
        os.chmod(dsk, 0o644)
    subprocess.run(omsx_preflight.guarded([shutil.which("openmsx") or "openmsx", "-machine", m, "-diska", dsk,
                                           "-command", "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=400)
    print(f"== {side} ({m}), steps {steps}{' WRITABLE' if RW else ' write-protected'}")
    rows = [ln.split(":") for ln in open(log).read().split()] if os.path.exists(log) else []
    cur = None
    for cmd, trk, sec, latch, fn in rows:
        f = int(fn, 16)
        if f not in (0x0F, 0x15, 0x26, 0x10):
            continue                                # the boot's and COMMAND.COM's own commands
        k = kind(int(cmd, 16))
        if k in ("WRITE", "READ"):
            print(f"   {NAMES[f]:6s} {k:5s} track {trk:>2} sector {sec} side-latch {latch}")
    if not rows:
        print("   NO LOG")
    sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
    from disk_probe_filewrite import read_fat_file  # noqa: E402
    d = read_fat_file(open(dsk, "rb").read(), "WPFILE", "DAT")
    wr = bytes((i * 3 + 1) & 0xFF for i in range(512))           # bdosxw's wrpat
    print(f"   the image after: WPFILE.DAT {len(d) if d else None} B, its first sector "
          + ("= WRBLK's data" if d and d[:512] == wr else "= its OLD data" if d and d[:512] == bytes((i * 7 + 5) & 0xFF for i in range(512)) else "= neither"))
