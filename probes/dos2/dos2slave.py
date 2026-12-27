#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2slave -- how a disk ROM and an earlier DOS 2 ROM share a machine.

    python3 probes/dos2/dos2slave.py [--record] [CASE...]

Per case, in order: every change of the published cells below during the start, with the slot in page 1 at that moment (whose code runs is all it
says; of a hook, EXTBIO and $F37D only that they were written, never the bytes), then the registers at the published driver entries $4010-$401F of the disk ROM, while BASIC starts and does FILES. Nothing of a ROM is read.

    ... --rom build/dos2.rom        our ROM in place of kernel 2.20
    python3 probes/dos2/dos2slave.py --which [--record]

Which cell tells a disk ROM that another one came first: a small cartridge of our own sets one or more cells in its INIT, and the disk ROM after it
either claims H.RUNC (it is the master) or not. Then what it needs from its master, and which cell gives it a second drive on one mechanism ($F33F).
"""
import concurrent.futures
import difflib
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.dirname(os.path.abspath(__file__))]
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

DOS2 = ["-ext", "msxdos2"]
if "--rom" in sys.argv:         # our own ROM in place of kernel 2.20
    DOS2 = ["-cart", sys.argv.pop(sys.argv.index("--rom") + 1), "-romtype", "MSXDOS2"]
CASES = {
    "nms8250": ["-machine", "Philips_NMS_8250"],
    "nms8250_220": ["-machine", "Philips_NMS_8250"] + DOS2,
    "hbf700p_220": ["-machine", "Sony_HB-F700P"] + DOS2,
    "two_220": ["-machine", "Philips_NMS_8255"] + DOS2 + ["-ext", "Sony_HBD-F1"],     # two disk ROMs behind the kernel's
    "late_220": ["-machine", "Philips_NMS_8250", "-ext", "Sony_HBD-F1"] + DOS2,       # the kernel's ROM behind a disk ROM
    "zerobas": ["-machine", "zerobas_MSX2_EU_DISK"],
    "zerobas_220": ["-machine", "zerobas_MSX2_EU_DISK"] + DOS2,
}
# DEVICE; HIMEM; DRVTBL; EXTBIO, DISINT and ENAINT as RETs; $F365: IN A,($A8), RET. With these a slave ROM adds its drives to DRVTBL.
SLAVE = [(0xFD99, b"\1"), (0xFC4A, b"\xc9\xf1"), (0xFB20, b"\1" + bytes(20)), (0xFFCA, b"\xc9" * 15), (0xF365, b"\xdb\xa8\xc9")]
SETS = {        # the cartridge's cells: address, bytes
    "nothing": [],
    "HOKVLD bit 0": [(0xFB20, b"\1")],
    "HOKVLD and EXTBIO's RETs": [(0xFB20, b"\1"), (0xFFCA, b"\xc9" * 5)],
    "H.RUNC": [(0xFECB, b"\xf7\1\x0f\x40\xc9")],
    "HIMEM = F1C9": [(0xFC4A, b"\xc9\xf1")],
    "a drive in DRVTBL": [(0xFB21, b"\1\1")],
    "MASTER": [(0xF348, b"\1")],
    "H.PHYD": [(0xFFA7, b"\xf7\1\x0f\x40\xc9")],
    "RAMAD0-3": [(0xF341, b"\0\0\0\0")],
    "HOKVLD, HIMEM": [(0xFB20, b"\1"), (0xFC4A, b"\xc9\xf1")],
    "HOKVLD, H.RUNC": [(0xFB20, b"\1"), (0xFECB, b"\xf7\1\x0f\x40\xc9")],
    "DEVICE = 0": [(0xFD99, b"\0")],
    "DEVICE = 1": [(0xFD99, b"\1")],
    "DEVICE = 7F": [(0xFD99, b"\x7f")],
    "DEVICE = 80": [(0xFD99, b"\x80")],
    "DEVICE = FF": [(0xFD99, b"\xff")],
    "DEVICE, what the slave calls": SLAVE,
    "the same, F33F = 0": SLAVE + [(0xF33F, b"\0")],
    "the same, F33F = 1": SLAVE + [(0xF33F, b"\1")],
    "HOKVLD, HIMEM, H.RUNC": [(0xFB20, b"\1"), (0xFC4A, b"\xc9\xf1"), (0xFECB, b"\xf7\1\x0f\x40\xc9")],
    "HOKVLD, EXTBIO, HIMEM, H.RUNC, zeroes": [(0xFB20, b"\1"), (0xFFCA, b"\xc9" * 5), (0xFC4A, b"\xc9\xf1"), (0xFECB, b"\xf7\1\x0f\x40\xc9"),
                                             (0xF341, bytes(8)), (0xF37D, bytes(3)), (0xFB21, bytes(20))],
    "HIMEM, H.RUNC": [(0xFC4A, b"\xc9\xf1"), (0xFECB, b"\xf7\1\x0f\x40\xc9")],
}
WHICH_TCL = r"""
set throttle off
set ::o [open {%(out)s} w]; set ::who no
proc p1 {} { if {[catch {get_selected_slot 1} s]} { return ? }; return [string map {{ X} {} { } -} $s] }
after time 0.5 { debug set_watchpoint write_mem 0xFECB {} { if {[string index [p1] 0] eq "3"} { set ::who "yes ([p1])" } } }
after time %(end)s { binary scan [debug read_block memory 0xFB20 5] H* a; binary scan [debug read_block memory 0xFC4A 2] H* b
  puts $::o "claimed H.RUNC: $::who; DEVICE [format %%02X [debug read memory 0xFD99]] HOKVLD and DRVTBL $a HIMEM $b"; close $::o; exit }
"""


def which(case):
    machine, name = case
    code = b""
    for at, data in SETS[name]:
        for i, v in enumerate(data):
            code += bytes([0x3E, v, 0x32, (at + i) & 255, (at + i) >> 8])      # LD A,v ; LD (at),A
    td = tempfile.mkdtemp(prefix="dos2slave_")
    rom, out, tcl = (os.path.join(td, x) for x in ("c.rom", "o", "t.tcl"))
    open(rom, "wb").write((b"AB\x10\x40" + bytes(11) + b"\xc9" + code + b"\xc9").ljust(0x4000, b"\xff"))
    open(tcl, "w").write(WHICH_TCL % dict(out=out, end=24))
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-carta", rom, "-romtype", "Normal4000", "-command",
                                           "set renderer none; set sound_driver null", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    return f"{machine}, {name}: " + (open(out).read().strip() if os.path.exists(out) else "no answer")


TCL = r"""
set throttle off
set ::o [open {%(out)s} w]; set ::n 0; array set ::last {}
proc say {s} { if {[incr ::n] < 900} { puts $::o $s } }
proc mem {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }
proc w {a} { if {[string index [p1] 0] eq "0"} return
  if {$a >= 0xFD9A || ($a >= 0xF37D && $a < 0xF380)} { set v written; foreach {h n} {0xFECB H.RUNC 0xFEDA H.STKE 0xFFA7 H.PHYD 0xFFCA EXTBIO 0xF37D SYSTEM} { if {$a >= $h && $a < $h + 5} { set a $n } }
  } else { set v ":= [format %%02X $::wp_last_value]"; set a [format %%04X $a] }
  set s "$a $v by [p1]"; if {![info exists ::last($a)] || $::last($a) ne $s} { set ::last($a) $s; say $s } }
proc p1 {} { if {[catch {get_selected_slot 1} s]} { return ? }; return [string map {{ X} {} { } -} $s] }
proc arm {} {
  foreach {a b} {0xFB20 0xFB38 0xFC4A 0xFC4B 0xFECB 0xFECF 0xFEDA 0xFEDE 0xFFA7 0xFFAB 0xFFCA 0xFFCE 0xF341 0xF348 0xF37D 0xF37F 0xFD99 0xFD99} {
    debug set_watchpoint write_mem [list $a $b] {} { w $::wp_last_address } }
  foreach {a n} {0x4010 DSKIO 0x4013 DSKCHG 0x4016 GETDPB 0x4019 CHOICE 0x401C DSKFMT 0x401F MTOFF} {
    debug set_bp $a {} "drv $n" }
  debug set_bp 0xFECB {} { say "H.RUNC called, HIMEM=[mem 0xFC4A 2]" }
  debug set_bp 0xFEDA {} { say "H.STKE called, HIMEM=[mem 0xFC4A 2]" }
}
proc drv {n} { set s [p1]; if {$s eq "0" || $s eq "0-0"} return
  set l "$n in $s:"; foreach r {af bc de hl ix iy sp} { append l " [string toupper $r]=[format %%04X [reg $r]]" }
  append l " A8=[format %%02X [debug read ioports 0xA8]] pages [get_selected_slot 0] / [get_selected_slot 2]"; say $l }
after time %(arm)s arm
diska {%(dsk)s}
after time %(key)s { say "--- FILES"; __key "\rFILES\r" }
after time %(end)s { say "DRVTBL=[mem 0xFB21 8] DRVINT=[mem 0xFB29 12] RAMAD=[mem 0xF341 4] MASTER=[mem 0xF348 1] HIMEM=[mem 0xFC4A 2]"
  for {set i 0} {$i < 64} {incr i} { set v [mem [expr {0xFD09 + 2*$i}] 2]; if {$v ne "0000"} { say "SLTWRK+[expr {2*$i}] = $v" } }
  if {[catch {get_screen} s]} { set s $s }; puts $::o "SCREEN [regsub -all { +} [string map {\n / \0 {}} $s] { }]"; puts $::o END; close $::o; exit }
"""


def run(args):
    td = tempfile.mkdtemp(prefix="dos2slave_")
    out, tcl, dsk = (os.path.join(td, x) for x in ("o", "t.tcl", "d.dsk"))
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    fat12_add(img, "HELLO", "TXT", b"hello\r\n\x1a")
    open(dsk, "wb").write(img)
    slow = args[1].startswith("zerobas")
    open(tcl, "w").write(omsx_repl.key_proc() + TCL % dict(out=out, dsk=dsk, arm=0.5, key=12 if slow else 16, end=15 if slow else 20))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, "-command", "set renderer none; set sound_driver null", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=100)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    return lines if lines and lines[-1] == "END" else lines + ["NOT FINISHED " + p.stderr.decode(errors="replace")[-300:]]


def main():
    if "--which" in sys.argv:
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            lines = list(ex.map(which, [(m, n) for m in ("Philips_NMS_8250", "Sony_HB-F700P", "zerobas_MSX2_EU_DISK") for n in SETS]))
        path = os.path.join(ROOT, "evidence", "dos2k_slave_which.out")
        if "--record" in sys.argv:
            open(path, "w").write("# command: python3 probes/dos2/dos2slave.py --which --record\n" + "\n".join(lines) + "\n")
        print("\n".join(lines) if "--record" in sys.argv else "the same" if lines == open(path).read().splitlines()[1:] else "NOT the same")
        return 0
    names = [a for a in sys.argv[1:] if not a.startswith("-")] or list(CASES)
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for k, lines in zip(names, ex.map(lambda k: run(CASES[k]), names)):
            path = os.path.join(ROOT, "evidence", f"dos2k_slave_{k}.out")
            if "--record" in sys.argv:
                open(path, "w").write(f"# command: python3 probes/dos2/dos2slave.py --record; {' '.join(CASES[k])}\n" + "\n".join(lines) + "\n")
                print(f"{k}: {len(lines)} lines, {lines[-1][:200]}")
                continue
            d = [x for x in difflib.unified_diff(open(path).read().splitlines()[1:], lines, "recorded", "now", lineterm="", n=0) if x[:2] != "@@"]
            bad += bool(d)
            print(f"{k}: " + ("the same as recorded" if not d else "\n".join(d)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
