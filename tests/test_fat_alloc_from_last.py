# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: disk-ROM fat_alloc_cluster's START -- the cluster after the file's last, as the CF-3300 (no emulator).

D-COPYSLOW step 3 S5 / Q4 (2026-12-01; Joost "From the caller's last cluster"): fat_alloc_cluster takes HL = the
file's LAST cluster (0 or 1 = a new file) and scans from HL + 1, wrapping to 2. MEASURED on the CF-3300
(scratchpad/m5alloc_probe.py, AE_m5_alloc.out): with A, B, C in clusters 9, 10, 11, KILL B, then APPEND to C ->
C's chain 11 -> 12 -> 13 -- B's freed 10 is left behind. zerobas's old M30 hint (= first free from 2) gave 11 -> 10.
This replaces tests/test_fat_alloc_hint.py (the hint and its "same sequence as a from-2 scan" contract are gone).

  (a) a hole BELOW the file's last cluster is skipped: last 7, free 5 and 8.. -> 8
  (b) nothing free past the last cluster -> the scan wraps: last 7, only 5 free -> 5
  (c) a new file (HL = 0) -> the first free from 2
  (d) a full disk -> Cy = 1 (disk full)
  (e) HL = 1 (not a cluster) is a new file -> from 2
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_fat_alloc_cluster as T  # noqa: E402  (its harness: the synthetic FAT, the build)
from msxtest import carry  # noqa: E402


def run():
    T.build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    used = {2, 3, 4, 6, 7}                                    # 5 a hole, 8.. free
    m, _ = T.make_machine(used_clusters=used)
    cpu = m.call("fat_alloc_cluster", hl=7)
    got = cpu.hl & 0xFFFF
    check(not carry(cpu) and got == 8, f"(a) last cluster 7, hole at 5: allocated {got} (want 8, past the last)")

    m, _ = T.make_machine(used_clusters=set(range(2, T.TOTAL)) - {5})
    cpu = m.call("fat_alloc_cluster", hl=7)
    got = cpu.hl & 0xFFFF
    check(not carry(cpu) and got == 5, f"(b) nothing free past 7, only 5 free: allocated {got} (want 5, wrapped)")

    m, _ = T.make_machine(used_clusters={2, 3})
    cpu = m.call("fat_alloc_cluster", hl=0)
    got = cpu.hl & 0xFFFF
    check(not carry(cpu) and got == 4, f"(c) a new file (HL 0), 2-3 used: allocated {got} (want 4)")

    m, _ = T.make_machine(used_clusters=set(range(2, T.TOTAL)))
    cpu = m.call("fat_alloc_cluster", hl=7)
    check(carry(cpu), "(d) a full disk: Cy = 1 (disk full)")

    m, _ = T.make_machine(used_clusters={2})
    cpu = m.call("fat_alloc_cluster", hl=1)
    got = cpu.hl & 0xFFFF
    check(not carry(cpu) and got == 3, f"(e) HL 1 (not a cluster) = a new file: allocated {got} (want 3)")

    print()
    print("ALL PASS — fat_alloc_cluster starts past the file's last cluster and wraps, as the CF-3300"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
