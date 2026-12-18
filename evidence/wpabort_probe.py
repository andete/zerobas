# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WPABORT2: COPY onto a write-protected disk, the disk-error question answered R, I, A (and A again if asked):
how many times each machine asks, and which disk calls raise the questions. CF-3300 against ours.

The DOS console session (disk_probe_dosctl's harness: a private copy of the reference DOS disk, keys typed at A>)
gets SRC.TXT, a file of our own. After boot, the `@WP` step copies the session's disk image to a second file, makes
that file read-only and inserts it: the drive now reports write-protect. Then `COPY SRC.TXT DST.TXT` and the
answers, one key each, with the screen after each.

From the `@WP` step on, openMSX breakpoints log, registers and the stack word only:
  DSKIO  the published DSKIO entry $4010: AF BC DE HL and the return address;
  DISKVE the disk-error handler's entry, word(word($F323)), when the session reaches it: AF BC DE HL, the stack word;
  50A9   the kernel's fixed entry $50A9 (the MSX-DOS kernel calls it at each warm start), and its return address.
No code bytes are read.

    python3 -u evidence/wpabort_probe.py
    python3 -u evidence/wpabort_probe.py --del   # then DEL SRC.TXT on the same disk, answered A (and A if asked)
    python3 -u evidence/wpabort_probe.py --over  # instead: COPY SRC.TXT OLD.TXT over an existing 3000-byte
                                                 # OLD.TXT (FMAKE over a file frees its chain), each question A
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
_DEL = "--del" in sys.argv[1:]
if _DEL:
    sys.argv.remove("--del")
_OVER = "--over" in sys.argv[1:]
if _OVER:
    sys.argv.remove("--over")
import disk_probe_dosctl as CTL  # noqa: E402
import probe_tmp  # noqa: E402
DS = CTL.DS

DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("wp", "@WP", 3),
    ("copy", "COPY SRC.TXT DST.TXT", 6),
    ("ans_R", "~R", 4),
    ("ans_I", "~I", 4),
    ("ans_A", "~A", 4),
    ("ans_A2", "~A", 4),
]
CTL.NOPROMPT = {"copy", "ans_R", "ans_I", "ans_A", "ans_A2"}
if _DEL:
    DS.SESSION += [("del", "DEL SRC.TXT", 6), ("del_A", "~A", 4), ("del_A2", "~A", 4)]
    CTL.NOPROMPT |= {"del", "del_A", "del_A2"}
if _OVER:
    DS.SESSION = DS.SESSION[:4] + [("over", "COPY SRC.TXT OLD.TXT", 6), ("ov_A", "~A", 4), ("ov_A2", "~A", 4),
                                   ("ov_A3", "~A", 4), ("dir", "DIR OLD.TXT", 4)]
    CTL.NOPROMPT = {"over", "ov_A", "ov_A2", "ov_A3"}

_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        _add(img, "SRC", "TXT", b"THIS IS SRC.TXT\r\n")
        if _OVER:
            _add(img, "OLD", "TXT", bytes((i % 26) + 65 for i in range(3000)))


DS.fat12_add = fat12_add

TRACE = r"""
set ::trlog [open {LOG} w]
proc __w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {($a + 1) & 0xFFFF}]]} }
proc __r {what} {
  puts $::trlog [format "%.4f %s AF=%04X BC=%04X DE=%04X HL=%04X SP=%04X stack=%04X" [machine_info time] $what \
    [reg AF] [reg BC] [reg DE] [reg HL] [reg SP] [__w16 [reg SP]]]
  flush $::trlog
}
proc __wp {} {
  set p [lindex [diska] 1]
  set ro "$p.ro.dsk"
  file copy -force $p $ro
  file attributes $ro -permissions 00444
  diska $ro
  set h [__w16 [__w16 0xF323]]
  puts $::trlog [format "write-protected copy in; DISKVE handler %04X" $h]
  debug set_bp 0x4010 {} {__r DSKIO}
  debug set_bp $h {} {__r DISKVE}
  debug set_bp 0x50A9 {} {__r 50A9-IN; set ::r50 [debug set_bp [__w16 [reg SP]] {} {__r 50A9-OUT; debug remove_bp $::r50}]}
}
"""


def main():
    if not os.path.isfile(DS.DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DS.DOS}")
        return 2
    keys = CTL.TYPEKEYS
    CTL.TYPEKEYS = keys.replace('proc typekeys {s} {\n', 'proc typekeys {s} {\n  if {$s eq "@WP"} { __wp; return }\n')
    if CTL.TYPEKEYS == keys:
        raise SystemExit("wpabort: the typekeys proc changed")
    got, logs = {}, {}
    for side, m in CTL.MACHINES:
        log = probe_tmp.tmp(f"wpabort_{side}.txt")
        if os.path.exists(log):
            os.unlink(log)
        orig = DS.tcl
        DS.tcl = lambda out, orig=orig, log=log: TRACE.replace("{LOG}", "{" + log + "}") + orig(out)
        try:
            got[side] = CTL.run(m)[0]
        finally:
            DS.tcl = orig
        logs[side] = open(log).read().splitlines() if os.path.exists(log) else []
    for tag, typed, _ in DS.SESSION[3:]:
        cf, zb = got["CF"].get(tag), got["ZB"].get(tag)
        same = cf is not None and zb is not None and cf == zb
        print(f"ROW {tag:7s} {typed!r:24s} {'SAME' if same else 'DIVERGES' if cf and zb else 'NO-READING'}")
        for side, s in (("CF", cf), ("ZB", zb)):
            rows = [r for r in (s[1] if s else []) if r.strip()]
            for r in rows[-7:]:
                print(f"   {side} |{r}")
    for side in ("CF", "ZB"):
        print(f"=== {side} disk calls from the @WP step on")
        for line in logs[side]:
            print(f"   {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
