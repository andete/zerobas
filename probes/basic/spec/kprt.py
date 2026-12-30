#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of PRINT, LPRINT and KEY (docs/keywords/; docs/spec-method.md §3a): one BASIC program a word, from a disk's AUTOEXEC.BAS or a tape, with
ON ERROR. Each case starts on an empty screen, SCREEN 0 and WIDTH 40 without the function keys, whose texts are a1 to a10. What is kept: the error, V (-1 before),
POS(0), CSRLIN, LPOS(0), what went to the printer, and the screen: the first rows as they are in video memory, for KEY also the last row and the keys' own texts.

    python3 probes/basic/spec/kprt.py [WORD]     both machines, into scratch/KPR_run1.out, and where they differ

Clean room: our own BASIC and a routine of our own that calls the published LDIRMV and LPTOUT; the printer out.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402
import kauto  # noqa: E402  (its run files: a `# command:` line and JSON)
import kstop  # noqa: E402

RUN = "KPR_run1.out"
MACHINES = kstop.MACHINES
BYTES = ["255", "255.9", "256", "-1", "-.9", "32767", "32768", "-32768", "-32769", '"A"', "A$", "1/0", "A%"]
NUMBERS = ["5", "-5", "0", "1.5", "-.5", ".001", ".01", "123456", "1E20", "1E-20", "123456789012345", "1234567.89", "A", "A%", "1/3", "1!/3", "&HFF", "-32768", "1E13", "1E14", "1E15", "&B101"]
ITEMS = [("value", f"PRINT{x}") for x in NUMBERS] + [("value", x) for x in ('PRINT"ABC"', "PRINTA$", 'PRINT""', "PRINT", 'PRINT"A"+"B"', "PRINT1+2", 'PRINT"A"="A"', "?5", 'PRINT"UNCLOSED')]
JOIN = [("join", x) for x in ("PRINT1;2", 'PRINT"A";"B"', 'PRINT"A""B"', "PRINT1A$", "PRINTA$1", "PRINTA$A", 'PRINT"A";', 'PRINT"A";:PRINT"B"', "PRINT;", "PRINT;;5", 'PRINT"A";;"B"', "PRINT5;", 'PRINT"A"TAB(9)"B"',
                              'PRINT"A"SPC(3)"B"', 'PRINT(1)(2)', "PRINT1-2", "PRINT1;-2", "PRINT-1;-2")]
ZONE = [("zone", x) for x in ('PRINT"A","B"', 'PRINT"A","B","C"', 'PRINT"A",', 'PRINT"A",:PRINT"B"', 'PRINT,"A"', 'PRINT,,"A"', 'PRINT,,,"A"', 'PRINT"ABCDEFGHIJKLM","B"', 'PRINT"ABCDEFGHIJKLMN","B"',
                              "PRINT1,2,3", 'WIDTH20:PRINT"A","B"', 'WIDTH28:PRINT"A","B"', 'WIDTH29:PRINT"A","B","C"', 'WIDTH14:PRINT"A","B"', 'WIDTH13:PRINT"A","B"', 'WIDTH5:PRINT"A","B"', 'PRINT"A",;"B"')]
PLACE = [("place", x) for x in ('PRINTTAB(5)"A"', 'PRINTTAB(0)"A"', 'PRINT"ABCDEF"TAB(3)"X"', 'PRINT"ABC"TAB(3)"X"', 'PRINTTAB(39)"A"', 'PRINTTAB(40)"A"', 'PRINTTAB(45)"A"', 'PRINTTAB(90)"A"', "PRINTTAB(5)", "PRINTSPC(5)",
                                'PRINTSPC(5);"A"', 'PRINTSPC(45)"A"', 'PRINTTAB(5.9)"A"', 'PRINTSPC(2.9)"A"', "PRINTTAB(3)TAB(6)5", 'PRINT"AB";:PRINTTAB(5)"X"', 'WIDTH20:PRINTTAB(25)"A"', 'WIDTH20:PRINTSPC(25)"A"',
                                'PRINT"AB";:CLS:PRINTTAB(5)"X"')]
WRAP = [("wrap", x) for x in ("PRINTSTRING$(45,65)", "PRINTSTRING$(40,65)", "PRINTSTRING$(39,65);12", "PRINTSTRING$(37,65);12", "PRINTSTRING$(36,65);12", "PRINTSTRING$(38,65);5", "WIDTH5:PRINT12345", "WIDTH5:PRINT123",
                              'WIDTH5:PRINT"ABCDEFG"', "WIDTH5:PRINT1234567", "PRINTSTRING$(40,65);:PRINT5", "PRINTSTRING$(38,65);-5", "LOCATE0,3:PRINT5;:LOCATE0,23:PRINT:PRINT")]
NUMBER = [("number", f'PRINTTAB({x})"A"') for x in BYTES if x not in ("255", "255.9")] + [("number", f'PRINTSPC({x})"A"') for x in BYTES if x not in ("255", "255.9")]
FORM = [("form", x) for x in ("PRINT)", "PRINT1)", "PRINT(1", "PRINT*2", "PRINT=1", "PRINT1+", "PRINTTAB()", "PRINTTAB", "PRINTTAB(1", "PRINTSPC()", "X=TAB(5)", "X=SPC(5)", 'PRINT"A"+1', "PRINT1;*", "PRINT1,2)", "PRINT#",
                              'PRINT"A":X', "PRINT1'5", 'PRINT"A"+TAB(3)', "PRINT#1", "PRINT#0,5", "PRINT TO")]
FIELDS = ["###", "##.##", "+###", "###-", "**###", "$$###", "**$###", "#####,", "##.##^^^^", "#", ".##", "###.", "+.##", "-###", "##,##", "X#Y", "##-+", "+##-", "**", "$$", "**.#", "$$.##", "#.###^^^^", "##^^", "##^^^^^", "+#.#^^^^",
          "#.#^^^^-", "###%", "#,###.##", "**,", "**#,.#"]
VALUES = ["42", "-42", "0", "3.14159", ".005", "123.456", "12345", "-.5", "1E10", "99.995"]
USING = [("using", f'PRINTUSING"{f}";{v}') for i, f in enumerate(FIELDS) for v in [VALUES[(i + k) % len(VALUES)] for k in (0, 1, 3, 6)]] \
    + [("using", f'PRINTUSING"{f}";{v}') for f, v in (("#^^^^", "5"), (".##^^^^", "5"), ("#^^^^", "2"), ("**#^^^^", "0"), ("**##^^^^", "42"), ("$$#^^^^", "42"), ("##.#^^^^", "-.001"), ("#.##^^^^", "-3"), ("#.##", "-.001"),
                                                      ("##", "-.4"), ("$$#,###.##", "1234.5"), ("**$#,###", "-1234.5"), (".#", ".95"), (".#", "-.5"), ("#.#", "-.5"), ("#,", "1234"), ("+", "5"), ("#+", "-5"), ("+$$#", "5"), ("+**#", "5"))]
UTEXT = [("text", f'PRINTUSING"{f}";{v}') for f in ("!", "&", "\\\\", "\\ \\", "\\   \\", "[!]", "<&>", "!!") for v in ('"ABC"', '""', '"ABCDEF"')] \
    + [("text", x) for x in ('PRINTUSING"!";"AB";"CD"', 'PRINTUSING"!-&";"AB";"CD";"EF"', 'PRINTUSING"#!";5;"AB"', 'PRINTUSING"## ";1;2;3', 'PRINTUSING"##";1,2', 'PRINTUSING"##";1;', 'PRINTUSING"##";1;:PRINT"X"',
                             'PRINTUSING"_##";5', 'PRINTUSING"_!!";"A"', 'PRINTUSING"\\ X";5', 'PRINT"T:";USING"##";5', 'PRINT1;USING"##";5', "PRINTUSINGA$;5", 'PRINTUSING"#"+"#";5', 'PRINTUSING"A#B#C";1', 'PRINTUSING"A#B#C";1;2;3')]
UFORM = [("bad", x) for x in ("PRINTUSING", 'PRINTUSING"##"', 'PRINTUSING"##";', 'PRINTUSING"##",5', "PRINTUSING5;5", 'PRINTUSING"";5', 'PRINTUSING"abc";5', 'PRINTUSING"AB##";', 'PRINTUSING"!";5', 'PRINTUSING"!";1/0',
                              'PRINTUSING"##";"A"', 'PRINTUSING"##";1X', 'PRINTUSING"##";1/0', "PRINTUSINGSTRING$(24,35);5", "PRINTUSINGSTRING$(25,35);5", 'PRINTUSING"##";1;"A"', 'PRINTUSING"##"5', 'PRINTUSING"##";1USING"#";2')]
SAME = [t for t in ITEMS + JOIN + ZONE + PLACE + FORM[:16] if "WIDTH" not in t[1] and "CLS" not in t[1] and "?" not in t[1] and "SPC(45)" not in t[1]]
CASES = {
    "PRINT": ITEMS + JOIN + ZONE + PLACE + WRAP + NUMBER + FORM + USING + UTEXT + UFORM,
    "LPRINT": [(law, s.replace("PRINT", "LPRINT")) for law, s in SAME] + [("line", x) for x in (
        "LPRINTSTRING$(200,65);12", "LPRINTSTRING$(200,65),5", "LPRINTSTRING$(223,65),5", "LPRINTSTRING$(224,65),5", "LPRINTSTRING$(237,65),5", "LPRINTSTRING$(238,65),5", "LPRINTSTRING$(250,65),5",
        "LPRINTSTRING$(250,65);12345", "LPRINTSTRING$(253,65);5", "WIDTH5:LPRINT12345;1234567", 'LPRINT"A";:PRINT"B";:LPRINT"C"', 'LPRINT"A";:V=LPOS(0)', 'LPRINT"A";1/0', 'LPRINT"A";:X=1/0', 'LPRINT"A"CHR$(9)"B"',
        'LPRINT"A"CHR$(7)"B",5', "LPRINTTAB(250)5")]
    + [("using", x) for x in ('LPRINTUSING"##.#";3.14159', 'LPRINTUSING"!";"ABC"', 'LPRINTUSING"## ";1;2;3', 'LPRINTUSING"##"', 'LPRINT"T:";USING"**##";5', 'LPRINTUSING"abc";5')],
    "KEY": [("text", x) for x in ('KEY1,"HELLO"', 'KEY10,"HELLO"', 'KEY5,""', 'KEY1,"1234567890ABCDE"', 'KEY1,"1234567890ABCDEFG"', 'KEY10,"1234567890ABCDEFG"', "KEY1,STRING$(200,88)", 'KEY2,"A"+CHR$(13)', 'KEY2,CHR$(1)+"A"',
                                  'KEY1,"AB"+CHR$(0)+"CD"', "KEY3,CHR$(0)", 'KEY1,"HELLO":KEY1,"AB"+CHR$(0)+"CD"', 'KEY1,"HELLO":KEY1,"AB"', 'KEY1.9,"X"', "KEYA%,A$", 'KEY1,"X":KEY1,"Y"', 'KEYON:KEY1,"HELLO"', 'KEYON:KEY6,"HELLO"', 'KEY1,"A"+"B"', 'KEY1,"X":KEYLIST')]
    + [("number", f'KEY{x},"X"') for x in ("0", "10.9", "11", ".9", *BYTES)]
    + [("line", x) for x in ("KEYON", "KEYON:KEYOFF", "KEYON:CLS", "KEYON:KEYON", "KEYOFF", "KEYON:WIDTH39", "KEYON:WIDTH32", "KEYON:WIDTH29", "KEYON:WIDTH20", "KEYON:WIDTH14", "KEYON:WIDTH13", "KEYON:WIDTH10", "KEYON:WIDTH9",
                             "KEYON:WIDTH5", "KEYON:WIDTH1", "KEYON:SCREEN1:SCREEN0", 'KEY1,"ABCDEFGHIJ":KEYON', 'KEY5,"ABCDEFGHIJ":KEYON', 'KEY1,"A"+CHR$(13)+"B":KEYON', 'KEY1,CHR$(1)+"AB":KEYON', 'KEY1,"":KEYON',
                             "SCREEN2:KEYON:SCREEN0", "SCREEN2:KEYOFF:SCREEN0", "KEYON:LOCATE0,22:PRINT5", "LOCATE0,23:KEYON:PRINT5")]
    + [("list", x) for x in ("KEYLIST", 'KEY1,"A"+CHR$(13)+"B":KEYLIST', 'KEY1,"1234567890ABCDE":KEYLIST', "WIDTH10:KEYLIST", 'PRINT"A";:KEYLIST', "KEYON:KEYLIST", 'KEY1,"":KEYLIST', 'KEY1,CHR$(127)+CHR$(200)+CHR$(31):KEYLIST')]
    + [("form", x) for x in ("KEY", "KEY1", "KEY1,", "KEY1,5", 'KEY,"A"', "KEYLIST1", "KEYON1", "KEYOFF1", 'KEY"A","B"', 'KEY1,"A","B"', 'KEY1"A"', "KEY=1", "KEY(1)", "KEYSTOP", 'KEY(1),"A"', "KEYLIST,1")]
    + [("order", x) for x in ("KEY11,1/0", "KEY0,5", 'KEY300,"A"+1', 'KEY1,1/0', "KEY1/0,1/0")],
}
OUTPUTS = ["err", "value", "place", "printer", "screen"]
AREAS = {"PRINT": [(0, 0, 160)], "LPRINT": [(0, 0, 40)], "KEY": [(0, 0, 440), (0, 920, 40), (1, 0xF87F, 160)]}      # (0: video memory, 1: memory), address, length


def routine(word):
    """at $D000: the word's areas as one line of hex digits to the printer"""
    lo = lambda x: [x % 256, x // 256]
    code, at = [], 0xD200
    for kind, a, n in AREAS[word]:
        code += [0x21, *lo(a), 0x11, *lo(at), 0x01, *lo(n)] + ([0xED, 0xB0] if kind else [0xCD, 0x59, 0x00])
        at += n
    n = at - 0xD200
    code += [0x21, 0x00, 0xD2, 0x01, *lo(n)]
    loop, digit = 0xD000 + len(code), 0xD000 + len(code) + 30
    code += [0x7E, 0x0F, 0x0F, 0x0F, 0x0F, 0xCD, *lo(digit), 0x7E, 0xCD, *lo(digit), 0x23, 0x0B, 0x78, 0xB1, 0xC2, *lo(loop), 0x3E, 13, 0xCD, 0xA5, 0, 0x3E, 10, 0xCD, 0xA5, 0, 0xC9]
    code += [0] * (digit - 0xD000 - len(code)) + [0xE6, 15, 0xFE, 10, 0xDE, 0x69, 0x27, 0xC3, 0xA5, 0]
    return code


def program(word, part):
    """the BASIC program of one part of a word's cases"""
    code = routine(word)
    out = [f"10 CLEAR900,&HCFFF:DEFUSR=&HD000:FORI=0TO{len(code) - 1}:READA:POKE&HD000+I,A:NEXT:GOTO100", "60 ONERRORGOTO90:SCREEN0:WIDTH40:KEYOFF:CLS:LPRINT:LPRINT\"~~\":PRINT:CLS"]
    if word == "KEY":
        out.append("62 " + ":".join(f'KEY{i},"a{i}"' for i in range(1, 11)))
    out += ['65 E=0:V=-1:A$="AB":A=5:A%=3:LOCATE0,0:RETURN', "70 X=POS(0):Y=CSRLIN:Z=LPOS(0):LPRINT\"~|\";E;V;X;Y;Z:Z=USR(0):RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        out += [f"{100 + 5 * i} GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"]
    out.append(f'{100 + 5 * len(part)} SCREEN0:WIDTH40:KEYOFF:LPRINT"~~":CLS:END')
    return out + [f"{9000 + i} DATA " + ",".join(map(str, code[i:i + 20])) for i in range(0, len(code), 20)]


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110)
    blocks, rows = [], None
    for line in a.printer:
        if line == "~~":
            blocks.append([])
        elif blocks:
            blocks[-1].append(line)
    out, n = [], sum(x[2] for x in AREAS[word])
    for b in blocks[:-1]:
        i = next((i for i, x in enumerate(b) if "~|" in x), None)
        if i is None or len(b[i + 1]) != 2 * n:
            raise SystemExit(f"kprt: {who} {word} case {len(out)}: {b[:4]}")
        last, rest = b[i].split("~|")
        e, v, *place = [float(x) for x in rest.split()]
        out.append({"err": int(e), "value": v, "place": [int(x) for x in place], "printer": [*b[:i], last], "screen": bytes.fromhex(b[i + 1]).decode("latin-1")})
    if a.error or len(out) != len(part):
        raise SystemExit(f"kprt: {who} {word}: {len(out)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(out)] if len(out) < len(part) else ''}")
    return out


def everything(whos):
    jobs = [(w, k, CASES[k][i:i + 40]) for w in whos for k in CASES for i in range(0, len(CASES[k]), 40)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, __file__)
    return live


def load(run=RUN):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"KPR {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def shown(word, x):
    rows = [x["screen"][i:i + 40].rstrip(" \0") for i in range(0, len(x["screen"]) - (160 if word == "KEY" else 0), 40)]
    while rows and not rows[-1]:
        rows.pop()
    keys = [k.rstrip("\0") for k in (x["screen"][480 + i:496 + i] for i in range(0, 160, 16))] if word == "KEY" else []
    return f"{x['err']:2d} {x['value']:g} {x['place']} {x['printer'] if x['printer'] != [''] else ''} {rows}" + (f" {[(i, k) for i, k in enumerate(keys, 1) if k != f'a{i}']}" if keys else "")


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} {s:40s} {shown(k, a)}" + ("" if a == b else f"   << zerobas {shown(k, b)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
