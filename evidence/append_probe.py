#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""append_probe.py -- where OPEN ... FOR APPEND goes on in a file: at the first CHR$(26), found from the file's start, or else at the end.

    python3 evidence/append_probe.py [--check] MACHINE[+EXTENSION]...      --check: fails when a machine is not as the rule (all six originals)

The rule (want()): the bytes behind the CHR$(26) stay on the disk; a file of whole 256-byte records without one goes on at the start of its
last record. In the file's block: +3 = 26, +6 = the place in the record.

CLEAN-ROOM: our own files and BASIC program; read back: LOF, LOC, two bytes of BASIC's file block, and the files on the disk.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import msxrun  # noqa: E402


def text(size, *ends):
    b = bytearray(65 + i % 23 for i in range(size))
    for e in ends:
        b[e] = 26
    return bytes(b)


FILES = [text(5), text(5, 2), text(256), text(256, 255), text(300, 100), text(300, 280), text(300, 270, 299), text(512, 300), text(0), text(3, 0, 1, 2),
         text(513, 511), text(513, 512), text(700, 10, 520, 600), text(512), text(256, 0), text(256, 100), text(5000), text(5000, 3000)]
PROGRAM = """10 DEFINT A-Z:FOR N=0 TO %d:F$="F"+CHR$(65+N)+".DAT":OPEN F$ FOR APPEND AS#1:L!=LOF(1):V!=VARPTR(#1):IF V!<0 THEN V!=V!+65536!
20 LPRINT N;L!;LOC(1);PEEK(V!+3);PEEK(V!+6);:PRINT#1,"xyz";:LPRINT PEEK(V!+6):CLOSE:NEXT:LPRINT"END"
""" % (len(FILES) - 1)


def want(n, old):
    at = old.find(26)
    if at < 0:
        at = len(old) if len(old) % 256 or not old else len(old) - 256
    return f"{n} {len(old)} {at & ~255} 26 {at & 255} {(at + 3) & 255}", old[:at] + b"xyz\x1a" + old[at + 4:]


def on_disk(image, name):
    """the file's bytes on a 720 KB disk"""
    for e in range(7 * 512, 14 * 512, 32):
        if image[e:e + 11] == name:
            cluster, size, data = int.from_bytes(image[e + 26:e + 28], "little"), int.from_bytes(image[e + 28:e + 32], "little"), b""
            while 2 <= cluster < 0xFF8 and len(data) < size:
                data += image[(10 + 2 * cluster) * 512:(12 + 2 * cluster) * 512]
                word = int.from_bytes(image[512 + cluster * 3 // 2:][:2], "little")
                cluster = word >> 4 if cluster & 1 else word & 0xFFF
            return data[:size]
    return None


def run(machine):
    disk = {"T.BAS": PROGRAM, **{f"F{65 + n:c}.DAT": f for n, f in enumerate(FILES)}}
    s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": msxrun.disk(disk)}, limit=500, silent=60)
    said = [" ".join(x.split()) for x in s.printer.decode("latin-1").split("\n")] + [""] * len(FILES)
    return [(said[n], on_disk(s.disks["a"], b"F%c      DAT" % (65 + n))) for n in range(len(FILES))]


def main(argv):
    machines, bad = [a for a in argv if not a.startswith("--")], 0
    with ThreadPoolExecutor(9) as ex:
        for m, got in zip(machines, ex.map(run, machines)):
            wrong = [(n, g, want(n, f)) for n, (g, f) in enumerate(zip(got, FILES)) if g != want(n, f)]
            bad += bool(wrong)
            print(f"{m}: {len(FILES) - len(wrong)} of {len(FILES)} files by the rule")
            for n, g, w in wrong:
                print(f"   file {n}: {g[0] or 'NOTHING'}; the rule: {w[0]}; the file is {'right' if g[1] == w[1] else 'WRONG'}")
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
