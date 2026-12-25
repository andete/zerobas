#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long each of the BIOS's published pixel calls takes, in microseconds a call, in SCREEN 2 and 3.

CLEAN-ROOM: black box: our own small program at $D000 calls the published entry 200 times (NSETCX with a long row 10 times) from a set cursor and writes $E000 before and after; a
watchpoint notes the emulated time. The loop's own time is measured with a call to a `ret` and taken off.

usage: pixcalltime_probe.py [MACHINE ...]
"""
import multiprocessing
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

RET = 0xD0F0
# name, the entry, HL, the move that brings the cursor back after each call (0: none)
CASES = [("the loop alone", RET, 0, 0), ("SCALXY", 0x10E, 0, 0), ("MAPXYC", 0x111, 0, 0), ("FETCHC", 0x114, 0, 0), ("SETATR", 0x11A, 0, 0), ("READC", 0x11D, 0, 0),
         ("SETC", 0x120, 0, 0), ("RIGHTC and LEFTC", 0xFC, 0, 0xFF), ("DOWNC and UPC", 0x108, 0, 0x102), ("TDOWNC and TUPC", 0x10B, 0, 0x105),
         ("NSETCX 1", 0x123, 1, 0), ("NSETCX 8", 0x123, 8, 0), ("NSETCX 100", 0x123, 100, 0), ("NSETCX 40 (SCREEN 3: blocks)", 0x123, 40, 0)]
N = lambda k: 10 if CASES[k][2] >= 40 else 200
MACHINES = [a for a in sys.argv[1:] if not a.startswith("-")] or ["Philips_VG_8020", "Philips_NMS_8250"]


def code(entry, hl, back, k):
    lo = lambda w: [w & 255, w >> 8]
    b = [0x01, 50, 0, 0x11, 60, 0, 0xCD, 0x11, 0x01, 0x3E, 5, 0xCD, 0x1A, 0x01]                       # BC = 50, DE = 60: MAPXYC; A = 5: SETATR
    b += [0x3E, 2 * k + 1, 0x32, 0x00, 0xE0, 0x06, N(k)]
    top = len(b)
    b += [0xC5, 0x01, 50, 0, 0x11, 60, 0, 0x21] + lo(hl) + [0x3E, 5, 0xCD] + lo(entry) + ([0xCD] + lo(back) if back else []) + [0xC1]
    b += [0x10, (top - len(b) - 2) & 255, 0x3E, 2 * k + 2, 0x32, 0x00, 0xE0, 0xC9]
    return b


def run(machine, mode):
    log = probe_tmp.tmp(f"pixcalltime-{machine}-{mode}.log")
    open(log, "w").close()
    pro = (f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {} { puts $::ds "$::wp_last_value [machine_info time]" }\n')
    progs = []
    for k, (_, e, hl, back) in enumerate(CASES):
        c = code(e, hl, back, k)
        progs.append(("stored", ["CLEAR200,&HCFFF:DEFUSR=&HD000:POKE&HD0F0,201", "A=&HD000", f"READB:IFB<0THEN50", "POKEA,B:A=A+1:GOTO30", f"COLOR15,4,4:SCREEN{mode}:A=USR(0):SCREEN0:PRINT\"T=1\":END"]
                      + ["DATA" + ",".join(map(str, c[i:i + 24])) for i in range(0, len(c), 24)] + ["DATA-1"]))
    omsx_repl.run_cases(machine, progs, batch=False, step=8.0, prologue=(pro,))
    at = {int(a): float(b) for a, b in (x.split() for x in open(log)) if 1 <= int(a) <= 2 * len(CASES)}
    t = [(at[2 * k + 2] - at[2 * k + 1]) / N(k) * 1e6 if 2 * k + 2 in at and 2 * k + 1 in at else None for k in range(len(CASES))]
    return [x if i == 0 or x is None or t[0] is None else x - t[0] for i, x in enumerate(t)]


if __name__ == "__main__":
    jobs = [(m, mode) for m in MACHINES for mode in (2, 3)]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        R = dict(zip(jobs, pool.starmap(run, jobs, chunksize=1)))
    print("# command: python3 evidence/pixcalltime_probe.py " + " ".join(MACHINES))
    print(f"{'microseconds a call':32}" + "".join(f"{m[:18] + ' S' + str(mode):>24}" for m, mode in jobs))
    for i, c in enumerate(CASES):
        print(f"{c[0]:32}" + "".join(f"{'no answer' if R[j][i] is None else format(R[j][i], '.1f'):>24}" for j in jobs))
