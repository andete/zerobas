#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""hookregs_probe.py -- what an extension finds at BASIC's hooks: A, the flags Z and C, HL, and how often each hook is called.

    python3 probes/cartridge/hookregs_probe.py MACHINE...            for hookregs_probe.out
    python3 probes/cartridge/hookregs_probe.py --check MACHINE...    each beside the VG-8020: the calls in their order, and at the hooks of HELD also A or HL

CLEAN-ROOM: the hooks are published addresses in RAM. Read there: the registers, and the count. Nothing HL points to is read.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "hookregs_probe.out")
HOOKS = {"GONE": 0xFF43, "NEWS": 0xFF3E, "PRGE": 0xFEF8, "FRME": 0xFF66, "EVAL": 0xFF70, "NTPL": 0xFF6B, "OKNO": 0xFF75, "FING": 0xFF7A, "PTRG": 0xFFA2, "FRQI": 0xFF93,
         "FINP": 0xFF5C, "CRDO": 0xFEE9, "PRTF": 0xFF52, "COMP": 0xFF57, "SCRE": 0xFFC0, "WIDT": 0xFF84, "PLAY": 0xFFC5, "ONGO": 0xFDEA, "RETU": 0xFF4D, "CLEA": 0xFED0, "LOPD": 0xFED5,
         "NULO": 0xFE5D, "SAVE": 0xFE6C, "MERG": 0xFE67, "SAVD": 0xFE94}
# where an extension looks at the text, or at the device (C at NULO is a drive, for the makers' disk ROMs): the registers that must be the same. HL is no address of the text behind a number, on the references.
HELD = {"GONE": "A HL", "PRGE": "HL", "EVAL": "A HL", "OKNO": "HL", "FING": "HL", "PTRG": "HL", "COMP": "A HL", "WIDT": "A HL", "PLAY": "A HL", "ONGO": "A", "SCRE": "A", "LOPD": "HL", "NULO": "A F", "SAVE": "A F", "MERG": "A F", "SAVD": "A"}
# where ours is known to differ: the order of the calls, or one call less
KNOWN = {"ON 1 GOTO 9": "GONE is not called a second time, for the GOTO"}
CASES = ["A=1", "PRINT 1;2,3", "PRINT B$", "A=B", "A=-B", "A=(B)", "A=NOT B", "A=+B", "A=ERL", "A=TIME", "A=CSRLIN", "A=VARPTR(B)", "A=RND(1)", 'A$="X"', "A=LEN(B$)", "A=B(1)", "A=B+C",
         "A=1=2", "A=1 AND 2", "A=2^3", "A=2\\3", "A=B$=C$", "A$=B$+C$", 'A=VAL("&H1")', "A=&H10", "A=INT(2.5)", "A=SGN(1)", "A=ABS(1)", "A=SQR(1)", "A=ATN(1)", 'A=INSTR("A","B")',
         'A$=MID$("ABC",1)', "A$=INKEY$", "FOR I=1 TO 2:NEXT", "SWAP A,B", "POKE 40000,0", "POKE &HA000,0", "A=PEEK(40000)", "A=PEEK(1.5)", "LOCATE 1,1", "IF B THEN A=1 ELSE A=2",
         "SCREEN B", "WIDTH 30", 'PLAY"C"', "ON 1 GOTO 9", "CLEAR", "10 GOSUB 20:END|20 RETURN|RUN",
         'OPEN"GRP:"AS#1|A=LOC(1)|A=EOF(1)|CLOSE', 'SAVE"CRT:', 'LOAD"GRP:']
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::i -1; set ::log {}
proc keys {b} { set s {}; foreach c $b { append s [format %%c $c] }; __key $s }
proc hit {n} { if {$::i >= 0} { lappend ::log [format "%%s A=%%02X %%s%%s HL=%%04X" $n [reg A] [expr {[reg F] & 64 ? "z" : "-"}] [expr {[reg F] & 1 ? "c" : "-"}] [reg HL]] } }
foreach {n a} {%s} { debug set_bp $a {} "hit $n" }
proc go {k} { set c [lindex $::c $::i]; if {$k == 0} { set ::log {} }
  if {$k >= [llength $c]} { puts $::f [join $::log "; "]; incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}}; return }
  keys [lindex $c $k]; after time 1.2 "go [expr {$k + 1}]" }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\r"}
after time 19 {savestate %s; set ::i 0; go 0}
"""


def run(machine):
    td = tempfile.mkdtemp(prefix="hookregs_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for case in CASES: f.write("lappend ::c {" + " ".join("{" + " ".join(str(b) for b in (x + "\r").encode()) + "}" for x in case.split("|")) + "}\n")
        f.write(TCL % (out, " ".join(f"{n} {a}" for n, a in HOOKS.items()), st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 120)
    return [x.rstrip("\n").split("; ") for x in text.splitlines()]


def held(calls, midi):
    r = []
    for c in calls:
        n, a, fl, hl = c.split(" ")
        if midi and n in ("OKNO", "FRQI"): continue          # MSX-MIDI's hooks there: the FS-A1GT's BASIC does not call them
        want = HELD.get(n, "")
        r.append(n + (" " + a if "A" in want.split() else "") + (" " + fl if "F" in want.split() else "") + (" " + hl if "HL" in want.split() and int(hl[3:], 16) >= 0x8000 else ""))
    return r


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(4) as ex: res = dict(zip(machines, ex.map(run, machines)))
    if not check:
        print("# command: python3 probes/cartridge/hookregs_probe.py " + " ".join(machines))
        for m in machines:
            print(f"== {m}")
            for case, calls in zip(CASES, res[m], strict=True): print(f"{case}\n     => {'; '.join(calls)}")
        sys.exit(0)
    ref = re.findall(r"     => (.*)", open(OUT).read().split("== Philips_VG_8020\n")[1].split("\n== ")[0])
    bad = 0
    for m in machines:
        k, midi = 0, "MSXTR" in m or "GT" in m
        for case, w, g in zip(CASES, ref, res[m], strict=True):
            w, g = held(w.split("; "), midi), held(g, midi)
            if w != g and case in KNOWN and m.startswith("zerobas"): print(f"   {m}: {case}: known, {KNOWN[case]}")
            elif w != g: k += 1; print(f"   {m}: {case}\n     want {w}\n     got  {g}")
        print(f"{m}: {len(CASES)} lines beside the VG-8020, {k} different")
        bad += k
    sys.exit(1 if bad else 0)
