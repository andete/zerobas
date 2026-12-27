#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""devtab_probe.py -- the column TAB( and the comma of PRINT# count from in a file on CRT:, LPT: or GRP:.

    python3 evidence/devtab_probe.py MACHINE...            for devtab_probe.out

An extension of our own at H.GEND ($FEC6) takes every byte written, so no printer is needed; the bytes are logged. `<9>` is nine
blanks. CLEAN-ROOM: typed lines and our own code in RAM go in; the bytes handed to the hook come out.
"""
import concurrent.futures
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import devhook_probe as D  # noqa: E402
LINES = ['PRINT#1,TAB(9);"A"', 'PRINT#1,"ABC";TAB(9);"D"', 'PRINT#1,TAB(40);"A"', 'PRINT#1,"A","B"', 'PRINT"XYZ";:PRINT#1,TAB(9);"A"', 'PRINT#1,SPC(3);"A"',
         'PRINT"0123456789";:PRINT#1,"A","B"']


def told(case):
    log = " ".join(w[2:] for w in case[0].split() if w.startswith("6:"))
    return re.sub(r"(?: ?20)+", lambda m: f"<{m[0].count('20')}>", log).replace(" ", "").replace("0D0A", "")


if __name__ == "__main__":
    D.CASES = [("eat", [f'OPEN"{d}:"AS#1', x]) for d in ("CRT", "LPT") for x in LINES]
    D.CASES += [("eat", ['10 SCREEN 2:OPEN"GRP:"AS#1:' + x + ":SCREEN 0", "RUN"]) for x in LINES]
    names = sys.argv[1:]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(names, ex.map(D.run, names)))
    print("# command: python3 evidence/devtab_probe.py " + " ".join(names))
    for i, (_, x) in enumerate(D.CASES):
        print(f"{('CRT', 'LPT', 'GRP')[i // len(LINES)]}: {LINES[i % len(LINES)]}")
        for m in names:
            print(f"    {m:24s} {told(res[m][i])}")
