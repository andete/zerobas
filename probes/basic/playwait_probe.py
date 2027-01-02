#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PLAY with more in its strings than the queues hold: what is kept of a string that waits, and what an error leaves.

    python3 probes/basic/playwait_probe.py                   the references
    python3 probes/basic/playwait_probe.py --check MACHINE    one of ours against the recorded answers

CLEAN-ROOM: our own programs; the error number and the published cells PRSCNT, QUETAB (where each voice queue is written next) and
the bytes that PLAY put in VOICAQ. Nothing of a ROM is read."""
import multiprocessing, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"
import omsx_repl  # noqa: E402

X = 'DIMN$(9):N$(0)=STRING$(30,"E"):FORI=1TO9:N$(I)="XN$("+MID$(STR$(I-1),2)+");E":NEXT'


def ab(n, b=""):
    return f'A$=STRING$({n},"E"):B$="{b}"+"":E$=""'


# (what stands before, the PLAY)
T = [(X, c) for c in ('PLAY"CQ"', 'PLAY"C","CDQ"', 'PLAY"C","D","EQ"', 'PLAY"XN$(1);"', 'PLAY"XN$(2);"', 'PLAY"XN$(3);"', 'PLAY"XN$(4);"', 'PLAY"C","XN$(3);"', 'PLAY"C","XN$(3);","D"', 'PLAY"C","D","XN$(3);"', 'PLAY"XN$(3);","CQ"', 'PLAY"XN$(3);","C","DE"')]
T += [(ab(n), c) for n, c in ((31, 'PLAY"T255L64XA$;"'), (31, "PLAY A$"), (26, 'PLAY"XA$;DEF"'), (24, 'PLAY"XA$;DEF"'), (23, 'PLAY"XA$;DEF"'), (23, 'PLAY"XA$;N30DEF"'), (24, "PLAY A$"), (26, 'PLAY"C","XA$;DEF"'), (24, 'PLAY A$+"XE$;D"'), (23, 'PLAY A$+"XE$;D"'), (24, 'PLAY A$+" "'), (24, 'PLAY A$+"V9"'))]
T += [(ab(n, b), 'PLAY"XB$;F"') for n, b in ((26, "XA$;D"), (10, "XA$;" + "C" * 20 + "D"), (10, "C" * 20 + "XA$;D"), (24, "XA$;"), (23, "XA$;"))]


def one(m, k):
    P = [("stored", ["CLEAR900,&HDFFF", t, "POKE&HFB35,0:FORJ=0TO2:POKE&HF959+J*6,0:NEXT:ONERRORGOTO50", c,
                     "E=ERR:DIMZ(12):Z(0)=PEEK(&HFB35):FORI=0TO2:Z(I+1)=PEEK(&HF959+I*6):NEXT:FORI=4TO12:Z(I)=PEEK(&HF975+((Z(1)+3-I)AND127)):NEXT",
                     'SCREEN0:WIDTH37:PRINT"Q=";E;:FORI=0TO12:PRINTZ(I);:NEXT:PRINT"=Q"']) for t, c in T[k::4]]
    got = omsx_repl.run_cases(m, P, batch=False, step=8.0)
    return [(k + 4 * i, " ".join(x.split("Q=")[-1].split("=Q")[0].split()) if "=Q" in x.split("Q=")[-1] else "no answer") for i, x in enumerate(got)]


def answers(ms):
    J = [(m, k) for m in ms for k in range(4)]
    with multiprocessing.get_context("fork").Pool(4) as p:
        R = p.starmap(one, J, chunksize=1)
    return {(m, i): x for (m, _), r in zip(J, R) for i, x in r}


def name(i):
    t, c = T[i]
    n = re.match(r'A\$=STRING\$\((\d+),"E"\):B\$="([^"]*)"', t)
    return c + (f"   A$ = {n[1]} x E" + (f", B$ = {n[2]}" if n[2] else "") if n else "")


def main():
    out = os.path.join(HERE, "..", "..", "evidence", "playwait_probe.out")
    check = sys.argv[1:2] == ["--check"]
    ms = sys.argv[1 + check:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    D = answers(ms)
    if check:
        want = dict(x.rstrip("\n").split("\t") for x in open(out) if "\t" in x)
        bad = [i for i in range(len(T)) if want.get(name(i)) != D[ms[0], i]]
        for i in bad:
            print(f"DIFFERS {name(i)}\n   {want.get(name(i))}\n   {D[ms[0], i]}")
        print(f"RESULT: {len(T)} PLAYs on {ms[0]}, {len(bad)} differ from the references")
        return bool(bad) or len(want) != len(T)
    print("# command: python3 probes/basic/playwait_probe.py")
    print("# N$(0) = 30 x E, N$(n) = XN$(n-1);E. The error; PRSCNT; where the queues of the voices A, B and C are written next; the last bytes of A's, newest first")
    for i in range(len(T)):
        print(f"{name(i)}\t{D[ms[0], i]}")
        for m in ms[1:]:
            if D[m, i] != D[ms[0], i]:
                print(f"   {m}: {D[m, i]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
