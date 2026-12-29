#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MSX-DOS 1 on an MSX-DOS 2 kernel: Microsoft's MSXDOS.SYS and COMMAND.COM do the same things on kernel 2.20 and on ours, and every screen is compared.

    dos2dos1.py --rom build/dos2.rom [SESSION ...]

Live on both, for the MSX-DOS 1 disk is not ours to publish (omsx_session.dos_disk says where it is looked for). The disks are copies. The longer session of
commands is disk_probe_dossession.py, which `make dos2-check-dos1` runs too."""
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

import dos2entries as e
import probe_tmp  # noqa: F401  (this session's own temporary folder)

sys.path.insert(0, os.path.join(e.d.ROOT, "probes", "lib"))
from omsx_session import dos_disk  # noqa: E402

STOP = "<CTRL+STOP>"
# what is typed, and the seconds until the screen is read
SESSIONS = {
    "format": (("FORMAT\r", 3), ("Z", 2), ("A", 2), ("9", 2), ("1", 2), ("\x03", 3), ("FORMAT\r", 3), ("\x03", 3), ("FORMAT\r", 3), ("A", 2), ("1", 2), ("\x03", 3),
               ("FORMAT\r", 3), ("a", 2), ("1", 2), (" ", 45), ("DIR\r", 5)),
    "basic": (("BASIC P.BAS\r", 8), ('FILES"P.*"\r', 4), ("CALL SYSTEM\r", 8), ("DIR P.BAS\r", 5), ("BASIC\r", 8), ("PRINT HEX$(PEEK(&HFC4B));FRE(0)\r", 3),
              ('RUN"X.BAS\r', 9), ('FILES"X.*"\r', 4)),
    "lower": (("BASIC Y.BAS\r", 10), ("PRINT HEX$(PEEK(&HFC4B));FRE(0)\r", 3), ('RUN"Y.BAS\r', 10), ("PRINT HEX$(PEEK(&HFC4B));FRE(0)\r", 3), ('FILES"X.*"\r', 4),
              ("CALL SYSTEM\r", 8), ("DIR P.BAS\r", 5), ("BASIC P.BAS\r", 8), ("PRINT HEX$(PEEK(&HFC4B));FRE(0)\r", 3)),
    "break": (("\x03", 3), (STOP, 3), ("PAUSE\r", 3), ("\x03", 3), ("PAUSE\r", 3), (STOP, 3), ("COPY CON NEW.TXT\r", 4), ("ONE\r", 2), ("TWO\r", 2), ("\x1a\r", 6), ("A", 4),
              ("TYPE NEW.TXT\r", 4), ("COPY CON X.TXT\r", 4), ("ONE\r", 2), ("\x03", 4), ("DIR X.TXT\r", 5), ("DIR B:\r", 5)),
}
TCL = r"""
set save_settings_on_exit false; set throttle off
set ::o [open {%(out)s} w]
%(key)s
proc sh {n} { if {[catch {get_screen} s]} { set s "no text" }; puts $::o "STEP $n\n$s" }
proc stop {} { keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 { keymatrixup 6 2; keymatrixup 7 16 } }
after time 18 { sh start }
"""


def run(args, name):
    with tempfile.TemporaryDirectory(prefix="dos2dos1_") as td:
        p = lambda n: os.path.join(td, n)  # noqa: E731
        img = bytearray(open(dos_disk(), "rb").read())
        e.d.fat12_add(img, "P", "BAS", b'10 PRINT"RUNS";1+1\r\n20 PRINT FRE(0)\r\n\x1a')
        # a program that calls $4022, as a memory manager does: Disk BASIC starts again
        e.d.fat12_add(img, "X", "BAS", b'10 FORI=0TO12:READA$:POKE&HD000+I,VAL("&H"+A$):NEXT:DEFUSR=&HD000:PRINT"NOW":A=USR(0):PRINT"BACK"\r\n'
                                       b'20 DATA 3A,48,F3,F5,FD,E1,DD,21,22,40,C3,1C,0\r\n\x1a')
        # the same, but first it keeps 512 bytes for itself, by lowering the word at $F349
        e.d.fat12_add(img, "Y", "BAS", b'10 FORI=0TO20:READA$:POKE&HD000+I,VAL("&H"+A$):NEXT:DEFUSR=&HD000:PRINT"NOW":A=USR(0):PRINT"BACK"\r\n'
                                       b'20 DATA 2A,49,F3,25,25,22,49,F3,3A,48,F3,F5,FD,E1,DD,21,22,40,C3,1C,0\r\n\x1a')
        open(p("d.dsk"), "wb").write(img)
        t, tcl = 18.5, TCL % dict(out=p("o"), key=e.d.omsx_repl.key_proc())
        for i, (keys, wait) in enumerate(SESSIONS[name]):
            quoted = "".join("\\x%02x" % ord(c) if not c.isalnum() else c + "" for c in keys)
            tcl += f"after time {t} {{ {'stop' if keys == STOP else '__key [subst {' + quoted + '}]'} }}\nafter time {t + wait - 0.2:.1f} {{ sh {i} }}\n"
            t += wait
        open(p("t.tcl"), "w").write(tcl + f"after time {t} {{ close $::o; exit }}\n")
        r = subprocess.run(e.d.omsx_preflight.guarded([e.d.omsx_preflight.find_omsx(), *args, "-diska", p("d.dsk"), "-command", "set renderer none",
                                                       "-script", p("t.tcl")]), capture_output=True, timeout=110)
        text = open(p("o"), encoding="latin1").read() if os.path.exists(p("o")) else "no output: " + r.stderr.decode()
        after = open(p("d.dsk"), "rb").read()
    steps = [re.sub(r"\d+-\d+-\d+ +\d+:\d\d[ap]", "(now)", x) for x in text.split("STEP ")[1:]] or [text]
    return steps, after


def main():
    a = sys.argv[1:]
    names = a[2:] or list(SESSIONS)
    ref, ours = [*e.NMS, "-ext", "msxdos2"], [*e.NMS, "-cart", a[1], "-romtype", "MSXDOS2"]
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        got = list(ex.map(lambda j: run(*j), [(k, n) for n in names for k in (ref, ours)]))
    bad = 0
    for i, n in enumerate(names):
        (want, wdisk), (have, hdisk) = got[2 * i], got[2 * i + 1]
        steps = ["start"] + [k for k, _ in SESSIONS[n]]
        diff = [j for j, (x, y) in enumerate(zip(want, have)) if x != y]
        whole = len(want) == len(have) == len(steps)
        same = "" if n != "format" or wdisk[0x200:] == hdisk[0x200:] else ", but the formatted disks differ"     # the boot sector holds a random number
        print(f"{'ok  ' if whole and not diff and not same else 'FAIL'} {n}: {len(want) - len(diff)} of {len(steps)} screens the same{same}")
        bad += bool(diff) or not whole or bool(same)
        for j in diff[:1]:
            print(f"  after {steps[j]!r}\n" + "\n".join(f"  {x.rstrip()[:39]:39s} | {y.rstrip()[:39]}" for x, y in zip(want[j].splitlines(), have[j].splitlines()) if x.strip() or y.strip()))
        if "-v" in os.environ.get("DOS2DOS1", ""):
            print(want[-1])
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
