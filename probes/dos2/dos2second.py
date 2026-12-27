#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2second -- a disk ROM as the second one, under kernel 2.20: what the user and a program see of it.

    python3 probes/dos2/dos2second.py [--record]        the HB-F700P (recorded) and our disk ROM with one drive against it

A write and a read of three sectors by the driver's DSKIO with a buffer across pages 1 and 2 (dos2second.asm, which stands in for the kernel's block copy); drive B: on the one mechanism, with its
prompt; the driver entries the kernel called; how long the drive's light stays on after the last command. CLEAN-ROOM: our own program and its cells, the
screen, the machine's LED, and that a published entry was called.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(d.ROOT, "evidence", "dos2k_second_hbf700p.out")
TCL = r"""
set throttle off
set ::o [open {%(out)s} w]; array set ::c {}; set ::hz 0
diska {%(dsk)s}
proc p1 {} { if {[catch {get_selected_slot 1} s]} { return ? }; return $s }
after time 0.5 { foreach {a n} {0x4010 DSKIO 0x4013 DSKCHG 0x4016 GETDPB 0x4019 CHOICE 0x401C DSKFMT 0x401F MTOFF 0x402D GETSLT 0x4030 GETWRK} {
  debug set_bp $a {[string index [p1] 0] eq "%(slot)d"} "set ::c($n) 1" } }
proc scr {} { if {[catch {get_screen} s]} { set s $s }; return [regsub -all { +} [string map {\n / \0 {}} $s] { }] }
set t %(t)s
after time $t { __key "CLS:CLEAR 200,&HBFFF:BLOAD\"P.BIN\",R\r" }
after time [expr {$t+5}] { binary scan [debug read_block memory %(res)s 10] H* h; puts $::o "DSKIO write Cy A B, read Cy A B, -, -, differing bytes, done: $h"
  __key "CLS:FILES\"B:\"\r" }
after time [expr {$t+8}] { puts $::o "B: asked   [scr]"; __key " " }
after time [expr {$t+11}] { puts $::o "B: listed  [scr]"; __key "CLS:FILES\"A:\"\r" }
after time [expr {$t+14}] { puts $::o "A: asked   [scr]"; __key " " }
after time [expr {$t+17}] { puts $::o "A: listed  [scr]"; __key "CLS:FILES\r" }
after time [expr {$t+17.5}] { set ::on 0; lit }
proc lit {} { if {$::led_FDD} { set ::on [machine_info time] }; after time 0.02 lit }
after time [expr {$t+25}] { puts $::o "light off after the last command: [expr {$::on ? "yes" : "never lit"}], now [expr {$::led_FDD ? "on" : "off"}]"
  puts $::o "entries called: [lsort [array names ::c]]"; puts $::o END; close $::o; exit }
"""


OURS_EXT = {"zerobas_MSX2_EU": ["-ext", "zerobas-disk"]}      # one drive, as the HB-F700P


def run(machine):
    td = tempfile.mkdtemp(prefix="dos2second_")
    out, tcl, dsk, binf, sym = (os.path.join(td, x) for x in ("o", "t.tcl", "d.dsk", "p.bin", "p.sym"))
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(d.HERE, "dos2second.asm"), binf, sym], check=True)
    res = next(int(x.split()[2].rstrip("H"), 16) for x in open(sym) if x.startswith("result"))
    img = bytearray(open(os.path.join(d.ROOT, "disk", "empty720.dsk"), "rb").read())
    d.fat12_add(img, "P", "BIN", open(binf, "rb").read())
    open(dsk, "wb").write(img)
    open(tcl, "w").write(d.omsx_repl.key_proc() + TCL % dict(out=out, dsk=dsk, res=res, slot=2 if machine in OURS_EXT else 3, t=16 if machine.startswith("Sony") else 10))
    p = subprocess.run(d.omsx_preflight.guarded([d.omsx_preflight.find_omsx(), "-machine", machine, "-ext", "msxdos2", *OURS_EXT.get(machine, []), "-command",
                                                 "set renderer none; set sound_driver null", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=100)
    lines = open(out).read().replace(" / ZB / ", " / Ok / ").splitlines() if os.path.exists(out) else []      # zerobas's prompt is ZB
    got, want, n = open(dsk, "rb").read()[1000 * 512:1003 * 512], bytearray(), 1536
    for hl in range(0x7D00, 0x7D00 + n):        # the program's pattern
        want.append((((hl & 255) ^ (hl >> 8)) + ((0x7D00 + n - hl) >> 8)) & 255)
    lines.insert(0, "the three sectors on the disk: " + ("the pattern" if got == want else "NOT the pattern"))
    return lines if lines[-1:] == ["END"] else lines + ["NOT FINISHED " + p.stderr.decode(errors="replace")[-300:]]


def main():
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        ref, ours = ex.map(run, ["Sony_HB-F700P", "zerobas_MSX2_EU"])
    if "--record" in sys.argv:
        open(OUT, "w").write("# command: python3 probes/dos2/dos2second.py --record; -machine Sony_HB-F700P -ext msxdos2\n" + "\n".join(ref) + "\n")
    want = open(OUT).read().splitlines()[1:]
    bad = 0
    for name, lines in (("HB-F700P", ref), ("our disk ROM with one drive", ours)):
        diff = [f"  {a}\n  {b}" for a, b in zip(want, lines) if a != b] + ([] if len(want) == len(lines) else [f"  {len(lines)} lines, not {len(want)}"])
        bad += bool(diff)
        print(f"{name}: " + ("the same as recorded" if not diff else "recorded, now:\n" + "\n".join(diff)))
    return bad


if __name__ == "__main__":
    sys.exit(main())
