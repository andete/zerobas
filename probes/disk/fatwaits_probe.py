#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: own BASIC programs and own disks on machines emulated in openMSX; only what they print and the FAT and directory of our own disk image are read.
"""When the FAT of a file that grew on B: goes to the disk, and which statement has the error when it cannot be written.

    python3 probes/disk/fatwaits_probe.py --record                the originals to evidence/fatwaits_probe.out
    python3 probes/disk/fatwaits_probe.py --check [MACHINE...]    ours against them

A new file on B: gets 6000 bytes, then statements follow; no CLOSE. Two drives, or `one`: one drive, and the disks are changed when it asks.
A row: both copies of B:'s FAT written or not, the new file's size in the directory, the statements.
`sector`: the FAT's second sector can be read from the other copy only, and cannot be written; the row has the error of each statement."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "probes/programs", "tools")]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402

OUT = os.path.join(R, "evidence/fatwaits_probe.out")
REFS = {"two": ("Philips_NMS_8255", "National_FS-5500F2"), "one": ("National_CF-3300", "Philips_NMS_8250")}
OURS = {"two": ("zerobas_MSX2_EU_DISK",), "one": ("zerobas_MSX1_EU_DISK",)}
FILES = {"ONE.TXT": "x" * 3000, "MID.TXT": "y" * 2000}
GROW = ('OPEN"B:N.TXT"FOR OUTPUT AS#1', "FOR I=1 TO 30:PRINT#1,STRING$(200,65);:NEXT")
RESET = "POKE&HC000,14:POKE&HC001,13:POKE&HC002,205:POKE&HC003,125:POKE&HC004,243:POKE&HC005,201:DEFUSR=&HC000:X=USR(0)"  # LD C,13: CALL $F37D: RET
READ_A = 'FILES"A:ONE.TXT"'
WAITS = {"two": ("REM", READ_A, READ_A + '|FILES"B:ONE.TXT"', 'KILL"A:MID.TXT"', 'KILL"B:MID.TXT"', 'SAVE"A:P.BAS"', "X=DSKF(1):X=DSKF(2)", RESET, READ_A + "|" + RESET,
                 READ_A + "|NEW", READ_A + "|CLOSE"),
         "one": ("REM", READ_A, READ_A + "|CLOSE", READ_A + "|" + RESET)}
ERRORS = ("CLOSE", READ_A + "|CLOSE|CLOSE", READ_A + '|KILL"B:MID.TXT"', READ_A + '|CLOSE|OPEN"B:P.TXT"FOR OUTPUT AS#1|PRINT#1,"X"|CLOSE', READ_A + "|" + RESET + "|CLOSE")
JOBS = [(kind, st) for kind in WAITS for st in WAITS[kind]] + [("sector", st) for st in ERRORS]
NAMES = {RESET: "BDOS call 0Dh"}


def shown(statements):
    return " : ".join(NAMES.get(x, x) for x in statements.split("|"))


def run(job):
    machine, n = job
    kind, statements = JOBS[n]
    image, tag = msxrun.disk(FILES), f"fw_{machine}_{n}"
    a, b = probe_tmp.tmp(tag + "a") + ".dsk", probe_tmp.tmp(tag + "b") + (".dmk" if kind == "sector" else ".dsk")
    for path, data in ((a, image), (b, random_baddisk.unwritable(image, 2) if kind == "sector" else image)):
        with open(path, "wb") as f:
            f.write(data)
    start = ["SCREEN 0:CLEAR 900,&HBFFF:MAXFILES=2"]
    if kind == "sector":
        program = ["10 CLEAR 900,&HBFFF:MAXFILES=2:ON ERROR GOTO 90", "20 " + ":".join(GROW), "25 LPRINT E;LOF(1);"]
        for i, x in enumerate(statements.split("|")):
            program += [f"{30 + 2 * i} E=0:{x}", f"{31 + 2 * i} LPRINT E;"]
        s = msxrun.session(machine, ["SCREEN 0", "!diskb {%s}" % b] + program + ['80 LPRINT"END":END', "90 E=ERR:RESUME NEXT", "RUN"], disks={"a": image}, silent=90, limit=400)
        got = " ".join(bytes(s.printer).decode("latin1").split())
        return got[:-3].strip() if got.endswith("END") and got.startswith("0 5888 ") else f"APPARATUS FAILURE: {got[-60:]!r}"
    if kind == "two":
        lines = start + ["!diskb {%s}" % b, *GROW, *statements.split("|")]
    else:
        to_a, to_b = ["!diska {%s}" % a, "~ "], ["!diska {%s}" % b, "~ "]
        lines = start + ["!diska {%s}" % a, GROW[0], *to_b, GROW[1]]
        for x in statements.split("|"):
            lines += [x] + (to_a if x == READ_A else to_b if x != "REM" else [])
    s = msxrun.session(machine, lines + ['LPRINT"E"'], disks={"a": image}, silent=6, limit=300)
    if "".join(bytes(s.printer).decode("latin1").split()) != "E":
        return f"APPARATUS FAILURE: {s.printer!r}"
    with open(b, "rb") as f:
        new = f.read()
    size = [int.from_bytes(new[i + 28:i + 32], "little") for i in range(0xE00, 0xE00 + 32 * 16, 32) if new[i:i + 11] == b"N       TXT"]
    return " ".join("written" if new[i:i + 1536] != image[i:i + 1536] else "waits" for i in (512, 2048)) + f" {size[0] if size else 'no entry'}"


def rows(machines):
    jobs = [(m, n) for n, (kind, _) in enumerate(JOBS) for m in machines["two" if kind == "sector" else kind]]
    with ThreadPoolExecutor(7) as pool:
        got = {}
        for (m, n), x in zip(jobs, pool.map(run, jobs)):
            got.setdefault(n, []).append((m, x))
    return got


def main():
    line = lambda n, x: f"{JOBS[n][0]:7} {x:24} {shown(JOBS[n][1])}"  # noqa: E731
    if ARGS == ["--record"]:
        got = rows(REFS)
        bad = [(n, v) for n, v in got.items() if len({x for _, x in v}) > 1 or "APPARATUS" in v[0][1]]
        if bad:
            sys.exit("not recorded, the originals differ or a run failed:\n" + "\n".join(f"{shown(JOBS[n][1])}: {v}" for n, v in bad))
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/fatwaits_probe.py --record\n# two, sector: " + " and ".join(REFS["two"]) + "; one: " + " and ".join(REFS["one"])
                    + "; the same on both\n" + "\n".join(line(n, got[n][0][1]) for n in got) + "\n")
        return 0
    if ARGS[:1] != ["--check"]:
        sys.exit(__doc__)
    with open(OUT) as f:
        want = [x.rstrip("\n") for x in f if x[0] != "#"]
    got = rows({"two": ARGS[1:], "one": ()} if ARGS[1:] else OURS)
    wrong = [(want[n], m, line(n, x)) for n, v in got.items() for m, x in v if line(n, x) != want[n]]
    for w, m, g in wrong:
        print(f"WRONG {m}\n  original {w}\n  ours     {g}")
    total = sum(map(len, got.values()))
    print(f"fatwaits: {total - len(wrong)} of {total} as the originals")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
