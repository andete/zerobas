#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black box: the text screen, work-area cells, the disks written, and how often a routine of our own runs.
"""twodrives -- a disk ROM with two real drives, with one, and the cells its driver keeps for them. `make twodrives-acceptance`.

    python3 probes/disk/twodrives_acceptance.py             our machines, compared with the recorded answers
    python3 probes/disk/twodrives_acceptance.py --record    the National FS-5500F2 (two drives), FS-5500F1 (one) and CF-3300

The answers are in evidence/twodrives_ref.out. The cells: $F347 the drives, $F1C2 the drive selected, $F1C3 and $F1C4 the track of A and of B while
the other one is selected, $F1C5 the letter a single drive stands for, $F1C8 how many drives there are. The rows "timer" have a small cartridge of
our own that claims H.TIMI before the disk ROM does: an inter-slot call, which the disk ROM keeps in DRVINT ($FB29, 3 bytes) and goes on calling,
and a RET with other bytes behind it. They are on the CF-3300: a ROM of the FS-5500s themselves claims the hook after the cartridge. A jump in the
hook is not a row: with it the CF-3300 and a VG-8020 with an HBD-F1 do not start.
"""
import concurrent.futures
import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "dos2")]
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402

REF = os.path.join(ROOT, "evidence", "twodrives_ref.out")
RECORD = "--record" in sys.argv
TWO, ONE, TIMER = ((["National_FS-5500F2"], ["National_FS-5500F1"], ["National_CF-3300"]) if RECORD else
                   (["zerobas_MSX2_EU_DISK"], ["zerobas_MSX2_EU", "-ext", "zerobas-disk"], ["zerobas_MSX1_EU_DISK"]))
START, STEP, LONG = 22, 9, 40       # seconds: the first command, a command, a COPY
COPY = ['FILES"A:"', 'FILES"B:"', 'COPY"A:PAD.DAT"TO"B:"', 'FILES"B:"', 'FILES"A:"']
HOOKS = {"an inter-slot call": [0xF7, 1, 0x40, 0x40, 0xC9], "a RET": [0xC9, 0x5A, 0xA5, 0x5A, 0xC9]}    # what the cartridge has in H.TIMI
# name, machine, the disks, the commands, CTRL held at power-on, our cartridge's claim
ROWS = [("two drives: files on both, a 40 KB copy from A: to B:", TWO, "ab", COPY, 0, None),
        ("two drives, CTRL held at power-on: one", TWO, "ab", ['FILES"A:"', 'FILES"B:"'], 1, None),
        ("two drives, no disk in B:", TWO, "a", ['FILES"B:"', 'FILES"A:"'], 0, None),
        ("one drive: files, no B: asked for", ONE, "a", ['FILES"A:"'], 0, None),
        ("one drive, CTRL held at power-on", ONE, "a", ['FILES"B:"'], 1, None)]
ROWS += [("timer: " + k, TIMER, "a", [], 0, k) for k in HOOKS]
TCL = r"""
set renderer none; set sound_driver null; set throttle off
set ::o [open {%s} w]; set ::ran 0
proc h {a n} { binary scan [debug read_block memory $a $n] H* x; return $x }
proc cells {} { puts $::o "F347 [h 0xF347 1] F1C2 [h 0xF1C2 1] F1C3 [h 0xF1C3 2] F1C5 [h 0xF1C5 1] F1C8 [h 0xF1C8 1]" }
proc screen {} { foreach l [split [get_screen] "\n"] { puts $::o "| $l" } }
"""


def cartridge(claim):
    code = b"".join(bytes([0x3E, v, 0x32, 0x9F + i, 0xFD]) for i, v in enumerate(claim)) + b"\xc9"      # LD A,v ; LD ($FD9F+i),A
    rom = bytearray((b"AB\x10\x40" + bytes(12) + code).ljust(0x4000, b"\xff"))
    rom[0x40] = 0xC9
    return bytes(rom)


def run(row):
    name, machine, disks, commands, ctrl, hook = row
    with tempfile.TemporaryDirectory() as td:
        out, tcl, rom = (os.path.join(td, x) for x in ("o", "t", "c.rom"))
        s, argv = TCL % out + omsx_repl.key_proc(), list(machine)
        for d in disks:
            img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
            fat12_add(img, "ON-" + d.upper(), "TXT", b"hello\r\n\x1a")
            if d == "a":
                fat12_add(img, "PAD", "DAT", b"".join(hashlib.sha256(b"%d" % i).digest() for i in range(1280)))
            open(os.path.join(td, d), "wb").write(img)
            s += "disk%s {%s}\n" % (d, os.path.join(td, d))
        if ctrl:
            s += "keymatrixdown 6 0x02\nafter time 14 { keymatrixup 6 0x02 }\n"
        if hook:
            open(rom, "wb").write(cartridge(HOOKS[hook]))
            argv += ["-carta", rom, "-romtype", "Normal4000"]
            s += "debug set_bp 0x4040 {[pc_in_slot 1]} { if {[machine_info time] > 12} { incr ::ran } }\n"
        t = START
        if commands:
            s += "after time %d { cells }\n" % (t - 1)
        for k in commands:
            s += 'after time %d { puts $::o "> %s"; __key "%s\\r" }\n' % (t, k.replace('"', "'"), k.replace('"', '\\"'))
            t += LONG if k.startswith("COPY") else STEP
            if not k.startswith("COPY"):        # which drive COPY uses last is the order of its FAT and directory writes, not the driver's
                s += "after time %d { cells }\n" % (t - 1)
        s += "after time %d { screen; puts $::o \"DRVINT [h 0xFB29 3] ran [expr {$::ran > 100}]\"; close $::o; exit }\n" % t
        open(tcl, "w").write(s)
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", *argv, "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=150)
        lines = open(out, encoding="latin1").read().split("\n") if os.path.exists(out) else ["did not run"]
        b = os.path.join(td, "b")
        if os.path.exists(b):
            lines.append("disk B: " + hashlib.sha256(open(b, "rb").read()).hexdigest()[:16])
    lines = [" ".join("".join(c if " " <= c < "\x7f" else "." for c in x).split()) for x in lines]
    first = next((i for i, x in enumerate(lines) if x == "| Ok"), 0)            # the maker's own banner is above it
    keep = [x for i, x in enumerate(lines) if x not in ("", "|") and not x.startswith("| color") and (x[0] != "|" or i >= first)]
    return ["== " + name] + [x for x in keep if x.startswith("DRVINT") == bool(hook)]


with concurrent.futures.ThreadPoolExecutor(3) as ex:
    got = ["\n".join(r) for r in ex.map(run, ROWS)]
if RECORD:
    open(REF, "w").write("# command: python3 probes/disk/twodrives_acceptance.py --record\n" + "\n".join(got) + "\n")
    print(open(REF).read(), end="")
    sys.exit()
want = ["== " + x.rstrip("\n") for x in open(REF).read().split("\n== ")[1:]]
bad = [(w, g) for w, g in zip(want, got) if w != g]
for w, g in bad:
    print("the reference:\n%s\nours:\n%s\n" % (w, g))
print("twodrives: %d of %d cases as the FS-5500F2, FS-5500F1 and CF-3300" % (len(got) - len(bad), len(want)))
sys.exit(bool(bad) or len(want) != len(got))
