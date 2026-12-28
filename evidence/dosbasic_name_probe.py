#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What does MSX-DOS's BASIC command do with the name behind it?

CLEAN-ROOM: typed commands and the text screen; the programs on the disk read BUF ($F55E up), BASIC's input line, and nothing else.

python3 evidence/dosbasic_name_probe.py DOS-DISK MACHINE[+EXT]...   (a 720 KB MSX-DOS 1 boot disk; a copy of it is used)
The disk gets AUTOEXEC.BAS (prints AUTO RAN), HELLO.BAS and AB.BAS: both print BUF+9 up to the 0 of the line, in hex, then their name.
Each command line is typed at A> after a CALL SYSTEM. Output: per machine and command, the screen under the start-up lines.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(R, p) for p in ("probes/lib", "tools", "probes/dos2")]
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl  # noqa: E402

CMDS = ["BASIC", "BASIC HELLO.BAS", "BASIC   HELLO.BAS", "basic hello.bas", "BASIC HELLO", "BASIC NOPE.BAS", "BASIC A:HELLO.BAS",
        "BASIC HELLO.BAS FOO", "BASIC HELLO.BAS ", 'BASIC "HELLO.BAS"', "BASIC AB.BAS,R", "BASIC AB.BAS:PRINT 5", "BASIC/HELLO.BAS",
        "BASIC 1234567890123456789012", "BASIC AUTOEXEC.BAS"]


def lister(name):
    """10 I=&HF567 / 20 PRINT HEX$(PEEK(I));" "; / 30 I=I+1:IF I<&HF56B OR PEEK(I)<>0 THEN 20 / 40 PRINT:PRINT "name", tokenised."""
    peek = b"\xff\x97(I)"
    lines = [(10, b"I\xef\x0c\x67\xf5"), (20, b"\x91 \xff\x9b(" + peek + b')\x3b" "\x3b'),
             (30, b"I\xefI\xf1\x12:\x8b I\xf0\x0c\x6b\xf5 \xf7 " + peek + b"\xf0\xee\x11 \xda \x0e\x14\x00"),
             (40, b'\x91:\x91 "' + name + b' RAN"')]
    out, at = b"\xff", 0x8001
    for n, t in lines:
        at += len(t) + 5
        out += bytes((at & 255, at >> 8, n, 0)) + t + b"\x00"
    return out + b"\x00\x00"


def run(job):
    spec, disk, cmds = job
    m, *ext = spec.split("+")
    with tempfile.TemporaryDirectory(prefix="dbn_") as d:
        img = bytearray(open(disk, "rb").read())
        fat12_add(img, "AUTOEXEC", "BAS", b'10 PRINT "AUTO RAN"\r\n\x1a')
        fat12_add(img, "HELLO", "BAS", lister(b"HELLO"))
        fat12_add(img, "AB", "BAS", lister(b"AB"))
        open(d + "/a.dsk", "wb").write(img)
        t = "set save_settings_on_exit false\nset renderer none\nset sound_driver null\nset throttle off\n" + omsx_repl.key_proc()
        t += "set ::o [open {%s/o} w]\nfconfigure $::o -buffering line -encoding utf-8\n" % d
        t += 'proc shot {n} { if {[catch {get_screen} s]} { set s "(no text screen)" }; puts $::o "=== $n\\n$s" }\n'
        at = 24.0
        for line, wait in (("", 4), ("", 5)):
            t += 'after time %s { __key "%s\\r" }\n' % (at, line)
            at += wait
        for i, c in enumerate(cmds):
            q = c.replace('"', '\\"')
            t += 'after time %s { __key "%s\\r" }\n' % (at, q)
            at += 17
            t += "after time %s { shot %d }\n" % (at - 0.3, i)
            t += 'after time %s { __key "CALL SYSTEM\\r" }\n' % at
            at += 12
        t += "after time %s { close $::o; exit }\n" % at
        open(d + "/t", "w").write(t)
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-diska", d + "/a.dsk", "-script", d + "/t"]
        try:
            subprocess.run(op.guarded(cmd), capture_output=True, timeout=110)
        except subprocess.TimeoutExpired:
            pass
        out = []
        for b in open(d + "/o", encoding="utf-8", errors="replace").read().split("=== ")[1:]:
            n, _, s = b.partition("\n")
            rows = [x.strip() for x in s.split("\n") if x.strip() and not x.strip().startswith("color")]
            k = max([i for i, x in enumerate(rows) if x.startswith("Disk BASIC")] or [-1])
            out.append(f"  {cmds[int(n)]:32s} " + " | ".join(rows[k + 1:]))
        return spec, out


if __name__ == "__main__":
    jobs = [(m, sys.argv[1], CMDS[i:i + 5]) for m in sys.argv[2:] for i in range(0, len(CMDS), 5)]
    with ThreadPoolExecutor(8) as p:
        last = None
        for spec, out in p.map(run, jobs):
            if spec != last:
                print("##", spec)
            last = spec
            print("\n".join(out))
