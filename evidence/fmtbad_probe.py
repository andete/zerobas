#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys typed at MSX-DOS's FORMAT, the screen read from VRAM; a breakpoint at the published
# $4025 FORMAT entry reads the stack's return address, and a second one there reads A and F. No code read.
# command: python3 -u evidence/fmtbad_probe.py > evidence/AE_fmtbad.out
"""D-FMTBADCHOICE: MSX-DOS's FORMAT, drive A, then a choice key outside the list, CF-3300 against ours.

Cases (each on a fresh copy of the DOS disk):
  1key   a valid choice, then the key: the wording to compare with.
  5key, 8key   the first keys past the list, then the key.  a, colon   a letter, the character after 9.
  9      `9` at the choice question, then nothing for a while: the screen.
  9key   `9`, then a key struck at whatever comes next, then the screen.
  9then1 `9`, then `1`: does the 1 start a format (ours, reported) or not.
  0      `0` instead of 9.  esc  ESC.  cr  RETURN.
For each: what $4025 returned (A, F) if it returned, and the screen.

    python3 -u evidence/fmtbad_probe.py
"""
import os
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import fmtdos_acceptance as FA  # noqa: E402
from disk_bdos_acceptance import DEFAULT_DOS_DISK  # noqa: E402
from omsx_session import OmsxRun  # noqa: E402

MACHINES = tuple(x for x in (("CF", "National_CF-3300"), ("ZB", os.environ.get("ZEROBAS_OURS_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")))
                 if x[0] in os.environ.get("SIDES", "CF ZB").split())
ONLY = os.environ.get("CASES", "").split()
BP = r"""
set ::__ret ""
debug set_bp 0x4025 {[expr {$::__ret eq ""}]} {
  set sp [reg SP]
  set ::__ret [expr {[debug read memory $sp] + 256 * [debug read memory [expr {$sp + 1}]]}]
  set ::__sp [expr {$sp + 2}]
  emit "ENTER 4025 ret [format %04X $::__ret]"
  set ::__rbp [debug set_bp $::__ret {[expr {[reg SP] == $::__sp}]} {
    emit "RET4025 A [format %02X [reg A]] F [format %02X [expr {[reg AF] & 255}]]"
    debug remove_bp $::__rbp
  }]
}
"""
NEVER = "QQQNEVERQQQ"
CASES = {
    "1key": [("1", "trike a key")],
    "5key": [("5", "trike a key")],
    "8key": [("8", "trike a key")],
    "a": [("a", None)],
    "colon": [(":", None)],
    "9": [("9", None)],
    "9key": [("9", "trike a key")],
    "9then1": [("9", None), ("1", None)],
    "0": [("0", None)],
    "esc": [(r"\x1b", None)],
    "cr": [(r"\r", None)],
}


def steps(case):
    s = [("Enter new date", r"\r"), ("A>", r"format\r"), ("(A,B)", "a")]
    keys = CASES[case]
    s.append(("double track", keys[0][0]))
    for i, (k, wait) in enumerate(keys):
        nxt = keys[i + 1][0] if i + 1 < len(keys) else None
        if wait:
            s.append((wait, " "))
        elif nxt:
            s.append(("double track", nxt))   # already on screen: types the next key at once
    s.append((NEVER, ""))
    return s


def main():
    for case in [c for c in CASES if not ONLY or c in ONLY]:
        for side, m in MACHINES:
            tmpd = tempfile.mkdtemp(prefix="fmtbad_")
            d = os.path.join(tmpd, "dos.dsk")
            shutil.copyfile(DEFAULT_DOS_DISK, d)
            lines = OmsxRun(machine=m, diska=d).run_job_raw(
                'emit "END"; exit', settle=95, arm=BP + FA.steps_tcl(steps(case), 90), timeout=500)
            shutil.rmtree(tmpd, ignore_errors=True)
            print(f"=== {case} {side}")
            for ln in lines:
                if ln.startswith(("ENTER", "RET4025", "STUCK")):
                    print("   " + ln.strip())
            rows = []
            for ln in lines:
                if ln.startswith("SCREEN "):
                    _, tag, r1, blob = ln.split(" ", 3)
                    data = bytes.fromhex(blob.strip())
                    cols = 40 if int(r1) & 0x10 else 32
                    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in data[r * cols:(r + 1) * cols]).rstrip()
                            for r in range(24)]
            rows = [r for r in rows if r]
            i = max([k for k, r in enumerate(rows) if "format" in r.lower()] or [0])
            for r in rows[i:]:
                print(f"   |{r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
