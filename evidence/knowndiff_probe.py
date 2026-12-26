#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""knowndiff_probe.py -- the differences of docs/known-differences.md that a short BASIC program shows, on a real machine and on zerobas.

    python3 evidence/knowndiff_probe.py [REFERENCE OURS] > evidence/knowndiff_probe.out

CLEAN-ROOM: typed lines go in, the text on the screen is read back.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402
CASES = [
    ("digits: a division", ["PRINT 2/1.4142135623731#;1/1.00625"]),
    ("digits: SQR, EXP, LOG", ["PRINT SQR(3);EXP(-50);LOG(3)"]),
    ("digits: SIN, COS, TAN, ATN", ["PRINT SIN(1);COS(1);TAN(1);ATN(2)"]),
    ("VAL of 192 digits", ['PRINT VAL(STRING$(192,"1"))']),
    ("VAL of 200 digits", ['PRINT VAL(STRING$(200,"1"))']),
    ("VAL with -32768%", ['PRINT VAL("-32768%")']),
    ("RESUME NEXT behind a leftover number", ["10 ON ERROR GOTO 90", "20 X=(1)10", '30 PRINT "L30":END', "90 N=1:RESUME NEXT", "RUN"]),
]


def main():
    machines = sys.argv[1:] or ["Philips_VG_8020", "zerobas_MSX1_EU"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(part, [(m, [c for _, c in CASES]) for m in machines]))
    print("# command: python3 evidence/knowndiff_probe.py", *sys.argv[1:])
    for i, (name, case) in enumerate(CASES):
        print(f"## {name}: {' / '.join(case)}")
        for m, g in zip(machines, got):
            print(f"{m:20} {g[i]}")


if __name__ == "__main__":
    main()
