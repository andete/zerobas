#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/printspeed_probe.py [LABEL]
"""How long PRINT# / INPUT$ / PUT take in Disk BASIC: the CF-3300 against ours.

One BASIC line per case times itself with TIME (frames) and prints the count; seconds = frames / the machine's
frame rate (the CF-3300 60 Hz, ours EU 50 Hz). A black box: the screen is the only reading.
"""
import os, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import loadrun_probe as LR                                    # noqa: E402
import omsx_repl                                              # noqa: E402

MACHINES = [("CF", "National_CF-3300", 60), ("ZB", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 50)]
CASES = [
    ("write16k", 'T=TIME:OPEN"W.TXT"FOR OUTPUT AS#1:FORI=1TO160:PRINT#1,STRING$(98,66):NEXT:CLOSE:PRINT"T=";TIME-T'),
    ("read16k", 'T=TIME:OPEN"W.TXT"FOR INPUT AS#1:FORI=1TO160:A$=INPUT$(100,#1):NEXT:CLOSE:PRINT"T=";TIME-T'),
    ("put100", 'T=TIME:OPEN"R.DAT"AS#1LEN=32:FIELD#1,32ASA$:FORI=1TO100:LSETA$="X":PUT#1,I:NEXT:CLOSE:PRINT"T=";TIME-T'),
    ("get100", 'T=TIME:OPEN"R.DAT"AS#1LEN=32:FIELD#1,32ASA$:FORI=1TO100:GET#1,I:NEXT:CLOSE:PRINT"T=";TIME-T'),
]


def main() -> int:
    label = sys.argv[1] if len(sys.argv) > 1 else ""
    tmpd = tempfile.mkdtemp(prefix="pspeed-")
    for tag, mach, hz in MACHINES:
        dsk = os.path.join(tmpd, f"{tag}.dsk")
        LR.write_files(dsk, {"X       TXT": b"x\r\n"})
        caps = omsx_repl.run_cases(mach, [("direct", [c for _, c in CASES])], batch=False, reset=HC.RESET,
                                   boot=HC.BOOT, step=90.0, cap_gap=HC.CAP_GAP, diska=dsk, capture="screen")
        scr = (caps or [""])[0] or ""
        import re
        vals = [int(v) for v in re.findall(r"T=\s*(-?\d+)", scr)]
        for (name, _), v in zip(CASES, vals):
            print(f"{label:8} {tag} {name:9} {v:6d} frames = {v / hz:6.2f} s")
        if len(vals) != len(CASES):
            print(f"{label:8} {tag} READ {len(vals)} of {len(CASES)}: {scr[-300:]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
