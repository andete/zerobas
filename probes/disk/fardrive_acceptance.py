#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black box: typed BASIC lines and the text screen, with a driver ROM of our own as the later interface.
"""fardrive -- a second disk interface behind the disk ROM: its drives are C: and D:. `make fardrive-acceptance`.

    python3 probes/disk/fardrive_acceptance.py             our disk ROM, compared with the recorded answers
    python3 probes/disk/fardrive_acceptance.py --record    the VG-8020 with an NMS 1200

The later interface is probes/disk/fardrv.asm on both: a driver with two drives and a small disk of its own. The answers are in
evidence/fardrive_ref.out. Two rows are ours alone. "hooks": a BIOS that leaves EXTBIO, DISINT and ENAINT as the RAM came up (an MSX1).
"DOS 2 behind": our MSX-DOS 2 cartridge in the later slot takes over ($F313 = $22), as kernel 2.20 does behind another maker's disk ROM
(evidence/dos2k_drives.out), with our disk ROM as its driver; the drive parameter block of B: stays whole.
"""
import concurrent.futures
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "dos2")]
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402

REF = os.path.join(ROOT, "evidence", "fardrive_ref.out")
RECORD = "--record" in sys.argv
MACHINE, FIRST, START = ("Philips_VG_8020", "Philips_NMS_1200", 32) if RECORD else ("zerobas_MSX1_EU", "zerobas-disk", 14)
STEP = 4        # seconds a line


def program(code, *lines):
    """a BASIC program: CODE at $C000, then LINES"""
    text = ["CLEAR 200,&HBFFF", "FOR I=0 TO %d:READ A:POKE &HC000+I,A:NEXT" % (len(code) - 1), "DEFUSR=&HC000", *lines,
            *("DATA " + ",".join(str(x) for x in code[i:i + 12]) for i in range(0, len(code), 12))]
    return "".join("%d %s\r\n" % (10 * i + 10, x) for i, x in enumerate(text)).encode() + b"\x1a"


BDOS, OUT = [0xCD, 0x7D, 0xF3], [0x32, 0x01, 0xC2]
# $C200: the drive; $C201: A; $C202: what else the call answers
RDABS = [0x11, 0, 0xC4, 0x0E, 0x1A, *BDOS, 0x3A, 0, 0xC2, 0x6F, 0x26, 1, 0x11, 7, 0, 0x0E, 0x2F, *BDOS, *OUT, 0xC9]
PHYDIO = [0x3A, 0, 0xC2, 0x01, 0xF9, 1, 0x11, 7, 0, 0x21, 0, 0xC4, 0xB7, 0xCD, 0x44, 0x01, 0xDA, 0x15, 0xC0, 0x3E, 0xFF, *OUT, 0xFB, 0xC9]
LOGIN = [0x0E, 0x18, *BDOS, 0x22, 0x01, 0xC2, 0x1E, 3, 0x0E, 0x0E, *BDOS, 0x32, 0x03, 0xC2, 0x0E, 0x19, *BDOS, 0x32, 0x04, 0xC2,
         0x1E, 0, 0x0E, 0x0E, *BDOS, 0xC9]
NAME = "N$=\"\":FOR I=0 TO 3:N$=N$+CHR$(PEEK(&HC400+I)):NEXT"
DRIVES = ["FOR D=0 TO 3:POKE &HC200,D:POKE &HC400,63", "X=USR(0)", NAME, "PRINT D;PEEK(&HC201);N$:NEXT"]
FILES = {"RDABS": program(RDABS, *DRIVES), "PHYDIO": program(PHYDIO, *DRIVES),
         "LOGIN": program(LOGIN, "X=USR(0)", "FOR I=1 TO 4:PRINT PEEK(&HC200+I);:NEXT:PRINT")}
# name, the lines typed (" " answers a swap prompt), the hooks left as they are
ROWS = [("files on C: and D:", ['FILES"C:"', 'FILES"D:"', "PRINT DSKF(3);DSKF(4)", 'FILES"E:"', 'RUN"C:FAR.BAS"', 'FILES"A:"'], 0),
        ("a copy from D: to A:", ['COPY"D:FAR.BAS"TO"A:"', "", 'RUN"A:FAR.BAS"', 'FILES"A:"'], 0),
        ("RDABS from each drive", ['RUN"RDABS.BAS"', "", " ", ""], 0),
        ("PHYDIO from each drive", ['RUN"PHYDIO.BAS"', "", " ", ""], 0),
        ("LOGIN, SELDSK of D:, CURDRV", ['RUN"LOGIN.BAS"', ""], 0),
        ("CALL FORMAT of D:", ["CALL FORMAT", "d", "2", " "], 0), ("CALL FORMAT of C:, whose ROM has one format", ["CALL FORMAT", "c", " ", ""], 0)]
if not RECORD:
    ROWS += [("hooks", ['FILES"C:"'], 1),
             ("DOS 2 behind", ["", 'PRINT PEEK(&HF313)', 'FILES"B:"', " ", "", "5 FORI=&HF1AATO&HF1BC:?HEX$(PEEK(I));", "6 NEXT", "RUN"], 0)]


def run(row):
    name, lines, junk = row
    with tempfile.TemporaryDirectory() as td:
        out, tcl, rom, dsk = (os.path.join(td, x) for x in ("o", "t", "far.rom", "a.dsk"))
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(ROOT, "probes", "disk", "fardrv.asm"), rom], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if "one format" in name:
            b = bytearray(open(rom, "rb").read())
            at = b[0x1A] + 256 * b[0x1B] - 0x4000   # CHOICE: ld hl, its text; 0: no choice
            assert b[at] == 0x21
            b[at + 1:at + 3] = b"\0\0"
            open(rom, "wb").write(b)
        img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
        for f, text in FILES.items():
            fat12_add(img, f, "BAS", text)
        open(dsk, "wb").write(img)
        s = "set renderer none; set sound_driver null; set throttle off\n" + omsx_repl.key_proc() + "diska {%s}\n" % dsk
        if junk:        # at our INIT: the hooks as a BIOS without them leaves them
            init = open(os.path.join(ROOT, "build", "disk.rom"), "rb").read()[2:4]
            s += ("debug set_bp 0x%04X {[pc_in_slot 1]} { if {![info exists ::junk]} { set ::junk 1\n" % (init[0] | init[1] << 8) +
                  "  debug write_block memory 0xFFCA [string repeat \\x00 54]; debug write memory 0xFB20 0 } }\n")
        s += 'after time %d { __key "\\r" }\n' % (START - 3)      # the date
        t = START
        for k in lines:
            if k:
                s += 'after time %d { __key "%s\\r" }\n' % (t, k.replace('"', '\\"').replace('$', '\\$'))
            t += STEP
        s += "after time %d { set o [open {%s} w]; puts $o [get_screen]; close $o; exit }\n" % (t, out)
        open(tcl, "w").write(s)
        there = ["zerobas_MSX2_EU", "-ext", FIRST, "-ext", "zerobas-dos2"] if name == "DOS 2 behind" else [MACHINE, "-ext", FIRST, "-cartb", rom]
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", *there, "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        got = open(out, encoding="latin1").read().split("\n") if os.path.exists(out) else ["did not run"]
    got = [" ".join("".join(c if " " <= c < "\x7f" else "." for c in x).split()) for x in got]
    first = next((i for i, x in enumerate(got) if x == "Ok"), 0)               # the maker's own banner is above it
    return "\n".join(["== " + name] + ["| " + x for x in got[first:] if x and not x.startswith("color")])


with concurrent.futures.ThreadPoolExecutor(3) as ex:
    got = list(ex.map(run, ROWS))
if RECORD:
    open(REF, "w").write("# command: python3 probes/disk/fardrive_acceptance.py --record\n" + "\n".join(got) + "\n")
    print(open(REF).read(), end="")
    sys.exit()
want = ["== " + x.rstrip("\n") for x in open(REF).read().split("\n== ")[1:]]
want.append("== hooks\n| Ok\n| FILES\"C:\"\n| FAR .BAS\n| Ok")
want.append("""== DOS 2 behind
| Ok
| PRINT PEEK(&HF313)
| 34
| Ok
| FILES"B:"
| Insert disk for drive B:
| and strike a key when ready
| B:\\
| RDABS .BAS PHYDIO .BAS
| LOGIN .BAS
| Ok
| 5 FORI=&HF1AATO&HF1BC:?HEX$(PEEK(I));
| 6 NEXT
| RUN
| 1F902F41210270E0CA2370
| Ok""")
# our dialogue's own words, on a line of their own before the format starts
want = [re.sub(r"\| Strike a key when ready (\d\d)\n\| Format", r"| and strike a key when ready\n| \1Format", w) for w in want]
bad = [(w, g) for w, g in zip(want, got) if w != g]
for w, g in bad:
    print("the reference:\n%s\nours:\n%s\n" % (w, g))
print("fardrive: %d of %d cases as the VG-8020 with an NMS 1200" % (len(got) - len(bad), len(want)))
sys.exit(bool(bad) or len(want) != len(got))
