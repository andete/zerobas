#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""getspa_probe -- BASIC's entry $668E, "room for a string of A bytes", which a disk ROM's LSET and RSET call.

    python3 probes/start/getspa_probe.py --record         the originals, into getspa_probe.out
    python3 probes/start/getspa_probe.py --check          ours against that

A small routine of our own, called with USR, sets A and the other registers, calls the entry and stores the registers it gets back, with FRETOP ($F69B) before
and after. A BASIC program prints what they say: where DE points from FRETOP, how far FRETOP fell, which registers are as they were.

CLEAN-ROOM: registers after a call, and a published cell of the work area. Which entry a disk ROM calls was seen with a copy of our own ROM.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "getspa_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
# CLEAR's string memory, garbage made first, A
CASES = [(300, 0, 5), (300, 0, 0), (300, 0, 1), (300, 0, 255), (300, 0, 200), (100, 0, 100), (100, 0, 101), (200, 150, 100), (200, 150, 200), (200, 150, 201)]
CODE = bytes.fromhex("2A9BF62210D1 3E00 013412 117856 21BC9A CD8E66 2206D1 ED5304D1 ED4302D1 F5E12200D1 2A9BF62212D1 C9")


def program(case):
    room, garbage, a = case
    code = CODE[:7] + bytes([a]) + CODE[8:]
    lines = ["10 CLEAR %d,&HCFFF:DEFINT A-Z:ON ERROR GOTO 90:F!=FRE(\"\")" % room,
             "20 FOR I=0 TO %d:READ A:POKE &HD000+I,A:NEXT:DEFUSR=&HD000" % (len(code) - 1)]
    if garbage:
        lines += ['30 A$=STRING$(%d,"x"):A$=""' % garbage]
    lines += ["40 A=USR(0)", "50 DEF FNW!(A)=PEEK(&HD100+A)+256!*PEEK(&HD101+A)",
              '60 LPRINT"DE=FRETOP+";FNW!(4)-FNW!(18);:LPRINT"FELL";FNW!(16)-FNW!(18);',
              '70 LPRINT"A";PEEK(&HD101);:LPRINT"BC";FNW!(2)=&H1234;:LPRINT"HL";FNW!(6)=&H9ABC+65536!:END',
              '90 LPRINT"ERROR";ERR:END']
    data = [str(x) for x in code]
    return lines + ["%d DATA %s" % (100 + i, ",".join(data[i:i + 20])) for i in range(0, len(data), 20)]


def run(job):
    machine, case = job
    got = basrun.one(machine, program(case), {}, 40)
    return "%d bytes, %d of garbage, A = %d: %s" % (*case, "|".join(x.strip() for x in got.printer or [] if x.strip()) or "no answer " + got.error)


def main():
    record = sys.argv[1:] == ["--record"]
    machines = REFS if record else OURS
    jobs = [(m, c) for m in machines for c in CASES]
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    want = [got[REFS[0], c] for c in CASES] if record else [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    bad = [(m, w, got[m, c]) for m in machines for c, w in zip(CASES, want, strict=True) if got[m, c] != w or "no answer" in w]
    for m, w, g in bad:
        print("%s\n   expected: %s\n   answer:   %s" % (m, w, g))
    if record and not bad:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/getspa_probe.py --record\n# $668E, the same on %s\n" % ", ".join(REFS))
            f.write("\n".join(want) + "\n")
    print("getspa: %d of %d as the originals" % (len(jobs) - len(bad), len(jobs)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
