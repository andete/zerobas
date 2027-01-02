#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CTRL+STOP, pressed for 0.15 s at 13 moments of `CLOAD"Y"` on a tape that holds only X: in the silences, in both leaders, in the data and
behind the last block. The VG-8020 stops at once at every moment.

    python3 probes/tape/tapestop_probe.py > evidence/tapestop_probe.out
    python3 probes/tape/tapestop_probe.py --check           ours against the recorded answers

Each machine reads the tape the VG-8020's timing gives (probes/tape/tapewave_probe.py): a recording it made itself.

CLEAN-ROOM: key presses, the text on the screen, and the time of the call of TAPIOF ($00E7), a published entry.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REF, OURS = "Philips_VG_8020", ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
MOMENTS = [0.5 + n for n in range(13)]
HOLD = 0.15


def machine_run(machine, base, script):
    with open(base + ".tcl", "w") as f:
        f.write("set save_settings_on_exit false; set renderer none; set throttle off\n" + script)
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=100)


def record(tmp, machine):
    wav = os.path.join(tmp, machine + ".wav")
    machine_run(machine, wav[:-4] + "_rec", f"""after time 8 {{ type "10 REM {'A' * 32}\\r" }}
after time 11 {{ cassetteplayer new {{{wav}}} }}
after time 12 {{ type "CSAVE\\"X\\"\\r" }}
after time 30 {{ cassetteplayer eject; exit }}
""")
    return wav


def press(tmp, machine, moment):
    base = os.path.join(tmp, f"{machine}_{moment}")
    machine_run(machine, base, f"""after time 7 {{ cassetteplayer insert {{{os.path.join(tmp, machine + '.wav')}}} }}
set late none
proc off {{pressed}} {{ global late; if {{$late eq "none" && [machine_info time] > $pressed}} {{ set late [expr {{[machine_info time] - $pressed}}] }} }}
after time 9 {{ type "CLOAD\\"Y\\"\\r" }}
after time [expr {{10.5 + {moment}}}] {{
    debug set_bp 0x00E7 {{}} [list off [machine_info time]]
    keymatrixdown 6 2; keymatrixdown 7 16
    after time {HOLD} {{ keymatrixup 6 2; keymatrixup 7 16 }}
}}
after time 26 {{ set f [open {{{base}.out}} w]; puts $f $late; puts $f [get_screen]; close $f; exit }}
""")
    late, screen = open(base + ".out").read().split("\n", 1)
    return "stops" if "Device I/O error" in screen and late != "none" and float(late) < HOLD else "goes on"


def main():
    check = "--check" in sys.argv
    machines = OURS if check else (REF,) + OURS
    with tempfile.TemporaryDirectory(prefix="tapestop_") as tmp, concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda m: record(tmp, m), machines))
        jobs = [(m, t) for m in machines for t in MOMENTS]
        got = dict(zip(jobs, pool.map(lambda j: press(tmp, *j), jobs)))
    if check:
        for line in open(os.path.join(HERE, "..", "..", "evidence", "tapestop_probe.out")):
            if line.startswith(REF):
                _, t, text = line.rstrip("\n").split(None, 2)
                got[REF, float(t)] = text
    else:
        print("# command: python3 probes/tape/tapestop_probe.py")
        for t in MOMENTS:
            print(f"{REF:18} {t:4} {got[REF, t]}")
    bad = 0
    for m in OURS:
        unlike = [t for t in MOMENTS if got[m, t] != got[REF, t]]
        bad += len(unlike)
        print(f"{m:18} {len(MOMENTS) - len(unlike)} of {len(MOMENTS)} moments as the {REF}" + (f"; unlike at {unlike}" if unlike else ""))
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
