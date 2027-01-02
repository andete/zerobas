#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which hooks BASIC calls, and in which order, for 371 typed lines.

    python3 probes/cartridge/hooksweep.py [--disk | --dos2 | --devices] OUTDIR MACHINE [MACHINE...]     OUTDIR/MACHINE.json: for each line the list of hooks called
--disk: 65 lines with a disk in the drive; --devices: 43 with a file on GRP:, CRT:, LPT: and CAS:;
    python3 probes/cartridge/hooksweep.py --record                 the originals' lists into evidence/hooksweep.out
    python3 probes/cartridge/hooksweep.py --check [GROUP|MACHINE]  ours against them; KNOWN has the lines that differ, with the reason
--dos2: --disk's lines, the disk put in after the start, so that a turbo R or a cartridge with MSX-DOS 2 is in that mode

Each line goes through the keyboard buffer into a machine at its prompt, after a NEW and with a small program where one is needed. A breakpoint on
each hook's own address in RAM ($FD9A-$FFC5) notes the call.
CLEAN-ROOM: the hooks are published RAM addresses; nothing of the ROM is read.
"""
import os, sys, tempfile, subprocess, concurrent.futures
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
LINES += ["CSAVE \"A\"", "BSAVE \"CAS:A\",40000,40001", "SAVE \"GRP:\"", "SAVE \"LPT:\"", "PRINT#1,1", "INPUT#1,A", "LINE(0,0)-(9,9)", "SCREEN 2:LINE(0,0)-(9,9),1,BF",
 "SCREEN 2:PSET(1,1):PRESET(1,1)", "SCREEN 2:CIRCLE(9,9),5", "SCREEN 2:PAINT(9,9)", "SCREEN 2:DRAW\"U5\"", "SCREEN 1:PUT SPRITE 0,(1,1)", "SCREEN 1:SPRITE$(0)=\"A\"", "SCREEN 3",
 "PRINT POINT(1,1)", "PRINT VPEEK(0)", "VPOKE 0,0", "PRINT VDP(1)", "VDP(1)=224", "PRINT BASE(0)", "PRINT STICK(0);STRIG(0);PDL(1);PAD(0)", "PRINT PLAY(0)", "PRINT CSRLIN;POS(0);LPOS(0)", "PRINT TIME",
 "PRINT ERR;ERL", "PRINT INP(170)", "PRINT INSTR(\"AB\",\"B\")", "PRINT LEFT$(\"AB\",1)", "PRINT RIGHT$(\"AB\",1)", "PRINT MID$(\"AB\",1)", "A$=\"AB\":MID$(A$,1)=\"C\"", "PRINT STRING$(3,65)", "PRINT SPACE$(3)",
 "PRINT STR$(1);VAL(\"1\")", "PRINT HEX$(9);OCT$(9);BIN$(9)", "PRINT ASC(\"A\");LEN(\"A\")", "PRINT TAB(3);SPC(3);1", "PRINT CINT(1);CSNG(1);CDBL(1);FIX(1)", "PRINT RND(1)", "PRINT 1/0", "PRINT 5 MOD 3;5\\3",
 "PRINT 2^3", "PRINT 1 AND 1", "PRINT \"A\"<\"B\"", "PRINT \"A\"+\"B\"", "PRINT A(1)", "B(1)=1", "LET A=1", "A%=1.5", "ON 1 GOTO 10", "ON 1 GOSUB 20", "ON ERROR GOTO 10", "ON KEY GOSUB 10", "KEY(1) ON", "ON STOP GOSUB 10", "STOP ON",
 "ON STRIG GOSUB 10", "ON SPRITE GOSUB 10", "KEY 1,\"A\"", "KEY LIST", "TRON:RUN", "TROFF", "LIST 10-20", "LIST .", "SAVE", "LOAD", "CALL XYZ", "_XYZ", "DEFUSR=0", "DEFSTR S", "WHILE 1", "FOR I=1 TO 1 STEP 2:NEXT I", "NEXT", "RETURN",
 "RESUME", "IF 0 THEN 1 ELSE A=1", "IF A$=\"\" THEN A=1", "IF 1 THEN 10", "WAIT 170,0", "WIDTH 40", "CLEAR 200,50000", "OPEN \"CAS:A\" FOR XX", "OPEN \"XXX:A\" AS #1", "OPEN \"A\" AS #1", "CLOSE #1", "MAXFILES=0", "PRINT LOC(1)", "PRINT LOF(1)", "PRINT FPOS(1)",
 "PRINT DSKF(0)", "BLOAD \"A\"", "RUN \"A\"", "LOAD \"A\"", "PRINT CVS(\"AAAA\")", "PRINT CVD(\"AAAAAAAA\")", "PRINT MKS$(1)", "PRINT MKD$(1)", "RSET A$=\"A\"", "PUT #1", "CALL FORMAT", "FORMAT", "30", "5 B=1", "10 PRINT", "RUN 20", "RUN 99", "REM", "'X", "DATA 1", ":", "",
 " 1", "?1", "PRINT 1:PRINT 2", "PRINT 1,", "PRINT 1;", "PRINT ;", "COLOR=(1,1,1)", "SET PAGE 0,0", "SCREEN 5:COPY(0,0)-(9,9)TO(9,9)", "SCREEN 8", "SCREEN 5:LINE(0,0)-(9,9),1,BF", "WIDTH 80", "GET DATE A$", "SET BEEP 1,1", "CALL MEMINI", "SPRITE ON", "INTERVAL OFF",
 "KEY(1) STOP", "A=PEEK(-1)", "PRINT -2", "PRINT +2", "PRINT \"A\";", "PRINT FNA(1)", "DEF FNB(X)=X:PRINT FNB(1)", "CLOAD?", "NEW:LIST", "LLIST 10", "LPRINT", "LPRINT 1,2", "PLAY\"C\",\"E\"", "DIM C$(2):C$(1)=\"A\":PRINT C$(1)", "ERASE A", "PRINT PLAY(1)", "MOTOR OFF"]
# at most 39 characters: the keyboard buffer holds no more
DISKLINES = ['FILES', 'FILES"*.BAS"', 'FILES"ZZ"', '?DSKF(0)', '?DSKI$(0,0)', 'DSKO$0,99', 'OPEN"A"FORINPUTAS#1', 'OPEN"N"FOROUTPUTAS#1',
 'OPEN"A"FORAPPENDAS#1', 'OPEN"A"AS#1:?1', 'OPEN"A"AS#1LEN=8', 'OPEN"A"AS#1:FIELD#1,1ASB$', 'OPEN"A"AS#1:FIELD#1,1ASB$:GET#1,1', 'OPEN"A"AS#1:GET#1,1',
 'OPEN"A"AS#1:PUT#1,1', 'FIELD#1,1ASB$:LSETB$="Z"', 'OPEN"A"FORINPUTAS#1:INPUT#1,B$', 'OPEN"A"FORINPUTAS#1:LINEINPUT#1,B$',
 'OPEN"A"FORINPUTAS#1:?INPUT$(2,#1)', 'OPEN"A"FORINPUTAS#1:?EOF(1)', 'OPEN"A"FORINPUTAS#1:?LOF(1)', 'OPEN"A"FORINPUTAS#1:?LOC(1)',
 'OPEN"A"AS#1:?LOC(1);LOF(1)', 'OPEN"N"FOROUTPUTAS#1:PRINT#1,1', 'OPEN"N"FOROUTPUTAS#1:?#1,1;:CLOSE', 'OPEN"N"FOROUTPUTAS#1:?#1,USING"#";1',
 'OPEN"N"FOROUTPUTAS#1:END', 'OPEN"N"FOROUTPUTAS#1:CLEAR', 'OPEN"N"FOROUTPUTAS#1:NEW', 'OPEN"N"FOROUTPUTAS#1:MAXFILES=2', 'OPEN"A"FORINPUTAS#1:CLOSE#1',
 'OPEN"A"FORINPUTAS#1:CLOSE', 'OPEN"A"FORINPUTAS#1:OPEN"A"FORINPUTAS#1', 'OPEN"A"AS#1:?#1,1', 'OPEN"A"FORINPUTAS#1:?#1,1', 'LOAD"A"', 'LOAD"P.BAS"',
 'RUN"P.BAS"', 'LOAD"P.BAS",R', 'LOAD"T.BAS"', 'RUN"T.BAS"', 'MERGE"P.BAS"', 'MERGE"A"', 'MERGE"T.BAS"', 'LOAD"ZZ"', 'BLOAD"M.BIN"', 'BLOAD"M.BIN",R',
 'BLOAD"M.BIN",S', 'BLOAD"ZZ"', 'BSAVE"X",40000,40001', 'SAVE"S"', 'SAVE"S",A', 'COPY"A"TO"C"', 'COPY"ZZ"TO"C"', 'NAME"A"AS"D"', 'NAME"ZZ"AS"D"', 'KILL"A"',
 'KILL"ZZ"', 'KILL"*.*"', 'CALLSYSTEM', 'MAXFILES=3', 'OPEN"A:A"FORINPUTAS#1', 'OPEN"ZZ"FORINPUTAS#1', '?MKI$(1);CVI("AA")', 'CALLFORMAT']
DEVLINES = ['OPEN"GRP:"AS#1:?#1,1', 'OPEN"GRP:"AS#1:INPUT#1,A', 'OPEN"GRP:"AS#1:LINEINPUT#1,B$', 'OPEN"GRP:"AS#1:?LOF(1)', 'OPEN"GRP:"AS#1:?LOC(1)',
 'OPEN"GRP:"AS#1:?EOF(1)', 'OPEN"GRP:"AS#1:?INPUT$(1,#1)', 'OPEN"GRP:"AS#1:?#1,USING"#";1', 'OPEN"GRP:"AS#1:OPEN"GRP:"AS#1', 'OPEN"GRP:"AS#1:FIELD#1,1ASB$',
 'OPEN"GRP:"AS#1:GET#1', 'OPEN"GRP:"AS#1:PUT#1', 'OPEN"GRP:"AS#1:MAXFILES=2', 'OPEN"GRP:"AS#1:CLEAR', 'OPEN"GRP:"AS#1:NEW', 'OPEN"GRP:"AS#1:RUN',
 'OPEN"GRP:"AS#1:END', 'OPEN"GRP:"AS#1:CLOSE', 'OPEN"GRP:"AS#1:?FPOS(1)', 'OPEN"CRT:"FOROUTPUTAS#1:?#1,"A";:CLOSE', 'OPEN"LPT:"FOROUTPUTAS#1:?#1,"A";1',
 'OPEN"CAS:A"FOROUTPUTAS#1', 'OPEN"CAS:A"FOROUTPUTAS#1:?#1,1', 'OPEN"CAS:A"FOROUTPUTAS#1:CLOSE#1', 'OPEN"CAS:A"FOROUTPUTAS#1:END',
 'OPEN"CAS:A"FOROUTPUTAS#1:CLEAR', 'OPEN"CAS:A"FOROUTPUTAS#1:?EOF(1)', 'OPEN"CAS:A"FOROUTPUTAS#1:INPUT#1,A', 'OPEN"CAS:A"FOROUTPUTAS#1:GET#1',
 'OPEN"CAS:A"FORAPPENDAS#1', 'OPEN"CAS:A"AS#1', 'SAVE"CAS:A"', 'SAVE"LPT:"', 'SAVE"CRT:"', 'SAVE"GRP:"', 'BSAVE"CAS:A",40000,40001', 'CSAVE"A"',
 'OPEN"GRP:"AS#2', 'PRINT#1,1', 'CLOSE#1', 'CLOSE#1,#2', 'OPEN"NUL:"AS#1', 'LIST,"CRT:"',
            'BSAVE"CAS:A",1', 'BSAVE"CAS:A"', 'BSAVE"CAS:A","B",2', 'BSAVE"CAS:A",1,2,"C"', 'BSAVE"GRP:",1,2', 'BLOAD"GRP:",1,2', 'BLOAD"CAS:","A"', 'BLOAD"GRP:"', 'FIELD#1,1ASB$']
FILES = {"A": "hello,you\nthere\n", "P.BAS": "10 A=1\n20 PRINT A\n", "M.BIN": bytes([0xFE, 0, 0xC0, 3, 0xC0, 0, 0xC0, 0xC9, 0xC9, 0xC9, 0xC9])}
PROG = ["10 A=1:B=2", "20 REM", "30 PRINT A", "40 RETURN"]
LINES += ["INPUT A\r5", "INPUT A,B\r1\r2", "INPUT A\rX\r3", "INPUT A$,B$\ra,b,c", "INPUT A\r", 'LINEINPUT"X";A$\rX', "100 DATA 5,6\rREAD A,B", "100 DATA A\rREAD A",
          "LOCATE 5", "LOCATE ,2", "LOCATE ,,1", "LOCATE 1,1,0", "LOCATE 230,3", "LOCATE 1,1,1,1", "LPRINT 1,2", "LPRINT TAB(9);SPC(2);3", "PRINT CHR$(13);1", "\tA=1",
          "A\x03", "A\x12B\x15", ""]
DISKLINES += [f"WIDTH {n}:FILES" for n in (11, 12, 13, 24, 25, 26, 28)] + ['OPEN"A"FORINPUTAS#1:INPUT#1,B$,C$', 'OPEN"P.BAS"FORINPUTAS#1:INPUT#1,B', 'FILES"A"', "LFILES"]
RAMLINES = ['CALL MEMINI', 'CALL MEMINI(1000)', 'CALL MEMINI("A")', 'SAVE"MEM:A.BAS"', 'CALL MFILES', 'CALL MNAME("A.BAS"AS"C")',
            'CALL MNAME("MEM:C"AS"MEM:D")', 'CALL MKILL("MEM:D")', 'CALL MKILL("Q")', 'CALL MKILL("GRP:Q")', 'CALL MNAME("B"AS"GRP:Q")', 'CALL MNAME("B"AS"B")',
            'OPEN"MEM:B"FORINPUTAS#1:?LOF(1);EOF(1)', 'OPEN"MEM:X"FOROUTPUTAS#1:?#1,"A":CLOSE', 'LOAD"MEM:B"', 'CALL MKILL("B")', 'CALL MKILL("*.*")', 'BSAVE"MEM:A",1,2']
# the RAM disk with two files on it
RAMPROG = ["10 A=1", "20 PRINT", "_MEMINI", 'OPEN"MEM:A.BAS"FOROUTPUTAS1', '?#1,"QWE":CLOSE', 'OPEN"MEM:B"FOROUTPUTAS1', '?#1,"1":CLOSE']


def run(machine, lines=LINES, disk=False, wait=1.2, dos2=False, prog=None):
    td = tempfile.mkdtemp(prefix="hookset_")
    state = os.path.basename(td)
    out, tcl = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(tcl, "w") as f:
        f.write("set throttle off\nset ::n {" + " ".join(NAMES) + "}\nset ::l {}\n")
        for ln in lines:
            b = " ".join(str(c) for c in (ln + "\r").encode())
            f.write(f"lappend ::l {{{b}}}\n")
        f.write("set ::p {}\n" + "".join(f"lappend ::p {{{' '.join(str(c) for c in (x + chr(13)).encode())}}}\n" for x in prog or PROG))
        f.write(f"set ::f [open {{{out}}} w]\n" + omsx_repl.key_proc() + """
set ::on 0; array set ::c {}; set ::o {}
set ::q {}; set ::t 0
# a line is done when BASIC waits for the next one, or after WAIT seconds
proc __h {n} { if {$::on} { lappend ::q $n; if {$n eq "PINL"} { after cancel $::t; set ::t [after time 0.1 __done] } } }
proc __put {b} { set s {}; foreach c $b { append s [format %c $c] }; __key $s }
set ::i 0
proc __line {} {
  if {$::i >= [llength $::l]} { close $::f; exit }
  set ::q {}; set ::on 1
  __put [lindex $::l $::i]; set ::t [after time WAIT __done] }
proc __done {} { set ::on 0; puts $::f "$::i $::q"; flush $::f; incr ::i; store_back }
proc store_back {} { reload hookset_start {after time 0.2 __again} }
proc __again {} { FRESH; __line }
proc __prog {k} { if {$k >= [llength $::p]} { savestate hookset_start; __line; return }; __put [lindex $::p $k]; after time 0.8 "__prog [expr {$k+1}]" }
after time 16 { set a 0xFD9A; foreach n $::n { debug set_bp $a {} "__h $n"; incr a 5 }; __key "DATE"; after time 6 {__prog 0} }
""".replace("hookset_start", state).replace("WAIT", str(wait)).replace("DATE", "\\r" if disk else "").replace("FRESH", f"diska eject; file copy -force {{{td}/o.dsk}} {{{td}/a.dsk}}; diska {{{td}/a.dsk}}" if disk else ""))
    extra = []
    if disk:
        import msxrun
        for n in ("o.dsk", "a.dsk"): open(os.path.join(td, n), "wb").write(msxrun.disk(FILES))
        extra = [] if dos2 else ["-diska", os.path.join(td, "a.dsk")]
    try:
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, *extra, "-command", "set renderer none", "-command", omsx_repl.RELOAD, "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=open(os.path.join(td, "e"), "w"), timeout=400)
    except subprocess.TimeoutExpired:
        print(f"{machine}: stopped after 400 s, incomplete", file=sys.stderr)
    e = open(os.path.join(td, "e")).read()
    if e: print(machine, e[:300], file=sys.stderr)
    r = {}
    for ln in open(out) if os.path.exists(out) else ():
        w = ln.split(); r[int(w[0])] = [x for x in w[1:] if x not in SKIP]
    return r


# the originals on record and ours beside each: group, original, ours
PAIRS = (("typed", "Philips_VG_8020", "zerobas_MSX1_EU"), ("typed", "Philips_NMS_8250", "zerobas_MSX2_EU_DISK"),
         ("typed", "Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"), ("typed", "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"),
         ("disk", "National_CF-3300", "zerobas_MSX1_JP_DISK"), ("disk", "Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"),
         ("disk", "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"), ("dos2", "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"),
         ("devices", "Philips_VG_8020", "zerobas_MSX1_EU"), ("devices", "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"),
         ("ramdisk", "Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"), ("ramdisk", "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"))
# the lines, a disk or not, how long a line that does not come back is watched, MSX-DOS 2, and what is typed first
GROUPS = {"typed": (LINES, False, 9, False, PROG), "disk": (DISKLINES, True, 14, False, PROG), "dos2": (DISKLINES, True, 14, True, PROG), "devices": (DEVLINES, False, 9, False, PROG),
          "ramdisk": (RAMLINES, False, 9, False, RAMPROG)}
# one call for each character the interpreter looks at: its inside
SKIPPED = {"CHRG"}
OUT = os.path.join(ROOT, "evidence", "hooksweep.out")
KNOWN = {("dos2", "CALLSYSTEM", ("Panasonic_FS-A1GT",)): "no MSX-DOS on the disk, so BASIC starts again: the start's texts are strings on the original (H.FRET for each), and it "
         "switches the function keys on once more before the screen is set up",
         ("typed", "CALL MEMINI", ("Philips_NMS_8250",)): "BASIC 2.1's text of what is free has one more character; ours is 2.0's",
         ("disk", "WIDTH 25:FILES", ("Panasonic_FS-A1WSX",)): "in a row that is exactly full the FS-A1WSX starts a new line one name earlier than the other originals"}


def short(hooks):
    out = []
    hooks = " ".join(h for h in hooks if h not in SKIPPED).replace("OUTD ISFL CHPU", "put").replace("OUTD ISFL", "out").split()
    for h in hooks:
        if out and out[-1][0] == h: out[-1][1] += 1
        else: out.append([h, 1])
    # a printer that is not there is asked for as long as the line is watched
    return " ".join(h if n == 1 else f"{h}*{n if h != 'LPTS' else 'n'}" for h, n in out)


def shown(ln):
    return ascii(ln)[1:-1]


def lists(jobs):
    """{(group, original): {line: hooks}} for the machines in jobs, four at a time."""
    def one(j):
        lines, disk, wait, dos2, prog = GROUPS[j[0]]
        got = run(j[2], lines, disk, wait, dos2, prog)
        return {ln: short(got[i]) if i in got else "(not reached)" for i, ln in enumerate(lines)}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        return dict(zip([j[:2] for j in jobs], ex.map(one, jobs)))


def record():
    got = lists([(g, ref, ref) for g, ref, _ in PAIRS])
    with open(OUT, "w") as f:
        f.write("# command: python3 probes/cartridge/hooksweep.py --record\n# the hooks BASIC calls for each typed line, without H.CHRG; put: OUTD ISFL CHPU, a character on the screen; out: OUTD ISFL, one that goes elsewhere; X*3: three times in a row\n")
        for (g, ref), rows in got.items():
            f.write(f"== {g} {ref}\n" + "".join(f"{shown(ln)}\t{h}\n" for ln, h in rows.items()))
    return 0


def check(only):
    want, at = {}, None
    for ln in open(OUT):
        if ln.startswith("== "): at = want.setdefault(tuple(ln[3:].split()), {})
        elif at is not None:
            k, h = ln.rstrip("\n").split("\t"); at[k] = h
    jobs = [p for p in PAIRS if not only or p[0] in only or p[2] in only]
    got, bad = lists(jobs), 0
    for g, ref, ours in jobs:
        a, b = want[g, ref], got[g, ref]
        b = {shown(ln): h for ln, h in b.items()}
        for ln in a:
            known = any(g == kg and ln == kl and ref in kr for kg, kl, kr in KNOWN)
            if (a[ln] != b[ln]) != known:
                bad += 1
                print(f"{'as the original now, take it off KNOWN' if known else 'differs'}: {g}, {ours}: {ln}\n    original {a[ln][:900]}\n    ours     {b[ln][:900]}")
        print(f"{g}, {ours}: {sum(a[ln] == b[ln] for ln in a)} of {len(a)} lines as the {ref}")
    print("ALL AS RECORDED" if not bad else f"{bad} lines to look at")
    return 1 if bad else 0


REFS = ("Philips_VG_8020", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "National_CF-3300")
if __name__ == "__main__":
    import json
    args = sys.argv[1:]
    if args[:1] == ["--record"]: sys.exit(record())
    if args[:1] == ["--check"]: sys.exit(check(args[1:]))
    disk = "--disk" in args
    dev = "--devices" in args
    dos2 = "--dos2" in args
    args = [a for a in args if a not in ("--disk", "--devices", "--dos2")]
    lines, wait, end = (DISKLINES, 14, "_2" if dos2 else "_d") if disk or dos2 else (DEVLINES, 9, "_f") if dev else (LINES, 1.2, "")
    with concurrent.futures.ThreadPoolExecutor(5) as ex: res = dict(zip(args[1:], ex.map(lambda m: run(m, lines, disk or dos2, wait, dos2), args[1:])))
    for m, r in res.items():
        print(m, len(r), "of", len(lines))
        json.dump({lines[i]: v for i, v in r.items()}, open(os.path.join(args[0], m + end + ".json"), "w"))
