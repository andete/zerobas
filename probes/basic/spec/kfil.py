#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of FIELD, LSET, RSET, GET, PUT, LOC, LOF, EOF and FPOS (docs/keywords; docs/spec-method.md §3a): one BASIC program a word, with ON ERROR, on a disk
with our own small files. Each case starts with no file open, both buffers full of dots, and A$ = B$ = V$ = "". "W" is a new file and "C" a copy of "R", of each case's own.
What is kept: the errors, V (-1 before), V$, A$ and B$, and the contents of "W" or "C" on the disk afterwards.

    python3 probes/basic/spec/kfil.py [WORD ...]     both machines, into scratch/KFI_run1.out, and where they differ

Clean room: our own BASIC, a routine of ours that fills BASIC's file buffers, and our own files; the printer out. `[gap]` in front of a case: it skips records, which then hold what
the machine had in memory; only the file's length is kept.
"""
import re
import sys

import kdev
import kgfx
from kgfx import NS, ROOT, basrun, kauto, os  # noqa: F401

RUN = "KFI_run1.out"
PART = 25
MACHINES = [("ref", "National_CF-3300"), ("zb", "zerobas_MSX1_EU_DISK")]
WORDS = kdev.WORDS
R = b"AAAAAAA1BBBBBBB2CCCCCCC3DDDDDDD4EEEEEEE5FFFF"
FILES = {"R": R, "S": R.lower(), "T": b"ONE\r\nTWO,3\r\n\x1a", "Z": b"", "M": b"AB\x1aCD", "N": b"NOMARK", "B": bytes(65 + i // 10 % 26 if i % 10 else 48 + i // 100 for i in range(600))}
FIELD8 = "FIELD#1,8ASA$"
O = 'OPEN"R"AS#1LEN=8'
C = f'OPEN"C"AS#1LEN=8:{FIELD8}'
W = f'OPEN"W"AS#1LEN=8:{FIELD8}'
G = f"{O}:{FIELD8}"
IN, OUT, APP = 'OPEN"T"FORINPUTAS#1', 'OPEN"W"FOROUTPUTAS#1', 'OPEN"C"FORAPPENDAS#1'


def channels(form):
    """`form` with the channel's place as @: numbers that are no open file"""
    return [form.replace("@", x) for x in ("0", "2", "3", "15", "16", "255", *WORDS)]


def function(word):
    return ([("number", x) for x in channels(f"V={word}(@)")] + [("form", f"{O}:{x}") for x in (f"V={word}", f"V={word}()", f"V={word}(#1)", f"V={word}(1", f"V={word}1", f"V={word}(1,1)", f"V={word} (1)", f"V={word}((1))", f"V={word}(1.9)", f"{word}(1)", f"V=1+{word}(1)",
                                                                                                 f"V$={word}(1)", f"V={word}(1)X", f"{word}(1)=1")]
            + [("device", f'OPEN"{d}:"FOROUTPUTAS#1:V={word}(1)') for d in ("CRT", "LPT")])


CASES = {
    "FIELD": [("pieces", x) for x in (f"{O}:FIELD#1,8ASA$:GET#1", f"{O}:FIELD#1,3ASA$,5ASB$:GET#1", f"{O}:FIELD#1,3ASA$,2ASB$:GET#1", f"{O}:FIELD#1,0ASA$,8ASB$:GET#1", f"{O}:FIELD#1,8ASA$,0ASB$:GET#1:V=LEN(B$)", f"{O}:FIELD#1,3ASX$,4ASA$:GET#1", f"{O}:FIELD#1,8ASA$",
                                      f"{O}:FIELD#1,3ASA$,5ASA$:GET#1", f"{O}:DIMX$(2):FIELD#1,3ASX$(1),5ASX$(2):GET#1:A$=X$(1):B$=X$(2):ERASEX$", f"{O}:FIELD#1,7.9ASA$:GET#1", f"{O}:N=3:FIELD#1,NASA$,8-NASB$:GET#1")]
    + [("again", x) for x in (f"{O}:FIELD#1,8ASA$:FIELD#1,2ASB$:GET#1", f"{O}:FIELD#1,3ASX$,2ASA$:FIELD#1,3ASX$,2ASB$:GET#1", f"{O}:FIELD#1,8ASA$:GET#1:FIELD#1,3ASA$", f"{O}:GET#1:FIELD#1,8ASA$")]
    + [("lives", x) for x in (f"{G}:GET#1,2:CLOSE", f"{G}:GET#1:B$=A$:GET#1", f'{G}:GET#1:A$="X":GET#1', f"{G}:GET#1:SWAPA$,B$:GET#1", f'{G}:GET#1:MID$(A$,1,1)="x":B$=A$', f'{G}:GET#1:CLOSE:OPEN"S"AS#2LEN=8:GET#2,3', f'{G}:GET#1:CLOSE:{O}:GET#1,3',
                              f'{G}:OPEN"S"AS#2LEN=8:FIELD#2,8ASB$:GET#1,2:GET#2,3', f"{G}:GET#1:X$=A$:X=FRE(\"\"):GET#1:B$=X$")]
    + [("width", x) for x in (f"{O}:FIELD#1,9ASA$", f"{O}:FIELD#1,4ASA$,5ASB$", f'OPEN"R"AS#1:FIELD#1,255ASX$,1ASA$', f'OPEN"R"AS#1:FIELD#1,255ASX$,2ASA$', f"{O}:FIELD#1,4ASA$,9ASB$:GET#1", f'OPEN"R"AS#1LEN=1:FIELD#1,1ASA$:GET#1,9')]
    + [("mode", x) for x in (f"{IN}:{FIELD8}", f"{OUT}:{FIELD8}", f"{APP}:{FIELD8}", f'OPEN"CRT:"FOROUTPUTAS#1:{FIELD8}', f'OPEN"LPT:"FOROUTPUTAS#1:{FIELD8}', f'OPEN"LPT:"AS#1:{FIELD8}')]
    + [("number", x) for x in channels("FIELD#@,8ASA$")] + [("number", f'OPEN"R"AS#1:FIELD#1,{x}ASA$') for x in ("300", *WORDS)] + [("number", f"{O}:FIELD#1,8AS{x}") for x in ("A", "A%", "A#")]
    + [("form", f"{O}:{x}") for x in ("FIELD", "FIELD#", "FIELD#1", "FIELD#1,", "FIELD#1,8", "FIELD#1,8A$", "FIELD#1,8AS", 'FIELD#1,8AS"A"', "FIELD1,8ASA$:GET#1", "FIELD(1),8ASA$:GET#1", "FIELD#1;8ASA$", "FIELD#1,8ASA$,", "FIELD#1,3ASA$,5ASB$,:GET#1", "FIELD#1,8ASA$X", "FIELD#1,,8ASA$",
                                          "FIELD#1,8 A S A$:GET#1", "FIELD #1 , 8 AS A$:GET#1", "FIELD#1,3ASA$:5ASB$", "FIELD#1,8ASA$+B$", "FIELD#1,ASA$")]
    + [("order", x) for x in ("FIELD#3,1/0ASA$", "FIELD#1,1/0ASA$", "FIELD#1", f"{O}:FIELD#1,9ASA", f"{O}:FIELD#1,3ASA$,1/0ASB$:GET#1")],
    "LSET": [], "RSET": [],
    "GET": [("record", x) for x in (f"{G}:GET#1", f"{G}:GET#1:GET#1", f"{G}:GET#1,3", f"{G}:GET#1,3:GET#1", f"{G}:GET#1,5:GET#1,2", f"{G}:GET#1,2:GET#1,2", f"{G}:GET#1,1.9", f"{G}:GET#1,2.7", f"{G}:N=4:GET#1,N", f"{G}:GET1,3", f"{G}:GET#1,2:B$=A$:GET#1")]
    + [("end", x) for x in (f"{G}:GET#1,6", f"{G}:GET#1,7", f"{G}:GET#1,5:GET#1,7", f"{G}:GET#1,7:V=LOC(1)", f"{G}:GET#1,7:GET#1:V=LOC(1)", f"{G}:GET#1,9:GET#1,2:V=LOC(1)", f"{G}:GET#1,6:GET#1:V=LOC(1)", 'OPEN"Z"AS#1LEN=8:FIELD#1,8ASA$:GET#1:V=LOC(1)', f"{W}:GET#1")]
    + [("length", x) for x in ('OPEN"R"AS#1LEN=1:FIELD#1,1ASA$:GET#1,16', 'OPEN"R"AS#1LEN=3:FIELD#1,3ASA$:GET#1,3', 'OPEN"R"AS#1LEN=40:FIELD#1,40ASA$:GET#1', 'OPEN"R"AS#1LEN=40:FIELD#1,4ASA$:GET#1,2', 'OPEN"B"AS#1:FIELD#1,9ASA$:GET#1,2', 'OPEN"B"AS#1LEN=256:FIELD#1,9ASA$:GET#1,3',
                               'OPEN"B"AS#1LEN=200:FIELD#1,9ASX$,9ASA$:GET#1,3', 'OPEN"B"AS#1LEN=100:FIELD#1,99ASA$:GET#1,6', 'OPEN"B"AS#1LEN=171:FIELD#1,171ASA$:GET#1,3')]
    + [("mode", x) for x in (f"{IN}:GET#1", f"{OUT}:GET#1", f"{APP}:GET#1", 'OPEN"CRT:"FOROUTPUTAS#1:GET#1', 'OPEN"LPT:"FOROUTPUTAS#1:GET#1', 'OPEN"LPT:"AS#1:GET#1')]
    + [("number", x) for x in channels("GET#@")] + [("number", f"{G}:GET#1,{x}:V=LOC(1)") for x in ("0", ".9", "-2", "-1.9", "-32767", "-32767.9", "65535", "65536", "65537", "1E9", "4294967294#", "4294967295#", "4294967296#", "1E20", "-65536", "1.9999999", "1.999999", ".9999999", "32767.9", "32768.5", "65534.5", "65535.1", "65536.5", "4E9", "-1!", "1-2", "-.1", "N", *WORDS)]
    + [("form", f"{G}:{x}") for x in ("GET", "GET#", "GET#1,", "GET#1,2,3", "GET#1;2", "GET#1 2", "GET#1X", "GET#1,2X", "GET #1 , 2", "GET(1),2", "GET#1,(2)", "GET##1", "GET,2", "GET#1:GET#1")]
    + [("order", x) for x in ("GET#3,1/0", "GET#1,1/0", "GET#1,0", f"{IN}:GET#1,1/0", f"{IN}:GET#1,0", f"{G}:GET#1,0:GET#1:V=LOC(1)")],
    "PUT": [("record", x) for x in (f'{W}:LSETA$="12345678":PUT#1', f'{W}:LSETA$="1":PUT#1:LSETA$="2":PUT#1', f'{C}:LSETA$="new":PUT#1,2', f'{C}:LSETA$="new":PUT#1,2:LSETA$="too":PUT#1', f'{C}:LSETA$="new":PUT#1,5', f'{C}:LSETA$="new":PUT#1,6', f'{C}:LSETA$="new":PUT#1,1.9',
                                    f"{C}:GET#1,2:PUT#1", f"{C}:GET#1,2:PUT#1,4", f'{C}:GET#1,2:LSETA$="x"+A$:PUT#1,2:GET#1,1:GET#1,2', f'{C}:LSETA$="x":PUT1,3', f"{W}:PUT#1", f'{C}:A$="gone":PUT#1,2', f'{C}:LSETA$="new":PUT#1,2:LSETA$="not"')]
    + [("longer", x) for x in (f'{W}:LSETA$="1":PUT#1,1:V=LOF(1)', f"[gap] {W}:PUT#1,3:V=LOF(1)", f"[gap] {C}:PUT#1,7:V=LOF(1)", f"{C}:PUT#1,6:V=LOF(1)", f"{C}:PUT#1,1:V=LOF(1)", f"[gap] {W}:PUT#1,200:V=LOF(1)", f'{W}:LSETA$="1":PUT#1,1:GET#1,1:GET#1,2', f"[gap] {W}:PUT#1,3:GET#1,3:V=LOC(1)")]
    + [("length", x) for x in ('OPEN"C"AS#1LEN=3:FIELD#1,3ASA$:LSETA$="xyz":PUT#1,3', 'OPEN"C"AS#1LEN=1:FIELD#1,1ASA$:LSETA$="x":PUT#1,9', 'OPEN"W"AS#1:FIELD#1,9ASA$:LSETA$="x":PUT#1:V=LOF(1)', 'OPEN"W"AS#1LEN=40:FIELD#1,4ASA$:LSETA$="x":PUT#1:PUT#1:V=LOF(1)',
                               'OPEN"C"AS#1LEN=40:FIELD#1,4ASA$:LSETA$="x":PUT#1,2:V=LOF(1)')]
    + [("mode", x) for x in (f"{IN}:PUT#1", f"{OUT}:PUT#1", f"{APP}:PUT#1", 'OPEN"CRT:"FOROUTPUTAS#1:PUT#1', 'OPEN"LPT:"FOROUTPUTAS#1:PUT#1', 'OPEN"LPT:"AS#1:PUT#1')]
    + [("number", x) for x in channels("PUT#@")] + [("number", f"{C}:PUT#1,{x}:V=LOC(1)") for x in ("0", ".9", "1.9999999", "1E9", "4E8", "4294967296#", "-1.9", *WORDS) if x not in ("255", "256", "32767", "32768", "-1")]
    + [("number", f'{C}:PUT#1,{x}:V=LOF(1):CLOSE:KILL"C"') for x in ("-1", "-2", "-32767", "32767.9", "32768.5", "65535")]
    + [("form", f"{C}:{x}") for x in ("PUT", "PUT#", "PUT#1,", "PUT#1,2,3", "PUT#1;2", "PUT#1 2", "PUT#1X", "PUT#1,2X", "PUT #1 , 2", "PUT(1),2", "PUT#1,(2)", "PUT##1", "PUT,2")]
    + [("order", x) for x in ("PUT#3,1/0", "PUT#1,1/0", "PUT#1,0", f"{IN}:PUT#1,1/0", f"{C}:PUT#1,0:PUT#1:V=LOC(1)", f"{C}:PUT#1,1E9:V=LOC(1):PUT#1,2:V=LOC(1)")],
    "LOC": [("random", x) for x in (f"{O}:V=LOC(1)", f"{O}:GET#1:V=LOC(1)", f"{O}:GET#1,3:V=LOC(1)", f"{O}:GET#1,3:GET#1:V=LOC(1)", f"{C}:PUT#1,4:V=LOC(1)", f"{C}:GET#1,4:PUT#1:V=LOC(1)", f"{O}:GET#1,9:V=LOC(1)", f"{O}:GET#1,-1:V=LOC(1)", f'{O}:OPEN"S"AS#2LEN=8:GET#1,2:GET#2,5:V=LOC(1)',
                                    f'{O}:OPEN"S"AS#2LEN=8:GET#1,2:GET#2,5:V=LOC(2)', f"{O}:GET#1,3:CLOSE:{O}:V=LOC(1)")]
    + [("input", x) for x in (f"{IN}:V=LOC(1)", f"{IN}:LINEINPUT#1,V$:V=LOC(1)", 'OPEN"B"FORINPUTAS#1:V=LOC(1)', 'OPEN"B"FORINPUTAS#1:V$=INPUT$(200,#1):V$=INPUT$(200,#1):V=LOC(1):V$=""', 'OPEN"Z"FORINPUTAS#1:V=LOC(1)')]
    + [("output", x) for x in (f"{OUT}:V=LOC(1)", f'{OUT}:PRINT#1,"AB":V=LOC(1)', f'{OUT}:PRINT#1,STRING$(200,"x"):V=LOC(1)', f'{OUT}:PRINT#1,STRING$(200,"x"):PRINT#1,STRING$(52,"y");:V=LOC(1):PRINT#1,"zz";:V=V*1000+LOC(1):PRINT#1,"!";:V=V*1000+LOC(1)',
                               f"{APP}:V=LOC(1)", f'{APP}:PRINT#1,STRING$(200,"x"):V=LOC(1)', f'{APP}:PRINT#1,STRING$(200,"x"):PRINT#1,STRING$(200,"y"):V=LOC(1)')] + function("LOC"),
    "LOF": [("random", x) for x in (f"{O}:V=LOF(1)", f"{O}:GET#1,3:V=LOF(1)", 'OPEN"B"AS#1:V=LOF(1)', 'OPEN"Z"AS#1:V=LOF(1)', f"{W}:V=LOF(1)", f"{W}:PUT#1:V=LOF(1)", f"{C}:PUT#1,2:V=LOF(1)", f"{C}:PUT#1,6:V=LOF(1)", f'OPEN"W"AS#1:V=LOF(1)/7', f"[gap] {W}:PUT#1,9000:V=LOF(1)/7",
                                    f'{O}:OPEN"B"AS#2:V=LOF(1)*1000+LOF(2)')]
    + [("input", x) for x in (f"{IN}:V=LOF(1)", f"{IN}:LINEINPUT#1,V$:V=LOF(1)", 'OPEN"B"FORINPUTAS#1:V=LOF(1)', 'OPEN"Z"FORINPUTAS#1:V=LOF(1)', 'OPEN"M"FORINPUTAS#1:V=LOF(1)')]
    + [("output", x) for x in (f"{OUT}:V=LOF(1)", f'{OUT}:PRINT#1,"AB":V=LOF(1)', f'{OUT}:PRINT#1,"AB":CLOSE:OPEN"W"FORINPUTAS#1:V=LOF(1)', f'{OUT}:PRINT#1,STRING$(200,"x"):PRINT#1,STRING$(200,"y"):V=LOF(1)', f"{APP}:V=LOF(1)", f'{APP}:PRINT#1,"AB":V=LOF(1)',
                               f'{APP}:PRINT#1,STRING$(200,"x"):PRINT#1,STRING$(200,"y"):V=LOF(1)')] + function("LOF"),
    "EOF": [("end", x) for x in (f"{IN}:V=EOF(1)", f"{IN}:LINEINPUT#1,V$:V=EOF(1)", f"{IN}:LINEINPUT#1,V$:LINEINPUT#1,V$:V=EOF(1)", f"{IN}:INPUT#1,V$:INPUT#1,V$:V=EOF(1):INPUT#1,V$:V=V*10+EOF(1)", f"{IN}:V$=INPUT$(3,#1):V=EOF(1)", f"{IN}:V$=INPUT$(11,#1):V=EOF(1)", f"{IN}:V$=INPUT$(12,#1):V=EOF(1)",
                                 'OPEN"Z"FORINPUTAS#1:V=EOF(1)', 'OPEN"N"FORINPUTAS#1:V$=INPUT$(5,#1):V=EOF(1)', 'OPEN"N"FORINPUTAS#1:V$=INPUT$(6,#1):V=EOF(1)', 'OPEN"M"FORINPUTAS#1:V$=INPUT$(1,#1):V=EOF(1)', 'OPEN"M"FORINPUTAS#1:V$=INPUT$(2,#1):V=EOF(1)', 'OPEN"M"FORINPUTAS#1:V$=INPUT$(2,#1):V=EOF(1):V$=INPUT$(1,#1)')]
    + [("keeps", x) for x in (f"{IN}:V=EOF(1)+EOF(1)+EOF(1):LINEINPUT#1,V$", 'OPEN"N"FORINPUTAS#1:V$=INPUT$(6,#1):V=EOF(1)+EOF(1):V$=INPUT$(1,#1)', f"{IN}:WHILENOTEOF(1)", f"{IN}:FORI=1TO9:IFNOTEOF(1)THENLINEINPUT#1,X$:V=I:NEXTELSEV$=X$", f'{IN}:OPEN"Z"FORINPUTAS#2:V=EOF(1)*10+EOF(2)')]
    + [("mode", x) for x in (f"{OUT}:V=EOF(1)", f"{APP}:V=EOF(1)", f"{O}:V=EOF(1)", f"{O}:GET#1,5:V=EOF(1)", f"{IN}:CLOSE:V=EOF(1)")] + [(law, x.replace(O, IN)) for law, x in function("EOF")],
    "FPOS": [("disk", x) for x in (f"{IN}:V=FPOS(1)", f"{OUT}:V=FPOS(1)", f"{O}:V=FPOS(1)", f"{O}:GET#1,3:V=FPOS(1)", f"{APP}:V=FPOS(1)")] + function("FPOS"),
}
for word, two in (("LSET", ('"HI"', '"HELLOHELLO"')), ("RSET", ('"HI"', '"HELLOHELLO"'))):
    S = f'A$=STRING$(5,"x"):{word}A$='
    CASES[word] = ([("place", x) for x in (f"{S}{two[0]}", f"{S}{two[1]}", f'{S}"12345"', f'{S}""', f"{S}CHR$(0)", f'{S}"A"+"B"', f'{S}"ABCD"+"EFGH"', f"{S}STR$(12)", f'B$="abcdefg":{S}B$', f'{S}LEFT$("abcdefg",2)', f"{S}A$", f'A$="ab"+"cde":{word}A$=MID$(A$,2,2)', f'A$="ab"+"cde":{word}A$=A$+"f"',
                                           f'A$="ab"+"cde":{word}A$="1"+A$')]
                   + [("target", x) for x in (f'{word}A$="HI"', f'A$="":{word}A$="HI"', f'A$="CONST":{word}A$="HI"', f'A$="CONST":B$=A$:{word}A$="HI"', f'A$=STRING$(5,"x"):B$=A$:{word}A$="HI"', f'DIMX$(2):X$(2)=STRING$(4,"x"):{word}X$(2)="HI":A$=X$(2):ERASEX$', f'{G}:GET#1:{word}A$="HI"',
                                              f'{G}:GET#1:B$=A$:{word}A$="HI"', f'{O}:FIELD#1,3ASX$,3ASA$,2ASB$:GET#1:{word}A$="HI":V$=X$+B$', f'{C}:{word}A$="HI":PUT#1,1', f'{G}:{word}A$="HI":CLOSE:B$=A$', f'A=1:A$=STRING$(5,"x"):{word}A$=STRING$(255,"y"):V=LEN(A$)')]
                   + [("type", x) for x in (f'{word}A="HI"', f'{word}A%="HI"', f"{word}A$=5", f"{word}A$=A%", f"{word}A=5")]
                   + [("form", x) for x in (word, f"{word}A$", f"{word}A$=", f'{word}"A"="B"', f'{word}5="A"', f'{S}"HI",', f'{S}"HI"X', f'{word}A$"HI"', f'{word}(A$)="HI"', f'{word}A$,"HI"', f'{word}A$+B$="HI"', f'A$=STRING$(5,"x"):{word} A$ = "HI"', f'{word}MID$(A$,1,1)="H"', f'{word}=A$',
                                            f"{S}1/0", f'{word}X$(11)="H"', f'{S}"HI"+5')])
OUTPUTS = ["err", "value", "strings", "file"]


def program(number, part):
    fill = [0x21, 0, 0, 0x36, 46, 0x54, 0x5D, 0x13, 1, 255, 0, 0xED, 0xB0, 0x21, 0, 0, 0x36, 46, 0x54, 0x5D, 0x13, 1, 255, 0, 0xED, 0xB0, 0xC9]
    out = [f"10 MAXFILES=2:CLEAR2500,&HCFFF:DEFUSR=&HD000:FORI=0TO{len(fill) - 1}:READA:POKE&HD000+I,A:NEXT",
           '20 FORI=1TO2:OPENMID$("RT",I,1)FORINPUTAS#I:A=VARPTR(#I)+9:A=A-65536*(A<0):POKE&HD001+13*(I-1),A-256*INT(A/256):POKE&HD002+13*(I-1),INT(A/256):NEXT:CLOSE:GOTO100',
           '60 ONERRORGOTO90:CLOSE:A$="":B$="":V$="":X$="":A=0:A%=3:V=-1:E=0:U=USR(0):RETURN',
           '70 LPRINT"~|";E;V;"|";:Z$=V$:GOSUB75:Z$=A$:GOSUB75:Z$=B$:GOSUB75:LPRINT:CLOSE:RETURN',
           '75 IFZ$>""THENFORI=1TOLEN(Z$):LPRINTRIGHT$("0"+HEX$(ASC(MID$(Z$,I))),2);:NEXT', "76 LPRINT\",\";:RETURN", "90 E=E*100+ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        n = 100 + 5 * i
        s = s.removeprefix("[gap] ").replace('"W"', f'"W{i}"').replace('"C"', f'"C{i}"')
        out += [f"{n} GOSUB60", f"{n + 1} {s}", f"{n + 2} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} LPRINT"END":CLOSE:CLS:END', "9000 DATA " + ",".join(map(str, fill))]


def file_on(image, name):
    """the file's bytes on a 720 KB disk, None when it isn't there"""
    fat = image[512:512 + 1536]
    for a in range(7 * 512, 14 * 512, 32):
        if image[a:a + 11] == name.ljust(8).encode() + b"   ":
            c, n = int.from_bytes(image[a + 26:a + 28], "little"), int.from_bytes(image[a + 28:a + 32], "little")
            out = b""
            while 2 <= c < 0xFF0 and len(out) < n:
                out += image[(14 + 2 * (c - 2)) * 512:(16 + 2 * (c - 2)) * 512]
                x = int.from_bytes(fat[c * 3 // 2:c * 3 // 2 + 2], "little")
                c = x >> 4 if c % 2 else x & 0xFFF
            return n, out[:n]
    return None


def measure(job):
    who, word, part = job
    files = {**FILES, **{f"C{i}": R for i, (_, s) in enumerate(part) if '"C"' in s}}
    a = basrun.one(dict(MACHINES)[who], program(0, part), files, 110)
    got = [x for x in a.printer if x.startswith("~|")]
    if a.error or len(got) != len(part):
        raise SystemExit(f"kfil: {who} {word}: {len(got)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(got)] if len(got) < len(part) else ''}")
    out = []
    for i, ((_, s), x) in enumerate(zip(part, got)):
        numbers, texts = x[2:].split("|")
        e, v = numbers.split()
        f = file_on(a.disk, ("W" if '"W"' in s else "C") + str(i)) if '"W"' in s or '"C"' in s else None
        out.append({"err": int(e), "value": float(v), "strings": texts.split(",")[:3], "file": "" if f is None else str(f[0]) if s.startswith("[gap]") or f[0] > 60 else f"{f[0]} {f[1].hex()}"})
    return out


def everything(whos):
    return kgfx.everything(whos, CASES, PART, measure)


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def text(x):
    return "".join(chr(c) if 32 < c < 127 else f"<{c}>" for c in bytes.fromhex(x))


def shown(x):
    size, _, data = x["file"].partition(" ")
    return f"{x['err']:4d} {x['value']:g} '{chr(39).join(text(y)[:60] for y in x['strings'])}' {size} {text(data)}"


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
