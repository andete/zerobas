#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""calsltflags_probe -- what CALSLT leaves in AF' for its caller.

    python3 probes/bios/calsltflags_probe.py --record        the originals, into calsltflags_probe.out
    python3 probes/bios/calsltflags_probe.py --check         ours against that

A cartridge of our own in page 1 calls CHGCAP ($0132) and KILBUF ($0156) in the BIOS's slot and a RET in its own slot, and then swaps AF with AF'. Where
the slot is not expanded, A' is the slot register and F' the flags of "slot number AND 3". A few originals have the BIOS in an expanded slot; they leave
something else, and are recorded but not followed.

CLEAN-ROOM: registers after a published call.
"""
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(HERE, "..", "..", "evidence", "calsltflags_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
OURS = {"zerobas_MSX1_EU": REFS[:1], "zerobas_MSX1_JP": REFS[1:2], "zerobas_MSX2_EU": REFS[2:3], "zerobas_MSX2_JP": REFS[3:4]}
RET_AT = 0x40F0
BIOS = b"\xFD\x2A\xC0\xFC"                             # IY = (EXPTBL - 1)
OWN = b"\x21\0\x80\xDB\xA8\x0F\x0F\xE6\3\x4F\x06\0\x21\xC1\xFC\x09\xB6\x67\x2E\0\xE5\xFD\xE1"     # IY = the slot in page 1
CASES = [("CHGCAP", BIOS + b"\xAF\xDD\x21\x32\x01"), ("KILBUF", BIOS + b"\xAF\x37\xDD\x21\x56\x01"), ("own-slot", OWN + b"\xAF\xDD\x21\xF0\x40")]


def KEYS(machine):
    return [n for n, _ in CASES]


def SAME(a, b):
    return a == b


def run(machine):
    b, script = bytearray(b"AB\x10\x40" + bytes(12)), "set throttle off\n"
    for name, code in CASES:
        b += b"\xF3" + code + b"\xCD\x1C\0\xF3\x08"
        script += ("debug set_bp 0x%04X {[peek 0x4002]==0x10 && [peek 0x40F0]==0xC9 && [peek 0x4010]==0xF3} "
                   "{puts stderr \"CF %s [format %%04X [reg AF]]\"}\n" % (0x4000 + len(b), name))
        b += b"\x08"
    b += b"\x18\xFE"
    b += b"\xff" * (RET_AT - 0x4000 - len(b)) + b"\xC9"
    with tempfile.TemporaryDirectory(prefix="calsltflags_") as d:
        name = os.path.join(d, "c.rom")
        with open(name, "wb") as f:
            f.write(bytes(b) + b"\xff" * (16384 - len(b)))
        r = msxrun.start(machine, script + "after time 10 exit\nafter realtime 60 exit\n", timeout=70, args=["-carta", name])
    t = {}
    for n, v in re.findall(r"CF (\S+) (\w{4})", str(r.messages or "") + str(r.out or "")):
        t.setdefault(n, v)
    return t


def main():
    record = sys.argv[1:] == ["--record"]
    machines = REFS if record else OURS
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(machines, ex.map(run, machines)))
    lines = ["%s: %s" % (m, "  ".join("%s %s" % x for x in r.items())) for m, r in got.items()]
    print("\n".join(lines))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/calsltflags_probe.py --record\n" + "\n".join(lines) + "\n")
        return 0
    with open(OUT) as f:
        want = {l.split(": ")[0]: dict(x.rsplit(" ", 1) for x in l.strip().split(": ")[1].split("  ")) for l in f if not l.startswith("#")}
    bad = [f"{m} {k}: {got[m].get(k)}, the originals {[want[r][k] for r in rs]}" for m, rs in OURS.items() for k in KEYS(m)
           if not any(SAME(got[m].get(k), want[r][k]) for r in rs)]
    print("calsltflags_probe: %d machines, %d answers differ" % (len(got), len(bad)), *bad, sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
