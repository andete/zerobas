#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When an error or a break goes to a new line: the bytes to the screen and the hooks between them, after output that has ended in mid-line.

CLEAN-ROOM: the characters at CHPUT's hook and which published hooks are called. No ROM byte is read.

    python3 evidence/freshline_probe.py [MACHINE ...]    (default: Philips_VG_8020 Philips_NMS_8250)
    python3 evidence/freshline_probe.py --check MACHINE  the new line and the hooks against this file's .out
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

CASES = ['ERROR5', 'PRINT"A";:ERROR5', 'PRINT"A";:STOP', 'PRINT"A";:CLS:ERROR5', 'LOCATE5,5:ERROR5', 'PRINT"A";:LOCATE0:ERROR5',
         'PRINT"A";:POKE&HF661,0:ERROR5', 'POKE&HF661,3:ERROR5', 'PRINT"A";:SCREEN0:ERROR5', 'PRINT"A";:POKE&HF661,0:STOP', 'POKE&HF661,3:STOP']
HOOKS = {"ERRP": 0xFEFD, "ERRF": 0xFF02}


def one(a):
    m, case = a
    d = tempfile.mkdtemp()
    out, t = os.path.join(d, "o"), 8.0 if m.startswith("zerobas") else 22.0
    s = ["set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false",
         "set f [open {%s} w]; fconfigure $f -buffering line; set on 0" % out, omsx_repl.key_proc(),
         'debug set_bp 0xFDA4 {} {if {$on} {puts -nonewline $f [format "%02X" [reg A]]}}']
    s += ["debug set_bp 0x%04X {} {if {$on} {puts -nonewline $f [%s]}}" % (v, "list <%s>" % k) for k, v in HOOKS.items()]
    s += ['after time %g {__key {10 %s}}' % (t, case), 'after time %g {__key "\\r"}' % (t + 1), 'after time %g {__key "RUN"}' % (t + 1.5),
          'after time %g {set on 1; __key "\\r"}' % (t + 2), "after time %g {exit}" % (t + 4)]
    open(os.path.join(d, "t.tcl"), "w").write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", os.path.join(d, "t.tcl")]), capture_output=True, timeout=200)
    w = open(out).read().replace("<", " <").replace(">", "> ")
    w = "".join(x if x.startswith("<") else bytes.fromhex(x).decode("latin-1") for x in w.split())
    w = re.sub(r"\x1b[xy].", "", re.sub(r"\x1b[Kk]", "", re.sub(r"\x1bY..", "@", w)))
    return w.replace("\r\n", "/").replace("\n\r", "").replace("\x07", "*").replace("\x0c", "^")


def read(m):
    with ThreadPoolExecutor(5) as ex:
        return dict(zip(CASES, ex.map(one, [(m, c) for c in CASES])))


def key(w):
    """whether a new line came, and where among the hooks (the beep's place and the prompt differ between the machines)"""
    g = re.search(r"(/?)((?:<ERRP>)?)(/?)<ERRF>(/?)", w)
    return g.groups() if g and " in 10/" in w else w


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = dict(ln.rstrip("\n").split("\t")[:2] for ln in open(__file__[:-3] + ".out") if "\t" in ln)
        got = read(a[1])
        bad = [c for c in CASES if key(got[c]) != key(want[c]) or isinstance(key(got[c]), str)]
        for c in bad:
            print(f"  DIFF {c}: reference {want[c]!r}, {a[1]} {got[c]!r}")
        print(f"RESULT: {len(CASES)} cases, {len(bad)} different" + ("" if bad else " -- PASS"))
        return 1 if bad else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 evidence/freshline_probe.py " + " ".join(ms))
    print("# / a new line, * the beep, ^ CLS, @ a cursor move, <ERRP> <ERRF> the hooks; a column per machine: " + " ".join(ms))
    got = [read(m) for m in ms]
    for c in CASES:
        print("\t".join([c] + [g[c] for g in got]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
