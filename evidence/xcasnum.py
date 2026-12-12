#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1 (2026-12-03): is the NUMERIC INPUT # item rule the same on TAPE as on DISK? MS-BASIC has one
INPUT # parser for every device; zerobas has two (disk: a blank ends a number -- D-CHANSWITCH, measured on the
CF-3300; tape: commas and CR split, a blank does not). Each row is its own ASCII tape (probes/lib/cas_encode), read
by `INPUT #1,X` then `LINE INPUT #1,R$`; prints [X|R$|ERR]. Philips VG-8020 vs zerobas NODISK. Typed BASIC in,
the screen out (basic_probe_casquote.py's shape).
    python3 -u scratchpad/xcasnum.py [row...]"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl, cas_encode, probe_tmp  # noqa: E402,E401

# the disk rows' shapes (disk/fat.asm din_num's notes: " 1  2 " leaves "2 ", "1   ,2" leaves "2")
ROWS = [("sp2", " 1  2 \nNX"), ("spc", "1   ,2\nNX"), ("pair", "12 34\nNX"), ("comma", "5,6\nNX"),
        ("lead", "   7\nNX"), ("sign", "- 5\nNX")]
SIDES = (("VG", "Philips_VG_8020"), ("ZB", "C-BIOS_MSX1_EU_REPACK_NODISK"))


def program():
    return ["NEW", "10 ON ERROR GOTO 90",
            '30 OPEN "CAS:F" FOR INPUT AS #1:INPUT #1,X:LINE INPUT #1,R$:CLOSE',
            '60 PRINT CHR$(91);X;"|";R$;"|";E;CHR$(93):END',
            "90 E=ERR:RESUME 60", "RUN", "@WAIT30"]


def main():
    only = sys.argv[1:]
    for name, text in ROWS:
        if only and name not in only:
            continue
        tape = probe_tmp.tmp(f"casnum_{name}.cas")
        open(tape, "wb").write(cas_encode.build_cas_ascii("F", text))
        got = {}
        for side, m in SIDES:
            raw = omsx_repl.run_cases(m, [("direct", program())], batch=False,
                                      reset=("", "SCREEN 0"), cassette=tape)[0] or ""
            r = re.findall(r"\[[^\]\"]*\]", raw)
            got[side] = r[-1] if r else None
        v = "NO-REFERENCE" if got["VG"] is None else ("SAME" if got["VG"] == got["ZB"] else "DIVERGES")
        print(f"ROW {name:6s} {text!r:16s} VG={got['VG']} ZB={got['ZB']} {v}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
