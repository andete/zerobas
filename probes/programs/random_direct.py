#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs and typed lines of our own go in, the screen comes out (probes/lib/msxrun.py); nothing of a ROM is read.
"""Random lines typed without a line number, around a small program: ours has to put on the screen what the originals do.

    python3 probes/programs/random_direct.py --check                ours against the recorded answers
    python3 probes/programs/random_direct.py --hunt FIRST-LAST      new cases, the originals and ours side by side; shows what differs
    python3 probes/programs/random_direct.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/direct.json

Each seed is a program that stops, fails or loops half way, and eight typed lines: RUN, CONT, GOTO into it, GOSUB, RESUME, NEXT and RETURN without their other half,
variables that stay or go, READ from its DATA, an error trap that a typed error meets, lines entered in between. Every program line counts and ends the program at 20,
so nothing runs for ever. No INPUT: it would take the lines typed after it, the next cases' too."""
import random
import sys

import random_editing as base
import msxrun

COUNT = "K=K+1:IF K>20 THEN END ELSE "
NUMS = [20, 30, 40, 50, 60, 70]


def simple(r):
    """a statement that is allowed both in a program and typed"""
    v, n = r.choice("ABC"), r.choice(NUMS + NUMS + [15, 80, 0])
    return r.choice([
        lambda: f"{v}={r.choice(['A+1', 'B*2', '3', 'C-A', '7.5', 'LEN(A$)', 'ERR', 'ERL', 'VAL(B$)', 'K'])}", lambda: v + '$=' + r.choice(['A$+B$', 'STR$(A)', '"xy"', 'LEFT$(B$,2)', 'CHR$(65+A)']),
        lambda: "PRINT A;B;C", lambda: "PRINT A$;B$;C$", lambda: "PRINT ERR;ERL", lambda: "PRINT K;I", lambda: f"GOSUB {n}", lambda: f"GOTO {n}", lambda: f"FOR I=1 TO {r.choice([2, 3])}",
        lambda: "FOR J=3 TO 1 STEP-1", lambda: r.choice(["NEXT", "NEXT I", "NEXT J", "NEXT J,I"]), lambda: "RETURN", lambda: f"RETURN {n}", lambda: "READ A", lambda: "READ A$", lambda: "RESTORE", lambda: f"RESTORE {n}",
        lambda: f"ERROR {r.choice([5, 11, 99, 200, 1, 23, 58])}", lambda: "PRINT 1/0", lambda: "RESUME", lambda: "RESUME NEXT", lambda: f"RESUME {n}", lambda: "ON ERROR GOTO 70", lambda: "ON ERROR GOTO 0",
        lambda: "STOP", lambda: "END", lambda: f"DIM D({r.choice([3, 12])})", lambda: f"D({r.choice([1, 5, 11])})=A", lambda: "PRINT D(1);D(5)", lambda: "ERASE D", lambda: "SWAP A,B", lambda: "SWAP A$,B$",
        lambda: "PRINT FNA(3)", lambda: 'MID$(A$,1,1)="Q"', lambda: f"ON {r.choice(['A', '2', '0', '-1'])} GOTO {n},{r.choice(NUMS)}", lambda: f"ON {r.choice(['B', '1', '3'])} GOSUB {n},{r.choice(NUMS)}",
        lambda: "DEFINT B", lambda: "DEFSTR C", lambda: "WHILE", lambda: "PRINT A$*2", lambda: "NEXT:PRINT I", lambda: 'A="x"', lambda: "INTERVAL ON", lambda: "ON INTERVAL=600 GOSUB 60", lambda: "TROFF"])()


def statements(r, most):
    s = ":".join(simple(r) for _ in range(r.randrange(1, most + 1)))
    if r.random() < 0.15:
        s = f"IF {r.choice(['A', 'A=0', 'A>B', 'K<9'])} THEN {r.choice([s, str(r.choice(NUMS))])} ELSE {r.choice([simple(r), str(r.choice(NUMS))])}"
    return s


def case(seed):
    if seed == 0:                   # RESUME with no error to go back to switches the trap off
        return (["10 ON ERROR GOTO 70:END", "20 PRINT ERR:END", "70 PRINT ERR:RESUME 20"],
                ["RUN", "ERROR 9", "ERROR 5", "RESUME", "ERROR 9", "RETURN", "ON ERROR GOTO 70", "ERROR 9"])
    r = random.Random(seed)
    prog = ["10 " + r.choice(['DEF FNA(X)=X*2+A', 'ON ERROR GOTO 70', 'DIM D(4)', 'A$="hello"', 'REM'])]
    prog += [f"{n} {COUNT}{statements(r, 3)}" for n in NUMS]
    prog += [r.choice(["80 DATA 5,six,7", "80 DATA 1,2,3,4", "80 END"])]
    n = lambda: r.choice(NUMS + [10, 80, 25])
    typed = []
    for _ in range(base.COMMANDS):
        typed.append(r.choice([
            lambda: "RUN", lambda: f"RUN {n()}", lambda: "CONT", lambda: "CONT", lambda: f"GOTO {n()}", lambda: f'GOSUB {n()}:PRINT"back"', lambda: f"LIST {n()}", lambda: "LIST .", lambda: "CLEAR",
            lambda: "DEF FNA(X)=X+1", lambda: "DATA 8,9", lambda: f"{n()} {COUNT}{statements(r, 2)}", lambda: f"{n()}", lambda: f"DELETE {n()}", lambda: "?A;B;C;A$;B$;C$;I;K", lambda: "?ERR;ERL",
            lambda: "FOR I=1 TO 3:?I;:NEXT:?I", lambda: "FOR I=1 TO 2:GOSUB 30:NEXT", lambda: "K=0", lambda: "K=0:CONT", lambda: "TRON", lambda: "TROFF", lambda: "REM", lambda: "'x", lambda: "NEW", lambda: '?"a',
            *[lambda: statements(r, 3)] * 14])())
    return prog, typed


def one(job):
    machine, seeds, silent = job
    files = {f"P{s}.BAS": "\n".join(case(s)[0]) for s in seeds}
    typed = ["", "SCREEN0:WIDTH37:KEYOFF"]
    for s in seeds:
        typed += ["NEW", f'LOAD"P{s}.BAS"', "TROFF:CLS"] + case(s)[1]
    got = msxrun.session(machine, typed, disks={"a": msxrun.disk(files)}, silent=silent, limit=280)
    out, at = {}, 2
    for s in seeds:
        at += 3
        for i in range(base.COMMANDS):
            out[f"{s}/{i}"] = ["|".join(x.strip() for x in got.screens[at] if x.strip()) if at < len(got.screens) else "never came back"]
            at += 1
    return out


base.NAME, base.COMMANDS, base.case, base.one = "direct", 8, case, one
if __name__ == "__main__":
    sys.exit(base.main(sys.argv[1:]))
