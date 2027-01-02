#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BASIC's file statements when the disk is taken out in the middle, or when a sector of the directory cannot be read.

    python3 probes/disk/diskout_probe.py --record              the originals, into diskout_probe.out
    python3 probes/disk/diskout_probe.py --check MACHINE...     ours, compared with diskout_probe.out
    python3 probes/disk/diskout_probe.py MACHINE...             only show

The disk leaves the drive at `OUT &H2E,1` and is back after the third error; the handler goes on with RESUME or RESUME NEXT. A row: the
errors (the statement's number, ERR), then what the program printed about the files. `baddir`: the first sector of the directory has a wrong
checksum (a DMK image, see dskierr_probe.py). The HBD-F1 is not asked that one: it answers from an older reading of the disk.
That program waits first: for about a second after a disk call no machine looks whether the disk is another one.

CLEAN-ROOM: programs of our own, their printer output and their own files. No ROM byte is read.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "diskout_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OLD = "THE QUICK BROWN FOX 0123456789 ABCDEFGHI\n"
FILES = {"T.TXT": OLD * 100, "D.DAT": bytes(48 + i // 128 % 10 for i in range(3000)), "B.BIN": b"\xfe\x00\xa0\xff\xa7\x00\xa0" + bytes(2048),
         "K.TXT": "K\n", "M.TXT": "M\n"}
HEAD = "10 MAXFILES=3:CLEAR 1500:SCREEN 0:WIDTH 37\n20 ON ERROR GOTO 9000:E=0\n"
TAIL = """8000 LPRINT"done";E:PRINT"x":END
9000 E=E+1:PRINT"e";ERR:LPRINT S;"E";ERR:IF E=3 THEN OUT &H2E,2:T=TIME:FOR W=0TO1:W=-(TIME-T>90 OR TIME<T):NEXT
9010 IF E>%d THEN LPRINT"many":END
9020 RESUME%s
"""
OUT = "OUT &H2E,1"
RESUME, NEXT = TAIL % (8, ""), TAIL % (40, " NEXT")
RAND = 'OPEN"D.DAT"AS#1 LEN=100:FIELD#1,100 AS A$'
CASES = {
    "eof": (NEXT, f'100 OPEN"T.TXT"FOR INPUT AS#1:FOR N=1TO12:L$=INPUT$(128,#1):NEXT:{OUT}\n120 S=2:A=EOF(1)\n130 S=3:CLOSE\n'),
    "get": (RESUME, f'100 {RAND}:Q=0:FOR N=1TO30:IF N=12 THEN {OUT}\n120 S=2:GET#1,N:Q=(Q*3+ASC(A$)) MOD 9973:NEXT\n150 S=3:CLOSE:LPRINT Q\n'),
    "put": (RESUME, f'100 {RAND}:FOR N=1TO45:IF N=12 THEN {OUT}\n120 S=2:LSET A$=STR$(N)+".":PUT#1,N:NEXT\n150 S=3:CLOSE\n'
            f'160 S=4:{RAND}:FOR N=1TO45:GET#1,N:IF LEFT$(A$,4)<>LEFT$(STR$(N)+". ",4) THEN LPRINT"lost";N\n170 NEXT:LPRINT LOF(1):CLOSE\n'),
    "putnew": (RESUME, f'100 {RAND}:FOR N=31TO70:IF N=42 THEN {OUT}\n120 S=2:LSET A$=STR$(N)+".":PUT#1,N:NEXT\n150 S=3:CLOSE\n'
               f'160 S=4:{RAND}:FOR N=31TO70:GET#1,N:IF LEFT$(A$,4)<>LEFT$(STR$(N)+". ",4) THEN LPRINT"lost";N\n170 NEXT:LPRINT LOF(1):CLOSE\n'),
    "close": (RESUME, f'100 OPEN"W.TXT"FOR OUTPUT AS#1:FOR N=1TO70:PRINT#1,STRING$(30,65):NEXT:{OUT}\n150 S=3:CLOSE#1\n'
              '160 S=4:OPEN"W.TXT"FOR INPUT AS#1:LPRINT LOF(1):CLOSE\n'),
    "append": (NEXT, f'100 {OUT}:E=2\n110 S=1:OPEN"T.TXT"FOR APPEND AS#1\n120 S=2:PRINT#1,"MORE"\n130 S=3:CLOSE\n'),
    "bload": (RESUME, f'100 {OUT}\n110 S=1:BLOAD"B.BIN"\n120 S=2:FILES\n130 S=3:LPRINT DSKF(0)\n'),
    "bsave": (RESUME, f'100 {OUT}\n110 S=1:BSAVE"X.BIN",&HA000,&HA800\n130 S=3:LPRINT DSKF(0):OPEN"X.BIN"AS#1:LPRINT LOF(1):CLOSE\n'),
    "copy": (RESUME, f'100 {OUT}\n110 S=1:COPY"T.TXT"TO"U.TXT"\n120 S=2:KILL"K.TXT"\n125 S=3:NAME"M.TXT"AS"Z.TXT"\n'
             '130 S=4:LPRINT DSKF(0):OPEN"U.TXT"AS#1:LPRINT LOF(1):CLOSE\n'),
    "baddir": (NEXT, '90 T=TIME:FOR I=0TO1:I=-(TIME-T>200):NEXT\n100 E=4:S=1:OPEN"T.TXT"FOR INPUT AS#1\n110 S=2:OPEN"T.TXT"FOR APPEND AS#1\n120 S=3:OPEN"NONE"FOR INPUT AS#1\n130 S=4:BLOAD"B.BIN"\n'
               '140 S=5:KILL"K.TXT"\n150 S=6:NAME"M.TXT"AS"Z.TXT"\n160 S=7:FILES\n170 S=8:COPY"T.TXT"TO"U.TXT"\n180 S=9:OPEN"D.DAT"AS#1\n190 S=10:CLOSE\n'),
}


def run(job):
    machine, case = job
    tail, body = CASES[case]
    path = probe_tmp.tmp("diskout_" + "".join(c for c in machine + case if c.isalnum()))
    image = msxrun.disk({**FILES, "P.BAS": (HEAD + body + tail)})
    path += ".dmk" if case == "baddir" else ".dsk"
    with open(path, "wb") as f:
        f.write(dskierr_probe.dmk(image, {7}) if case == "baddir" else image)
    tcl = ("!proc do_go {} {if {$::wp_last_value==1} {after time 0.001 {diska eject}} else {after time 0.02 {diska {%s}}}}; "
           "debug set_watchpoint write_io 0x2E {} {do_go}; diska {%s}") % (path, path)
    got = msxrun.session(machine, ['LOAD"P.BAS"', tcl, "RUN"], disks={"a": image}, silent=25, limit=300, timeout=200)
    text = got.printer.decode("latin-1").replace("\r", "")
    return job, "; ".join(" ".join(x.split()) for x in text.split("\n") if x.strip()) or "nothing"


def measure(machines):
    jobs = [(m, c) for c in CASES for m in machines if not (c == "baddir" and "HBD-F1" in m)]
    with ThreadPoolExecutor(8) as pool:
        return dict(pool.map(run, jobs))


def main(args):
    if args[:1] == ["--check"]:
        with open(RECORD, encoding="utf-8") as f:
            want = dict(x.rstrip("\n").split(": ", 1) for x in f if x[0] != "#")
        got = measure(args[1:])
        bad = [(m, c) for (m, c), v in got.items() if v != want[c]]
        for m, c in bad:
            print(f"FAIL {m} {c}: {got[m, c]}\n     originals: {want[c]}")
        print(f"diskout: {len(got) - len(bad)} of {len(got)} as the originals")
        return bool(bad)
    record = args == ["--record"]
    got = measure(REFS if record else args)
    lines = []
    for case in CASES:
        rows = {}
        for (m, c), v in got.items():
            if c == case:
                rows.setdefault(v, []).append(m)
        if record and len(rows) > 1:
            sys.exit(f"diskout: the originals differ in {case}: {rows}")
        lines += [f"{case}: {v}" + ("" if record else "   | " + ", ".join(m)) for v, m in rows.items()]
    text = "\n".join(lines) + "\n"
    if record:
        with open(RECORD, "w", encoding="utf-8") as f:
            f.write("# command: python3 probes/disk/diskout_probe.py --record\n# " + ", ".join(REFS) + "\n" + text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
