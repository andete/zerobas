#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How much free memory PAINT needs before it gives Out of memory.

CLEAN-ROOM: black box: a BASIC program lowers the memory's end with CLEAR, prints FRE(0), and paints a comb: 6 bytes on the stack for each of
its teeth.

usage: paintmem_probe.py [--check] [MACHINE ...]     --check: against the VG-8020's numbers in the .out file
"""
import multiprocessing
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import omsx_repl                                         # noqa: E402

STEPS = 40
TEETH = (20, 90)


def run(machine, teeth):
    p = [f"CLEAR200,&H{0x84C0 + 6 * teeth:X}+PEEK(&HE003)*8:SCREEN2:LINE(8,5)-({12 + 2 * teeth},14),5,B:FORI=0TO{teeth - 1}:LINE(10+I*2,11)-(10+I*2,14),5:NEXT:DEFINTI:E=0:A=&HE100+4*PEEK(&HE003):ONERRORGOTO70",
         "F=FRE(0):POKEA,FAND255:POKEA+1,F\\256", "PAINT(9,8),5", "POKEA+2,E:N=PEEK(&HE003)+1:POKE&HE003,N", f"IFN<{STEPS}THENRUNELSESCREEN0:WIDTH37:POKE&HE004,0:CLEAR200,&HDFFF:FORI=0TO{STEPS - 1}:A=&HE100+4*I:PRINTPEEK(A)+256*PEEK(A+1);PEEK(A+2);\";\";:NEXT:PRINT\"END\":END",
         "E=ERR:RESUMENEXT"]
    out = omsx_repl.run_cases(machine, [("stored", ["IFPEEK(&HE004)<>77THENPOKE&HE003,0:POKE&HE004,77"] + p)], batch=False, step=700.0)
    return str(out)


def limits(ms):
    jobs = [(m, t) for m in ms for t in TEETH]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        G = dict(zip(jobs, pool.starmap(run, jobs, chunksize=1)))
    R = {}
    for k, g in G.items():
        r = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s+(\d+)\s*;", re.sub(r"\\n|\n", " ", g))]
        bad, ok = [f for f, e in r if e], [f for f, e in r if not e]
        R[k] = f"{k[1]} teeth: errors {sorted({e for _, e in r if e})} up to FRE {max(bad) if bad else None}, painted from FRE {min(ok) if ok else None}"
    return R


if __name__ == "__main__":
    check = sys.argv[1:2] == ["--check"]
    ms = sys.argv[1 + check:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    R = limits(ms)
    if check:
        want = {x.partition(": ")[2].strip() for x in open(os.path.join(HERE, "..", "..", "evidence", "paintmem_probe.out")) if x.startswith("Philips_VG_8020")}
        bad = [f"{m}: {x}" for (m, _), x in R.items() if x not in want]
        print("\n".join("DIFF " + x for x in bad) + f"\nRESULT: {len(R)} limits, {len(bad)} differ")
        sys.exit(bool(bad))
    print("# command: python3 probes/basic/paintmem_probe.py")
    for (m, _), x in R.items():
        print(f"{m}: {x}")
