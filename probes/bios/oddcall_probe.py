#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a routine of our own calls the address with values in the registers; only registers, two published cells and video memory are looked at after it.
"""Two addresses that cartridges call and that are no entries: $0115, one past FETCHC, and on an MSX1 $0171, NSETWR of the later machines.

    python3 probes/bios/oddcall_probe.py --record              two MSX1 originals to evidence/oddcall_probe.out
    python3 probes/bios/oddcall_probe.py --check [MACHINE...]  ours: both calls come back, and the program goes on

A row: the address; A, BC, DE, HL as they came back; CLOC and CMASK ($F92A, $F92C), which were $1111 and $22; and the place in video memory that
the next byte went to, of $1C00 (set before the call) and 0."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "probes/lib"))
import basrun  # noqa: E402

OUT = os.path.join(R, "evidence/oddcall_probe.out")
MSX1 = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
# the BIOS call the cartridges make just before, and A, BC, DE, HL at that one; HL is 0 at $0171
CALLS = {0x0115: (0x62, 1, 0x0007, 0xD400, 0), 0x0171: (0x47, 0, 0x0704, 0x1234, 0)}


def w(v):
    return [v & 255, v >> 8]


def program(msx1):
    """The routine at $D000: $D0E0 on = AF, BC, DE, HL in, $D0F0 on = out."""
    c = [0x21, *w(0x1C00), 0xCD, *w(0x53), 0x21, *w(0x1111), 0x22, *w(0xF92A), 0x3E, 0x22, 0x32, *w(0xF92C)]
    c += [0xED, 0x4B, *w(0xD0E2), 0xED, 0x5B, *w(0xD0E4), 0x2A, *w(0xD0E6), 0x3A, *w(0xD0E1), 0xCD, 0, 0, 0, 0, 0, 0xCD]
    at = len(c)
    c += [0, 0, 0x22, *w(0xD0F6), 0xED, 0x53, *w(0xD0F4), 0xED, 0x43, *w(0xD0F2), 0xF5, 0xE1, 0x22, *w(0xD0F0), 0x3E, 0x5A, 0xD3, 0x98]
    c += [0x2A, *w(0xF92A), 0x22, *w(0xD0F8), 0x3A, *w(0xF92C), 0x32, *w(0xD0FA), 0xFB, 0xC9]
    calls = [0x0115, 0x0171] if msx1 else [0x0115]
    data = [x for a in calls for x in (a, *CALLS[a])]
    return "\r\n".join((
        "10 CLEAR 500,&HCFFF:SCREEN 1:KEY OFF:FOR I=0 TO %d:READ X:POKE &HD000+I,X:NEXT:DEFUSR=&HD000" % (len(c) - 1),
        "20 FOR N=1 TO %d:READ E,Z,A,B,D,H:X=E:P=&HD000+%d:GOSUB 90:POKE &HD0E1,A:X=Z:P=P-6:GOSUB 90:IF E=&H171 THEN POKE P+2,&H21" % (len(calls), at),
        "30 X=B:P=&HD0E2:GOSUB 90:X=D:P=&HD0E4:GOSUB 90:X=H:P=&HD0E6:GOSUB 90", "40 VPOKE 0,0:VPOKE &H1C00,0:U=USR(0)",
        '50 LPRINT HEX$(E);":";HEX$(PEEK(&HD0F1));:FOR I=2 TO 8 STEP 2:LPRINT " ";HEX$(PEEK(&HD0F0+I)+256*PEEK(&HD0F1+I));:NEXT',
        '60 LPRINT " ";HEX$(PEEK(&HD0FA));" ";:IF VPEEK(0)=&H5A THEN LPRINT "0" ELSE IF VPEEK(&H1C00)=&H5A THEN LPRINT "1C00" ELSE LPRINT "?"',
        '70 NEXT:LPRINT "END":END', "90 POKE P,X-INT(X/256)*256:POKE P+1,INT(X/256):RETURN",
        *("%d DATA %s" % (200 + i, ",".join(map(str, c[i:i + 16]))) for i in range(0, len(c), 16)),
        *("%d DATA %s" % (400 + i, ",".join(map(str, data[i:i + 6]))) for i in range(0, len(data), 6)))) + "\r\n"


def run(machines):
    got = {}
    for msx1 in (True, False):
        some = [m for m in machines if ("MSX1" in m or m in MSX1) == msx1]
        if some:
            got.update({m: a.printer for m, a in basrun.run(program(msx1), some, limit=120).items()})
    return {m: got[m] for m in machines}


def main():
    if sys.argv[1:2] == ["--record"]:
        text = "# command: python3 probes/bios/oddcall_probe.py --record\n" + "".join(f"== {m}\n" + "\n".join(x.rstrip() for x in r) + "\n" for m, r in run(MSX1).items())
        open(OUT, "w").write(text)
        print(text)
        return 0
    bad = 0
    for m, rows in run(sys.argv[2:] or OURS).items():
        ok = len(rows) == (3 if "MSX1" in m else 2) and rows[-1].strip() == "END"
        print(f"oddcall {m}: {'comes back from every call' if ok else 'WRONG'}", *([] if ok and "-v" not in sys.argv else rows), sep="\n  " if not ok else " ")
        bad += not ok
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
