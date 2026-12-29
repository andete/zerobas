# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""strings -- strings in little string space, arrays and ERASE in little memory: gen(seed, n) -> a BASIC program's text.

A test starts with CLEAR of 0 to 300 bytes of string space, and often with a top of memory a little above the program (its end is in the two bytes at
&HF6C2, a published address), so that Out of string space (14) and Out of memory (7) happen. Then 4 to 14 of: string assignments (constants, sums, LEFT$, MID$,
SPACE$, STRING$, STR$), strings that grow in a loop, string arrays, MID$()=, LSET, RSET, SWAP, READ, DEF FN with strings, DIM and ERASE of all types. The error handler gives back an array of 200 bytes first, so that it has memory itself. FRE("") is printed often, FRE(0) as the difference to the start of the test; in the end all strings are printed.
LSET and RSET get a variable with a string of its own, as the originals garble a joined text that goes into a constant.
The FRE("") at the start is for the MSX1 originals: after CLEAR with an address they spoil strings at the first one.
"""
import layout

LINES, LIMIT = 40, 900


class T:
    def __init__(s, r, at, after):
        s.r, s.at, s.after, s.out = r, at, after, []

    def add(s, x):
        s.out.append((s.at + len(s.out), x))

    def here(s):
        return s.at + len(s.out)

    def c(s, *a):
        return s.r.choice(a)

    def var(s):
        return s.c("A$", "A$", "B$", "C$", "D$", "S$(%d)" % s.r.randrange(0, 6), "S$(I%)", "T$(1,%d)" % s.r.randrange(4))

    def k(s, top=40):
        r = s.r
        return str(r.randrange(top) if r.random() < .93 else s.c(0, 255, 256, 200, 128, -1))

    def text(s):
        r = s.r
        return '"' + "".join(r.choice("abcdefgh0123 XYZ") for _ in range(r.randrange(0, 16))) + '"'

    def ex(s, d=2):
        r = s.r
        if d == 0 or r.random() < .25:
            return s.var() if r.random() < .65 else s.text()
        k = r.randrange(12)
        if k < 4:
            return s.ex(d - 1) + "+" + s.ex(d - 1)
        if k == 4:
            return f"LEFT$({s.ex(d - 1)},{s.k(12)})"
        if k == 5:
            return f"RIGHT$({s.ex(d - 1)},{s.k(12)})"
        if k == 6:
            return f"MID$({s.ex(d - 1)},{r.randrange(1, 9)}" + (f",{s.k(12)})" if r.random() < .7 else ")")
        if k == 7:
            return f"STRING$({s.k()},{r.randrange(65, 91) if r.random() < .6 else s.ex(d - 1)})"
        if k == 8:
            return f"SPACE$({s.k(20)})"
        if k == 9:
            return s.c("STR$(%d)", "HEX$(%d)", "OCT$(%d)") % r.randrange(0, 30000)
        if k == 10:
            return f"FN{s.c('A', 'B')}$({s.ex(d - 1)})"
        return "(" + s.ex(d - 1) + ")"

    def step(s):
        r = s.r
        k = r.randrange(26)
        v = s.var()
        if k < 6:
            s.add(f"{v}={s.ex()}")
        elif k < 9:
            s.add('LPRINT FRE("");')
        elif k == 9:
            s.add(f"FOR I%=1 TO {r.randrange(2, 40)}:{s.c('A$', 'B$')}={s.c('A$+CHR$(64+I%)', 'CHR$(64+I%)+A$', 'B$+A$', 'LEFT$(A$,I%)', s.text() + '+B$')}:NEXT")
        elif k == 10:
            s.add(f"FOR I%=0 TO {r.randrange(1, 8)}:S$(I%)={s.c('STRING$(I%*3,48+I%)', 'A$', 'A$+STR$(I%)', s.text(), 'S$(I%)+S$(I%)')}:NEXT")
        elif k == 11:
            s.add(f"MID$({v},{r.randrange(1, 8)}{',' + s.k(9) if r.random() < .5 else ''})={s.ex(1)}")
        elif k == 12:
            s.add(f'{v}={v}+""')
            s.add(f"{s.c('LSET', 'RSET')} {v}={s.ex(1)}")
        elif k == 13:
            s.add(f"SWAP {v},{s.var()}")
        elif k == 14:
            s.add(f"READ {v}" + ("," + s.var() if r.random() < .3 else ""))
        elif k == 15:
            s.add(f"DEF FN{s.c('A', 'B')}$(X$)={s.c('X$+X$', 'LEFT$(X$,3)', 'X$+A$', 'A$', 'CHR$(65)+X$', 'STRING$(9,X$)')}")
        elif k == 16:
            s.add("ERASE " + s.c("S$", "S$", "T$", "Q%", "Q#", "U$", "S$,T$"))
        elif k < 19:
            s.add("DIM " + s.c("S$(%d)" % r.randrange(0, 30), "Q%%(%d)" % r.randrange(0, 600), "Q#(%d,%d)" % (r.randrange(9), r.randrange(9)), "U$(%d,%d)" % (r.randrange(9), r.randrange(9)),
                               "Q!(%d)" % r.randrange(400), "T$(%d,%d)" % (r.randrange(1, 4), r.randrange(3, 6)), "Q%(-1)", "S$(%d),Q%%(%d)" % (r.randrange(9), r.randrange(99))))
        elif k == 19:
            s.add(f"Q{s.c('%', '#', '!')}({r.randrange(0, 13)})={r.randrange(99)}:LPRINT Q%(1);Q!(2);Q#({r.randrange(4)}{s.c('', ',1')});")
        elif k == 20:
            s.add("LPRINT FRE(0)-F;")
        elif k == 21:
            s.add(f"LPRINT LEN({s.ex()});")
        elif k == 22:
            s.add(f"IF {s.ex(1)}{s.c('=', '<', '>', '<>')}{s.ex(1)} THEN LPRINT\"Y\"; ELSE LPRINT\"N\";")
        elif k == 23:
            s.add(f"LPRINT INSTR({s.ex(1)},{s.ex(1)});")
        else:
            s.add(f"LPRINT {s.ex(1)};")

    def lines(s):
        r = s.r
        space = s.c(0, 1, 5, 20, 40, 60, 100, 200, r.randrange(300))
        s.tight = r.random() < .5
        top = f"PEEK(&HF6C2)+256*PEEK(&HF6C3)+{r.randrange(1500, 3200)}" if s.tight else "&HD000"
        s.add(f"CLEAR 200,&HD000:RESTORE {r.randrange(8001, 8005)}:ON ERROR GOTO 9000:CLEAR {space},{top}")
        s.add(f"ON ERROR GOTO 9000:N=0:D=0:J=0:I%=0:F=0:W%={s.after - 100}:DIM Z%(99):F=FRE(0):Q=FRE(\"\")")
        if r.random() < .9:
            s.add(f"DEF FNA$(X$)={s.c('X$+X$', 'LEFT$(X$,3)', 'X$+A$', 'A$')}:DEF FNB$(X$)={s.c('CHR$(65)+X$', 'B$', 'X$', 'MID$(X$,2)')}")
        n = r.randrange(5, 16)
        while len(s.out) < n:
            s.step()
        s.add('LPRINT FRE("");LEN(A$);LEN(B$);LEN(C$);LEN(D$)')
        s.add("LPRINT A$:LPRINT B$:LPRINT C$:LPRINT D$")
        s.add("FOR I%=0 TO 5:LPRINT S$(I%);\"/\";:NEXT")
        s.add(f"GOTO {s.after}")
        return s.out


TAIL = ['8001 DATA alpha,"beta, gamma",  delta  ,,12.50', '8002 DATA "",one two three four five six seven,"x"', "8003 DATA abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyz", "8004 DATA last",
        '9000 ERASE Z%:N=N+1:LPRINT"E";ERR;ERL;:DIM Z%(99):IF N<40 THEN RESUME NEXT ELSE RESUME 9001']


def gen(seed, n=LINES):
    return layout.program(seed, n, lambda *a: T(*a).lines(), ["10 REM"], TAIL + [layout.stop(n)], 11)
