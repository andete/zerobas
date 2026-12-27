#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What CSAVE puts on the tape, at 1200 and at 2400 baud: how long the motor runs in silence before and after each block, and how long
the halves of the short and the long tone are.

    python3 evidence/tapewave_probe.py > evidence/tapewave_probe.out
    python3 evidence/tapewave_probe.py --check           ours against the recorded answers (within 2 %, the silences within 5 ms)

The silence before a block is the one after it, 0.549 s, and the timer interrupts in it: they go on there. So it is longer where the
interrupt takes longer (an NMS 8250: 0.61 s), and only machines of one generation are compared.

CLEAN-ROOM: the writes to the PPI (motor and cassette output), with their time.
"""
import collections
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REF, OURS = "Philips_VG_8020", ("zerobas_MSX1_EU",)
COMMANDS = {1200: 'CSAVE"A"', 2400: 'CSAVE"A",2'}
CLOCK = 3579545
QUIET = 5000            # T: longer than any half of a tone


def one(tmp, machine, baud):
    base = os.path.join(tmp, f"{machine}_{baud}")
    text = COMMANDS[baud].replace('"', '\\"')
    with open(base + ".tcl", "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set lf [open {{{base}.log}} w]; fconfigure $lf -buffering full
proc pw {{p}} {{ puts $::lf "[format %.9f [machine_info time]] $p $::wp_last_value" }}
after time 8 {{ type "10 PRINT\\"HELLO\\"\\r" }}
after time 12 {{ cassetteplayer new {{{base}.wav}}; debug set_watchpoint write_io 0xAA {{}} {{pw AA}}; debug set_watchpoint write_io 0xAB {{}} {{pw AB}} }}
after time 14 {{ type "{text}\\r" }}
after time 33 {{ close $lf; exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=100)
    level, motor, edge, started = 1, 0, None, None
    silences, halves = [], collections.defaultdict(collections.Counter)
    for line in open(base + ".log"):
        when, port, value = line.split()
        when, value, now, out = float(when), int(value), motor, level
        if port == "AA":
            now, out = 1 - (value >> 4 & 1), value >> 5 & 1
        elif not value & 0x80 and value >> 1 & 7 == 4:
            now = 1 - (value & 1)
        elif not value & 0x80 and value >> 1 & 7 == 5:
            out = value & 1
        if now and not motor:
            started = when
        elif motor and not now:
            silences.append(f"after {when - edge:.3f}")
        motor = now
        if out != level:
            if motor and started is not None:
                silences.append(f"before {when - started:.3f}")
                started = None
            elif motor and (when - edge) * CLOCK < QUIET:
                halves[level][round((when - edge) * CLOCK)] += 1
            level, edge = out, when
    tones = []
    for lvl, name in ((1, "high"), (0, "low")):
        common = halves[lvl].most_common()
        short = common[0][0]
        long = next(t for t, _ in common if t > 1.6 * short)
        tones.append(f"{name} {short} and {long}")
    return "silence " + ", ".join(silences) + " s; halves " + ", ".join(tones) + " T"


def same(a, b):
    x, y = ([float(n) for n in re.findall(r"\d+\.?\d*", t)] for t in (a, b))
    return len(x) == len(y) and all(abs(p - q) <= (0.005 if p < 2 else 0.02 * q) for p, q in zip(x, y))


def main():
    check = "--check" in sys.argv
    jobs = [(m, b) for m in (() if check else (REF,)) + OURS for b in COMMANDS]
    with tempfile.TemporaryDirectory(prefix="tapewave_") as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(lambda j: one(tmp, *j), jobs)))
    if check:
        for line in open(os.path.join(HERE, "tapewave_probe.out")):
            if line.startswith(REF):
                machine, baud, text = line.rstrip("\n").split(None, 2)
                got[machine, int(baud)] = text
    else:
        print("# command: python3 evidence/tapewave_probe.py")
        for b in COMMANDS:
            print(f"{REF:18} {b} {got[REF, b]}")
    bad = 0
    for m in OURS:
        for b in COMMANDS:
            ok = same(got[m, b], got[REF, b])
            bad += not ok
            print(f"{m:18} {b} {got[m, b]}: {'as' if ok else 'UNLIKE'} the {REF}")
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
