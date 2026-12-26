#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""hookadd_probe.py -- an extension that adds statements and operands through their hooks, and what BASIC does with its answer.

    python3 evidence/hookadd_probe.py REFERENCE...            the screens, for hookadd_probe.out
    python3 evidence/hookadd_probe.py --check MACHINE...      each machine's screens beside the recorded ones: MSX1 the VG-8020's, others the NMS 8250's

A few bytes of our own at $C000 take the hooks H.CMD ($FE0D), H.IPL ($FE03), H.SETS ($FDF4) and H.ATTR ($FE1C); in the cases
with `e` H.EVAL ($FF70) for the word ATTR$, and with `b` H.GONE ($FF43) for a statement that begins with `!`. For a statement they drop the word on
the stack, print `*`, skip to the end of the statement and return; for ATTR$ they drop the word, put 1234 or "XYZ" in DAC with its type in VALTYP, step HL over the word (it is on it), and
return. In the cases with `g` the statement reads a number with BASIC's GETBYT ($521C) and prints it as a letter. The cases with `-` leave the hooks alone. CLEAN-ROOM: typed lines and our own code in RAM go in, the text screen comes out.
"""
import concurrent.futures, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "hookadd_probe.out")
STMT = "F1 E5 3E 2A CD A2 00 E1 7E B7 C8 FE 3A C8 23 18 F7"                    # pop af; `*`; to the end of the statement; ret
NUMBER = "F1 E5 21 D2 04 22 F8 F7 3E 02 32 63 F6 E1 23 C9"                     # pop af; DAC+2 = 1234, VALTYP = 2; ret
STRING = "F1 E5 21 A0 C0 22 F8 F7 3E 03 32 63 F6 E1 23 C9"                     # pop af; DAC+2 = the descriptor at $C0A0, VALTYP = 3; ret
BYTE = "F1 CD 1C 52 E5 C6 40 CD A2 00 E1 C9"                                    # pop af; GETBYT ($521C); print it as a letter; ret
XYZ = "03 A3 C0 58 59 5A"
OPERAND = "FE E9 C0 " + NUMBER                                                  # H.EVAL: only the word ATTR$ ($E9) is ours
BANG = "FE 21 C0 " + STMT                             # H.GONE: only a statement that begins with `!`
CASES = [("n", ["CMD"]), ("n", ["CMD X,1:PRINT 5"]), ("n", ["10 CMD X:PRINT 5", "20 IPL B:IPL", "RUN"]), ("n", ["IF 1 THEN CMD A:IPL B"]),
         ("n", ["SET"]), ("n", ["SET X:PRINT 5"]), ("n", ["SET BEEP 1,1:PRINT 5"]), ("n", ["10 FOR I=1 TO 3:SET I:CMD:NEXT", "RUN"]),
         ("n", ["PRINT ATTR$;5"]), ("n", ["A=ATTR$+1:PRINT A"]), ("n", ["PRINT 2*(ATTR$-1)"]), ("n", ["A$=ATTR$"]),
         ("s", ['PRINT ATTR$;"Q"']), ("s", ["A$=ATTR$:PRINT A$"]), ("s", ['PRINT "A"+ATTR$+"B"']), ("s", ["PRINT LEN(ATTR$)"]), ("s", ["A=ATTR$"]),
         ("g", ["CMD 3:PRINT 5"]), ("g", ["A=2:SET A+1:IPL &H4"]), ("g", ["10 CMD 5", "20 IPL 2+3:PRINT 5", "RUN"]), ("g", ["CMD"]), ("g", ["CMD 1,2"]), ("g", ["CMD 300"]),
         ("e", ["PRINT ATTR$;5"]), ("e", ["A=1+ATTR$*2:PRINT A"]), ("e", ["PRINT -ATTR$;NOT ATTR$"]), ("e", ["PRINT INT(ATTR$/5);(ATTR$)"]), ("e", ["PRINT LEN(STR$(ATTR$))"]),
         ("e", ["10 FOR I=ATTR$TO ATTR$+1:PRINT I:NEXT", "RUN"]), ("e", ["IF ATTR$=1234 THEN PRINT 5"]), ("e", ["DIM A(ATTR$):A(ATTR$)=7:PRINT A(1234)"]),
         ("b", ["!X:PRINT 5"]), ("b", ["10 !:!A,B:PRINT 5", "20 IF 1 THEN !", "RUN"]), ("b", ["PRINT 5:!"]), ("-", ["!X"]),
         ("-", ["CMD"]), ("-", ["IPL X"]), ("-", ["PRINT ATTR$"]), ("-", ["SET X"])]
TCL = r"""
set throttle off
set ::f [open {%s} w]
proc bytes {a s} { foreach b $s { debug write memory $a [expr 0x$b]; incr a } }
proc keys {b} { set s {}; foreach c $b { append s [format %%c $c] }; __key $s }
proc extension {kind} { if {$kind eq "-"} return
  bytes 0xC000 {%s}; bytes 0xC040 {%s}; bytes 0xC0A0 {%s}
  foreach a {0xFE0D 0xFE03 0xFDF4} { bytes $a {C3 00 C0} }; bytes 0xFE1C {C3 40 C0} }
set ::i 0
proc go {k} { set c [lindex $::c $::i]; if {$k == 0} { extension [lindex $c 0] }
  if {$k >= [llength $c] - 1} { after time 1.5 cap; return }
  keys [lindex $c [expr {$k + 1}]]; after time 0.9 "go [expr {$k + 1}]" }
proc cap {} { puts $::f "@@$::i"; puts $::f [get_screen]; incr ::i; if {$::i >= [llength $::c]} { close $::f; exit }; loadstate %s; after time 0.2 {go 0} }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\r"}
after time 19 {savestate %s; go 0}
"""


def run(machine):
    td = tempfile.mkdtemp(prefix="hookadd_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for kind, lines in CASES:
            f.write("lappend ::c {" + kind + " " + " ".join("{" + " ".join(str(b) for b in (x + "\r").encode()) + "}" for x in lines) + "}\n")
        f.write(TCL % (out, STMT, NUMBER, XYZ, st, st))
        f.write("rename extension ext_all\nproc extension {kind} { ext_all $kind; if {$kind eq \"s\"} { bytes 0xC040 {" + STRING + "} }; if {$kind eq \"g\"} { bytes 0xC000 {" + BYTE + "} }\n"
                "  if {$kind eq \"e\"} { bytes 0xC040 {" + OPERAND + "}; bytes 0xFF70 {C3 40 C0} }; if {$kind eq \"b\"} { bytes 0xC000 {" + BANG + "}; bytes 0xFF43 {C3 00 C0} } }\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    got = []
    for block in re.split(r"@@\d+\n", open(out).read())[1:]:
        lines = [x.strip() for x in block.split("\n") if x.strip()]
        got.append(" / ".join("Ok" if x == "ZB" else x for x in lines))
    return got


def rows(machine):
    return [f"{k} {' | '.join(ls)}\n     => {g}" for (k, ls), g in zip(CASES, run(machine), strict=True)]


if __name__ == "__main__":
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(machines, ex.map(rows, machines)))
    if not check:
        print("# command: python3 evidence/hookadd_probe.py " + " ".join(machines))
        for m in machines:
            print(f"== {m}\n" + "\n".join(res[m]))
        sys.exit(0)
    want = {b.split("\n", 1)[0]: b.split("\n", 1)[1].strip("\n") for b in open(OUT).read().split("== ")[1:]}
    bad = 0
    for m in machines:
        ref = "Philips_VG_8020" if "MSX1" in m else "Philips_NMS_8250"
        w = [r for r in re.split(r"\n(?=[nsgeb-] )", want[ref])]
        diff = [(a, b) for a, b in zip(w, res[m], strict=True) if a != b]
        bad += len(diff)
        print(f"{m}: {len(w)} cases beside the {ref}, {len(diff)} different")
        for a, b in diff:
            print(f"   {a}\n   ours => {b.split('=> ', 1)[1]}")
    sys.exit(1 if bad else 0)
