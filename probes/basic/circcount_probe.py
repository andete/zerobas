#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How CIRCLE turns its angles into point counts: CSTCNT, CENCNT, CLINEF, CPLOTF, CNPNTS and ASPECT at the first point, for angles near a boundary.

CLEAN-ROOM: black box: work-area RAM (published names) at a breakpoint on the published SCALXY ($010E). No ROM byte is read.

usage: circcount_probe.py [MACHINE ...]
       circcount_probe.py --check MACHINE     against the VG-8020's lines of circcount_probe.out; exit 1 on a difference
"""
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CELLS = [("CNPNTS", 0xF936, 2), ("CSTCNT", 0xF93F, 2), ("CENCNT", 0xF933, 2), ("CLINEF", 0xF935, 1), ("CPLOTF", 0xF938, 1), ("ASPECT", 0xF931, 2), ("CSCLXY", 0xF941, 1)]
ANGLES = ["1.570796", "1.5707963267949", "1.5708", "1.57079", "3.14159", "3.141592", "3.141593", "3.1415926535898", "4.712389", "4.71239", "4.71238", "6.28318", "6.283185", "6.2831853071796",
          ".785398", ".7853981633974", ".7854", ".1", ".01", ".001", "1E-10", "0", "2.356194", "5.497787", "1.0471976", "2.0943951"]
RADII = [1, 10, 40, 57, 99, 100, 191, 255, 1000]
CASES = [f",{a},6" for a in ANGLES] + [f",0,{a}" for a in ANGLES] + [f",-{a},-{b}" for a, b in (("1", "3"), ("3", "1"), ("1", "1"), ("1E-10", "1"), ("3.14159", "6.28318"), ("2", "0.0001"))] \
    + [",-1,3", ",1,-3", ",3,-1", ",-3,1", ",-1", ",,-1", ",3", ",3,3", ",0,0", ",-0,1"] \
    + [f",,,{a}" for a in ("1", ".5", "2", ".1", "10", ".99", ".999", ".998", "1.001", "1.01", "3", ".0001", "1000", ".3", ".7", "1.4", "0")]
JOBS = [(40, CASES)] + [(r, [",1,3", ",3.14159,4.71239", ",.785398,2.356194"]) for r in RADII] \
    + [(40, [",3.73064,3.75869", ",3.78674"]), (100, [",3.71381,3.72503"]), (1000, [",1.01313,1.02535", ",1.06312"]), (5000, [",1.00291,1.00802", ",1.01313"])] \
    + [(r, [",1,3"]) for r in (1393, 2786, 4756, 2209, 3025, 5234, 32767)]


def run(machine, k):
    r, cases = JOBS[k]
    log = probe_tmp.tmp(f"circcount-{machine}-{k}.log")
    open(log, "w").close()
    rd = " ".join(f"[debug read memory 0x{a:X}]" if n == 1 else f"[expr {{[debug read memory 0x{a:X}]+256*[debug read memory 0x{a + 1:X}]}}]" for _, a, n in CELLS)
    pro = (f'set ::ds [open "{log}" a]; fconfigure $::ds -buffering line; set ::on 0\n'
           'debug set_watchpoint write_mem 0xE000 {} { set v $::wp_last_value; if {$v>=1 && $v<200} { set ::on $v } }\n'
           'debug set_bp 0x010E {[pc_in_slot 0]} { if {$::on} { puts $::ds "$::on ' + rd + '"; set ::on 0 } }\n')
    progs = [("stored", ["COLOR15,4,4:SCREEN2"] + [f"POKE&HE000,{j + 1}:CIRCLE(100,90),{r},5{cases[j]}" for j in range(i, min(i + 8, len(cases)))] + ['SCREEN0:PRINT"T=1"']) for i in range(0, len(cases), 8)]
    omsx_repl.run_cases(machine, progs, batch=False, step=12.0, prologue=(pro,))
    got = {int(x.split()[0]): x.split()[1:] for x in open(log)}
    return [" ".join(f"{n}={int(v) - 65536 if int(v) > 32767 else v}" for (n, _, _), v in zip(CELLS, got[j + 1])) if j + 1 in got else "no point" for j in range(len(cases))]


if __name__ == "__main__":
    check = sys.argv[1:2] == ["--check"]
    machines = sys.argv[1 + check:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    jobs = [(m, k) for m in machines for k in range(len(JOBS))]
    with multiprocessing.get_context("fork").Pool(5) as pool:
        R = dict(zip(jobs, pool.starmap(run, jobs, chunksize=1)))
    rows = [(f"CIRCLE(100,90),{r},5{c}", [R[m, k][j] for m in machines]) for k, (r, cs) in enumerate(JOBS) for j, c in enumerate(cs)]
    if check:
        want = dict(x.rstrip("\n").split("\t") for x in open(os.path.join(HERE, "..", "..", "evidence", "circcount_probe.out")) if "\t" in x and x[0] == "C")
        bad = [(c, want.get(c), got[0]) for c, got in rows if want.get(c) != got[0]]
        for c, w, g in bad:
            print(f"DIFFERS: {c}\n  VG-8020 {w}\n  {machines[0]} {g}")
        print(f"RESULT: {len(rows)} circles on {machines[0]}, {len(bad)} differ from the VG-8020")
        sys.exit(bool(bad))
    print("# command: python3 probes/basic/circcount_probe.py")
    print("# the first machine's cells; a machine that differs has a line of its own below")
    for c, got in rows:
        print(f"{c}\t{got[0]}")
        for m, g in list(zip(machines, got))[1:]:
            if g != got[0]:
                print(f"   {m}: {g}")
