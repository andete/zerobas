#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""Keys that wait while a program uses the BDOS's console functions: Ctrl-S, Ctrl-P, Ctrl-N, typed-ahead keys, the held key, and
BUFIN's keys and buffer.

CLEAN-ROOM: our own MSX-DOS program (probes/disk/conkeys.asm) and our own BASIC program. They put keys into the BIOS's key buffer
(PUTPNT, GETPNT and KEYBUF, published cells), call published functions and print the answers in A and our own BUFIN buffer.
A row: the function, the keys (^N, ^P, ^S, letters), the answer | what four DIRIO reads after it still find.

usage: python3 probes/disk/conkeys_probe.py MACHINE...              the first machine's rows, and where the others differ
       python3 probes/disk/conkeys_probe.py --check MACHINE...      against the rows of the originals, evidence/conkeys_probe.out
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

RECORD = os.path.join(HERE, "..", "..", "evidence", "conkeys_probe.out")
DOS = os.path.join(HERE, "..", "..", "build", "zerobas-dos-720k.dsk")
NAMES = {0x0E: "^N", 0x10: "^P", 0x13: "^S", 0x0D: "CR", 0x1F: "DOWN", 0x1E: "UP", 0x1B: "ESC", 0x1C: "RIGHT"}


def keys(*k):
    return b"K" + bytes([len(k)]) + bytes(k)


def call(fn, e=0):
    return b"C" + bytes([fn, e])


def text(s):
    return b"T" + s.encode("ascii") + b"\0"


def bufin(most, count, template=b""):
    return b"B" + bytes([most, count]) + template.ljust(8, b".")


REST = text("| ") + call(6, 255) * 4


def name(k):
    return NAMES.get(k) or (chr(k) if 32 < k < 127 else f"{k:02X}")


def row(title, ks, step):
    return text("\r\n" + title + " " + " ".join(name(k) for k in ks) + ": ") + keys(*ks) + step + REST


N, P, S, X, Y, Z = 0x0E, 0x10, 0x13, *b"xyz"
WAITING = [(N, X, Y), (P, X, Y), (N, N, X, Y), (S, X, Y), (X, N, Y), (X, S, Y, Z), (N, S, X, Y), (S, N, X, Y), (S, S, X, Y), (1, X), (0x80, X), (0xFF, X)]
CONTROL = [c for c in range(1, 32) if c not in (3, 10, 13)] + [127, 128, 255]
CR = b"\r"
RUNS = {fn: b"".join(row(title, ks, call(fn, e)) for ks in WAITING) for title, fn, e in (
    ("CONIN", 1, 0), ("CONOUT", 2, 65), ("AUXIN", 3, 0), ("AUXOUT", 4, 65), ("LSTOUT", 5, 32), ("DIRIO out", 6, 65), ("DIRIN", 7, 0), ("INNOE", 8, 0),
    ("CONST", 11, 0), ("VERSION", 12, 0))}
RUNS["hold"] = (
    text("\r\nCONST KILBUF CONST: ") + keys(X, Y) + call(11) + b"Z" + call(11) + REST + text("\r\nCONST CHGET: ") + keys(X, Y) + call(11) + b"G" + REST
    + text("\r\nCONOUT CHGET: ") + keys(X, Y) + call(2, 65) + b"G" + REST
    + text("\r\nx held, then ^S y z, CONOUT: ") + keys(X) + call(11) + keys(S, Y, Z) + call(2, 65) + REST)
RUNS["echo"] = text("\r\necho ^P: ") + keys(P, X) + call(2, 66) + call(2, 67) + call(6, 68) + call(1) + keys(N, X) + call(2, 69) + call(2, 70)
RUNS["BUFIN 1"] = b"".join(row("BUFIN", (c, 98, 99, 13), bufin(6, 3, b"XYZ" + CR)) for c in CONTROL)
RUNS["BUFIN 2"] = b"".join(row("BUFIN", (97, c, 98, 99, 13), bufin(6, 0)) for c in CONTROL)
RUNS["BUFIN 3"] = b"".join(row(f"BUFIN max {m} count {c} {t!r}", ks, bufin(m, c, t)) for m, c, t, ks in (
    (0, 0, b"", (97, 98, 13)), (1, 0, b"", (97, 98, 13)), (3, 0, b"", (97, 98, 99, 100, 13)), (255, 0, b"", (97, 98, 13)),
    (5, 4, b"hell" + CR, (0x1F, 13)), (5, 4, b"hello", (0x1F, 13)), (4, 5, b"hello" + CR, (0x1F, 13)), (5, 2, b"hell" + CR, (0x1F, 13)),
    (5, 2, b"he" + CR, (0x1F, 13)), (9, 3, b"XYZ" + CR, (97, 0x1E, 0x1F, 13)), (9, 3, b"XYZ" + CR, (1, 0x1F, 13)), (6, 0, b"", (97, 13, N, X)),
    (6, 0, b"", (97, 13, S, X, Y))))
RUNS["BUFIN 4"] = b"".join(keys(P, *k, 13) + bufin(9, 3, b"XYZ" + CR) for k in ((97, 10, 98), (97, 11, 99), (97, 98, 8, 100), (0x1F, 0x1B, 101), (9, 102))) + REST
RUNS["wipe"] = b"".join(keys(P, *k, 13) + bufin(9, 3, b"XYZ" + CR) for k in (                    # a control key stands in two places
    (97, 5, 98, 8, 8, 99), (5, 8, 99), (97, 5, 1, 66, 8, 8, 99), (97, 5, 5, 27, 99), (97, 5, 98, 21, 99), (18, 5, 8, 99))) + REST
G, INS, DEL, SEL, CLS = (1, 66), 0x12, 0x7F, 0x18, 0x0C                   # G: a graphic character, two bytes
T, U = b"X\1BY" + CR, b"X\1bY" + CR
RUNS["graphic 1"] = b"".join(row(f"BUFIN max {m}", k + (13,), bufin(m, 0)) for m, k in (
    [(9, (97, *k)) for k in ((*G, 98), (*G, 98, 8), (*G, 98, 8, 8), (*G, 98, 8, 8, 8), (1, 8, 98), (1, *G, 98), (1, 63, 98), (1, 64, 98), (1, 95, 98), (1, 96, 98),
                             (1, 27, 98), (1, 31, 98), (1,), (1, 2, 98), (1, 127, 98), (1, 128, 98))]
    + [(4, (97, 98, *G, 99)), (4, (97, *G, 99)), (3, (97, 98, *G, 99)), (3, (*G, 1, 67)), (4, (97, 98, 99, *G)), (3, (97, *G)), (2, (*G, 97)), (1, (*G, 97))]))
RUNS["graphic 2"] = b"".join(row(f"BUFIN max {m} {t!r}", k + (13,), bufin(m, 4, t)) for m, t, k in (
    [(9, T, k) for k in ((28, 28, 28), (31,), (28, DEL, 31), (28, 1, 67, 31), (28, 97, 31), (INS, 1, 67, 31), (28, 28, 8, 31), (28, 28, 8, 28), (28, 28, 28, 8, 8, 31),
                         (28, 28, 28, 8, 28), (28, *G, 8, 31), (28, 97, 8, 28), (28, DEL, 8, 31), (DEL, DEL, 31), (SEL, 66), (SEL, 66, 31), (SEL, 89, 8), (SEL, *G),
                         (SEL, *G, 89), (SEL, 1, 67), (SEL, 1, 31), (SEL, 1, *G), (CLS, 66, 31), (CLS, *G, 31), (CLS, 1, 89, 31))]
    + [(9, U, k) for k in ((28, 28, 28), (28, 28, 8), (SEL, 1, 98))] + [(9, b"ABCD" + CR, k) for k in ((*G, 31), (*G, 8, 31), (INS, *G, 8, 31), (SEL, 1, 67))]
    + [(5, T, k) for k in ((97, INS, 31), (INS, 97, 31), (INS, 97, 98, 99, 31))]))
RUNS["graphic 3"] = keys(P, 97, *G, 98, 8, 8, 99, 13) + bufin(9, 0) + REST
RUNS["tab"] = b"".join(call(2, 65) * n + keys(P, *k, 13) + bufin(9, 4, b"X\tYZ" + CR) for n, k in (     # a TAB is wiped up to the column before it
    (0, (97, 9, 8, 99)), (0, (9, 9, 8, 8, 99)), (0, (97, 9, 5, 9, 8, 99)), (0, (97, 9, 5, 9, 8, 8, 8, 99)), (0, (*G, 9, 8, 99)), (0, (97, 9, 98, 27, 99)),
    (0, (97, 9, 98, 21, 99)), (3, (97, 9, 8, 99)), (3, (9, 98, 9, 27, 99)), (7, (9, 8, 99)), (6, (5, 9, 8, 99)), (5, (0x1F, 8, 8, 8, 99)), (2, (97, 9, 11, 98, 9, 8, 99)),
    (2, (97, 9, INS, 9, 8, 8, 99)), (2, (97, 10, 9, 8, 99)), (3, (97, 10, 9, 98, 11, 9, 8, 99)))) + keys(P, 97, 98, 99, 100, 101, 11, 120, 13) + bufin(5, 4, b"X\tYZ" + CR) + REST
BASIC = """10 CLEAR 300,&HBFFF:DEFINT A-Z:FOR I=0 TO 60:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA F3,21,F0,FB,22,FA,F3,11,F0,FB,21,00,C1,01,08,00,ED,B0,2A,FC,C0,22,F8,F3,FB
21 DATA 21,20,C1,11,30,C1,7E,B7,C8,4F,23,46,23,E5,D5,58,CD,7D,F3,D1,E1,12,13,18,ED,C9,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
25 RESTORE 100
30 READ F,E,K$:IF F=0 THEN LPRINT"END":END
40 FOR I=0 TO 7:POKE &HC100+I,0:POKE &HC130+I,0:NEXT:FOR I=1 TO LEN(K$)/2:POKE &HC0FF+I,VAL("&H"+MID$(K$,I*2-1,2)):NEXT:N=&HFBF0+LEN(K$)/2:POKE &HC0FC,PEEK(VARPTR(N)):POKE &HC0FD,PEEK(VARPTR(N)+1)
50 POKE &HC120,F:POKE &HC121,E:FOR I=0 TO 3:POKE &HC122+I*2,6:POKE &HC123+I*2,255:NEXT:POKE &HC12A,0
60 U=USR(0):LPRINT "BASIC";F;K$;": ";:FOR I=0 TO 4:LPRINT HEX$(PEEK(&HC130+I));" ";:NEXT:LPRINT:GOTO 30
100 DATA 1,0,0E7879,1,0,137879,1,0,780E79,1,0,7813797A,1,0,1013787A,2,65,0E7879,2,65,137879,2,65,1378,3,0,0E7879,5,32,0E7879,5,32,137879
105 DATA 8,0,0E7879,8,0,137879,8,0,780E79,11,0,0E7879,11,0,137879,11,0,130E7879
110 DATA 7,0,0E7879,4,65,0E7879,12,0,0E7879,2,65,7879,6,65,0E7879,2,65,0E78,0,0,0
"""


def run(job):
    machine, part, code = job
    if part == "BASIC":
        s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": msxrun.disk({"T.BAS": BASIC})}, limit=120, silent=25)
    else:
        s = msxrun.session(machine, ["", "", "CK"], disks={"a": msxrun.disk({"CK.COM": code + RUNS[part] + b"\0"}, base=DOS)}, limit=90, silent=20)
    out = [" ".join(x.split()) for x in s.printer.decode("latin-1").replace("\r", "").split("\n") if x.strip()]
    if part == "echo":                                                  # what the printer echo printed: from ^P on, the prompt behind it left out
        out = [x for x in out if "A>" not in x]
    if part == "tab":                                                   # what the line input sent: BS as <, a space as _
        out = ["tab " + x.replace(" ", "_").replace("\b", "<") for x in s.printer.decode("latin-1").replace("\n", "").split("\r") if x.strip() and "A>" not in x]
    return out or [f"NOTHING: {[x.strip() for x in s.screens[-1] if x.strip()][-3:] if s.screens else ''}"]


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    com = os.path.join(tempfile.mkdtemp(), "ck.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "conkeys.asm"), com], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    with open(com, "rb") as f:
        code = f.read()
    kinds = list(RUNS) + ["BASIC"]
    with ThreadPoolExecutor(9) as ex:
        parts = list(ex.map(run, [(m, k, code) for m in machines for k in kinds]))
    got = [sum(parts[len(kinds) * i:len(kinds) * (i + 1)], []) for i in range(len(machines))]
    want = got[0]
    if "--check" in argv:
        with open(RECORD, encoding="utf-8", newline="\n") as f:
            want = [x for x in f.read().split("\n") if x and x[0] != "#"]
    else:
        print("\n".join(want))
    bad = 0
    for m, g in zip(machines, got):
        diff = [f"{i}: {b}   on the originals: {a}" for i, (a, b) in enumerate(zip(want, g)) if a != b]
        bad += len(diff) + (len(g) != len(want))
        if diff or len(g) != len(want) or "--check" in argv:
            print(f"{m}: {len(want) - len(diff)} of {len(want)} the same", *[d for d in diff[:8]], sep="\n  ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
