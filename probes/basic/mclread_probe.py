#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How DRAW and PLAY read their strings: blanks inside a command, lower case, `=name;`, X and how deep X goes.

CLEAN-ROOM: black box: a BASIC program runs the statement; it writes $E000, and the emulator then notes the error number that the
program poked, the last point (GRPACX, GRPACY) and scale and angle for DRAW, or the first 24 bytes of voice A's queue (VOICAQ, $F975) and how
many PLAY put there, for PLAY.

usage: mclread_probe.py [--check MACHINE | MACHINE ...]
"""
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own, not in the text on the screen
import omsx_repl, probe_tmp                              # noqa: E402

VARS = 'A=5:B%=6:C#=7.9:D!=-3:AB=9:E=70000:DIMF(3),G(2,2):F(2)=8:G(1,2)=11:A$="R9":B$="":H=2'
D = ["R 9", "R1 2", "R\t9", "r9", "M 9 , 8", "M9 0,8", "S 8 R 4", "=A;", "R=A;", "R=a;", "R= A ;", "R=A ;", "R =A;", "R=AB;", "R=ABC;", "R=B%;", "R=C#;", "R=D!;", "R=E;", "R=Z;", "R=A", "R=A$;", "R=;", "R=5;",
     "R=(A);", "R=A+1;", "R=-A;", "R-=A;", "R+=A;", "R=F(2);", "R=F(H);", "R=F(1+1);", "R=F(9);", "R=F(-1);", "R=F(1,1);", "R=G(1,2);", "R=Q(3);", "R=Q(11);", "R=F (2);", "R=F(2 );", "M=A;,=B%;", "M+=A;,=B%;", "R=A;D3",
     "XA$;", "Xa$;", "X A$ ;", "XA$", "XA$;D3", "XA;", "XB$;R3", "XZ$;R3", "XA$+B$;", "X;", 'X"R3";', "R9;;D3", ";R9", "R9,D3", "R9;D3;", "B", "N", "BN", "R9N", "BR9", "NR9", "U65536", "U65535", "C16", "C300", "S256", "A4", "R=R;", "R9Q", "=A", "R9E", "R9.5", "R+9", "R--9", "NBR9D2", "BXA$;", "S+8R4", "S-4", "C+9", "C-1", "A-1", "M=A;,+3", "M-5,=A;", "M5", "M5;6", "M,5", "S", "A", "C", "R9 ; D3", "R-", "R+", "R-;", "S0R4", "S=A;R4", "=;", "R32768", "R-32768", "M+-5,3", "M-+5,3", "M--5,3", "XXA$;;", "X1;", "R=1A;", "R=A%B;", "R=A$", "R=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA;", "R;D3", "R#", "R,", "R.", "RD3", "S;R4", "C;", "A;", "R;;", "B;R9", "N;R9", "BNR3", "M;5", "M5,;D3", "M,;D3", "M+,5", "M5,+", "M5,D3", "M", "M=A", "M+", "BB", "BQ", "U3-", "R3 -5", "R-5-3", "R3=A;", "C;R3", "SR4", "S4;;", "X;A$;", "XA$ ;D3", "R=A;;D3", "R=F(2)+1;D3", "R=F(2)", "R=A%;", "R=B%%;", "R= 5;", "R=A$(1);", "XN$(1);", "XA$(;", "X=A$;", "M5,", "M+5,", "R=", "X", "M5,3Q", "R=A" + "B" * 10 + ";", "R=A" + "B" * 30 + ";", "R=A" + "B" * 37 + ";", "R=A" + "B" * 38 + ";", "R=A" + "B" * 39 + ";", "R=A" + "B" * 40 + ";", "R=A" + "B" * 41 + ";", "R=A" + " " * 45 + ";"]
P = ["C", "c", "C 4", "L 8 C", "L1 6C", "O 5 C", "T 6 0 C", "C #", "C# 8", "C 8 .", "C8 .", "C\t8", "N 3 0", "R 8", "R8 .", "V 9 C", "V1 0C", "M 9 0 0 C", "M9 00C", "S 1 M 900 C", "O=A;C", "O= A ;C", "O =A;C", "O=a;C", "O=A;", "O=A", "O=A$;", "O=;", "O=5;C", "O=(A);C",
     "O=A+1;C", "O=-A;C", "O-=A;C", "V=B%;C", "V=C#;C", "V=D!;C", "V=E;C", "V=Z;C", "V=AB;C", "V=ABC;C", "V=F(2);C", "V=F(H);C", "V=F(1+1);C", "V=F(9);C", "V=F(1,1);C", "V=G(1,2);C", "V=Q(3);C", "V=F (2);C", "C=A;", "C#=A;", "L=A;.C", "N=A;", "R=A;",
     "XP$;", "Xp$;", "X P$ ;", "XP$", "XP$;D", "XA;", "XB$;D", "XZ$;D", "X;", "C;D", "C,D", ";C", "C;;D", "C&D", "C>D", "C..", "C4..", "C+", "C-", "C+4", "O9", "T31", "T256", "L65", "V16", "S16", "M0", "M65535C", "M65536C", "N97", "N96", "C-1", "C65", "O4CO5CQ", "C2C2V=A$;", "O+5C", "O-5C", "O--5C", "V-0C", "V+5C", "N+30", "L+8C", "M+900C", "M-1C", "R+8", "R-8", "C ; D", "C 5 #", "C8+", "N30.", "N30..", "L8.C", "O", "L", "T", "V", "S", "M", "N", "R", "R.", "R4.", "R;C", "XB$;;C", "N0.", "L8R", "L8R4", "L8R8.", "T32L1C........", "T255L64C", "V=A", "O=5C", "C=;", "S0C", "S15M1C", "M=E;C", "M=-1;C", "M=D!;C", "M=A;C", "&", "C0", "R0", "O;C", "V;C", "S;C", "L;C", "T;C", "M;C", "N;C", "V#", "VC", "V.", "V,", "R;", "C;", "C#;D", "C8;D", "C.;D", "C8.;D", "C;.", "N30;C", "V-;C", "C+;D", "C-;D", "O5OC", "L8LC", "T60TC", "V9VC", "S3SC", "S3SVC", "S3VC", "M900MC", "M900CMC", "V9SC", "C--", "C#-1", "C=8;", "C 0", "C-0", "C+0", "C.8", "C8.8", "N30D", "N30 8", "N=A;.", "R8;C", "R8;.", "R8.;C", "R=A;.", "XP$; .", "C ", " ", "C8 ;D", "C . . ;D", "C#+"]
NEST = [(k, n) for k in ("DRAW", "PLAY") for n in (2, 6, 7, 8, 9, 10, 20, *([60] if k == "DRAW" else []), 0)]


def cases():
    for t in D:
        yield "DRAW", t, f'{VARS}:SCREEN2:PSET(100,90):POKE&HFCBC,0:POKE&HFCBD,0', [f'DRAW"{t}"' if '"' not in t else 'DRAW"' + t.split('"')[0] + '"+CHR$(34)+"R3"+CHR$(34)+";"']
    for t in P:
        yield "PLAY", t, f'{VARS}:P$="O5E"', [f'PLAY"{t}"' if '"' not in t else ""]
    for k, n in NEST:
        c = {"DRAW": "R1", "PLAY": "E"}[k]
        pre = ("SCREEN2:PSET(100,90):POKE&HFCBC,0:POKE&HFCBD,0:" if k == "DRAW" else "") + (f'DIMN$({n}):N$(0)="{c}":FORI=1TO{n}:N$(I)="XN$("+MID$(STR$(I-1),2)+");{c}":NEXT' if n else 'N$="XN$;"')
        yield k, f"X {n} deep" if n else "X without end", pre, [f'{k}"XN$({n});"' if n else f"{k}N$"]


# two statements: does a B or N at the end of one count in the next?
TWO = [("DRAW", "B, then R9", "SCREEN2:PSET(100,90)", ['DRAW"B":DRAW"R9":POKE&HFCBC,POINT(104,90)']), ("DRAW", "N, then R9", "SCREEN2:PSET(100,90)", ['DRAW"N":DRAW"R9"']),
       ("DRAW", "S8A1, then R4", "SCREEN2:PSET(100,90)", ['DRAW"S8A1":DRAW"R4"'])]
T = list(cases()) + TWO


def run(machine, part, parts):
    log = probe_tmp.tmp(f"mclread-{machine}-{part}.log")
    open(log, "w").close()
    pro = (f'set ::ml [open "{log}" a]; fconfigure $::ml -buffering line\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value==1 || $::wp_last_value==2} { set n [expr {[debug read memory 0xE002]+256*[debug read memory 0xE003]}]; set e [debug read memory 0xE001]\n'
           ' if {$::wp_last_value==1} { binary scan [debug read_block memory 0xFCB7 7] H* g } else { binary scan [debug read_block memory 0xF975 24] H* g; append g " [debug read memory 0xF959]" }\n'
           ' puts $::ml "$n $e $g" }\n')
    mine = [i for i in range(len(T)) if i % parts == part]
    # Most strings are DATA of one program, which starts over with a CLEAR for each of them; a string with a quote or a tab in it, or a
    # program of its own to go with it, is typed out.
    data = [i for i in mine if i < len(D) + len(P) and not set('"\t') & set(T[i][1])]
    progs = []
    for k in ("DRAW", "PLAY"):
        some = [i for i in data if T[i][0] == k]
        for g in range(0, len(some), 40):
            part_ = some[g:g + 40]
            progs.append(("stored", ["POKE&HE004,1", "CLEAR600,&HDFFF:POKE&HE001,0:FORI=&HF975TO&HF98C:POKEI,0:NEXT:ON ERROR GOTO 70",
                                     "FORI=1TOPEEK(&HE004):READC,C$:NEXT:POKE&HE002,CAND255:POKE&HE003,C\\256", T[part_[0]][2], f"{k}C$", "GOTO 80", "POKE&HE001,ERR:RESUME 80",
                                     f"POKE&HE000,{1 if k == 'DRAW' else 2}:BEEP:SCREEN0:C=PEEK(&HE004)+1:POKE&HE004,C:IFC<={len(part_)}THEN20", 'PRINT"T=1":POKE&HE000,3']
                          + [f'DATA{i},"{T[i][1]}"' for i in part_]))
    typed = []
    for i in mine:
        if i not in data:
            typed.append(("stored", [f"CLEAR600,&HDFFF:POKE&HE001,0:POKE&HE002,{i & 255}:POKE&HE003,{i >> 8}:FORI=&HF975TO&HF98C:POKEI,0:NEXT:ON ERROR GOTO 50", T[i][2], T[i][3][0].replace("\t", '"+CHR$(9)+"'), "GOTO 60",
                                     "POKE&HE001,ERR:RESUME 60", f"POKE&HE000,{1 if T[i][0] == 'DRAW' else 2}:BEEP:SCREEN0", 'PRINT"T=1":POKE&HE000,3']))
    for ps, secs in ((progs, 60.0), (typed, 10.0)):
        omsx_repl.run_cases(machine, ps, batch=False, step=secs, prologue=(pro,), sentinel=(0xE000, 3), sentinel_capture=True)
    return {int(x.split()[0]): " ".join(x.split()[1:]) for x in open(log) if len(x.split()) >= 3}


def answers(machines):
    jobs = [(m, k, 3) for m in machines for k in range(3)]
    R = {m: {} for m in machines}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for (m, _, _), got in zip(jobs, pool.starmap(run, jobs, chunksize=1)):
            R[m].update(got)
    return R


def main():
    args = sys.argv[1:]
    out = os.path.join(HERE, "..", "..", "evidence", "mclread_probe.out")
    check = args[:1] == ["--check"]
    ms = args[check:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    R = answers(ms)
    if check:
        want = [x.rstrip("\n").split("\t") for x in open(out) if "\t" in x]
        bad = 0
        for i, (k, t, *_r) in enumerate(T):
            g = R[ms[0]].get(i, "no answer")
            if want[i][2] != g:
                bad += 1
                print(f"DIFFERS {k} {t!r}\n   {want[i][2]}\n   {g}")
        print(f"RESULT: {len(T)} strings on {ms[0]}, {bad} differ from the VG-8020")
        return bool(bad) or len(want) != len(T)
    print("# command: python3 probes/basic/mclread_probe.py")
    print("# DRAW: the error; GRPACX, GRPACY, DRWFLG, DRWSCL, DRWANG. PLAY: the error; the first bytes of VOICAQ; its PUT offset. A machine that differs from the first has a line of its own")
    for i, (k, t, *_r) in enumerate(T):
        g = [R[m].get(i, "no answer") for m in ms]
        print(f"{k}\t{t!r}\t{g[0]}")
        for m, x in list(zip(ms, g))[1:]:
            if x != g[0]:
                print(f"   {m}: {x}")


sys.exit(main())
