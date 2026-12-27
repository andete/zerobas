#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The editing keys at a disk ROM's start-up question for the date, pressed on the keyboard matrix: the VG-8020 with the NMS 1200's
disk ROM, and ours. The screen after Enter shows whether the date was taken.

Measured 2026-12-27: the reference reads the line with the MSX-DOS editor (cursor left erases, ESC starts afresh, HOME and DEL at the
end do nothing); ours reads it with BASIC's (the cursor moves through the line).

CLEAN-ROOM: keys in, the screen out.

    python3 evidence/datedit_probe.py > evidence/datedit_probe.out"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

os.environ["ZEROBAS_DATE_PROMPT"] = "keep"          # or the harness answers the question on our machine

REF, OURS = "REF_VG_8020_NMS_1200", "zerobas_MSX1_EU_DISK"
KEYS = {"LEFT": (8, 16), "RIGHT": (8, 128), "DEL": (8, 8), "BS": (7, 32), "HOME": (8, 2), "INS": (8, 4), "ESC": (7, 4), "DOWN": (8, 64), "STOP": (7, 16), "^C": (3, 1)}
CASES = (("1-2-90",), ("1-2-990",), ("1-2-990", "LEFT", "LEFT", "LEFT"), ("1-2-990", "LEFT", "LEFT", "LEFT", "85"),
         ("1-2-990", "LEFT", "LEFT", "LEFT", "DEL"), ("1-2-990", "LEFT", "LEFT", "BS"), ("1-2-990", "LEFT", "LEFT", "LEFT", "RIGHT", "RIGHT"),
         ("1-2-90", "DEL"), ("1-2-90", "LEFT", "INS", "8"), ("1-2-90", "HOME"), ("1-2-990", "ESC", "1-2-90"), ("1-2-9", "BS", "85"),
         ("1-2-990", "^C", "1-2-90"), ("1-2-990", "STOP", "1-2-90"), ("1-2-990", "\\r", "RIGHT", "RIGHT", "RIGHT", "RIGHT", "RIGHT", "RIGHT"),
         ("RIGHT", "RIGHT", "1-2-90"), ("DOWN", "1-2-90"), ("DOWN",), ("1-2-990", "\\r", "DOWN", "BS"))


def one(tmp, machine, i):
    script, out = (os.path.join(tmp, f"{machine}_{i}.{x}") for x in ("tcl", "out"))
    s, t = ["set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off"], 22.0
    for x in CASES[i] + ("\\r",):
        if x in KEYS:
            row, bit = KEYS[x]
            ctrl = x in ("STOP", "^C")
            s += [f"after time {t} {{ {'keymatrixdown 6 2; ' if ctrl else ''}keymatrixdown {row} {bit} }}",
                  f"after time {t + 0.1} {{ keymatrixup {row} {bit}{'; keymatrixup 6 2' if ctrl else ''} }}"]
            t += 0.35
        else:
            s.append(f'after time {t} {{ type "{x}" }}')
            t += 0.6 + 0.14 * len(x)
    s.append(f"after time {t + 1} {{ set o {{}}; for {{set i 0}} {{$i < 240}} {{incr i}} {{ append o [format %02X [vpeek $i]] }}; "
             f"set f [open {{{out}}} w]; puts $f $o; close $f; exit }}")
    with open(script, "w") as f:
        f.write("\n".join(s) + "\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", script]), capture_output=True,
                   timeout=120)
    if not os.path.exists(out):
        return "NO READING"
    b = bytes.fromhex(open(out).read().strip())
    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in b[k:k + 40]).strip() for k in range(0, 240, 40)]
    first = next((r for r in rows if r), "")
    return f"refused, the line reads {first.split(':')[-1]!r}" if "Invalid date" in rows else "taken" if "Ok" in rows else f"? {rows}"


def main():
    print("# command: python3 evidence/datedit_probe.py")
    with tempfile.TemporaryDirectory(prefix="datedit_") as tmp, concurrent.futures.ThreadPoolExecutor(6) as pool:
        got = {k: pool.submit(one, tmp, *k) for k in [(m, i) for m in (REF, OURS) for i in range(len(CASES))]}
        got = {k: v.result() for k, v in got.items()}
    worst = 0
    for i, c in enumerate(CASES):
        a, b = got[REF, i], got[OURS, i]
        worst |= a != b
        print(f"{'same' if a == b else 'DIFF'}  {' '.join(c):34} {REF}: {a}" + ("" if a == b else f"\n{'':41}{OURS}: {b}"))
    return worst


if __name__ == "__main__":
    sys.exit(main())
