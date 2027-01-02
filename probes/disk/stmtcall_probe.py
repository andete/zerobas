#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Do the disk statements go back to whoever called them? A program's own machine code can call them as BASIC does.

CLEAN-ROOM: our own code takes the statement's published hook, puts an address of its own in the place of the statement's return
address on the stack, and lets the disk ROM's hook go on; it counts how often it is called and how often the statement comes back
through that address. Only these counts, ERR and a variable are printed.

  python3 probes/disk/stmtcall_probe.py --record     the originals -> evidence/stmtcall_probe.out
  python3 probes/disk/stmtcall_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "stmtcall_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK", "ZB_FOREIGN_VG_8020",
        "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"]
# $C0C0 the hook's address, $C0D0 its five bytes, $C0E0-$C0E5 registers and the real return address, $C0F0 / $C0F1 the counts
CODE = {
    # the hook: HL and AF kept (the flags say whether the statement ends here) / POP HL, EX (SP),HL: the return address / BACK in its place / count / the disk ROM's hook
    0xC000: "22 E0 C0 E1 E3 22 E2 C0 E1 22 E4 C0 21 40 C0 E5 2A E4 C0 E5 F5 21 F1 C0 34 F1 2A E0 C0 C3 D0 C0",
    0xC040: "22 E0 C0 F5 21 F0 C0 34 F1 2A E2 C0 E5 2A E0 C0 C9",           # BACK: count, then the real return address
    0xC060: "2A C0 C0 E5 11 D0 C0 01 05 00 ED B0 E1 36 C3 23 36 00 23 36 C0 C9",    # USR0: take the hook
    0xC080: "ED 5B C0 C0 21 D0 C0 01 05 00 ED B0 C9"}                       # USR1: give it back
KILL, NAME, COPY, FILES, FIELD, LSET, RSET, DSKO, SAVE = 0xFDFE, 0xFDF9, 0xFE08, 0xFE7B, 0xFE2B, 0xFE21, 0xFE26, 0xFDEF, 0xFE6C
STATEMENTS = [(KILL, 'KILL"K1"'), (KILL, 'KILL"NONE"'), (NAME, 'NAME"N1"AS"N2"'), (NAME, 'NAME"NONE"AS"N3"'), (COPY, 'COPY"C1"TO"C2"'),
              (COPY, 'COPY"NONE"TO"C3"'), (FILES, 'FILES'), (FILES, 'FILES"N2"'), (FILES, 'FILES"NONE"'), (FILES, 'LFILES"N2"'), (FIELD, "FIELD#1,4 AS A$"),
              (FIELD, "FIELD#1,2 AS A$,2 AS B$"), (LSET, 'LSET A$="ab"'), (RSET, 'RSET A$="ab"'), (DSKO, "DSKO$ 0,700"), (SAVE, 'SAVE"S1"')]


def program():
    lines = ["10 CLEAR 800,&HBFFF:DEFINT A-Z:ON ERROR GOTO 900", '20 READ A$:IF A$="E" THEN 40',
             '30 A!=VAL("&H"+A$):READ N:FOR I=0 TO N-1:READ B$:POKE A!+I,VAL("&H"+B$):NEXT:GOTO 20', "40 DEFUSR=&HC060:DEFUSR1=&HC080",
             '50 FOR I=1 TO 3:OPEN MID$("K1N1C1",I*2-1,2) FOR OUTPUT AS#1:PRINT#1,"X":CLOSE:NEXT', '60 OPEN "R1" AS#1 LEN=4:FIELD#1,4 AS A$']
    for k, (hook, text) in enumerate(STATEMENTS):
        lines += [f"{100 + 10 * k} E=0:Q=0:POKE &HC0C0,&H{hook & 255:X}:POKE &HC0C1,&H{hook >> 8:X}:POKE &HC0F0,0:POKE &HC0F1,0:X=USR(0)",
                  f"{102 + 10 * k} {text}:Q=1", f"{104 + 10 * k} K={k}:GOSUB 800"]
    lines += ["790 CLOSE:END", '800 X=USR1(0):LPRINT "@";K;PEEK(&HC0F1);PEEK(&HC0F0);E;Q:RETURN', "900 E=ERR:RESUME NEXT"]
    for k, (at, text) in enumerate(CODE.items()):
        lines.append(f"{1000 + k} DATA {at:X},{len(text.split())}," + ",".join(text.split()))
    return "\n".join([*lines, "1010 DATA E", ""])


def answers(machines):
    got = {}
    for m, a in basrun.run(program(), machines, {}, 110).items():
        rows = {int(r[0]): r[1:] for r in (x.split("@")[1].split() for x in a.printer if "@" in x)}
        got[m] = [f"{text}: " + ("hook {}, back {}, error {}, went on {}".format(*rows[k]) if k in rows else "no answer") for k, (_, text) in enumerate(STATEMENTS)]
    return got


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = answers(machines)
    if record:
        bad = [f"{m}: {a}  /  {b}" for m in machines for a, b in zip(got[machines[0]], got[m]) if a != b or "no answer" in b]
        if bad:
            print(*bad, "REFUSED: no answer, or the originals differ", sep="\n")
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/stmtcall_probe.py --record\n# the same on: " + ", ".join(machines) + "\n" + "\n".join(got[machines[0]]) + "\n")
        print(open(OUT).read())
        return 0
    want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
    bad = [f"{m}: want {w}, got {g}" for m in machines for w, g in zip(want, got[m]) if w != g]
    total = len(want) * len(machines)
    print(*bad, f"stmtcall: {total - len(bad)} of {total} as the originals", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
