#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What PLAY and DRAW leave in the published macro and voice cells: after a statement, and while a PLAY waits for room.

CLEAN-ROOM: black box: work-area values only: MCLTAB, MCLFLG, PRSCNT, SAVSP, VOICEN, SAVVOL, MCLLEN, MCLPTR, QUEUEN, MUSICF, PLYCNT and the
three voice blocks. Each case starts after BEEP, which puts the blocks' defaults back.

usage: vcbstate_probe.py [MACHINE ...]
"""
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

V = ["", "C", "O5", "L8", "T60", "V9", "V0", "S1", "S1V9", "M900", "M900C", "S8M900", "S8M900C", "M255", "M255C", "M900V9", "M900M255", "M900M255C", "V9M900S3", "S8M900CD", "S3CV2", "C8", "C8.", "C#", "R8", "N30", "N0", "L8C4", "O=A;C", "XP$;", "XP$;D", "O9", "CQ"]
T = [(f'PLAY"{t}"', 0) for t in V] + [('PLAY"O5","L8"', 0), ('PLAY"","V3","T60C"', 0), ('PLAY"","","O9"', 0), ('SCREEN2:DRAW"R9"', 0), ('SCREEN2:DRAW"XR$;D3"', 0)]
LONG = "+".join(['L$'] * 2)
# a string that does not fit: the second number is after how many seconds the cells are read while PLAY waits
T += [('PLAYL$', 1), ('PLAY"L64"+L$', 1), ('PLAY"XL$;D"', 1), ('PLAY"XM$;E"', 1), ('PLAY"","XM$;E"', 1), ('PLAY"C","XM$;E",L$', 1), ('PLAY"S8M900"+L$', 1), ('PLAY"V9"+L$+"V3"', 1), ('PLAY"C2","XK$;"', 1), ('PLAY"L64"+R$+R$+R$', 1), ('PLAY"T32L1"+STRING$(99,"C")', 1), ('PLAY"T32L1"+STRING$(99,"C"),STRING$(99,"C")', 1), ('PLAY"T32"+Q$', 1), ('PLAY"T32L1"+STRING$(23,"C")', 1), ('PLAY"T32L1"+STRING$(24,"C")', 1), ('PLAY"T32L1"+STRING$(25,"C")', 1), ('PLAY"T32L1"+STRING$(24,"C")+" "', 1), ('PLAY"T32L1"+STRING$(24,"C")+"O5"', 1), ('PLAY"T32L1"+STRING$(24,"C")+"XB$;"', 1), ('PLAY"T32L1"+STRING$(24,"C")+"Q"', 1), ('PLAY"T32L1CCCC":FORI=1TO200:PLAY"":NEXT', 1), ('PLAY"T32L1CCCC":FORI=1TO200:PLAY"","O5":NEXT', 1), ('PLAY"T32L1M9"+STRING$(99,"C")', 1), ('PLAY"T32L1M9CM8"+STRING$(99,"C")', 1), ('PLAY"T32L1R4"+STRING$(99,"C")', 1), ('PLAY"T32L1R4R4"+STRING$(99,"C")', 1), ('PLAY"T32L1R4R4R4"+STRING$(99,"C")', 1), ('PLAY"T32L1R4R4R4R4"+STRING$(99,"C")', 1)]
PRE = 'B$="":A=5:P$="O5E":R$="R3":L$="V9":FORI=1TO12:L$=L$+"CDEFGAB":NEXT:M$="XL$;F":K$="XM$;G":Q$="":FORI=1TO60:Q$=Q$+"R1":NEXT'


def run(machine, part, parts):
    log = probe_tmp.tmp(f"vcbstate-{machine}-{part}.log")
    open(log, "w").close()
    pro = (f'set ::ml [open "{log}" a]; fconfigure $::ml -buffering line; set ::case -1\n'
           'proc cells {tag} { set r ""; foreach {n a l} {TAB 0xF956 3 PRS 0xFB35 9 VCBA 0xFB41 37 VCBB 0xFB66 37 VCBC 0xFB8B 37 Q 0xF959 18} { binary scan [debug read_block memory $a $l] H* h; append r " $n $h" }\n'
           ' puts $::ml "$::case $tag [debug read memory 0xE001]$r" }\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value==1 || $::wp_last_value==2 || $::wp_last_value==3} { set v $::wp_last_value\n'
           ' if {$v==1} { set ::case [debug read memory 0xE002] } elseif {$v==2} { cells done } else { set ::case [debug read memory 0xE002]; after time 1 {cells waiting} } }\n')
    mine = [i for i in range(len(T)) if i % parts == part]
    progs = [("stored", ["CLEAR4000,&HDFFF:ON ERROR GOTO 60:POKE&HE001,0", PRE, f"POKE&HE002,{i}:BEEP:POKE&HE000,{3 if T[i][1] else 1}", T[i][0], f"{'GOTO 70' if not T[i][1] else 'END'}", "POKE&HE001,ERR:RESUME 70", "POKE&HE000,2", 'BEEP:SCREEN0:PRINT"T=1"']) for i in mine]
    omsx_repl.run_cases(machine, progs, batch=False, step=8.0, prologue=(pro,))
    got = {}
    for x in open(log):
        f = x.split(None, 1)
        if len(f) == 2 and f[0].isdigit():
            got.setdefault(int(f[0]), f[1].strip())
    return got


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU", "zerobas_MSX2_EU"]
    jobs = [(m, k, 2) for m in ms for k in range(2)]
    R = {m: {} for m in ms}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for (m, _, _), got in zip(jobs, pool.starmap(run, jobs, chunksize=1)):
            R[m].update(got)
    print("# command: python3 evidence/vcbstate_probe.py")
    print("# done / waiting, the error; TAB = MCLTAB, MCLFLG; PRS = PRSCNT, SAVSP, VOICEN, SAVVOL, MCLLEN, MCLPTR, QUEUEN; the voice blocks of 37 bytes")
    for i, (t, _) in enumerate(T):
        for m in ms:
            print(f"{t:26} {m:18} {R[m].get(i, 'no answer')}")


main()
