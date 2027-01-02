#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""ENASLT ($0024) for page 1 and a slot that is expanded but does not hold the RAM of page 3.

    python3 probes/cartridge/enasltsub_probe.py --record              measure the originals into the .out
    python3 probes/cartridge/enasltsub_probe.py --check MACHINE ...    each line right on its own: the page shows the slot that was named

CLEAN-ROOM: an own routine in RAM calls the published entry and reads the slot registers and the published SLTTBL ($FCC5). No ROM byte is read.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "enasltsub_probe.out")
REFS = ["National_CF-3300+slotexpander", "Philips_NMS_8250+slotexpander", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
# at $B000: ENASLT(the ID at $B0F0, page 1); the primary register to $B0F1, that slot's secondary register to $B0F2, its SLTTBL byte to $B0F3;
# then the main ROM's slot again
CODE = ("F3 3AF0B0 2640 CD2400 DBA8 47 32F1B0 3AF0B0 E603 0F 0F 4F 78 E63F B1 D3A8 3AFFFF 2F 4F 78 D3A8 79 32F2B0"
        " 3AF0B0 E603 5F 1600 21C5FC 19 7E 32F3B0 3AC1FC 2640 CD2400 FB C9").replace(" ", "")
PROGRAM = """10 CLEAR 500,&HAFFF:DEFINT A-Z
20 FOR I=1 TO %d:READ A$:POKE &HB000+(I-1),VAL("&H"+A$):NEXT:DEFUSR=&HB000
30 FOR P=0 TO 2:IF PEEK(&HFCC1+P)<128 THEN 70
40 FOR S=0 TO 3:POKE &HB0F0,128+P+4*S:X=USR(0)
50 LPRINT "slot";P;"-";S;": page 1 shows";(PEEK(&HB0F1)\\4) AND 3;"-";(PEEK(&HB0F2)\\4) AND 3;", SLTTBL";ABS(PEEK(&HB0F2)=PEEK(&HB0F3))
60 NEXT
70 NEXT
80 LPRINT "end"
""" % (len(CODE) // 2) + "".join("%d DATA %s\n" % (100 + i, ",".join(CODE[k:k + 2] for k in range(i, min(i + 40, len(CODE)), 2))) for i in range(0, len(CODE), 40))


def read(m):
    a = basrun.run(PROGRAM, [m], {}, 60)
    a = a[m] if isinstance(a, dict) else a[0]
    return [" ".join(x.split()) for x in a.printer if x.strip()] or [str(a.error)]


def right(rows):
    """how many lines name the slot that shows, or 0 when the run is not whole"""
    ok = [re.fullmatch(r"slot (\d) ?- (\d) ?: page 1 shows \1 ?- \2 ?, SLTTBL 1", x) for x in rows[:-1]]
    return len(ok) if rows[-1:] == ["end"] and ok and all(ok) else 0


def main():
    a = sys.argv[1:]
    ms = REFS if a == ["--record"] else a[1:]
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(ms, ex.map(read, ms)))
    text = ["# command: python3 probes/cartridge/enasltsub_probe.py --record"]
    for m in ms:
        text += [f"== {m}: " + (f"{right(got[m])} of {len(got[m]) - 1} as named" if right(got[m]) else "NOT as named")] + got[m]
    print("\n".join(text[1:]))
    if a == ["--record"]:
        open(OUT, "w").write("\n".join(text) + "\n")
    return 0 if ms and all(right(got[m]) for m in ms) else 1


if __name__ == "__main__":
    sys.exit(main())
