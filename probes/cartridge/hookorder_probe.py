#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which of H.RUNC ($FECB) and H.STKE ($FEDA) a typed line calls, and in what order.

    python3 probes/cartridge/hookorder_probe.py MACHINE...             measure
    python3 probes/cartridge/hookorder_probe.py --check MACHINE...     compare with the first machine in hookorder_probe.out

CLEAN-ROOM: typed lines in; the published hooks' calls out. No ROM byte is read.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

LINES = ["NEW", "10 A=1", "RUN", "CLEAR", "CLEAR 300", "RUN 10", "GOTO 10", "PRINT 1", "ERROR 5", "20 B=2", "DELETE 20", "DELETE 99", "RENUM", "RENUM X", "10", "MAXFILES=2"]


def run(machine):
    out = probe_tmp.tmp("hookorder-" + machine)
    t0 = 8 if machine.startswith("z") else 24
    steps = "\n".join(
        'after time %g { type {%s}; after time 0.9 {type "\\r"} }\n'
        'after time %g { puts $f "%s |$log"; set log {} }' % (t0 + i * 2, l, t0 + i * 2 + 1.9, l)
        for i, l in enumerate(LINES))
    with open(out + ".tcl", "w") as f:
        f.write("set renderer none; set throttle off\nset f [open {%s} w]; set log {}\n"
                "debug set_bp 0xFECB {} {append ::log { H.RUNC}}\ndebug set_bp 0xFEDA {} {append ::log { H.STKE}}\n"
                "after time %g {set log {}}\n%s\nafter time %g {close $f; exit}\n" % (out, t0 - 0.1, steps, t0 + len(LINES) * 2))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", out + ".tcl"]),
                   capture_output=True, text=True, timeout=200)
    try:
        return dict(l.rstrip("\n").split(" |") for l in open(out))
    except (OSError, ValueError):
        return {}


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(run, machines))
    if "--check" not in argv:
        for l in LINES:
            row = [g.get(l, "no answer").strip() or "none" for g in got]
            print(f"{l:12} | " + (row[0] + (" (all)" if len(row) > 1 else "") if len(set(row)) == 1 else " | ".join(row)))
        return 0
    want = {}
    for l in open(os.path.join(HERE, "..", "..", "evidence", "hookorder_probe.out")):
        if " | " in l:
            k, v = l.rstrip("\n").split(" | ")[:2]
            want[k.strip()] = v.removesuffix(" (all)")
    bad = 0
    for m, g in zip(machines, got):
        for l in LINES:
            v = g.get(l, "no answer").strip() or "none"
            if v != want.get(l):
                bad += 1
                print(f"DIFF {m} {l}: {v}, the references {want.get(l)}")
    print(f"hookorder: {len(machines) * len(LINES) - bad} of {len(machines) * len(LINES)} as the references")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
