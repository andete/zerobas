# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""files -- random statements on files on a disk: gen(seed, n) -> a BASIC program's text.

A test is a subroutine (GOSUB from line 100+i) of 4 to 14 lines with up to three files open: OPEN in all modes and with LEN=, PRINT#, PRINT# USING,
INPUT#, LINE INPUT#, INPUT$, EOF, LOC, LOF, FIELD, LSET, RSET, GET, PUT, KILL, NAME, COPY, LFILES, DSKF, CLOSE, and the errors of all these. It ends with CLOSE
and KILL, so a test does not see the files of an earlier one.

A program always ends: it has no loop but the one that prints a string. An error prints E and its number and the program goes on.
A string is printed as its characters, the others as <number>, and its length; of a long one the first 20 characters and the sum of all.

PRINT# has no `,` between its items and no TAB(: the column these count from in a file differs between the originals.
It never shows bytes it did not write (what is behind a file's end can be a machine's old memory): a GET only when the record is inside LOF, a PUT
only when it leaves no hole, a FIELD always covers the whole record, and all its fields get a value before anything prints or writes them.
"""
import random

LINES = 30
OURS_FIRST = True   # a program that shows what the memory held would differ between ours: the originals don't get it
LIMIT = 600       # seconds of the machine's time
HEAD = ["10 MAXFILES=5", "20 CLEAR 1500:MAXFILES=5:ON ERROR GOTO 9000", '30 A$="HELLO":B$="-12.5E3":C$="abc,DEF":E$="":A%=7:C!=3.14159:E#=123456789.012345#']
TAIL = ["800 IF LEN(X$)>40 THEN 830", '810 FOR Q=1 TO LEN(X$):Q%=ASC(MID$(X$,Q)):IF Q%<33 OR Q%>126 THEN LPRINT"<";MID$(STR$(Q%),2);">"; ELSE LPRINT CHR$(Q%);',
        '820 NEXT:LPRINT"/";LEN(X$):RETURN', "830 Q!=0:FOR Q=1 TO LEN(X$):Q!=Q!+Q*ASC(MID$(X$,Q)):NEXT:L$=X$:X$=LEFT$(X$,20):GOSUB 810:X$=L$:LPRINT\"SUM\";Q!;LEN(X$):RETURN",
        '9000 LPRINT"E";ERR:RESUME NEXT']


class T:
    """one test"""

    def __init__(s, r):
        s.r = r
        s.out = []
        s.open = {}         # number -> [name, mode, record length, [(variable, width)...]]
        s.names = r.sample(["A.DAT", "B.DAT", "C", "D.X"], 3)
        s.made = []

    def c(s, *a):
        return s.r.choice(a)

    def add(s, x):
        s.out.append(x)

    def name(s, made=True):
        r = s.r
        if r.random() < .06:
            return s.c("", "*.DAT", "A..B", "LONGNAME12.EXTRA", "a.dat", " A.DAT", "A .DAT", "Z:A.DAT", "A:A.DAT", "NONE.DAT", ".DAT", "A.D?T", "A/B.DAT", "A:", "A,B", "A.", "XYZ:A")
        if made and s.made and r.random() < .9:
            return r.choice(s.made)
        return r.choice(s.names)

    def num(s):
        r = s.r
        return s.c(str(r.randrange(-40000, 70000)), "%.*f" % (r.randrange(1, 6), r.uniform(-999, 999)), "1/3", "A%", "C!", "E#", "1E%+d" % r.randrange(-20, 20), "0", "-.5")

    def st(s):
        r = s.r
        k = r.randrange(14)
        if k < 4:
            return s.c("A$", "B$", "C$", "E$")
        if k < 9:
            return '"' + "".join(r.choice("0123456789.-E abcXYZ,;&") for _ in range(r.randrange(0, 14))) + '"'
        if k == 9:
            return "CHR$(34)+" + s.st() + "+CHR$(34)"
        if k == 10:
            return "CHR$(%d)" % s.c(0, 9, 10, 13, 26, 27, 34, 127, 200, 255)
        if k == 11:
            return s.st() + "+CHR$(%d)+" % s.c(9, 10, 13, 34, 44, 32, 1) + s.st()
        if k == 12:
            return "STRING$(%d,%d)" % (r.randrange(0, 256), r.randrange(65, 91))
        return "SPACE$(%d)+" % r.randrange(5) + s.st()

    def channel(s, *modes):
        """an open channel of these modes, sometimes any number"""
        fit = [n for n, f in s.open.items() if f[1] in modes]
        if fit and s.r.random() < .95:
            return s.r.choice(fit)
        return s.r.choice(list(s.open) or [1]) if s.r.random() < .7 else s.r.randrange(0, 7)

    def do_open(s, mode=None, name=None):
        r = s.r
        free = [n for n in range(1, 4) if n not in s.open]
        n = r.choice(free) if free and r.random() < .95 else r.randrange(0, 7)
        busy = {f[0] for f in s.open.values()}
        idle = [x for x in s.made if x not in busy]
        if idle:
            mode = mode or s.c("OUTPUT", "INPUT", "INPUT", "APPEND", "APPEND", "R", "R")
        else:
            mode = mode or (s.c("OUTPUT", "OUTPUT", "R", "R") if r.random() < .95 else s.c("APPEND", "INPUT"))
        if not name:
            name = s.name(mode != "OUTPUT" or r.random() < .3)
            new = [x for x in s.names if x not in busy]
            if name in busy and r.random() < .85:       # a file can be open once
                name = r.choice(idle or new or s.names)
            if mode in ("INPUT", "APPEND") and idle and name not in s.made and r.random() < .9:
                name = r.choice(idle)
        length = 256
        ln = ""
        if mode == "R" and r.random() < .85 or r.random() < .05:
            length = s.c(1, 2, 7, 10, 16, 20, 32, 50, 100, 128, 200, 255, 256)
            ln = " LEN=%d" % length
        if r.random() < .02:
            ln = " LEN=%s" % s.c("0", "257", "-1", "300", "A$")
        s.add('OPEN"%s"%s AS %s%d%s' % (name, "" if mode == "R" else " FOR " + mode, s.c("#", ""), n, ln))
        if name in s.names + s.made and name not in busy and (mode in ("OUTPUT", "R") or name in s.made) and n not in s.open and 0 < n < 6 and ln not in (" LEN=0", " LEN=257", " LEN=-1", " LEN=300", " LEN=A$"):
            s.open[n] = [name, mode, length, []]
            if name not in s.made and mode != "INPUT":
                s.made.append(name)
            if mode == "R":
                s.add(f"R{n}=0")
                s.do_field(n)

    def do_field(s, n):
        r = s.r
        f = s.open[n]
        left = f[2]
        parts = []
        v = [f"A{n}$", f"B{n}$", f"C{n}$", f"D{n}$"]
        while left > 0:
            w = left if len(parts) == 3 else min(left, s.c(2, 4, 8, 1, 5, 10, 20, left, left))
            parts.append((v[len(parts)], w))
            left -= w
        if parts[0][1] == 256:      # that is an error, and PUT would write what the memory held
            parts = [(v[0], 255), (v[1], 1)]
        if r.random() < .06:
            s.add(f"FIELD#{n},{f[2]} AS A{n}$,{r.randrange(1, 9)} AS B{n}$")
        s.add(f"FIELD {s.c('#', '')}{n}," + ",".join(f"{w} AS {x}" for x, w in parts))
        f[3] = parts
        s.do_lset(n, True)

    def do_lset(s, n, every=False):
        f = s.open[n]
        for v, w in f[3] if every else [s.r.choice(f[3])]:
            if every:       # blanks first: the next one can fail with String too long
                s.add(f'LSET {v}=""')
            x = s.st()
            if w in (2, 4, 8) and s.r.random() < .6:
                x = {2: "MKI$", 4: "MKS$", 8: "MKD$"}[w] + "(" + s.c(str(s.r.randrange(-32768, 32768)), "A%", "123") + ")"
            s.add(f"{s.c('LSET ', 'LSET ', 'RSET ')}{v}={x}")

    def do_show(s, n):
        f = s.open[n]
        for v, w in s.r.sample(f[3], s.r.randrange(1, len(f[3]) + 1)):
            if w in (2, 4, 8) and s.r.random() < .3:
                s.add(f"LPRINT {({2: 'CVI', 4: 'CVS', 8: 'CVD'})[w]}({v})")
            else:
                s.add(f"X$={v}:GOSUB 800")

    def step(s):
        r = s.r
        kinds = {f[1] for f in s.open.values()}
        ops = ["open", "stat", "stat", "wrong"]
        if len(s.open) > 1:
            ops += ["close"]
        if kinds & {"OUTPUT", "APPEND"}:
            ops += ["print"] * 6 + ["reopen"] * 2
        if "INPUT" in kinds:
            ops += ["input"] * 8
        if "R" in kinds:
            ops += ["put"] * 4 + ["get"] * 4 + ["lset"] * 2 + ["reopen", "field"]
        if s.made:
            ops += ["file"] * 2
        getattr(s, "op_" + r.choice(ops))()

    def op_open(s):
        s.do_open()

    def op_close(s):
        n = s.channel("OUTPUT", "APPEND", "INPUT", "R")
        s.add(f"CLOSE {s.c('#', '')}{n}")
        s.open.pop(n, None)

    def op_reopen(s):
        """what was written is read"""
        n = s.channel("OUTPUT", "APPEND", "R")
        f = s.open.pop(n, None)
        s.add(f"CLOSE#{n}")
        if f:
            mode = s.c("INPUT", "INPUT", "INPUT", "APPEND", "R")
            if mode == "R":
                s.do_open("R", f[0])
                return
            s.add(f'OPEN"{f[0]}" FOR {mode} AS #{n}')
            s.open[n] = [f[0], mode, 256, []]

    def op_print(s):
        r = s.r
        n = s.channel("OUTPUT", "APPEND")
        k = r.randrange(10)
        if k == 0:
            s.add(f'PRINT#{n},USING"{s.c("###.##", "**#####", "+#.##^^^^", "!", "_##", "#", "##,###.#-")}";' + (s.num() if r.random() < .9 else s.st()))
        else:
            v = [s.st() if r.random() < .6 else s.num() for _ in range(r.randrange(1, 5))]
            x = v[0]
            for y in v[1:]:
                x += s.c(";", ";", ';",";', ";", ' ";"') + y if x[-1:] != "$" else s.c(";", ";", ';",";') + y
            s.add(f"PRINT#{n},{x}{s.c('', '', '', ';', '')}")

    def op_input(s):
        r = s.r
        n = s.channel("INPUT")
        k = r.randrange(10)
        s.add('X$="?":Y%=-9:Y!=-9:Y#=-9')
        if k < 3:
            s.add(f"LINE INPUT#{n},X$:GOSUB 800")
        elif k < 5:
            s.add(f"X$=INPUT$({s.c(1, 2, 3, 5, 9, 20, 100, 255, r.randrange(0, 256))},{s.c('#', '')}{n}):GOSUB 800")
        elif k < 7:
            s.add(f"INPUT#{n},X$:GOSUB 800")
        elif k < 9:
            v = s.c("Y%", "Y!", "Y#")
            s.add(f"INPUT#{n},{v}:LPRINT {v}")
        else:
            s.add(f"INPUT#{n},X$,Y!,Y#:LPRINT Y!;Y#:GOSUB 800")

    def op_stat(s):
        n = s.channel("OUTPUT", "APPEND", "INPUT", "R")
        for f in s.r.sample(["EOF", "LOC", "LOF"], s.r.randrange(1, 4)):
            s.add(f"LPRINT\"{f}\";{f}({n})")

    def rec(s, n):
        return s.c(1, 1, 2, 2, 3, 4, s.r.randrange(1, 40))

    def op_get(s):
        n = s.channel("R")
        f = s.open.get(n)
        if not f or f[1] != "R":
            s.add(f"GET#{n},1")
        elif s.r.random() < .5:
            s.add(f"R=R{n}+1:IF R*{f[2]}<=LOF({n}) THEN GET{s.c('#', ' ')}{n}:R{n}=R ELSE LPRINT\"NO\"")
            s.do_show(n)
        else:
            s.add(f"R={s.rec(n)}:IF R*{f[2]}<=LOF({n}) THEN GET#{n},R:R{n}=R ELSE LPRINT\"NO\"")
            s.do_show(n)

    def op_put(s):
        n = s.channel("R")
        f = s.open.get(n)
        if not f or f[1] != "R":
            s.add(f"PUT#{n},1")
        elif s.r.random() < .5:
            s.add(f"R=R{n}+1:IF (R-1)*{f[2]}<=LOF({n}) THEN PUT{s.c('#', ' ')}{n}:R{n}=R ELSE LPRINT\"NO\"")
        else:
            s.add(f"R={s.rec(n)}:IF (R-1)*{f[2]}<=LOF({n}) THEN PUT#{n},R:R{n}=R ELSE LPRINT\"NO\"")

    def op_lset(s):
        n = s.channel("R")
        if s.open.get(n, [0, 0])[1] == "R":
            s.do_lset(n)

    def op_field(s):
        n = s.channel("R")
        if s.open.get(n, [0, 0])[1] == "R":
            s.do_field(n)

    def op_file(s):
        k = s.r.randrange(9)
        a, b = s.name(), s.name(False)
        if s.r.random() < .5 and s.open:
            s.add("CLOSE")
            s.open.clear()
        busy = {f[0] for f in s.open.values()}
        if k < 2:
            s.add(f'KILL"{a}"')
            if a in s.made and a not in busy:
                s.made.remove(a)
        elif k < 5:
            s.add(f'NAME"{a}" AS "{b}"')
            if a in s.made and a not in busy and b in s.names and b not in s.made:
                s.made[s.made.index(a)] = b
        elif k < 7:
            s.add(f'COPY"{a}" TO "{b}"')
            if a in s.made and a not in busy and b in s.names and b not in s.made:
                s.made.append(b)
        elif k == 7:
            s.add("LFILES" + s.c('"*.DAT"', f'"{a}"', '"?.*"', '"NONE"'))
        else:
            s.add("LPRINT DSKF(0)")

    def op_wrong(s):
        """a statement on a channel of any mode, or on none"""
        n = s.c(*(list(s.open) or [1]), s.r.randrange(0, 7))
        f = s.open.get(n)
        x = s.c("PRINT#{0},A$", "LINE INPUT#{0},X$", "INPUT#{0},Y!", "X$=INPUT$(1,#{0})", "FIELD#{0},1 AS X1$", "PUT#{0},0", "GET#{0},0", "LPRINT LOC({0})", "CLOSE#{0}", "PRINT#{0},",
                "GET#{0},-1", "PUT#{0},A$", "INPUT#{0},X$")
        if f and f[1] == "R" and x.startswith("FIELD"):     # would leave bytes without a value? no: the whole record has one already
            x = "FIELD#{0},%d AS X1$" % (f[2] + 1 if f[2] < 255 else 256)
        s.add(x.format(n))
        if x.startswith("CLOSE"):
            s.open.pop(n, None)

    def lines(s):
        s.do_open()
        n = s.r.randrange(5, 15)
        while len(s.out) < n:
            s.step()
        return s.out


def gen(seed, n=LINES):
    r = random.Random(seed * 7919)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 100 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        body = T(r).lines()
        for x in body:
            subs.append(f"{at} {x}")
            at += 1
        subs.append(f'{at} CLOSE:KILL"*.*"')
        subs.append(f"{at + 1} RETURN")
    return "\r\n".join(HEAD + main + [f"{100 + n} END"] + TAIL + subs) + "\r\n"
