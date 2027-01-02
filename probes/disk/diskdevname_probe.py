#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""diskdevname_probe.py -- names with a device in the disk's statements: which error?

    python3 probes/disk/diskdevname_probe.py [MACHINE...]        the answers of the references
    python3 probes/disk/diskdevname_probe.py --check MACHINE...  those machines against the recorded answers

KILL, FILES and the first name of NAME and COPY refuse the name of a device BASIC knows with 62 (Bad drive name), one it does not know with 56
(Bad file name). The turbo R knows CAS:, though it has no cassette. NAME looks for its first file before the second name: 70 without a disk. FIELD on such a device's file is 5 whatever
its mode. CLEAN-ROOM: typed programs in, the text screen out.
"""
import concurrent.futures, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import msxrun  # noqa: E402
OUT = os.path.join(ROOT, "evidence", "diskdevname_probe.out")
REFS = ["REF_VG_8020_NMS_1200", "National_CF-3300", "Sony_HB-F700P", "Panasonic_FS-A1GT"]
NAMES = ["CAS:P", "CAS:", "GRP:P", "LPT:", "crt:x", ":P", "P:", "AB:P", "XYZW:P", "LONGNAME:P", "LONGNAMEX:P", "A.B:P", "C:P", "1:P", "A:B:C", "AB?:P", "CA S:P", " :P",
         "P:Q.R", "CAS", "A:CAS:X", ""]
STATEMENTS = ['KILL"%s"', 'FILES"%s"', 'NAME"%s" AS "Q"', 'NAME"P" AS "%s"', 'COPY"%s" TO "Q"']
FIELDS = ['10 MAXFILES=3:ON ERROR GOTO 90:OPEN"CRT:" FOR OUTPUT AS #1:OPEN"GRP:" AS #2:OPEN"LPT:" FOR OUTPUT AS #3', "20 FIELD#1,2 AS A$", "30 FIELD#2,2 AS A$", "40 FIELD#3,2 AS A$", "50 END",
          "90 PRINT ERR;:RESUME NEXT"]
CASES = [(s, ["10 ON ERROR GOTO 90:GOTO 100", "90 PRINT ERR;:RESUME NEXT"] + [f"{100 + 10 * i} {s % n}" for i, n in enumerate(NAMES)]) for s in STATEMENTS] + [("FIELD", FIELDS)]


def run(job):
    machine, i = job
    # the program comes from a disk that is gone when it runs; the loop, as some disk ROMs still use what they read from it for a few seconds
    got = msxrun.session(machine, ["SCREEN 0:WIDTH 40:KEY OFF", 'LOAD"T.BAS"', "!diska eject", "CLS:FORI=0TO5000:NEXT:RUN"], disks={"a": msxrun.disk({"T.BAS": "\n".join(CASES[i][1])})}, silent=60)
    if len(got.screens) < 4:
        print(f"{machine}: {got.messages}", file=sys.stderr)
    return " ".join(x for x in " ".join((got.screens or [["(nothing)"]])[-1]).split() if x not in ("Ok", "ZB"))


def main():
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[1:] if check else args or REFS
    jobs = [(m, i) for m in machines for i in range(len(CASES))]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        res = dict(zip(jobs, ex.map(run, jobs)))
    if not check:
        print("names: " + " ".join(repr(n) for n in NAMES))
        for i, (s, _) in enumerate(CASES):
            for m in machines: print(f"{s:18s} | {m:20s} | {res[m, i]}")
        return 0
    want = {}
    for ln in open(OUT, encoding="utf-8"):
        if ln.count(" | ") == 2: s, _, r = ln.rstrip("\n").split(" | "); want.setdefault(s.strip(), set()).add(r)
    bad = 0
    for m in machines:
        d = [(s, res[m, i]) for i, (s, _) in enumerate(CASES) if res[m, i] not in want[s]]
        for s, g in d: print(f"{m}: {s}\n  got  {g}\n  want {' or '.join(sorted(want[s]))}")
        print(f"{'FAIL' if d else 'PASS'} {m}: {len(CASES) - len(d)} of {len(CASES)} statements as on the references")
        bad += len(d)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
