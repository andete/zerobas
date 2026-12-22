#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: our own machine-code call of the published PHYDIO, DSKIO and DSKCHG entries, typed in BASIC; the screen and the disk image read back.
"""A drive number at PHYDIO ($0144), at the disk ROM's DSKIO ($4010) and DSKCHG ($4013), and in CALL FORMAT, on a one-drive
machine: what is asked, what is answered, and whether a write reaches the disk in the drive.

    python3 -u evidence/phydrv_probe.py [CASE ...]
"""
import concurrent.futures
import os
import shutil
import sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib")]
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

ML = "3A40D00601" "0EF9ED5B44D02100D13A43D00F3A40D0" "CD4401" "3241D09F3242D0C9"
#     A=drive B=1   C=F9 DE=sector HL=D100, Cy = the direction   PHYDIO  code, Cy kept
PROG = ["CLEAR 200,&HD000", '10 A$="' + ML + '":FOR I=0 TO LEN(A$)/2-1:POKE &HD000+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT',
        "20 FOR I=&HD100 TO &HD2FF:POKE I,&HA7:NEXT:DEFUSR=&HD000",
        "30 READ D,W,S:IF D<0 THEN END", "40 POKE &HD040,D:POKE &HD043,W:POKE &HD044,S AND 255:POKE &HD045,S\\256",
        '50 A=USR(0):PRINT "D";D;"W";W;"A";PEEK(&HD041);"C";PEEK(&HD042):GOTO 30']
# LD A,(drive) LD BC,$00F9 LD HL,$F195 LD IY,($F347) LD IX,$4013 CALL CALSLT EI; A and B stored
CHG = "3A40D0" "01F900" "2195F1" "FD2A47F3" "DD211340" "CD1C00" "FB" "3241D0" "78" "3243D0" "C9"
# the same for DSKIO: B = 3 sectors from 900 to $D100, a read
IO = "3A40D0" "0603" "0EF9" "118403" "2100D1" "B7" "FD2A47F3" "DD211040" "CD1C00" "FB" "3241D0" "78" "3243D0" "C9"
S = 900                                                  # a data sector
CASES = {"a_b_a": ([0, 1, 0], 0), "b": ([1], 0), "a_b_b": ([0, 1, 1], 0), "c": ([2], 0), "w_b": ([0, 1], 1), "w_c": ([2], 1),
         "filesb_a": ([0], 0), "filesb_b": ([1], 0)}


def direct(ml, drives):
    return [PROG[0], PROG[1].replace(ML, ml), "20 DEFUSR=&HD000", "30 READ D:IF D<0 THEN END",
            '40 POKE &HD040,D:A=USR(0):PRINT "D";D;"A";PEEK(&HD041);"B";PEEK(&HD043):GOTO 30',
            "60 DATA " + ",".join(map(str, drives)) + ",-1", "CLS", "RUN", "", ""]


# LINES, whole line lists: the DSKCHG answers around a swap, drives that are not there, FORMAT with the other drive held
# keys put in the keyboard buffer before the prompt: n of them, code c ($F3F8 / $F3FA, the buffer at $FBF0)
def ahead(n, c, line):
    return [f"10 FOR I=0 TO 3:POKE &HFBF0+I,{c}:NEXT:POKE &HF3FA,&HF0:POKE &HF3FB,&HFB:POKE &HF3F8,&HF0+{n}:POKE &HF3F9,&HFB",
            line, "CLS", "RUN"]


LINES = {"ahead_dskf": ahead(2, 81, '20 PRINT DSKF(2):PRINT "[";INKEY$;"]"'), "ahead_fmt": ahead(1, 65, "20 CALL FORMAT"),
         "fmt_a1enter": ["CLS", "CALL FORMAT", "A", "1"],
         "chg_abba": direct(CHG, [0, 1, 1, 0]), "chg_c": direct(CHG, [2, 3]), "io_c": direct(IO, [2, 0, 5]),
         "fmt_a": ['FILES"B:"', "", "CLS", "CALL FORMAT", "A", "1", " "],
         "fmt_b": ["CLS", "CALL FORMAT", "B", "1", " "]}


def one(job):
    name, side, m = job
    drives, w = CASES.get(name, ([0], 0))
    dsk = probe_tmp.tmp(f"phydrv_{name}_{side}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    before = open(dsk, "rb").read()
    data = "60 DATA " + ",".join(f"{d},{w if i == len(drives) - 1 else 0},{S}" for i, d in enumerate(drives)) + ",-1,0,0"
    pre = ['FILES"B:"', ""] if name.startswith("filesb") else []
    scr = omsx_repl.run_cases(m, [("direct", LINES.get(name) or PROG + [data] + pre + ["CLS", "RUN", "", "", ""])], batch=False, diska=dsk,
                              boot=14.0, reset=("", "SCREEN 0:WIDTH 40"), step=4.0, run_gap=8.0)[0]
    after = open(dsk, "rb").read()
    ch = sorted({i // 512 for i in range(len(before)) if before[i] != after[i]}) if before != after else []
    r = [scr[i:i + 40].strip() for i in range(0, len(scr), 40)] if scr else ["<NO READING>"]
    return name, side, " | ".join(x for x in r if x and not x.startswith(("color", "Ok", "RUN", "CLS"))), ch


def main():
    jobs = [(n, s, m) for n in sys.argv[1:] or [*CASES, *LINES] for s, m in (
        ("CF-3300", "National_CF-3300"), ("NMS 1200", "Philips_VG_8020_NMS1200"), ("zerobas", "zerobas_MSX1_EU_DISK"))]
    with concurrent.futures.ThreadPoolExecutor(4) as x:
        for n, s, t, ch in x.map(one, jobs):
            print(f"{n:11} {s:9} {'DISK WRITTEN' if ch else 'disk as it was'}  {t}", flush=True)


if __name__ == "__main__":
    main()
