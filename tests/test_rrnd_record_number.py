# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: which FCB bytes RDRND / WRRND ($21 / $22) take the record number from: +33, +34 and +35, three bytes; the
fourth (+36) and the FCB's record size (+14/+15) are not used, a record is 128 bytes. As the six original machines
(evidence/fcbcall_probe.out).

Drives the real body (rdrnd_body, reached by label) against a synthetic FAT12 file, no emulator, with the disk harness of
test_wrblk_body_e2e.py.

Clean-room: our own routine, our own synthetic disk and the published RDRND contract and FCB layout.
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from test_rdblk_randrecord import _OPEN, make_file, new_machine  # noqa: E402  (shared harness)
from test_wrblk_body_e2e import build, n83  # noqa: E402

FCB = 0xDA40
DTA = 0xC000
RECSIZE = 128


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    # 8 records (0..7), each 128 bytes filled with its own distinct marker byte
    # (0x10 + record index), one 1024-byte file.
    data = b"".join(bytes([0x10 + i]) * RECSIZE for i in range(8))

    def read(number, recsize=0):
        m = new_machine()
        make_file(m, "REC8.DAT", data)
        m.poke(FCB, bytes(37))
        m.poke(FCB + 1, n83("REC8.DAT"))
        m.poke_w(FCB + 26, _OPEN["first"])            # what FOPEN fills: the first cluster and the size
        m.poke(FCB + 16, _OPEN["size"].to_bytes(4, "little"))
        m.poke_w(FCB + 14, recsize)
        m.poke(FCB + 33, bytes(number))
        m.poke_w(m.addr("DOS_DTAPTR"), DTA)
        m.poke(DTA, bytes([0xEE] * 256))
        return m, m.call("rdrnd_body", de=FCB).a

    for number, title in (((5, 7, 0, 0), "second"), ((5, 0, 9, 0), "third")):
        m, a = read(number)
        check(a == 1 and m.peek(DTA, 1)[0] == 0xEE, f"the {title} byte counts: A={a} (want 1, past the end, nothing read)")
    for number, recsize, title in (((5, 0, 0, 0), 0, "record 5"), ((5, 0, 0, 9), 0, "the fourth byte does not count"),
                                   ((5, 0, 0, 0), 200, "the record size does not count")):
        m, a = read(number, recsize)
        got = m.peek(DTA, RECSIZE)
        check(a == 0 and got == bytes([0x15]) * RECSIZE and m.peek(DTA + RECSIZE, 1)[0] == 0xEE,
              f"{title}: A={a}, marker {got[0]:#04x} (want 0, 0x15, 128 bytes)")
        check(m.peek(FCB + 32)[0] == 5, f"{title}: the current record (+32) = {m.peek(FCB + 32)[0]} (want 5)")

    print(f"\n{'ALL PASSED' if not fails else str(fails) + ' FAILED'}")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
