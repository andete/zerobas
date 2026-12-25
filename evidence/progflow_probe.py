#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The way a program's statement takes: which published hooks and fixed entries it passes, in order, from which return address, and the stack.

    python3 evidence/progflow_probe.py MACHINE...

A row: the line, run as line 10, then its calls from the first H.GONE on: NAME@the return address behind the hook or entry; `xN` after it: N times
in a row. `[n]` is the stack's height in bytes below STKTOP ($F674) at each H.NEWS, the start of a statement. H.CHRG, H.ISFL and H.OUTD are left
out. INPUT rows: the same calls, with `<text>` where a line is typed. FRAME rows: the bytes on the stack between two statements, from SAVSTK ($F6B1) up, as FOR and GOSUB leave them.

CLEAN-ROOM: typed lines in; calls at published entries, their return addresses, stack words and work-area cells out. No ROM byte is read.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

AT = dict(FINI=0xFF16, FINE=0xFF1B, CRUN=0xFF20, CRUS=0xFF25, ISRE=0xFF2A, NTFN=0xFF2F, NOTR=0xFF34, SNGF=0xFF39, GONE=0xFF43, RETU=0xFF4D,
          PRTF=0xFF52, COMP=0xFF57, FINP=0xFF5C, TRMN=0xFF61, FRME=0xFF66, NTPL=0xFF6B, EVAL=0xFF70, OKNO=0xFF75, FING=0xFF7A, ISMI=0xFF7F,
          WIDT=0xFF84, LIST=0xFF89, BUFL=0xFF8E, FRQI=0xFF93, SCNE=0xFF98, FRET=0xFF9D, PTRG=0xFFA2, ERRO=0xFFB1, RUNC=0xFECB, CLEA=0xFED0,
          LOPD=0xFED5, STKE=0xFEDA, ONGO=0xFDEA)
ENTRY = dict(getbyt=0x521C, getint=0x520F, frmevl=0x4C64, frmqnt=0x542F, ptrget=0x5EA4, frestr=0x67D0, error=0x406F)
LINES = ['A=1', 'LETA=1', 'A$="X"', 'A=B+1', 'A(2)=1', 'DIMA(2),B(3)', 'IFATHEN20', 'IF1THENA=1ELSEA=2', 'IF0THENA=1ELSEA=2', 'IF1GOTO20', 'GOTO20', 'GOSUB20',
         'ON1GOTO20,20', 'ON1GOSUB20', 'FORI=1TO2:NEXT', 'FORI=1TO2:NEXTI', 'FORI=1TO1STEP2:FORJ=1TO1:NEXTJ,I', 'FORI=2TO1:NEXT', 'SWAPA,B', 'SWAPA$,B$',
         'LOCATE1,2', 'LOCATE,,0', 'DEFINTA-Z', 'DEFUSR=5', 'A=USR(0)', 'DEFFNA(X)=X+1:PRINTFNA(1)', 'CLEAR', 'CLEAR100', 'CLEAR100,&HD000', 'MAXFILES=1', 'POKE&HC000,1', 'OUT1,1',
         'WAIT&HA8,255', 'A=PEEK(1)', 'READA:DATA5', 'RESTORE', 'RESTORE20', 'STOP', 'END', 'REM', 'ONERRORGOTO20:ERROR5', 'ONERRORGOTO20:A=1/0', 'ERROR5', 'TRON', 'TROFF', 'MOTOR', 'ERASEA', 'NEW',
         'SOUND1,1', 'KEY1,"A"', 'A=VARPTR(A)', 'A$=MID$("ABC",2,1)', 'MID$(A$,1)="X"', 'PRINT1;2', 'PRINT"A"', 'A=FRE(0)', 'A=1:B=2:C=3', "'X"]
FRAMES = ['FORI=1TO2', 'FORI%=1TO2', 'FORI!=1TO2STEP2', 'GOSUB20', 'FORI=1TO2:FORJ=1TO2']
INPUTS = [('LINEINPUTA$', ['xy']), ('INPUTA', ['5']), ('INPUTA,B', ['5,6']), ('INPUTA(1)', ['5']), ('INPUTA$', ['xy']), ('INPUTA,B', ['5,x', '5,6']),
          ('INPUTA,B', ['5', '6']), ('LINEINPUTA', ['xy'])]
HEAD = """set renderer none; set sound_driver null; set throttle off
set f [open {%s} w]; fconfigure $f -buffering line; set log {}; set last {}; set n 0; set on 0; set fr {}
proc r8 {a} {debug read memory $a}
proc r16 {a} {expr {[r8 $a]+256*[r8 [expr {$a+1}]]}}
proc out {} {global log last n; if {$n>0} {append log " $last"; if {$n>1} {append log "x$n"}}; set n 0; set last {}}
proc hit {name k} {global last n on; if {!$on} return
 set k "$name@[format %%04X [r16 [expr {[reg SP]+$k}]]]"; if {$k eq $last} {incr n} else {out; set last $k; set n 1}}
proc news {} {global last n on log fr; if {!$on} return; out; set h [expr {[r16 0xF674]-[reg SP]}]; append log " \\[$h\\]"
 set a [reg SP]; set fr {}; for {set i 0} {$i<$h&&$i<64} {incr i} {append fr [format %%02X [r8 [expr {$a+$i}]]]}}
debug set_bp 0xFF3E {} news
proc begin {} {global on log n last; set log {}; set n 0; set last {}; set on 1}
proc done {s} {global on log f fr; out; set on 0; puts $f "$s |$log"}
proc frame {s} {global on f fr; set on 0; puts $f "FRAME $s | $fr"}
"""


def run(machine):
    out = probe_tmp.tmp("progflow-" + machine)
    t = 8.0 if machine.startswith("z") else 24.0
    s = [HEAD % out, omsx_repl.key_proc()] + ["debug set_bp %d {} {hit %s 2}" % (a, n) for n, a in AT.items()] + ["debug set_bp %d {} {hit %s 0}" % (a, n) for n, a in ENTRY.items()]
    for kind, lines in (("done", LINES), ("frame", FRAMES)):
        for l in lines:
            s += ['after time %g {__key "\\fNEW\\r"}' % t, 'after time %g {__key {10 %s}}' % (t + .5, l[:36]), 'after time %g {__key {%s}}' % (t + .8, l[36:]), 'after time %g {__key "\\r"}' % (t + 1),
                  'after time %g {__key "20 %s\\r"}' % (t + 1.4, "" if kind == "done" and "20" not in l else "REM" if kind == "done" else "REM:REM"), 'after time %g {__key {RUN}}' % (t + 1.9), 'after time %g {begin; __key "\\r"}' % (t + 2.3),
                  'after time %g {%s {%s}}' % (t + 3.5, kind, l)]
            t += 3.8
    s += ["debug set_bp %d {} {hit %s 2}" % (a, n) for n, a in dict(PINL=0xFDDB, QINL=0xFDE0, INLI=0xFDE5).items()]
    for l, answers in INPUTS:
        s += ['after time %g {__key "\\fNEW\\r"}' % t, 'after time %g {__key {10 %s}}' % (t + .5, l), 'after time %g {__key "\\r"}' % (t + 1), 'after time %g {__key {RUN}}' % (t + 1.4),
              'after time %g {begin; __key "\\r"}' % (t + 1.8)]
        t += 3
        for a in answers:
            s.append('after time %g {out; append ::log " <%s>"; __key "%s\\r"}' % (t, a, a))
            t += 1.2
        s.append('after time %g {done {INPUT %s}; __key "\\r5,5\\r"}' % (t, l))
        t += 1.5
    s.append("after time %g {close $f; exit}" % t)
    open(out + ".tcl", "w").write("\n".join(s) + "\n")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", out + ".tcl"]), capture_output=True, text=True, timeout=400)
    try:
        return [l.rstrip("\n") for l in open(out)]
    except OSError:
        return ["no answer: " + r.stderr[-200:]]


def main(argv):
    with ThreadPoolExecutor(4) as ex:
        for m, rows in zip(argv, ex.map(run, argv)):
            print("== " + m)
            for r in rows:
                print("  " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
