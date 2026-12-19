#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys typed at MSX-DOS's FORMAT, the screen read from VRAM; a breakpoint at the published
# $4025 FORMAT entry reads the stack's return address, and one there reads A and F. No code read.
# command: python3 -u evidence/fmtkeys_probe.py > evidence/AE_fmtkeys.out; MODE=bas CASES="drvC drvb drvctlc keyctlc chctlc" python3 -u evidence/fmtkeys_probe.py >> evidence/AE_fmtkeys.out
"""D-FMTKEYS: MSX-DOS's FORMAT, the keys at its two questions -- the references against ours.

Each case on a fresh copy of the DOS disk; after the last key nothing more is typed, and the screen is read.
  drvC drvA drvb drv1 drvcr   the drive question answered C / A / b / 1 / RETURN, then `a` once it asks again (if it
                              does), then choice 1 and a key: does the key re-ask, and is it echoed?
  drvctlc                     Ctrl-C at the drive question.
  ahead1crx                   at the choice, `1`, RETURN, `x` typed at once: a key buffer flushed before "Strike a
                              key" leaves nothing to start the format (it waits); else RETURN or x starts it.
  ahead1x                     the same with `1x`.
  keyctlc                     choice 1, then Ctrl-C at "Strike a key when ready".
  chctlc                      Ctrl-C at the choice question.
MODE=bas: the same keys at Disk BASIC's CALL FORMAT (disk/test720.dsk in the drive, no DOS).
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

MACHINES = tuple(x for x in (("CF", "National_CF-3300"), ("VG", "REF_VG_8020_NMS_1200"),
                             ("ZB", os.environ.get("ZEROBAS_OURS_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")))
                 if x[0] in os.environ.get("SIDES", "CF VG ZB").split())
ONLY = os.environ.get("CASES", "").split()
BAS = os.environ.get("MODE") == "bas"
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
DRV = [("(A,B)", None)]
CASES = {
    "drvC": [("(A,B)", "c"), ("(A,B)", "a"), ("1 - ", "1"), ("trike a key", " ")],
    "drvA": [("(A,B)", "A"), ("1 - ", "1"), ("trike a key", " ")],
    "drvb": [("(A,B)", "b"), ("1 - ", "1"), ("trike a key", " "), ("drive B:", " ")],
    "drv1": [("(A,B)", "1"), ("(A,B)", "a"), ("1 - ", "1"), ("trike a key", " ")],
    "drvcr": [("(A,B)", r"\r"), ("(A,B)", "a"), ("1 - ", "1"), ("trike a key", " ")],
    "drvctlc": [("(A,B)", "^C")],
    "ahead1crx": [("(A,B)", "a"), ("1 - ", r"1\rx")],
    "ahead1x": [("(A,B)", "a"), ("1 - ", "1x")],
    "keyctlc": [("(A,B)", "a"), ("1 - ", "1"), ("trike a key", "^C")],
    "chctlc": [("(A,B)", "a"), ("1 - ", "^C")],
}


def steps_tcl(steps, limit):
    # FA.steps_tcl with one addition: "^C" is CTRL held in the key matrix (row 6 bit 1) while `c` is typed.
    rows = " ".join("{" + "{" + w + "} {" + k + "}" + "}" for w, k in steps)
    return FA.SCREEN_TCL + f"""
set ::__steps [list {rows}]
set ::__i 0
proc __key {{k}} {{
  if {{$k eq "^C"}} {{ keymatrixdown 6 2; after time 0.1 {{type c}}; after time 0.5 {{keymatrixup 6 2}}; return }}
  type [subst -nocommands -novariables $k]
}}
proc __poll {{}} {{
  if {{[machine_info time] > {limit}}} {{ __dump TIMEOUT; emit "STUCK $::__i"; emit "END"; exit }}
  set row [lindex $::__steps $::__i]
  if {{[string first [lindex $row 0] [__scr]] >= 0}} {{
    emit "STEP $::__i [format %.1f [machine_info time]]"
    incr ::__i
    if {{$::__i == [llength $::__steps]}} {{
      after time 1.0 {{ __dump DONE; emit "END"; exit }}
      return
    }}
    after time 0.3 [list __key [lindex $row 1]]
    after time 1.5 __poll
    return
  }}
  after time 0.25 __poll
}}
after time 1.0 __poll
"""


def main():
    for case in [c for c in CASES if not ONLY or c in ONLY]:
        for side, m in MACHINES:
            tmpd = tempfile.mkdtemp(prefix="fmtkeys_")
            d = os.path.join(tmpd, "dos.dsk")
            if BAS:
                shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), d)
                st = CASES[case] + [(NEVER, "")]
                lines = OmsxRun(machine=m, diska=d).run_job_raw(
                    'emit "END"; exit', settle=95, arm=steps_tcl(st, 70), keys=r"\rCALL FORMAT\r", keys_at=15.0,
                    timeout=500)
            else:
                shutil.copyfile(DEFAULT_DOS_DISK, d)
                st = [("Enter new date", r"\r"), ("A>", r"format\r")] + CASES[case] + [(NEVER, "")]
                lines = OmsxRun(machine=m, diska=d).run_job_raw(
                    'emit "END"; exit', settle=95, arm=BP + steps_tcl(st, 70), timeout=500)
            shutil.rmtree(tmpd, ignore_errors=True)
            steps_done = [ln.split()[1] for ln in lines if ln.startswith("STEP ")]
            print(f"=== {'bas ' if BAS else ''}{case} {side}  (steps reached: {len(steps_done)} of {len(st) - 1})")
            for ln in lines:
                if ln.startswith(("ENTER", "RET4025")):
                    print("   " + ln.strip())
            rows = []
            for ln in lines:
                if ln.startswith("SCREEN "):
                    _, tag, r1, blob = ln.split(" ", 3)
                    data = bytes.fromhex(blob.strip())
                    cols = 40 if int(r1) & 0x10 else 32
                    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in data[r * cols:(r + 1) * cols]).rstrip()
                            for r in range(24)]
            while rows and not rows[-1]:
                rows.pop()
            i = max([k for k, r in enumerate(rows) if r.strip().lower().endswith((">format", "call format"))] or [0])
            for r in rows[i:]:
                print(f"   |{r}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
