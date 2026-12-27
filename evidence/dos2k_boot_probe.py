#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2k_boot_probe.py -- what decides how the MSX-DOS 2 kernels start: one change at a time to an empty 720 KB disk, and keys held at power-on.

    python3 evidence/dos2k_boot_probe.py [CASE...]
    python3 evidence/dos2k_boot_probe.py --turbor     our turbo R (disk2/dos1.asm) against what is recorded of 2.31

Every disk is ours: disk/empty720.dsk, with a file of our own named MSXDOS2.SYS (it prints OWN SYS and stops), or another boot sector.
CLEAN-ROOM: the text screen, and the registers each time OUR boot sector is entered at $C01E (it holds one RET there and a mark at $C080, which is checked).
"""
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
from disk_probe_bdos import fat12_add  # noqa: E402

CART = ["-ext", "msxdos2"]
K = {"2.20": ["-machine", "Philips_NMS_8250"] + CART, "2.30": ["-machine", "Panasonic_FS-A1ST"], "2.31": ["-machine", "Panasonic_FS-A1GT"]}
# ld hl,msg / l: ld a,(hl) / or a / jr z,$ / push hl / ld e,a / ld c,2 / call $F37D / pop hl / inc hl / jr l / msg
OWN_SYS = bytes.fromhex("211201 7E B7 28FE E5 5F 0E02 CD7DF3 E1 23 18F1") + b"\r\nOWN SYS\0"
VOL = b"VOL_ID" + bytes([0, 0x12, 0x34, 0x56, 0x78])


def disk(*what):
    b = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    for w in what:
        if w == "sys":
            fat12_add(b, "MSXDOS2", "SYS", OWN_SYS)
        elif w == "vol20":
            b[0x20:0x2B] = VOL
        elif w == "vol40":
            b[0x40:0x4B] = VOL
        elif w == "volX":                  # VOL_ID but for its last letter
            b[0x20:0x26] = b"VOL_IX"
        elif w == "e9":                    # another jump instruction
            b[0:3] = bytes([0xE9, 0xFD, 0xFF])
        elif w == "byte0":
            b[0] = 0
        elif w == "ours":                  # a boot sector of ours: a jump, a RET at $C01E, a mark
            b[0:3], b[0x1E], b[0x80:0x88] = bytes([0xEB, 0xFE, 0x90]), 0xC9, b"ZBMARK!!"
        elif w == "blank":
            b[:] = bytes([0xE5]) * len(b)
    return bytes(b)


KEY = {"1": (0, 0x02), "SHIFT": (6, 0x01), "CTRL": (6, 0x02), "2": (0, 0x04)}
CASES = {}
for v, m in K.items():
    CASES[f"{v}, no disk"] = (m, None, None, None)
    for t in (("empty",), ("vol20",), ("vol40",), ("sys",), ("sys", "vol20"), ("byte0",), ("byte0", "sys"), ("ours",), ("ours", "sys"), ("ours", "vol20"), ("blank",), ("volX",), ("e9",), ("e9", "vol20")):
        CASES[f"{v}, disk: {' + '.join(t)}"] = (m, disk(*t), None, None)
    for k in KEY:
        CASES[f"{v}, no disk, {k} held"] = (m, None, None, k)
    CASES[f"{v}, disk: sys, 1 held"] = (m, disk("sys"), None, "1")
D2 = ["-machine", "Philips_NMS_8255"] + CART
CASES["2.20, two drives, sys on B: only"] = (D2, disk("empty"), disk("sys"), None)
CASES["2.20, two drives, A: without a disk, sys on B:"] = (D2, None, disk("sys"), None)
for v, m in (("2.20", K["2.20"]), ("2.31", K["2.31"])):
    CASES[f"{v}, disk: sys + vol20, CTRL held"] = (m, disk("sys", "vol20"), None, "CTRL")
    CASES[f"{v}, disk: sys + vol20, SHIFT held"] = (m, disk("sys", "vol20"), None, "SHIFT")
    CASES[f"{v}, disk: sys + vol20, 1 held"] = (m, disk("sys", "vol20"), None, "1")
CASES["2.20 in a machine with 64 KB (NMS 8220)"] = (["-machine", "Philips_NMS_8220"] + CART, None, None, None)
TCL = r"""
set throttle off
set ::r {}
debug set_bp 0xC01E {[debug read_block memory 0xC080 8] eq "ZBMARK!!"} {
  set s "boot sector entered:"
  foreach n {af bc de hl sp} { append s [format " %%s=%%04X" [string toupper $n] [reg $n]] }
  append s [format " carry=%%d A8=%%02X mapper=%%02X %%02X %%02X %%02X" [expr {[reg f] & 1}] [debug read ioports 0xA8] [debug read ioports 0xFC] [debug read ioports 0xFD] [debug read ioports 0xFE] [debug read ioports 0xFF]]
  lappend ::r $s }
proc out {} { set s {}; if {[catch {get_screen} t]} { set t "(no text screen: $t)" }; foreach l [split $t "\n"] { if {[string trim $l] ne ""} { lappend s [string trim $l] } }
  set f [open {%(out)s} w]; foreach l $::r { puts $f $l }; puts $f "screen: [join $s { / }]"; close $f; exit }
%(key)s
after time 18 {__key "\r"}
%(typed)s
after time %(end)d out
"""


def run(name):
    args, a, b, key = CASES[name]
    td = tempfile.mkdtemp(prefix="dos2kb_")
    out, tcl, extra = os.path.join(td, "o"), os.path.join(td, "t"), []
    for letter, img in (("a", a), ("b", b)):
        if img:
            p = os.path.join(td, letter + ".dsk")
            open(p, "wb").write(img)
            extra += ["-disk" + letter, p]
    held = "" if not key else "keymatrixdown %d %d\nafter time 14 {keymatrixup %d %d}" % (KEY[key] * 2)
    open(tcl, "w").write(omsx_repl.key_proc() + TCL % {"out": out, "key": held, "end": 32 if b else 25, "typed": 'after time 24 {__key "FILES\\"B:\\"\\r"}' if b else ""})
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, *extra, "-command", "set renderer none; set sound_driver null", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=150)
    return [x.rstrip("\n") for x in open(out)] if os.path.exists(out) else ["(nothing) " + p.stderr.decode(errors="replace")[-300:]]


# The free memory on ours for what 2.31 shows. 23430 is the CF-3300's; the FS-A1GT's own floppy driver takes other amounts. Under Disk BASIC 2 our
# BASIC puts its layout lower than HIMEM asks for (todo/open/D-DOS2KTXTMAX.md).
FREE = {"25271": "25252", "25292": "25252", "23409": "23430"}


def start(lines, ref=False):
    """what a start comes to: which Disk BASIC or system, the free memory, how often the boot sector was entered and how. AF and BC mean nothing there;
    the stack in DOS 1 mode is disk.rom's matter (todo/open/D-DOS2KBOOTSP.md)."""
    s = " / ".join(lines)
    out = [w for w in ("Disk BASIC version 1.0", "Disk BASIC version 2.01", "OWN SYS") if w in s]
    drop = r" mapper=.*| (AF|BC%s)=\w+" % ("|SP" if out[:1] == ["Disk BASIC version 1.0"] else "")
    out += [FREE.get(x, x) if ref else x for x in re.findall(r"(\d+) Bytes free", s)]
    return out + [re.sub(drop, "", x.strip()) for x in lines if "boot sector" in x]


def turbor():
    for n in [n for n in CASES if n.startswith("2.31")]:
        CASES[n] = (["-machine", "zerobas_MSXTR_JP_DISK"],) + CASES[n][1:]
    want = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(os.path.splitext(os.path.abspath(__file__))[0] + ".out").read().split("== ")[1:]}
    names, bad = [n for n in CASES if n.startswith("2.31")], 0
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        for n, r in zip(names, ex.map(run, names)):
            a, b = start(want[n], True), start(r)
            bad += a != b
            print(f"{n}: " + ("the same" if a == b else f"2.31 {a}\n      ours {b}\n      {r}"))
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--turbor"]:
        sys.exit(turbor())
    names = [n for n in CASES if not sys.argv[1:] or any(a in n for a in sys.argv[1:])]
    print("# command: python3 evidence/dos2k_boot_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for n, r in zip(names, ex.map(run, names)):
            print(f"== {n}")
            for x in r:
                print("   " + x)
