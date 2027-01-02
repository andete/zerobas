#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CLOAD and CLOAD? at their edges: a program that has run its GOTOs, a program with more or fewer lines than the
tape's, text behind the name, a load broken with Ctrl-STOP halfway and what is left of both programs.
Each machine reads a tape it wrote itself; what it prints is compared.

CLEAN-ROOM: the characters the machine prints (register A at hook H.CHPU, $FDA4). Nothing of a ROM is read.

    python3 probes/tape/tapeload_probe.py [MACHINE ...]      (default: Philips_VG_8020 Philips_NMS_8250)
    python3 probes/tape/tapeload_probe.py --check MACHINE    MACHINE against this file's .out: as one of the references
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

VT = "PRINT PEEK(&HF6C2)+256*PEEK(&HF6C3)"        # VARTAB
GOTO = ["10 GOTO 20", "20 A=1"]
# Never a LIST after a load that broke or whose end is in doubt: it follows a link out of the program and prints what
# lies there, a ROM too. Those cases read cells of the program area in RAM.
# name: (lines before the tape is written, lines after it is rewound; `!` = Ctrl-STOP pressed 9 s after it was typed)
CASES = {
    "verify the same": (GOTO, ["CLOAD?"]),
    "verify after RUN": (GOTO, ["RUN", "CLOAD?", "LIST"]),
    "verify after RUN, saved after RUN": (GOTO + ["RUN"], ["RUN", "CLOAD?"]),
    "verify, memory longer": (GOTO, ["30 B=2", "CLOAD?", "LIST"]),
    "verify, memory shorter": (GOTO, ["20", "CLOAD?", "LIST"]),
    "verify, one byte": (GOTO, ["20 A=2", "CLOAD?\"X\"", "LIST"]),
    "text behind the name": (GOTO, ["NEW", "CLOAD\"X\",1", "LIST"]),
    "a colon behind the name": (GOTO, ["NEW", "CLOAD\"X\":PRINT 7", "LIST"]),
    "a colon, no name": (GOTO, ["NEW", "CLOAD:PRINT 7", "LIST"]),
    "variables": (GOTO, ["Q=5", "CLOAD", "PRINT Q", "LIST"]),
    "verify keeps variables": (GOTO, ["Q=5", "CLOAD?", "PRINT Q"]),
    "from a program": (GOTO, ["NEW", "7 CLOAD:PRINT 7", "RUN", "LIST"]),
    "verify from a program": (GOTO, ["NEW", "7 CLOAD?:PRINT 7", "RUN", "LIST"]),
    "a trap": (GOTO, ["NEW", "6 ON ERROR GOTO 9", "7 CLOAD?:PRINT 7", "8 END", "9 PRINT ERR;ERL", "RUN"]),
    "broken in the search": (GOTO, ["NEW", "10 REM OLD", "CLOAD\"Y\"!", "LIST"]),
    "broken in the data": (["10 REM " + "A" * 200, "20 REM " + "B" * 200, "30 REM " + "C" * 200, "40 REM " + "D" * 200],
                           ["NEW", "1 REM OLD", "CLOAD!", "PRINT PEEK(&H8005);PEEK(&H8006)", VT]),
    "a zero in a constant at the end": (["10 A=&H0"], ["NEW", "CLOAD", "LIST", VT, "B=5:PRINT B"]),
}


def run(a):
    m, name = a
    before, after = CASES[name]
    d = tempfile.mkdtemp()
    out, wav = os.path.join(d, "o"), os.path.join(d, "t.wav")
    s = ["set renderer none; set throttle off; set save_settings_on_exit false",
         "set f [open {%s} w]; fconfigure $f -buffering line; set on 0" % out, omsx_repl.key_proc(),
         "debug set_bp 0xFDA4 {} {if {$on} {puts -nonewline $f [format %02X [reg A]]}}",
         "after time 2 {cassetteplayer new {%s}}" % wav]
    t = 8.0 if m.startswith("zerobas") else 24.0

    def key(x, wait):
        nonlocal t
        while x:
            s.append("after time %g {__key {%s}}" % (t, x[:36]))
            x, t = x[36:], t + 1.0
        s.append('after time %g {__key "\\r"}' % t)
        t += wait
    for ln in before:
        key(ln, 1)
    key('CSAVE"X"', 14)
    s.append("after time %g {cassetteplayer insert {%s}; cassetteplayer rewind; cassetteplayer play; set on 1}" % (t, wav))
    t += 1
    for ln in after:
        stop = ln.endswith("!")
        key(ln.rstrip("!"), 9 if stop else 16 if "CLOAD" in ln and not ln[0].isdigit() or ln == "RUN" else 1.5)
        if stop:
            s.append("after time %g {keymatrixdown 6 2; keymatrixdown 7 16}" % t)
            s.append("after time %g {keymatrixup 6 2; keymatrixup 7 16}" % (t + 1))
            t += 3
    s.append("after time %g {exit}" % t)
    open(os.path.join(d, "s.tcl"), "w").write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", os.path.join(d, "s.tcl")]), capture_output=True, timeout=300)
    w = bytes.fromhex(open(out).read()).decode("latin-1")
    w = re.sub(r"\x1b[YKx-y].{0,2}", "", w, flags=re.S).replace("\x07", "").replace("ZB\r\n", "Ok\r\n")
    # the echo of a typed line ends in LF CR on the references and in nothing on ours
    return " / ".join(x.strip() for x in re.split(r"[\r\n]+", w) if x.strip())


def table(ms):
    jobs = [(m, c) for c in CASES for m in ms]
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    return {c: [got[m, c] for m in ms] for c in CASES}


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = {ln.split("\t")[0]: ln.rstrip("\n").split("\t")[1:] for ln in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "tapeload_probe.out")) if "\t" in ln}
        got = table([a[1]])

        def flat(x):
            return re.sub(r"[\s/]", "", x)
        bad = [c for c in CASES if flat(got[c][0]) not in [flat(x) for x in want.get(c, [])]]
        for c in bad:
            print(f"  DIFF {c}\n    reference {want.get(c)}\n    {a[1]} {got[c][0]}")
        print(f"RESULT: {len(CASES)} cases, {len(bad)} different" + ("" if bad else " -- PASS"))
        return 1 if bad else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 probes/tape/tapeload_probe.py " + " ".join(ms))
    for c, x in table(ms).items():
        print("\t".join([c] + (x[:1] if len(set(x)) == 1 else x)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
