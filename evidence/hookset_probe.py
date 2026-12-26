#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""hookset_probe.py -- which hooks BASIC calls for which typed line.

    python3 evidence/hookset_probe.py MACHINE [MACHINE...]     a table per line: the hooks called and how often, and where the machines differ

Each line goes through the keyboard buffer into a machine at its prompt, after a NEW and with a small program where one is needed. A breakpoint on
each hook's own address in RAM ($FD9A-$FFC5) counts the calls.
CLEAN-ROOM: the hooks are published RAM addresses; nothing of the ROM is read.
"""
import os, sys, tempfile, subprocess, concurrent.futures
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
NAMES = ("KEYI TIMI CHPU DSPC ERAC DSPF ERAF TOTE CHGE INIP KEYC KYEA NMI PINL QINL INLI ONGO DSKO SETS NAME KILL IPL COPY CMD DSKF DSKI ATTR LSET RSET "
         "FIEL MKIS MKSS MKDS CVI CVS CVD GETP SETF NOFO NULO NTFL MERG SAVE BINS BINL FILE DGET FILO INDS RSLF SAVD LOC LOF EOF FPOS BAKU PARD NODE POSD "
         "DEVN GEND RUNC CLEA LOPD STKE ISFL OUTD CRDO DSKC DOGR PRGE ERRP ERRF READ MAIN DIRD FINI FINE CRUN CRUS ISRE NTFN NOTR SNGF NEWS GONE CHRG "
         "RETU PRTF COMP FINP TRMN FRME NTPL EVAL OKNO FING ISMI WIDT LIST BUFL FRQI SCNE FRET PTRG PHYD FORM ERRO LPTO LPTS SCRE PLAY").split()
SKIP = {"KEYI", "TIMI", "NMI"}
LINES = ["A=1", "PRINT 1", "PRINT A$", "PRINT 1;2,3", "PRINT USING \"##\";5", "PRINT 1+2*3", "PRINT SIN(1)", "PRINT 1>2", "PRINT -1", "PRINT (1)", "PRINT &H10",
         "PRINT NOT 1", "PRINT PEEK(0)", "PRINT CHR$(65)", "A$=\"A\"+\"B\"", "DIM B(3)", "FOR I=1 TO 3:NEXT", "IF 1 THEN A=2", "NEW", "CLEAR", "RUN", "GOTO 10", "GOSUB 20",
         "LIST", "LLIST", "LPRINT 1", "10 A=1", "10", "RENUM", "DELETE 10", "AUTO", "INPUT A", "LINE INPUT A$", "READ A", "RESTORE", "CLS", "SCREEN 0", "SCREEN 1",
         "SCREEN 2:SCREEN 0", "WIDTH 30", "COLOR 15", "KEY OFF", "KEY ON", "LOCATE 1,1", "BEEP", "SOUND 0,0", "PLAY \"C\"", "ERROR 5", "XYZZY", "STOP", "END", "CONT", "SWAP A,B",
         "POKE 40000,0", "OUT 170,0", "OPEN \"GRP:\" AS #1", "OPEN \"CRT:\" FOR OUTPUT AS #1", "CLOSE", "MAXFILES=2", "PRINT EOF(1)", "SAVE \"CRT:\"", "MOTOR", "INTERVAL ON", "ON INTERVAL=9 GOSUB 10",
         "DEFINT A", "DEF FNA(X)=X", "RANDOMIZE", "FILES", "NAME \"A\" AS \"B\"", "KILL \"A\"", "SET", "IPL", "CMD", "PRINT ATTR$(1)", "PRINT DSKI$(0,0)", "DSKO$ 0,0", "COPY \"A\"", "LSET A$=\"A\"",
         "PRINT MKI$(1)", "PRINT CVI(\"AA\")", "GET #1", "FIELD #1,1 AS A$", "MERGE \"CAS:\"+CHR$(1)", "PRINT INPUT$(1)", "PRINT INKEY$", "PRINT USR(0)", "PRINT VARPTR(A)", "PRINT FRE(0)", "TIME=0", "ERASE B"]
PROG = ["10 A=1:B=2", "20 REM", "30 PRINT A", "40 RETURN"]


def run(machine):
    td = tempfile.mkdtemp(prefix="hookset_")
    state = os.path.basename(td)
    out, tcl = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(tcl, "w") as f:
        f.write("set throttle off\nset ::n {" + " ".join(NAMES) + "}\nset ::l {}\n")
        for ln in LINES:
            b = " ".join(str(c) for c in (ln + "\r").encode())
            f.write(f"lappend ::l {{{b}}}\n")
        f.write("set ::p {}\n" + "".join(f"lappend ::p {{{' '.join(str(c) for c in (x + chr(13)).encode())}}}\n" for x in PROG))
        f.write(f"set ::f [open {{{out}}} w]\n" + omsx_repl.key_proc() + """
set ::on 0; array set ::c {}; set ::o {}
proc __h {n} { if {$::on} { if {![info exists ::c($n)]} { set ::c($n) 0; lappend ::o $n }; incr ::c($n) } }
proc __put {b} { set s {}; foreach c $b { append s [format %c $c] }; __key $s }
set ::i 0
proc __line {} {
  if {$::i >= [llength $::l]} { close $::f; exit }
  array unset ::c; array set ::c {}; set ::o {}; set ::on 1
  __put [lindex $::l $::i]; after time 1.2 __done }
proc __done {} { set ::on 0; set r {}; foreach n $::o { lappend r "$n:$::c($n)" }; puts $::f "$::i $r"; flush $::f; incr ::i; store_back }
proc store_back {} { reload hookset_start {after time 0.2 __line} }
proc __prog {k} { if {$k >= [llength $::p]} { savestate hookset_start; __line; return }; __put [lindex $::p $k]; after time 0.6 "__prog [expr {$k+1}]" }
after time 16 { set a 0xFD9A; foreach n $::n { debug set_bp $a {} "__h $n"; incr a 5 }; __prog 0 }
""".replace("hookset_start", state))
    try:
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-command", omsx_repl.RELOAD, "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=open(os.path.join(td, "e"), "w"), timeout=60)
    except subprocess.TimeoutExpired:
        print(f"{machine}: stopped after 60 s, incomplete", file=sys.stderr)
    e = open(os.path.join(td, "e")).read()
    if e: print(machine, e[:300], file=sys.stderr)
    r = {}
    for ln in open(out) if os.path.exists(out) else ():
        w = ln.split(); r[int(w[0])] = {x.split(":")[0]: int(x.split(":")[1]) for x in w[1:] if x.split(":")[0] not in SKIP}
    return r


def main():
    ms = sys.argv[1:]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(ms, ex.map(run, ms)))
    for m in ms: print(f"# {m}: {len(res[m])} lines")
    for i, ln in enumerate(LINES):
        print(ln)
        for m in ms:
            print(f"    {m[:18]:18s} " + " ".join(f"{k}:{v}" for k, v in res[m].get(i, {}).items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
