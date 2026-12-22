#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: reads our own probe's capture.
"""Decode probes/bios/spec/xramkeep.asm's capture: the RAM a start-up changed, as address ranges (16-byte steps).

    python3 evidence/xramkeep_decode.py evidence/AE_xramkeep_msx2.out"""
import re
import sys

row = None
for line in open(sys.argv[1]):
    m = re.match(r"===== \S+ (\w+): (\S+) vs (\S+) =====", line)
    if m:
        row = m.groups()
    m = re.match(r"\s+CAP (ref |ours): ([0-9a-f]+)", line)
    if not m or not row:
        continue
    name, c = row[1] if m[1] == "ref " else row[2], bytes.fromhex(m[2])
    bits = "".join(f"{b:08b}" for b in c[2:2 + 231])
    runs = [(m.start(), m.end()) for m in re.finditer("1+", bits[:(0xF380 - 0x8000) // 16])]
    print(f"{name}: SP at INIT ${c[0] | c[1] << 8:04X}; changed: "
          + (", ".join(f"${0x8000 + 16 * a:04X}-${0x8000 + 16 * b - 1:04X}" for a, b in runs) or "nothing"))
