#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- Microsoft's MSXDOS.SYS / COMMAND.COM run as they are; typed keys in, the screen out. No ROM
# or RAM code is read.
# command: python3 -u evidence/dirzerodos_probe.py > evidence/AE_dirzerodos.out
"""D-DIRZERODOS: MSX-DOS DIR on an all-zero disk (no media ID in the FAT's first byte).

The DOS session harness (disk_probe_dossession: the reference MSX-DOS 1 disk, keys typed at A>) boots, then the disk in
drive A is changed for an all-zero 720 KB image and DIR is typed, then A (the CF-3300's Abort; on the others a
command name). Printed per machine: the last screen rows after each of the two steps (error text only: the DOS
disk's listing is never on screen here).
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
sys.argv = sys.argv[:1]
import disk_probe_dossession as DS, probe_tmp
zero = probe_tmp.tmp("zero.dsk"); open(zero, "wb").write(bytes(737280))
DS.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("swap", "", 2), ("dir", "DIR", 8), ("ans", "A", 6)]
DS.NO_PROMPT = ("boot", "swap", "dir", "ans")
orig = DS.tcl
def tcl(out):
    b = orig(out)
    b = b.replace(DS.TYPE_LINE, '  if {$tag eq "swap"} { diska {%s} } elseif {$tag ne "boot"} { type "$typed\\r" }' % zero)
    return b.replace("set prompt [expr {$tag in {boot datecmd basic basicmem copyconin conline}",
                     "set prompt [expr {$tag in {" + " ".join(DS.NO_PROMPT) + "}")
DS.tcl = tcl
for m in ("National_CF-3300", "Philips_VG_8020_HBDF1", "C-BIOS_MSX1_EU_REPACK_DISK"):
    lines, _ = DS.run(m)
    print("==", m)
    for ln in lines:
        tag, w, csr, h = ln.split(" ", 3); w = int(w[2:]); b = bytes.fromhex(h.strip())
        rs = [b[i:i + w].decode("latin1").rstrip() for i in range(0, len(b), w)]
        rs = [r for r in rs if r.strip()]
        if tag in ("dir", "ans"):
            print(tag, rs[-5:])
