# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""nesting -- MAXFILES and CLEAR in a running program, with GOSUB and FOR open to some depth and two or more files open: gen(seed, n) -> a BASIC program's text.

A test does two to four rounds. A round waits for a random time and has a comment of random length (the place and the moment of the change move with them), opens a random number of
GOSUBs (each to the next line) and FORs, then does MAXFILES=n or CLEAR, often again with files open, opens two to five files, writes to them in turn and asks LOF, LOC and
the distance between the files' tables. What must live through CLEAR is kept at &HD900-&HD902. A RETURN or NEXT is done three times at most in a test. In the end all files are read back.
"""
import layout

LINES, LIMIT = 8, 2500
FILES = ("A", "B", "C.D", "E", "F1")
KEEP = "ON ERROR GOTO 9000"


def test(r, at, after):
    out = []
    top = r.randrange(2, 6)         # what MAXFILES is now

    def add(x):
        out.append((at + len(out), x))

    def deeper(most):
        for _ in range(r.randrange(most + 1)):
            if r.random() < .6:
                add(f"GOSUB {at + len(out) + 1}")
            else:
                add(f"FOR {r.choice('IJKLM')}={r.choice(('1 TO 1', '1 TO 3', '5 TO 1 STEP-1'))}")

    def change():
        nonlocal top
        if r.random() < .55:
            top = r.choice((1, 2, 2, 3, 3, 4, 5, 6))
            x = f"MAXFILES={top}"
        else:
            x = "CLEAR" + r.choice(("", " 100", " 200", " 400", " 700", " 200,&HD000", " 300,&HC800", " 300,&HD800"))
        w = r.random()
        if w < .3:
            add(f"LPRINT:{x}:{KEEP}")
        elif w < .5:
            add(f"LPRINT:FOR I=1 TO 2:{x}:{KEEP}:NEXT")
        elif w < .7:
            add(f"LPRINT:GOSUB {r.choice((8201, 8202, 8203))}:{x}:{KEEP}")
        else:
            add(f"LPRINT:{x}:{KEEP}:FOR I=1 TO 2:LPRINT I;:NEXT")

    add("LPRINT:CLOSE:CLEAR 400,&HD800:MAXFILES=" + str(top))
    add(f"{KEEP}:POKE &HD900,{after - 100}:POKE &HD902,0:N=0")
    for _ in range(r.randrange(2, 5)):
        if r.random() < .6:
            add(f"FOR Z=1 TO {r.randrange(1, 90)}:NEXT")
        if r.random() < .6:
            add("REM " + "x" * r.randrange(1, 120))
        deeper(9)
        change()
        deeper(4)
        high = max(top, 2) + (r.random() < .1)          # now and then one too many
        nums = r.sample(range(1, high + 1), r.randrange(2, min(high, 5) + 1))
        for n, f in zip(nums, r.sample(FILES, len(nums))):
            if r.random() < .8:
                add(f'OPEN"{f}"FOR {r.choice(("OUTPUT", "OUTPUT", "APPEND"))} AS#{n}')
            else:
                add(f'OPEN"R{n}"AS#{n} LEN=8:FIELD#{n},8 AS P$:LSET P$="{f}":PUT#{n},1')
        for _ in range(r.randrange(1, 5)):
            n = r.choice(nums)
            add(r.choice((f'PRINT#{n},"{n}";STRING$({r.choice((1, 20, 90))},{65 + n})', f"PRINT#{n},{r.randrange(1000)}", f"LPRINT LOF({n});", f"LPRINT LOC({n});",
                          f"LPRINT VARPTR(#{nums[0]})-VARPTR(#{nums[1]});", f"CLOSE#{n}", "PRINT", "LPRINT INKEY$;")))
        w = r.random()
        if w < .25:
            change()
        elif w < .55:
            add(f"IF PEEK(&HD902)<3 THEN POKE &HD902,PEEK(&HD902)+1:{r.choice(('RETURN', 'NEXT'))}")
    add(f"LPRINT:CLOSE:CLEAR 400,&HD800:MAXFILES=1:{KEEP}")
    for f in FILES:
        add(f'X$="":OPEN"{f}"FOR INPUT AS#1:LPRINT"{f}";LOF(1);:LINE INPUT#1,X$:LPRINT X$:CLOSE')
    add('CLOSE:KILL"*.*"')
    add(f"GOTO {after}")
    return out


TAIL = ["8201 RETURN:GOTO 9001", "8202 GOSUB 8201:RETURN:GOTO 9001", "8203 FOR Q=1 TO 2:GOSUB 8202:NEXT:RETURN:GOTO 9001",
        '9000 N=N+1:LPRINT"E";ERR;ERL;:IF N<60 THEN RESUME NEXT ELSE RESUME 9001']


def gen(seed, n=LINES):
    return layout.program(seed, n, test, ["9 CLEAR 400,&HD800:MAXFILES=1"], TAIL + [layout.stop(n)], 23).replace("ON W% GOTO", "ON PEEK(&HD900) GOTO")
