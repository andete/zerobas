#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BASIC's own tape calls $72E9 (start reading) and $72D4 (a byte) past the end of a block, on a tape of our own.

    python3 probes/tape/tapeend_probe.py > evidence/tapeend_probe.out
    python3 probes/tape/tapeend_probe.py --check           ours against the recorded answer

One start and 40 bytes: the 16 of the header block, then the data block behind the silence and its leader.

CLEAN-ROOM: the bytes of our own tape, as our own routine gets them in A. They are read back from RAM.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import cas_encode  # noqa: E402
import msxrun  # noqa: E402

REF, OURS = "Philips_VG_8020", ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
N = 40
CODE = [0xCD, 0xE9, 0x72, 0x21, 0x00, 0xD1, 0x06, N, 0xCD, 0xD4, 0x72, 0x77, 0x23, 0x10, 0xF9, 0xC9]
PROGRAM = ["10 CLEAR 1000,&HD000:ON ERROR GOTO 70", "20 FOR I=0 TO 15:READ X:POKE &HD000+I,X:NEXT",
           "30 DEFUSR=&HD000:A=USR(0)", f'40 FOR I=0 TO {N - 1}:LPRINT HEX$(PEEK(&HD100+I));" ";:NEXT',
           '50 LPRINT"end":END', "60 DATA " + ",".join(map(str, CODE)), '70 LPRINT"error";ERR:END', "RUN"]


def run(machine):
    got = msxrun.session(machine, PROGRAM, tape=cas_encode.build_cas_ascii("D", "ABCDEFGH\r\n"), silent=30, limit=120, timeout=110)
    return got.printer.decode("latin-1").strip() or "no answer: " + got.messages[-200:]


def main():
    check = "--check" in sys.argv
    machines = OURS if check else (REF, *OURS)
    with concurrent.futures.ThreadPoolExecutor(len(machines)) as pool:
        got = dict(zip(machines, pool.map(run, machines)))
    if not check:
        print("# command: python3 probes/tape/tapeend_probe.py")
        for m in machines:
            print(f"{m}: {got[m]}")
        return 0
    with open(os.path.join(ROOT, "evidence", "tapeend_probe.out"), encoding="utf-8") as f:
        want = next(x for x in f if x.startswith(REF)).split(": ", 1)[1].strip()
    for m in machines:
        print(f"{m}: " + ("as the original" if got[m] == want else f"🔴 {got[m]}, the original {want}"))
    return any(x != want for x in got.values())


if __name__ == "__main__":
    sys.exit(main())
