# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""flow -- nested GOSUB and FOR, errors and RESUME, ON GOTO and GOSUB, IF, READ and DATA, DEF FN: gen(seed, n) -> a BASIC program's text.

A test is a random nest of blocks: FOR loops that share variables, end with NEXT, NEXT I or NEXT I,J, or are left with GOTO; subroutines, also with RETURN to a line, and
RETURN or NEXT too many; errors of all kinds, in loops, in subroutines and in the error handler of the test itself, which ends with RESUME, RESUME NEXT, RESUME to a line or a
RETURN; READ into all types from odd DATA lines, RESTORE to a line; DEF FN with one or more arguments, a name that is also a variable, an FN in an FN. Each trace
statement prints a letter and the loop variables and counts N; at 40 the test ends, so it always ends.
"""
import layout

LINES, LIMIT = 15, 300


class T:
    def __init__(s, r, at, after):
        s.r, s.at, s.after, s.out, s.subs, s.k = r, at, after, [], [], 0

    def c(s, *a):
        return s.r.choice(a)

    def add(s, *x):
        s.out += x

    def mark(s):
        s.k += 1
        return f"N=N+1:IF N>40 THEN 9001 ELSE LPRINT\"{chr(96 + s.k % 26 or 122)}\";{s.c('I;J;', 'I;', 'J;', 'K%;', 'I;K%;', 'X$;', 'I;J;K%;')}"

    def num(s):
        return s.c("I", "J", "K%", "1", "2", "0", "I+J", "I*2", "K%-I", "-1", "3")

    def string(s):
        return s.c("X$", '"a"', "Y$", "X$+Y$", "STR$(I)", "FNS$(X$)", 'FNS$("q")', "FNT$(X$,I)", "LEFT$(X$,2)")

    def bad(s):
        """a statement with an error"""
        return s.c("ERROR 200", "ERROR 5", "Q=1/0", "X$=1", "I=X$", "NEXT", "NEXT Z", "RETURN", "GOTO 5", "GOSUB 5", "READ I", "Q=ASC(\"\")", "ZZ(11)=1", "RESUME", "FOO", "Q=(1", "K%=99999", "ON -1 GOTO 100",
                   "ON 300 GOSUB 100", "RESTORE 5", "ERROR 0", "ERROR 300", "Q=FNU(1)", "Q=FNN(X$)", "DIM ZZ(1):DIM ZZ(1)", "LOCATE 1,1,X$", "Q=SQR(-1)", "PRINT 1E60*1E60", "Q=1E-60*1E-60", "RUN 5", "X$=STRING$(300,65)",
                   "FOR X$=1 TO 2", "MID$(X$,0)=\"a\"", "Q=LOG(0)", "THEN", "ELSE LPRINT 1", "Q=VAL(1)", "NEXT I,Z")

    def data(s):
        return s.c(*["RESTORE " + str(8001 + i) for i in range(12)], "RESTORE", "READ " + s.c("I", "J", "K%", "X$", "Y$", "Q#"), "READ " + s.c("X$,Y$", "I,X$", "K%,Q#", "ZZ(I),X$", "X$,ZZ(1)")) + s.c(
            "", ":LPRINT X$;\"/\";Y$;\"/\";I;K%;Q#;")

    def fn(s):
        return s.c("DEF FNN(X)=X*2+I", "DEF FNN(I)=I+J", "DEF FNN(X,Y)=X-Y", "DEF FNS$(A$)=A$+\"s\"", "DEF FNS$(X$)=X$+Y$", "DEF FNT$(A$,I)=A$+STR$(I)", "DEF FNN=J+1", "DEF FNN(X)=FNN(X)", "DEF FNN%(X)=X/3", "DEF FNN(A$)=LEN(A$)",
                   "LPRINT FNN(3);", "LPRINT FNN(I);FNS$(\"z\");", "LPRINT FNN(1,2);", "LPRINT FNN;", "LPRINT FNT$(FNS$(Y$),J);", "LPRINT FNN(FNN(2));", "LPRINT FNS$(1);", "LPRINT FNN(X$);", "LPRINT FNN%(7);", "FNN=3:LPRINT FNN(1);")

    def simple(s):
        k = s.r.randrange(24)
        if k < 10:
            return s.mark()
        if k < 13:
            return s.c("I", "J", "K%") + "=" + s.num()
        if k < 15:
            return s.bad()
        if k < 18:
            return s.data()
        if k < 21:
            return s.fn()
        if k == 21:
            return s.c("X$", "Y$") + "=" + s.string()
        if k == 22:
            return "LPRINT " + s.string() + ";"
        return s.c("SWAP I,J", "LPRINT ERR;ERL;", "DEFINT I", "DEFSTR J", "DEFDBL I", "K%=K%+1", "IF I THEN I=0", "ERASE ZZ", "LPRINT:CLEAR")

    def cond(s):
        return s.c("I=1", "I>J", "J", "K%=2", "I<>2", "X$=Y$", "NOT I", "I AND 1", "N>5")

    def block(s, d):
        """lines, with the place of a line as {n} still to be filled in: a line is a list [text]"""
        r = s.r
        for _ in range(r.randrange(1, 4)):
            k = r.randrange(16)
            if d == 0 or k < 5:
                s.add([":".join(s.simple() for _ in range(r.randrange(1, 4)))])
            elif k < 9:
                v = s.c("I", "J", "K%", "I")
                a, b = s.c(("1", "2"), ("1", "3"), ("0", "J"), ("3", "1"), ("I", "3"), ("1", "I"))
                step = s.c("", "", "", " STEP -1", " STEP 2", " STEP .5", " STEP 0" if r.random() < .3 else "")
                s.add([f"FOR {v}={a} TO {b}{step}:{s.mark()}"])
                s.block(d - 1)
                if r.random() < .15:
                    s.add([f"IF {s.cond()} THEN @{r.randrange(1, 5)}"])
                s.add([s.c("NEXT", "NEXT", "NEXT", f"NEXT {v}", f"NEXT {v}", s.c("NEXT I,J", "NEXT J", "NEXT I", "NEXT K%,I"))])
            elif k < 12:
                line = [""]
                s.add(line)
                s.subs.append(line)
                line.append(s.c("GOSUB #", "GOSUB #", "GOSUB #:" + s.mark(), f"ON {s.num()} GOSUB #,#", f"IF {s.cond()} THEN GOSUB #:LPRINT\"T\"; ELSE LPRINT\"F\";", f"ON {s.num()} GOSUB @1,#,@2"))
                line.append(d - 1)
            elif k == 12:
                s.add([f"IF {s.cond()} THEN {s.simple().replace('IF', 'IF ')}"])
            elif k == 13:
                s.add([f"IF {s.cond()} THEN {s.c('@1', '@2', '@3', 'LPRINT 1;')} ELSE {s.c('@1', '@2', 'LPRINT 2;', 'IF J THEN LPRINT 3; ELSE LPRINT 4;')}"])
            elif k == 14:
                s.add([s.c(f"ON {s.num()} GOTO @1,@2,@3", f"GOTO @{r.randrange(1, 4)}", f"ON {s.cond()}+2 GOTO @1,@2")])
            else:
                s.add([f"ON ERROR GOTO {s.c('9000', '!', '!')}"])

    def lines(s):
        r = s.r
        s.add([f"CLEAR 300:RESTORE {r.randrange(8001, 8013)}:ON ERROR GOTO {s.c('9000', '9000', '!')}"], [f"DEFSNG A-Z:N=0:W%={s.after - 100}:I=0:J=0:K%=0:X$=\"x\":Y$=\"yy\":DEF FNS$(A$)=A$+\"s\""])
        s.block(3)
        s.add([s.mark()], [f"GOTO {s.after}"])
        n = 0
        while n < len(s.subs) and len(s.out) < 90:
            line = s.subs[n]
            n += 1
            line[0] = line[1].replace("#", "%d" % (s.at + len(s.out)))
            s.block(min(line[2], 1 if n > 3 else 3))
            s.add([s.c("RETURN", "RETURN", "RETURN", "RETURN", "RETURN:LPRINT\"U\";", f"RETURN @{r.randrange(1, 4)}")])
        for line in s.subs[n:]:
            line[0] = "LPRINT\"-\";"
        # the test's own handler
        s.add([f"GOTO {s.after}"])
        s.handler = s.at + len(s.out)
        s.add([f"N=N+1:LPRINT\"H\";ERR;ERL;:IF N>40 THEN RESUME 9002"])
        if r.random() < .15:
            s.add([s.c(s.bad() if r.random() < .3 else "LPRINT ERL;", "GOSUB 8900", "FOR J=1 TO 2:LPRINT J;:NEXT", "ON ERROR GOTO 9000")])
        end = s.at + next(i for i, x in enumerate(s.out) if x[0] == f"GOTO {s.after}")
        s.add([s.c("RESUME NEXT", "RESUME NEXT", f"RESUME {end - 1}", "I=I+1:J=J+1:RESUME", "IF ERR=1 OR ERR=3 THEN RESUME NEXT ELSE RESUME 0", f"RESUME {end}")])
        out = []
        for i, x in enumerate(s.out):
            t = x[0].replace("!", str(s.handler))
            for k in range(-4, 5):
                t = t.replace(f"@{k}", str(max(s.at, min(s.handler - 1, s.at + i + k + (k > 0)))))
            out.append((s.at + i, t))
        return out


TAIL = ["8001 DATA 1,2,3", "8002 DATA abc,\"d,e\", f g ,-5", "8003 DATA", "8004 DATA ,,", "8005 DATA 1.5E2,&HFF,1e3 , 7 8", "8006 DATA \"unclosed", "8007 REM DATA 9", "8008 I=0:DATA in,line:I=1", "8009 DATA 'x,y:DATA 4", "8010 DATA 40000,-40000,1D3,12345678901",
        "8011 DATA \"a\" ,\"c\" ,d\"e\"", "8012 DATA 5%,6#,7!,8", "8900 LPRINT\"s\";:RETURN",
        '9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<40 THEN RESUME NEXT ELSE RESUME 9001', "9002 GOTO 9001"]


def gen(seed, n=LINES):
    p = layout.program(seed, n, lambda *a: T(*a).lines(), ["9 GOTO 100"], TAIL + [layout.stop(n)], 13)
    return p


if __name__ == "__main__":
    print(gen(1, 5).replace("\r", ""))
