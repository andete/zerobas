#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a printer gets in the kanji mode: the text in the code of a kanji printer.

After `CALL KANJI0` each statement below runs in a program, and the bytes that reach the printer are taken from openMSX's printer log. The
marks between them go to the printer port directly. `dos`: MSX-DOS after `CALL SYSTEM`, a file copied to PRN and one shown with CTRL+P on.
The four originals answer the same; their answers are in evidence/kanjiprint_probe.out.

    python3 evidence/kanjiprint_probe.py --record              the four originals; refuses when they differ
    python3 evidence/kanjiprint_probe.py --check MACHINE ...   ours against that
    python3 evidence/kanjiprint_probe.py MACHINE ...           only the rows where a machine differs

CLEAN-ROOM: our own BASIC programs and a routine of ours that calls the published LPTOUT ($00A5); the printer's bytes; the published cells
$F415, $F417, $F418 and five published hooks, whose first byte is set to a RET.
"""
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "probes/lib"), str(ROOT / "evidence")]
import basrun  # noqa: E402
import kanjikeys_probe  # noqa: E402
import msxrun  # noqa: E402
import omsx_repl  # noqa: E402

REFS = ["Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "Panasonic_FS-A1FX"]
OUT = ROOT / "evidence/kanjiprint_probe.out"
# A from $D100, the other registers fixed; LPTOUT; then F, A, B..L to $D102 (9100 shows them as <...>)
CODE = ("3A 00 D1 01 34 12 11 78 56 21 BC 9A DD 21 11 11 FD 21 22 22 CD A5 00 22 06 D1 F5 E1 22 02 D1 ED 43 04 D1 ED 53 08 D1 C9 00 00").split()
TESTS = {
    "text and codes": [
        'LPRINT"AB";',
        'LPRINT"A";"B"',
        'LPRINT"A";:LPRINT"B";',
        'LPRINT CHR$(136);CHR$(159);',
        'LPRINT CHR$(136);',
        'LPRINT CHR$(159);',
        'LPRINT CHR$(136);"!";',
        'LPRINT CHR$(136):LPRINT CHR$(159)',
        'LPRINT CHR$(&HB1);CHR$(&HDF);CHR$(&HA0);CHR$(&HFD);CHR$(&HFF);CHR$(&H80);"x";',
        'LPRINT CHR$(&HF0);"A";CHR$(&HEB);CHR$(&H40);',
        'LPRINT CHR$(&H81);CHR$(&H40);CHR$(&H82);CHR$(&HA0);CHR$(&HEA);CHR$(&HA4);',
        'LPRINT CHR$(&H88);CHR$(&H7F);CHR$(&H88);CHR$(&HFD);"x";',
        'LPRINT CHR$(1);"A";CHR$(1);"Bc";CHR$(1);"a";',
        'LPRINT CHR$(9);"x";',
        'LPRINT"ab";CHR$(9);"x"',
        'LPRINT"ab","c"',
        'LPRINT TAB(5);"c"',
        'LPRINT"a";TAB(5);"c";SPC(2);"d"',
        'LPRINT USING"##.#";1.5',
        'LPRINT 12;-3',
        'LPRINT',
        'LPRINT""',
        'LPRINT"";',
        'LPRINT CHR$(13);"x";CHR$(10);"y";',
        'LPRINT CHR$(27);"K";CHR$(27);"H";"x";',
        'LPRINT CHR$(12);"x";',
        'LPRINT CHR$(127);"x";',
        'OPEN"LPT:"FOR OUTPUT AS#1:PRINT#1,"AB":CLOSE',
    ],
    "places and modes": [
        'LPRINT STRING$(100,"a");',
        'LPRINT:LPRINT"abc";:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'LPRINT CHR$(136);CHR$(159);:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'LPRINT CHR$(136);:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT CHR$(159)',
        'LPRINT CHR$(1);"A";:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'LPRINT CHR$(27);"A";:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'LPRINT CHR$(136);CHR$(159);TAB(6);"x"',
        'LPRINT CHR$(136);CHR$(159);CHR$(9);"x"',
        'LPRINT CHR$(136);CHR$(159),"x"',
        'LPRINT CHR$(1);CHR$(136);CHR$(159);CHR$(1);CHR$(97)',
        'LPRINT CHR$(136);CHR$(1);"A"',
        'LPRINT CHR$(136);CHR$(9);"A"',
        'LPRINT CHR$(136);CHR$(27);"A"',
        'LPRINT"A";:CALL ANK:LPRINT"B":LPRINT"C":CALL KANJI0',
        'LPRINT CHR$(136);:CALL ANK:LPRINT CHR$(159):CALL KANJI0:LPRINT CHR$(159)',
        'LPRINT"A";:CALL KANJI0:LPRINT"B"',
        'LPRINT CHR$(136);:CALL KANJI0:LPRINT CHR$(159)',
        'LPRINT"A";:CALL CLS:LPRINT"B"',
        'LPRINT"A";:SCREEN 0:LPRINT"B"',
        'LPRINT"A";:SCREEN 5:LPRINT"B":SCREEN 0',
        'CALL KANJI1:LPRINT"A"',
        'CALL KANJI2:LPRINT"A"',
        'CALL KANJI3:LPRINT"A":CALL KANJI0',
        'POKE &HF418,1:LPRINT"AB";CHR$(136);CHR$(159);CHR$(1);"A";CHR$(9);"x":POKE &HF418,0',
        'LPRINT"A";:POKE &HF418,1:LPRINT"B":POKE &HF418,0:LPRINT"C"',
        'POKE &HF417,1:LPRINT"AB";CHR$(136);CHR$(159);CHR$(1);"A";CHR$(177):POKE &HF417,0',
        'POKE &HF415,0:LPRINT"ab";:M$=STR$(PEEK(&HF415)):GOSUB 9000:LPRINT',
    ],
    "control codes": [
        'LPRINT CHR$(0);:LPRINT"x";CHR$(0);"y"',
        'LPRINT CHR$(2);:LPRINT"x";CHR$(2);"y"',
        'LPRINT CHR$(3);:LPRINT"x";CHR$(3);"y"',
        'LPRINT CHR$(4);:LPRINT"x";CHR$(4);"y"',
        'LPRINT CHR$(5);:LPRINT"x";CHR$(5);"y"',
        'LPRINT CHR$(6);:LPRINT"x";CHR$(6);"y"',
        'LPRINT CHR$(7);:LPRINT"x";CHR$(7);"y"',
        'LPRINT CHR$(8);:LPRINT"x";CHR$(8);"y"',
        'LPRINT CHR$(10);:LPRINT"x";CHR$(10);"y"',
        'LPRINT CHR$(11);:LPRINT"x";CHR$(11);"y"',
        'LPRINT CHR$(12);:LPRINT"x";CHR$(12);"y"',
        'LPRINT CHR$(13);:LPRINT"x";CHR$(13);"y"',
        'LPRINT CHR$(14);:LPRINT"x";CHR$(14);"y"',
        'LPRINT CHR$(15);:LPRINT"x";CHR$(15);"y"',
        'LPRINT CHR$(16);:LPRINT"x";CHR$(16);"y"',
        'LPRINT CHR$(17);:LPRINT"x";CHR$(17);"y"',
        'LPRINT CHR$(18);:LPRINT"x";CHR$(18);"y"',
        'LPRINT CHR$(19);:LPRINT"x";CHR$(19);"y"',
        'LPRINT CHR$(20);:LPRINT"x";CHR$(20);"y"',
        'LPRINT CHR$(21);:LPRINT"x";CHR$(21);"y"',
        'LPRINT CHR$(22);:LPRINT"x";CHR$(22);"y"',
        'LPRINT CHR$(23);:LPRINT"x";CHR$(23);"y"',
        'LPRINT CHR$(24);:LPRINT"x";CHR$(24);"y"',
        'LPRINT CHR$(25);:LPRINT"x";CHR$(25);"y"',
        'LPRINT CHR$(26);:LPRINT"x";CHR$(26);"y"',
        'LPRINT CHR$(27);:LPRINT"x";CHR$(27);"y"',
        'LPRINT CHR$(28);:LPRINT"x";CHR$(28);"y"',
        'LPRINT CHR$(29);:LPRINT"x";CHR$(29);"y"',
        'LPRINT CHR$(30);:LPRINT"x";CHR$(30);"y"',
        'LPRINT CHR$(31);:LPRINT"x";CHR$(31);"y"',
    ],
    "ANK, hooks": [
        'CALL ANK:M$="k":GOSUB 9000:CALL KANJI0:M$="r":GOSUB 9000:LPRINT"A"',
        'CALL ANK:CALL ANK:CALL KANJI0',
        'LPRINT"A";:CALL ANK:CALL KANJI0:LPRINT"B"',
        'LPRINT"A";CHR$(13);:CALL ANK:CALL KANJI0',
        'CALL ANK:LPRINT"ab";:CALL KANJI0:M$="k":GOSUB 9000:LPRINT"c"',
        'CALL ANK:POKE &HF418,1:LPRINT"A";CHR$(9);"x";CHR$(1);"A":POKE &HF418,0:CALL KANJI0',
        'CALL ANK:LPRINT:LPRINT CHR$(1);"A";:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT:CALL KANJI0',
        'Q=PEEK(&HFFB6):POKE &HFFB6,&HC9:LPRINT"AB":POKE &HFFB6,Q',
        'Q=PEEK(&HFFBB):POKE &HFFBB,&HC9:LPRINT"AB":POKE &HFFBB,Q',
        'Q=PEEK(&HFEE4):POKE &HFEE4,&HC9:LPRINT"AB":POKE &HFEE4,Q',
        'Q=PEEK(&HFF84):POKE &HFF84,&HC9:LPRINT"AB":POKE &HFF84,Q',
    ],
    "LPTOUT by itself": [
        'FOR I=0 TO 41:READ A$:POKE &HD000+I,VAL("&H"+A$):NEXT:DEFUSR=&HD000',
        'POKE &HD100,65:Z=USR(0):GOSUB 9100',
        'POKE &HD100,65:Z=USR(0):GOSUB 9100',
        'POKE &HD100,136:Z=USR(0):GOSUB 9100',
        'POKE &HD100,159:Z=USR(0):GOSUB 9100',
        'POKE &HD100,27:Z=USR(0):GOSUB 9100',
        'POKE &HD100,200:Z=USR(0):GOSUB 9100',
        'POKE &HD100,13:Z=USR(0):GOSUB 9100',
        'POKE &HD100,13:Z=USR(0):GOSUB 9100',
        'POKE &HF418,1:POKE &HD100,65:Z=USR(0):GOSUB 9100:POKE &HF418,0',
        'POKE &HD02C,1:POKE &HD100,136:Z=USR(0):GOSUB 9100',
        'LPRINT"A";:CLEAR 1000:LPRINT"B"',
        'LPRINT"A";:CLEAR 1000:CALL KANJI0:LPRINT"B"',
    ],
    "odd bytes": [
        'CALL ANK:LPRINT"abc";:M$=STR$(LPOS(0)):GOSUB 9000:CALL ANK:M$=STR$(LPOS(0)):GOSUB 9000:CALL KANJI0:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'LPRINT"abc";:CALL ANK:M$=STR$(LPOS(0)):GOSUB 9000:CALL KANJI0',
        'LPRINT CHR$(13);:LPRINT"abc";:CALL KANJI1:M$=STR$(LPOS(0)):GOSUB 9000:CALL KANJI0:LPRINT',
        'LPRINT"a";:CALL KANJI0:M$=STR$(LPOS(0)):GOSUB 9000:LPRINT',
        'POKE &HF418,1:LPRINT"a";CHR$(136):POKE &HF418,0:LPRINT CHR$(159)',
        'LPRINT CHR$(136);:POKE &HF418,1:LPRINT CHR$(159);:POKE &HF418,0:LPRINT CHR$(159)',
        'LPRINT CHR$(&H81);CHR$(&H21);CHR$(&H81);CHR$(&H3F);CHR$(&H81);CHR$(&H7E);CHR$(&H81);CHR$(&H7F);CHR$(&H81);CHR$(&H80);CHR$(&H81);CHR$(&H9E);CHR$(&H81);CHR$(&H9F);CHR$(&H81);CHR$(&HFC);CHR$(&H81);CHR$(&HFF)',
        'LPRINT CHR$(&H9F);CHR$(&H21);CHR$(&H9F);CHR$(&HFF);CHR$(&HE0);CHR$(&H40);CHR$(&HE0);CHR$(&HFF);CHR$(&HEF);CHR$(&H9F);CHR$(&HFC);CHR$(&H40);CHR$(&HFC);CHR$(&HFF);CHR$(&HF9);CHR$(0)',
        'FOR I=&H7F TO &H81:LPRINT CHR$(I);"@";:NEXT:FOR I=&H9E TO &HA1:LPRINT CHR$(I);"@";:NEXT:FOR I=&HDF TO &HE1:LPRINT CHR$(I);"@";:NEXT:FOR I=&HFA TO &HFF:LPRINT CHR$(I);"@";:NEXT:LPRINT',
    ],
}
FILE = b"AB\x88\x9f\xb1\tx\r\n12\r\n"


def program(tests):
    p = ["10 CLEAR 1000,&HD000:DEFINT A-Z:MAXFILES=2", "20 CALL KANJI0"]
    for i, t in enumerate(tests):
        p += [f'{100 + 5 * i} M$="#{i}:":GOSUB 9000', f"{101 + 5 * i} {t}"]
    return p + [f'{100 + 5 * len(tests)} M$="#{len(tests)}:":GOSUB 9000:CALL ANK:END',
                "9000 FOR Z=1 TO LEN(M$):OUT &H91,ASC(MID$(M$,Z,1)):OUT &H90,0:OUT &H90,1:NEXT:RETURN",
                '9100 M$="":FOR Z=2 TO 9:M$=M$+RIGHT$("0"+HEX$(PEEK(&HD100+Z)),2):NEXT:M$="<"+M$+">":GOSUB 9000:RETURN',
                "9200 DATA " + ",".join(CODE)]


def carry(m):
    """LPTOUT's registers; of F only the carry, which is all that is published."""
    regs = bytes.fromhex(m[1]).decode()
    return f"<Cy {int(regs[:2], 16) & 1} {regs[2:]}>"


def basic(machine, tests):
    disk = msxrun.disk({"AUTOEXEC.BAS": basrun.START, "PROGRAM.BAS": "\n".join(program(tests))})
    b, rows = msxrun.session(machine, [], disks={"a": disk}, limit=150, silent=8).printer, []
    for i, t in enumerate(tests):
        x, y = b.find(b"#%d:" % i), b.find(b"#%d:" % (i + 1))
        got = b[x + len(b"#%d:" % i):y] if x >= 0 <= y else None
        rows.append("no answer" if got is None else re.sub(r"3c((?: [0-9a-f]{2}){16}) 3e", carry, got.hex(" ")))
    return rows


def dos(machine):
    s, t = omsx_repl.key_proc(), 0.0
    for wait, x in [(14, ""), (4, ""), (4, "BASIC"), (5, ""), (3, "CALLKANJI0"), (3, "CALLSYSTEM"), (7, "COPY X.TXT PRN"), (6, "\x10TYPE X.TXT"), (5, "\x0e")]:
        t += wait
        s += f"\nafter time {t} {{{kanjikeys_probe.typed(x + chr(13))}}}"
    s += f"\nafter time {t + 4} {{close $::out; exit}}\n"
    disk = msxrun.disk({"X.TXT": FILE}, base=str(ROOT / "build/zerobas-dos-720k.dsk"))
    return [msxrun.start(machine, s, disks={"a": disk}, timeout=100).printer.hex(" ") or "nothing"]


def ask(machines):
    jobs = [(m, n) for m in machines for n in [*TESTS, "dos"]]
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip(jobs, ex.map(lambda j: dos(j[0]) if j[1] == "dos" else basic(j[0], TESTS[j[1]]), jobs)))
    names = [(n, i, t) for n in TESTS for i, t in enumerate(TESTS[n])] + [("dos", 0, "MSX-DOS")]
    return {m: {f"{n}: {t}": got[m, n][i] for n, i, t in names} for m in machines}


def main():
    record = "--record" in sys.argv
    machines = REFS if record else [a for a in sys.argv[1:] if not a.startswith("--")]
    got = ask(machines)
    if record:
        first = got[REFS[0]]
        bad = [k for k in first if first[k] == "no answer" or any(got[m][k] != first[k] for m in REFS)]
        for k in bad:
            print("not the same:", k, *(got[m][k] for m in REFS), sep="\n   ")
        if not bad:
            OUT.write_text("# command: python3 evidence/kanjiprint_probe.py --record\n# " + ", ".join(REFS) + "\n"
                           + "".join(f"{k}\n    {v}\n" for k, v in first.items()))
            print(f"{len(first)} rows recorded")
        return 1 if bad else 0
    lines = OUT.read_text().split("\n")[2:]
    want, bad = dict(zip(lines[::2], (x.strip() for x in lines[1::2]))), 0
    for m in machines:
        wrong = [k for k in got[m] if got[m][k] != want.get(k)]
        bad += len(wrong)
        for k in wrong[:12]:
            print(f"{m}, {k}\n   original {want.get(k)}\n   here     {got[m][k]}")
        print(f"{m}: {len(got[m]) - len(wrong)} of {len(got[m])} rows as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
