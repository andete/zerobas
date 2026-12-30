# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""ramdisk -- random statements on files in the MSX2's RAM disk: gen(seed, n) -> a BASIC program's text.

As files.py, with names on MEM:, a RAM disk of a random size for each test, CALL MFILES (read back from the screen as character codes), MKILL and MNAME, FPOS, and SAVE of
the program's first lines is left out. The NMS 8250 has another RAM disk; the answers to compare with are those of the other originals.
"""
import random

import files

LINES, LIMIT = 24, 900
MSX2 = True        # not for the MSX1s


class T(files.T):
    def __init__(s, r):
        super().__init__(r)
        s.names = ["MEM:" + x for x in r.sample(["A.DAT", "B.DAT", "C", "D.X", "E1", "F.BAS"], 4)]
        s.add("CALL MEMINI" + s.c("", "", "(1023)", "(1535)", "(2000)", "(2560)", "(9000)", "(32767)", "(1022)", "(0)", "(-1)", "(767)", "(32000)"))

    def name(s, made=True):
        if s.r.random() < .06:
            return "MEM:" + s.c("", "*.DAT", "A..B", "LONGNAME12.EXTRA", "a.dat", " A.DAT", "A .DAT", "NONE.DAT", ".DAT", "A.D?T", "A/B.DAT", "A:", "A,B", "A.")
        return s.r.choice(s.made if made and s.made and s.r.random() < .9 else s.names)

    def do_open(s, mode=None, name=None):
        if (mode or s.r.random() < .97) and mode != "R":
            mode = mode or s.c(*(("OUTPUT", "INPUT", "INPUT", "APPEND", "APPEND") if s.made else ("OUTPUT", "OUTPUT", "OUTPUT", "APPEND")))
        else:
            s.add(f'OPEN"{s.name()}" AS #{s.r.randrange(1, 4)}')
            return
        super().do_open(mode, name)

    def op_open(s):
        s.do_open(s.c(*(("OUTPUT", "INPUT", "INPUT", "APPEND", "APPEND") if s.made else ("OUTPUT",))))

    def op_print(s):
        if s.r.random() < .2:       # much: a small RAM disk becomes full
            s.add(f"FOR I=1 TO {s.r.randrange(1, 9)}:PRINT#{s.channel('OUTPUT', 'APPEND')},STRING${(s.r.randrange(1, 256), s.r.randrange(65, 91))}{s.c('', ';')}:NEXT".replace(", ", ","))
        else:
            super().op_print()

    def op_stat(s):
        n = s.channel("OUTPUT", "APPEND", "INPUT")
        for f in s.r.sample(["EOF", "LOC", "LOF", "FPOS"], s.r.randrange(1, 5)):
            s.add(f"LPRINT\"{f}\";{f}({n})")

    def op_file(s):
        k = s.r.randrange(10)
        a, b = s.name(), s.name(False)
        w = (lambda x: x[4:]) if s.r.random() < .8 else (lambda x: x)
        if s.r.random() < .5 and s.open:
            s.add("CLOSE")
            s.open.clear()
        busy = {f[0] for f in s.open.values()}
        if k < 3:
            s.add(f'CALL MKILL("{w(a)}")')
            if a in s.made and a not in busy:
                s.made.remove(a)
        elif k < 6:
            s.add(f'CALL MNAME("{w(a)}" AS "{w(b)}")')
            if a in s.made and a not in busy and b in s.names and b not in s.made:
                s.made[s.made.index(a)] = b
        elif k < 9:
            s.add("CLS:CALL MFILES:GOSUB 850")
        else:
            s.add(s.c("CALL MEMINI", "CALL MEMINI(2000)", f'KILL"{a}"', "CALL MFILES(1)", "CALL MKILL", 'CALL MNAME("A")', f'NAME"{a}" AS "{b}"', "CLOSE:CALL MEMINI(1791)"))

    def op_lset(s):
        pass


def gen(seed, n=LINES):
    r = random.Random(seed * 7927)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 100 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        t = T(r)
        for k, x in enumerate(t.lines() + ["CLOSE:CLS:CALL MFILES:GOSUB 850", "RETURN"]):
            subs.append(f"{at + k} {x}")
    tail = files.TAIL + ['850 LPRINT"M";:FOR Y=0 TO CSRLIN:X$="":FOR X=0 TO 38:X$=X$+CHR$(VPEEK(Y*40+X)):NEXT:Q!=0:FOR X=1 TO 39:Q!=Q!+X*(ASC(MID$(X$,X))-32):NEXT:LPRINT Q!;:NEXT:LPRINT:RETURN']
    head = ["5 SCREEN 0:WIDTH 40:KEY OFF"] + files.HEAD
    return "\r\n".join(head + main + [f"{100 + n} END"] + sorted(tail, key=lambda x: int(x.split()[0])) + subs) + "\r\n"
