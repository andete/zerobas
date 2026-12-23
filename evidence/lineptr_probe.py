#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a line number after GOTO and GOSUB looks like in the program text, before and after RUN.

CLEAN-ROOM: a typed BASIC program reads its own text with PEEK.

    python3 -u evidence/lineptr_probe.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_repl  # noqa: E402

P = ["10 GOTO20", "20 GOSUB40:ON1GOSUB40", "30 END", "40 RETURN"]
CASES = [("before RUN", []), ("after RUN", ["RUN"]), ("RUN, LIST", ["RUN", "LIST"]), ("RUN, a line added", ["RUN", "50 REM"]),
         ("RUN, A=1", ["RUN", "A=1"]), ("RUN, CLEAR", ["RUN", "CLEAR"])]


def main():
    look = ["CLS", "FORI=&H8001TO&H801F:?HEX$(PEEK(I));" + '".";:NEXT']
    for m in ("Philips_VG_8020", "zerobas_MSX1_EU"):
        got = omsx_repl.run_cases(m, [("direct", P + e + look) for _, e in CASES], batch=False, run_gap=6.0)
        for (name, _), r in zip(CASES, got):
            text = re.sub(r"\s+", "", (r or "").split("EXT")[-1].split("Ok")[0])
            print(f"{m}\t{name}\t" + " ".join(f"{int(x, 16):02X}" for x in text.split(".") if re.fullmatch(r"[0-9A-F]{1,2}", x)))


if __name__ == "__main__":
    main()
