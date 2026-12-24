#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published cells hold DRAW's target and current point, and whether DRAW touches ENDPRG ($F40F-$F413): the values written
to GXPOS, GYPOS, GRPACX, GRPACY and ENDPRG while one DRAW runs, and what they hold after it.

CLEAN-ROOM: black box. BASIC lines are typed; read are published work-area cells and the values written to them, between two
POKEs of a marker. No ROM byte is read.

usage: drawcells_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, sys, tempfile
import runcells_probe as R
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250"]
CELLS = {"GXPOS": 0xFCB3, "GYPOS": 0xFCB5, "GRPACX": 0xFCB7, "GRPACY": 0xFCB9}
DRAWS = ["U10", "E5", "BM50,60", "BM+5,-7", "M20,30", "BR300", "R300", "BM-5,10", "NL20", "BU150D9", "S8R10", "A1U10", "C4BM300,250"]
GROUPS = {d: ["NEW", "10 SCREEN 2:PSET(100,100):POKE &HC000,160:DRAW\"" + d + "\":POKE &HC000,161", "20 SCREEN 0", "RUN"] for d in DRAWS}


def run(job):
    m, g = job; fd, f = tempfile.mkstemp(); os.close(fd); R.GROUPS[g] = GROUPS[g]
    r = R.run(job, pre=f'''set ::wf [open {{{f}}} w]; set ::on 0; proc w2 {{a}} {{ expr {{[peek $a]+256*[peek [expr {{$a+1}}]]}} }}
debug set_watchpoint write_mem 0xC000 {{[machine_info time]>24 && $::wp_last_value>=160 && $::wp_last_value<=161}} {{ set ::on [expr {{$::wp_last_value==160}}]
 if {{!$::on}} {{ puts $::wf "E [w2 0xFCB3] [w2 0xFCB5] [w2 0xFCB7] [w2 0xFCB9]"; flush $::wf }} }}
foreach {{a b}} {{0xFCB3 0xFCBA 0xF40F 0xF413}} {{ debug set_watchpoint write_mem [list $a $b] {{$::on}} {{ puts $::wf "W [format %04X $::wp_last_address] $::wp_last_value" }} }}''')
    names = {a + i: n for n, a in CELLS.items() for i in (0, 1)}; L, low = [], {}
    for l in open(f):
        a = l.split()
        if a[0] == "E": L.append("after: " + " ".join(f"{n}={v}" for n, v in zip(CELLS, (int(x) - (int(x) > 32767) * 65536 for x in a[1:])))); continue
        ad, v = int(a[1], 16), int(a[2]); n = names.get(ad, "ENDPRG+%d" % (ad - 0xF40F))
        if n.startswith("ENDPRG"): L.append(f"{n}={v}"); continue
        low.setdefault(n, {})[ad - CELLS[n]] = v
        if len(low[n]) == 2: x = low[n][0] | low[n][1] << 8; L.append(f"{n}={x - (x > 32767) * 65536}"); low[n] = {}
    os.remove(f); return [" ".join(L)] + [x for x in r if x.startswith("INCOMPLETE")]


def main():
    ms = sys.argv[1:] or REFS; jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(5) as p: got = dict(zip(jobs, p.map(run, jobs)))
    print("# command: python3 evidence/drawcells_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    print("# the current point is 100,100 before each DRAW; the writes in their order, then the cells after it")
    for g in GROUPS:
        print(f"\n=== DRAW \"{g}\"")
        if all(got[m, g] == got[ms[0], g] for m in ms): print(f"  ({', '.join(ms)} alike)"); print("\n".join("  " + l for l in got[ms[0], g])); continue
        for m in ms: print(f" {m}\n" + "\n".join("  " + l for l in got[m, g]))


if __name__ == "__main__": main()
