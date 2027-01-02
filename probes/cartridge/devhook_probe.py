#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""devhook_probe.py -- H.GEND ($FEC6), BASIC's hook for a file on GRP:, CRT: or LPT:, and H.SCNE ($FF98), RENUM's for each item of
a line: when they are called and with what, and what BASIC does when an extension takes the call.

    python3 probes/cartridge/devhook_probe.py REFERENCE...            for devhook_probe.out
    python3 probes/cartridge/devhook_probe.py --check MACHINE...      beside the recorded ones: MSX1 the VG-8020's, others the NMS 8250's

The extensions are a few bytes of our own at $C000. CLEAN-ROOM: typed lines and our own code in RAM go in; registers at the two
hooks and the text screen come out. HL at H.SCNE is not noted for a number: it is the address of a ROM cell then.
"""
import concurrent.futures
import os
import re
import sys
import tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "devhook_probe.out")
G, S = 0xFEC6, 0xFF98
KINDS = {
    "-": (G, ""),
    "star": (G, "FE 06 C0 3E 2A CD A2 00 F1 C9"),                          # a byte out: prints `*` for it
    "eat": (G, "FE 06 C0 F1 C9"),                                          # a byte out: nothing
    "open": (G, "B7 C0 73 22 64 F8 F1 C9"),                                # OPEN: sets the mode and PTRFIL itself
    "nomode": (G, "B7 C0 F1 C9"),                                          # OPEN: takes it and sets nothing
    "close": (G, "FE 02 C0 F1 C9"),
    "get": (G, "FE 04 C0 F1 EB C9"),                                       # GET and PUT: HL = the text
    "byte": (G, "FE 08 C0 F1 3E 5A B7 C9"),                                # a byte in: `Z`
    "end": (G, "FE 08 C0 F1 37 C9"),                                       # a byte in: the end
    "value": (G, "FE 0A D8 21 D2 04 22 F8 F7 3E 02 32 63 F6 F1 C9"),       # LOC .. FPOS: 1234
    "stop at A": (S, "FE 41 C0 F1 C9"), "stop at B": (S, "FE 42 C0 F1 C9"),
    "no number": (S, "FE 0E C0 3E 20 C9"), "over the rest": (S, "FE 41 C0 23 23 23 23 C9"),
    "registers": (S, "01 00 00 C9"), "line 0": (S, "11 00 00 C9"),
}
P = ["10 GOTO 20", "20 A=1:PRINT 5:GOTO 10:B=2:GOTO 30", "30 GOTO 10:GOTO 20"]
C = 'OPEN"CRT:"AS#1:'
CASES = [
    ("-", [C + 'PRINT#1,"AB"', "CLOSE"]), ("-", ['OPEN"LPT:"FOR OUTPUT AS#1:PRINT#1,"A":CLOSE']),
    ("-", ['10 SCREEN 2:OPEN"GRP:"AS#1:PRINT#1,"A":CLOSE:SCREEN 0', "RUN"]),
    ("-", [C + 'PRINT#1,1;TAB(9);2,3;:CLOSE']), ("-", [C + 'PRINT#1,USING"##";5']), ("-", ['LPRINT"A"']),
    ("-", ['OPEN"CRT:"FOR INPUT AS#1']), ("-", ['OPEN"GRP:"FOR APPEND AS#1']), ("-", ['SAVE"CRT:X"']), ("-", ["10 A=1", 'SAVE"CRT:"']),
    ("-", ['LOAD"CRT:"']), ("-", ['MERGE"LPT:"']), ("-", [C + "GET#1"]), ("-", [C + "PUT#1,3"]), ("-", [C + "PRINT LOC(1)"]),
    ("-", [C + "PRINT LOF(1)"]), ("-", [C + "PRINT EOF(1)"]), ("-", [C + "PRINT FPOS(1)"]), ("-", [C + "A$=INPUT$(1,1)"]),
    ("-", [C + "INPUT#1,A"]), ("-", [C + "LINE INPUT#1,A$"]), ("-", [C + "NEW"]), ("-", [C + "END"]), ("-", [C + "MAXFILES=2"]), ("-", ["10 A=1", 'OPEN"CRT:"AS#1', "RUN"]),
    ("star", [C + 'PRINT#1,"AB";:PRINT 5']), ("eat", [C + 'PRINT#1,"AB":PRINT 5']), ("eat", ['OPEN"LPT:"AS#1:PRINT#1,"AB":PRINT 5']),
    ("open", [C + 'PRINT#1,"AB"']), ("nomode", [C + 'PRINT#1,"AB"']), ("open", ['OPEN"CRT:"FOR INPUT AS#1:PRINT 5']), ("close", [C + "CLOSE:PRINT 5", C + "PRINT 6"]),
    ("get", [C + "GET#1:PRINT 5"]), ("get", [C + "PUT#1:PRINT 5"]), ("byte", [C + "PRINT INPUT$(3,1);5"]), ("end", [C + "PRINT INPUT$(3,1);5"]),
    ("value", [C + "PRINT LOC(1);LOF(1);EOF(1);FPOS(1)"]), ("value", [C + "A=LOC(1)*2:PRINT A"]),
    ("-", [*P, "RENUM 100", "LIST"]), ("-", ['10 IF A THEN 20 ELSE 30:PRINT "X Y":REM Z Q', "20 ON A GOTO 10 , 20", "30 DATA 1,B:RESTORE 10", "RENUM"]),
    ("-", ["10 GOTO 20", "20 A=1", "RUN", "RENUM"]), ("-", ["10 GOTO 20", "20 A=1", "RUN", "LIST"]), ("-", ["10 GOTO 99:A=1.5:B=3E9:C#=1#:D=&HA:E=300", "RENUM"]),
    *((k, [*P, "RENUM 100", "LIST"]) for k in list(KINDS)[-6:-1]), ("line 0", ["10 GOTO 99", "RENUM"]),
]
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::on 0; set ::log {}
proc bytes {a s} { foreach b $s { debug write memory $a [expr 0x$b]; incr a } }
proc keys {b} { set s {}; foreach c $b { append s [format %%c $c] }; __key $s }
debug set_bp 0xFEC6 {$::on} { set a [reg A]; set r $a
  if {$a == 6} { append r :[format %%02X [reg C]] }; if {$a == 4} { append r :[format %%02X [reg B]] }
  if {$a == 0} { append r :[format %%02X%%02X [reg D] [reg E]] }; if {[reg HL] != [peek16 0xF864] && $a in {2 6 8}} { append r ? }; lappend ::log $r }
debug set_bp 0xFF98 {$::on} { set h [reg HL]; lappend ::log "[format %%02X [reg A]][expr {[reg A] >= 32 ? [format @%%04X $h] : {}}]/[reg DE]" }
set ::i 0
proc go {k} { set c [lindex $::c $::i]
  if {$k == 0} { set ::on 1; set ::log {}; if {[llength [lindex $c 1]]} { bytes 0xC000 [lindex $c 1]; bytes [lindex $c 0] {C3 00 C0} } }
  if {$k >= [llength $c] - 2} { after time 1.5 cap; return }
  keys [lindex $c [expr {$k + 2}]]; after time 0.9 "go [expr {$k + 1}]" }
proc cap {} { set ::on 0; puts $::f "@@$::i"; puts $::f [join $::log { }]; puts $::f [get_screen]; incr ::i
  if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\r"}
after time 19 {savestate %s; go 0}
"""


def parts(line):
    b = (line + "\r").encode()
    return [b[i:i + 36] for i in range(0, len(b), 36)]


def run(machine):
    td = tempfile.mkdtemp(prefix="devhook_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for kind, lines in CASES:
            a, code = KINDS[kind]
            f.write("lappend ::c {" + f"{a} {{{code}}} " + " ".join("{" + " ".join(str(b) for b in p) + "}" for x in lines for p in parts(x)) + "}\n")
        f.write(TCL % (out, st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 140)
    got = []
    for block in re.split(r"@@\d+\n", text)[1:]:
        log, *scr = block.split("\n")
        got.append((log, " / ".join(x.strip() for x in scr if x.strip() and "@@" not in x)))
    return got


def rows(machine):
    return [f"{k} {' | '.join(ls)}\n     calls {g[0] or 'none'}\n     => {g[1]}" for (k, ls), g in zip(CASES, run(machine), strict=True)]


if __name__ == "__main__":
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if not a.startswith("-")] or ["zerobas_MSX1_EU", "zerobas_MSX2_EU"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(machines, ex.map(rows, machines)))
    if not check:
        print("# command: python3 probes/cartridge/devhook_probe.py " + " ".join(machines))
        for m in machines:
            print(f"== {m}\n" + "\n".join(res[m]))
        sys.exit(0)
    want = {b.split("\n", 1)[0]: b.split("\n", 1)[1].strip("\n") for b in open(OUT).read().split("== ")[1:]}
    bad = 0
    for m in machines:
        vg, nms = (re.split(r"\n(?! )", want[r]) for r in ("Philips_VG_8020", "Philips_NMS_8250"))
        # where TAB counts from in a file differs from reference to reference (devtab_probe.out): ours is the VG-8020's everywhere
        w = [a if "MSX1" in m or "TAB(" in a else b for a, b in zip(vg, nms, strict=True)]
        diff = [(a, b) for a, b in zip(w, res[m], strict=True) if a != b]
        bad += len(diff)
        print(f"{m}: {len(w) - len(diff)} of {len(w)} cases as on the reference")
        for a, b in diff:
            print(f"   {a}\n   ours:\n{b.split(chr(10), 1)[1]}")
    print("FAIL" if bad else "PASS")
    sys.exit(1 if bad else 0)
