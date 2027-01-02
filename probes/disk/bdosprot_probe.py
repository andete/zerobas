#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The disk calls that change a disk: with a drive number in the FCB's first byte, on a write-protected disk, and with an empty drive.

    python3 probes/disk/bdosprot_probe.py MACHINE...             measure
    python3 probes/disk/bdosprot_probe.py --check MACHINE...     compare with bdosprot_probe.out

Each case starts with a fresh FCB for its file. Its steps: O open, M make, C close, D delete, R rename to NEW.TXT, F search first, W write the next
record, w and z the random calls WRRND and WRZER, b WRBLK of two records, r x g the reads RDSEQ,
RDRND and RDBLK, s FSIZE; `+0=1` puts a byte into the FCB. A row: the call and its answer A, the FCB's
bytes 0, 12 to 15 and 32 to 35; or E and BASIC's error number, when the call ended in one. Then the disk's directory (name and size).
Last two programs of their own: SFIRST and SNEXT with two FCBs (from BASIC and, at the end, under MSX-DOS), and BASIC's SAVE, BSAVE and COPY on a disk that is nearly full.

CLEAN-ROOM: our own program calls the published entry $F37D with our own FCB; the FCB, the answer, BASIC's error number and the disk's image out. No ROM
byte is read.
"""
import gzip
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

RECORD = os.path.join(HERE, "..", "..", "evidence", "bdosprot_probe.out")
CALLS = {"O": 0x0F, "C": 0x10, "F": 0x11, "N": 0x12, "D": 0x13, "r": 0x14, "W": 0x15, "M": 0x16, "R": 0x17, "x": 0x21,
         "w": 0x22, "s": 0x23, "b": 0x26, "g": 0x27, "z": 0x28}
DRIVES = [
    ("DA", "+0=1 D O"), ("DB", "+0=9 D"), ("DC", "+0=255 D"), ("RA", "+0=1 R O"), ("RB", "+0=9 R"), ("RC", "+0=1 +16=1 R"), ("RD", "+16=9 R"),
    ("RE", "+0=1 +16=9 R"), ("MA", "+0=1 M W C"), ("MB", "+0=9 M"), ("OA", "+0=1 O W C"), ("OB", "+0=9 O"), ("FA", "+0=1 F"), ("FB", "+0=9 F"),
    ("GA", "O +0=9 r x"), ("GB", "O +0=9 +14=128 g"), ("GC", "O +0=9 w"), ("GD", "O +0=9 +14=128 b"), ("GE", "O +0=9 z"), ("GF", "+0=9 s"),
    ("OC", "O +0=9 W C"), ("OD", "O +0=1 W C"),
]
PROTECTED = [
    ("P1", "D O"), ("P2", "R O"), ("P3", "M"), ("P4", "O W C"), ("P5", "O +14=128 w C"), ("P6", "O +14=128 b C"), ("P7", "O +33=20 z C"),
    ("P8", "O C"), ("P9", "O +33=0 z C"), ("PA", "O +14=128 +33=20 b C"), ("PB", "O W W W W W C"), ("PC", "D D"), ("NONE", "D"), ("PD", "+0=1 O W C"),
]
EMPTY = [("E1", "O"), ("E2", "M"), ("E3", "D"), ("E4", "R"), ("E5", "F"), ("E6", "s"), ("E7", "+0=9 O"), ("E8", "+0=1 O"), ("E9", "r"), ("EA", "g")]
# file names searched with two FCBs: S and N with the first (A?.*), s and n with the second (B?.*), j is SNEXT with another address in DE
SEARCH = """10 CLEAR 300,&HBFFF:DEFINT A-Z:FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 3A,F0,C0,4F,ED,5B,F2,C0,2A,F4,C0,CD,7D,F3,32,F6,C0,22,F8,C0,C9
30 D=&HC300:A$="A?":GOSUB 800:D=&HC340:A$="B?":GOSUB 800:D=&HC380:A$="B1":GOSUB 800
40 F=26:D=&HC200:GOSUB 700
50 READ S$:IF S$="" THEN LPRINT:LPRINT"END":END
60 F=18:IF ASC(S$)=83 OR ASC(S$)=115 THEN F=17
70 D=&HC300:IF ASC(S$)>96 THEN D=&HC340:IF S$="j" THEN D=&HC380
80 GOSUB 700:LPRINT S$;PEEK(&HC0F6);:IF PEEK(&HC0F6)=0 THEN LPRINT CHR$(PEEK(&HC201));CHR$(PEEK(&HC202));" ";
90 GOTO 50
700 POKE &HC0F0,F:POKE &HC0F2,D AND 255:POKE &HC0F3,PEEK(VARPTR(D)+1):U=USR(0):RETURN
800 FOR I=0 TO 36:POKE D+I,0:NEXT:FOR I=1 TO 11:POKE D+I,63:NEXT:FOR I=1 TO 2:POKE D+I,ASC(MID$(A$,I,1)):NEXT:RETURN
1000 DATA S,N,s,n,N,n,S,N,j,j,N,N,j,""
"""
# BASIC's own files on a disk that is nearly full: the error of each statement
FULL = ['BSAVE"P1",&HA000,&HAE00', 'BSAVE"P2",&HA000,&HAE00', 'SAVE"P3.BAS"', 'KILL"P3.BAS"', 'COPY"S"TO"C1"', 'COPY"S"TO"C2"', 'SAVE"P4.BAS"',
        'SAVE"P5.BAS"', 'BSAVE"P6",&HA000,&HA010', 'KILL"C1"', 'SAVE"P7.BAS"', 'BSAVE"P8",&HA000,&HAE00', 'CLOSE', 'SAVE"P9.BAS"']
# zerobas's own answers, by row: why, and what it says there
KNOWN = {
    "a wrong drive number: the originals leave 9 in the FCB's record number, zerobas leaves it alone": {
        37: "r 1 : 9 0 0 0 9 : 0 0 0 0", 38: "x 1 : 9 0 0 0 9 : 0 0 0 0", 41: "g 1 : 9 0 0 128 9 : 0 0 0 0", 44: "w 1 : 9 0 0 0 9 : 0 0 0 0",
        47: "b 1 : 9 0 0 128 9 : 0 0 0 0", 50: "z 1 : 9 0 0 0 9 : 0 0 0 0", 55: "W 1 : 9 0 0 0 9 : 0 0 0 0", 56: "C 255 : 9 0 0 0 9 : 0 0 0 0"},
    "a WRBLK that was refused leaves nothing to write at the close": {83: "C 0 : 0 0 0 128 9 : 0 0 0 0", 98: "C 0 : 0 0 0 128 9 : 0 20 0 0"},
    "a WRZER that is refused while it fills with zeros answers 2": {86: "z 2 : 0 0 0 0 9 : 20 20 0 0"},
    "a refused deletion can be tried again": {109: "D E 68 80"},
    "RDBLK without an open file reads the disk": {137: "g E 70 80"},
}
NEW = ("MA", "MB", "P3", "NONE")                                        # these files are not there before
PROGRAM = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000:ON ERROR GOTO 200
20 DATA 3A,F0,C0,4F,ED,5B,F2,C0,2A,F4,C0,CD,7D,F3,32,F6,C0,22,F8,C0,C9
30 FOR I=0 TO 255:POKE &HC200+I,64+(I AND 15):NEXT:POKE &HC0F2,0:POKE &HC0F3,&HC2:POKE &HC0F0,26:U=USR(0):POKE &HC0F4,2:POKE &HC0F5,0
40 READ N$:IF N$="END" THEN LPRINT "END":END
50 FOR I=0 TO 36:POKE &HC100+I,0:NEXT:FOR I=1 TO 11:POKE &HC100+I,32:NEXT:FOR I=1 TO LEN(N$):POKE &HC100+I,ASC(MID$(N$,I,1)):NEXT:LPRINT "@";N$
60 READ F$:IF F$="" THEN 40
70 F=VAL(MID$(F$,2)):IF ASC(F$)=43 THEN READ V:POKE &HC100+F,V:GOTO 60
75 IF F$="*17" THEN FOR I=1 TO 11:POKE &HC110+I,ASC(MID$("NEW     TXT",I,1)):NEXT
80 POKE &HC0F0,VAL("&H"+MID$(F$,2)):POKE &HC0F2,0:POKE &HC0F3,&HC1:PRINT N$;F$;:U=USR(0):LPRINT F$;PEEK(&HC0F6);
90 LPRINT":";PEEK(&HC100);:FOR I=12 TO 15:LPRINT PEEK(&HC100+I);:NEXT:LPRINT":";:FOR I=32 TO 35:LPRINT PEEK(&HC100+I);:NEXT:LPRINT:GOTO 60
200 LPRINT F$;" E";ERR;ERL:RESUME 60
"""


def program(cases):
    data = []
    for name, steps in cases:
        data.append(f'"{name}"')
        for s in steps.split():
            data += [f'"{s.split("=")[0]}"', s.split("=")[1]] if s[0] == "+" else [f'"*{CALLS[s]:02X}"']
        data.append('""')
    data.append('"END"')
    lines, at = [], 1000
    while data:
        lines.append(f"{at} DATA " + ",".join(data[:14]))
        data, at = data[14:], at + 10
    return PROGRAM + "\n".join(lines) + "\n"


def image(cases):
    files = {"T.BAS": program(cases)}
    files.update({n: "x" * 1024 for n, _ in cases if n not in NEW})
    return msxrun.disk(files)


def special(kind):
    if kind == "dos":
        com = os.path.join(tempfile.mkdtemp(), "snx.com")
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "snext_dos.asm"), com], check=True, stdout=subprocess.DEVNULL)
        with open(com, "rb") as f:
            files = {"SNX.COM": f.read(), **{f"{c}{i}.TXT": "x" for i in (1, 2, 3) for c in "AB"}}
        return msxrun.disk(files, base=os.path.join(HERE, "..", "..", "build", "zerobas-dos-720k.dsk"))
    if kind == "search":
        return msxrun.disk({"T.BAS": SEARCH, **{f"{c}{i}.TXT": "x" for i in (1, 2, 3) for c in "AB"}})
    lines = ["1 MAXFILES=2:DIM E(20):ON ERROR GOTO 9000"] + [f"{10 * i} K={i}:PRINT K:{x}" for i, x in enumerate(FULL, 1)]
    lines += [f'8000 FOR I=1 TO {len(FULL)}:LPRINT E(I);:NEXT:LPRINT:LPRINT"END":END', "9000 E(K)=ERR:RESUME NEXT"]
    return msxrun.disk({"T.BAS": "\n".join(lines) + "\n", "S": b"s" * 1500, "FILL": b"F" * (713 * 1024 - 9 * 1024)})


def directory(img):
    fat = int.from_bytes(img[0x16:0x18], "little")
    at = 512 * (1 + 2 * fat)
    rows = [img[i:i + 32] for i in range(at, at + 112 * 32, 32)]
    return sorted(f"{r[:11].decode('latin-1').strip()} {int.from_bytes(r[28:32], 'little')}" for r in rows if r[0] not in (0, 0xE5) and r[:1] != b"T")


def run(job):
    machine, cases, kind = job
    img, protected = image(cases) if cases else special(kind), kind == "protected"
    if protected:                                                       # a compressed image is write-protected in openMSX
        path = os.path.join(tempfile.mkdtemp(), "p.dsk.gz")
        with gzip.open(path, "wb") as f:
            f.write(img)
        img = path
    lines = ['LOAD"T.BAS', "!diska eject", "RUN"] if kind == "empty" else ["", "", "SNX"] if kind == "dos" else ['RUN"T.BAS']
    s = msxrun.session(machine, lines, disks={"a": img}, limit=400, silent=40)
    out = [" ".join(x.split()) for x in s.printer.decode("latin-1").replace("\r", "").split("\n") if x.strip()]
    if not out or out[-1] != "END":
        out.append(f"NOT ENDED: {[x for x in s.screens[-1] if x.strip()][-4:] if s.screens else 'no screen'}")
    names = {f"*{v:02X}": k for k, v in CALLS.items()}
    out = [names.get(x[:3], x[:3]) + x[3:] for x in out]
    return out + ([] if kind and kind != "full" else ["disk: " + ", ".join(directory(s.disks["a"]))])


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    kinds = [("a drive number", DRIVES, ""), ("a write-protected disk", PROTECTED, "protected"), ("an empty drive", EMPTY, "empty"),
             ("two searches", None, "search"), ("a full disk, BASIC's files", None, "full"),
             ("two searches under MSX-DOS", None, "dos")]
    with ThreadPoolExecutor(9) as ex:
        parts = list(ex.map(run, [(m, c, k) for m in machines for _, c, k in kinds]))
    got = [sum((["== " + k[0]] + p for k, p in zip(kinds, parts[len(kinds) * i:])), []) for i in range(len(machines))]
    want = got[0]
    if "--check" in argv:
        with open(RECORD, encoding="ascii") as f:
            want = [x for x in f.read().split("\n") if x and x[0] != "#"]
    else:
        print("\n".join(want))
    bad = 0
    for m, g in zip(machines, got):
        diff = [f"{i}: {b}   on the originals: {a}" for i, (a, b) in enumerate(zip(want, g))
                if a != b and not (m.startswith("zerobas") and any(k.get(i) == b for k in KNOWN.values()))]
        bad += len(diff) + (len(g) != len(want))
        if diff or len(g) != len(want) or "--check" in argv:
            print(f"{m}: {len(g) - len(diff)} of {len(want)} the same", *diff, sep="\n  ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
