#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The start-up logo: is it shown at power-on and after a jump to $0000 from BASIC, and what does the start leave in the second screen
page (VRAM $8000-$FFFF), which a program sees that sets the page without a CLS?

    python3 evidence/bootvram_probe.py > evidence/bootvram_probe.out
    python3 evidence/bootvram_probe.py --check            ours against the recorded answers (make bootlogo-acceptance)

A machine with a start-up program of its own (the FS-A1) leaves that program's pictures, so there is no answer for all; four MSX2s leave
the page empty, the MSX2+ and the turbo R leave the logo's colour in it. Ours are held to those.
CLEAN-ROOM: video memory is read at the prompt, and the VDP's mode register during the start.
"""
import collections
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REFS = ("Philips_NMS_8250", "Philips_VG_8230", "Sony_HB-F700P", "Sony_HB-F1XD", "Panasonic_FS-A1", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT")
OURS = (("zerobas_MSX2_EU", "Philips_NMS_8250"), ("zerobas_MSX2_JP", "Sony_HB-F1XD"), ("zerobas_MSX2P_JP", "Panasonic_FS-A1WSX"),
        ("zerobas_MSXTR_JP", "Panasonic_FS-A1GT"))


def one(tmp, machine):
    script, out = (os.path.join(tmp, f"{machine}.{x}") for x in ("tcl", "out"))
    with open(script, "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set logo 0; set first 0
proc look {{}} {{ if {{[vdpreg 0] & 0x0E}} {{ set ::logo 1 }}; after time 0.1 look }}
after time 0.2 look
after time 19 {{ set ::first $::logo; set ::logo 0; set ::v [debug read_block {{physical VRAM}} 0x8000 0x8000]; type "DEFUSR=0:A=USR(0)\\r" }}
after time 32 {{ set f [open {{{out}}} wb]; puts -nonewline $f "$::first$::logo$::v"; close $f; exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", script]), capture_output=True, timeout=120)
    with open(out, "rb") as f:
        return f.read()


def describe(b):
    logo = " ".join(f"{when}: {'logo' if x == 49 else 'no logo'};" for when, x in zip(("power-on", "restart"), b))
    return logo + " page 1 " + ", ".join(f"${v:02X} {n} times" for v, n in collections.Counter(b[2:]).most_common(3))


def main():
    check = "--check" in sys.argv
    machines = tuple(m for m, _ in OURS) + (() if check else REFS)
    with tempfile.TemporaryDirectory(prefix="bootvram_") as tmp, concurrent.futures.ThreadPoolExecutor(6) as pool:
        got = dict(zip(machines, pool.map(lambda m: describe(one(tmp, m)), machines)))
    if check:
        with open(os.path.join(HERE, "bootvram_probe.out")) as f:
            got.update(line.rstrip("\n").split(None, 1) for line in f if line.startswith(REFS))
    else:
        print("# command: python3 evidence/bootvram_probe.py")
        for m in REFS:
            print(f"{m:20} {got[m]}")
    bad = 0
    for m, ref in OURS:
        bad += got[m] != got[ref]
        print(f"{m:20} {got[m]}; {'the same as' if got[m] == got[ref] else 'UNLIKE'} {ref}")
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
