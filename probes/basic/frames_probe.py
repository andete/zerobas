#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published cell marks the newest FOR or GOSUB frame, and what a search finds from there: SAVSTK, SP and the stack up to
STKTOP, at points a program marks with POKE &HC000,n.

CLEAN-ROOM: black box. BASIC lines are typed; read are the registers SP, the published cells SAVSTK and STKTOP, and the stack
between them, when the program writes the marker cell. No ROM byte is read.

usage: frames_probe.py [MACHINE ...]
       frames_probe.py --check [MACHINE]     (frames-acceptance: ours against the references' answers in frames_probe.out)
"""
import concurrent.futures as cf, os, re, sys, tempfile
import runcells_probe as R
import probe_tmp  # noqa: F401 -- temporary files go to the shared folder
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250"]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "frames_probe.out")


def M(n): return f"POKE &HC000,{n}"


GROUPS = {
    "typed lines": ["NEW", M(160) + ":FOR I=1 TO 2:" + M(161), M(162), "NEXT", M(163), "NEW", M(164), "FOR I=1 TO 2", "CLEAR:" + M(165)],
    "FOR and GOSUB": ["NEW", "10 " + M(163) + ":GOSUB 100:" + M(164), "20 FOR I=1 TO 1:" + M(165) + ":NEXT:" + M(166), "30 FOR J%=1 TO 2:GOSUB 200:NEXT:" + M(167),
                      "40 END", "100 " + M(168) + ":FOR K#=5 TO 1 STEP -1:" + M(169) + ":RETURN", "200 " + M(170) + ":FOR L=1 TO 2:FOR M=1 TO 2 STEP 0:" + M(171) + ":RETURN", "RUN"],
    "an outer NEXT, the same variable again": ["NEW", "10 FOR I=1 TO 1:FOR J=1 TO 9:NEXT I:" + M(160), "20 FOR I=1 TO 1:FOR J=1 TO 1:NEXT J,I:" + M(161),
                                               "30 FOR I=1 TO 9:FOR J=1 TO 9:FOR I=1 TO 9:" + M(162), "RUN"],
    "an error": ["NEW", "10 ON ERROR GOTO 100:GOSUB 50", "20 " + M(172) + ":END", "50 FOR I=1 TO 2:ERROR 5:" + M(173) + ":NEXT:RETURN", "100 " + M(174) + ":RESUME NEXT", "RUN"],
    "RETURN without GOSUB, NEXT without FOR": ["NEW", "10 ON ERROR GOTO 100:FOR I=1 TO 2:RETURN", "20 " + M(172) + ":GOSUB 30", "30 FOR I=1 TO 2:NEXT Z", "40 " + M(173) + ":END",
                                               "100 " + M(174) + ":IF ERL=10 THEN RESUME 20 ELSE RESUME 40", "RUN"],
    "a trap": ["NEW", "10 ON INTERVAL=9 GOSUB 100:INTERVAL ON:FOR I=1 TO 2", "20 IF A=0 THEN 20 ELSE " + M(175) + ":END", "100 " + M(176) + ":A=1:INTERVAL OFF:GOSUB 200:RETURN",
               "200 " + M(177) + ":RETURN", "RUN"],
    "CLEAR, DEF FN": ["NEW", "10 DEF FNA(X)=X+PEEK(X)", "20 GOSUB 30", "30 A=FNA(1):" + M(179) + ":CLEAR 300:" + M(180), "RUN"],
}


def decode(b):
    """The frames from SAVSTK up to STKTOP, newest first."""
    r = []; w = lambda i: b[i] | b[i + 1] << 8
    while len(b) > 2:
        if b[0] == 0x82 and len(b) >= 25: r.append(f"FOR(variable {w(1):04X} line {w(21)} text {w(23):04X})"); b = b[25:]
        elif b[0] == 0x8D and len(b) >= 7: r.append(f"GOSUB(trap {w(1):04X} line {w(3)} text {w(5):04X})"); b = b[7:]
        else: return " ".join(r + ["?? " + b.hex()])
    return " ".join(r + [b.hex()])


def run(job):
    m, g = job; fd, f = tempfile.mkstemp(); os.close(fd); R.GROUPS[g] = GROUPS[g]
    r = R.run(job, pre=f'''set ::wf [open {{{f}}} w]; proc w2 {{a}} {{ expr {{[peek $a]+256*[peek [expr {{$a+1}}]]}} }}
debug set_watchpoint write_mem 0xC000 {{[reg sp]>0x8000 && $::wp_last_value>=160 && $::wp_last_value<=180}} {{ set top [w2 0xF674]; set sv [w2 0xF6B1]; set s ""
 for {{set a $sv}} {{$a<$top && $a<$sv+200}} {{incr a}} {{ append s [format %02X [peek $a]] }}
 puts $::wf "$::wp_last_value [expr {{$sv-[reg sp]}}] $s"; flush $::wf }}''')
    L = []
    for l in open(f):
        v, d, *s = l.split(); L.append(f"{v}: SP = SAVSTK-{d}, SAVSTK: {decode(bytes.fromhex(s[0]) if s else b'')}")
    os.remove(f); return L + [x for x in r if x.startswith("INCOMPLETE")]


def main():
    chk = sys.argv[1:2] == ["--check"]; ms = sys.argv[2 if chk else 1:] or (["zerobas_MSX1_EU_DISK"] if chk else REFS)
    jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(6) as p: got = dict(zip(jobs, p.map(run, jobs)))
    if chk:
        bad = n = 0
        for sec in open(OUT).read().split("\n=== ")[1:]:
            g, *L = sec.split("\n"); want = [l[2:] for l in L if re.match(r"  \d+: ", l)]
            for m in ms:
                n += len(want); have = got[m, g] + [""] * len(want)
                for a, b in zip(want, have):
                    if a != b: bad += 1; print(f"FAIL {m} {g}\n  want {a}\n  got  {b}")
                if len(got[m, g]) != len(want): bad += 1; print(f"FAIL {m} {g}: {len(got[m, g])} marks, not {len(want)}: {got[m, g][-1:]}")
        print(f"RESULT: {n} marks, {bad} differ"); raise SystemExit(bool(bad or not n))
    print("# command: python3 probes/basic/frames_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    print("# at each mark: SP, then the frames from SAVSTK up to STKTOP, newest first; the last word is what ends a search")
    for g in GROUPS:
        print(f"\n=== {g}")
        if all(got[m, g] == got[ms[0], g] for m in ms): print(f"  ({', '.join(ms)} alike)"); print("\n".join("  " + l for l in got[ms[0], g]))
        else:
            for m in ms: print(f" {m}\n" + "\n".join("  " + l for l in got[m, g]))


if __name__ == "__main__": main()
