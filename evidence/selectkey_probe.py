#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The codes SELECT, TAB, ESC, BS, HOME, INS and DEL put in the keyboard buffer, on the references and on our machines.

Each key is held on the keyboard matrix for 0.12 s at the prompt; the byte read is the one PUTPNT ($F3F8) pointed at before the press.

CLEAN-ROOM: keys in, published work-area cells and the keyboard buffer out.

    python3 evidence/selectkey_probe.py > evidence/selectkey_probe.out"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

MACHINES = ("Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP")
KEYS = (("SELECT", 7, 64), ("TAB", 7, 8), ("ESC", 7, 4), ("BS", 7, 32), ("HOME", 8, 2), ("INS", 8, 4), ("DEL", 8, 8))


def one(tmp, machine):
    script, out = (os.path.join(tmp, f"{machine}.{x}") for x in ("tcl", "out"))
    s = ['set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set o ""']
    t = 16.0
    for name, row, bit in KEYS:
        s.append(f"after time {t} {{ set ::p [peek16 0xF3F8]; keymatrixdown {row} {bit} }}")
        s.append(f"after time {t + 0.12} {{ keymatrixup {row} {bit} }}")
        s.append(f'after time {t + 0.25} {{ append o " {name} " [expr {{[peek16 0xF3F8] == $::p ? "none" : [format %02X [peek $::p]]}}] }}')
        t += 0.5
    s.append(f"after time {t} {{ set f [open {{{out}}} w]; puts $f $o; close $f; exit }}")
    with open(script, "w") as f:
        f.write("\n".join(s) + "\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", script]), capture_output=True, timeout=120)
    return open(out).read().strip() if os.path.exists(out) else "NO READING"


def main():
    print("# command: python3 evidence/selectkey_probe.py")
    with tempfile.TemporaryDirectory(prefix="selectkey_") as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda m: one(tmp, m), MACHINES))
    for m, g in zip(MACHINES, got):
        print(f"{m}: {g}")
    same = len(set(got)) == 1 and got[0] != "NO READING"
    print("the same on every machine" if same else "DIFFERENT")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
