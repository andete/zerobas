#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: compares answers the reference machines showed on their screens, recorded by our own keyword list; no ROM is read.
"""What the keyword list (probes/basic/basic_probe_kwsweep.py, about 1,000 checks) answers on a real MSX2, MSX2+ and turbo R where it answers
something else than on a real MSX1. Reads only the recorded answers in tests/recorded; no emulator starts.

    python3 evidence/genlist_probe.py > evidence/genlist_probe.out
"""
import builtins
import concurrent.futures
import contextlib
import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/basic", "probes/lib", "tools")]
MACHINES = (("basic_probe_kwsweep", "Philips_VG_8020", "National_CF-3300"), ("kwsweep_msx2", "Philips_NMS_8250", "Philips_NMS_8250"),
            ("kwsweep_msx2p", "Panasonic_FS-A1WSX", "Panasonic_FS-A1WSX"), ("kwsweep_msxtr", "Panasonic_FS-A1GT", "Panasonic_FS-A1GT"))
# Not a difference between the machines: the program calls itself until the memory is full, which one of them reaches before the screen is read.
ENDLESS = ("t6returnl2", "t6returnl8")


def answers(suite, ref, disk):
    """{row: (statement, class, text)} of one machine: the list's own report, with our side left empty."""
    import basic_probe_kwsweep as sweep
    import omsx_repl
    ours, real = "zerobas_MSX1_EU_DISK", omsx_repl.run_cases
    omsx_repl.run_cases = lambda m, cases, **kw: [None] * len(cases) if m == ours else real(m, cases, **kw)
    sweep.open = lambda p, mode="r", *a, **k: io.StringIO() if "w" in mode else builtins.open(p, mode, *a, **k)
    sys.argv = ["kwsweep", "--machine", ref, "--disk-machine", disk, "--zb-machine", ours]
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
        sweep.main()
    rows = re.findall(r"^[A-Z-]+ +(?:! WEAK)? +(\S+) +(.*)\n +ref  \[(.*?)\] (.*)$", out.getvalue(), re.M)
    about = {r[0]: (r[1], sweep.row_subject(r[4])) for r in sweep.SWEEP}
    return {k: (s, c, t[1:-1], *about[k]) for k, s, c, t in rows}


def main():
    if len(sys.argv) == 4:
        print(json.dumps(answers(*sys.argv[1:])))
        return 0
    import tier_table
    env = {**os.environ, "ZEROBAS_RECORDED": "replay", "ZEROBAS_RIG": "off"}
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda m: json.loads(subprocess.run([sys.executable, __file__, *m], env={**env, "ZEROBAS_RECORDED_SUITE": m[0]},
                                                              capture_output=True, text=True, check=True).stdout.splitlines()[-1]), MACHINES))
    base, kws = got[0], set(tier_table.keywords())
    word = {k: tier_table.stmt_subject(v[3], kws, v[4]) or "?" for k, v in base.items()}
    print("# command: python3 evidence/genlist_probe.py > evidence/genlist_probe.out")
    print(f"# {len(base)} checks; left out: {', '.join(ENDLESS)} (they run until the memory is full)")
    print("## checks for each keyword: the same on all four / all")
    n = {}
    for k in base:
        if k not in ENDLESS:
            same = all(k not in g or g[k][1:3] == base[k][1:3] for g in got)
            a = n.setdefault(word[k], [0, 0])
            a[0] += same
            a[1] += 1
    for w in sorted(n):
        print(f"{w:12} {n[w][0]:3} / {n[w][1]}")
    print("## the checks that differ")
    for k in sorted(base, key=lambda k: (word[k], k)):
        if k in ENDLESS or all(k not in g or g[k][1:3] == base[k][1:3] for g in got):
            continue
        print(f"{word[k]:12} {base[k][0]}")
        for (_, m, _), g in zip(MACHINES, got):
            print(f"    {m:20} {g[k][2] if k in g else '(not run)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
