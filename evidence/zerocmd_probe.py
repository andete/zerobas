#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- Microsoft's MSXDOS.SYS / COMMAND.COM run as they are; typed keys in, the screen out. No ROM
# or RAM code is read.
# command: python3 -u evidence/zerocmd_probe.py > evidence/AE_zerocmd.out
"""D-ZEROCMD: after DIR's media error on an all-zero disk, what does the next command's lookup read?

As evidence/dirzerodos_probe.py (the reference MSX-DOS 1 disk boots, the disk in drive A is changed for an all-zero
720 KB image, DIR is typed), then the CF-3300's question answered A (Abort; on the others A is a command name), then
XYZ typed twice, 2 s apart. Every write to the FDC's command register is logged with its step, the track and sector
registers and machine_info time. Printed per machine and step: the last screen rows (error text only) and the FDC
commands as command:track/sector@seconds from the step's first command.
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
sys.argv = sys.argv[:1]
import disk_probe_dossession as DS, probe_tmp
zero = probe_tmp.tmp("zero.dsk"); open(zero, "wb").write(bytes(737280))
DS.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("swap", "", 2), ("dir", "DIR", 8), ("ans", "A", 6), ("cmd1", "XYZ", 6), ("cmd2", "XYZ", 6)]
DS.NO_PROMPT = ("boot", "swap", "dir", "ans", "cmd1", "cmd2")
orig = DS.tcl
FDC = {"National_CF-3300": 0x7FB8, "Philips_VG_8020_HBDF1": 0x7FF8, "C-BIOS_MSX1_EU_REPACK_DISK": 0x7FB8}
CUR = {}


def tcl(out):
    b = orig(out)
    base, log = CUR["base"], CUR["log"]
    wp = "\n".join([
        f"set ::__cf [open {{{log}}} w]",
        "proc __fdc {} { if {![info exists ::cur]} return; set t [lindex $::cur 0]; "
        "puts $::__cf [format {%s %02X %d/%d %.4f} $t $::wp_last_value "
        f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}] [machine_info time]]; "
        "flush $::__cf }",
        f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}", ""])
    b = b.replace("\nnext\n", "\n" + wp + "next\n")
    b = b.replace(DS.TYPE_LINE, '  if {$tag eq "swap"} { diska {%s} } elseif {$tag ne "boot"} { type "$typed\\r" }' % zero)
    return b.replace("set prompt [expr {$tag in {boot datecmd basic basicmem copyconin conline}",
                     "set prompt [expr {$tag in {" + " ".join(DS.NO_PROMPT) + "}")
DS.tcl = tcl
for m in ("National_CF-3300", "Philips_VG_8020_HBDF1", "C-BIOS_MSX1_EU_REPACK_DISK"):
    CUR["base"], CUR["log"] = FDC[m], probe_tmp.tmp(f"zerocmd_{m}.log")
    if os.path.exists(CUR["log"]):
        os.unlink(CUR["log"])
    lines, _ = DS.run(m)
    rows = [x.split() for x in open(CUR["log"]).read().splitlines()] if os.path.exists(CUR["log"]) else []
    print("==", m)
    for ln in lines:
        tag, w, csr, h = ln.split(" ", 3); w = int(w[2:]); b = bytes.fromhex(h.strip())
        rs = [b[i:i + w].decode("latin1").rstrip() for i in range(0, len(b), w)]
        rs = [r for r in rs if r.strip()]
        if tag in ("dir", "ans", "cmd1", "cmd2"):
            r = [x for x in rows if x[0] == tag]
            t0 = float(r[0][3]) if r else 0.0
            print(tag, rs[-3:])
            print("     FDC:", " ".join(f"{x[1]}:{x[2]}@{float(x[3]) - t0:.2f}" for x in r) or "none")
