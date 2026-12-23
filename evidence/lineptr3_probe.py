#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What SAVE writes for a line number that a jump has turned into an address, and what LOAD makes of it.

CLEAN-ROOM: typed BASIC on a copy of our own test disk; the file our program was saved to is read back from the image.

    python3 -u evidence/lineptr3_probe.py [MACHINE ...]
"""
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

P = ["10 GOTO20", "20 REM ZQXW"]
LOOK = ["CLS", "FORI=32769TO32777:?HEX$(PEEK(I));" + '".";:NEXT:?HEX$(PEEK(&HF6A9))']
CASES = [("SAVE, not run", P + ['SAVE"P1"']), ("SAVE after RUN", P + ["RUN", 'SAVE"P1"']),
         ("RUN, SAVE, text after it", P + ["RUN", 'SAVE"P1"'] + LOOK), ("RUN, SAVE, LOAD", P + ["RUN", 'SAVE"P1"', "NEW", 'LOAD"P1"'] + LOOK),
         ("RUN, text", P + ["RUN"] + LOOK), ("not run, text", P + LOOK)]


def main():
    for m in sys.argv[1:] or ["National_CF-3300"]:
        for i, (name, lines) in enumerate(CASES):
            dsk = probe_tmp.tmp(f"lineptr3_{i}.dsk")
            shutil.copy(os.path.join(REPO, "disk", "test720.dsk"), dsk)
            r = omsx_repl.run_cases(m, [("direct", lines)], batch=False, diska=dsk, reset=("", "SCREEN 0:WIDTH 40"), run_gap=12.0)[0] or ""
            data = open(dsk, "rb").read()
            files = [data[max(0, x.start() - 14):x.start()].hex(" ").upper() for x in re.finditer(b"ZQXW\0", data)]
            text = re.findall(r"(?:[0-9A-F]{1,2}\.){9}[0-9A-F]+", re.sub(r"\s+", "", r))
            print(f"{m}\t{name}\tdisk: {files}\ttext and $F6A9: {text}")


if __name__ == "__main__":
    main()
