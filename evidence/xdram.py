#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: prints times only (evidence/xdram.asm)
"""How fast the turbo R reads its BIOS, per processor mode: the FS-A1GT and C-BIOS's turbo R machine.

    python3 evidence/xdram.py"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/lib", "probes/bios", "tools")]
os.environ["ZEROBAS_REFCACHE"] = "0"
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import biosl_run as br                                # noqa: E402

print("# command: python3 evidence/xdram.py\n# ticks of 3.9 us: 20480 reads of main ROM page 0, page 1, RAM; 512 calls of GETCPU, and through CALSLT")
for machine in ("Panasonic_FS-A1GT", "zerobas_CBIOS_MSXTR_JP"):
    with tempfile.TemporaryDirectory(prefix="xdram_") as td:
        src = os.path.join(ROOT, "evidence/xdram.asm")
        g = br.run(machine, br.build(src, td), br.settings(open(src).read()), td)
    if not g or g.get("DONE") != "165":
        print(machine, "NO READING", g and g.get("DONE"))
        continue
    b = bytes.fromhex(g["CAP"])
    for i, mode in enumerate(("Z80", "R800 ROM mode", "R800 DRAM mode")):
        print(f"{machine:24} {mode:15}" + "".join(f"{int.from_bytes(b[12 * i + 2 * k:12 * i + 2 * k + 2], 'little'):7}" for k in range(5)) + f"   GETCPU {b[12 * i + 10]} register 6 {b[12 * i + 11]:02X}")
