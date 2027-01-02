#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What does MSX-DOS's BASIC command do with the name behind it?

CLEAN-ROOM: typed commands and the text screen; the programs on the disk read BUF ($F55E up), BASIC's input line, and nothing else.

python3 probes/disk/dosbasic_name_probe.py DOS-DISK MACHINE[+EXT]...   (a 720 KB MSX-DOS 1 boot disk; a copy of it is used)
The disk gets AUTOEXEC.BAS (prints AUTO RAN), HELLO.BAS and AB.BAS: both print BUF+9 up to the 0 of the line, in hex, then their name.
Each command line is typed at A> after a CALL SYSTEM. Output: per machine and command, the screen under the start-up lines.
--check in front: which program ran, or the error, against the four machines in dosbasic_name_ref.out; exit 1 when one differs.
(An FS-A1GT, dosbasic_name_gt.out, words two errors otherwise; our one disk ROM follows the four, on a turbo R too.)
+claim behind a machine: a cartridge of our own that takes 240 bytes under HIMEM at the start.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, p) for p in ("probes/lib", "tools", "probes/dos2")]
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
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


def claim():
    """A 32 KB cartridge whose INIT lowers HIMEM ($FC4A) by 240: LD HL,(HIMEM) / LD DE,-240 / ADD HL,DE / LD (HIMEM),HL / RET."""
    return b"AB\x10\x40".ljust(16, b"\0") + bytes.fromhex("2a4afc1110ff19224afcc9").ljust(32752, b"\xff")


def run(job):
    spec, disk, cmds = job
    m, *ext = spec.split("+")
    cart = "claim" in ext
    ext = [e for e in ext if e != "claim"]
    two = ext and ("DISK" in m or m.startswith("Philips_NMS_8250"))  # two interfaces: the disk in both, whichever is A:
    with tempfile.TemporaryDirectory(prefix="dbn_") as d:
        img = bytearray(open(disk, "rb").read())
        fat12_add(img, "AUTOEXEC", "BAS", b'10 PRINT "AUTO RAN"\r\n\x1a')
        fat12_add(img, "HELLO", "BAS", lister(b"HELLO"))
        fat12_add(img, "AB", "BAS", lister(b"AB"))
        open(d + "/a.dsk", "wb").write(img)
        t = "set save_settings_on_exit false\nset renderer none\nset throttle off\n" + omsx_repl.key_proc()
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
        if cart:
            open(d + "/c.rom", "wb").write(claim())
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-diska", d + "/a.dsk"] + (["-diskb", d + "/a.dsk"] if two else []) + (["-cart", d + "/c.rom"] if cart else []) + ["-script", d + "/t"]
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


def outcome(line):
    """The program that ran or the error, from one line of the output; the bytes of BUF are left out."""
    t = " ".join(line[35:].replace("|", " ").split())
    m = re.search(r"^([0-9A-F ]*(?=HELLO RAN |AB RAN ))?(HELLO RAN |AB RAN |AUTO RAN |File not found |Bad file name )?Ok$", t)
    return (m.group(2) or "") + "Ok" if m else "?? " + t


def check(disk, machines):
    want, name = {}, None
    for l in open(os.path.join(R, "evidence/dosbasic_name_ref.out")):
        if l.startswith("## "):
            name = l[3:].strip()
        elif l.startswith("  ") and name:
            want.setdefault(name, []).append(outcome(l))
    rows = list(want.values())
    assert len(rows) == 4 and all(x == rows[0] and len(x) == len(CMDS) for x in rows), "the recorded machines disagree"
    jobs = [(m, disk, CMDS[i:i + 5]) for m in machines for i in range(0, len(CMDS), 5)]
    got = {}
    with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as p:
        for spec, out in p.map(run, jobs):
            got.setdefault(spec, []).extend(out)
    bad = 0
    for m, out in got.items():
        out += ["(nothing)"] * (len(CMDS) - len(out))
        for c, l, w in zip(CMDS, out, rows[0]):
            if outcome(l) != w:
                bad += 1
                print(f"FAIL {m}: {c!r}: {outcome(l)!r}, the originals {w!r}")
    print(f"dosbasicname: {len(got) * len(CMDS) - bad} of {len(got) * len(CMDS)} commands as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        sys.exit(check(sys.argv[2], sys.argv[3:]))
    jobs = [(m, sys.argv[1], CMDS[i:i + 5]) for m in sys.argv[2:] for i in range(0, len(CMDS), 5)]
    with ThreadPoolExecutor(8) as p:
        last = None
        for spec, out in p.map(run, jobs):
            if spec != last:
                print("##", spec)
            last = spec
            print("\n".join(out))
