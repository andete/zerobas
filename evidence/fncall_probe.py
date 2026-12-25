#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How a call of a DEF FN function keeps its arguments: every write to the published cells for it, in order, with the stack's depth.

CLEAN-ROOM: writes to work-area RAM ($F6E4-$F7BB: PRMSTK, PRMLEN, PARM1, PRMPRV, PRMLN2, PARM2, PRMFLG, ARYTA2, NOFUNS, TEMP9, FUNACT)
and SP. No ROM byte is read, no address in a ROM is noted.

    python3 evidence/fncall_probe.py [MACHINE ...]       (default: Philips_VG_8020 Philips_NMS_8250)
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

CASES = ["DEFFNA(X)=X+1:POKE&HE000,1:Y=FNA(3)", "DEFFNA(X)=X+1:X=9:POKE&HE000,1:Y=FNA(X)", "DEFFNA=7:POKE&HE000,1:Y=FNA",
         "DEFFNA(X%,Y#)=X%+Y#:POKE&HE000,1:Y=FNA(3,4)", "DEFFNA$(X$)=X$+B$:POKE&HE000,1:Y$=FNA$(\"AB\")",
         "DEFFNA(X)=X+1:DEFFNB(Z)=FNA(Z+1)+Z:POKE&HE000,1:Y=FNB(3)", "DEFFNA(X)=X+1:POKE&HE000,1:Y=FNA(FNA(3))",
         "DEFFNA(X)=X+B(0):B(0)=2:POKE&HE000,1:Y=FNA(3)", "DEFFNA(X)=1/X:POKE&HE000,1:Y=FNA(0)"]
CELLS = {0xF6E4: "PRMSTK", 0xF6E6: "PRMLEN", 0xF6E8: "PARM1", 0xF74C: "PRMPRV", 0xF74E: "PRMLN2", 0xF750: "PARM2", 0xF7B4: "PRMFLG",
         0xF7B5: "ARYTA2", 0xF7B7: "NOFUNS", 0xF7B8: "TEMP9", 0xF7BA: "FUNACT", 0xF7BC: "end"}


def name(a):
    b = max(x for x in CELLS if x <= a)
    return CELLS[b] + (f"+{a - b}" if a - b else "")


def one(a, first=0xF6E4, last=0xF7BB):
    m, case = a[:2]
    first, last = a[2:] or (first, last)
    d = tempfile.mkdtemp()
    out, t = os.path.join(d, "o"), 8.0 if m.startswith("zerobas") else 22.0
    s = ["set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false",
         "set f [open {%s} w]; fconfigure $f -buffering line; set on 0; set s0 0; set go 0" % out, omsx_repl.key_proc(),
         "debug set_watchpoint write_mem 0xE000 {} {if {$go} {set on 1; set s0 [peek16 0xF6B1]}}",
         "debug set_watchpoint write_mem {%d %d} {} {if {$on} {puts $f [format {%%X %%X %%d} $::wp_last_address $::wp_last_value"
         " [expr {$s0 - [reg SP]}]]}}" % (first, last)]
    line = "10 " + case + ":END"
    for i in range(0, len(line), 36):
        s.append("after time %g {__key {%s}}" % (t, line[i:i + 36]))
        t += .6
    s += ['after time %g {__key "\\r"}' % t, 'after time %g {set go 1; __key "RUN\\r"}' % (t + .6), "after time %g {exit}" % (t + 2.5)]
    open(os.path.join(d, "t.tcl"), "w").write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", os.path.join(d, "t.tcl")]), capture_output=True, timeout=200)
    runs = []
    for ln in open(out):
        a, v, sp = ln.split()
        a, v, sp = int(a, 16), int(v, 16), int(sp)
        if runs and runs[-1][3] == sp and a in (runs[-1][1] + 1, runs[-1][1] - 1) and (len(runs[-1][2]) < 2 or a - runs[-1][1] == runs[-1][4]):
            runs[-1][4] = a - runs[-1][1]
            runs[-1][1] = a
            runs[-1][2].append(v)
        else:
            runs.append([a, a, [v], sp, 0])
    res = []
    for a0, a1, v, sp, step in runs:
        v = v if step >= 0 else v[::-1]
        res.append(f"{name(min(a0, a1))}{'' if step >= 0 else ' (down)'} := {' '.join('%02X' % x for x in v)}  [{sp}]")
    return res


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 evidence/fncall_probe.py " + " ".join(ms))
    print("# writes in their order, neighbours together; in [ ] how many bytes are on the stack above SAVSTK's place")
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, [(m, c) for c in CASES for m in ms]))
    for i, c in enumerate(CASES):
        g = got[i * len(ms):(i + 1) * len(ms)]
        print(f"\n{c}")
        for k, m in enumerate(ms):
            if k and g[k] == g[0]:
                print(f"  {m}: the same")
                continue
            print(f"  {m}:")
            print("\n".join("    " + x for x in g[k]))


if __name__ == "__main__":
    main()
