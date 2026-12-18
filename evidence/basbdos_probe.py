#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/basbdos_probe.py > evidence/AE_basbdos.out
"""Which MSX-DOS kernel entries does the CF-3300's Disk BASIC enter for its file channels?

The question behind it: does Disk BASIC write and read its channels through the kernel's own file functions,
or through a path of its own? Instrument: evidence/hookcount_probe.py's entry counter (an integer per address,
first-entry order; no register, no memory read at the breakpoint, nothing stepped), moved from the hook cells
to the kernel's measured entry addresses -- the pins of our disk ROM, which are the reference's -- with the
breakpoint limited to the disk ROM's slot (3-1 in the CF-3300's machine file), so BASIC's own code at the same
addresses in page 1 does not count. Cases pair a small and a large transfer, so per-byte / per-record /
per-operation entries separate.
"""
import glob, os, re, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import loadrun_probe as LR                                    # noqa: E402

PINS = sorted({int(m, 16) for f in glob.glob(os.path.join(REPO, "disk", "*.asm"))
               for m in re.findall(r"ds\s+\$([0-9A-F]{4}) - \$", open(f).read())} - {0x8000})
HC.CELLS = PINS
_pro = HC.prologue
HC.prologue = lambda p: tuple(s.replace("debug set_bp $a {}", "debug set_bp $a {[pc_in_slot 3 1]}") for s in _pro(p))

SMALL = b"A" * 38 + b"\r\n"
BIG = (b"B" * 98 + b"\r\n") * 40


def main() -> int:
    tmpd = tempfile.mkdtemp(prefix="basbdos-")
    dsk = os.path.join(tmpd, "bb.dsk")
    LR.write_files(dsk, {"SMALL   TXT": SMALL, "BIG     TXT": BIG})
    cases = [
        ("quiet", ["REM"]),
        ("files", ["FILES"]),
        ("writeS", ['OPEN"W1.TXT"FOR OUTPUT AS#1:PRINT#1,STRING$(38,65):CLOSE']),
        ("writeL", ['OPEN"W2.TXT"FOR OUTPUT AS#1:FOR I=1TO40:PRINT#1,STRING$(98,66):NEXT:CLOSE']),
        ("readS", ['OPEN"SMALL.TXT"FOR INPUT AS#1:A$=INPUT$(40,#1):CLOSE']),
        ("readL", ['OPEN"BIG.TXT"FOR INPUT AS#1:FOR I=1TO40:A$=INPUT$(100,#1):NEXT:CLOSE']),
        ("putS", ['OPEN"R1.DAT"AS#1LEN=32:FIELD#1,32ASA$:LSETA$="X":PUT#1,1:CLOSE']),
        ("putL", ['OPEN"R2.DAT"AS#1LEN=32:FIELD#1,32ASA$:FORI=1TO20:LSETA$="X":PUT#1,I:NEXT:CLOSE']),
        ("getL", ['OPEN"R2.DAT"AS#1LEN=32:FIELD#1,32ASA$:FORI=1TO20:GET#1,I:NEXT:CLOSE']),
    ]
    got = {}
    for tag, lines in cases:
        got[tag] = HC.run(tag, lines, dsk)
        print(f"  {tag:7} {sum(got[tag].values()):7d} hit(s) over {sum(1 for v in got[tag].values() if v):3d} entr(ies)")
    base = got["quiet"]
    if got["files"] == base:
        sys.exit("REFUSING: FILES moved no kernel entry -- the counter does not discriminate")
    print("\n=== DELTA vs quiet (entries any case moved), counts ===")
    tags = [t for t, _ in cases if t != "quiet"]
    print("entry  " + " ".join(f"{t:>7}" for t in tags))
    for cell in PINS:
        vals = [got[t].get(cell, 0) - base.get(cell, 0) for t in tags]
        if any(vals):
            print(f"${cell:04X}  " + " ".join(f"{v:+7d}" for v in vals))
    print("\n=== first-entry order per case (entries new against quiet) ===")
    for t in tags:
        o = HC.ORDER.get(t) or {}
        seq = sorted((q, c) for c, q in o.items() if q and not base.get(c))
        print(f"{t:7} " + " ".join(f"${c:04X}" for _, c in seq))
    for tag in ("writeL", "getL"):
        print(f"\n[{tag} screen tail] {(HC.CAPTURE.get(tag) or '')[-120:]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
