#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- Microsoft's MSXDOS.SYS / COMMAND.COM run as they are; only writes to the FDC's command
# register (and its track / sector registers read at that moment) are logged. No ROM or RAM code is read.
# command: python3 -u evidence/dirsnext_probe.py > evidence/AE_dirsnext.out
"""D-DIRSNEXT: does MSX-DOS DIR read each root sector once, or once per entry found?

The DOS session harness (disk_probe_dossession: the reference MSX-DOS 1 disk, keys typed at A>) on a copy of the disk
with empty files (no cluster, size 0) written into the root's free slots on the host, up to 40 entries: the root's
first three sectors (logical 7, 8, 9) hold them. Then DIR twice, one right after the other. Every write to the FDC's
command register is logged with the step it falls in, the track and sector registers and machine_info time. Printed per
machine and step: the number of commands, the reads per track / sector (the side is not logged: 8A is a side-1
read), and the sequence as command:track/sector@seconds from the step's first command. The DOS disk's listing is
not printed.
"""
import collections
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dossession as DS  # noqa: E402
import probe_tmp  # noqa: E402

MACHINES = (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+HBD-F1", "Philips_VG_8020_HBDF1", 0x7FF8),
            ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8))
DS.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("dir1", "DIR", 8), ("dir2", "DIR", 8)]

_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":                                 # the harness's last file: then fill the root to 40 entries
        slots = [o for o in range(7 * 512, 14 * 512, 32) if img[o] in (0, 0xE5)]
        used = 112 - len(slots)
        for i, o in enumerate(slots[:max(0, 40 - used)]):
            img[o:o + 32] = f"E{i + 1:<7d}DAT".encode() + bytes([0x20]) + bytes(20)


DS.fat12_add = fat12_add


def run(m, base):
    log = probe_tmp.tmp(f"dirsnext_{m}.log")
    if os.path.exists(log):
        os.unlink(log)
    orig = DS.tcl

    def tcl(out):
        body = orig(out)
        wp = "\n".join([
            f"set ::__cf [open {{{log}}} w]",
            "proc __fdc {} { if {![info exists ::cur]} return; set t [lindex $::cur 0]; "
            "puts $::__cf [format {%s %02X %d/%d %.4f} $t $::wp_last_value "
            f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}] [machine_info time]]; "
            "flush $::__cf }",
            f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}", ""])
        return body.replace("\nnext\n", "\n" + wp + "next\n")
    DS.tcl = tcl
    try:
        lines, _ = DS.run(m)
    finally:
        DS.tcl = orig
    rows = [ln.split() for ln in open(log).read().splitlines()] if os.path.exists(log) else []
    return lines, rows


def main():
    if not os.path.isfile(DS.DOS):
        print("INSTRUMENT FAULT: no MSX-DOS 1 system disk")
        return 2
    for side, m, base in MACHINES:
        lines, rows = run(m, base)
        print(f"== {side} ({len(lines)} steps snapped)")
        for tag in ("dir1", "dir2"):
            r = [x for x in rows if x[0] == tag]
            reads = collections.Counter(x[2] for x in r if int(x[1], 16) & 0xF0 in (0x80, 0x90))
            span = f"{float(r[-1][3]) - float(r[0][3]):.2f} s" if r else "-"
            print(f"   {tag}: {len(r)} commands, reads per track/sector {dict(sorted(reads.items()))}, first to last {span}")
            t0 = float(r[0][3]) if r else 0.0
            print("      " + " ".join(f"{x[1]}:{x[2]}@{float(x[3]) - t0:.2f}" for x in r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
