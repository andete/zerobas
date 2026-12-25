#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""boot-check: the product machine boots and runs a statement.

Boots zerobas_MSX1_EU (the merged main ROM, its logo ROM and the overflow ROM, installed by `make machines`) with no
cartridge inserted, and asserts:

  1. cold boot reaches the zerobas title and the `ZB` prompt (BASIC is found and initialised through C-BIOS's
     page-1 cartridge scan), and
  2. the interpreter is live: typing `PRINT 12+34` prints `46`.

    python3 probes/basic/basic_probe_boot.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402
import probe_refcache  # noqa: E402,F401  owns the tally the omsx_run.py children report their hits into
import probe_tmp  # noqa: E402

OMSX_RUN = os.path.join(REPO, "probes", "lib", "omsx_run.py")
MACHINE = "zerobas_MSX1_EU"
COLS, ROWS = 40, 24
NLEN = COLS * ROWS


def capture(type_events, settle):
    cap = probe_tmp.tmp(f"boot_{settle}.txt")
    cmd = [sys.executable, OMSX_RUN, "--machine", MACHINE, "--time", str(settle),
           "--mem", f"VRAM:0x0000:{NLEN}", "--out", cap, "--timeout", "180"]
    for delay, text in type_events:
        cmd += ["--type", text, "--type-delay", str(delay)]
    subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    txt = open(cap).read() if os.path.exists(cap) else ""
    m = re.search(rf"mem\.VRAM:0x0000:{NLEN}=([0-9a-f]+)", txt)
    if not m:
        return None
    data = bytes.fromhex(m.group(1))
    return ["".join(chr(c) if 32 <= c < 127 else " " for c in data[i*COLS:(i+1)*COLS]).rstrip()
            for i in range(ROWS)]


def show(label, rows):
    print(f"----- {label} -----")
    for row in rows or []:
        if row:
            print(f"| {row}")


def main() -> int:
    boot = capture([], 5.0)
    if not boot:
        print("FAIL: no VRAM capture on cold boot"); return 1
    show("cold boot", boot)
    boot_ok = "zerobas" in "\n".join(boot) and "ZB" in "\n".join(boot)

    # zerobas drops a trailing CR sharing the text burst, so Enter is a separate,
    # later --type event (per basic_probe_print).
    run = capture([(6.0, "PRINT 12+34"), (9.0, "\r")], 14.0)
    show("after PRINT 12+34", run)
    print_ok = "46" in "\n".join(run or [])

    print("-------------------")
    print("cold boot title + ZB prompt:", "PASS" if boot_ok else "FAIL")
    print("live PRINT 12+34 -> 46      :", "PASS" if print_ok else "FAIL")
    ok = boot_ok and print_ok
    print("boot-check:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
