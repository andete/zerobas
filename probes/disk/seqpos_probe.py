#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where the disk calls write and read when the FCB names a record at or past the file's end: SEQREAD, SEQWRITE, RDRND, WRRND, WRZER.

    python3 probes/disk/seqpos_probe.py MACHINE...             measure
    python3 probes/disk/seqpos_probe.py --check MACHINE...     compare with seqpos_probe.out

Each case starts with a fresh FCB. Its steps: O open, M make, R read and W write the next record, r w z the random calls RDRND, WRRND and WRZER,
C close; `+32=5` puts a byte into the FCB. A row: the function and its answer A, the FCB's bytes 12 to 19, its bytes 30 to 35. Then the file on the disk:
its size, its clusters, and each record by kind: R the record written, f the file's own, 0 zeros, d the disk's old bytes, - never written, in a sector
with one that was: what the machine had in its buffer.
Bytes 28 and 29, the cluster's number, depend on the cases before and are left out.

CLEAN-ROOM: our own program calls the published entry $F37D with our own FCB; the FCB, the answer and the disk's image out. No ROM byte is read, and
of the buffer's rest nothing is told.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "seqpos_probe.out")
CALLS = {"O": 0x0F, "C": 0x10, "R": 0x14, "W": 0x15, "M": 0x16, "r": 0x21, "w": 0x22, "z": 0x28}
CASES = [
    ("Q1", "M +32=5 W W C"), ("Q2", "M +32=133 W W C"), ("Q3", "M +32=255 W W C"), ("Q4", "M +12=1 W W C"), ("Q5", "M +12=255 W C"),
    ("Q6", "M +12=4 W C"), ("E512", "O +32=10 W W C"), ("E300", "O +32=3 W C"), ("E301", "O +32=2 W C"), ("E302", "O +32=20 W W C"),
    ("Q7", "M +12=127 W C"), ("Q8", "M +12=60 +32=3 W C"), ("Q9", "M W +33=5 +34=0 +35=0 w C"), ("QA", "M +14=128 +15=1 +33=3 z C"),
    ("QB", "M +14=128 +15=1 W C"), ("QC", "M W W +14=128 +15=1 +33=1 z C"), ("QD", "M +33=200 z C"), ("QE", "M W +33=20 z W C"),
    ("QF", "M +33=20 z +33=2 z W C"), ("E513", "O +33=2 z C"), ("QG", "M +12=1 +33=2 w C"), ("QH", "M +12=5 +32=9 +33=2 r W C"),
    ("F1", "O +14=1 R W C"), ("F2", "O +15=1 R W C"), ("F3", "O +14=1 W C"), ("F4", "O +33=200 +34=100 +14=128 +15=1 w C"),
    ("F5", "O +33=200 +34=100 +14=128 +15=1 z C"), ("F6", "O +33=200 +14=128 +15=1 r C"), ("F7", "O +33=200 +34=100 +12=3 r C"),
    ("F8", "O +32=6 +33=9 +34=1 +35=7 W R C"), ("F9", "O +32=6 +33=9 +35=255 W W C"), ("G1", "O +32=127 W R W C"), ("G2", "O +32=4 W C"),
    ("G3", "O +32=3 +14=0 +15=2 W W C"), ("G4", "O +12=1 R W C"), ("G5", "O +12=2 +32=5 R C"), ("G6", "O +32=200 R W C"),
    ("G7", "O W +33=8 w W R C"), ("G8", "O +33=8 z W C"), ("G9", "O +33=16 z C"), ("GA", "O +33=24 z C"), ("GB", "O +33=17 z C"),
    ("GC", "O +12=20 W C"), ("H1", "O +32=200 +14=1 W C"), ("H2", "O +32=200 +12=255 W C"), ("H3", "O +33=0 +34=128 r C"),
    ("H4", "O +33=0 +34=128 w C"), ("H5", "O +33=5 +14=9 w R C"), ("H6", "O +32=4 W +32=9 W +32=0 W C"), ("H7", "O +12=1 +32=0 R +12=0 R C"),
    # FOPEN of an extent: +15 is the records in it
    ("X0", "+12=1 O +12=0 O +12=255 O +12=0 +14=7 +15=9 O R C"), ("X1", "+12=1 O +12=2 O +12=1 O R C"), ("X2", "+12=1 O +12=0 O C"),
    ("X3", "+12=1 O R +32=127 R +12=2 O C"), ("X4", "+12=0 O +12=1 O +12=2 O +12=3 O +12=2 +14=0 O R C"),
    # a device, which has no end
    ("NUL", "O +12=2 +14=5 +32=127 W +32=200 W +12=255 +14=0 +32=127 W +33=5 +34=1 +14=9 w C"),
]
SIZES = {"E300": 300, "E301": 301, "E302": 302, "E513": 2600, "X0": 16256, "X1": 16257, "X2": 16384, "X3": 20000, "X4": 40000}       # the files that are there before: 512 bytes when not named here
PROGRAM = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 3A,F0,C0,4F,ED,5B,F2,C0,2A,F4,C0,CD,7D,F3,32,F6,C0,22,F8,C0,C9
30 FOR I=0 TO 255:POKE &HC200+I,64+(I AND 15):NEXT:POKE &HC0F2,0:POKE &HC0F3,&HC2:POKE &HC0F0,26:U=USR(0)
40 READ N$:IF N$="END" THEN LPRINT "END":END
50 FOR I=0 TO 36:POKE &HC100+I,0:NEXT:FOR I=1 TO 11:POKE &HC100+I,32:NEXT:FOR I=1 TO LEN(N$):POKE &HC100+I,ASC(MID$(N$,I,1)):NEXT:LPRINT "@";N$
60 READ F$:IF F$="" THEN 40
70 F=VAL(MID$(F$,2)):IF ASC(F$)=43 THEN READ V:POKE &HC100+F,V:GOTO 60
80 POKE &HC0F0,VAL("&H"+MID$(F$,2)):POKE &HC0F2,0:POKE &HC0F3,&HC1:U=USR(0):PRINT N$;F$;:LPRINT F$;PEEK(&HC0F6);
90 LPRINT":";:FOR I=12 TO 19:LPRINT PEEK(&HC100+I);:NEXT:LPRINT":";:FOR I=30 TO 35:LPRINT PEEK(&HC100+I);:NEXT:LPRINT:GOTO 60"""


def entry(d, c):
    w = d[512 + c * 3 // 2] | d[513 + c * 3 // 2] << 8
    return w >> 4 if c & 1 else w & 0xFFF


def kind(r):
    if r == bytes(64 + (i & 15) for i in range(len(r))):
        return "R"
    return "d" if set(r) == {0xA5} else "0" if not any(r) else "f" if all(48 <= b < 58 for b in r) else "?"


def run(machine):
    lines, files = PROGRAM.split("\n"), {}
    for n, (name, steps) in enumerate(CASES):
        data = [name] + [x.replace("=", ",") if x[0] == "+" else "C%02X" % CALLS[x] for x in steps.split()] + ['""']
        lines.append(f"{100 + n} DATA " + ",".join(data))
        if "M" not in steps and name != "NUL":
            files[name] = bytes(48 + i % 10 for i in range(SIZES.get(name, 512)))
    files["T.BAS"] = "\n".join(lines + ["900 DATA END"])
    img = bytearray(msxrun.disk(files))
    for c in range(2, 715):
        if not entry(img, c):
            img[(10 + 2 * c) * 512:(12 + 2 * c) * 512] = b"\xa5" * 1024
    s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": bytes(img)}, limit=1500, silent=60)
    out = s.printer.decode("latin-1").replace("\r", "")
    if "END" not in out:
        sys.exit(f"{machine}: the program did not end: {out[-200:]!r}")
    d, rows = s.disks["a"], []
    entries = {d[e:e + 11].decode("latin-1").strip(): d[e:e + 32] for e in range(7 * 512, 14 * 512, 32)}
    steps = dict(CASES)
    for x in out.split("END")[0].split("@")[1:]:
        name, *results = x.split("\n")
        rows.append(f"== {name}: {steps[name]}")
        rows += ["   " + " ".join(y.split()) for y in results if y.strip()]
        if name == "NUL":
            continue
        z = entries[name]
        c, chain = z[26] | z[27] << 8, []
        while 2 <= c < 720 and len(chain) < 713:
            chain.append(c)
            c = entry(d, c)
        size = int.from_bytes(z[28:32], "little")
        body = b"".join(d[(10 + 2 * c) * 512:(12 + 2 * c) * 512] for c in chain)[:size]
        end = 0 if "M" in steps[name] else (SIZES.get(name, 512) + 127) // 128
        done, calls = set(range(end)), [x for x in steps[name].split() if x[0] != "+"]
        for step, y in zip(calls, (y for y in results if y.strip())):
            answer, a, b = y.split(":")
            a, b = [int(v) for v in a.split()], [int(v) for v in b.split()]
            if answer.split()[1] != "0" or step not in "Wwz":
                continue
            record = (a[0] << 7 | b[2]) - 1 if step == "W" else b[3] | b[4] << 8
            done |= {record} | (set(range(end, record)) if step == "z" else set())
            end = max(end, record + 1)
        kinds = "".join("-" if i not in done and {i & -4 | k for k in range(4)} & done else kind(body[i * 128:i * 128 + 128])
                        for i in range((size + 127) // 128))
        rows.append(f"   {size} bytes, {len(chain)} clusters: " + re.sub(r"(.)\1{3,}", lambda m: f"{m[1]}*{len(m[0])} ", kinds))
    return [r.rstrip() for r in rows]


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(run, machines))
    if "--check" not in argv:
        for i, row in enumerate(got[0]):
            v = [g[i] for g in got]
            print(row if len(set(v)) == 1 else "\n".join(f"{x}   <- {m}" for m, x in zip(machines, v)))
        return 0
    with open(RECORD, encoding="ascii") as f:
        want = [x for x in f.read().split("\n") if x and x[0] != "#"]
    bad = 0
    for m, g in zip(machines, got):
        case = ""
        diff = 0
        for a, b in zip(want, g):
            case = b if b[0] == "=" else case
            if a != b:
                diff += 1
                print(f"  {m}: {case}\n      {b.strip()}\n      {a.strip()}   on the originals")
        print(f"{m}: {len(g) - diff} of {len(want)} rows as on the originals")
        bad += diff + (len(g) != len(want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
