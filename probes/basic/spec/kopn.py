#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of OPEN and CLOSE, with PRINT # and INPUT # (docs/keywords; docs/spec-method.md §3a): BASIC programs with ON ERROR on a disk with our own small
files. MAXFILES is 8. Each case starts with no file open and A$ = B$ = V$ = "". An @ in a file's name stands for two letters of each case's own; the files of COPIES
are there when a case names them. What is kept: the errors, V (-1 before), V$, A$ and B$, and the case's own files on the disk afterwards, name and contents.

    python3 probes/basic/spec/kopn.py [WORD ...]     both machines, into scratch/KON_run1.out, and where they differ

Clean room: our own BASIC, our own files, and the mode and device bytes of a file's block, which docs/keywords/OPEN.md describes; the printer out.
"""
import re
import sys

import kfil
import kgfx
from kgfx import basrun, kauto, os  # noqa: F401

RUN = "KON_run1.out"
PART = 25
MACHINES = kfil.MACHINES
WORDS = kfil.WORDS
FILES = {"T": kfil.FILES["T"], "I": b' 12 ,"a,b" ,x y \r\n&H10\r\n-1.5E2 7\r\n\r\n"un\r\nabc,\r\nlast'}
COPIES = {"C": b"ABCDE", "E": b"ONE\r\n\x1a", "K": b"k" * 256, "L": b"l" * 300, "M": b"AB\x1aCD", "Z": b"", "Y": b"y" * 255 + b"\x1a", "X": b"x" * 256 + b"\x1a", "N": b"n" * 10 + b"\x1a" + b"n" * 300, "U": b"u" * 300 + b"\x1a" + b"u" * 60}
IN, OUT, RND = 'OPEN"T"FORINPUTAS#1', 'OPEN"@W"FOROUTPUTAS#1', 'OPEN"@C"AS#1'
READ = 'OPEN"I"FORINPUTAS#1'
MODE = ":V=PEEK(VARPTR(#1))"
KINDS = ("INPUT", "OUTPUT", "APPEND")

CASES = {
    "OPEN": [("mode", f'OPEN"@{f}"{m}AS#1{MODE}*1000+LOF(1)') for f in "WCZ" for m in ("FORINPUT", "FOROUTPUT", "FORAPPEND", "")]
    + [("mode", x) for x in (f'{OUT}:PRINT#1,"AB":CLOSE:{OUT}', f'OPEN"@C"FOROUTPUTAS#1:PRINT#1,"x"', f'OPEN"T"FORINPUTAS#1:LINEINPUT#1,A$:CLOSE:{IN}:LINEINPUT#1,V$', f"{IN}:V=PEEK(VARPTR(#1)+4)", 'OPEN"A:T"FORINPUTAS#1:V=PEEK(VARPTR(#1)+4)')]
    + [("append", f'OPEN"@{f}"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)') for f in "CEKLMZYX"] + [("append", x) for x in ('OPEN"@E"FORAPPENDAS#1:PRINT#1,"TWO":CLOSE:OPEN"@E"FORAPPENDAS#1:PRINT#1,"THREE"', 'OPEN"@E"FORAPPENDAS#1', 'OPEN"@C"FORAPPENDAS#1:CLOSE:V=1',
                                                                                                                         'OPEN"@K"FORAPPENDAS#1', 'OPEN"@M"FORAPPENDAS#1', 'OPEN"@N"FORAPPENDAS#1:PRINT#1,"new"', 'OPEN"@U"FORAPPENDAS#1:PRINT#1,"new"',
                                                 'OPEN"@E"FORAPPENDAS#1:PRINT#1,STRING$(255,"z")')]
    + [("channel", x) for x in (f'{IN}:OPEN"@W"FOROUTPUTAS#1', f'{IN}:OPEN"NO"FORINPUTAS#1', f'{IN}:OPEN"CRT:"FOROUTPUTAS#1', f'{IN}:OPEN"T"FORINPUTAS#2', f'{IN}:OPEN"A:T"FORINPUTAS#2', f'{RND}:OPEN"@C"AS#2', f'{OUT}:OPEN"@W"FORINPUTAS#2', f'{OUT}:OPEN"@V"FOROUTPUTAS#2',
                                f'{IN}:OPEN"I"FORINPUTAS#6:LINEINPUT#6,V$:LINEINPUT#1,A$', f'{IN}:CLOSE:OPEN"I"FORINPUTAS#1:INPUT#1,V', 'OPEN"CRT:"FOROUTPUTAS#1:OPEN"CRT:"FOROUTPUTAS#2:V=1', 'OPEN"LPT:"FOROUTPUTAS#8:V=1', 'OPEN"GRP:"FOROUTPUTAS#1:OPEN"GRP:"FOROUTPUTAS#2:V=1',
                                f"{IN}:CLOSE#2:OPEN\"t\"FORINPUTAS#3", 'OPEN"@C"FORINPUTAS#1:OPEN"@c"FORINPUTAS#2:LINEINPUT#2,V$')]
    + [("number", f'OPEN"T"FORINPUTAS#{x}:V=1') for x in ("0", "6", "7", "8", "9", "16", *WORDS)] + [("number", f'OPEN"CRT:"FOROUTPUTAS#{x}:V=1') for x in ("0", "7", "8", "9")]
    + [("length", f'OPEN"@C"AS#1LEN={x}:GET#1,1:PUT#1,1:V=LOF(1)') for x in ("1", "2.9", "128", "256", "0", ".9", "256.9", "257", "65535", "65536", *WORDS)] + [("length", x) for x in (f"{IN}LEN=8:LINEINPUT#1,V$", f'{OUT}LEN=8:PRINT#1,"ABCDEFGHIJ"', f"{IN}LEN=0", f"{IN}LEN=257", 'OPEN"CRT:"FOROUTPUTAS#1LEN=8:V=1',
                                                                                                                                   'OPEN"CRT:"FOROUTPUTAS#1LEN=0:V=1')]
    + [("name", f'OPEN"{x}"FOROUTPUTAS#1') for x in ("@b.txt", "@LONGNAME.TXT", "@LONGNAMEANDMORE", "@NAME.TEXT", "@.T", "@N.", "@ .TXT", "@ B", "@N. T", "@N.T X", "@A..B", "@A.B.C", "@A...B", "A:@W", "a:@W", "Q:@W", "I:@W", "1:@W", ":@W", "AB:@W", "A:", "A::@W",
                                                 " @W", "@W ", "", " ", ".", ".@", "..", "@*", "@?", "@.*", "@+", "@,", "@/", "@;", "@=", "@[", "@]", "@\\", "@<", "@>", "@|", "@!#$%&'()-", "@^_`{}~", "@1", "\\@W")]
    + [("name", f'OPEN"@"+CHR$({x})+"T"FOROUTPUTAS#1') for x in ("0", "9", "31", "34", "127", "128", "229", "255")]
    + [("device", f'OPEN"{d}"{m}AS#1:V=1') for d in ("CRT:", "LPT:", "GRP:") for m in ("FORINPUT", "FOROUTPUT", "FORAPPEND", "")] + [("device", f'OPEN"{x}"AS#1:V=1') for x in ("CAS:", "crt:", "CRT:X", "CRT", "CRT:CRT:", "XYZ:", "CRTX:")]
    + [("device", x) for x in ('OPEN"CAS:"FORAPPENDAS#1', 'OPEN"CRT:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)', 'OPEN"LPT:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)', 'OPEN"GRP:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)', 'OPEN"GRP:"FOROUTPUTAS#1:PRINT#1,"A"')]
    + [("write", f"{OUT}:PRINT#1,{x}") for x in ('"AB"', "1;-2;.5", '"A";', '"A";CHR$(26);"B"', '""', 'USING"##.#";1.25', 'STRING$(100,"-")', "A%", '"A":PRINT#1,"B"', "1/0", 'A$;"x"')]
    + [("write", x) for x in (f"{OUT}:PRINT#1", f"{OUT}:PRINT#1,", f'{OUT}:PRINT#2,"A"', f'{OUT}:PRINT1,"A"', f"{OUT}:FORI=1TO99:PRINT#1,I;:NEXT:V=LOF(1)", f'{OUT}:PRINT#1,STRING$(255,"q");:V=LOF(1):PRINT#1,"r";:V=V*1000+LOF(1)')]
    + [("read", f"{READ}:{x}") for x in ("INPUT#1,V", "INPUT#1,V$", "INPUT#1,A$,B$,V$", "INPUT#1,A,A$,B$,V", "INPUT#1,A,A$,B$,X,V,Y", "LINEINPUT#1,V$", "LINEINPUT#1,A$:LINEINPUT#1,V$", "LINEINPUT#1,A$:INPUT#1,V,A,B$,V$", "FORI=1TO4:LINEINPUT#1,A$:NEXT:INPUT#1,V$,B$",
                                         "FORI=1TO5:LINEINPUT#1,A$:NEXT:INPUT#1,A$,B$,V$", "FORI=1TO6:LINEINPUT#1,A$:NEXT:INPUT#1,V$:INPUT#1,A$", "V$=INPUT$(5,#1)", "V$=INPUT$(5,1)", "V$=INPUT$(18,#1):INPUT#1,V", "INPUT#1,A%,A$,B$:V=A%", "INPUT#1,A:INPUT#1,V")]
    + [("read", x) for x in (f"{IN}:INPUT#1,V", f"{IN}:INPUT#1,V$,V", f"{IN}:LINEINPUT#1,V$:LINEINPUT#1,V$:LINEINPUT#1,V$", 'OPEN"@M"FORINPUTAS#1:LINEINPUT#1,V$:LINEINPUT#1,A$', 'OPEN"@Z"FORINPUTAS#1:INPUT#1,V$', 'OPEN"@C"FORINPUTAS#1:LINEINPUT#1,V$',
                             'OPEN"@K"FORINPUTAS#1:LINEINPUT#1,V$:LINEINPUT#1,A$', 'OPEN"@K"FORINPUTAS#1:INPUT#1,V$:INPUT#1,A$', f"{IN}:V$=INPUT$(12,#1)", f"{IN}:LINEINPUT#1,V", f"{IN}:INPUT#1", f"{IN}:INPUT#1,", f"{IN}:INPUT#1;V$", f"{IN}:LINEINPUT#1,A$,B$", f"{IN}:V$=INPUT$(0,#1)")]
    + [("direction", f"{o}:{x}") for o in (IN, OUT, 'OPEN"@C"FORAPPENDAS#1', RND, "V=1") for x in ('PRINT#1,"A"', "INPUT#1,V$", "LINEINPUT#1,V$", "V$=INPUT$(1,#1)")]
    + [("direction", f'OPEN"CRT:"FOROUTPUTAS#1:{x}') for x in ("INPUT#1,V$", "LINEINPUT#1,V$", "V$=INPUT$(1,#1)")]
    + [("form", x) for x in ("OPEN", 'OPEN"@W"', 'OPEN"@W"FOR', 'OPEN"@W"FOROUTPUT', 'OPEN"@W"FOROUTPUTAS', 'OPEN"@W"FOROUTPUTAS#', f"{OUT}LEN", f"{OUT}LEN=", f"{OUT}LEN8", f"{OUT}LEN=8X", f"{OUT},", f"{OUT},8", f"{OUT}X", 'OPEN"@W"FOR OUT PUT A S #1', 'OPEN"@W"FOROUTPUTAS1',
                             'OPEN"@W"FOR"OUTPUT"AS#1', 'OPEN"@W"FORRANDOMAS#1', 'OPEN"@W"FORINPUTOUTPUTAS#1', 'OPEN("@W")FOROUTPUTAS#1', 'OPEN"@"+"W"FOROUTPUTAS#1', 'X$="@W":OPENX$FOROUTPUTAS#1', "OPENAS#1", 'OPEN"O",#1,"@W"', 'OPEN"@W"FOROUTPUTAS#(1)', 'OPEN"@W"FOROUTPUTAS(1)',
                             'OPEN"@W"FOROUTPUTAS#1.9', 'OPEN"@W"FOROUTPUTAS##1', 'OPEN"@W",FOROUTPUTAS#1', 'OPEN"@W"OUTPUTAS#1', 'OPEN"@W"AS#1FOROUTPUT', f"{OUT} L E N = 8", *(f"{RND}{y}" for y in ("LEN", "LEN=", "LEN8", "LEN=8X", "LEN=8,", "LEN(8)", "L E N = 8", "LEN=(8)", " LEN = 8 ", "X")), "OPEN5AS#1", "OPENAAS#1", "OPEN1/0AS#1", "OPENA$AS#1")]
    + [("order", x) for x in ('OPEN"NO"FORINPUTAS#9', 'OPEN""FORINPUTAS#9', 'OPEN"Q:X"AS#9', "OPEN5AS#9", 'OPEN"CRT:"FORINPUTAS#9', 'OPEN"CRT:"FORINPUTAS#1X', 'OPEN"NO"FORINPUTAS#1LEN=0', 'OPEN"NO"FORINPUTAS#9LEN=0', 'OPEN"NO"FORINPUTAS#1X', f'{IN}:OPEN""AS#1',
                              f'{IN}:OPEN"NO"FORINPUTAS#1LEN=0', 'OPEN""FORX', 'OPEN"Q:X"FORX', 'OPEN"NO"FORINPUTAS#1/0', 'OPEN"XYZ:"FORINPUTAS#9', 'OPEN"@C"FOROUTPUTAS#9', 'OPEN"@C"FOROUTPUTAS#1LEN=0', 'OPEN"@C"FOROUTPUTAS#1X', 'OPEN"@C"FOROUTPUTAS#7', 'OPEN"NO"FORINPUTAS#7',
                              'OPEN"@W"FOROUTPUTAS#7LEN=0', f'{IN}:OPEN"CRT:"FORINPUTAS#1')],
    "CLOSE": [("write", x) for x in (f'{OUT}:PRINT#1,"ABC":CLOSE#1:V=LOF(1)', f'{OUT}:PRINT#1,"ABC":CLOSE#1:OPEN"@W"FORINPUTAS#1:V=LOF(1):LINEINPUT#1,V$', f"{OUT}:CLOSE", f'{OUT}:PRINT#1,STRING$(255,"q");:CLOSE', f'{OUT}:PRINT#1,STRING$(255,"q");"r";:CLOSE',
                                     f'{RND}:GET#1,1:PUT#1,1:CLOSE', f"{IN}:CLOSE:{IN}:LINEINPUT#1,V$", f'{OUT}:PRINT#1,"A":CLOSE:OPEN"@W"FORAPPENDAS#1:PRINT#1,"B":CLOSE')]
    + [("which", f'{IN}:OPEN"I"FORINPUTAS#2:OPEN"@C"AS#5:{x}:V=0:V=V+LOF(1):V=V+LOF(2):V=V+LOF(5)') for x in ("CLOSE", "CLOSE#1", "CLOSE#2", "CLOSE1", "CLOSE#1,#5", "CLOSE1,5", "CLOSE#5,1", "CLOSE#1,#2,#5", "CLOSE#1,#1", "CLOSE#3", "CLOSE#0", "CLOSE0", "CLOSE#0,#2",
                                                                                                                "CLOSE#1.9", "CLOSE(1)", "CLOSE#(1)", "CLOSE #1 , #2", "A=1:CLOSEA,A+1", "CLOSE:CLOSE", "V=1")]
    + [("which", x) for x in ('OPEN"CRT:"FOROUTPUTAS#1:CLOSE#1:PRINT#1,"A"', f'{OUT}:OPEN"@V"FOROUTPUTAS#2:PRINT#1,"one":PRINT#2,"two":CLOSE#2:PRINT#1,"more"', "CLOSE", "CLOSE:V=1", "CLOSE#1,#2:V=1")]
    + [("number", f"{IN}:CLOSE#{x}:V=LOF(1)") for x in ("8", "9", "15", "16", *WORDS)] + [("number", f"{IN}:CLOSE{x}:V=LOF(1)") for x in ("9", "-1", '"A"', "A$")]
    + [("form", f'{IN}:OPEN"I"FORINPUTAS#2:{x}:V=0:V=V+LOF(1):V=V+LOF(2)') for x in ("CLOSE#", "CLOSE,", "CLOSE1,", "CLOSE#1,", "CLOSE,1", "CLOSE#1;#2", "CLOSE#1#2", "CLOSE##1", "CLOSE#1X", "CLOSEALL", "CLOSE1 2", "CLOSE#1,#", "CLOSE=1", 'CLOSE"I"')]
    + [("order", f'{IN}:OPEN"I"FORINPUTAS#2:{x}:V=0:V=V+LOF(1):V=V+LOF(2)') for x in ("CLOSE#1,#9", "CLOSE#9,#1", "CLOSE#1,#256,#2", 'CLOSE#1,"A",#2', "CLOSE#1,1/0", "CLOSE#1,#3,#2")],
}
OUTPUTS = ["err", "value", "strings", "files"]


def program(number, part):
    out = ["10 MAXFILES=8:CLEAR2500,&HCFFF:H%=100:GOTO100", '60 ONERRORGOTO90:CLOSE:A$="":B$="":V$="":X$="":A=0:A%=3:V=-1:X=0:Y=0:E=0:RETURN',
           '70 LPRINT"~|";E;V;"|";:Z$=V$:GOSUB75:Z$=A$:GOSUB75:Z$=B$:GOSUB75:LPRINT:CLOSE:RETURN',
           '75 IFZ$>""THENFORI=1TOLEN(Z$):LPRINTRIGHT$("0"+HEX$(ASC(MID$(Z$,I))),2);:NEXT', "76 LPRINT\",\";:RETURN", "90 E=E*H%+ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        n = 100 + 5 * i
        out += [f"{n} GOSUB60", f"{n + 1} {s.replace('@', 'Q' + chr(65 + i))}", f"{n + 2} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} LPRINT"END":CLOSE:CLS:END']


def files_on(image):
    """name and contents of every file of a case's own on a 720 KB disk, two letters to a case"""
    out = {}
    for name, data in directory(image):
        if name[0] == "Q":
            out.setdefault(name[:2], []).append(line("@" + name[2:], data))
    return {k: sorted(v) for k, v in out.items()}


def directory(image):
    fat = image[512:512 + 1536]
    for a in range(7 * 512, 14 * 512, 32):
        name = image[a:a + 11].decode("latin-1")
        if name[0] in "\0\xe5" or image[a + 11] & 8:
            continue
        c, n, data = int.from_bytes(image[a + 26:a + 28], "little"), int.from_bytes(image[a + 28:a + 32], "little"), b""
        while 2 <= c < 0xFF0 and len(data) < n:
            data += image[(14 + 2 * (c - 2)) * 512:(16 + 2 * (c - 2)) * 512]
            x = int.from_bytes(fat[c * 3 // 2:c * 3 // 2 + 2], "little")
            c = x >> 4 if c % 2 else x & 0xFFF
        yield name, data[:n]


def line(name, data):
    """a file in one line: name, length and contents, in which 8 or more bytes the same are one byte and how many"""
    parts = [f"{m[0][:1].hex()}*{len(m[0])}" if m[1] else m[0].hex() for m in re.finditer(rb"(.)\1{7,}|(?:(?!(.)\2{7}).)+", data, re.S)]
    return f"{name}\t{len(data)}\t{' '.join(parts)}"


def measure(job):
    who, word, part = job
    files = dict(FILES)
    for i, (_, s) in enumerate(part):
        for x in set(re.findall('"@([CEKLMNUXYZ])"', s)):
            files[f"Q{chr(65 + i)}{x}"] = COPIES[x]
    a = basrun.one(dict(MACHINES)[who], program(0, part), files, 110)
    got = [x for x in a.printer if x.startswith("~|")]
    if a.error or len(got) != len(part):
        raise SystemExit(f"kopn: {who} {word}: {len(got)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(got)] if len(got) < len(part) else ''}")
    out, disk = [], files_on(a.disk)
    for i, x in enumerate(got):
        numbers, texts = x[2:].split("|")
        e, v = numbers.split()
        out.append({"err": int(e), "value": float(v), "strings": texts.split(",")[:3], "files": disk.get(f"Q{chr(65 + i)}", [])})
    return out


def everything(whos):
    return kgfx.everything(whos, CASES, PART, measure)


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def shown(x):
    files = " ".join(f"{n.rstrip()}|{s}|{' '.join(kfil.text(y[:2]) + y[2:] if '*' in y else kfil.text(y) for y in d.split())[:90]}" for n, s, d in (f.split("\t") for f in x["files"]))
    return f"{x['err']:4d} {x['value']:g} '{chr(39).join(kfil.text(y)[:60] for y in x['strings'])}' {files}"


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
