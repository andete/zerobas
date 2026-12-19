#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/basdup_probe.py > evidence/AE_basdup.out
"""Which MSX-DOS kernel entries does the CF-3300's Disk BASIC enter for its file statements?

evidence/basbdos_probe.py answered it for the channels (OPEN / PRINT # / INPUT # / GET / PUT / CLOSE) and FILES.
This asks the same of the other statements -- KILL, NAME, DSKF, SAVE / LOAD (tokenised and ASCII), BSAVE /
BLOAD, COPY -- to tell which of them run on the kernel's file functions and which on a path of their own.
Same instrument: an entry counter at the kernel's measured entry addresses (our disk ROM's pins, which are the
reference's), the breakpoint limited to the disk ROM's slot; an integer per address, no register or memory read,
nothing stepped. A small and a large case per transfer verb separate per-sector from per-operation entries.
"""
import os, sys, tempfile

os.environ["ZEROBAS_REFCACHE"] = "0"                       # the counts come from a side log a cached run lacks

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import basbdos_probe as BB                                    # noqa: E402  (sets the counter up)
import hookcount_probe as HC                                  # noqa: E402
import loadrun_probe as LR                                    # noqa: E402


# The kernel functions at the entries the file statements move (our pins' names; evidence/AE_basbdos.out). The
# others are inner kernel or disk-driver entries, counted but not named.
FN = {0x4FB8: "SFIRST", 0x5006: "SNEXT", 0x436C: "FDEL", 0x4392: "FREN", 0x461D: "FMAKE", 0x4462: "FOPEN fill",
      0x47BE: "WRBLK", 0x47B2: "RDBLK", 0x456F: "FCLOSE", 0x4EDE: "SETDTA", 0x505D: "GETALLOC"}


SMALL = b"A" * 38 + b"\r\n"
BIG = (b"B" * 98 + b"\r\n") * 40
PROG_S = ["10 PRINT 1"]
PROG_L = [f"{n} PRINT \"{'X' * 60}\"" for n in range(10, 410, 10)]   # 40 lines, about 2.8 KB


def main() -> int:
    tmpd = tempfile.mkdtemp(prefix="basdup-")
    dsk = os.path.join(tmpd, "bd.dsk")
    LR.write_files(dsk, {"SMALL   TXT": SMALL, "BIG     TXT": BIG, "K1      TXT": SMALL, "N1      TXT": SMALL})
    cases = [
        ("quiet", ["REM"]),
        ("kill", ['KILL"K1.TXT"']),
        ("name", ['NAME"N1.TXT"AS"N2.TXT"']),
        ("dskf", ["PRINT DSKF(0)"]),
        ("saveS", PROG_S + ['SAVE"PS.BAS"']),
        ("saveL", PROG_L + ['SAVE"PL.BAS"']),
        ("saveA", PROG_L + ['SAVE"PA.BAS",A']),
        ("loadS", ['LOAD"PS.BAS"']),
        ("loadL", ['LOAD"PL.BAS"']),
        ("loadA", ['LOAD"PA.BAS"']),
        ("bsaveS", ['BSAVE"BS.BIN",&HC000,&HC0FF']),
        ("bsaveL", ['BSAVE"BL.BIN",&HC000,&HCFFF']),
        ("bloadS", ['BLOAD"BS.BIN"']),
        ("bloadL", ['BLOAD"BL.BIN"']),
        ("copyS", ['COPY"SMALL.TXT"TO"C1.TXT"']),
        ("copyL", ['COPY"BIG.TXT"TO"C2.TXT"']),
    ]
    got = {}
    for tag, lines in cases:
        got[tag] = HC.run(tag, lines, dsk)
        print(f"  {tag:7} {sum(got[tag].values()):7d} hit(s) over {sum(1 for v in got[tag].values() if v):3d} entr(ies)")
    base = got["quiet"]
    tags = [t for t, _ in cases if t != "quiet"]
    if all(got[t] == base for t in tags):
        sys.exit("REFUSING: no case moved a kernel entry -- the counter does not discriminate")
    print("\n=== DELTA vs quiet (entries any case moved), counts ===")
    print(f"{'entry':6} {'kernel':10} " + " ".join(f"{t:>6}" for t in tags))
    for cell in BB.PINS:
        vals = [got[t].get(cell, 0) - base.get(cell, 0) for t in tags]
        if any(vals):
            print(f"${cell:04X} {FN.get(cell, ''):10} " + " ".join(f"{v:+6d}" for v in vals))
    print("\n=== first-entry order per case (entries new against quiet) ===")
    for t in tags:
        o = HC.ORDER.get(t) or {}
        seq = sorted((q, c) for c, q in o.items() if q and not base.get(c))
        print(f"{t:7} " + " ".join(f"${c:04X}" for _, c in seq))
    print("\n=== screen tails (each case ran) ===")
    for t in tags:
        print(f"[{t}] {(HC.CAPTURE.get(t) or '')[-80:]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
