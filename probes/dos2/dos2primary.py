#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2primary.py -- which memory mapper the MSX-DOS 2 kernel makes the primary one, and what becomes of page 3 and the stack.

    python3 probes/dos2/dos2primary.py --record              kernel 2.20, to evidence/dos2k_primary_220.out
    python3 probes/dos2/dos2primary.py --rom build/dos2.rom  ours against it
At BASIC's Ok: the slots of the RAM ($F341-$F344) and of pages 2 and 3, the segments in the four pages, HIMEM, STKTOP, the kernel's
addresses in $F349-$F351, the free memory, and the mapper variable table, whose address EXTBIO 4/1 gives. "+N" is a cartridge with a
mapper of N KB, in slot 2; two of them are in a slot expander. Where DOS 2 does not start the "table" is only what lies there.
CLEAN-ROOM: published cells and entries, and slot and mapper registers; our own bytes in RAM make the call, and marks of ours
in pages 2 and 3, put there at the kernel's start, tell what it takes along.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

BASE = os.environ.get("OPENMSX_USER_DATA") or os.path.join(os.environ.get("OPENMSX_HOME") or os.path.expanduser("~/.openMSX"), "share")
OUT = os.path.join(ROOT, "evidence", "dos2k_primary_220.out")
# (machine, mappers in cartridges in the order of the slots, the kernel's place among them)
CASES = [("Philips_NMS_8250", ()), ("Philips_NMS_8250", (64,)), ("Philips_NMS_8250", (128,)), ("Philips_NMS_8250", (256,)), ("Philips_NMS_8250", (1024,)),
         ("Philips_NMS_8250", (512, 512)), ("Philips_NMS_8250", (256, 512)), ("Philips_NMS_8250", (512, 256)), ("Philips_NMS_8250", (128, 128)),
         ("Philips_VG_8230", ()), ("Philips_VG_8230", (64,)), ("Philips_VG_8230", (128,)), ("Philips_VG_8230", (1024,)),
         ("Sony_HB-F500P", (512,)), ("Sony_HB-F700P", (128,)), ("Sony_HB-F700P", (256,)), ("Sony_HB-F700P", (512,))]
EXT = """<?xml version="1.0" ?>
<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>
<msxconfig><info><name>mapper %d</name><manufacturer>probe</manufacturer><code/><release_year/><description>a memory mapper</description><type>RAM</type></info>
<devices><primary slot="%s"><secondary slot="%s"><MemoryMapper id="mapper %d-%d"><mem base="0x0000" size="0x10000"/><size>%d</size></MemoryMapper></secondary></primary></devices></msxconfig>
"""
CODE = bytes.fromhex("AF110104CDCAFF2200D0FBC9")
TCL = r"""
set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
%s
proc w {a} { expr {[peek $a] + 256 * [peek [expr {$a + 1}]]} }
proc slot {p} { set s [get_selected_slot $p]; if {[lindex $s 1] eq "X"} { return [lindex $s 0] }; return [join $s -] }
debug set_bp 0xFECB {[peek 0xFECB] == 0xF7 && ![info exists ::m]} { set ::m 1; foreach a {0x8400 0x9FFF 0xC400} { poke $a [expr {$a >> 8 ^ 0x5A}] } }
after time %d { %s; __key "DEFUSR=&HD010:A=USR(0):PRINT FRE(0)\r" }
after time %d { set f [open {%s} w]; if {[catch {
  set r "RAM"; foreach a {0xF341 0xF342 0xF343 0xF344} { append r [format " %%02X" [peek $a]] }
  append r "; pages 2 and 3 in [slot 2] and [slot 3]; segments"; foreach p {0xFC 0xFD 0xFE 0xFF} { append r [format " %%02X" [debug read "ioports" $p]] }
  append r [format "; HIMEM %%04X STKTOP %%04X" [w 0xFC4A] [w 0xF674]]
  append r "; our marks"; foreach a {0x8400 0x9FFF 0xC400} { append r [format " %%04X:%%s" $a [expr {[peek $a] == ($a >> 8 ^ 0x5A) ? "there" : "gone"}]] }
  append r [format "; F349 %%04X F34B %%04X F34D %%04X F351 %%04X" [w 0xF349] [w 0xF34B] [w 0xF34D] [w 0xF351]]
  set t [w 0xD000]; append r [format "; table %%04X" $t]; for {set i 0} {$i < 4 && [peek $t]} {incr i; incr t 8} { append r [format " %%02X:%%d" [peek $t] [peek [expr {$t + 1}]]] }
  puts $f $r; puts $f "SCREEN [string map {\n /} [get_screen]]" } e]} { puts $f "SCRIPT ERROR $e" }; close $f; exit }
"""


def run(case, kernel):
    machine, sizes = case
    with tempfile.TemporaryDirectory(prefix="dos2primary_") as td:
        args = ["-machine", machine]
        if len(sizes) > 1:                      # the kernel in 1-0 and the mappers in 2-0 and 2-1
            args += ["-ext", "slotexpander"]
        exts, share = [], os.path.join(td, "share")  # openMSX's user folder, with our mappers beside what is there
        os.makedirs(os.path.join(share, "extensions"))
        for d in (BASE, os.path.join(BASE, "extensions")):
            for n in os.listdir(d) if os.path.isdir(d) else ():
                if n != "extensions":
                    os.symlink(os.path.realpath(os.path.join(d, n)), os.path.join(share, os.path.relpath(d, BASE), n))
        for i, n in enumerate(sizes):
            open(os.path.join(share, "extensions", f"mapper{i}.xml"), "w").write(EXT % (n, "any", "any", n, i, n))
            exts += ["-ext", f"mapper{i}"]
        args += [*kernel, *exts]
        out, tcl = os.path.join(td, "o"), os.path.join(td, "t.tcl")
        t = 25
        pokes = "; ".join(f"poke {0xD010 + i} {b}" for i, b in enumerate(CODE))
        open(tcl, "w").write(TCL % (omsx_repl.key_proc(), t, pokes, t + 6, out))
        try:
            p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, "-script", tcl]), capture_output=True, text=True, timeout=25,
                               env=dict(os.environ, OPENMSX_USER_DATA=share))
        except subprocess.TimeoutExpired:
            return ["NO ANSWER in 25 s", "SCREEN"]
        return open(out).read().splitlines() if os.path.exists(out) else ["NO OUTPUT " + p.stderr[-300:].replace("\n", " "), "SCREEN"]


def rows(kernel):
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for c, r in zip(CASES, ex.map(lambda c: run(c, kernel), CASES)):
            s = r[1].split("/") if len(r) > 1 else []
            seen = [x.strip() for x in s if "version" in x or x.strip().isdigit()]
            yield f"{c[0]}{''.join(f' +{n}' for n in c[1])}: {r[0]}; screen: {', '.join(seen).replace('SCREEN ', '')}"


def main():
    a = sys.argv[1:]
    if a[:1] == ["--record"]:
        got = list(rows(["-ext", "msxdos2"]))
        open(OUT, "w").write("# command: python3 probes/dos2/dos2primary.py --record; kernel 2.20\n" + "\n".join(got) + "\n")
        print("\n".join(got))
        return 0
    got = list(rows(["-cart", os.path.abspath(a[1]), "-romtype", "MSXDOS2"]))
    bad = [f"  2.20: {x}\n  ours: {y}" for x, y in zip(open(OUT).read().splitlines()[1:], got) if x != y]
    print("\n".join(bad) or "dos2primary: the same as kernel 2.20")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
