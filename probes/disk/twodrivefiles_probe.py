#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A random file open on A: and one on B: at the same time, on disks that are equal but for their contents: does each GET come from its own?

The files lie in the same sectors of both disks, so a sector that is kept in memory must be kept with its drive.

    python3 probes/disk/twodrivefiles_probe.py MACHINE ...            print the answers of each machine (it needs two drives)
    python3 probes/disk/twodrivefiles_probe.py --check MACHINE ...    against evidence/twodrivefiles_probe.out (two originals agree in it)

CLEAN-ROOM: an own BASIC program and the printer.
"""
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402

PROGRAM = r'''10 MAXFILES=2:DEFINT I-N
20 FOR D=0 TO 1:D$=CHR$(65+D):OPEN D$+":P.DAT"AS#1 LEN=128:FIELD#1,128 AS A$:FOR I=1 TO 16:LSET A$=D$+STR$(I):PUT#1,I:NEXT:CLOSE:NEXT
30 OPEN"A:P.DAT"AS#1 LEN=128:OPEN"B:P.DAT"AS#2 LEN=128:FIELD#1,128 AS A$:FIELD#2,128 AS B$
40 FOR I=1 TO 16 STEP 5:FOR J=1 TO 16 STEP 5:GET#1,I:GET#2,J:LPRINT LEFT$(A$,4);LEFT$(B$,4);" ";:NEXT:LPRINT:NEXT
50 GET#1,6:LSET B$="NEW":PUT#2,7:CLOSE
60 FOR D=0 TO 1:OPEN CHR$(65+D)+":P.DAT"AS#1 LEN=128:FIELD#1,128 AS A$:FOR I=5 TO 8:GET#1,I:LPRINT LEFT$(A$,4);" ";:NEXT:LPRINT:CLOSE:NEXT:LPRINT"END"
'''


def run(machine):
    done = msxrun.session(machine, ["", 'RUN"P1.BAS"'], disks={"a": msxrun.disk({"P1.BAS": PROGRAM}), "b": msxrun.disk({})}, limit=150, silent=25 if machine.startswith("zerobas") else 45)
    return [ln.strip() for ln in done.printer.decode("latin1").split("\r\n") if ln.strip()]


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    want = [ln for ln in (ROOT / "evidence/twodrivefiles_probe.out").read_text().splitlines() if ln and ln[0] != "#"] if check else []
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for m, got in zip(machines, pool.map(run, machines)):
            print(f"# {m}", *got, sep="\n")
            bad += check and got != want
    if check:
        print("ALL PASS" if not bad else f"FAIL: {bad}. The originals:\n" + "\n".join(want))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
