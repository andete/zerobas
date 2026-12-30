# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mistakes3 -- as mistakes, with the statements for files on a disk: gen(seed, n) -> a BASIC program's text.

Each test begins with the same three files: T is text, R has two records, N is not there. One of them may be open as number 1. Behind the statement come the variables, LOC,
LOF and EOF of number 1, and the lengths of the three files. Of a string only its length is printed, and which of our own texts it is: what stands behind the end of a file is
a machine's old memory. Left out is what ends the program, waits for a key, a tape or a second disk, or saves memory.
"""
import re

import layout
import mistakes

LINES, LIMIT = 20, 600
STATES = {
    "": """OPEN"T"FOR INPUT AS#1|OPEN"N"FOR OUTPUT AS#1|OPEN"T"FOR APPEND AS#1|OPEN"R"AS#1 LEN=8|OPEN"R"AS#2 LEN=8|OPEN"A:T"FOR INPUT AS 1|OPEN"N"AS#1|OPEN X$ FOR OUTPUT AS#J|OPEN"T.X"FOR INPUT AS#1
KILL"T"|KILL"A:R"|KILL"*.Q"|KILL"T.*"|KILL X$|NAME"T"AS"N"|NAME"A:R"AS"N"|NAME"T"AS"R"|NAME X$ AS"N"|COPY"T"TO"N"|COPY"A:T"TO"A:N"|COPY"T"TO"R"|COPY"?"TO"?.Z"|COPY"X"TO"N"|I=DSKF(0)|I=DSKF(1)
FILES"T"|FILES"*.Q"|LFILES"T"|LFILES"?"|FILES"A:R"|CLOSE|CLOSE#1|CLOSE 1,2|MAXFILES=1|I=EOF(1)|I=LOF(2)|GET#1,1|PRINT#1,"a"|LINE INPUT#1,X$|X$=INPUT$(1,#1)|FIELD#1,8 AS F$|LSET F$="a" """,
    'OPEN"T"FOR INPUT AS#1': """INPUT#1,I|INPUT#1,I,X$|INPUT#1,X$,X$|LINE INPUT#1,X$|X$=INPUT$(2,#1)|X$=INPUT$(J,1)|I=EOF(1)|I=LOF(1)+LOC(1)|IF EOF(1)THEN I=5 ELSE I=6|CLOSE#1|CLOSE|PRINT#1,"a"|GET#1,1|PUT#1,1
OPEN"T"FOR INPUT AS#2|OPEN"N"FOR OUTPUT AS#2|OPEN"R"AS#1|KILL"T"|KILL"R"|NAME"T"AS"N"|COPY"T"TO"N"|COPY"R"TO"N"|MAXFILES=2|INPUT#1,I,J,K%|READ#1|FIELD#1,8 AS F$|INPUT#J-1,I|LINE INPUT #1,F$""",
    'OPEN"N"FOR OUTPUT AS#1': """PRINT#1,"ab";I|PRINT#1,I;J;|PRINT#1,X$|PRINT#1,USING"##.#";I|PRINT#1,USING"& !";X$;"b"|PRINT #1,|PRINT#1|PRINT#J-1,"q"|PRINT#1,SPC(3);"a"|INPUT#1,I|I=LOF(1)|I=LOC(1)|I=EOF(1)
CLOSE#1:OPEN"N"FOR APPEND AS#1|PRINT#1,STRING$(200,65);STRING$(200,66);|PRINT#1,CHR$(26);"x"|PRINT#1,-I;J/3|OPEN"T"FOR INPUT AS#2:LINE INPUT#2,X$:PRINT#1,X$|KILL"N"|COPY"N"TO"M"|PUT#1,1|MAXFILES=1""",
    'OPEN"R"AS#1 LEN=8:FIELD#1,4 AS F$,4 AS G$:GET#1,1': """GET#1,2|GET#1|GET 1,1|GET#1,J|PUT#1,1|PUT#1|PUT#1,3|PUT 1,J|LSET F$="n1"|RSET G$="n2"|LSET F$="n1":PUT#1,2|FIELD#1,8 AS F$|FIELD#1,2 AS X$,2 AS F$|FIELD 1,8 AS G$|FIELD#1,I AS F$
MID$(F$,1,2)="zz"|F$="n1"|X$=F$|SWAP F$,X$|I=LOF(1)|I=LOC(1)|I=EOF(1)|I=CVI(F$)*0|LSET F$=MKI$(I)+MKS$(J)|X$=MKD$(J)|LSET X$=F$|PRINT#1,"ab"|INPUT#1,X$|LINE INPUT#1,X$|X$=INPUT$(1,#1)|CLOSE#1|ERASE F$|GET#1,1:GET#1|PUT#1,2:GET#1,1""",
}
WORDS = [(state, x) for state, text in STATES.items() for x in text.replace("\n", "|").split("|")]
ENDS = r"OPEN|KILL|NAME|COPY|AS|L?FILES|INPUT|OUTPUT|APPEND|PUT|GET|LEN|FIELD|CLOSE|LINE|LSET|RSET|EOF|LOF|LOC|MAXFILES|PRINT|USING|TAB|SPC|THEN|ELSE|DSKF|ERASE"


def allowed(s):
    t = s.replace(" ", "").upper()
    if re.search(r"B:|CAS|CON|AUX|PRN|NUL|LPT|\bCOM", t) or "INPUT" in re.sub(r"FORINPUT|INPUT#1,|INPUT#J|INPUT#2,|INPUT\$\([^,()]+,#?[12]\)", "", t):
        return False
    if "TAB" in t or re.match(r"PRINT#.,.*,(?!USING)|PRINT#.*,,", t) or t[:4] in ("KILL", "COPY") and t.count('"') % 2:       # docs/known-differences.md, D-KILLTEXT
        return False
    if any(b in t for b in ("PEEK", "POKE", "OUT(", "INP(", "WAIT", "STOP", "END", "NEW", "RUN", "LOAD", "SAVE", "LIST", "CONT", "AUTO")):
        return False
    t = re.sub(rf"(?<![A-Z])({ENDS}) *#?", ";", re.sub(r'"[^"]*("|$)', "~", s.upper()))     # a number behind something complete: docs/known-differences.md
    return not re.search(r"[A-Z)$%!~#] *[0-9.&]", t.replace(";#", ";").replace(",#", ","))


def test(r, at, after):
    while True:
        state, s = r.choice(WORDS)
        s = mistakes.mistake(r, s)
        if allowed(s) and not s[0].isdigit():
            break
    return [(at, f"CLEAR 900:MAXFILES=2:ON ERROR GOTO 9100:GOSUB 7000:ON ERROR GOTO 9000:N=0:W%={after - 100}:I=1:J=2:K%=3:X$=\"N\""),
            (at + 2, state or "REM"), (at + 3, s + r.choice(["", "", ":K%=K%+4"])),
            (at + 4, "LPRINT\"=\";I;J;K%;LEN(X$);LEN(F$);:GOSUB 7100"), (at + 5, "LPRINT LOC(1);:LPRINT LOF(1);:LPRINT EOF(1);:CLOSE"),
            (at + 6, f"GOSUB 7200:GOTO {after}")]


HEAD = ["9 IF W%=0 THEN 100 ELSE LPRINT\"AT 9\";:GOTO 9001", "44 LPRINT\"s\";:RETURN"]
TAIL = ['7000 OPEN"T"FOR OUTPUT AS#1:PRINT#1,"12,ab":PRINT#1,"second":PRINT#1,"3 4":CLOSE',
        '7010 OPEN"R"AS#1 LEN=8:FIELD#1,8 AS F$:LSET F$="rec1":PUT#1,1:LSET F$="rec2":PUT#1,2:CLOSE:F$="":KILL"N":RETURN',
        "7100 RESTORE 8001:Z=0:Y=0:FOR Q=1 TO 16:READ Z$:IF Z$=X$ THEN Z=Q", "7110 IF Z$=F$ THEN Y=Q", "7120 NEXT:LPRINT Z;Y;:RETURN",
        '7200 OPEN"T"FOR INPUT AS#2:LPRINT LOF(2);:CLOSE#2', '7210 OPEN"R"FOR INPUT AS#2:LPRINT LOF(2);:CLOSE#2', '7220 OPEN"N"FOR INPUT AS#2:LPRINT LOF(2);:CLOSE#2:RETURN',
        '8001 DATA N,"12,ab",ab,second,3 4,rec1,rec2,n1,"rec1    ","rec2    ","n1  ","    ",re,"12",s,""',
        '9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<20 THEN RESUME NEXT ELSE RESUME 9001', "9100 RESUME NEXT"]


def gen(seed, n=LINES):
    return layout.program(seed, n, test, HEAD, TAIL + [layout.stop(n)], 29)
