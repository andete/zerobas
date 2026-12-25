#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PUT SPRITE, VDP(n)=, BASE(n)= and SCREEN's sprite size: the error, and what the statement leaves: the copies of the VDP's registers in RAM,
the table of addresses, sprite 3's bytes in video memory and two more.

CLEAN-ROOM: black box: a typed BASIC program and its printed answers.

usage: spritereg_probe.py [MACHINE ...] | --check MACHINE ...     (--check: against the .out file, MSX1 to the VG-8020, MSX2 to the NMS 8250)
"""
import multiprocessing
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import omsx_repl                                         # noqa: E402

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
PER = 10
Q = [m for m in sys.argv[1:] if not m.startswith("-")]


def run(machine, part):
    mine = CASES[part * PER:(part + 1) * PER]
    n = len(mine)
    at = lambda line: 10 * (line + 1)                    # the numbers a stored program gets
    sub, err = 3 + 3 * n, 6 + 3 * n
    L = ["SCREEN0:COLOR15,4,4:SCREEN1", f"CLEAR 999:DIMO$(20),B(40):FORI=0TO39:B(I)=PEEK(&HF3B3+I):NEXT:ONERRORGOTO{at(err)}"]
    for i, (m, s) in enumerate(mine):
        L += [f"N={i + 1}:E=0:SCREEN{m},0:COLOR15,4,4", s, f"GOSUB{at(sub)}"]
    L += [f"SCREEN0:WIDTH37:FORI=1TO{n}:PRINT\"R\";I;O$(I);\";\":NEXT:END",
          'O$(N)=STR$(E)+"/":FORI=0TO7:O$(N)=O$(N)+HEX$(PEEK(&HF3DF+I))+",":NEXT:S=0:FORI=0TO39:S=S*3+PEEK(&HF3B3+I):S=S-INT(S/9973)*9973:NEXT:O$(N)=O$(N)+STR$(S)+"/"',
          "FORI=&H1B0CTO&H1B10:O$(N)=O$(N)+HEX$(VPEEK(I))+\",\":NEXT:O$(N)=O$(N)+HEX$(VPEEK(&H3808))+HEX$(VPEEK(&H1B00))",
          "FORI=0TO39:POKE&HF3B3+I,B(I):NEXT:RETURN",
          f"E=ERR:RESUME{at(err + 1)}", "ONNGOTO" + ",".join(str(at(4 + 3 * i)) for i in range(n))]
    grid = omsx_repl.run_cases(machine, [("stored", L)], batch=False, step=60.0)[0]
    got = dict((int(a), re.sub(r"\s+", "", b)) for a, b in re.findall(r"R\s*(\d+)\s+([^;]*);", grid))
    return [got.get(i + 1, "no answer") for i in range(n)]


def all_of(machines):
    jobs = [(m, p) for m in machines for p in range((len(CASES) + PER - 1) // PER)]
    with multiprocessing.get_context("fork").Pool(4) as pool:
        R = pool.starmap(run, jobs, chunksize=1)
    return {m: [x for (n, _), r in zip(jobs, R) if n == m for x in r] for m in machines}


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
