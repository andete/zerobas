# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""files2 -- random statements on files on two drives at once: gen(seed, n) -> a BASIC program's text.

The statements are those of files.py, with up to three files open and each on A: or B:, often under the same name. At the end of a test every file on both
disks is read: its length and the sum of its characters. The disk in B: is empty at the start.

A field of 256 is an error, and the record would keep what the memory held: there is none here. OURS_FIRST: a program goes to the originals only when our
machines, with other bytes in that memory, all print the same."""
import random

import files

LINES = 16
OURS_FIRST = True
LIMIT = 900
GENERATIONS = ["1d", "2d"]
BEFORE = "diskb ramdsk\n"
HEAD, TAIL = files.HEAD, files.TAIL[:-1] + [
    '9000 LPRINT"E";ERR:W=1:RESUME NEXT',
    '900 S!=0:Q=0:W=0:LPRINT X$;:OPEN X$ FOR INPUT AS#1:IF W THEN RETURN ELSE LPRINT LOF(1);', '910 IF EOF(1) THEN 930', '920 Q=Q+1:S!=S!+Q*ASC(INPUT$(1,#1)):GOTO 910', '930 CLOSE:LPRINT Q;S!:RETURN']


class T(files.T):
    def __init__(s, r):
        super().__init__(r)
        base = r.sample(["A.DAT", "B.DAT", "C", "D.X"], 2)
        s.names = ["B:" + base[0], r.choice(["", "A:"]) + base[0], r.choice(["B:", "B:", "A:"]) + base[1]]

    def name(s, made=True):
        x = super().name(made)
        return x if x in s.names or s.r.random() < .5 or ":" in x else "B:" + x

    def do_field(s, n):
        start = len(s.out)
        super().do_field(n)
        while any(w > 255 for _, w in s.open[n][3]):
            del s.out[start:]
            super().do_field(n)

    def op_file(s):
        if s.r.random() < .2:
            s.add("LPRINT DSKF(%s)" % s.c(0, 1, 2, 2, 3))
        elif s.r.random() < .1:
            s.add('LFILES"B:%s"' % s.c("", "*.*", "*.DAT", "?.*"))
        else:
            super().op_file()


def gen(seed, n=LINES):
    r = random.Random(seed * 7927)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 100 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        t = T(r)
        body = t.lines() + ["CLOSE"]
        body += [f'X$="{x}":GOSUB 900' for x in sorted({y if ":" in y else "A:" + y for y in s_names(t)})]
        for x in body + ['KILL"A:*.*"', 'KILL"B:*.*"', "RETURN"]:
            subs.append(f"{at} {x}")
            at += 1
    return "\r\n".join(HEAD + main + [f"{100 + n} END"] + TAIL + subs) + "\r\n"


def s_names(t):
    """every name a test can have made, on both drives"""
    base = {x.split(":")[-1] for x in t.names + t.made}
    return [d + x for d in ("A:", "B:") for x in base]
