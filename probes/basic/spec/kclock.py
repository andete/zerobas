#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of TIME and BASE (docs/keywords/TIME.md, BASE.md; docs/spec-method.md §3a): one BASIC program a word, from a disk's AUTOEXEC.BAS or
a tape, with ON ERROR. The frame interrupt is off, so that TIME stands still at the 1234 every case starts with; two cases switch it on. A case of BASE starts with
the table of addresses as the machine has it, in a screen mode of its own. What is kept: the error, V (-1 before), the type of V where USR took it, and then TIME,
or the video chip's registers 2-6 as the work area has them and the entries of the table that changed.

    python3 probes/basic/spec/kclock.py [WORD]     both machines, into scratch/KCL_run1.out, and where they differ

Clean room: our own BASIC and a few bytes of machine code in; the printer out."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402
import kauto  # noqa: E402  (its run files: a `# command:` line and JSON)
import kstop  # noqa: E402

RUN = "KCL_run1.out"
MACHINES = kstop.MACHINES
NUMBERS = ["0", "1", "32767", "32768", "40000", "65535", "65535.9", "65536", "70000", "-1", "-1.6", "1.6", "-.9", "32768.9", "-32768", "-32768.9", "-32769", '"A"', "1/0", "A$",
           "A%", "B!", "&HFFFF"]
STEPS = [1024, 64, 2048, 128, 2048] * 2 + [1024, 8192, 8192, 128, 2048] + [1024, 64, 2048, 128, 2048]


def tables():
    """BASE(n)=a from SCREEN 0 for the modes 1-3: a multiple of the table's step, half a step past it, the last one below 16384"""
    out = []
    for n in range(5, 20):
        s = STEPS[n]
        out += [("store", 0, f"BASE({n})={a}") for a in (s, s + s // 2, 16384 - s)]
    return out


# the law, the screen mode, the statement
CASES = {
    "TIME": [("store", 0, f"TIME={x}") for x in NUMBERS]
    + [("read", 0, x) for x in ("V=TIME", "V=-TIME", "V=TIME+1", "V=USR(TIME)", "TIME=40000:V=TIME", "TIME=65535:V=TIME", "TIME=40000:A%=TIME", "TIME=32767:A%=TIME:V=A%", "A$=TIME",
                                "POKE&HFC9E,1:POKE&HFC9F,2:V=TIME", "TIME=258:V=PEEK(&HFC9E)", "V=TIME(0)", "V=TIME*2-TIME", "TIME=TIME+1:V=TIME")]
    + [("form", 0, x) for x in ("TIME", "TIME=", "TIME 5", "LET TIME=5", "TIME=5,6", "FOR TIME=1 TO 2", "READ TIME", "SWAP TIME,A", "TIME(1)=5", "TIME$=5", "V=TIME$")]
    + [("runs", 0, x) for x in ("TIME=65500:GOSUB80:V=TIME\\100:TIME=7", "TIME=950:GOSUB80:V=TIME\\100:TIME=7")],
    "BASE": [("read", 0, f"V=BASE({n})") for n in list(range(20)) + ["4.9", "19.9", "-.9", "20", "-1", "32767", "32768", "-32769", "99999", '"A"', "1/0", "B%", "A$"]]
    + [("read", 0, x) for x in ("V=USR(BASE(5))", "V=-BASE(5)", "V=BASE(5)+1", "V=BASE(BASE(0)+5)")] + [("read", m, "V=BASE(5)+BASE(2)") for m in (1, 2, 3)] + tables()
    + [("store", 0, f"BASE(5)={x}") for x in ("0", "1024.9", "1025", "-1", "-.9", "16384", "32767", "32768", "-32769", "70000", '"A"', "1/0", "D%")]
    + [("own", m, f"BASE({5 * m + t})={a}") for m in range(4) for t, a in enumerate((3072, 8192, 8192, 7040, 4096))]
    + [("own", m, x) for m, x in ((0, "BASE(5)=1024:BASE(0)=3072"), (1, "BASE(10)=3072:BASE(5)=1024"), (1, "BASE(11)=0:BASE(12)=8192:BASE(5)=1024"),
                                  (2, "BASE(15)=1024:BASE(10)=3072"), (2, "BASE(16)=64:BASE(17)=2048:BASE(11)=0"), (3, "BASE(10)=1024:BASE(15)=3072"))]
    + [("other", m, f"BASE({5 * k + t})={a}") for m in range(4) for k in range(4) if k != m for t, a in enumerate((3072, 8192, 8192, 7040, 4096)) if t in (0, 2)]
    + [("form", 0, x) for x in ("BASE(5)", "BASE(5)=", "BASE(5)1024", "BASE()=0", "BASE=0", "BASE 5=0", "BASE(5)=0,1", "BASE(5,1)=0", "LET BASE(5)=0", "V=BASE", "V=BASE 5", "V=BASE()",
                                "V=BASE(5,1)", "V$=BASE(5)")]
    + [("order", 0, x) for x in ('BASE(20)="A"', "BASE(20)=", "BASE(20)=1/0", "BASE(99999)=1/0", "BASE(20)", "BASE(-1)=70000")],
}
OUTPUTS = ["err", "value", "type", "state"]


def show(case):
    """a case as the pages list it"""
    return f"SCREEN {case[1]}: {case[2]}" if case[1] else case[2]


def program(word, part):
    """the BASIC program of one part of a word's cases; USR keeps the type of its argument, USR1 puts the table of addresses back"""
    base = word == "BASE"
    out = ["10 CLEAR 300,&HCFFF:DEFINTI-K,M,S:SCREEN0:WIDTH37:KEYOFF:ON ERROR GOTO 90:DIM S(39)",
           '20 FOR I=0TO18:READ A:POKE&HD000+I,A:NEXT:DEFUSR=&HD000:DEFUSR1=&HD007:A$="A":A%=-3:B%=8:B!=6.9:D%=2048:FOR I=0TO39:S(I)=PEEK(&HF3B3+I):POKE&HD100+I,S(I):NEXT',
           "30 DATA 58,99,246,50,48,208,201,33,0,209,17,179,243,1,40,0,237,176,201", "40 VDP(1)=VDP(1)AND223:GOTO 100",
           "60 E=0:V=-1:POKE&HD030,0:TIME=1234:" + ("J=USR1(0):SCREENM:" if base else "") + "RETURN",
           "70 LPRINTI;E;V;PEEK(&HD030);" + ("PEEK(&HF3E1);PEEK(&HF3E2);PEEK(&HF3E3);PEEK(&HF3E4);PEEK(&HF3E5);:FORK=0TO19:J=S(2*K)+256*S(2*K+1):A=PEEK(&HF3B3+2*K)+256*PEEK(&HF3B4+2*K):"
                                             "IFA<>J THENLPRINTK;A;" if base else "PEEK(&HFC9E)+256*PEEK(&HFC9F)"),
           "75 " + ("NEXT:LPRINT:" if base else "") + "I=I+1:RETURN",
           "80 VDP(1)=VDP(1)OR32:FORK=1TO3000:NEXT:VDP(1)=VDP(1)AND223:RETURN", "90 E=ERR:RESUME NEXT", "95 DATA 5"]
    n = 100
    for i, (_, m, s) in enumerate(part):
        out += [f"{n} {'I=0:' if not i else ''}M={m}:GOSUB60", f"{n + 1} {s}", f"{n + 2} GOSUB70"]
        n += 5
    return out + [f'{n} J=USR1(0):SCREEN0:VDP(1)=VDP(1)OR32:LPRINT"END":CLS:END']


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110)
    rows = [[int(float(x)) if float(x) == int(float(x)) else float(x) for x in r.split()] for r in a.printer if r.strip() and r.strip() != "END"]
    if a.error or len(rows) != len(part) or [r[0] for r in rows] != list(range(len(rows))):
        raise SystemExit(f"kclock: {who} {word}: {len(rows)} of {len(part)} cases; {a.error} {a.screen[-6:]} {a.printer[-3:]}")
    return [{"err": r[1], "value": r[2], "type": r[3], "state": r[4:]} for r in rows]


def everything(whos):
    jobs = [(w, k, CASES[k][i:i + 60]) for w in whos for k in CASES for i in range(0, len(CASES[k]), 60)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, __file__)
    return live


def load(run=RUN):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"KCL {k} {i}", kw=k, law=law, mode=m, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, m, s) in enumerate(ss)] for who in ("ref", "zb")}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, m, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} SCREEN {m} {s:32s} {a['err']:3d} {a['value']} {a['type']} {a['state']}" + ("" if a == b else f"   << zerobas {b}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
