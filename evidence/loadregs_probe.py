#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/loadregs_probe.py > evidence/AE_loadregs.out
"""How the CF-3300's Disk BASIC reads a LOAD / BLOAD through the kernel: every SFIRST / FOPEN / RDBLK / FCLOSE
call with its registers (RDBLK's HL = the bytes asked, the DTA = where they land), and on return the registers
and the FCB, each stamped with machine_info time -- the logging of evidence/basbdos_regs_probe.py (breakpoints at
the kernel's entries and at the return word only; registers and RAM, no code read, nothing stepped).

Files made first on the same disk by the CF-3300 itself: B256.BIN (BSAVE &HC000..&HC0FF), B4K.BIN (BSAVE
&HC000..&HCFFF), P.BAS (a tokenised program of 45 lines, about 3.5 KB), P.ASC (the same, SAVE ,A).
"""
import os, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import basbdos_regs_probe as BR                               # noqa: E402
import omsx_repl                                              # noqa: E402

os.environ["ZEROBAS_REFCACHE"] = "0"                          # the log is a side file: a cached screen skips the run


def main() -> int:
    tmpd = tempfile.mkdtemp(prefix="loadregs-")
    dsk = os.path.join(tmpd, "lr.dsk")
    with open(os.path.join(REPO, "disk", "empty720.dsk"), "rb") as f, open(dsk, "wb") as g:
        g.write(f.read())
    prog = [f'{10 * i} PRINT "{chr(65 + i % 26) * 70}"' for i in range(1, 46)]
    omsx_repl.run_cases(HC.REF, [("direct", ['BSAVE"B256.BIN",&HC000,&HC0FF', 'BSAVE"B4K.BIN",&HC000,&HCFFF'] + prog
                                  + ['SAVE"P.BAS"', 'SAVE"P.ASC",A', 'NEW', 'FILES'])],
                        batch=False, reset=HC.RESET, boot=HC.BOOT, step=3.0, cap_gap=HC.CAP_GAP, diska=dsk,
                        capture="screen")
    cases = [
        ("bload256", ['BLOAD"B256.BIN"']),
        ("bload4k", ['BLOAD"B4K.BIN"']),
        ("bload4k,S", ['SCREEN 0:BLOAD"B4K.BIN",S']),
        ("load", ['LOAD"P.BAS"']),
        ("loadasc", ['LOAD"P.ASC"']),
    ]
    for tag, lines in cases:
        fd, log = tempfile.mkstemp(prefix=f"lr-{tag}-", suffix=".txt")
        os.close(fd)
        omsx_repl.run_cases(HC.REF, [("direct", lines)], batch=False, reset=HC.RESET, boot=HC.BOOT, step=6.0,
                            cap_gap=HC.CAP_GAP, diska=dsk, capture="screen", prologue=BR.prologue(log))
        print(f"=== {tag}: {lines[0]}")
        rows = open(log).read().rstrip().split("\n")
        for r in rows:
            # the FCB / DTA dumps are long; keep the registers, the DTA and the FCB's size / random record
            print("  " + (r[:150] if len(r) > 150 else r).strip())
        os.unlink(log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
