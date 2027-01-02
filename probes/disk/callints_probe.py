#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The interrupt switch across a disk call: a program calls $F37D with interrupts off, and once more with them on. Are they on afterwards, and did the
clock run during the call?

    python3 probes/disk/callints_probe.py --record           measure the originals into the .out
    python3 probes/disk/callints_probe.py --check MACHINE ...  as the originals: on after every call (but for the CF-3300), and the clock runs in a long read

CLEAN-ROOM: our own program in RAM calls the published entry with our own FCB; what is kept is the interrupt switch after the return (LD A,I) and the
published JIFFY ($FC9E). No ROM byte is read.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "callints_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
# $C000: DI or EI; JIFFY 0; the call; $C0F6 = 4 when interrupts are on; $C0F8 = JIFFY; EI
CODE = ("F3 210000 229EFC 3AF0C0 4F ED5BF2C0 2AF4C0 CD7DF3 2A9EFC ED57 F5 ED57 F5 C1 D1 7B B1 E604 32F6C0 22F8C0 FB C9").replace(" ", "")
F = 0xC100
LONG = "2F read 10 sectors"        # for a shorter one it depends on the moment whether a frame ends in it
CASES = [("0B console status", 0x0B, 0, 0), ("0C version", 0x0C, 0, 0), ("0D disk reset", 0x0D, 0, 0), ("0E select disk", 0x0E, 0, 0),
         ("18 login vector", 0x18, 0, 0), ("19 current drive", 0x19, 0, 0), ("1A transfer address", 0x1A, 0xC400, 0), ("1B allocation", 0x1B, 0, 0),
         ("11 search first", 0x11, F, 0), ("12 search next", 0x12, F, 0), ("16 make", 0x16, F, 0), ("15 write next", 0x15, F, 0), ("22 write random", 0x22, F, 0),
         ("28 write with zeros", 0x28, F, 0), ("26 write block", 0x26, F, 4), ("10 close", 0x10, F, 0), ("0F open", 0x0F, F, 0), ("14 read next", 0x14, F, 0),
         ("21 read random", 0x21, F, 0), ("27 read block", 0x27, F, 4), ("24 set random", 0x24, F, 0), ("23 file size", 0x23, F, 0), ("13 delete", 0x13, F, 0),
         ("2A date", 0x2A, 0, 0), ("2C time", 0x2C, 0, 0), ("2E verify", 0x2E, 0, 0), ("2F read a sector", 0x2F, 14, 0x0100),
         ("2F read 10 sectors", 0x2F, 14, 0x0A00), ("30 write a sector", 0x30, 14, 0x0100)]
PROGRAM = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=1 TO %d:READ A$:POKE &HC000+(I-1),VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 FOR I=0 TO 36:POKE &HC100+I,0:NEXT:FOR I=1 TO 11:POKE &HC100+I,65:NEXT
30 READ N$,G,D,H:IF G=0 THEN LPRINT "end":END
40 LPRINT N$;":";:FOR K=0 TO 1:POKE &HC000,243+8*K:POKE &HC0F0,G
50 POKE &HC0F2,D AND 255:POKE &HC0F3,(D\\256) AND 255:POKE &HC0F4,H AND 255:POKE &HC0F5,H\\256
60 U=USR(0):LPRINT " called ";MID$("offon ",K*3+1,3);": ";MID$("offon ",(PEEK(&HC0F6)\\4)*3+1,3);
70 IF K=0 THEN LPRINT ", clock ";MID$("stoodran  ",-5*(PEEK(&HC0F8)>0)+1,5);";";
80 NEXT:LPRINT:GOTO 30
""" % (len(CODE) // 2)
LINES = ["DATA " + ",".join(CODE[k:k + 2] for k in range(i, min(i + 40, len(CODE)), 2)) for i in range(0, len(CODE), 40)]
LINES += [f"DATA {n},{g},{d - 65536 if d > 32767 else d},{h}" for n, g, d, h in CASES] + ["DATA end,0,0,0"]
PROGRAM += "".join(f"{100 + i} {x}\n" for i, x in enumerate(LINES))


def read(m):
    a = basrun.run(PROGRAM, [m], {}, 100)
    a = a[m] if isinstance(a, dict) else a[0]
    return [" ".join(x.split()) for x in a.printer if x.strip()] or [str(a.error)]


def main():
    a = sys.argv[1:]
    ms = REFS if a == ["--record"] else a[1:]
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(ms, ex.map(read, ms)))
    if a == ["--record"]:
        text = ["# command: python3 probes/disk/callints_probe.py --record"]
        for m in ms:
            text += [f"== {m}"] + (["as the first"] if m != ms[0] and got[m] == got[ms[0]] else got[m])
        open(OUT, "w").write("\n".join(text) + "\n")
        print("\n".join(text))
        return 0
    bad = 0
    for m in ms:
        calls = [x for x in got[m] if "called" in x]
        on = [x for x in calls if "called off: on" in x and "called on : on" in x]
        ran = any(x.startswith(LONG) and "clock ran" in x for x in calls)
        ok = len(on) == len(calls) == len(CASES) and ran and got[m][-1] == "end"
        bad += not ok
        print(f"{m}: interrupts on after {len(on)} of {len(CASES)} calls; during {LONG} the clock {'ran' if ran else 'STOOD'}: {'as five of the six' if ok else 'NOT as the originals'}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
