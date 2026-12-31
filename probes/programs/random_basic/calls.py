# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""calls -- as mistakes, with CALL statements of the MSX2+ and the turbo R: gen(seed, n) -> a BASIC program's text.

The RAM disk, the strings with Japanese characters, CALL PAUSE and CALL PCMPLAY; the FM statements are in fm.py. A test makes a new RAM disk with the file MEM:T on it. Behind the
statement come the variables, X$ in hexadecimal, and whether MEM:T and MEM:N are there. Left out: recording, sound from other memory than page 3, and bytes for KACNV
that are no character, which an original answers with something arbitrary.
"""
import re

import layout
import mistakes

LINES, LIMIT = 24, 900
MSX2P = True
STATEMENTS = """CALL MEMINI|CALL MEMINI(2000)|CALL MEMINI(J+3000)|CALL MFILES|CALL MKILL("T")|CALL MKILL("N")|CALL MKILL(T$)|CALL MKILL("*")|CALL MNAME("T" AS "N")|CALL MNAME(T$ AS N$)|CALL MNAME("N" AS "T")
CALL MNAME("T" AS "T")|OPEN"MEM:N"FOR OUTPUT AS#1:CLOSE|OPEN"MEM:T"FOR APPEND AS#1:PRINT#1,"x":CLOSE|SAVE"MEM:N"|KILL"MEM:T"|FILES"MEM:"
CALL KLEN(I,K$)|CALL KLEN(I,K$,1)|CALL KLEN(K%,Y$+K$,J)|CALL KLEN(ZZ(1),K$)|CALL KMID(X$,K$,2)|CALL KMID(X$,K$,1,2)|CALL KMID(X$,Y$+K$,J,I)|CALL KINSTR(I,K$,"b")|CALL KINSTR(I,2,K$,Y$)|CALL KINSTR(K%,K$+Y$,"y")
CALL KTYPE(I,K$,1)|CALL KTYPE(K%,K$,J)|CALL KEXT(X$,K$,0)|CALL KEXT(X$,K$,1)|CALL AKCNV(X$,"ab1")|CALL AKCNV(X$,Y$)|CALL KACNV(X$,K$)|CALL KACNV(X$,"ab")|CALL JIS(X$,K$)|CALL SJIS(X$,K$)|CALL KNJ(X$,"3021")
CALL KNJ(X$,"889F")|CALL JIS(X$,K$):CALL KNJ(X$,X$)|CALL PAUSE(5)|CALL PAUSE(J)|CALL PAUSE(I*3)|CALL PCMPLAY(@&HD000,&HD020,0)|CALL PCMPLAY(@&HD000,&HD020,J)|CALL PCMPLAY(@&HD000,&HD020,1,S)"""
WORDS = [x for x in STATEMENTS.replace("\n", "|").split("|") if x]
BAD = r"PCMREC|KANJI|SYSTEM|FORMAT|PAUSE\([^)]*\d{4}|PEEK|USR|INP|FN|MUSIC|\*(?!3|\")|MEM(?!INI)[^:]|A:|B:|CAS|LPT|PEN\"[^M]|SAVE\"[^M]|FILES\"[^M]|KILL\"[^M]|SAVE *[^\"]|KILL [^\"]|&HD0?0?0?0?[^02]"


def test(r, at, after):
    while True:
        s = mistakes.mistake(r, r.choice(WORDS))
        if re.search(BAD, s.replace(" ", "")) or mistakes.surplus(s) or s[0].isdigit():
            continue
        if "PCMPLAY" in s and not ("&HD000," in s and "&HD020" in s):
            continue
        if not re.match(r"(CALL|_|OPEN\"MEM:|SAVE\"MEM:|KILL\"MEM:|FILES\"MEM:)", s):
            continue
        break
    rest = r.choice(["", "", ":K%=K%+4", ":LPRINT\"+\";", ":I=I+10", " "])
    return [(at, f"CLEAR 500:ON ERROR GOTO 9000:SCREEN 0:WIDTH 32:N=0:W%={after - 100}:I=1:J=2:K%=3:X$=\"x\":Y$=\"yy\":T$=\"T\":N$=\"N\":K$=\"a\"+CHR$(&H88)+CHR$(&H9F)+\"b\"+CHR$(&HB1):DIM ZZ(3)"),
            (at + 1, "CLOSE:CALL MEMINI(4000):OPEN\"MEM:T\"FOR OUTPUT AS#1:PRINT#1,\"text\":CLOSE:CLS:GOTO " + str(at + 3)), (at + 3, s + rest),
            (at + 4, "LPRINT\"=\";I;J;K%;ZZ(1);LEN(Y$);LEN(K$);\"[\";:FOR Q=1 TO LEN(X$):LPRINT RIGHT$(\"0\"+HEX$(ASC(MID$(X$,Q))),2);:NEXT:LPRINT\"]\";CSRLIN;"),
            (at + 5, f"OPEN\"MEM:T\"FOR INPUT AS#1:LPRINT LOF(1);:CLOSE:OPEN\"MEM:N\"FOR INPUT AS#1:LPRINT LOF(1);:CLOSE:GOTO {after}")]


HEAD = ["9 IF W%=0 THEN 100 ELSE LPRINT\"AT 9\";:GOTO 9001"]
TAIL = ['9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<20 THEN RESUME NEXT ELSE RESUME 9001']


def gen(seed, n=LINES):
    return layout.program(seed, n, test, HEAD, TAIL + [layout.stop(n)], 23)
