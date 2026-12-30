#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of DSKF, DSKI$ and DSKO$ (docs/keywords; docs/spec-method.md §3a). Each case is a machine at its first prompt with a disk of its own: two small files,
and in fourteen sectors that no file has a text that says which sector it is. What is kept: what the screen shows after each command, and which sectors of the disk have changed, with
the number of the sector that they are a copy of.

    python3 probes/basic/spec/kdsk.py [WORD ...]     both machines, into scratch/KDS_run1.out, and where they differ

Clean room: typed BASIC and our own disk; the text screen and our own disk out. A sector is only written after one of ours was read into the buffer, and the buffer is never looked at.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import kfil
import kgfx
import kprg
import msxrun

RUN = "KDS_run1.out"
MACHINES = kfil.MACHINES
OURS = [0, 7, 255, 256, 423, 424, 511, 512, 600, 601, 602, 832, 1023, 1024, 1300, 1439]         # the sectors with a text of ours; 0 and 7 are the disk's own
READ = "A$=DSKI$(0,600):"
KEEP = ":DSKO$0,1300"                        # what is in the buffer goes to sector 1300

DRIVES = ["3", "9", "255", "256", "-1", "40000", "1E9", '"A"', "A$", "1/0"]
NUMBERS = ["600.4", "600.5", "600.9", "&H258", "N", "255", "256", "1439", "1440", "-1", "-600", "32767", "32768", "40000", "64936", "65535", "65536", "1E9"]
CASES = {
    "DSKF": [("one", x) for x in (["PRINT DSKF(0)"], ["PRINT DSKF(1)"], ["A%=DSKF(0):PRINT A%"], ["PRINT DSKF(0)*2-1"], ["PRINT DSKF(0.9)"], ["PRINT DSKF(1.9)"], ["PRINT DSKF(-0.5)"], ["PRINT DSKF (0)"], ["N=1:PRINT DSKF(N)"], ["PRINT DSKF(0);DSKF(0)"],
                                  ['KILL"A.TXT":PRINT DSKF(0)'], ['KILL"*.*":PRINT DSKF(0)'], ['OPEN"X"FOROUTPUTAS1:CLOSE:PRINT DSKF(0)'], ['OPEN"X"FOROUTPUTAS1:PRINT#1,1:CLOSE:PRINT DSKF(0)'], ['OPEN"X"FOROUTPUTAS1:PRINT#1,STRING$(200,65):PRINT DSKF(0):CLOSE:PRINT DSKF(0)'],
                                  ['A$=STRING$(99,65)', 'OPEN"X"FOROUTPUTAS1:?#1,A$;A$;A$;A$;A$;A$', "PRINT DSKF(0)"], ['OPEN"X"FOROUTPUTAS1:PRINT DSKF(0)'],
                                  ['COPY"B.TXT"TO"X":PRINT DSKF(0)'], ["10 PRINT DSKF(0)", "RUN"])]
    + [("drive", [f"PRINT DSKF({x})"]) for x in DRIVES]
    + [("form", [x]) for x in ("PRINT DSKF", "PRINT DSKF 0", "PRINT DSKF()", "PRINT DSKF(0", "PRINT DSKF(0,1)", "PRINT DSKF(,)", "DSKF(0)", "DSKF(0)=1", "PRINT DSKF$(0)", "A$=DSKF(0)", "PRINT DSKF(0)X")],
    "DSKI$": [("one", x) for x in (["A$=DSKI$(0,600):PRINT LEN(A$)"], [READ + "DSKO$0,1300"], ["A$=DSKI$(1,600):DSKO$0,1300"], ['PRINT DSKI$(0,600);"x"' + KEEP], ["IF DSKI$(0,600)=\"\"THEN DSKO$0,1300"], ["A$=DSKI$(0,600)+DSKI$(0,601)" + KEEP], ["A$=DSKI$ (0,600)" + KEEP],
                                   ["A$=DSKI$(0,600):PRINT 1", "DSKO$0,1300"], ["10 A$=DSKI$(0,600)", "20 DSKO$0,1300", "RUN"], ["A$=DSKI$(0.9,600)" + KEEP], ["A$=DSKI$(1.9,600)" + KEEP], [READ + "PRINT DSKF(0)"])]
    + [("sector", [f"N=600:{READ}A$=DSKI$(0,601):A$=DSKI$(0,{x}){KEEP}"]) for x in NUMBERS]
    + [("drive", [f"{READ}A$=DSKI$({x},601)", "DSKO$0,1300"]) for x in DRIVES]
    + [("form", [x]) for x in ("A$=DSKI$", "A$=DSKI$(0)", "A$=DSKI$()", "A$=DSKI$(0,)", "A$=DSKI$(,600)", "A$=DSKI$(0,600", "A$=DSKI$(0,600,1)", "A$=DSKI$0,600", "DSKI$(0,600)", "DSKI$0,600", "A=DSKI$(0,600)", 'A$=DSKI$(0,"A")', "A$=DSKI$(0,A$)", "A$=DSKI$(0,1/0)")]
    + [("order", [x]) for x in ('A$=DSKI$(9,"A")', "A$=DSKI$(9,1E9)", "A$=DSKI$(9)", "A$=DSKI$(9,600", 'A$=DSKI$("A",1E9)', "A$=DSKI$(256,1E9)", "A$=DSKI$(9,600,1)")],
    "DSKO$": [("one", x) for x in ([READ + "DSKO$0,1300"], [READ + "DSKO$1,1300"], [READ + "DSKO$0,1300:DSKO$0,1024"], [READ + "DSKO$0,1300:PRINT 1"], [READ + "DSKO$ 0 , 1300"], [READ + "DSKO$(0),(1300)"], [READ + "N=1300:DSKO$0,N"], [READ + "DSKO$0.9,1300"], [READ + "DSKO$1.9,1300"],
                                   ["10 A$=DSKI$(0,600)", "20 DSKO$0,1300", "RUN"], [READ + "DSKO$0,600"])]
    + [("sector", [f"N=601:{READ}DSKO$0,{x.replace('600', '601').replace('258', '259').replace('64936', '64935')}"]) for x in NUMBERS]
    + [("drive", [f"{READ}DSKO${x},1300"]) for x in DRIVES]
    + [("form", [READ + x]) for x in ("DSKO$", "DSKO$0", "DSKO$0,", "DSKO$,1300", "DSKO$0,1300,1", "DSKO$(0,1300)", "DSKO$0,1300X", "DSKO$0,1300;", "A$=DSKO$(0,1300)", "A$=DSKO$", "DSKO 0,1300", 'DSKO$0,"A"', "DSKO$0,A$", "DSKO$0,1/0", 'DSKO$0,1300,"x"')]
    + [("order", [READ + x]) for x in ('DSKO$9,"A"', "DSKO$9,1E9", "DSKO$9", 'DSKO$"A",1E9', "DSKO$256,1E9", "DSKO$9,1300X")],
}
OUTPUTS = ["shown", "sectors"]


def image():
    out = bytearray(msxrun.disk({"A.TXT": b"one", "B.TXT": b"two" * 600}))
    for n in OURS[2:]:
        out[n * 512:n * 512 + 512] = (f"sector {n} " * 60).encode()[:512]
    return bytes(out)


def measure(job):
    who, word, lines = job
    was, keys = image(), kprg.typed(lines)
    s = msxrun.session(dict(MACHINES)[who], keys, disks={"a": was}, silent=12, limit=300)
    now, old = s.disks["a"], {was[n * 512:n * 512 + 512]: n for n in OURS}
    files = [n for n in range(1, 40) if word == "DSKF" or n not in OURS]                         # the FAT, the directory and new files: DSKF's own number says enough
    changed = [n for n in range(1440) if n not in files and now[n * 512:n * 512 + 512] != was[n * 512:n * 512 + 512]]
    return {"shown": kprg.rows(keys, s), "sectors": [f"{n}={old.get(now[n * 512:n * 512 + 512], '?')}" for n in changed]}


def everything(whos):
    jobs = [(w, k, ls) for w in whos for k, cs in CASES.items() for _, ls in cs]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).append(got)
    return out


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kprg.load(RUN, CASES)


def shown(x):
    return " | ".join(" / ".join(y) for y in x["shown"]) + ("  [" + ", ".join(x["sectors"]) + "]" if x["sectors"] else "")


if __name__ == "__main__":
    raise SystemExit(kprg.main(sys.argv[1:], RUN, CASES, everything, __file__, shown))
