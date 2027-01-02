#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""NLONLY ($F87C), the published cell that says which files stay open: what each statement does with it, on the originals and on ours.

CLEAN-ROOM: our own program opens two files, puts a value in the cell and does one statement; the cell is read afterwards, and the
directory of our own disk says whether the files were closed (a file that was never closed has no cluster there).

  python3 probes/cartridge/nlonly_probe.py --record     the originals -> evidence/nlonly_probe.out
  python3 probes/cartridge/nlonly_probe.py --check [OURS ...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "nlonly_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]
# X.BAS is a program in tokens that runs off its end, Y.BAS a text that does the same
CASES = [(0x00, w) for w in ("CLEAR", 'LOAD"X.BAS"', 'LOAD"X.BAS",R', 'RUN"X.BAS"', 'RUN"X.BAS",R', 'LOAD"Y.BAS"', 'LOAD"Y.BAS",R', 'RUN"Y.BAS"', 'RUN"Y.BAS",R', 'MERGE"Y.BAS"')] + \
        [(0x01, w) for w in ("CLEAR", "END")] + \
        [(0x80, w) for w in ("CLOSE", "CLEAR", "NEW", "RUN 60", "END", "MAXFILES=2")] + \
        [(0x81, w) for w in ("CLOSE", "CLEAR", "NEW", "RUN 60", "END", "MAXFILES=2", "ERROR 5", 'LOAD"X.BAS"', 'LOAD"Y.BAS"')]


def closed(image):
    """Whether the disk's directory has a cluster for one of the files F1 and F2."""
    def word(at):
        return image[at] | image[at + 1] << 8
    root = (word(14) + image[16] * word(22)) * 512
    entries = [image[root + 32 * k:root + 32 * k + 32] for k in range(word(17))]
    return any(e[:1] == b"F" and (e[26] or e[27]) for e in entries)


def case(machine, value, how):
    lines = [""] + (["10 A=1", 'SAVE"X.BAS"', "NEW"] if "X.BAS" in how else [])
    lines += ["10 MAXFILES=3", '20 OPEN"F1"FOROUTPUTAS#1', '30 OPEN"F2"FOROUTPUTAS#2', "40 PRINT#2,2:PRINT#1,1",
              f"50 POKE&HF87C,{value}:{how}", "60 END", "RUN", '!puts stderr "@@[format %02X [debug read memory 0xF87C]]"']
    s = msxrun.session(machine, lines, disks={"a": msxrun.disk({"Y.BAS": "10 A=1\r\n"})}, limit=100)
    cell = [x.split("@@")[1][:2] for x in s.messages.split("\n") if "@@" in x]
    return f"{value:02X} {how}: {'closed' if closed(s.disks['a']) else 'open'}, {cell[-1] if cell else 'no answer'}"


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        rows = list(ex.map(lambda j: case(*j), [(m, *c) for m in machines for c in CASES]))
    got = {m: rows[k * len(CASES):(k + 1) * len(CASES)] for k, m in enumerate(machines)}
    if record:
        if any("no answer" in r for r in rows) or any(got[m] != got[machines[0]] for m in machines):
            print(*[f"{m}: {a}  /  {b}" for m in machines for a, b in zip(got[machines[0]], got[m]) if a != b or "no answer" in b], sep="\n")
            print("REFUSED: no answer, or the originals differ")
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/nlonly_probe.py --record\n# the same on: " + ", ".join(machines) + "\n" + "\n".join(got[machines[0]]) + "\n")
        print(open(OUT).read())
        return 0
    want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
    bad = [f"{m}: want {w}, got {g}" for m in machines for w, g in zip(want, got[m]) if w != g]
    print(*bad, f"nlonly: {len(rows) - len(bad)} of {len(rows)} as the originals", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
