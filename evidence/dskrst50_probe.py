# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WPABORT2: is the CF-3300's DSKRST ($509F) the same routine as the warm start's $50A9, and does $50A9 set the DTA?

The DOS console session (disk_probe_dosctl's harness, the reference DOS disk) gets two programs of our own:
DTA9.COM (SETDTA $9000, then `ret`: the warm start) and DSKR.COM (BDOS 0Dh DSKRST, then `ret`). From the `@TR`
step on, openMSX breakpoints at the fixed entries $509F and $50A9 and at the return address each one finds on the
stack log the registers, the stack word and the DTA cell $F23D (work-area RAM). No code bytes are read.

    python3 -u evidence/dskrst50_probe.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dosctl as CTL  # noqa: E402
import probe_tmp  # noqa: E402
DS = CTL.DS

DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("tr", "@TR", 2),
    ("dta9", "DTA9", 4),
    ("dskr", "DSKR", 4),
]
CTL.NOPROMPT = set()
_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        _add(img, "DTA9", "COM", bytes([0x11, 0x00, 0x90, 0x0E, 0x1A, 0xCD, 0x05, 0x00, 0xC9]))
        _add(img, "DSKR", "COM", bytes([0x0E, 0x0D, 0xCD, 0x05, 0x00, 0xC9]))


DS.fat12_add = fat12_add

TRACE = r"""
set ::trlog [open {LOG} w]
proc __w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {($a + 1) & 0xFFFF}]]} }
proc __r {what} {
  puts $::trlog [format "%.4f %s AF=%04X BC=%04X DE=%04X HL=%04X SP=%04X stack=%04X DTA(F23D)=%04X" \
    [machine_info time] $what [reg AF] [reg BC] [reg DE] [reg HL] [reg SP] [__w16 [reg SP]] [__w16 0xF23D]]
  flush $::trlog
}
proc __ent {what} {
  __r "$what-IN"
  set id [debug set_bp [__w16 [reg SP]] {} "__r $what-OUT; debug remove_bp \[set ::bp_$what\]"]
  set ::bp_$what $id
}
proc __tr {} {
  puts $::trlog "trace on"
  debug set_bp 0x509F {} {__ent 509F}
  debug set_bp 0x50A9 {} {__ent 50A9}
}
"""


def main():
    keys = CTL.TYPEKEYS
    CTL.TYPEKEYS = keys.replace('proc typekeys {s} {\n', 'proc typekeys {s} {\n  if {$s eq "@TR"} { __tr; return }\n')
    for side, m in CTL.MACHINES:
        log = probe_tmp.tmp(f"dskrst50_{side}.txt")
        if os.path.exists(log):
            os.unlink(log)
        orig = DS.tcl
        DS.tcl = lambda out, orig=orig, log=log: TRACE.replace("{LOG}", "{" + log + "}") + orig(out)
        try:
            got = CTL.run(m)[0]
        finally:
            DS.tcl = orig
        print(f"=== {side} {m}")
        for tag in ("dta9", "dskr"):
            rows = [r for r in (got.get(tag) or (None, []))[1] if r.strip()]
            print(f"   screen after {tag}: " + " / ".join(rows[-2:]))
        for line in (open(log).read().splitlines() if os.path.exists(log) else []):
            print(f"   {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
