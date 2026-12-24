#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where the left operand of a binary operator waits while the right one is worked out, and which cells take the two operands:
at each of the evaluator's published hooks the stack from SP up to the statement's, and in between the bytes written to
$F662-$F666, $F7F0-$F7F5 and ARG.

CLEAN-ROOM: black box. BASIC lines are typed; read are SP, published work-area cells, the values on the stack at the published
hooks H.FRMQ, H.FRME, H.NTPL, H.EVAL, H.FING and H.FRQI, and the values written to those cells. No ROM byte is read.

usage: operands_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, sys, tempfile
import runcells_probe as R
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250"]
SUMS = ["A%+A%", "B!+A%", "C#+A%", "A%*B!", "B!*C#", "C#-B!", "A%+B!*C#", "A%<C#", "B!=C#", "A% AND B!", "A%\\B!", "A% MOD B!", "C#/A%", "B!^A%", "S$+S$", "S$<S$",
        "VAL(\"1.5\")", "VAL(\"7\")+A%", "B!+VAL(\"1.5#\")"]
GROUPS = {s: ["NEW", "A%=300:B!=1.5:C#=2.25:S$=\"x\"", f"POKE &HF7F5,170:POKE &HC000,160:{'Z$' if s == 'S$+S$' else 'Z'}={s}:POKE &HC000,161"] for s in SUMS}


def run(job):
    m, g = job; fd, f = tempfile.mkstemp(); os.close(fd); R.GROUPS[g] = GROUPS[g]
    r = R.run(job, pre=f'''set ::wf [open {{{f}}} w]; set ::on 0; proc w2 {{a}} {{ expr {{[peek $a]+256*[peek [expr {{$a+1}}]]}} }}
proc show {{t}} {{ set s ""; for {{set a [reg sp]}} {{$a<[w2 0xF6B1]-2 && $a<[reg sp]+60}} {{incr a 2}} {{ append s [format " %04X" [w2 $a]] }}
 puts $::wf "$t VALTYP [peek 0xF663] F7F5 [format %02X [peek 0xF7F5]] stack$s"; flush $::wf }}
debug set_watchpoint write_mem 0xC000 {{[reg sp]>0x8000}} {{ if {{$::wp_last_value==160}} {{set ::on 1}}; if {{$::wp_last_value==161}} {{show end; set ::on 0}} }}
foreach {{h n}} {{0xFF61 FRMQ 0xFF66 FRME 0xFF6B NTPL 0xFF70 EVAL 0xFF7A FING 0xFFA7 FRQI}} {{debug set_bp $h {{$::on}} [list show $n]}}
foreach {{a b n}} {{0xF662 0xF666 F662 0xF7F0 0xF7F5 F7F0 0xF847 0xF84E ARG}} {{debug set_watchpoint write_mem [list $a $b] {{$::on}} [list wr $n]}}
proc wr {{n}} {{ puts $::wf "  write [format %04X $::wp_last_address] [format %02X $::wp_last_value]" }}''')
    L, W = [], []
    for l in open(f):
        a = l.split()
        if a[0] == "write": W.append(a[1] + "=" + a[2]); continue
        if W: L.append("writes " + " ".join(W)); W = []
        L.append(l.strip())
    os.remove(f); return L + [x for x in r if x.startswith("INCOMPLETE")]


def main():
    ms = sys.argv[1:] or REFS; jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(5) as p: got = dict(zip(jobs, p.map(run, jobs)))
    print("# command: python3 evidence/operands_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    print("# A%=300 (012C), B!=1.5 (41 15 00 00), C#=2.25 (41 22 50 ..); words from SP up to the statement's own SP")
    for g in GROUPS:
        print(f"\n=== {g}")
        if all(got[m, g] == got[ms[0], g] for m in ms): print(f"  ({', '.join(ms)} alike)"); print("\n".join("  " + l for l in got[ms[0], g])); continue
        for m in ms: print(f" {m}\n" + "\n".join("  " + l for l in got[m, g]))


if __name__ == "__main__": main()
