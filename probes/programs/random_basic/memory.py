# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""memory -- MAXFILES, CLEAR, RUN, ERASE, DEFxxx and new variables in the middle of a program with open files: gen(seed, n) -> a BASIC program's text.

A test opens files, writes, reads, uses PRINT# and FIELD, and in between does MAXFILES=n, CLEAR with and without numbers, CLOSE, DEFINT and friends, DIM, DEF FN, ON ERROR, READ,
ON INTERVAL GOSUB (never due), FOR and GOSUB that are still open; after each it asks what is left: variables, the DATA place, the function, the error handler, the
files (LOF, EOF, PRINT# of each number), FRE(0) as a difference, VARPTR(#n) as a difference between two files. In the end all files are read back.
A field is always filled before it is printed. Left out: BLOAD of a file that isn't there, as the originals then lose the next file that is written.
"""
import layout

LINES, LIMIT = 25, 1500


class T:
    def __init__(s, r, at, after):
        s.r, s.at, s.after, s.out, s.open = r, at, after, [], {}

    def add(s, x):
        s.out.append((s.at + len(s.out), x))

    def c(s, *a):
        return s.r.choice(a)

    def n(s):
        return s.r.choice(list(s.open) or [1]) if s.r.random() < .7 else s.r.randrange(0, 5)

    def step(s):
        r = s.r
        k = r.randrange(30)
        if k < 5:
            n, f, m = r.randrange(1, 5), s.c("A", "B", "C.D"), s.c("OUTPUT", "OUTPUT", "APPEND", "INPUT")
            s.add(f'OPEN"{f}"FOR {m} AS#{n}')
            s.open[n] = f
        elif k < 9:
            s.add(f"PRINT#{s.n()},{s.c('A;A$', 'A$', 'I%;A#', 'STR$(A)+A$', 'STRING$(200,65)')}")
        elif k == 9:
            s.add(f"{s.c('LPRINT:', '')}MAXFILES={s.c('0', '1', '2', '3', '4', '4', '15', '16', '-1', 'A', '2.6')}:ON ERROR GOTO 9000")
        elif k < 12:
            s.add(s.c("LPRINT:", "") + "CLEAR" + s.c("", "", " 100", " 400", " 0", " 200,&HD000", " 200,&HC800", " 99999", " -1", " 300,&H9000", ",&HCF00", " 100,A") + ":ON ERROR GOTO 9000")
        elif k == 12:
            s.add(s.c("CLOSE", f"CLOSE#{s.n()}", "CLOSE 1,2", "CLOSE#1,#2"))
        elif k == 13:
            s.add(s.c("DEFINT A-C", "DEFSTR Z", "DEFDBL A", "DEFSNG I-N", "DEFINT A:DEFSTR A") + s.c("", ":A=1.7:LPRINT A;", ":LPRINT A;A%;A!;A#;"))
        elif k == 14:
            s.add(s.c("DIM D(5)", "DIM D(200)", "ERASE D", "D(1)=5", "DIM D$(9)", "LPRINT D(1);", "D(3)=D(3)+1:LPRINT D(3);"))
        elif k == 15:
            s.add(s.c("DEF FNA(X)=X+A", "LPRINT FNA(2);", "LPRINT FNA(A);", "DEF FNA$(X$)=X$+A$", 'LPRINT FNA$("k");'))
        elif k < 18:
            s.add(s.c("READ A:LPRINT A;", "READ A$:LPRINT A$;", "RESTORE 8002", "RESTORE"))
        elif k < 21:
            s.add("LPRINT " + s.c("A;A%;A$;A!;", "FRE(0)-F;", 'FRE("");', f"LOF({s.n()});", f"EOF({s.n()});", f"LOC({s.n()});", "I%;A#;", f"VARPTR(#{s.c(1, 2, 3)})-VARPTR(#{s.c(1, 2)});", "ERR;ERL;", "VARPTR(#1)-F;", "F;"))
        elif k == 21:
            s.add(s.c("A=5:A$=\"xyz\"", "A#=1/3:I%=9", "F=FRE(0)", "A$=A$+\"q\"", "SWAP A,B"))
        elif k == 22:
            s.add(s.c("INPUT#%d,A$:LPRINT A$;", "LINE INPUT#%d,A$:LPRINT LEN(A$);", "INPUT#%d,A:LPRINT A;", "A$=INPUT$(2,#%d):LPRINT A$;") % s.n())
        elif k == 23:
            n = r.randrange(1, 4)
            s.add(f'OPEN"R{n}"AS#{n} LEN={s.c(8, 20)}:FIELD#{n},3 AS P$,5 AS Q$:LSET P$="ab":RSET Q$="cd":LPRINT P$;Q$;:PUT#{n},1:LPRINT LOF({n});')
        elif k == 24:
            s.add(s.c("LPRINT P$;Q$;", "PUT#1,1", "LSET P$=A$:LPRINT P$;", "GET#1,1:LPRINT P$;") if any(x[1].startswith('OPEN"R1"') for x in s.out) else "LPRINT 0;")
        elif k == 25:
            s.add(f"GOSUB {8101 + r.randrange(6)}")
        elif k == 26:
            s.add(s.c("FOR I=1 TO 2:LPRINT I:CLEAR:ON ERROR GOTO 9000:NEXT", "FOR I=1 TO 2:LPRINT I:MAXFILES=2:ON ERROR GOTO 9000:NEXT", "FOR I=1 TO 2:LPRINT I;:CLOSE:NEXT"))
        elif k == 27:
            s.add(s.c('KILL"A"', 'NAME"A"AS"E"', 'COPY"A"TO"B"', "LFILES", 'OPEN"GRP:"AS#2', 'OPEN"LPT:"FOR OUTPUT AS#2:PRINT#2,"lp";:CLOSE#2', 'OPEN"CAS:"FOR INPUT AS#9', 'KILL"R1"', "LPRINT DSKF(0);"))
        elif k == 28:
            s.add(s.c("SCREEN 0", "LPRINT PEEK(&HF85F);", "ON INTERVAL=30000 GOSUB 100:INTERVAL ON", "BEEP", 'KEY 1,"x"', "OUT &H98,0", 'PLAY"L64"', "WIDTH 38"))
        else:
            s.add(s.c('SAVE"P":LPRINT"s";', 'BSAVE"M",&HD800,&HD80F:LPRINT"b";', 'BSAVE"M",&HD800,&HD80F:BLOAD"M"', 'BSAVE"M",&HD800,&HD80F'))

    def lines(s):
        s.add(f"LPRINT:CLOSE:CLEAR 300,&HD800:MAXFILES={s.c(1, 2, 3, 4, 4)}:RESTORE {s.c(8001, 8002)}")
        s.add(f"ON ERROR GOTO 9000:N=0:W%={s.after - 100}:POKE &HD900,W%:A=3:A$=\"str\":B=7:DIM D(3):F=0:F=FRE(0)" + s.c("", ":DEF FNA(X)=X*2:DEF FNA$(X$)=\"z\""))
        n = s.r.randrange(6, 19)
        while len(s.out) < n:
            s.step()
        s.add("LPRINT:CLOSE:CLEAR 300,&HD800:MAXFILES=1:DEFSNG A-Z:ON ERROR GOTO 9000:N=30")
        for f in ("A", "B", "C.D", "E"):
            s.add(f"X$=\"\":OPEN\"{f}\"FOR INPUT AS#1:LPRINT\"{f}\";LOF(1);:LINE INPUT#1,X$:LPRINT X$:CLOSE")
        s.add('CLOSE:KILL"*.*"')
        s.add(f"GOTO {s.after}")
        return s.out


TAIL = ["8001 DATA 11,12,13,14", "8002 DATA one,two,three", "8101 LPRINT:CLEAR:ON ERROR GOTO 9000:RETURN:GOTO 9001", "8102 LPRINT 1;:RETURN:GOTO 9001", "8103 LPRINT:MAXFILES=3:ON ERROR GOTO 9000:RETURN:GOTO 9001", "8104 CLOSE:RETURN:GOTO 9001", "8105 ON ERROR GOTO 0:ON ERROR GOTO 9000:RETURN:GOTO 9001", "8106 RESTORE:RETURN:GOTO 9001",
        '9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<60 THEN RESUME NEXT ELSE RESUME 9001']


def gen(seed, n=LINES):
    return layout.program(seed, n, lambda *a: T(*a).lines(), ["9 CLEAR 300,&HD800:MAXFILES=1"], TAIL + [layout.stop(n)], 17).replace("ON W% GOTO", "ON PEEK(&HD900) GOTO")
