#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""fileflag_probe -- the bit in a file's block that says "a program in tokens": which statements clear it?

    python3 probes/disk/fileflag_probe.py --record         the originals, into fileflag_probe.out
    python3 probes/disk/fileflag_probe.py --check          our BASIC with makers' disk ROMs against that

Bit 7 of byte 7 in file 0's block. A maker's disk ROM sets it when it opens such a program and does not clear it for another file. Each row sets the bit with
POKE, or fills two blocks with 255, runs a statement, and then runs a program in text. Without a statement that clears it the text is taken for tokens.

CLEAN-ROOM: programs of our own; only what they print is read. The block lies in BASIC's RAM and is only written.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "fileflag_probe.out")
FILES = {"D.TXT": b"abcdefgh" * 8, "Q.BAS": b'10 LPRINT "Q runs"\r\n20 END\r\n\x1a'}
POKE = "POKE VARPTR(#1)-258,128"
FILL = "A=VARPTR(#1)-265:FOR I=A TO A+529:POKE I,255:NEXT"
NEWPLACE = "CLEAR 400:A=VARPTR(#1):FOR I=A-535 TO A-505:POKE I,255:NEXT"     # where MAXFILES=2 puts file 0's block
HIGH = "FOR I=&HCD00 TO &HCFFF:POKE I,255:NEXT"                              # and a CLEAR with an address, which leaves the bit as it is there
RUN = 'RUN"Q.BAS"'
ROWS = [[POKE, RUN], [POKE, 'LOAD"Q.BAS",R'], [POKE, "CLOSE#1", RUN], [POKE, "CLOSE", RUN], [POKE, "CLEAR", RUN], [POKE, "CLEAR 200", RUN],
        [NEWPLACE, "MAXFILES=2", RUN], [HIGH, "CLEAR 200,&HD000", "CLOSE", RUN], [POKE, "MAXFILES=1", RUN], [POKE, 'OPEN"D.TXT"AS#1 LEN=8:CLOSE', RUN], [FILL, "MAXFILES=2", RUN],
        [FILL, "MAXFILES=3", RUN], [FILL, "MAXFILES=2", 'LOAD"Q.BAS",R'], [FILL, "MAXFILES=0", RUN],
        ['OPEN"D.TXT"AS#1 LEN=8:FIELD#1,8 AS R$:GET#1,1', "MAXFILES=2", 'LOAD"Q.BAS",R']]
REFS = ["Philips_VG_8020+Philips_NMS_1200", "Philips_NMS_8250", "Philips_NMS_8250+msxdos2", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU+Sony_HBD-F1", "zerobas_MSX2_EU+Sony_HBD-F1", "zerobas_MSX2_EU_DISK+msxdos2", "zerobas_MSX2P_JP+Sony_HBD-F1"]


def run(job):
    machine, row = job
    got = basrun.one(machine, ["%d %s" % (10 * i + 10, s) for i, s in enumerate(row)], FILES, 45, volume=True)
    return "runs" if "Q runs" in str(got.printer) else "taken for tokens" if "Syntax error in 20556" in str(got.screen) else "no answer"


def table(machines):
    jobs = [(m, r) for m in machines for r in ROWS]
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip([(m, str(r)) for m, r in jobs], ex.map(run, jobs)))
    return {m: ["%s: %s" % (" : ".join(r), got[m, str(r)]) for r in ROWS] for m in machines}


def main():
    if sys.argv[1:] == ["--record"]:
        got = table(REFS)
        first = got[REFS[0]]
        bad = [(m, r) for m in REFS for r, f in zip(got[m], first) if r != f or "no answer" in r]
        for m, r in bad:
            print("the originals differ, or one gave no answer: %s: %s" % (m, r))
        if bad:
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/fileflag_probe.py --record\n# the same on %s\n" % ", ".join(REFS))
            f.write("\n".join(first) + "\n")
        print("recorded %d rows" % len(first))
        return 0
    want = [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    red = 0
    for m, got in table(OURS).items():
        bad = [(w, g) for w, g in zip(want, got) if w != g]
        red += len(bad) + abs(len(want) - len(got))
        for w, g in bad:
            print("%s\n   original: %s\n   ours:     %s" % (m, w, g))
        print("fileflag: %s: %d of %d as the originals" % (m, len(want) - len(bad), len(want)))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
