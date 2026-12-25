#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What the published CIRCLE cells hold at every point BASIC offers to SCALXY ($010E), and the point itself.

CLEAN-ROOM: black box: registers BC and DE and work-area RAM ($F931-$F948, published names) at a breakpoint on a published BIOS entry. No ROM byte is read.

usage: circcells_probe.py [MACHINE ...]
"""
import multiprocessing
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

CELLS = [("ASPECT", 0xF931), ("CENCNT", 0xF933), ("CLINEF", 0xF935), ("CNPNTS", 0xF936), ("CPLOTF", 0xF938), ("CPCNT", 0xF939), ("CPCNT8", 0xF93B), ("CRCSUM", 0xF93D),
         ("CSTCNT", 0xF93F), ("CSCLXY", 0xF941), ("CXOFF", 0xF945), ("CYOFF", 0xF947)]
BYTES = {"CLINEF", "CPLOTF", "CSCLXY"}
CASES = ["(100,90),10", "(100,90),40", "(100,90),10,5,1,3", "(100,90),10,5,3,1", "(100,90),10,5,-1,-3", "(100,90),10,5,1,1", "(100,90),10,5,-1,-1", "(100,90),10,5,0,6.28", "(100,90),10,5,.5", "(100,90),10,5,,2",
         "(100,90),10,5,,,.5", "(100,90),10,5,,,2", "(100,90),10,5,1,3,.5", "(100,90),0", "(100,90),1", "(100,90),10,5,-6.2831,-.01", "(100,90),10,5,-3,-3.1", "(100,90),300,5,1,3"]
MACHINES = [a for a in sys.argv[1:] if not a.startswith("-")] or ["Philips_VG_8020", "Philips_NMS_8250"]


def run(machine, i):
    log = probe_tmp.tmp(f"circcells-{machine}-{i}.log")
    open(log, "w").close()
    rd = " ".join((f"[debug read memory 0x{a:X}]" if n in BYTES else f"[expr {{[debug read memory 0x{a:X}]+256*[debug read memory 0x{a + 1:X}]}}]") for n, a in CELLS)
    pro = (f'set ::ds [open "{log}" a]; set ::on 0\n'
           'debug set_watchpoint write_mem 0xE000 {} { set v $::wp_last_value; if {$v==1} { set ::on 1 } elseif {$v==2} { set ::on 0; flush $::ds } }\n'
           'debug set_bp 0x010E {[pc_in_slot 0]} { if {$::on} { puts $::ds "[reg BC] [reg DE] ' + rd + '" } }\n')
    omsx_repl.run_cases(machine, [("stored", ["COLOR15,4,4:SCREEN2", f"POKE&HE000,1:CIRCLE{CASES[i]}:POKE&HE000,2", 'SCREEN0:PRINT"T=1"'])], batch=False, step=10.0, prologue=(pro,))
    return [tuple(map(int, x.split())) for x in open(log)]


if __name__ == "__main__":
    jobs = [(m, i) for m in MACHINES for i in range(len(CASES))]
    with multiprocessing.get_context("fork").Pool(5) as pool:
        R = dict(zip(jobs, pool.starmap(run, jobs, chunksize=1)))
    print("# command: python3 evidence/circcells_probe.py " + " ".join(MACHINES))
    print("# at each point: its x and y from the centre, then the cells that changed since the point before (all of them at the first)")
    s16 = lambda v: v - 65536 if v > 32767 else v
    for i, c in enumerate(CASES):
        print(f"\nCIRCLE{c}")
        for m in MACHINES:
            if m != MACHINES[0] and R[m, i] == R[MACHINES[0], i]:
                print(f"   {m}: the same, {len(R[m, i])} points")
                continue
            print(f"   {m}: {len(R[m, i])} points")
            old = [None] * len(CELLS)
            for p in R[m, i][:200]:
                print(f"      {s16(p[0]) - 100:5}{s16(p[1]) - 90:5}  " + " ".join(f"{n}={s16(v)}" for (n, _), v, o in zip(CELLS, p[2:], old) if v != o))
                old = p[2:]
