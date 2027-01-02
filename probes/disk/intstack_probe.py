#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How many bytes of stack the interrupts of five seconds take, on machines with a drive: ours take no more than the originals.

CLEAN-ROOM: a BASIC program of ours. A routine of our own fills 512 bytes of RAM with $A5, puts the stack on top, waits for 250 interrupts, and
the program counts the bytes that have changed: with nothing going on, and after a file is written and read, so that the motor goes off meanwhile.

  python3 probes/disk/intstack_probe.py --record     the originals -> evidence/intstack_probe.out
  python3 probes/disk/intstack_probe.py --check [OURS ...]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "intstack_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Philips_NMS_8255", "Sony_HB-F700P", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU+zerobas-disk", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
CODE = [0xF3,0xED,0x73,0x00,0xC7, 0x21,0x00,0xC8,0x11,0x01,0xC8,0x01,0xFF,0x01,0x36,0xA5,0xED,0xB0, 0x31,0x00,0xCA, 0xFB,
 0x06,0xFA, 0x76, 0x10,0xFD, 0xF3,0xED,0x7B,0x00,0xC7,0xFB,0xC9]
PROGRAM = f'''10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO {len(CODE)-1}:READ A:POKE &HC000+I,A:NEXT:DEFUSR=&HC000
20 FOR T=1 TO 60:NEXT:X=USR(0):X=USR(0):GOSUB 100:LPRINT "IDLE";D
30 OPEN "Q" FOR OUTPUT AS#1:PRINT#1,"A":CLOSE:X=USR(0):GOSUB 100:LPRINT "MOTOR";D
40 OPEN "Q" FOR INPUT AS#1:CLOSE:X=USR(0):GOSUB 100:LPRINT "READ";D
50 LPRINT "END":END
100 FOR I=0 TO 511:IF PEEK(&HC800+I)=&HA5 THEN NEXT
110 D=512-I:RETURN
200 DATA {",".join(map(str, CODE))}
'''.replace("\n","\r\n")


def run(machines):
    got = basrun.run(PROGRAM, machines, {}, 58)
    return {m: [x.strip() for x in got[m].printer] for m in machines}


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = run(machines)
    short = {m: v for m, v in got.items() if v[-1:] != ["END"]}
    if short:
        print("no complete answer:", short)
        return 1
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/intstack_probe.py --record\n" + "".join(f"{m}: {' '.join(v[:-1])}\n" for m, v in got.items()))
        return 0
    most = max(int(x) for x in re.findall(r" (\d+)", "".join(open(OUT).read().split("\n", 1)[1])))
    bad = 0
    for m, v in got.items():
        use = max(int(x.split()[1]) for x in v[:-1])
        if use > most:
            bad += 1
            print(f"BAD {m}: {use} bytes, the originals {most} at most")
    print(f"intstack: {len(got) - bad} of {len(got)} take no more than the originals ({most} bytes)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
