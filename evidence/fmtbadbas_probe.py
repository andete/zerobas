#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys typed at Disk BASIC's CALL FORMAT, the screen read from VRAM. No code read.
# command: python3 -u evidence/fmtbadbas_probe.py > evidence/AE_fmtbadbas.out
"""D-FMTBADCHOICE, the BASIC side: CALL FORMAT, drive A, then a choice key, CF-3300 against ours.

Cases: 1 (valid), 5 and 9 (digits past the list), each followed by a key at "strike a key"; `a` (a letter).
Each on a fresh copy of disk/test720.dsk; the screen after.

    python3 -u evidence/fmtbadbas_probe.py
"""
import os
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
import fmtdos_acceptance as FA  # noqa: E402
from omsx_session import OmsxRun  # noqa: E402

MACHINES = tuple(x for x in (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK")) if x[0] in os.environ.get("SIDES", "CF ZB").split())
NEVER = "QQQNEVERQQQ"


def main():
    for key in ("1", "5", "9", "a"):
        for side, m in MACHINES:
            tmpd = tempfile.mkdtemp(prefix="fmtbadbas_")
            d = os.path.join(tmpd, "a.dsk")
            shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), d)
            steps = [("(A,B)", "a"), ("double track", key)]
            if key != "a":
                steps.append(("trike a key", " "))
            steps.append((NEVER, ""))
            lines = OmsxRun(machine=m, diska=d).run_job_raw(
                'emit "END"; exit', settle=95, arm=FA.steps_tcl(steps, 90), keys=r"\rCALL FORMAT\r", keys_at=15.0,
                timeout=500)
            shutil.rmtree(tmpd, ignore_errors=True)
            print(f"=== {key} {side}")
            for ln in lines:
                if ln.startswith("SCREEN "):
                    _, tag, r1, blob = ln.split(" ", 3)
                    data = bytes.fromhex(blob.strip())
                    cols = 40 if int(r1) & 0x10 else 32
                    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in data[r * cols:(r + 1) * cols]).rstrip()
                            for r in range(24)]
                    rows = [r for r in rows if r]
                    i = max([k for k, r in enumerate(rows) if "CALL FORMAT" in r] or [0])
                    for r in rows[i:]:
                        if not r.strip()[:1].isdigit() or "?" in r:
                            print(f"   |{r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
