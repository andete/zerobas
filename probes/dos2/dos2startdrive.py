#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2startdrive -- several disk ROMs behind a DOS 2 kernel: which drive the machine starts from, and which disk every letter is.

    python3 probes/dos2/dos2startdrive.py --record                kernel 2.20's answers, to evidence/dos2k_startdrive_220.out
    python3 probes/dos2/dos2startdrive.py --rom build/dos2.rom    ours, compared with them

An NMS 8255 (two drives) with a Sony HBD-F1 (one) in a slot: A: and B: are the Sony's, C: and D: the machine's. DOS2DISK is a copy of a disk that
starts MSX-DOS 2; it is not in the repository. Only what is on the screen counts, and $F2FD, the drive MSX-DOS says it was started from.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.dirname(os.path.abspath(__file__))]
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

REF = os.path.join(ROOT, "evidence", "dos2k_startdrive_220.out")
FILES = ['FILES"%s:"' % x for x in "ACD"]
# disks: a = the Sony's drive, c and d = the machine's. plain: a file with the drive's name; nojump: the same, no jump in its boot sector; dos: DOS2DISK
ROWS = [("a plain disk in every drive", {"a": "plain", "c": "plain", "d": "plain"}, FILES),
        ("B:, the Sony's drive as the other letter", {"a": "plain"}, ['FILES"B:"']),
        ("a plain disk in C:", {"c": "plain"}, ["FILES"]),
        ("a plain disk in D:", {"d": "plain"}, ["FILES"]),
        ("MSX-DOS 2 in A:, a plain disk in C:", {"a": "dos", "c": "plain"}, ["VER"]),
        ("MSX-DOS 2 in C:", {"c": "dos"}, ["BASIC", "FILES", "CALL SYSTEM"]),
        ("MSX-DOS 2 in D:", {"d": "dos"}, ["FILES"]),
        ("a plain disk in A:, MSX-DOS 2 in C:", {"a": "plain", "c": "dos"}, ["FILES"]),
        ("a disk without a program in its boot sector in A:, MSX-DOS 2 in C:", {"a": "nojump", "c": "dos"}, ["VER"]),
        ("CALL SYSTEM with C: current and nothing to start", {"a": "plain", "c": "plain"}, ['CHDRV"C:"', "CALL SYSTEM", "FILES"])]
OPENMSX = {"a": "diskc", "c": "diska", "d": "diskb"}
START, STEP = 24, 7


def run(row):
    name, disks, commands = row
    with tempfile.TemporaryDirectory() as td:
        out, tcl = os.path.join(td, "o"), os.path.join(td, "t")
        s = "set renderer none; set sound_driver null; set throttle off\n" + omsx_repl.key_proc()
        for d, kind in disks.items():
            path = os.path.join(td, d + ".dsk")
            if kind == "dos":
                shutil.copy(os.environ["DOS2DISK"], path)
            else:
                img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
                img[0] = 0 if kind == "nojump" else img[0]
                fat12_add(img, "DISK-" + d.upper(), "TXT", b"hello\r\n\x1a")
                open(path, "wb").write(img)
            s += "%s {%s}\n" % (OPENMSX[d], path)
        for n, k in enumerate(commands):
            s += 'after time %d {__key "%s\\r"}\n' % (START + n * STEP, k.replace('"', '\\"'))
        s += "after time %d {set o [open {%s} w]; catch {puts $o [get_screen]}; puts $o \"started from [debug read memory 0xF2FD]\"; close $o; exit}\n" % (
            START + len(commands) * STEP, out)
        open(tcl, "w").write(s)
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", "Philips_NMS_8255", *KERNEL, "-ext", "Sony_HBD-F1", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        lines = open(out, encoding="latin1").read().split("\n") if os.path.exists(out) else ["did not run"]
    lines = ["".join(c if " " <= c < "\x7f" else "." for c in x).strip() for x in lines]
    return ["== " + name] + [x for x in lines if x and not x.startswith("color")]


KERNEL = ["-cart", sys.argv[sys.argv.index("--rom") + 1], "-romtype", "MSXDOS2"] if "--rom" in sys.argv else ["-ext", "msxdos2"]
if not os.environ.get("DOS2DISK"):
    print("dos2startdrive: skipped, DOS2DISK is not set")
    sys.exit(0)
with concurrent.futures.ThreadPoolExecutor(3) as ex:
    got = list(ex.map(run, ROWS))
if "--record" in sys.argv:
    open(REF, "w").write("# command: python3 probes/dos2/dos2startdrive.py --record\n" + "\n".join("\n".join(r) for r in got) + "\n")
    print(open(REF).read(), end="")
else:
    want = ["== " + x.rstrip("\n") for x in open(REF).read().split("\n== ")[1:]]
    bad = [(w, "\n".join(g)) for w, g in zip(want, got) if w != "\n".join(g)]
    for w, g in bad:
        print("kernel 2.20:\n%s\nours:\n%s\n" % (w, g))
    print("dos2startdrive: %d of %d cases as kernel 2.20" % (len(got) - len(bad), len(want)))
    sys.exit(bool(bad) or len(want) != len(got))
