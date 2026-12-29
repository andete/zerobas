# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""layout -- the layout that strings, flow, memory and nesting share: tests that run one behind the other without a GOSUB, so that a test may use CLEAR.

program(seed, n, test, head, tail) -> a BASIC program's text. test(random, at, after) gives the lines of one test, [(number, text)...], from line `at` up
to at+199; `after` is the line of the next test. Line 100+i prints the test's number, a colon, and jumps to it. The first line of a test sets everything back
(CLEAR, which also empties the stack, and ON ERROR). Line 9000 is the error handler: it prints E, ERR and ERL, and goes on with RESUME NEXT, some 40 times at most:
N counts, and is also counted by whatever could go round for ever; then line 9001 goes to the next test.
"""
import random

def stop(n):
    """line 9001: after too many errors on to the next test, whose number is in W%"""
    return '9001 LPRINT"STOP":ON W% GOTO ' + ",".join(str(101 + i) for i in range(n))


def program(seed, n, test, head=(), tail=(), salt=1):
    r = random.Random(seed * 15485863 + salt)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 200 * i
        main.append(f'{100 + i} LPRINT:LPRINT"{100 + i}:";:GOTO {at}')
        body = test(r, at, 100 + i + 1)
        subs += [f"{a} {x}" for a, x in body]
    return "\r\n".join([*head, *main, f"{100 + n} LPRINT:END", *tail, *subs]) + "\r\n"
