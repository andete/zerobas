#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC programs of our own on two reference machines and on ours; read are the screen and the names of
# the files on the disk afterwards.
"""COPY, FILES, KILL and NAME with a drive but no name, a blank name and an empty one, and with a file open on the
other drive, on two references and on zerobas.

usage: python3 evidence/copydrive_probe.py [STATEMENT ...]     (about 25 s; exit 1 when zerobas differs from both)
"""
import concurrent.futures as cf
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/basic", "tools", "probes/lib", "probes/disk")]
import probe_tmp  # noqa: E402,F401
import basic_probe_loader as L  # noqa: E402
import omsx_preflight  # noqa: E402

MACHINES = {"NMS 1200": "REF_VG_8020_NMS_1200", "CF-3300": "National_CF-3300", "zerobas": "zerobas_MSX1_EU_DISK"}
FILES = {"A.TXT": b"one", "B.TXT": b"two", "C.BIN": b"\xfe" + bytes(9)}
STATEMENTS = [
    'COPY "A.TXT" TO "A:"',
    'COPY "A.TXT" TO "B:"',
    'COPY "A.TXT" TO "B:A.TXT"',
    'COPY "A.TXT" TO ""',
    'COPY "A.TXT" TO " "',
    'COPY "A.TXT" TO "A: "',
    'COPY "A.TXT" TO "."',
    'COPY "A.TXT" TO "A:."',
    'COPY "A.TXT" TO "A:.BAK"',
    'COPY "A.TXT" TO "C:"',
    'COPY "A.TXT" TO "A:?"',
    'COPY "A.TXT" TO "A:*.*"',
    'COPY "A.TXT" TO " A:"',
    'COPY "A.TXT" TO " Q:"',
    'COPY "A:" TO "B:"',
    'COPY "A:" TO "A:"',
    'COPY "B:" TO "A:"',
    'COPY "A:" TO "D.TXT"',
    'COPY " A:" TO "A:"',
    'COPY "" TO "D.TXT"',
    'COPY "" TO "B:"',
    'COPY "A:"',
    'COPY ""',
    'COPY " "',
    'COPY "A:":PRINT 1',
    'COPY "A:" XY',
    'COPY "*.TXT" TO "A:"',
    'COPY "*.TXT" TO "B:"',
    'COPY "*.*" TO "B:"',
    'COPY "NO.TXT" TO "A:"',
    'COPY "NO.TXT" TO "B:"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "A:"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "B:"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "?.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "?.BAK"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A:" TO "A:"',
    'OPEN "A.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "A:"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "B:B.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:KILL "B:B.TXT"',
    'OPEN "B:B.TXT" FOR INPUT AS #1:KILL "B.TXT"',
    'OPEN "A:B.TXT" FOR INPUT AS #1:KILL "B.TXT"',
    'OPEN "B:B.TXT" FOR INPUT AS #1:KILL "B:B.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:NAME "B:B.TXT" AS "D.TXT"',
    'OPEN "B:B.TXT" FOR INPUT AS #1:COPY "B.TXT" TO "D.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:COPY "B:B.TXT" TO "D.TXT"',
    'COPY "NO.TXT" TO "B:X.TXT"',
    'COPY "B:NO.TXT" TO "X.TXT"',
    'OPEN "A.TXT" FOR INPUT AS #1:COPY "NO.TXT" TO "A.TXT"',
    'OPEN "A.TXT" FOR INPUT AS #1:COPY "A.TXT" TO "B:A.TXT"',
    'NAME "B:B.TXT" AS "D.TXT"',
    'NAME "B:B.TXT" AS "B:D.TXT"',
    'NAME "B.TXT" AS "A:D.TXT"',
    'NAME "A:B.TXT" AS "D.TXT"',
    'NAME "B.TXT" AS "B:D.TXT"',
    'NAME "B:B.TXT" AS "A:D.TXT"',
    'NAME "NO.TXT" AS "B:D.TXT"',
    'NAME "B:NO.TXT" AS "A:D.TXT"',
    'NAME "B.TXT" AS "B:A.TXT"',
    'NAME "B:B.TXT" AS "A.TXT"',
    'NAME "*.TXT" AS "B:*.BAK"',
    'NAME "B:*.TXT" AS "*.BAK"',
    'NAME "B.TXT" AS "C:D.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:NAME "B.TXT" AS "B:D.TXT"',
    'OPEN "B.TXT" FOR INPUT AS #1:NAME "B.TXT" AS "Q:X"',
    'MAXFILES=2:OPEN "B.TXT" FOR INPUT AS #1:OPEN "B:B.TXT" FOR INPUT AS #2',
    'MAXFILES=2:OPEN "B:B.TXT" FOR INPUT AS #1:OPEN "B:B.TXT" FOR INPUT AS #2',
    'FILES',
    'FILES ""',
    'FILES " "',
    'FILES "A:"',
    'FILES "B:"',
    'FILES "A: "',
    'FILES "a:"',
    'FILES " A:"',
    'FILES " A:A.TXT"',
    'FILES "Q:"',
    'FILES " Q:"',
    'FILES " A.TXT"',
    'FILES "A:*.TXT"',
    'FILES "."',
    'FILES "NO.TXT"',
    'FILES:PRINT 1',
    'FILES "A:":PRINT 1',
    'KILL "A:"',
    'KILL " "',
    'NAME "A:" AS "D.TXT"',
    'NAME "A.TXT" AS "A:"',
]


def run(job):
    tmp, i, statement, machine = job
    d = os.path.join(tmp, f"{i}_{machine}")
    os.makedirs(d)
    program = L.bas("SCREEN 0:WIDTH 37:KEY OFF", "ON ERROR GOTO 60", statement + ':PRINT "OK"', 'FILES "A:":PRINT', "GOTO 50",
                    "PRINT ERR;ERL:RESUME NEXT")
    files = {"AUTOEXEC.BAS": program, **FILES}
    for n, b in files.items():
        open(os.path.join(d, n), "wb").write(b)
    # the space bar, for "Insert diskette for drive B: and strike a key when ready"
    keys = "".join(f"after time {t} {{keymatrixdown 8 1; after time 0.2 {{keymatrixup 8 1}}}}\n" for t in range(16, 60, 2))
    open(d + ".tcl", "w").write(
        "set renderer none; set sound_driver null; set throttle off; set power on\n" + keys +
        "after time 62 {set o {}; for {set i 0} {$i<960} {incr i} "
        "{append o [format %02X [debug read VRAM $i]]}; puts stderr \"SCR $o\"; exit}")
    err = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", d, "-script", d + ".tcl"]),
                         capture_output=True, text=True, timeout=100).stderr
    m = re.search(r"SCR (\w+)", err)
    if not m:
        return "<NO READING> " + err[-200:]
    b = bytes.fromhex(m[1])
    rows = [" ".join("".join(chr(c) if 32 <= c < 127 else " " for c in b[k:k + 40]).split()) for k in range(0, 960, 40)]
    new = sorted(n + ":" + str(os.path.getsize(os.path.join(d, n))) for n in set(os.listdir(d)) - set(files))
    text = " | ".join(r for r in rows if r not in ("", "Ok", "ZB"))
    if text.count("strike") > 5:
        # a long exchange of drives scrolls, and the screen then shows another part of it: what counts is that it asks
        text = re.sub(r"((Insert diskette for drive [AB]: \| )?and strike a key when ready( \| )?)+", "<many changes> ", text)
    text = re.sub(r"Insert diskette for drive ([AB]): \| and strike a key when ready", r"<\1>", text)
    return text + ("  new files " + " ".join(new) if new else "")


def main():
    statements = sys.argv[1:] or STATEMENTS
    tmp = tempfile.mkdtemp(prefix="copydrive_")
    print("# command: python3 evidence/copydrive_probe.py")
    jobs = [(tmp, i, s, m) for i, s in enumerate(statements) for m in MACHINES.values()]
    with cf.ThreadPoolExecutor(8) as pool:
        got = dict(zip(((j[1], j[3]) for j in jobs), pool.map(run, jobs)))
    bad = 0
    for i, s in enumerate(statements):
        r = {n: got[i, m] for n, m in MACHINES.items()}
        ours = r["zerobas"]
        ok = ours in (r["NMS 1200"], r["CF-3300"]) and "NO READING" not in ours
        bad += not ok
        print(("same    " if ok else "DIFFERS ") + s)
        for n, x in ({"all": ours} if len(set(r.values())) == 1 else r).items():
            print(f"    {n:9} {x}")
    print(f"RESULT: {len(statements)} statements, {bad} differ")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
