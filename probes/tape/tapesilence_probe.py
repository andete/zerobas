#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A tape that has a file's header and then only silence: what each statement that reads a tape does when CTRL+STOP ends the wait.

    python3 probes/tape/tapesilence_probe.py --record              five originals -> evidence/tapesilence_probe.out
    python3 probes/tape/tapesilence_probe.py --check [OURS ...]    part of make tapeload-acceptance

CLEAN-ROOM: a tape of our own, typed statements, the text screen.
"""
import os
import struct
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "tapesilence_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP"]
DRIVE = REFS[1:]
RATE = 48000
CASES = [(0xD3, "CLOAD"), (0xD3, "CLOAD?"), (0xEA, 'LOAD"CAS:"'), (0xEA, 'RUN"CAS:"'), (0xEA, 'MERGE"CAS:"'), (0xD3, 'BLOAD"CAS:"'),
         (0xEA, 'OPEN"CAS:"FOR INPUT AS#1:PRINT 1:A$=INPUT$(1,#1)')]
STOP = "!after time 12 {keymatrixdown 6 2; keymatrixdown 7 16; after time 0.4 {keymatrixup 7 16; keymatrixup 6 2}}"


def tone(cycles, hertz):
    return b"".join(struct.pack("<h", -22000 if i * hertz * 2 // RATE % 2 else 22000) for i in range(round(cycles * RATE / hertz)))


def tape(path, kind):
    """1200 baud: the header block of a file named SILENT, and 30 seconds of silence"""
    zero, one = tone(1, 1200), tone(2, 2400)
    bits = b"".join(zero + b"".join(one if b >> i & 1 else zero for i in range(8)) + one * 2 for b in bytes([kind]) * 10 + b"SILENT")
    data = bytes(2 * RATE) + tone(8000, 2400) + bits + bytes(60 * RATE)
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
                + b"data" + struct.pack("<I", len(data)) + data)


def one(job):
    machine, path, statement = job
    s = msxrun.session(machine, ["", "SCREEN0:WIDTH37:KEYOFF:CLS", "10 PRINT 7", "A=3",
                                 f"!cassetteplayer insert {{{path}}}; cassetteplayer rewind; cassetteplayer play", STOP, statement, "PRINT ERR;A", "LIST"],
                       disks={"a": msxrun.disk({})} if machine in DRIVE else None, limit=80, silent=16)
    rows = [x.strip() for x in (s.screens[-1] if s.screens else []) if x.strip()]
    return " / ".join(rows[rows.index("A=3") + 2:]) if "A=3" in rows else "nothing"


def main(argv):
    record = argv[0] == "--record"
    machines = REFS if record else argv[1:] or OURS
    with tempfile.TemporaryDirectory() as d:
        for kind in (0xD3, 0xEA):
            tape(os.path.join(d, f"{kind:02x}.wav"), kind)
        jobs = [(m, os.path.join(d, f"{k:02x}.wav"), c) for k, c in CASES for m in machines]
        with ThreadPoolExecutor(6) as ex:
            got = dict(zip([(m, c) for m, _, c in jobs], ex.map(one, jobs)))
    if record:
        for _, c in CASES:
            answers = {got[m, c] for m in machines}
            if len(answers) != 1 or "I/O" not in answers.copy().pop():
                print("not recorded:", c, answers)
                return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/tape/tapesilence_probe.py --record\n# the same on " + ", ".join(REFS) + "\n"
                    + "".join(got[REFS[0], c] + "\n" for _, c in CASES))
        print(open(OUT).read())
        return 0
    want = [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    bad = [(m, w, got[m, c]) for w, (_, c) in zip(want, CASES) for m in machines if got[m, c] != w]
    for m, w, g in bad:
        print(f"FAIL {m}: {g}\n     the originals: {w}")
    print(f"tapesilence: {len(CASES)} statements on {len(machines)} machines, {len(bad)} differ")
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("--record", "--check"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
