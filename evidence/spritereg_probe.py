#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PUT SPRITE, VDP(n)=, BASE(n)= and SCREEN's sprite size: the error, and what the statement leaves: the copies of the VDP's registers in RAM,
the table of addresses, sprite 3's bytes in video memory and two more.

CLEAN-ROOM: black box: typed BASIC lines, and the published work area and video memory after them.

usage: spritereg_probe.py [MACHINE ...] | --check MACHINE ...     (--check: against the .out file, MSX1 to the VG-8020, MSX2 to the NMS 8250)
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import omsx_preflight                                    # noqa: E402
import probe_tmp                                         # noqa: E402

VDP = ['VDP(8)="A"', "VDP(8)=", 'VDP(300)="A"', "VDP(-1)=1", "VDP(1)=256", "VDP(1)=-1", "VDP(1)=70000", "VDP(40000)=1", 'VDP("A")=1', 'VDP(1)="A"', "VDP(1)=", "VDP(1) 5", "VDP 1=5", "VDP()=5",
       "VDP(7)=4X", "VDP(7)=4", "VDP(1)=&HE2", "VDP(0)=0", "VDP(7)=4.7", "VDP (7) = 5", "VDP(1)=&HE3:PUT SPRITE 3,(9,9),7,5"]
BASE = ['BASE(20)="A"', "BASE(20)=", "BASE(20)=1", "BASE(5)=1", 'BASE(5)="A"', "BASE(5)=", "BASE(5)=&H4000", "BASE(5)=&HC000", "BASE(5)=70000", "BASE(-1)=0", "BASE(300)=0", "BASE(40000)=0",
        "BASE(5)=6144X", "BASE(1)=0", "BASE(1)=&H400"]
BASE += [f"BASE({n})={v}" for n, t in ((0, (0, 0x400, 0x3C00, 0x200)), (2, (0x800, 0x3800, 0x400)), (3, (0x80, 0x40)), (4, (0x800, 0x400)), (5, (0x1800, 0x400)), (6, (0x2040, 0x2020)), (7, (0x800, 0x400)),
                                     (8, (0x1B80, 0x1B40)), (9, (0x3800, 0x400)), (10, (0x1C00, 0x200)), (11, (0x2000, 0, 0x1000)), (12, (0, 0x2000, 0x800)), (13, (0x1B80, 0x1B40)), (14, (0x3800, 0x400)),
                                     (15, (0x800, 0x200)), (16, (0, 0x80, 0x40)), (17, (0, 0x800, 0x400)), (18, (0x1B80, 0x40)), (19, (0x3800, 0x400))) for v in t]
P = "PUT SPRITE "
SPR = [P + '32,"A"', P + "32", P + "3", P + "3,", P + "3,,", P + "3,,,", P + '3,,"A"', P + '3,,16,"A"', P + "3,,7,", P + "300,(1,1)", P + "40000,(1,1)", P + "3,(1,1),7,5,6", P + "3,,7,300", P + "3,,7,-1", P + "3,,300",
       P + "3,,-1", P + "3,(1,1) 7", P + "3 (1,1)", P + "3,5", "PUT SPRITE", P + ",(1,1)", P + "3,(70000,1)", P + "3,,,5,5", P + "3,(1,1),7,5X", P + "3,(-1,-1),0,0", P + "3,(-32,0),1,1", P + "3,(-33,0),1,1",
       P + "3,(255,255),15,255", P + "3,(256,256),15,63", P + "3,(1,1),7,64", P + "3,STEP(5,5),7,5", P + "3,@(5,5),7,5", P + "3,(5,5)", P + "3,(-5,5):" + P + "3,(5,5)", P + "3,(-5,5):" + P + "3,,9",
       P + "31,(5,5),1,1", P + "2.9,(5.9,5.9),2.9,2.9", "PUTSPRITE3,(5,5),1,1", 'PUT SPRITE"A",(5,5)']
SIZE = ["SCREEN ,0", "SCREEN ,1", "SCREEN ,2", "SCREEN ,3", "SCREEN ,4", "SCREEN ,2:SCREEN 1", "SCREEN ,2:SCREEN 2", "SCREEN 1,3", "SCREEN 2,2", "SCREEN 3,1", "SCREEN 0,2", P + "3,(9,9),7,5:SCREEN ,2",
        P + "3,(9,9),7,5:SCREEN 1", P + "3,(9,9),7,5:SCREEN 2,2", "SCREEN ,2:" + P + "3,(9,9),7,5", "SCREEN 2,2:" + P + "3,(9,9),7,64", 'SPRITE$(1)="abc":SCREEN ,2', 'SPRITE$(1)="abc":SCREEN 1', "SCREEN ,2,1", "SCREEN 1,2,300"]
CASES = [(m, s) for m in (1, 2, 3, 0) for s in (SPR if m != 3 else SPR[24:30])] + [(m, s) for m in (1, 0) for s in VDP] + [(m, s) for m in (0, 1, 2, 3) for s in (BASE if m == 1 else BASE[15:])] \
    + [(m, s) for m in (1, 2, 0) for s in SIZE]
PARTS = 3                                                # runs of a machine side by side
Q = [m for m in sys.argv[1:] if not m.startswith("-")]
# A line goes in through the keyboard buffer. OUT 46 marks the statement's start and end; an error is caught at H.ERRO, before the
# screen goes back to text. The table of addresses is put back before
# each line, sprite 3's x, which SCREEN leaves alone, is $A5, and STEP starts at (0,0).
TCL = """set renderer none; set sound_driver null; set throttle off; after realtime 200 exit
set L {@LINES@}; set o [open {@OUT@} w]; set i -1; set on 0; set buf {}; set base {}
proc h {a k} { set r ""; for {set j 0} {$j<$k} {incr j} { append r "[format %X [peek [expr {$a+$j}]]]," }; return $r }
proc v {a} { format %X [debug read VRAM $a] }
proc snap {e} { set ::on 0; set s 0; for {set j 0} {$j<40} {incr j} { set s [expr {($s*3+[peek [expr {0xF3B3+$j}]])%9973}] }
  set r ""; for {set a 0x1B0C} {$a<=0x1B10} {incr a} { append r "[v $a]," }
  puts $::o "$::i $e/[h 0xF3DF 8]$s/$r[v 0x3808][v 0x1B00]"; after time 0.6 "next $::i" }
proc feed {} {
  if {[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]} {
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] { poke $p $c; incr p; if {$p>=0xFC18} {set p 0xFBF0} }
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {$p&255}]; poke 0xF3F9 [expr {$p>>8}]
  }
  after time 0.03 feed }
proc next {was} { if {$was!=$::i} return
  incr ::i; if {$::i>=[llength $::L]} { close $::o; exit }
  if {$::i==0} { for {set j 0} {$j<40} {incr j} { lappend ::base [peek [expr {0xF3B3+$j}]] } }
  set j 0; foreach b $::base { poke [expr {0xF3B3+$j}] $b; incr j }
  debug write VRAM 0x1B0D 0xA5; foreach a {0xFCB7 0xFCB8 0xFCB9 0xFCBA} { poke $a 0 }
  foreach {a b} [split [lindex $::L $::i]0D {}] { lappend ::buf [expr 0x$a$b] }; after time 8 "next $::i" }
debug set_watchpoint write_io 46 {} { if {$::wp_last_value==1} {set ::on 1} elseif {$::on} {snap 0} }
debug set_bp 0xFFB1 {$::on} {snap [expr {[reg de]&255}]}
after time @BOOT@ { feed; next -1 }
"""


def run(machine, part):
    idx = range(part, len(CASES), PARTS)
    out, tcl = probe_tmp.tmp(f"spritereg-{machine}-{part}.txt"), probe_tmp.tmp(f"spritereg-{machine}-{part}.tcl")
    if os.path.exists(out):
        os.remove(out)
    lines = " ".join(f"SCREEN0:SCREEN{m},0:COLOR15,4,4:OUT46,1:{s}:OUT46,0:SCREEN0".encode().hex() for m, s in (CASES[i] for i in idx))
    with open(tcl, "w") as f:
        f.write(TCL.replace("@LINES@", lines).replace("@OUT@", out).replace("@BOOT@", "8" if machine.startswith("zerobas") else "14"))
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", tcl]), capture_output=True, timeout=240)
    got = dict(x.rstrip("\n").split(" ", 1) for x in open(out)) if os.path.exists(out) else {}
    return {i: got.get(str(k), "no answer") for k, i in enumerate(idx)}


def all_of(machines):
    jobs = [(m, p) for m in machines for p in range(PARTS)]
    with ThreadPoolExecutor(4) as pool:
        R = list(pool.map(lambda j: run(*j), jobs))
    A = {m: {} for m in machines}
    for (m, _), r in zip(jobs, R):
        A[m].update(r)
    return {m: [A[m][i] for i in range(len(CASES))] for m in machines}


if __name__ == "__main__":
    out = os.path.join(HERE, "spritereg_probe.out")
    if "--check" in sys.argv:
        ref, cur = {}, None
        for x in open(out):
            if x.startswith("SCREEN "):
                cur = x.strip()
            elif x.startswith("   Philips"):
                ref[x.split()[0], cur] = x.split(None, 1)[1].strip()
        bad = 0
        for m, r in all_of(Q).items():
            R = "Philips_NMS_8250" if "MSX2" in m else "Philips_VG_8020"
            for (k, s), got in zip(CASES, r):
                want = ref[R, f"SCREEN {k}: {s}"]
                if got != want:
                    bad += 1
                    print(f"DIFF {m} SCREEN {k}: {s}\n   reference {want}\n   ours      {got}")
        print(f"RESULT: {len(CASES)} cases each on {' '.join(Q)}, {bad} differ from the reference")
        sys.exit(bool(bad))
    Q = Q or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 evidence/spritereg_probe.py")
    print("# the error; the registers' copies in RAM; a checksum of the table of addresses; $1B0C-$1B10, $3808 and $1B00 of video memory")
    A = all_of(Q)
    for i, (k, s) in enumerate(CASES):
        print(f"\nSCREEN {k}: {s}")
        for m in Q:
            print(f"   {m:17} {A[m][i]}")
