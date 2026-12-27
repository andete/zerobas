# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CALL FORMAT with CTRL held at power-on (one drive letter): the screen after `b` and `a` are typed at its first question.
Run: python3 evidence/format_onedrive.py MACHINE...
CLEAN-ROOM: a black box; the screen is read.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

TYPED = (17, "\\r"), (20, "SCREEN 0\\r"), (22, "CALL FORMAT\\r"), (26, "b\\r"), (30, "a\\r")
print("# command: python3 evidence/format_onedrive.py " + " ".join(sys.argv[1:]))
for m in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as td:
        out, tcl, dsk = (os.path.join(td, x) for x in ("o", "t", "a.dsk"))
        open(dsk, "wb").write(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
        s = "set renderer none\nset sound_driver null\nset throttle off\n" + omsx_repl.key_proc()
        s += "diska {%s}\nkeymatrixdown 6 2\nafter time 14 { keymatrixup 6 2 }\n" % dsk
        s += "".join('after time %d { __key "%s" }\n' % x for x in TYPED)
        s += "after time 34 { set f [open {%s} w]; puts $f [get_screen]; close $f; exit }\n" % out
        open(tcl, "w").write(s)
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        print("== " + m)
        for x in open(out, encoding="latin1"):
            if x.strip() and not x.strip().startswith("color"):
                print("| " + x.strip())
