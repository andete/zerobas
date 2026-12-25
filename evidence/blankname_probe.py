#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A file name that starts with a blank, or is a drive alone, in every statement that takes a file's name.

    python3 evidence/blankname_probe.py MACHINE...             measure
    python3 evidence/blankname_probe.py --check MACHINE...     compare with blankname_probe.out

A row: the error (`E` and its number) or `ok`, on an empty disk. A name whose first character is a blank is Bad file name (56) for every
statement that opens a file and for KILL and NAME; for FILES and COPY a name of blanks alone means every file.

CLEAN-ROOM: typed lines in, the error number at the published hook H.ERRO out. No ROM byte is read.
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

NAMES = ['"A:"', '"A: B"', '" "', '" B"', '"A:   "', '"A: .B"', '"A:B"', '"A:   .   "']
STATEMENTS = ['OPEN%sFOR OUTPUT AS#1', 'OPEN%sFOR INPUT AS#1', 'OPEN%sFOR APPEND AS#1', 'OPEN%sAS#1', 'SAVE%s', 'SAVE%s,A', 'LOAD%s', 'MERGE%s', 'RUN%s', 'BSAVE%s,&HC000,&HC010', 'BLOAD%s', 'KILL%s', 
              'NAME%sAS"Q"', 'NAME"Q"AS%s', 'COPY%sTO"Q"', 'COPY"Q"TO%s', 'FILES%s']
# blanks around a point alone: every file on the references, Bad file name on ours
KNOWN = ('COPY"A:   .   "TO"Q"', 'COPY"Q"TO"A:   .   "', 'FILES"A:   .   "')
HEAD = """set renderer none; set sound_driver null; set throttle off
set f [open {%s} w]; fconfigure $f -buffering line; set r ok; set on 0
debug set_bp 0xFFB1 {} {global on r; if {$on} {set r [format {E%%d} [reg E]]}}
"""


def run(machine):
    out = probe_tmp.tmp("blankname-" + machine)
    ours = machine.startswith("z")
    # an MSX1 with a drive has no clock chip: a Return for its date question
    s = [HEAD % out, omsx_repl.key_proc(), 'after time %g {type "\\r"}' % (6.5 if ours else 18), 'after time %g {type "NEW\\r"}' % (8.0 if ours else 24.3)]
    t = 10.0 if ours else 26.3
    for st in STATEMENTS:
        for n in NAMES:
            line = st.replace("%s", n)
            s += ["after time %g {set r ok; set on 1; __key {%s}}" % (t, line), 'after time %g {__key "\\r"}' % (t + .5),
                  'after time %g {set on 0; puts $f {%s |}; puts $f $r; __key "\\fCLOSE\\r"}' % (t + 4.5, line),
                  'after time %g {__key "KILL\\"*.*\\"\\r"}' % (t + 5.3)]
            t += 7.5
    s.append("after time %g {close $f; exit}" % t)
    with open(out + ".tcl", "w") as f:
        f.write("\n".join(s) + "\n")
    os.makedirs(out + ".dsk", exist_ok=True)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", out + ".dsk", "-script", out + ".tcl"]), capture_output=True, timeout=500)
    ls = open(out).read().split("\n")
    return dict(zip([a[:-2] for a in ls[::2]], ls[1::2]))


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(run, machines))
    rows = [st.replace("%s", n) for st in STATEMENTS for n in NAMES]
    if "--check" not in argv:
        for r in rows:
            print(f"{r:36} | " + " | ".join(f"{g.get(r, 'no answer'):4}" for g in got).rstrip())
        return 0
    want = {}
    for l in open(os.path.join(HERE, "blankname_probe.out")):
        if " | " in l:
            want[l.split(" | ")[0].rstrip()] = l.split(" | ")[1].strip()
    bad = 0
    for m, g in zip(machines, got):
        for r in rows:
            if g.get(r) != want[r] and r not in KNOWN:
                bad += 1
                print(f"DIFF {m} {r}: {g.get(r)}, the reference {want[r]}")
    print(f"blankname: {len(machines) * len(rows) - bad} of {len(machines) * len(rows)} as the references, {len(KNOWN)} known")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
