#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/copyspeed_probe.py > evidence/AE_copyspeed.out
"""COPY wall time, ours against the CF-3300: every FDC command logged with machine_info time (a write watchpoint on
the WD2793's command register, $7FB8 on both), and the statement's span from its first command to its last. The disk
is a fresh empty one with two files written into the image (B4K.DAT, 4103 B; B30K.DAT, 30000 B: two passes of the
free RAM); each COPY runs once, after a 3 s pause (a fresh mount), with its marker in VRAM at $3F00. The copies are
read back from the image and compared with their sources.
Clean-room: I/O register writes, the screen, VRAM and the disk image only; no ROM byte is read.
"""
import collections, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the times are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402
sys.path.insert(0, os.path.join(REPO, "evidence"))
import loadrun_probe as LR                          # noqa: E402

SRC = {"B4K     DAT": bytes((i * 5 + 3) & 0xFF for i in range(4103)),
       "B30K    DAT": bytes((i * 7 + i // 256) & 0xFF for i in range(30000))}
STMTS = [("COPY 4 KB", 'FOR T=0 TO 2500:NEXT:VPOKE&H3F00,1:COPY"B4K.DAT"TO"C4K.DAT":VPOKE&H3F00,0'),
         ("COPY 30 KB", 'FOR T=0 TO 2500:NEXT:VPOKE&H3F00,2:COPY"B30K.DAT"TO"C30K.DAT":VPOKE&H3F00,0'),
         (None, 'PRINT"[DONE]"')]
TIMED = [(1, "COPY 4 KB"), (2, "COPY 30 KB")]

for side, m in (("CF-3300", "National_CF-3300"),
                ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"))):
    log = probe_tmp.tmp(f"copyspeed_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"copyspeed_{m}.dsk")
    LR.write_files(dsk, SRC)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read VRAM 0x3F00]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%.4f} $p $::wp_last_value [machine_info time]]; flush $::__cf } }",
           "debug set_watchpoint write_mem 0x7FB8 {} { __fdc }")
    scr = omsx_repl.run_cases(m, [("direct", [s for _, s in STMTS])], batch=False, diska=dsk,
                              boot=14.0, reset=("", "SCREEN 0:WIDTH 40", "VPOKE &H3F00,0"), step=20.0,
                              prologue=pro)[0] or ""
    rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)]
    j = " | ".join(r.strip() for r in rows if r.strip())
    print(f"== {side}", flush=True)
    b = open(dsk, "rb").read()
    ents = [b[o:o + 32] for o in range(7 * 512, 14 * 512, 32)]
    print("   files: " + ", ".join(f"{e[:8].decode().strip()}.{e[8:11].decode().strip()} {int.from_bytes(e[28:32], 'little')}"
                                   for e in ents if e[0] not in (0, 0xE5)), flush=True)
    g = LR.geom(b)
    for src, dst in (("B4K     DAT", "C4K     DAT"), ("B30K    DAT", "C30K    DAT")):
        print(f"   {dst.split()[0]}: the source's bytes: {LR.read_file(b, g, dst) == SRC[src]}", flush=True)
    print("   screen: " + j[-560:], flush=True)
    by = collections.defaultdict(list)
    for x in (open(log).read().split() if os.path.exists(log) else []):
        p, b, t = x.split(":")
        by[int(p)].append((int(b, 16), float(t)))
    for i, name in TIMED:
        c = by[i]
        if c:
            reads = sum(1 for b, _ in c if (b & 0xE0) == 0x80)
            print(f"  {name:14s} {len(c):3d} commands ({reads} reads), {c[-1][1] - c[0][1]:.2f} s first to last",
                  flush=True)
            print("     " + " ".join(f"{b:02X}@{t - c[0][1]:.2f}" for b, t in c), flush=True)
        else:
            print(f"  {name:14s} no FDC command", flush=True)
