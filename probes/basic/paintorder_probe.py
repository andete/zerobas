#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""In which order PAINT visits the rows of a picture, and what it keeps in the published paint cells.

CLEAN-ROOM: black box: breakpoints on the published main-ROM entries SCANR ($012C), SCANL ($012F), TUPC ($0105) and TDOWNC ($010B) only; at each
the registers BC, DE and SP and the published cells CLOC, CMASK and $F949-$F955 (LOHMSK, LOHDIR, LOHADR, LOHCNT, SKPCNT, MOVCNT, PDIREC,
LFPROG, RTPROG) are noted. No ROM byte is read.

usage: paintorder_probe.py [--check MACHINE] [MACHINE ...]
"""
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

KEEP = 400                                               # calls of one picture in the .out file
B = "LINE(8,9)-(40,20),5,B"
T = [(2, B, "PAINT(20,14),5"), (2, B + ":LINE(20,9)-(20,15),5", "PAINT(12,12),5"), (2, B + ":LINE(20,14)-(20,20),5", "PAINT(12,18),5"), (2, B + ":LINE(14,12)-(30,17),5,B", "PAINT(10,14),5"),
     (2, B + ":LINE(14,12)-(30,17),5,BF", "PAINT(10,11),5"), (2, B + ":PSET(20,14),5", "PAINT(20,13),5"), (2, B + ":PSET(20,14),5", "PAINT(20,15),5"), (2, B + ":LINE(8,9)-(40,20),5", "PAINT(12,18),5"),
     (2, "LINE(230,9)-(254,20),5,B", "PAINT(240,14),5"), (2, "LINE(230,9)-(255,20),5,B:LINE(255,12)-(255,15),4", "PAINT(240,14),5"), (2, "LINE(254,4)-(254,9),5:LINE(240,0)-(240,20),5:LINE(240,20)-(255,20),5", "PAINT(245,14),5"),
     (2, "LINE(254,4)-(254,9),5:LINE(240,0)-(240,20),5:LINE(240,20)-(255,20),5", "PAINT(255,6),5"), (2, "LINE(1,4)-(1,9),5:LINE(12,0)-(12,20),5:LINE(12,20)-(0,20),5", "PAINT(5,14),5"),
     (2, "LINE(230,180)-(255,180),5:LINE(230,180)-(230,191),5", "PAINT(240,188),5"), (2, "LINE(0,6)-(30,6),5:LINE(30,6)-(30,0),5", "PAINT(4,2),5"), (2, B, "PAINT(8,9),5"),
     (2, B + ":PAINT(20,14),7:LINE(8,9)-(40,20),5,B:LINE(9,13)-(39,14),5,BF", "PAINT(20,18),5"), (3, "LINE(8,9)-(140,80),5,B", "PAINT(20,24),7,5"), (3, "LINE(8,9)-(140,80),5,B:LINE(60,9)-(60,50),5", "PAINT(20,24),5"),
     (3, "LINE(8,9)-(140,80),5,B:LINE(60,40)-(100,60),5,B", "PAINT(80,24),7,5"), (3, "LINE(8,9)-(140,80),5,B:LINE(12,40)-(136,44),7,BF", "PAINT(80,24),7,5"), (3, "LINE(200,9)-(200,80),5:LINE(200,80)-(255,80),5:LINE(252,30)-(252,50),5", "PAINT(210,70),5"),
     (2, "PSET(186,70),9:CIRCLE(248,20),46,3", "PAINT(162,48),3"), (2, "LINE(188,49)-(195,106),8:CIRCLE(240,27),19,1:LINE(111,72)-(254,141),9,B:LINE(82,33)-(151,135),1,B", "PAINT(154,77),9,9"),
     (2, "CIRCLE(60,60),12,5", "PAINT(60,60),5"), (2, "CIRCLE(60,60),12,5", "PAINT(60,50),5"), (2, "LINE(30,10)-(50,30),5:LINE-(10,30),5:LINE-(30,10),5", "PAINT(30,12),5"), (2, "LINE(30,10)-(50,30),5:LINE-(10,30),5:LINE-(30,10),5", "PAINT(30,28),5"),
     (2, B + ":LINE(20,9)-(20,13),5:LINE(28,9)-(28,13),5", "PAINT(24,10),5"), (2, B + ":LINE(20,16)-(20,20),5:LINE(28,16)-(28,20),5", "PAINT(24,18),5"), (2, B + ":LINE(20,9)-(20,13),5:LINE(28,9)-(28,13),5:PSET(24,15),5", "PAINT(24,10),5"),
     (2, B + ":LINE(9,13)-(9,20),5:LINE(39,13)-(39,20),5", "PAINT(24,18),5"), (2, B + ":LINE(10,9)-(10,13),5", "PAINT(9,11),5"), (2, B + ":LINE(9,14)-(20,14),5:LINE(22,14)-(39,14),5", "PAINT(24,18),5"),
     (2, "LINE(0,0)-(255,191),5", "PAINT(5,100),5"), (2, "LINE(0,150)-(255,170),5:LINE(0,170)-(255,150),5", "PAINT(5,180),5"), (3, "CIRCLE(128,96),60,5", "PAINT(128,96),7,5"), (3, "CIRCLE(128,96),60,5", "PAINT(10,10),7,5"),
     (3, "LINE(8,9)-(140,80),5,B:LINE(12,40)-(80,44),7,BF", "PAINT(80,24),7,5"), (3, "LINE(8,9)-(140,80),5,B:LINE(12,12)-(136,16),7,BF", "PAINT(80,14),7,5"), (3, "LINE(8,9)-(140,80),5,B:LINE(80,12)-(136,16),7,BF", "PAINT(84,14),7,5"),
     (3, "LINE(8,9)-(140,80),5,B:PAINT(20,24),7,5:LINE(60,40)-(80,60),3,BF", "PAINT(64,44),7,5"), (3, "LINE(8,9)-(140,80),5,B:PAINT(20,24),7,5:LINE(60,40)-(80,60),3,BF", "PAINT(20,44),7,5"), (3, "", "PAINT(80,24),4,5")]


def run(machine, part, parts):
    log = probe_tmp.tmp(f"paintorder-{machine}-{part}.log")
    open(log, "w").close()
    pro = (f'set ::po [open "{log}" a]; fconfigure $::po -buffering line; set ::case -1; set ::left 0; set ::sp 0\n'
           'proc at {what} { if {$::case<0 || $::left<=0} return; incr ::left -1; if {$::sp==0} { set ::sp [reg SP] }; binary scan [debug read_block memory 0xF949 13] H* h\n'
           ' set c [debug read memory 0xF92A]; incr c [expr {256*[debug read memory 0xF92B]}]\n'
           ' puts $::po [format "%d %s cloc=%04x mask=%02x bc=%04x de=%04x depth=%d %s" $::case $what $c [debug read memory 0xF92C] [reg BC] [reg DE] [expr {$::sp-[reg SP]}] $h] }\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value==1 || $::wp_last_value==2} { if {$::wp_last_value==1} { set ::case [debug read memory 0xE002]; set ::left 900; set ::sp 0 } else { set c $::case; set ::case -1; puts $::po "$c end" } }\n')
    for a, n in ((0x12C, "SCANR"), (0x12F, "SCANL"), (0x105, "TUPC"), (0x10B, "TDOWNC")):
        pro += 'debug set_bp 0x%04X {[pc_in_slot 0]} { at %s }\n' % (a, n)
    mine = [i for i in range(len(T)) if i % parts == part]
    progs = [("stored", ["CLEAR200,&HDFFF:COLOR15,4,4", f"SCREEN{T[i][0]}:{T[i][1]}", f"POKE&HE002,{i}:POKE&HE000,1", T[i][2], 'POKE&HE000,2:SCREEN0:PRINT"T=1"']) for i in mine]
    omsx_repl.run_cases(machine, progs, batch=False, step=40.0, prologue=(pro,), sentinel=(0xE000, 2), sentinel_capture=True)
    got = {}
    for x in open(log):
        i, _, r = x.rstrip("\n").partition(" ")
        got.setdefault(int(i), []).append(r)
    return got


def answers(ms):
    jobs = [(m, k, 2) for m in ms for k in range(2)]
    R = {m: {} for m in ms}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for (m, _, _), got in zip(jobs, pool.starmap(run, jobs, chunksize=1)):
            R[m].update(got)
    return R


def key(x):
    """The call, the cursor, DE (SCANL does not take it), the way, and at SCANR the depth (the stretches that wait): what makes the order. Not B and C, nor
    the cells' leftovers, nor the depth at the other calls, which is about our own subroutines."""
    f = x.split()
    return (f[0], f[1], f[2], f[4] if f[0] != "SCANL" else "", f[5] if f[0] == "SCANR" else "", f[6][20:22]) if len(f) == 7 else x


def recorded():
    """The VG-8020's answers in the .out file."""
    R, cur = {}, None
    for x in open(os.path.join(HERE, "..", "..", "evidence", "paintorder_probe.out")):
        if x.startswith("SCREEN"):
            cur = R.setdefault(len(R), [])
        elif x.startswith("      "):
            cur.append(x.strip())
    return R


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        bad, ref = 0, recorded()
        got = answers(sys.argv[2:])
        for m in sys.argv[2:]:
            for i, (s, pre, op) in enumerate(T):
                a, b = [key(x) for x in ref[i]], [key(x) for x in got[m].get(i, ["no answer"])[:KEEP]]
                if a != b:
                    k = next((k for k, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
                    bad += 1
                    print(f"DIFF {m} SCREEN {s}: {pre}: {op}: call {k}\n     VG-8020 {a[k:k + 2]}\n     ours    {b[k:k + 2]}")
        print(f"RESULT: {len(T) * len(sys.argv[2:])} pictures, {bad} differ")
        sys.exit(bad != 0)
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    R = answers(ms)
    print("# command: python3 probes/basic/paintorder_probe.py")
    for i, (s, pre, op) in enumerate(T):
        for k, m in enumerate(ms):
            g = R[m].get(i, ["no answer"])
            if k and g == R[ms[0]].get(i):
                print(f"   {m}: the same")
                continue
            print(f"SCREEN {s}: {pre}: {op}\n   {m}:")
            print("\n".join("      " + x for x in g[:KEEP]))
