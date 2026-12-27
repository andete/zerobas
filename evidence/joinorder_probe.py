#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""joinorder_probe.py -- what still runs after a string turned up where a number is needed.

    python3 evidence/joinorder_probe.py [reference ours] > evidence/joinorder_probe.out

USR counts its calls in a cell; the second number of an answer is that count, the first the error. The rule that fits every case:
a string with a `+` behind it is joined with the next operand at once, whatever operator waits on its left; only then
does that operator find a string and raise Type mismatch.
CLEAN-ROOM: typed lines go in, the screen is read back.
"""
import concurrent.futures
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402

SETUP = "10 FOR I=0 TO 7:READ A:POKE &HD000+I,A:NEXT:DATA 33,0,209,52,201,0,0,0:DEFUSR=&HD000:POKE &HD100,0:ONERRORGOTO 30:A$=\"Y\":D#=1.5"
EXPRS = [f'{left}"X"+USR(0)' for left in ("1+", "1-", "2*", "2/", "2^", "2\\", "2 MOD", "1 AND", "1 OR", "1 XOR", "1 EQV", "1 IMP", "1=", "-", "NOT", "D#+",
                                          "1.5*", "1+2*", "1+-", '"Z"=', "SQR(")]
EXPRS = [e + ")" if e.startswith("SQR(") else e for e in EXPRS] + [
    '1+"X"+A$+USR(0)', '1+"X"+"Y"+USR(0)+USR(0)', '1+"X"-USR(0)', '1+"X"*USR(0)', '1+"X"=USR(0)', '1+"X"+USR(0)*USR(0)', '1+"X"+(USR(0)+USR(0))',
    '1+"X"+STR$(USR(0))+STR$(USR(0))', '1*"X"+STR$(USR(0))*USR(0)', '1+"X"+NOT USR(0)', '1+"X"+-USR(0)', '1+"X"+STRING$(255,"A")', '1+A$+1/0', '1+"X"+(1/0)', '1+"X"+',
    '1+"X"+)', '"X"+1+USR(0)', '1+("X"+USR(0))', '1+LEFT$("X",USR(0))+STR$(USR(0))']


def main():
    pair = sys.argv[1:3] if len(sys.argv) > 2 else ["Philips_VG_8020", "zerobas_MSX1_EU"]
    cases = [[SETUP, "20 X=" + e, "30 PRINT ERR;PEEK(&HD100)", "RUN"] for e in EXPRS]
    print("# command: python3 evidence/joinorder_probe.py " + " ".join(pair))
    chunks = [(m, cases[i::3]) for m in pair for i in range(3)]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(part, chunks))
    out = {m: [None] * len(cases) for m in pair}
    for (m, _), i, g in zip(chunks, [0, 1, 2] * 2, got):
        out[m][i::3] = g
    bad = 0
    for e, x, y in zip(EXPRS, out[pair[0]], out[pair[1]]):
        bad += x != y
        print("same" if x == y else "DIFF", f"{e:36}", repr(x)[:60], "" if x == y else "| ours " + repr(y)[:60])
    print(f"{len(EXPRS)} expressions, {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
