#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/printspeed_probe.py [LABEL]
"""How long PRINT# / INPUT$ / PUT take in Disk BASIC: the CF-3300 against ours.

One BASIC line per case times itself with TIME (frames) and prints the count; seconds = frames / the machine's
frame rate (the CF-3300 60 Hz, ours EU 50 Hz). TIME is not the wall clock: the CF-3300 counts few interrupts
while its disk transfers run, ours keeps counting. So each line also POKEs a marker into $D000 at its start
and end, and a write watchpoint there logs openMSX's emulated time: `wall`, the real seconds. Black boxes
both: the screen and a RAM cell.
"""
import os, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import loadrun_probe as LR                                    # noqa: E402
os.environ["ZEROBAS_REFCACHE"] = "0"                          # the wall times are a side log a cached screen skips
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
        log = os.path.join(tmpd, f"{tag}.log")
        pro = (f"set __wf [open {{{log}}} w]",
               "debug set_watchpoint write_mem 0xD000 {} { puts $::__wf [format {%d:%.4f} $::wp_last_value "
               "[machine_info time]]; flush $::__wf }")
        lines = [f"POKE&HD000,{i + 1}:{c}:POKE&HD000,0" for i, (_, c) in enumerate(CASES)]
        caps = omsx_repl.run_cases(mach, [("direct", lines)], batch=False, reset=HC.RESET,
                                   boot=HC.BOOT, step=90.0, cap_gap=HC.CAP_GAP, diska=dsk, capture="screen",
                                   prologue=pro)
        wall, t0 = {}, {}
        for x in (open(log).read().split() if os.path.exists(log) else []):
            k, t = x.split(":")
            k, t = int(k), float(t)
            if k:
                t0["cur"] = (k, t)
            elif "cur" in t0:
                wall[t0["cur"][0]] = t - t0["cur"][1]
                del t0["cur"]
        scr = (caps or [""])[0] or ""
        import re
        vals = [int(v) for v in re.findall(r"T=\s*(-?\d+)", scr)]
        for i, ((name, _), v) in enumerate(zip(CASES, vals)):
            w = wall.get(i + 1)
            print(f"{label:8} {tag} {name:9} {v:6d} frames = {v / hz:6.2f} s TIME, wall "
                  + (f"{w:6.2f} s" if w is not None else "  ?"))
        if len(vals) != len(CASES):
            print(f"{label:8} {tag} READ {len(vals)} of {len(CASES)}: {scr[-300:]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
