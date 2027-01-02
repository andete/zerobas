#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""inplf_probe.py -- INPUT# of strings and numbers and LINE INPUT#, from files with blanks, CR, LF, zero bytes, commas and quotes in every place.

A row is the file's text, with l c t s 0 ' for LF, CR, TAB, blank, a zero byte and a quote, and the items that are read until Input past end:
a control code in an item is shown as <hex>. A file that gives error 55 at once has no item.
Left out: a file that ends in an opening quote; the originals then give what the buffer still holds from the item before.

    python3 probes/disk/inplf_probe.py --record           the originals into inplf_probe.out
    python3 probes/disk/inplf_probe.py --check MACHINE...  ours against them
"""
import concurrent.futures as cf
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import basrun  # noqa: E402

PROGRAM = """10 ON ERROR GOTO 900
20 DEFINT I-K:READ N$:IF N$="*" THEN END
30 B$="":FOR I=1 TO LEN(N$):C$=MID$(N$,I,1):K=INSTR("lcts0'",C$):IF K THEN C$=MID$(CHR$(10)+CHR$(13)+CHR$(9)+" "+CHR$(0)+CHR$(34),K,1)
35 B$=B$+C$:NEXT
40 OPEN"T"FOR OUTPUT AS#1:PRINT#1,B$;:CLOSE:LPRINT N$;":";
50 OPEN"T"FOR INPUT AS#1:FOR J=1 TO 5:READ_ITEM
60 FOR I=1 TO LEN(X$):C=ASC(MID$(X$,I,1)):IF C<32 THEN LPRINT"<";HEX$(C);">"; ELSE LPRINT CHR$(C);
70 NEXT:LPRINT"]";
75 NEXT
80 LPRINT:CLOSE:GOTO 20
900 IF ERR=55 THEN LPRINT:CLOSE:RESUME 20
910 LPRINT"E";ERR;ERL:RESUME NEXT
"""
STRING = "INPUT#1,X$:LPRINT\"[\";:IF X$=\"\" THEN LPRINT\"]\";:GOTO 75"
NUMBER = "INPUT#1,X:LPRINT\"[\";X;\"]\";:GOTO 75"
GROUPS = {
    "string": (STRING, """lsAB slsAB l'A,B' llAB sAB ssAB lAB lssAB llsAB lsslAB clAB csAB clsAB cl'A,B' s'A,B' cAB ccAB slAB AlB AsBl,C AclB AcB AcclB AsclsB Al,B Al'B'
        tAB ltAB t'A,B' 'A'lB 'A'sB 'A'cB 'A'clB 'A'scl'B' 'AclB'C 'AlB'C l,A s,A cl,A 0AB A0B l0A lcAB lcclA llls'A 'A'l,B 'A't,B As,B A'B',C 'A'B,C"""),
    "string, more": (STRING, """AlcB AlcclB AlcslcB A,lcB AllccB Alc lc l ls 'A'lcB 'AlcB'C As,lsB A,lsB lc0cB l0cB lc,A 0 s c ss cl lss llc '' 'A 'A's 'A'l A, A A,s l'"""),
    "number": (NUMBER, """1l2 1lc2 1lcc2 l1 lc1 lcc1 ls1 llss1 cl1 1sl2 1scl2 1lcs2 lcs1 1,lc2 ss1 1l 1lc l,1 0 s c ss lc ls cl lss llc c1 cc1 cs1 sc1 csl1 1c2 1,c2 1,s2 1,ss,2
        1s 1s,2 1s'2 1t2 t1 '1 01 1cc2 1clc2 s1s"""),
    "line": ("LINE " + STRING, "AlcB AlcclB lcB lB ccB AclB AlccB llcB A'B,C sA l 0 c As"),
}
REFS = ("National_CF-3300", "Philips_NMS_8250")
OUT = os.path.join(ROOT, "evidence", "inplf_probe.out")


def rows(machine):
    r = []
    for g, (stmt, texts) in GROUPS.items():
        w = texts.split()
        p = PROGRAM.replace("READ_ITEM", stmt) + "".join(f"{100 + i} DATA " + ",".join('"%s"' % x for x in w[i:i + 10]) + "\n" for i in range(0, len(w), 10)) + "200 DATA \"*\"\n"
        lines = basrun.run(p, [machine], {}, 400)[machine].printer
        r += [f"{g}\t{x.strip()}" for x in lines if x.strip()]
    return r


def main(a):
    if a[:1] == ["--record"]:
        with cf.ThreadPoolExecutor(2) as ex: got = dict(zip(REFS, ex.map(rows, REFS)))
        if got[REFS[0]] != got[REFS[1]]:
            print("the originals differ:", [x for x in zip(*got.values()) if x[0] != x[1]]); return 1
        open(OUT, "w", encoding="utf-8").write("# command: python3 probes/disk/inplf_probe.py --record\n# the same on " + " and ".join(REFS) + "\n" + "\n".join(got[REFS[0]]) + "\n")
        return 0
    want = [x.rstrip("\n") for x in open(OUT, encoding="utf-8") if not x.startswith("#")]
    bad = 0
    with cf.ThreadPoolExecutor(2) as ex:
        for m, got in zip(a[1:], ex.map(rows, a[1:])):
            d = [(x, y) for x, y in zip(want, got) if x != y]
            bad += len(d) + (len(want) != len(got))
            for x, y in d: print(f"{m}: original {x}   ours {y}")
            print(f"{m}: {len(want) - len(d)} of {len(want)} files read as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
