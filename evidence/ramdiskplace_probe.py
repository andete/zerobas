#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""ramdiskplace_probe.py -- the MSX2's RAM disk (CALL MEMINI, files on MEM:): how BASIC gets there, where the files are, every message.

    python3 evidence/ramdiskplace_probe.py [MACHINE...]        the answers of the references
    python3 evidence/ramdiskplace_probe.py --check MACHINE...  those machines against the recorded answers

Each case starts from one saved state and is typed; then the text screen is read. Cases:
  route   the entry for page 0 of the sub-ROM's slot (EXBRSA) in the published table SLTATR, and what is left of MEMINI and MEM: when a
          program clears it: the statements go with its bit 5, the device with bit 6
  init    what a cartridge's own start routine finds in that entry
  slot    $FD09 beside the slot page 3's RAM is in
  device  +4 of its block: 4 times the entry's place in SLTATR, as for a cartridge's file
  place   texts of our own in three files; then only the addresses in the main RAM where these texts and the files' names are
  block   the first eight bytes of an open file's block (VARPTR(#n)), but for +4, with LOC, LOF and FPOS
  others  sizes, lists, odd forms, error numbers
The Canon V-25 has no disk drive; the other references have one. A case where they differ is recorded for each, and our machines without a
drive are held to the V-25's screens.
CLEAN-ROOM: typed lines in; the text screen, and the places of our own texts, out.
"""
import concurrent.futures, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "ramdiskplace_probe.out")
REFS = ["Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "Canon_V-25"]
DISKLESS = "Canon_V-25"                          # an MSX2 without a disk drive: its texts for the errors from 60 on are its own


def prog(*lines, last=None):
    r = [f"{10 * (i + 1)} {x}" for i, x in enumerate(lines)]
    return r + ([f"900 {last}"] if last else []) + ["CLS:RUN"]


ON = "ON ERROR GOTO 900:"
NEXT = "PRINT K;ERR;:RESUME NEXT"
SLOT = "S=PEEK(&HFAF8):I=(S AND 3)*16+(S AND 12):E=&HFCC9+I"
SUB = ['FOR I=0 TO 7:IF I<>4 THEN PRINT HEX$(PEEK(VARPTR(#N)+I));" ";:NEXT ELSE NEXT', 'PRINT "/";LOC(N);LOF(N);FPOS(N):RETURN']


def files(n, ext=""):
    return f'FOR I=1 TO {n}:OPEN"MEM:F"+CHR$(64+I)+"{ext}" FOR OUTPUT AS #1:CLOSE:NEXT'


def route(poke):
    return prog(SLOT + ":PRINT HEX$(PEEK(E))", poke or "REM", "ON ERROR GOTO 900", "PRINT 1;:CALL MEMINI", 'PRINT 2;:OPEN"MEM:A" FOR OUTPUT AS #1:CLOSE',
                "PRINT 3;:CALL MFILES", "END", last='PRINT "ERR";ERR:RESUME NEXT')


def subs(*lines):
    return [f"{10 * (i + 1)} {x}" for i, x in enumerate(lines)] + ["700 " + SUB[0], "710 " + SUB[1], "CLS:RUN"]


# (name, the typed lines, seconds to wait, look for our texts in the RAM)
CASES = [
    ("route", route(""), 4, 0), ("route 0", route("POKE E,0"), 4, 0), ("route 20", route("POKE E,&H20"), 4, 0), ("route 40", route("POKE E,&H40"), 4, 0),
    ("init", prog(SLOT, "PRINT HEX$(PEEK(&HE000+I))"), 1, 0),
    ("slot", prog("PRINT HEX$(PEEK(&HFD09));:CALL MEMINI", "P=INP(&HA8)\\64:X=PEEK(&HFCC1+P):T=PEEK(&HFCC5+P)\\64",
                  "PRINT PEEK(&HFD09)=64+P+(X AND 128)+(T*4 AND X>127);PEEK(&HFD0A) AND 0:CALL MEMINI(0):PRINT PEEK(&HFD09)"), 4, 0),
    ("device", prog(SLOT + ":CALL MEMINI", 'OPEN"MEM:A" FOR OUTPUT AS #1:PRINT PEEK(VARPTR(#1)+4)=4*I'), 4, 0),
    ("place", prog('CALL MEMINI:OPEN"MEM:QFA" FOR OUTPUT AS #1:FOR I=1 TO 100:PRINT#1,"QZWA";:NEXT:CLOSE', 'OPEN"MEM:QFB" FOR OUTPUT AS #1:FOR I=1 TO 150:PRINT#1,"QZWB";:NEXT:CLOSE',
                   'CALL MKILL("QFA"):OPEN"MEM:QFC" FOR OUTPUT AS #1:FOR I=1 TO 200:PRINT#1,"QZWC";:NEXT:CLOSE:CALL MFILES'), 16, 1),
    ("block 1", subs("CLEAR 900:MAXFILES=2:CALL MEMINI:N=1", 'OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,STRING$(200,65);STRING$(200,65);', "GOSUB 700:N=2",
                     'OPEN"MEM:B" FOR OUTPUT AS #2:GOSUB 700', "PRINT#2,STRING$(200,65);STRING$(56,65);:GOSUB 700", 'PRINT#2,"X";:GOSUB 700', "N=1:GOSUB 700", "END"), 9, 0),
    ("block 2", subs("CLEAR 900:CALL MEMINI:N=1", 'OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,STRING$(250,65);STRING$(250,65);:CLOSE', 'OPEN"MEM:A" FOR INPUT AS #1:GOSUB 700',
                     "B$=INPUT$(1,#1):GOSUB 700", "B$=INPUT$(255,#1):GOSUB 700", "B$=INPUT$(1,#1):GOSUB 700", 'CLOSE:OPEN"MEM:A" FOR APPEND AS #1:GOSUB 700', "END"), 9, 0),
    ("sizes 1", prog("FOR I=1 TO 11:READ N:CALL MEMINI(N):NEXT", "DATA 0,900,1022,1023,1278,1279,1280,5000,32510,32511,32767"), 9, 0),
    ("sizes 2", prog('PRINT "A";:CALL MEMINI:PRINT "B";:CALL MEMINI(0):PRINT "C"', "A=5:CALL MEMINI(A*1000+.9):CALLMEMINI(&H2000):_MEMINI ( 9000 ) :_MFILES"), 5, 0),
    ("forms 1", prog(ON + "K=1:CALL MEMINI 5", "K=2:CALL MEMINI(40000)", 'K=3:CALL MEMINI("A")', "K=4:CALL MEMINI(5000)X", "K=5:CALL MFILES()", "K=6:CALL MKILL",
                     "K=7:CALL MKILL A", "K=8:CALL MKILL(5)", "K=9:CALL MEMINI(", "K=10:CALL MEMINI(-1)", "K=11:CALL MEMINI()", "K=12:CALL MEMINI(1,2)", "END", last=NEXT), 5, 0),
    ("forms 2", prog(ON + 'CALL MEMINI:K=1:CALL MNAME("A")', 'K=2:CALL MNAME("A","B")', 'K=3:CALL MKILL("")', 'K=4:CALL MKILL("MEM:A")', 'K=6:CALL MKILL("A:B")',
                     'K=8:CALL MNAME("A" AS "A")', 'K=9:CALL MKILL("A"', 'K=10:CALL MKILL("A",1)', "END", last=NEXT), 5, 0),
    ("names 1", prog(ON + 'CALL MEMINI:OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"Q":CLOSE', 'K=1:CALL MNAME("A" AS "A")', 'K=2:CALL MNAME("A" AS "")', 'K=3:CALL MNAME("A" AS "?")',
                     'K=4:CALL MNAME("?" AS "CAS:Z")', 'K=5:OPEN"MEM:A?" FOR OUTPUT AS #1', 'CLOSE:K=6:OPEN"MEM:" FOR INPUT AS #1', 'CLOSE:K=7:CALL MKILL("?")', "CLOSE:CALL MFILES:END", last=NEXT), 6, 0),
    ("names 2", prog(ON + 'CALL MEMINI:OPEN"MEM:" FOR OUTPUT AS #1:PRINT#1,"Q":CLOSE:CALL MFILES', 'K=1:CALL MKILL("")', 'K=2:OPEN"MEM:" FOR INPUT AS #1:PRINT LOF(1):CLOSE',
                     'K=3:OPEN"MEM:a.b c" FOR OUTPUT AS #1:CLOSE', "CALL MFILES", 'K=4:OPEN"MEM:.A" FOR OUTPUT AS #1', "END", last=NEXT), 7, 0),
    ("names 3", ["CALL MEMINI", 'OPEN"mem:A"FOR OUTPUT AS#1:CLOSE', 'OPEN"MEM:A. B"FOR OUTPUT AS#1:CLOSE', 'OPEN"MEM:TOOLONGNAME.EXTN"FOR OUTPUT AS#1:CLOSE', "CLS:CALL MFILES"], 4, 0),
    ("names 4", ["CALL MEMINI", 'OPEN"MEM:a"FOR OUTPUT AS#1:CLOSE', 'CLS:CALL MNAME("a" AS "b")', "CALL MFILES", 'CALL MKILL("b")X', "CALL MFILES", "CALL MKILL(5)"], 4, 0),
    ("mode", prog(ON + 'CALL MEMINI:OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"ABC"', "K=1:A$=INPUT$(1,#1)", "K=2:GET#1,1", "K=3:PUT#1,1", "K=4:FIELD#1,2 AS A$", "K=5:PRINT EOF(1)",
                  "K=6:PRINT LOC(1);LOF(1);FPOS(1)", 'CLOSE:OPEN"MEM:A" FOR INPUT AS #1:A$=INPUT$(5,#1)', "K=7:PRINT EOF(1):A$=INPUT$(1,#1)", 'K=8:PRINT#1,"Q"', "K=9:PRINT LOC(1);LOF(1)",
                  "K=10:CLOSE:PRINT FPOS(1)", 'K=11:OPEN"MEM:A" AS #1', 'K=12:OPEN"MEM:B" FOR INPUT AS #1', 'K=13:OPEN"MEM:B" FOR APPEND AS #1', "END", last=NEXT), 8, 0),
    ("full 1", prog('CALL MEMINI(1200):OPEN"MEM:A" FOR OUTPUT AS #1:' + ON + 'FOR I=1 TO 600:PRINT#1,"A";:N=I:NEXT', "PRINT N;LOF(1)", "CLOSE:CALL MFILES:END",
                    last="PRINT N;ERR;LOF(1);LOC(1):RESUME 30"), 12, 0),
    ("full 2", prog('CALL MEMINI(1200):OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"A":CLOSE:' + ON, 'OPEN"MEM:B" FOR OUTPUT AS #1:PRINT "O":PRINT#1,"A"',
                    'CLOSE:CALL MFILES:CALL MKILL("A"):CALL MFILES:END', last="PRINT ERR;:RESUME NEXT"), 6, 0),
    ("full 3", prog(ON + "CALL MEMINI(8000)", 'FOR I=1 TO 99:OPEN"MEM:F"+MID$(STR$(I),2) FOR OUTPUT AS #1:CLOSE:N=I:NEXT', "END", last="PRINT N;ERR;ERL:CALL MFILES:END"), 16, 0),
    ("open 1", prog(ON + 'CALL MEMINI(9000):OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"X"', "K=1:CALL MEMINI(5000)", "K=2:CALL MEMINI(0)", 'K=3:CALL MNAME("A" AS "B")', 'K=4:CALL MKILL("A")',
                    'PRINT#1,"Y":CLOSE:CALL MFILES:END', last=NEXT), 5, 0),
    ("open 2", prog(ON + "MAXFILES=2:CALL MEMINI(9000)", 'K=1:OPEN"MEM:A" FOR OUTPUT AS #1:OPEN"MEM:A" FOR OUTPUT AS #2', 'OPEN"MEM:B" FOR OUTPUT AS #2:PRINT#1,"ONE":PRINT#2,"TWO":CLOSE',
                    'OPEN"MEM:A" FOR INPUT AS #1:OPEN"MEM:B" FOR INPUT AS #2', "INPUT#2,B$:INPUT#1,A$:PRINT A$;B$", 'K=2:OPEN"MEM:A" FOR INPUT AS #2', "END", last=NEXT), 7, 0),
    ("again", prog('CALL MEMINI:OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"1234":CLOSE:OPEN"MEM:A" FOR OUTPUT AS #1', 'PRINT LOF(1):PRINT#1,"Z":PRINT LOC(1);LOF(1):CLOSE',
                   'OPEN"MEM:A" FOR APPEND AS #1:PRINT#1,"Y":CLOSE:OPEN"MEM:A" FOR INPUT AS #1:PRINT LOF(1);INPUT$(6,#1);EOF(1)'), 7, 0),
    ("bytes", prog('CALL MEMINI(9000):OPEN"MEM:A" FOR OUTPUT AS #1:FOR I=1 TO 300:PRINT#1,CHR$(I AND 255);:NEXT:CLOSE',
                   'OPEN"MEM:A" FOR INPUT AS #1:FOR I=1 TO 300:IF ASC(INPUT$(1,#1))=(I AND 255) THEN NEXT:PRINT "GOOD" ELSE PRINT "BAD";I', "PRINT EOF(1);LOF(1)"), 16, 0),
    ("unread", prog('CLEAR 900:CALL MEMINI:OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,STRING$(253,65);",12 ,";CHR$(34);"B";CHR$(34);", C":CLOSE',
                    'OPEN"MEM:A" FOR INPUT AS #1:INPUT#1,A$,B,C$,D$:PRINT LEN(A$);B;C$;D$;EOF(1)'), 8, 0),
    ("save", ["CALL MEMINI", "10 PRINT 1", 'SAVE"MEM:P"', 'SAVE"MEM:Q",A', "NEW", 'CLS:OPEN"MEM:P"FOR INPUT AS#1:?LOF(1)', 'CLOSE:OPEN"MEM:Q"FOR INPUT AS#1:?LOF(1)', 'LOAD"MEM:P"', "LIST",
              "20 PRINT 2", 'MERGE"MEM:Q"', "LIST", 'RUN"MEM:Q"'], 5, 0),
    ("save 2", prog('CALL MEMINI(9000):OPEN"MEM:A" FOR OUTPUT AS #1:PRINT#1,"30 PRINT 77":CLOSE', 'LOAD"MEM:A",R'), 5, 0),
    ("load", prog('CALL MEMINI(9000):OPEN"MEM:P" FOR OUTPUT AS #1:PRINT#1,"5 PRINT 5":PRINT#1,"PRINT 6":CLOSE', 'LOAD"MEM:P"'), 5, 0),
    ("names 5", prog(ON + "CALL MEMINI:" + files(4), 'K=1:CALL MKILL("MEM:FA")', 'K=2:CALL MKILL("mem:FB")', 'K=3:CALL MNAME("MEM:FC" AS "MEM:X")', 'K=4:CALL MNAME("X" AS "MEM:Y")', "CALL MFILES",
                     'K=5:CALL MKILL("A:Y")', 'K=6:CALL MKILL("CAS:Y")', 'K=7:CALL MNAME("Y" AS "A:X")', 'K=8:CALL MKILL("MEM:")', 'K=9:CALL MKILL("XYZ:A")', 'K=10:CALL MKILL(".A")', "END", last=NEXT), 7, 0),
    ("mname", prog(ON + "CALL MEMINI:" + files(4), 'K=1:CALL MNAME("Q" AS "")', 'K=2:CALL MNAME("FA"X', 'K=3:CALL MNAME("Q" AS "FA")', 'K=4:CALL MNAME("FA" AS "B"', "CALL MFILES:END", last=NEXT), 7, 0),
    ("others", prog(ON + 'CALL MEMINI(9000):K=1:BLOAD"MEM:P"', 'K=2:BSAVE"MEM:P",0,1', 'K=3:NAME"MEM:P" AS "MEM:Q"', 'K=4:KILL"MEM:P"', 'K=5:FILES"MEM:"', "K=6:PRINT DSKF(1)", "END", last=NEXT), 5, 0),
    ("texts 1", ["CLS"] + [f"ERROR {n}" for n in range(60, 67)], 2, 0), ("texts 2", ["CLS"] + [f"ERROR {n}" for n in range(67, 73)], 2, 0),
    ("text in a program", ["10 PRINT 1;:CALL MFILES", "CLS:RUN"], 2, 0),
    ("stays 1", ["CALL MEMINI", 'OPEN"MEM:A"FOR OUTPUT AS#1', 'PRINT#1,"X"', "NEW", "CLS:CALL MFILES", 'OPEN"MEM:A"FOR INPUT AS#1:?LOF(1)', "CLEAR 200,&HC000", "CALL MFILES"], 4, 0),
    ("stays 2", ["CALL MEMINI", "10 PRINT 1", "MAXFILES=0", "CLS:CALL MFILES", 'SAVE"MEM:A"', "CALL MFILES"], 4, 0),
] + [(f"width {w}", ["10 CALL MEMINI:" + files(4), "20 CLS:CALL MFILES", f"WIDTH {w}:RUN"], 5, 0) for w in (39, 38, 26, 25, 13, 12)
     ] + [("width 1", ["10 CALL MEMINI:" + files(5, ".X"), "20 CLS:CALL MFILES", "SCREEN 1:WIDTH 29:RUN"], 6, 0)]


def cart():
    """At $4010: LD HL,SLTATR / LD DE,$E000 / LD BC,64 / LDIR / RET."""
    code = bytes([0x21, 0xC9, 0xFC, 0x11, 0x00, 0xE0, 0x01, 64, 0, 0xED, 0xB0, 0xC9])
    return (b"AB\x10\x40" + bytes(12) + code).ljust(0x4000, b"\xff")


def run(job):
    """One run; when openMSX itself ended before the last case, that is said and the run done once more. A wrong answer never is."""
    machine, part = job
    for n in 1, 2:
        why, r = once(machine, part)
        if not why: break
        print(f"{machine}: {why}, {len(r)} of {len(part)} cases begun" + (": once more" if n == 1 else ""), file=sys.stderr)
    return machine, r


def once(machine, part):
    td = tempfile.mkdtemp(prefix="ramdiskplace_")
    state, out, tcl, crt = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl"), os.path.join(td, "c.rom")
    open(crt, "wb").write(cart())
    with open(tcl, "w") as f:
        f.write(f"set throttle off\nset ::f [open {{{out}}} w]\nfconfigure $::f -encoding utf-8\nset ::c {{}}\n" + omsx_repl.key_proc())
        for i in part:
            name, lines, wait, ram = CASES[i]
            ch = []
            for ln in lines:
                b = (ln + "\r").encode()
                ch += [b[k:k + 30] for k in range(0, len(b), 30)]
            f.write(f"lappend ::c {{{i} {wait} {ram} {{" + " ".join("{" + " ".join(map(str, x)) + "}" for x in ch) + "}}\n")
        f.write("""
set ::i 0
proc __put {b} { set s {}; foreach c $b { append s [format %c $c] }; __key $s }
proc __empty {} { expr {[debug read memory 0xF3F8]==[debug read memory 0xF3FA] && [debug read memory 0xF3F9]==[debug read memory 0xF3FB]} }
proc __go {k} {
  lassign [lindex $::c $::i] n wait ram keys
  if {$k >= [llength $keys]} { after time $wait __cap; return }
  if {![__empty]} { after time 0.1 "__go $k"; return }
  __put [lindex $keys $k]; after time 0.35 "__go [expr {$k+1}]" }
proc __ram {} {
  set b [debug read_block "Main RAM" 0 0x10000]
  foreach k {QZWA QZWB QZWC} { foreach r [regexp -all -inline -indices "(?:$k){3,}" $b] { if {[llength $r]==2} { lassign $r p q
    set a [expr {($p^0xC000)&0xC000 | $p&0x3FFF}]; if {$a<0x8000} { puts $::f "RAM $k [format %04X $a] [expr {$q-$p+1}]" } } } }
  foreach k {QFA QFB QFC} { set p -1; while {[set p [string first "$k        " $b [expr {$p+1}]]]>=0} {
    set a [expr {($p^0xC000)&0xC000 | $p&0x3FFF}]; if {$a<0x8000} { puts $::f "RAM $k [format %04X $a]" } } } }
proc __cap {} {
  lassign [lindex $::c $::i] n wait ram keys
  puts $::f "@@$n"; puts $::f [get_screen]; if {$ram} __ram; flush $::f
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }
  reload STATE {after time 0.2 {__go 0}} }
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\\r"}
after time 19 {savestate STATE; __go 0}
""".replace("STATE", state))
    try:
        rc = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-cart", crt, "-command", omsx_repl.RELOAD, "-command", "set renderer none; set sound_driver null", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=open(os.path.join(td, "e"), "w"), timeout=90).returncode
    except subprocess.TimeoutExpired:
        rc = "none, stopped after 90 s"
    e = [x for x in open(os.path.join(td, "e")) if x.strip() and not re.search("firmwareswitch|ALSA|sequencer", x)]
    if e: print(machine, "".join(e)[-600:], file=sys.stderr)
    r, done = {}, False
    for ln in (open(out, encoding="utf-8").read().split("\n") if os.path.exists(out) else ()):
        if ln == "@@END":
            done = True
        elif ln.startswith("@@"):
            cur = r.setdefault(CASES[int(ln[2:])][0], [])
        elif ln.strip():
            cur.append(re.sub(r"^ZB$", "Ok", ln.strip()))
    return "" if done else f"openMSX ended early (exit code {rc})", r


def measure(machines):
    n = 3                                       # each machine's cases in three runs beside each other
    res = {m: {} for m in machines}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for m, r in ex.map(run, [(m, range(k, len(CASES), n)) for m in machines for k in range(n)]): res[m].update(r)
    return res


def main():
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[1:] if check else args or REFS
    res = measure(machines)
    if not check:
        for name, *_ in CASES:
            got = [res[m].get(name) for m in machines]
            for m, g in [("all", got[0])] if all(g == got[0] for g in got) else zip(machines, got):
                print(f"== {name} | {m}")
                for ln in g or ["(nothing)"]: print("  " + ln)
        return 0
    want, cur = {}, None
    for ln in open(OUT, encoding="utf-8"):
        if ln.startswith("== "):
            name, m = ln[3:].rstrip("\n").split(" | "); cur = want.setdefault(name, {}).setdefault(m, [])
        elif ln.startswith("  ") and cur is not None:
            cur.append(ln[2:].rstrip("\n"))
    bad = 0
    for m in machines:
        k = 0
        for name, *_ in CASES:
            g, w = res[m].get(name), want[name]
            w = [w["all"]] if "all" in w else [x for r, x in w.items() if (r == DISKLESS) == ("DISK" not in m)]
            if g in w: continue
            k += 1
            print(f"{m}: {name}: differs\n  got  {g}\n  want {w[0]}")
        print(f"{'FAIL' if k else 'PASS'} {m}: {len(CASES) - k} of {len(CASES)} cases as on the references")
        bad += k
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
