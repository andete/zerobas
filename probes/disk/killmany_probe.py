#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: own programs and typed commands on machines emulated in openMSX; only the text screen and what the program prints are read
"""KILL and DEL with a wildcard: each directory sector is written once, however many of its files go.

    python3 probes/disk/killmany_probe.py --record                the originals to evidence/killmany_probe.out
    python3 probes/disk/killmany_probe.py --check [MACHINE...]    ours against them

`time`: TIME for KILL "N?" and the free clusters after it; every layout of files in one directory sector may take one turn of the disk (10) more than a
single file, two sectors two, three sectors three. `protected`: KILL on a write-protected disk, the error, the free clusters and which files are there.
`ignore` and `abort`: DEL N? under MSX-DOS on a write-protected disk, how often it asks, and DIR N? after it; after Abort the disk is another copy that
can be written, and a file is copied first. Where the originals differ, one of their answers is enough."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(R, "evidence/killmany_probe.out")
DOS = os.path.join(R, "build/zerobas-dos-720k.dsk")
REFS = ("National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P")
OURS = ("zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK")
# every n-th of so many files is called N and a letter; 16 files fill a directory sector
ROWS = [("time", 99, 12), ("time", 4, 12), ("time", 1, 14), ("time", 4, 28), ("time", 4, 42), ("time", 16, 40), ("protected", 4, 12), ("protected", 4, 28),
        ("ignore", 4, 12), ("ignore", 4, 28), ("abort", 4, 12), ("abort", 4, 28)]
TURN = 10


def files(every, n):
    return {("N" + chr(65 + i // every)) if i % every == 0 else f"F{i:02}.TXT": "abc" for i in range(n)}


def run(job):
    machine, (kind, every, n) = job
    dos = kind in ("ignore", "abort")
    lines = ["10 MAXFILES=1:ON ERROR GOTO 90:FOR W=0 TO 1500:NEXT", '20 E=0:TIME=0:KILL"N?":T=TIME', '30 IF E=0 THEN LPRINT T;"| ";DSKF(0);"END":END',
             '40 LPRINT E;DSKF(0);:FOR I=65 TO 75:E=0:OPEN"N"+CHR$(I)FOR INPUT AS#1:IF E=0 THEN CLOSE:LPRINT CHR$(I);', '50 NEXT:LPRINT "END":END', "90 E=ERR:RESUME NEXT"]
    image = msxrun.disk({**files(every, n), "P.BAS": "\r\n".join(lines) + "\r\n\x1a"}, **({"base": DOS} if dos else {}))
    name = probe_tmp.tmp(f"kill_{machine.replace('+', '_')}_{kind}{every}_{n}")
    for end in ("p", "w"):
        with open(name + end + ".dsk", "wb") as f:
            f.write(image)
    os.chmod(name + "p.dsk", 0o444)
    other = "!diska {%sp.dsk}" % name
    if not dos:
        s = msxrun.session(machine, ["", 'LOAD"P.BAS"', *([other] if kind == "protected" else []), "RUN"], disks={"a": image}, silent=20, limit=200)
        got = " ".join(bytes(s.printer).decode("latin1").split())
        return got[:-3].strip() if got.endswith("END") else f"APPARATUS FAILURE: no END in {got[-60:]!r}"
    answers = ["~I"] * 14 + [""] if kind == "ignore" else ["~A", "", "!diska {%sw.dsk}" % name, "COPY P.BAS Q.BAS"]
    s = msxrun.session(machine, ["", "MODE 37", other, "DEL N?", *answers, "DIR N?"], disks={"a": image}, silent=8, limit=300)
    if not s.screens:
        return "APPARATUS FAILURE: no screen"
    asked = max(sum("Retry" in r for r in x) for x in s.screens)
    last = [" ".join(r.split()) for r in s.screens[-1] if r.strip()]
    if "A>DIR N?" not in last or last[-1] != "A>":
        return f"APPARATUS FAILURE: {last[-3:]}"
    return f"asked {asked}: " + ", ".join(last[len(last) - last[::-1].index("A>DIR N?"):-1])


def answers(machines):
    jobs = [(m, r) for r in ROWS for m in machines]
    with ThreadPoolExecutor(7) as pool:
        return dict(zip(jobs, pool.map(run, jobs)))


def sectors(row):
    return len({i // 16 for i in range(0, row[2], row[1])})


def main():
    machines = REFS if sys.argv[1:2] == ["--record"] else sys.argv[2:] or OURS
    got = answers(machines)
    if sys.argv[1:2] == ["--record"]:
        if any("APPARATUS" in x for x in got.values()):
            sys.exit("not recorded: " + "; ".join(f"{k} {v}" for k, v in got.items() if "APPARATUS" in v))
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/killmany_probe.py --record\n")
            f.writelines(f"{' '.join(map(str, r)):16} {m:28} {got[m, r]}\n" for r in ROWS for m in REFS)
        return 0
    want = {}
    with open(OUT) as f:
        for x in f:
            if x[0] != "#":
                want.setdefault(x[:16].strip(), []).append(x[46:].rstrip("\n"))
    bad = 0
    for m in machines:
        one = int(got[m, ROWS[0]].split()[0]) if "APPARATUS" not in got[m, ROWS[0]] else 0
        wrong = 0
        for r in ROWS:
            have, answer = got[m, r], want[" ".join(map(str, r))]
            if r[0] == "time" and "|" in have:
                ok = have.split("|")[1] in {a.split("|")[1] for a in answer} and int(have.split()[0]) <= one + TURN * sectors(r)
            else:
                ok = have in answer
            if not ok:
                wrong += 1
                print(f"WRONG {m} {r}\n  ours      {have}\n  originals " + "\n            ".join(answer))
        print(f"killmany {m}: {len(ROWS) - wrong} of {len(ROWS)} as the originals")
        bad += wrong
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
