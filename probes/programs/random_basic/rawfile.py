# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers, write a file of their own bytes and read it back with BASIC's statements; recorded are the values that they print.
"""rawfile -- files of odd bytes read with INPUT#, LINE INPUT#, INPUT$, EOF and LOC: gen(seed, n) -> a BASIC program's text. An answer: every value read, in hexadecimal, or the error.
Behind the bytes of a test stand 700 of ^Z, so that no statement can read past what the program wrote.
A `"` is never the last byte: the originals answer with what the line buffer held before."""
import random

LINES, LIMIT = 24, 600


def data(r):
    out = b""
    for _ in range(r.randrange(2, 14)):
        out += r.choice([
            lambda: r.choice([b"12", b"-3.5", b"1E3", b".5", b"40000", b"&H1F", b"&B101", b"7%", b"8#", b"9!", b"1 2", b"+4", b"- 5", b"1D2", b"99999999999", b"1E99", b"&O17", b"3A", b"0"]),
            lambda: r.choice([b"abc", b"X Y", b"  lead", b"trail  ", b"it's"]), lambda: r.choice([b'"', b'""', b'"q"', b'"a,b"', b'"x" y', b'"']), lambda: b",", lambda: b",", lambda: b"\r\n", lambda: b"\r\n",
            lambda: r.choice([b"\r", b"\n", b"\n\r", b"\r\r\n", b"\n\n"]), lambda: r.choice([b"\t", b"\0", b"\x01A", b"\x07", b"\x0c", b"\x1b", b"\x7f", b" "]), lambda: bytes(r.randrange(128, 256) for _ in range(r.randrange(1, 4))),
            lambda: bytes([r.randrange(1, 26)]), lambda: r.choice([b";", b":", b"'", b"a\0b", b"M" * r.randrange(60)]), lambda: b"\x1a" if r.random() < .2 else b"5\r\n"])()
    out = out[:110].replace(b'"\x1a', b'"\r\n\x1a')
    return out + b"\r\n" if out.endswith(b'"') else out


def gen(seed, n=LINES):
    r = random.Random(seed * 48611)
    out = ["10 CLEAR 3000:DEFINT I-L:ON ERROR GOTO 900"]
    for i in range(n):
        b = 100 + 10 * i
        d = data(r)
        out.append(f'{b} LPRINT"{100 + i}:":A$="{d.hex()}":GOSUB 500')
        reads = []
        for _ in range(r.randrange(2, 8)):
            reads.append(r.choice(["INPUT#1,X$:GOSUB 600", "INPUT#1,X$:GOSUB 600", "LINE INPUT#1,X$:GOSUB 600", "INPUT#1,X!:LPRINT X!;", "INPUT#1,X%:LPRINT X%;", "INPUT#1,X#:LPRINT X#;",
                                   "INPUT#1,Y$,X$:GOSUB 600:X$=Y$:GOSUB 600", "INPUT#1,X!,X$:LPRINT X!;:GOSUB 600", f"X$=INPUT$({r.randrange(1, 9)},#1):GOSUB 600", "LPRINT EOF(1);LOC(1);"]))
        k = 1
        while reads:
            out.append(f"{b + k} " + ":".join([reads.pop(0) for _ in range(min(2, len(reads)))]))
            k += 1
        out.append(f"{b + 9} CLOSE:LPRINT")
    out += [f"{100 + 10 * n} END",
            '500 CLOSE:E=0:X$="":Y$="":X!=0:X%=0:X#=0:OPEN"D"FOR OUTPUT AS#1:FOR I=1 TO LEN(A$) STEP 2:PRINT#1,CHR$(VAL("&H"+MID$(A$,I,2)));:NEXT:PRINT#1,STRING$(250,26);STRING$(250,26);STRING$(200,26);:CLOSE:OPEN"D"FOR INPUT AS#1:RETURN',
            '600 IF X$="" THEN LPRINT"<>";:RETURN ELSE LPRINT"<";:FOR I=1 TO LEN(X$):LPRINT RIGHT$("0"+HEX$(ASC(MID$(X$,I,1))),2);:NEXT:LPRINT">";:RETURN',
            '900 LPRINT"E";ERR;:RESUME NEXT']
    return "\r\n".join(sorted(out, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
