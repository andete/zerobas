#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1 step 2 (2026-12-03): the DISK numeric INPUT # item now goes through main's ni_numitem over
H_CHIN ops 1 (raw take) / 2 (peek). The emulator suites passed even while op 1 swallowed a CR's LF (tests/test_seqin.py
caught it) -- none reaches the LF lead-in rule. These rows do, end to end: the bytes written with PRINT #1,...;
(no CR LF added), read back with INPUT #1,X then, if not at the end, INPUT #1,Y; prints [X Y EOF ERR].
National CF-3300 vs zerobas DISK. Typed BASIC in, the screen out (scratchpad/inpnum_probe.py's harness).
    python3 -u scratchpad/xdisknum.py [row...]"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "scratchpad"))
import omsx_repl  # noqa: E402
import t6enum_probe as t  # noqa: E402

C = 'CHR$(13)+CHR$(10)'
# (name, the PRINT #1 expression, the pre-read) -- the LF rows after INPUT$(3) took "AB" CR (AE_bfiles_inlf.out)
ROWS = [("inlf_d", f'"AB"+{C}+"12"', "A$=INPUT$(3,#1):"),
        ("inlf_sp", f'"AB"+{C}+" 12"', "A$=INPUT$(3,#1):"),
        ("inlf_cm", f'"AB"+{C}+",12"', "A$=INPUT$(3,#1):"),
        ("bl_sp", f'" "+{C}+" "', ""),
        ("bl_end", f'" "+{C}', ""),
        ("crlf", f'"1"+{C}+"2"', ""),
        ("crsp", f'"1"+{C}+" 2"', ""),
        ("sp2", '" 1  2 "', ""),
        ("spc", '"1   ,2"', ""),
        # bl_sp's separating rows (2026-12-03): what makes the end after skipping an empty item or Input past end?
        ("sp_only", '" "', ""), ("sp2_only", '"  "', ""), ("cr_only", 'CHR$(13)', ""), ("crlf_only", C, ""),
        ("lf_only", 'CHR$(10)', ""), ("sp_cr", '" "+CHR$(13)', ""), ("cr_sp", 'CHR$(13)+" "', ""),
        ("lf_sp", 'CHR$(10)+" "', "")]
SIDES = ("National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK")


def program(expr, pre):
    return ["NEW", "10 ON ERROR GOTO 90", "15 Y=-9",
            f'20 OPEN "N.TXT" FOR OUTPUT AS #1:PRINT #1,{expr};:CLOSE',
            f'30 OPEN "N.TXT" FOR INPUT AS #1:{pre}INPUT #1,X:IF NOT EOF(1) THEN INPUT #1,Y',
            "40 F=EOF(1):CLOSE",
            "50 PRINT CHR$(91);X;Y;F;E;CHR$(93):END",
            "90 E=ERR:RESUME 50", "RUN"]


def main():
    only = sys.argv[1:]
    for name, expr, pre in ROWS:
        if only and name not in only:
            continue
        got = {}
        for m in SIDES:
            cf = m == "National_CF-3300"
            raw = omsx_repl.run_cases(m, [("direct", program(expr, pre))], batch=False,
                                      reset=("", "SCREEN 0", "CLS") if cf else ("CLS",),
                                      boot=14.0 if cf else 8.0, capture="screen", step=4.0,
                                      diska=t._disk_image())[0] or ""
            r = re.findall(r"\[[^\]\"]*\]", raw)
            got[m] = " ".join(r[-1].split()) if r else None
        a, b = (got[m] for m in SIDES)
        v = "NO-REFERENCE" if a is None else ("SAME" if a == b else "DIVERGES")
        print(f"ROW {name:8s} CF={a} ZB={b} {v}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
