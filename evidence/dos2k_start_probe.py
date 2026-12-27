#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2k_start_probe.py -- how the MSX-DOS 2 kernels start: beside a DOS 1 disk ROM (a real one, and ours), from a disk with MSX-DOS 1 only,
and which Disk BASIC the turbo R starts with no disk, a plain disk and a disk marked as MSX-DOS 2's.

    python3 evidence/dos2k_start_probe.py [CASE...]

Needs build/zerobas-dos-720k.dsk (zerobas-dos's MSX-DOS 1 disk) and disk/empty720.dsk, both made here; only copies are attached.
CLEAN-ROOM: typed lines in, the text screen out.
"""
import concurrent.futures, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
DOS1, EMPTY = os.path.join(ROOT, "build", "zerobas-dos-720k.dsk"), os.path.join(ROOT, "disk", "empty720.dsk")
CART = ["-ext", "msxdos2"]
BASIC = ["CALL RAMDISK(100,A):PRINT A", 'SAVE"A:T.BAS"', 'FILES"A:"', 'SAVE"H:T.BAS"', 'FILES"H:"']
CASES = {
    "2.20 + the NMS 8250's own disk ROM, empty disk": (["-machine", "Philips_NMS_8250"] + CART, EMPTY, BASIC),
    "2.20 + the Sony HB-F700P's own disk ROM, empty disk": (["-machine", "Sony_HB-F700P"] + CART, EMPTY, BASIC),
    "2.20 + zerobas MSX2 with our disk ROM, empty disk": (["-machine", "zerobas_MSX2_EU_DISK"] + CART, EMPTY, BASIC),
    "2.20 + the NMS 8250's own disk ROM, MSX-DOS 1 disk": (["-machine", "Philips_NMS_8250"] + CART, DOS1, ["VER"]),
    "2.30 FS-A1ST, MSX-DOS 1 disk": (["-machine", "Panasonic_FS-A1ST"], DOS1, ["VER"]),
    "2.31 FS-A1GT, MSX-DOS 1 disk": (["-machine", "Panasonic_FS-A1GT"], DOS1, ["VER"]),
    "2.31 FS-A1GT, empty disk": (["-machine", "Panasonic_FS-A1GT"], EMPTY, BASIC),
}
MARKED = "marked"      # the empty disk with the published MSX-DOS 2 fields in its boot sector: "VOL_ID", a clean dirty flag, an id
for _m, _n in (("Panasonic_FS-A1GT", "2.31 FS-A1GT"), ("Panasonic_FS-A1ST", "2.30 FS-A1ST")):
    CASES[_n + ", empty disk with VOL_ID"] = (["-machine", _m], MARKED, BASIC[:1])
    CASES[_n + ", no disk"] = (["-machine", _m], None, BASIC[:1])
CASES["2.30 FS-A1ST, empty disk"] = (["-machine", "Panasonic_FS-A1ST"], EMPTY, BASIC[:1])
CASES["2.20 + zerobas MSX2 without a disk ROM"] = (["-machine", "zerobas_MSX2_EU"] + CART, None, BASIC[:1])
CASES["2.20 + the Sony HB-F700P, no disk"] = (["-machine", "Sony_HB-F700P"] + CART, None, BASIC[:1])
CASES["2.20 + the NMS 8250, no disk"] = (["-machine", "Philips_NMS_8250"] + CART, None, BASIC[:1])
TCL = r"""
set throttle off
set ::o {%s}; set ::r {}
proc cap {tag} { set s {}; foreach l [split [get_screen] "\n"] { if {[string trim $l] ne ""} { lappend s [string trim $l] } }; lappend ::r "$tag: [join $s { / }]" }
proc out {} { set f [open $::o w]; foreach l $::r { puts $f $l }; close $f; exit }
"""


def run(name):
    args, disk, lines = CASES[name]
    td = tempfile.mkdtemp(prefix="dos2k_")
    out, script, dsk = (os.path.join(td, x) for x in ("o", "s.tcl", "d.dsk"))
    if disk:
        b = bytearray(open(EMPTY if disk is MARKED else disk, "rb").read())
        if disk is MARKED:
            b[0x40:0x4B] = b"VOL_ID" + bytes([0, 0x12, 0x34, 0x56, 0x78])
        open(dsk, "wb").write(b)
    text, t = omsx_repl.key_proc() + TCL % out, 26.0
    text += 'after time 16 {cap start}\nafter time 17 {__key "\\r"}\nafter time 23 {cap "after Return"}\n'
    for ln in lines:
        k = ln.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
        text += f'after time {t} {{__key "{k}\\r"}}\nafter time {t + 7} {{cap typed}}\n'
        t += 8
    open(script, "w").write(text + f"after time {t} out\n")
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, *(["-diska", dsk] if disk else []), "-command", "set renderer none; set sound_driver null", "-script", script]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=100)
    return [x.rstrip("\n") for x in open(out)] if os.path.exists(out) else ["(nothing) " + p.stderr.decode(errors="replace")[-300:]]


if __name__ == "__main__":
    names = [n for n in CASES if not sys.argv[1:] or any(a in n for a in sys.argv[1:])]
    print("# command: python3 evidence/dos2k_start_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for n, r in zip(names, ex.map(run, names)):
            print(f"== {n}")
            for x in r: print("   " + x)
