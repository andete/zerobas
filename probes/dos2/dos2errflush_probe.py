#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: an own BASIC program on machines emulated in openMSX; only the error numbers it prints are read.
"""Which error a failing statement gives in Disk BASIC 2 while another drive's change still waits, and that drive is write-protected.

    python3 probes/dos2/dos2errflush_probe.py --record                kernel 2.20 on a Philips NMS 8255 (two drives) to evidence/dos2k_errflush.out
    python3 probes/dos2/dos2errflush_probe.py --check [MACHINE...]    ours against it

B:ONE.TXT is open for output before each statement. 68 at the statement: the change was written out before the statement's own error came."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(R, "evidence/dos2k_errflush.out")
STATEMENTS = (
    'X=1/0',
    'ERROR 5',
    'FIELD #2,5 AS A$',
    'GET #2,1',
    'PRINT#2,"A"',
    'GET #1,1',
    'KILL "A:X Y"',
    'FILES "A:NONE"',
    'KILL "A:NONE"',
    'NAME "A:NONE" AS "A:X"',
    'NAME "A:ONE.TXT" AS "A:MID.TXT"',
    'OPEN "A:NONE" FOR INPUT AS #2',
    'BLOAD "A:NONE"',
    'COPY "A:NONE" TO "A:X"',
    'FILES "A:ONE.TXT"',
    'OPEN "A:ONE.TXT" FOR INPUT AS #2',
    'KILL "A:SMALL.TXT"',
    'OPEN "A:NO\\X" FOR INPUT AS #2',
    'FILES "H:"',
    'SAVE "A:NEW9.BAS"',
    'COPY "A:ONE.TXT" TO "A:NEW8"',
    'FILES "A:*.QQQ"',
    'BLOAD "A:D.BIN"',
    'OPEN "A:NEW6" FOR OUTPUT AS #2',
    'OPEN "A:NEW5" FOR APPEND AS #2',
    'OPEN "A:N?" FOR OUTPUT AS #2',
    'CALL CHDRV("A:")',
    'CALL CHDIR("A:NONE")',
    'CALL MKDIR("A:ONE.TXT")',
    'CALL RMDIR("A:NONE")',
    'MERGE "A:NONE"',
)
FILES = {"ONE.TXT": "ONE\r\n\x1a", "SMALL.TXT": "SMALL\r\n\x1a", "MID.TXT": "MID\r\n" * 200 + "\x1a", "D.BIN": bytes([0xFE, 0, 0xC0, 15, 0xC0, 0, 0xC0]) + bytes(16)}


def program():
    lines = ["1 CLEAR 1500,&HBFFF:MAXFILES=2:ON ERROR GOTO 900"]
    for i, s in enumerate(STATEMENTS):
        lines.append(f"{10 + i} N={i}:GOSUB 850:{s}:GOSUB 800")
    lines += ['700 LPRINT "END":END', "800 LPRINT N;E;:E=0:CLOSE #1:LPRINT E:CLOSE:E=0:RETURN",
              '850 E=0:OPEN "B:ONE.TXT" FOR OUTPUT AS #1:RETURN', "900 E=ERR:RESUME NEXT"]
    return "\r\n".join(lines) + "\r\n\x1a"


def run(machine):
    b = probe_tmp.tmp("errflush_" + machine.replace("+", "_"))
    with open(b, "wb") as f:
        f.write(msxrun.disk(FILES))
    os.chmod(b, 0o444)
    s = msxrun.session(machine, ["SCREEN 0:WIDTH 40:KEY OFF", 'LOAD "PROG.BAS"', "!diskb {%s}" % b, "RUN"], disks={"a": msxrun.disk({**FILES, "PROG.BAS": program()})}, limit=300, silent=20)
    p = bytes(s.printer).decode("latin1").replace("\r", "").split("\n")
    if "END" not in p:
        sys.exit(f"{machine}: APPARATUS FAILURE, the program did not come to its end: {p[-3:]}")
    v = " ".join(p[:p.index("END")]).split()         # three numbers a statement; BASIC may start a new line between them
    if v[::3] != [str(i) for i in range(len(STATEMENTS))]:
        sys.exit(f"{machine}: APPARATUS FAILURE, not one answer for each statement: {v}")
    return [f"{x:>3} {y:>3}  {s}" for x, y, s in zip(v[1::3], v[2::3], STATEMENTS)]


def main():
    if sys.argv[1:2] == ["--record"]:
        got = run("Philips_NMS_8255+msxdos2")
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/dos2/dos2errflush_probe.py --record\n# Philips NMS 8255, kernel 2.20: the error at the statement, the error at CLOSE #1, the statement\n" + "\n".join(got) + "\n")
        return 0
    with open(OUT) as f:
        want = [x.rstrip("\n") for x in f if x[0] != "#"]
    names = sys.argv[2:] or ["Philips_NMS_8255+zerobas-dos2", "zerobas_MSX2_EU_DISK+zerobas-dos2"]
    bad = 0
    with ThreadPoolExecutor(3) as pool:
        for m, got in zip(names, pool.map(run, names)):
            wrong = [(w, g) for w, g in zip(want, got) if w != g]
            bad += len(wrong) + (len(want) != len(got))
            for w, g in wrong:
                print(f"WRONG {m}: {g[:7]}, 2.20 {w}")
    print(f"dos2errflush: {len(want)} statements on {len(names)} machines, {bad} wrong")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
