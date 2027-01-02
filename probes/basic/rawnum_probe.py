#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A number that the evaluator meets as plain text, here in the subscript of a DRAW string: DRAW"R=A(<number>);".

    python3 probes/basic/rawnum_probe.py                    the references
    python3 probes/basic/rawnum_probe.py --check MACHINE     one of ours against the recorded answers

CLEAN-ROOM: our own program, its error number and the published cell GRPACX. Nothing of a ROM is read."""
import multiprocessing, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"
import omsx_repl  # noqa: E402

N = ["1.6","1E1","1D1","1.4","0.6",".6","1 .6","&HA","&B11","1%","1!","1#","2.5E0","12E-1","1+1","1E","1.","15","16","32768","65537","1.6.2","1E+1","-1","2 ","A(1)","A(1.6)","1,1"]


def one(m,k):
    P=[("stored",["DIM A(15):FORI=0TO15:A(I)=I+20:NEXT:A(1)=2:ONERRORGOTO50","SCREEN2:PSET(100,90)",f'DRAW"R=A({n});"',"GOTO50","E=ERR:X=PEEK(&HFCB7):SCREEN0:WIDTH37:PRINT\"Q=\";E;X"]) for n in N[k::3]]
    return [(k+3*i,re.sub(r"\s+"," ",x.split("Q=")[-1])[:9].replace("Ok", "").replace("No", "").replace("ZB", "").strip()) for i,x in enumerate(omsx_repl.run_cases(m,P,batch=False,step=5.0))]


def answers(ms):
    J = [(m, k) for m in ms for k in range(3)]
    with multiprocessing.get_context("fork").Pool(3) as p:
        R = p.starmap(one, J)
    return {(m, i): x for (m, _), r in zip(J, R) for i, x in r}


def main():
    out = os.path.join(HERE, "..", "..", "evidence", "rawnum_probe.out")
    check = sys.argv[1:2] == ["--check"]
    ms = sys.argv[1 + check:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    D = answers(ms)
    if check:
        want = dict(x.rstrip("\n").split("\t")[:2] for x in open(out) if "\t" in x)
        bad = [(n, want[repr(n)], D.get((ms[0], i))) for i, n in enumerate(N) if want[repr(n)] != D.get((ms[0], i))]
        for b in bad:
            print("DIFFERS", *b)
        print(f"RESULT: {len(N)} numbers on {ms[0]}, {len(bad)} differ from the references")
        return bool(bad)
    print("# command: python3 probes/basic/rawnum_probe.py")
    print("# the text; the error and GRPACX after, 100 is the start; a machine that differs from the first has a line of its own")
    for i, n in enumerate(N):
        g = [D.get((m, i), "no answer") for m in ms]
        print(f"{n!r}\t{g[0]}")
        for m, x in list(zip(ms, g))[1:]:
            if x != g[0]:
                print(f"   {m}: {x}")


if __name__ == "__main__":
    sys.exit(main())
