#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- registers at OUR disk ROM's INIT entry (our own code), work-area RAM and VRAM after the
# boot. No reference ROM or RAM code is read; MSXDOS.SYS / COMMAND.COM run as they are.
# command: python3 -u evidence/initslot_probe.py > evidence/AE_initslot.out
"""Where a disk ROM's INIT finds its slot: A, C or IY's high byte, per BIOS.

Part 1: a breakpoint at our ROM's INIT entry (init_gate, read from build/disk.sym), in the disk ROM's slot, logs
A, C and IYH; 20 s after power-on DRVTBL ($FB21-$FB22) and HIMEM ($FC4A) are read. Hosts: three MSX2 machines with
Microsoft's BIOS and the zerobas-disk extension (Canon V-25, Panasonic FS-A1, Philips NMS 8220; openMSX puts it in
slot 1), the Philips VG-8020 (MSX1) likewise, the National CF-3300 with our disk ROM in place of its own (3-1), and
three C-BIOS machines with our disk ROM (MSX1 EU under zerobas BASIC, whose own scan calls INIT; MSX2 EU and MSX2+
EU without BASIC).
Part 2: the three MSX2 machines boot a private copy of the reference MSX-DOS 1 disk (MSXDOS.SYS 1.03 / COMMAND.COM
1.08); Enter answers the date question at 30 s, and at 40 s the first 16 KB of VRAM are searched for the A> prompt
(only yes / no is printed).
"""
import os, re, shutil, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "tools"), os.path.join(REPO, "probes", "lib")]
import openmsx_paths, probe_tmp

OPENMSX = openmsx_paths.find_openmsx_binary()
SYM = open(os.path.join(REPO, "build", "disk.sym")).read()
INIT = int(re.search(r"^init_gate\s+EQU\s+0?([0-9A-F]+)H", SYM, re.M).group(1), 16)
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
HOSTS = (("Canon_V-25", True, "1"), ("Panasonic_FS-A1", True, "1"), ("Philips_NMS_8220", True, "1"),
         ("Philips_VG_8020", True, "1"), ("National_CF-3300_ZEROBASDISK", False, "3 1"),
         ("C-BIOS_MSX1_EU_REPACK_DISK", False, "3 1"), ("CBIOS2_CUR_MSX2_EU_NOBASIC_DISK", False, "3 1"),
         ("CBIOS2_CUR_MSX2P_EU_NOBASIC_DISK", False, "3 3"))


def run(machine, ext, slot, disk, wait):
    log = probe_tmp.tmp(f"initslot_{machine}.log")
    script = probe_tmp.tmp(f"initslot_{machine}.tcl")
    lines = ["set renderer none", "set throttle off", f'set ::log [open "{log}" w]',
             f"debug set_bp 0x{INIT:04X} {{[pc_in_slot {slot}]}} {{",
             '  puts $::log [format "INIT A=%02X C=%02X IYH=%02X" [reg A] [reg C] [expr {[reg IY] >> 8}]]', "}"]
    if disk:
        lines += [f'diska "{disk}"', f"after time {wait - 10} {{type \\r}}"]
    lines += [f"after time {wait} {{",
              '  puts $::log [format "DRVTBL %02X %02X HIMEM %04X" [peek 0xFB21] [peek 0xFB22] [peek16 0xFC4A]]',
              "  set t \"\"",
              "  for {set i 0} {$i < 0x4000} {incr i} { append t [format %c [vpeek $i]] }",
              '  puts $::log "PROMPT [expr {[string first "A>" $t] >= 0 ? "yes" : "no"}]"',
              "  close $::log; exit", "}"]
    open(script, "w").write("\n".join(lines) + "\n")
    cmd = [OPENMSX, "-machine", machine] + (["-ext", "zerobas-disk"] if ext else []) + ["-script", script]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    return open(log).read().split("\n") if os.path.exists(log) else ["NO READING"]


print(f"our INIT entry: ${INIT:04X} (build/disk.sym init_gate)")
print("\n== part 1: no disk, 20 s")
for m, ext, slot in HOSTS:
    r = run(m, ext, slot, None, 20)
    print(f"{m:34s} {' | '.join(x for x in r if x and not x.startswith('PROMPT'))}")
print("\n== part 2: the MSX-DOS disk, 40 s")
for m, ext, slot in HOSTS[:3]:
    d = probe_tmp.tmp(f"initslot_{m}.dsk")
    shutil.copyfile(DOS, d)
    r = run(m, ext, slot, d, 40)
    print(f"{m:34s} {' | '.join(x for x in r if x)}")
