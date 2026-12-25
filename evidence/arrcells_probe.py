#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What an array reference and a LINE keep in published cells while they are worked out: every write to DIMFLG, VALTYP and the graphics cells.

CLEAN-ROOM: writes to work-area RAM and the stack's depth, as evidence/fncall_probe.py. No ROM byte is read.

    python3 evidence/arrcells_probe.py [MACHINE ...]       (default: Philips_VG_8020 Philips_NMS_8250)
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fncall_probe as fn  # noqa: E402

G = "SCREEN2:POKE&HE000,1:"
CASES = [("DIMFLG, VALTYP", 0xF662, 0xF663, "POKE&HE000,1:DIMB%(3)"), ("DIMFLG, VALTYP", 0xF662, 0xF663, "DIMB%(3):POKE&HE000,1:Y=B%(1)"),
         ("DIMFLG, VALTYP", 0xF662, 0xF663, "POKE&HE000,1:B(1)=2"), ("DIMFLG, VALTYP", 0xF662, 0xF663, "X%=3:POKE&HE000,1:Y#=X%"),
         ("GXPOS..CLINEF", 0xFCB3, 0xFCBC, G + "LINE(10,20)-(30,45),PEEK(1)*0+7"), ("GXPOS..CLINEF", 0xFCB3, 0xFCBC, G + "PSET(10,20),7"),
         ("GXPOS..CLINEF", 0xFCB3, 0xFCBC, G + "LINE(10,20)-(30,45),7,B"), ("GXPOS..CLINEF", 0xFCB3, 0xFCBC, G + "LINE-(30,45),7,BF"),
         ("ATRBYT", 0xF3F2, 0xF3F2, G + "LINE(10,20)-(30,45),PEEK(1)*0+7"), ("MINDEL..", 0xF92D, 0xF93E, G + "LINE(10,20)-(30,45),7")]
fn.CELLS = {0xF3F2: "ATRBYT", 0xF662: "DIMFLG", 0xF663: "VALTYP", 0xF92D: "MINDEL", 0xF92F: "MAXDEL", 0xF931: "ASPECT", 0xF933: "CENCNT",
            0xF935: "CLINEF", 0xF936: "CNPNTS", 0xF938: "CPLOTF", 0xF939: "CPCNT", 0xF93B: "CPCNT8", 0xF93D: "CRCSUM", 0xFCB3: "GXPOS",
            0xFCB5: "GYPOS", 0xFCB7: "GRPACX", 0xFCB9: "GRPACY", 0xFCBB: "DRWFLG", 0xFCBC: "DRWSCL"}


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 evidence/arrcells_probe.py " + " ".join(ms))
    print("# writes in their order, neighbours together; in [ ] how many bytes are on the stack above SAVSTK's place")
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(fn.one, [(m, c, a, b) for _, a, b, c in CASES for m in ms]))
    for i, (n, _, _, c) in enumerate(CASES):
        g = got[i * len(ms):(i + 1) * len(ms)]
        print(f"\n{n}: {c}")
        for k, m in enumerate(ms):
            w = ["the same"] if k and g[k] == g[0] else g[k] if len(g[k]) < 26 else g[k][:12] + [f"... {len(g[k]) - 18} more ..."] + g[k][-6:]
            print(f"  {m}: " + " | ".join(w))


if __name__ == "__main__":
    main()
