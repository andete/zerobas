#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published BIOS calls PUT SPRITE, SPRITE$, VDP(n)=, BASE(n)= and SCREEN's sprite size make, in order, with the registers each is given.

CLEAN-ROOM: black box: breakpoints on published main-ROM entries ($0041-$008A) only, and the registers there. A BASIC program writes $E000 before
and after the statement; a watchpoint starts and stops the log. No ROM byte is read.

usage: spritecalls_probe.py [MACHINE ...]
"""
import multiprocessing
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CALLS = {0x41: ("DISSCR", ""), 0x44: ("ENASCR", ""), 0x47: ("WRTVDP", "B C"), 0x4A: ("RDVRM", "HL"), 0x4D: ("WRTVRM", "HL A"), 0x50: ("SETRD", "HL"), 0x53: ("SETWRT", "HL"),
         0x56: ("FILVRM", "HL BC A"), 0x59: ("LDIRMV", "HL DE BC"), 0x5C: ("LDIRVM", "HL DE BC"), 0x5F: ("CHGMOD", "A"), 0x62: ("CHGCLR", ""), 0x69: ("CLRSPR", ""),
         0x6C: ("INITXT", ""), 0x6F: ("INIT32", ""), 0x72: ("INIGRP", ""), 0x75: ("INIMLT", ""), 0x78: ("SETTXT", ""), 0x7B: ("SETT32", ""), 0x7E: ("SETGRP", ""), 0x81: ("SETMLT", ""),
         0x84: ("CALPAT", "A"), 0x87: ("CALATR", "A"), 0x8A: ("GSPSIZ", ""), 0x13E: ("RDVDP", "")}
P = "PUT SPRITE "
SPR = [("all", P + "3,(100,50),7,5"), ("point only", P + "3,(100,50)"), ("point, pattern", P + "3,(100,50),,5"), ("colour only", P + "3,,7"), ("pattern only", P + "3,,,5"), ("colour, pattern", P + "3,,7,5"),
       ("left of the screen", P + "3,(-5,50),7,5"), ("Y 208", P + "3,(9,208),7,5"), ("Y -20", P + "3,(9,-20),7,5"), ("X 300", P + "3,(300,300),7,5"), ("STEP", P + "3,STEP(4,4),7,5"),
       ("plane 32", P + "32,(9,9),7,5"), ("colour 16", P + "3,(9,9),16,5"), ("pattern 256", P + "3,(9,9),7,256"), ("point, then nothing", P + "3,(9,9),"), ("SPRITE$=", 'SPRITE$(2)="abc"'), ("=SPRITE$", "A$=SPRITE$(2)")]
REG = [("VDP(1)=", "VDP(1)=&HE0"), ("VDP(7)=", "VDP(7)=&H12"), ("VDP(8)=", "VDP(8)=1"), ("=VDP(1)", "A=VDP(1)"), ("=VDP(8)", "A=VDP(8)"), ("=BASE(5)", "A=BASE(5)")]
REG += [(f"BASE({n})=", f"BASE({n})=BASE({n})") for n in (0, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17)]
SIZE = [(f"SCREEN,{n}", f"SCREEN,{n}") for n in (0, 1, 2, 3)] + [("SCREEN1,2", "SCREEN1,2"), ("SCREEN2,2", "SCREEN2,2"), ("SCREEN2", "SCREEN2"), ("SCREEN0", "SCREEN0")]
CASES = [(1, *c) for c in SPR + REG + SIZE] + [(2, *c) for c in SPR[:4] + SPR[15:] + REG] + [(3, *c) for c in SPR[:1] + REG[6:]] + [(0, *c) for c in REG] \
    + [(f"{m},{s}", *c) for m, s in ((1, 2), (2, 3)) for c in (SPR[0], ("pattern 63", P + "3,(9,9),7,63"), ("pattern 64", P + "3,(9,9),7,64"), SPR[15], SPR[16])]
MACHINES = [a for a in sys.argv[1:] if not a.startswith("-")] or ["Philips_VG_8020", "Philips_NMS_8250"]
PARTS = 4


def run(machine, part):
    log = probe_tmp.tmp(f"spritecalls-{machine}-{part}.log")
    open(log, "w").close()
    mine = list(range(part, len(CASES), PARTS))
    pro = f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line; set ::on 0\n'
    pro += ('debug set_watchpoint write_mem 0xE000 {} { set v $::wp_last_value; if {$v>=1 && $v<=%d} { set ::on [expr {$v&1}]; puts $::ds "@ $v [machine_info time]" } }\n' % (2 * len(CASES)))
    for a, (n, regs) in CALLS.items():
        pro += 'debug set_bp 0x%04X {[pc_in_slot 0]} { if {$::on} { puts $::ds "%s%s" } }\n' % (a, n, "".join(f" {r}=[format %X [reg {r}]]" for r in regs.split()))
    progs = [("stored", [f"COLOR15,4,4:SCREEN{CASES[i][0]}:PSET(50,60)" if str(CASES[i][0])[0] in "23" else f"COLOR15,4,4:SCREEN{CASES[i][0]}",
                         f"ON ERROR GOTO30:POKE&HE000,{2 * i + 1}:{CASES[i][2]}", f"POKE&HE000,{2 * i + 2}:E=ERR:SCREEN0:PRINT\"E=\";E:END"]) for i in mine]
    omsx_repl.run_cases(machine, progs, batch=False, step=12.0, prologue=(pro,))
    got, cur = {}, None
    for x in open(log):
        f = x.split()
        if f[0] == "@":
            v, t = int(f[1]), float(f[2])
            if v & 1:
                cur = got.setdefault(v // 2, [[], t, None])
            elif v // 2 - 1 in got and got[v // 2 - 1][2] is None:
                got[v // 2 - 1][2] = t
        elif cur:
            cur[0].append(x.strip())
    return got


if __name__ == "__main__":
    print("# command: python3 evidence/spritecalls_probe.py " + " ".join(sys.argv[1:]))
    print("# ms of emulated time for the statement, and the published calls it made, in order")
    jobs = [(m, p) for m in MACHINES for p in range(PARTS)]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        got = pool.starmap(run, jobs, chunksize=1)
    R = {m: {} for m in MACHINES}
    for (m, _p), g in zip(jobs, got):
        R[m].update(g)
    for i, (mode, name, _s) in enumerate(CASES):
        print(f"\nSCREEN {mode}: {name}")
        for m in MACHINES:
            c = R[m].get(i)
            print(f"   {m:18} " + (f"{(c[2] - c[1]) * 1000:7.2f} ms  {', '.join(c[0]) or 'none'}" if c and c[2] else "no answer"))
