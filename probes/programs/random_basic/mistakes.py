# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mistakes -- statements and functions with a mistake in the text: gen(seed, n) -> a BASIC program's text.

A test is one line with a statement of MSX1 BASIC in which up to three characters are missing, doubled, changed, swapped or added, and what stands behind it. The next line
prints what is left behind: the variables, the cursor's place, a few cells of video memory. An error prints E, its number and its line, and the program goes on behind
the statement. Left out is what waits, stops the program, reads memory, writes to ports, or starts the disk or the tape.
"""
import re

import layout

LINES, LIMIT = 40, 300

STATEMENTS = """
I=J+2*3|LET I=5|X$="ab"+Y$|K%=J\\2|I=(J+1)*(2-K%)|I=J=2|I=J AND 7 OR 8|I=NOT J|I=-J^2|I=5 MOD 3|I=&HFF+&O17|I=1.5E3-2.5D-2|I=J>1 XOR 3|I=7 EQV J IMP 3|ZZ(2)=J|ZZ(J)=ZZ(1)+1|I=ZZ(J)
IF I=1 THEN J=5 ELSE J=6|IF J THEN IF I THEN J=7 ELSE J=8 ELSE J=9|IF I THEN 8 ELSE J=3|IF J=2 GOTO 8 ELSE K%=3|IF X$="x" THEN X$="t":I=2 ELSE I=3
FOR I=1 TO 3:NEXT|FOR I=3 TO 1 STEP -1:NEXT I|FOR I=1 TO 2:FOR J=1 TO 2:NEXT J,I|FOR K%=J TO 4 STEP 2:NEXT K%
ON J GOTO 8,8,8|ON I GOSUB 44,44|ON J GOSUB 44,44:K%=8|GOSUB 44:I=9|ON ERROR GOTO 9000|ON INTERVAL=60 GOSUB 44|ON KEY GOSUB 44,,44|ON STRIG GOSUB 44,44|ON SPRITE GOSUB 44|ON STOP GOSUB 44
INTERVAL ON|INTERVAL OFF|KEY(1) ON|KEY(2) STOP|STRIG(0) ON|STRIG(1) OFF|SPRITE ON|SPRITE OFF|STOP OFF
READ I,J|READ X$,Y$|READ K%,X$|RESTORE 8002:READ X$|RESTORE|READ ZZ(1),I
DIM QA(3),QB$(2,2)|DIM QC%(1,2,1)|ERASE ZZ|DEFINT K-L|DEFSTR S,T|DEFSNG U-W|DEFDBL D|DEF FNA(X)=X+1|DEF FNB$(A$,B)=A$+STR$(B)|I=FNN(J)|X$=FNS$("q")|DEFUSR=&H9000|DEFUSR1=&H9000|SWAP I,J|SWAP X$,Y$
MID$(X$,1,1)="Q"|MID$(Y$,2)="z"|LSET X$="q"|RSET Y$="q"|X$=MID$(Y$,2,1)|X$=LEFT$(Y$,1)+RIGHT$(Y$,1)|X$=STRING$(3,65)|X$=STRING$(2,"b")|X$=SPACE$(2)+"."|X$=HEX$(J)+OCT$(8)+BIN$(5)|X$=CHR$(66)+STR$(J)|I=VAL("12")+LEN(X$)
I=ASC(Y$)|I=INSTR(Y$,"y")|I=INSTR(2,Y$,"y")|I=ABS(-J)+SGN(J)+INT(2.5)+FIX(-2.5)|I=SQR(4)+SIN(0)+COS(0)+TAN(0)+ATN(0)|I=EXP(0)+LOG(1)|I=CINT(2.4)+CSNG(1)+CDBL(2)|X$=MKI$(16705)|I=CVI("AB")|X$=INKEY$|I=ERR+ERL
PRINT I;J|PRINT X$,Y$;|PRINT TAB(5);"a";SPC(2);"b"|PRINT USING "##.#";I|PRINT USING "& !";X$;Y$|?I,,J|PRINT"a""b"|LPRINT I;J;|LPRINT USING "+##";J;|LPRINT X$ Y$;|WRITE I,X$
LOCATE 3,4|LOCATE 3,4,0|LOCATE ,5|LOCATE 2|CLS|WIDTH 30|SCREEN 0|SCREEN 1|SCREEN 0,0,1|SCREEN ,2|SCREEN 1,1,0,1|COLOR 15,4,7|COLOR ,,5|COLOR 1|KEY 1,"ab"|KEY OFF|KEY ON
VPOKE 6500,J|VPOKE &H1900,65|I=VPEEK(6500)|I=VPEEK(6144)|BASE(0)=0|I=BASE(5)|I=VDP(1)|I=POS(0)+CSRLIN|I=LPOS(0)|PUT SPRITE 0,(10,20),5,1|PUT SPRITE 1,STEP(3,3),6|PUT SPRITE 2,(10,20)|SPRITE$(1)="abc"|X$=SPRITE$(1)
PSET(10,10),5|PRESET(10,10)|PSET STEP(1,1)|LINE(1,1)-(20,20),6|LINE(1,1)-(20,20),6,B|LINE-(9,9),3,BF|LINE STEP(1,1)-STEP(2,2)|CIRCLE(50,50),20,7|CIRCLE(50,50),20,7,0,3,1.5|PAINT(5,5),6,7|DRAW"R5D5"
SOUND 8,0|SOUND 0,J|PLAY"L64C"|PLAY"V0","V0","V0"|I=PLAY(0)|BEEP|MOTOR ON|MOTOR OFF|I=STICK(0)+STRIG(0)|I=PDL(1)+PAD(4)|TIME=0|I=RND(-1)<1|I=TIME<0|CSAVE|TRON:TROFF|TROFF
OPEN"CRT:"FOR OUTPUT AS#1|PRINT#1,"a";I|PRINT#1,USING"##";I|CLOSE#1|CLOSE|LINE INPUT#1,X$|INPUT#1,I|X$=INPUT$(1,#1)|I=EOF(1)|I=LOF(1)|I=LOC(1)|FIELD#1,2 AS X$|GET#1,1|PUT#1,1|MAXFILES=1|I=VARPTR(J)<>0
ERROR 5|ERROR J+3|RESUME NEXT|RESUME|RETURN|NEXT|REM a b|'ab|DATA 1,2|RETURN 8|NEXT I,J|ELSE I=3|I=USR(1)*0|CONT|DELETE 8|RENUM 8,8,8
"""
WORDS = [x for x in STATEMENTS.replace("\n", "|").split("|") if x and x not in ("CSAVE", "RETURN 8", "I=USR(1)*0", "CONT", "DELETE 8", "RENUM 8,8,8", "RESUME", "WRITE I,X$", "I=RND(-1)<1")]
NEW = list(",,,;:()()\"'#$%!&=+-*/^\\ .<>0123456789AEFHBOXI@?") + [" ,", "()", ",,", "STEP", "TO", "AS", "ON", "#1", "X$", "\"a\"", "-1", "256", "32768", "65536", ".5", "THEN", "ELSE", "NOT"]
BAD = ("PEEK", "POKE", "OUT", "INP(", "USR", "WAIT", "STOP:", "END", "NEW", "RUN", "CSAVE", "CLOAD", "BLOAD", "BSAVE", "MERGE", "LOAD", "SAVE", "LIST", "CONT", "AUTO", "INPUT\"")


def mistake(r, s):
    for _ in range(r.choice((1, 1, 1, 1, 2, 3, 0))):
        i = r.randrange(len(s) + 1)
        k = r.randrange(8)
        if k < 2 and i < len(s):
            s = s[:i] + s[i + 1:]
        elif k == 2 and i < len(s):
            s = s[:i] + s[i] + s[i:]
        elif k == 3 and i + 1 < len(s):
            s = s[:i] + s[i + 1] + s[i] + s[i + 2:]
        elif k == 4 and i < len(s):
            s = s[:i] + r.choice(NEW) + s[i + 1:]
        elif k == 5:
            s = s[:i]
        else:
            s = s[:i] + r.choice(NEW) + s[i:]
        if not s:
            s = "I=1"
    return s


def surplus(s):
    """a number behind something that is complete: the originals' RESUME NEXT then goes wrong (docs/known-differences.md). Also a string there, and &B with a blank behind it"""
    return re.search(r"[)$\"%!#A-Z] *([0-9.\"]|&[BHO])|&B|\" *[A-Z0-9(]", re.sub(r"(?<![A-Z])(TO|THEN|ELSE|GOTO|GOSUB|STEP|PRINT|AND|OR|XOR|EQV|IMP|MOD|NOT|READ|RESTORE|LOCATE|WIDTH|SCREEN|COLOR|KEY|SOUND|ERROR|VPOKE|SPRITE|USING|PLAY|DRAW|DATA|REM.*|'.*) *(?=[0-9.\"&])", ";", s))


def allowed(s):
    if re.search(r"E-?[0-9]+(\.|E|-[0-9.]*D)|(BASE|VDP)\([^)]*$|(GOTO|GOSUB|RESTORE|THEN|ELSE|RUN|RESUME) *[0-9]{5}|(BASE|VDP)\([0-9]+[^0-9)]", s):      # a surplus number again; which of two errors comes first
        return False
    if re.search(r"VPEEK(?!\((6500|6144)\))", s):       # other places hold the letters' shapes
        return False
    t = s.replace(" ", "").replace("VPEEK", "").replace("VPOKE", "")
    return not any(b in t for b in BAD) and not (t.endswith("STOP") and "(" not in t) and "INPUT#" not in t.replace("INPUT#1", "") and not ("INPUT" in t and "INPUT#1" not in t and "INPUT$(1,#1" not in t)


def test(r, at, after):
    while True:
        s = mistake(r, r.choice(WORDS))
        if allowed(s) and not s[0].isdigit() and not surplus(s):
            break
    rest = r.choice(["", "", ":K%=K%+4", ":LPRINT\"+\";", " :I=I+10", ":X$=X$+\"r\":K%=9", "\t"]).replace("\t", " ")
    return [(at, f"CLEAR 300:RESTORE 8001:ON ERROR GOTO 9000:SCREEN 1:WIDTH 32:N=0:W%={after - 100}:I=1:J=2:K%=3:X$=\"x\":Y$=\"yy\":DIM ZZ(3):DEF FNN(X)=X*2:DEF FNS$(A$)=A$+\"s\""),
            (at + 1, "VPOKE 6500,7:LOCATE 0,1:GOTO " + str(at + 3)), (at + 3, s + rest),
            (at + 4, "LPRINT\"=\";I;J;K%;\"[\";X$;\"][\";Y$;\"]\";POS(0);CSRLIN;VPEEK(6500);VPEEK(6912);LPOS(0);"),
            (at + 5, f"LPRINT ZZ(1);ZZ(2);FNN(2);:READ X$:LPRINT X$;:GOTO {after}")]


HEAD = ["9 IF W%=0 THEN 100 ELSE LPRINT\"AT 9\";:GOTO 9001", "44 LPRINT\"s\";:RETURN"]
TAIL = ["8001 DATA 1,2,3,4", "8002 DATA abc,\"d,e\", f g ,-5",
        '9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<20 THEN RESUME NEXT ELSE RESUME 9001']


def gen(seed, n=LINES):
    return layout.program(seed, n, test, HEAD, TAIL + [layout.stop(n)], 17)
