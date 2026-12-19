#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/loadspeed_probe.py > evidence/AE_loadspeed.out
"""LOAD / BLOAD wall time, ours against the CF-3300: every FDC command logged with machine_info time (a write
watchpoint on the WD2793's command register, $7FB8 on both), and the statement's span from its first command to
its last. Each machine first makes its own files on a fresh empty disk: B4K.BIN (BSAVE &HC000..&HCFFF), P.BAS (a
tokenised program of 45 lines, about 3.5 KB); then each statement runs once, after a 3 s pause (a fresh mount), with
its marker in $D000. The screen shows two loaded bytes of each BLOAD ([B 255 254], [V 184 254]: VRAM above the text screen) and LIST of the loaded program's end.
Clean-room: I/O register writes, the screen and work-area RAM only; no ROM byte is read.
"""
import collections, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the times are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

PROG = [f'{10 * i} PRINT "{chr(65 + i % 26) * 70}"' for i in range(1, 46)]
SETUP1 = ['FOR I=0 TO 4095 STEP 2:POKE &HC000+I,I AND 255:POKE &HC001+I,(I+1) AND 255:NEXT', 'BSAVE"B4K.BIN",&HC000,&HCFFF']
SETUP2 = PROG + ['SAVE"P.BAS"', 'NEW']
STMTS = [("BLOAD 4 KB", 'POKE&HC0FF,0:POKE&HCFFE,0:FOR T=0 TO 2500:NEXT:POKE&HD000,1:BLOAD"B4K.BIN":POKE&HD000,0'),
         (None, 'PRINT"[B";PEEK(&HC0FF);PEEK(&HCFFE);"]"'),
         ("BLOAD 4 KB ,S", 'FOR T=0 TO 2500:NEXT:POKE&HD000,2:BLOAD"B4K.BIN",S:POKE&HD000,0'
                           ':X=VPEEK(3000):Y=VPEEK(4094):SCREEN 0:PRINT"[V";X;Y;"]"'),
         ("LOAD 3.5 KB", 'FOR T=0 TO 2500:NEXT:POKE&HD000,3:LOAD"P.BAS"'),
         (None, 'POKE&HD000,0:LIST 440-450')]
TIMED = [(1, "BLOAD 4 KB"), (2, "BLOAD 4 KB ,S"), (3, "LOAD 3.5 KB")]
# (the VPEEKs share the BLOAD ,S line: the load overwrites the text screen, so a line typed after it is garbage)

for side, m in (("CF-3300", "National_CF-3300"),
                ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"))):
    log = probe_tmp.tmp(f"loadspeed_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"loadspeed_{m}.dsk")
    with open(os.path.join(REPO, "disk", "empty720.dsk"), "rb") as f, open(dsk, "wb") as g:
        g.write(f.read())
    omsx_repl.run_cases(m, [("direct", SETUP1)], batch=False, diska=dsk, boot=14.0, reset=("", "POKE &HD000,0"),
                        step=25.0)
    omsx_repl.run_cases(m, [("direct", SETUP2)], batch=False, diska=dsk, boot=14.0, reset=("", "NEW"), step=3.0)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%.4f} $p $::wp_last_value [machine_info time]]; flush $::__cf } }",
           "debug set_watchpoint write_mem 0x7FB8 {} { __fdc }")
    scr = omsx_repl.run_cases(m, [("direct", [s for _, s in STMTS])], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0"), step=8.0, prologue=pro)[0] or ""
    rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)]
    j = " | ".join(r.strip() for r in rows if r.strip())
    print(f"== {side}", flush=True)
    b = open(dsk, "rb").read()
    ents = [b[o:o + 32] for o in range(7 * 512, 14 * 512, 32)]
    print("   files: " + ", ".join(f"{e[:8].decode().strip()}.{e[8:11].decode().strip()} {int.from_bytes(e[28:32], 'little')}"
                                   for e in ents if e[0] not in (0, 0xE5)), flush=True)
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
        else:
            print(f"  {name:14s} no FDC command", flush=True)
