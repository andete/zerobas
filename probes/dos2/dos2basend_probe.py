#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MSX-DOS 2 under BASIC: what a program's own call of $F37D does when the call ends the program, by 00h, 62h or a disk error.

    python3 probes/dos2/dos2basend_probe.py MACHINE [MACHINE...]
    python3 probes/dos2/dos2basend_probe.py --check MACHINE [MACHINE...]    against evidence/dos2basend_probe.out

A small routine, called with USR, makes one call with registers that the program POKEs into it, and keeps A and B. Asked are the end codes of
62h, each with BASIC's error for it; what is left of a program after its end; fourteen calls with an empty drive; a write-protected disk, a bad
sector, ON ERROR; and a disk error routine ($F323) and an abort routine ($F325) of the program's own.
CLEAN-ROOM: typed lines and the text on the screen; memory is read only where the program itself has put something.
"""
import concurrent.futures, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "dos2basend_probe.out")
# C000: LD DE,nn; LD C,n; LD HL,nn; LD B,n; CALL $F37D; LD (C020),A; LD A,B; LD (C021),A; RET.  C030: an FCB, C060: the name A
CODE = "11,30,C0,0E,0F,21,00,01,06,00,CD,7D,F3,32,20,C0,78,32,21,C0,C9"
HEAD = ["SCREEN 0:WIDTH 40", "KEY OFF", '10 FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000', "20 DATA " + CODE,
        "30 FOR I=0 TO 36:POKE &HC030+I,0:NEXT:FOR I=1 TO 11:POKE &HC030+I,65:NEXT:POKE &HC060,65:POKE &HC061,0",
        '40 POKE &HC020,99:POKE &HC021,99:A=USR(0):PRINT "came back";PEEK(&HC020);PEEK(&HC021)', "50 END", '60 PRINT "trap";ERR;ERL:END', "RUN"]
CALLS = {"0Fh open, FCB": (0x0F, 0xC030, 0x100), "16h create, FCB": (0x16, 0xC030, 0x100), "13h delete, FCB": (0x13, 0xC030, 0), "1Bh allocation": (0x1B, 0, 0),
         "2Fh read a sector": (0x2F, 700, 0x100), "30h write a sector": (0x30, 700, 0x100), "31h disk parameters": (0x31, 0xC100, 1), "40h find first": (0x40, 0xC060, 0),
         "43h open": (0x43, 0xC060, 0), "44h create": (0x44, 0xC060, 0), "59h directory": (0x59, 0xC100, 0), "0Eh select a drive": (0x0E, 0, 0),
         "5Bh parse": (0x5B, 0xC060, 0), "68h the RAM disk's size": (0x68, 0, 0)}
DISK = bytearray(msxrun.disk({"A": "hello"}))
DISK[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"
DISK = bytes(DISK)


def regs(f, de=0, hl=0, b=0):
    return "POKE&HC001,%d:POKE&HC002,%d:POKE&HC004,%d:POKE&HC006,%d:POKE&HC007,%d:POKE&HC009,%d" % (de & 255, de >> 8, f, hl & 255, hl >> 8, b)


def bytes_at(at, text):
    return ":".join("POKE&H%X,&H%s" % (at + i, x) for i, x in enumerate(text.split()))


def codes(first, last):
    skip = " " if first > 158 or last < 157 else "IF X=158 THEN X=160 ELSE "      # CTRL+C and CTRL+STOP end the program without an error: asked apart
    return HEAD + ["5 ON ERROR GOTO 60:X=%d" % first, "60 PRINT ERR;:RESUME 70", "7 GOTO 72", "70 X=X+1:" + skip + "IF X>%d THEN END" % last,
                   '72 POKE &HC004,&H62:POKE &HC009,X:PRINT X;"=";:A=USR(0):PRINT "back";:GOTO 70', "CLS", "RUN"]


def disk(what, call, before=(), run="GOTO 30", after=()):
    """A call with something wrong with the disk. what: none, protected, bad, good."""
    f, de, hl = CALLS[call]
    put = {"none": "!diska eject", "good": None}.get(what, "!" + what)
    return HEAD + list(before) + ([put] if put else []) + ["CLS", regs(f, de, hl), run] + list(after)


TRAP = ["3 ON ERROR GOTO 60:GOTO 30"]
# a disk error routine that counts and answers n: LD C,n; LD HL,C022; INC (HL); RET
OWN = lambda n: [bytes_at(0xC080, "E 0%d 21 22 C0 34 C9" % n), "POKE&HC022,0:" + bytes_at(0xC090, "80 C0") + ":" + bytes_at(0xF323, "90 C0")]
# an abort routine that keeps A and B: LD (C022),A; LD A,B; LD (C023),A; RET
OWNEND = [bytes_at(0xC080, "32 22 C0 78 32 23 C0 C9"), "POKE&HC022,1:POKE&HC023,1:" + bytes_at(0xC090, "80 C0") + ":" + bytes_at(0xF325, "90 C0")]
SESSIONS = {f"62h, codes {a} to {b}": codes(a, b) for a, b in ((1, 40), (41, 80), (81, 120), (121, 157), (160, 197), (198, 226), (227, 255))}
SESSIONS |= {f"62h, code {n}, typed": HEAD + ["CLS", regs(0x62, b=n), "PRINT 1:A=USR(0):PRINT 2"] for n in (0, 1, 157, 158, 159, 218)}
SESSIONS |= {
    "00h, then the program's things": HEAD + ['5 OPEN"F"FOR OUTPUT AS#1:X=5:DEFUSR=&HC000:A=USR(0):PRINT"back"', "3 DIM Q(4):Q(2)=7", "CLS", regs(0), "RUN 3", "PRINT X;Q(2)",
                                              'PRINT#1,"abc"', "CLOSE", "PRINT ERR;ERL", "CONT", 'OPEN"F"FOR INPUT AS#1', "INPUT#1,A$:PRINT A$"],
    "00h in SCREEN 5": HEAD + [regs(0), '5 SCREEN 5:X=5:DEFUSR=&HC000:A=USR(0):PRINT"back"', "RUN 5", "PRINT X;PEEK(&HFCAF)", "PRINT 8"],
    "00h with ON ERROR": HEAD + TRAP + ["CLS", regs(0), "RUN 3"],
    "40 errors, then a file": HEAD + ["!diska eject", "4 FOR J=1 TO 40:A=USR(0):NEXT:PRINT J", "5 ON ERROR GOTO 6:GOTO 4", "6 RESUME NEXT", regs(0x43, 0xC060), "CLS", "RUN 5",
                                      "!diska $::dir/a.dsk", 'OPEN"A"FOR INPUT AS#1', "INPUT#1,A$:PRINT A$"]}
SESSIONS |= {"no disk: " + c: disk("none", c) for c in CALLS}
SESSIONS |= {
    "no disk, ON ERROR: 43h open": disk("none", "43h open", TRAP, "RUN 3"),
    "protected: 30h write a sector": disk("protected", "30h write a sector"), "protected: 16h create, FCB": disk("protected", "16h create, FCB"),
    "bad sector: 2Fh read a sector": disk("bad", "2Fh read a sector"),
    "own error routine, ignore: 2Fh": disk("none", "2Fh read a sector", OWN(0), after=["PRINT PEEK(&HC022)"]),
    "own error routine, abort: 2Fh": disk("none", "2Fh read a sector", OWN(2), after=["PRINT PEEK(&HC022)"]),
    "own error routine, abort: 43h": disk("none", "43h open", OWN(2), after=["PRINT PEEK(&HC022)"]),
    "own abort routine: 43h": disk("none", "43h open", OWNEND, after=["PRINT PEEK(&HC022);PEEK(&HC023)"]),
    "own abort routine: 62h": HEAD + OWNEND + ["CLS", regs(0x62, b=0xFC), "A=USR(0)", "PRINT PEEK(&HC022);PEEK(&HC023)"]}


def ask(job):
    machine, name = job
    lines, base = list(SESSIONS[name]), probe_tmp.tmp("%s-%d" % (machine.replace("+", "-"), list(SESSIONS).index(name)))
    if "!protected" in lines:
        with open(base + ".dsk", "wb") as f: f.write(DISK)
        os.chmod(base + ".dsk", 0o444)
        lines[lines.index("!protected")] = "!diska {%s}" % (base + ".dsk")
    if "!bad" in lines:
        with open(base + ".dmk", "wb") as f: f.write(dskierr_probe.dmk(DISK, {700}))
        lines[lines.index("!bad")] = "!diska {%s}" % (base + ".dmk")
    s = msxrun.session(machine, lines, disks={"a": DISK}, limit=200, silent=30 if name.startswith("bad") else 6)      # the Philips tries for long
    rows = [t.rstrip().replace("\\", "¥") for t in (s.screens[-1] if s.screens else []) if t.strip()]
    return job, rows


def main():
    check = sys.argv[1:2] == ["--check"]
    machines = sys.argv[1 + check:]
    want, name = {}, None
    if check:
        for line in open(OUT, encoding="utf-8").read().split("\n"):
            if line.startswith("== "):
                name = line[3:]
                want[name] = []
            elif name and line.startswith("   "): want[name].append(line[3:])
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = dict(ex.map(ask, [(m, n) for m in machines for n in SESSIONS]))
    empty = [j for j, rows in got.items() if len(rows) < 2]
    for j in empty: print("NOTHING ON THE SCREEN:", j)
    if check:
        for m in machines:
            wrong = [n for n in SESSIONS if got[m, n] != want.get(n)]
            for n in wrong: print(f"{m}: {n}: {got[m, n]}, the originals {want.get(n)}")
            print(f"{m}: {len(SESSIONS) - len(wrong)} of {len(SESSIONS)} sessions as on the originals")
            bad += len(wrong)
        return 1 if bad or empty else 0
    print("# command: python3 probes/dos2/dos2basend_probe.py " + " ".join(machines))
    for n in SESSIONS:
        for m in machines[1:]:
            if got[m, n] != got[machines[0], n]:
                bad += 1
                print(f"DIFFERS on {m}: {n}: {got[m, n]}")
        print("== " + n)
        for row in got[machines[0], n]: print("   " + row)
    return 1 if bad or empty else 0


if __name__ == "__main__":
    sys.exit(main())
