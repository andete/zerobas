#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a routine of our own calls the address with values in the registers; only registers, KEYBUF and other published cells are looked at after it.
"""$0D89 in the main BIOS: the keys of one row handled as if they were just pressed. Nextor calls it at its start.

    python3 probes/bios/keysdown_probe.py --record              the originals to evidence/keysdown_probe.out
    python3 probes/bios/keysdown_probe.py --check [MACHINE...]  ours against the original of the same generation

In: A = the keys of a row, 1 = pressed, B = 11 - the row. A row of the answer: the state of SHIFT, CTRL, GRAPH and CODE as put in NEWKEY, B and A of the call;
then the registers that came back changed, 1 when interrupts came back on (they are off at the call), and what stands in KEYBUF, INTFLG, CAPST and KANAST."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "probes/lib"))
import basrun  # noqa: E402

OUT = os.path.join(R, "evidence/keysdown_probe.out")
PAIRS = {"zerobas_MSX1_EU_DISK": "Philips_VG_8020+Sony_HBD-F1", "zerobas_MSX1_JP_DISK": "National_CF-3300", "zerobas_MSX2_EU_DISK": "Philips_NMS_8250",
         "zerobas_MSX2P_JP_DISK": "Panasonic_FS-A1WSX", "zerobas_MSXTR_JP_DISK": "Panasonic_FS-A1GT"}
REFS = (*PAIRS.values(), "Sony_HB-F700P")
ENTRY = 0x0D89


def w(v):
    return [v & 255, v >> 8]


def code():
    """At $D000. In: $D0E0 A, $D0E1 C, $D0E2 B, $D0E3 row 6 of NEWKEY. Out: $D100 on."""
    ld_hl_m, st_hl_m, ld_a_m, st_a_m = 0x2A, 0x22, 0x3A, 0x32
    c = [0xF3, ld_hl_m, *w(0xF3F8), st_hl_m, *w(0xF3FA), ld_a_m, *w(0xD0E3), st_a_m, *w(0xFBEB)]
    c += [0xDD, 0x21, *w(0x7788), 0xFD, 0x21, *w(0x99AA), 0xED, 0x4B, *w(0xD0E1), 0x11, *w(0x1234), 0x21, *w(0xD300), ld_a_m, *w(0xD0E0), 0xCD, *w(ENTRY)]
    c += [st_hl_m, *w(0xD100), 0xED, 0x53, *w(0xD102), 0xED, 0x43, *w(0xD104), 0xF5, 0xE1, st_hl_m, *w(0xD106), 0xDD, 0x22, *w(0xD108), 0xFD, 0x22, *w(0xD10A)]
    c += [0xED, 0x57, 0xF5, 0xE1, 0x7D, st_a_m, *w(0xD10C), 0xF3]                                   # ld a,i: P/V = interrupts on
    c += [ld_hl_m, *w(0xF3FA), st_hl_m, *w(0xD110), ld_hl_m, *w(0xF3F8), st_hl_m, *w(0xD112), st_hl_m, *w(0xF3FA)]
    for i, cell in enumerate((0xFC9B, 0xFCAB, 0xFCAC)):                                             # INTFLG, CAPST, KANAST: kept, then 0
        c += [ld_a_m, *w(cell), st_a_m, *w(0xD114 + i), 0xAF, st_a_m, *w(cell)]
    c += [0x21, *w(0xFBF0), 0x11, *w(0xD120), 0x01, *w(40), 0xED, 0xB0, 0x3E, 0xFF, st_a_m, *w(0xFBEB), 0xFB, 0xC9]
    return c


def program():
    c = code()
    return "\r\n".join((
        "1 REM limit=600", "10 CLEAR 500,&HCFFF:DEFINT A-Z:SCREEN 0:KEY OFF:FOR I=0 TO %d:READ X:POKE &HD000+I,X:NEXT:DEFUSR=&HD000" % (len(c) - 1),
        "20 FOR M=0 TO 4:READ S:FOR B=1 TO 11:POKE &HD0E2,B:POKE &HD0E1,&H5A:POKE &HD0E3,S", "30 FOR K=0 TO 9:A=0:IF K=9 THEN A=3 ELSE IF K<8 THEN A=2^K",
        "40 POKE &HD0E0,A:U=USR(0)", '50 LPRINT HEX$(S);" ";HEX$(B);" ";HEX$(A);":";',
        '60 FOR I=0 TO 10 STEP 2:J=I+1:LPRINT RIGHT$("0"+HEX$(PEEK(&HD100+J)),2);RIGHT$("0"+HEX$(PEEK(&HD100+I)),2);" ";:NEXT:LPRINT (PEEK(&HD10C) AND 4)/4;"[";',
        "70 G=PEEK(&HD110)-&HF0:P=PEEK(&HD112)-&HF0:IF G<0 THEN G=G+256", "75 IF P<0 THEN P=P+256", '80 IF G<>P THEN LPRINT RIGHT$("0"+HEX$(PEEK(&HD120+G)),2);:G=(G+1) MOD 40:GOTO 80',
        '90 LPRINT "]";PEEK(&HD114);PEEK(&HD115);PEEK(&HD116)', '100 NEXT:NEXT:NEXT:LPRINT "END":END',
        *("%d DATA %s" % (200 + i, ",".join(map(str, c[i:i + 16]))) for i in range(0, len(c), 16)), "900 DATA 255,254,253,251,239")) + "\r\n"


def tidy(lines):
    """Registers only where they are not as they went in; the flags left out."""
    out = []
    for x in lines:
        if ":" not in x:
            continue
        head, rest = x.split(":")
        f = rest.split()
        b = int(head.split()[1], 16)
        was = ("D300", "1234", "%02X5A" % b, None, "7788", "99AA")
        regs = " ".join(f"{n}={g}" for n, g, q in zip(("HL", "DE", "BC", "AF", "IX", "IY"), f, was) if q and g != q) or "kept"
        out.append(f"{head}: {regs}, {' '.join(f[6:])}")
    return out


def plain(row):
    """Without IX and the interrupts, which an original with a kanji BIOS leaves as they come."""
    return re.sub(r": (kept|IX=013[59]), [01]", ":", row)


def known(machine, row):
    """The keypad's rows of an MSX1 differ from machine to machine. SHIFT with F4 and F5 in one call: an FS-A1WSX and FS-A1GT lose F10's first character.
    Our MSX2+ test machine has the keyboard with the kana in the order of the syllabary, the FS-A1WSX the standard's."""
    two = " ".join(row.split()[:2])
    return ("MSX1" in machine and two[3:] in ("1", "2") or ("MSX2P" in machine or "MSXTR" in machine) and row.startswith("FE 4 3:")
            or "MSX2P" in machine and two in ("FE 9", "FD 2"))


def run(machines):
    got = basrun.run(program(), list(machines), limit=900)
    return {m: (tidy(a.printer), "END" in " ".join(a.printer)) for m, a in got.items()}


def main():
    if sys.argv[1:2] == ["--record"]:
        got = run(REFS)
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/keysdown_probe.py --record\n")
            for m, (rows, end) in got.items():
                f.write(f"== {m}{'' if end else ' (not to the end)'}\n" + "\n".join(rows) + "\n")
                print(m, len(rows), "rows", "" if end else "NOT TO THE END; last: " + (rows[-1] if rows else "none"))
        return 0
    want = {x.split("\n")[0].split(" ")[0]: x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("== ")[1:]}
    bad = 0
    for m, (rows, end) in run(sys.argv[2:] or PAIRS).items():
        a = want[PAIRS[m]]
        wrong = [(p, q) for p, q in zip(a, rows) if plain(p) != plain(q) and not known(m, p)]
        for p, q in wrong[:12]:
            print(f"WRONG {m}\n  original {p}\n  ours     {q}")
        print(f"keysdown {m}: {len(a) - len(wrong)} of {len(a)} calls as the {PAIRS[m]}" + ("" if end and len(rows) == len(a) else "; NOT TO THE END"))
        bad += len(wrong) + (len(rows) != len(a)) + (not end)
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
