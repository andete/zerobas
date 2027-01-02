#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A file whose chain of clusters links to 0: which sectors does each way of reading it give?

Every sector of our own disk from the end of the directory on holds its number, so the text read says where it came from. Five files
start in cluster 20 up and link to 0, 1, 0, 0 and the end mark $FFF; they are 5, 5, 9, 4 and 5 sectors long.

CLEAN-ROOM: our own disk and BASIC program; the printer's output.

  python3 probes/disk/zerolink_probe.py --record          the originals -> evidence/zerolink_probe.out
  python3 probes/disk/zerolink_probe.py --check [OURS ...]
"""
import os
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "zerolink_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Philips_NMS_1200", "Philips_NMS_8250", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]
CASES = [(20, 0, 2247), (21, 1, 2247), (22, 0, 4300), (23, 0, 2048), (24, 0xFFF, 2247)]
# COPY on an original reads the last, partly filled sector through the end mark, from a place outside the disk; ours stops at the mark
KNOWN = {"F0.TXT copy 2247  S0050 S0051 S0010 S0011 S1276": "F0.TXT copy 2048  S0050 S0051 S0010 S0011",
         "F1.TXT copy 2247  S0052 S0053 S0012 S0013 S1288": "F1.TXT copy 2048  S0052 S0053 S0012 S0013"}
PROGRAM = """10 ONERRORGOTO900
20 FORI=0TO4:F$="F"+CHR$(48+I)+".TXT"
30 PRINTI:LPRINT F$;" input";:OPENF$FORINPUTAS#1:L=LOF(1):P$=""
40 IFEOF(1)THEN50ELSELINEINPUT#1,A$:A$=LEFT$(A$,5):IFA$=P$THEN40ELSEP$=A$:LPRINT" ";A$;:GOTO40
50 LPRINT:CLOSE
60 LPRINT F$;" get";:OPENF$AS#1LEN=128:FIELD#1,5ASR$:FORJ=1TOL\\128+2STEP4:GET#1,J:LPRINT" ";:FORK=1TO5:C$=MID$(R$,K,1):IFC$>" "THENLPRINTC$;ELSELPRINT"-";
70 NEXT:NEXT:LPRINT:CLOSE
80 LPRINT F$;" back";:OPENF$AS#1LEN=128:FIELD#1,5ASR$:FORJ=((L-1)\\512)*4+1TO1STEP-4:GET#1,J:LPRINT" ";:FORK=1TO5:C$=MID$(R$,K,1):IFC$>" "THENLPRINTC$;ELSELPRINT"-";
90 NEXT:NEXT:LPRINT:CLOSE
100 LPRINT F$;" copy";:COPYF$TO"C":OPEN"C"AS#1LEN=128:FIELD#1,5ASR$:LPRINTLOF(1);:FORJ=1TO(LOF(1)-1)\\128+1STEP4:GET#1,J:LPRINT" ";:FORK=1TO5:C$=MID$(R$,K,1):IFC$>" "THENLPRINTC$;ELSELPRINT"-";
110 NEXT:NEXT:LPRINT:CLOSE:KILL"C"
190 NEXTI:LPRINT"done":END
900 LPRINT" ERR";ERR;"in";ERL:CLOSE:IFERL<60THENRESUME60ELSEIFERL<80THENRESUME80ELSEIFERL<100THENRESUME100ELSERESUME190
"""


def disk():
    d = bytearray(msxrun.disk({"P.BAS": PROGRAM.replace("\n", "\r\n")}))
    fat = bytearray(d[512:2048])

    def put(c, v):
        i = c * 3 // 2
        if c & 1:
            fat[i], fat[i + 1] = (fat[i] & 15) | (v & 15) << 4, v >> 4
        else:
            fat[i], fat[i + 1] = v & 255, (fat[i + 1] & 0xF0) | v >> 8

    for s in [10, 11, 12, 13] + list(range(40, 1440)):
        d[s * 512:s * 512 + 512] = ((b"S%04d" % s).ljust(30) + b"\r\n") * 16
    for k, (c, link, size) in enumerate(CASES):
        at = 3584 + 32 * (1 + k)
        d[at:at + 32] = b"F%d      TXT\0" % k + bytes(14) + struct.pack("<HI", c, size)
        put(c, link)
    for i in range(25, 700):
        put(i, 0)
    for f in 0, 1:
        d[512 + 1536 * f:2048 + 1536 * f] = fat
    return bytes(d)


def answer(machine):
    s = msxrun.session(machine, ["", 'RUN"P.BAS"'], disks={"a": disk()}, limit=240, silent=60)
    p = s.printer if isinstance(s.printer, bytes) else b"".join(x if isinstance(x, bytes) else str(x).encode() + b"\n" for x in s.printer)
    rows = [r.rstrip() for r in p.decode("latin1").replace("\r", "").split("\n") if r.strip()]
    return rows if rows and rows[-1] == "done" else rows + [f"nothing more: {s.messages}"[:300]]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(machines, ex.map(answer, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/zerolink_probe.py --record\n" + "".join(f"{m}: {r}".splitlines()[0] + "\n" for m, rows in got.items() for r in rows))
        print(open(OUT).read())
        return 0
    want = {}
    for x in open(OUT):
        if not x.startswith("#"):
            m, r = x.rstrip("\n").split(": ", 1)
            want.setdefault(m, []).append(r)
    want = {m: [KNOWN.get(r, r) for r in rows] for m, rows in want.items()}
    bad = 0
    for m, rows in got.items():
        if rows not in want.values():
            bad += 1
            near = next(iter(want.values()))
            print(*[f"{m}: {a}\n   an original: {b}" for a, b in zip(rows + [""] * 99, near) if a != b], sep="\n")
    print(f"zerolink: {len(got) - bad} of {len(got)} as an original")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
