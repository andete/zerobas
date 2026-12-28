# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: which free cluster the disk ROM's fat_alloc_cluster takes, no emulator.

HL = the file's last cluster, 0 for a new file. The nearest free one is taken, the higher of two as near, as on seven
original machines (the disk `near` in evidence/disksweep_ref.out).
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

    for last, free, want in [(7, {5, 9}, 9), (7, {5, 10}, 5), (7, {6, 8}, 8), (7, {5}, 5), (7, {19}, 19), (7, {2, 13}, 2), (7, {2, 12}, 12),
                             (19, {18}, 18), (2, {3}, 3), (0, {4, 5}, 4), (0, {19}, 19)]:
        m, _ = T.make_machine(used_clusters=set(range(2, T.TOTAL)) - free)
        cpu = m.call("fat_alloc_cluster", hl=last)
        got = cpu.hl & 0xFFFF
        check(not carry(cpu) and got == want, f"last {last}, free {sorted(free)}: {got} (want {want})")
    for last in (0, 2, 7, 19):
        m, _ = T.make_machine(used_clusters=set(range(2, T.TOTAL)))
        check(carry(m.call("fat_alloc_cluster", hl=last)), f"last {last}, a full disk: Cy = 1")

    print()
    print("ALL PASS — fat_alloc_cluster takes the nearest free cluster"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
