#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How an MSX-DOS 2 kernel cuts up a long read or write for the disk driver, and the addresses it gives.

    python3 probes/dos2/dos2pages_probe.py --record        kernel 2.20's cartridge, writes dos2pages_probe.out
    python3 probes/dos2/dos2pages_probe.py --check         our MSX-DOS 2 ROM

probes/dos2/dos2pages.asm reads and writes a file of 40 KB at thirteen addresses. Each entry of DSKIO ($4010) is noted: R or W, the first sector, the
number of sectors, the address. The kernel splits at every page of 16 KB and has the memory in page 2 at the call. A sector that lies across two pages
goes alone: through a buffer of its own on 2.20 (or not at all when that still has it), to the program's address on ours. The probe leaves it out.
Needs zerobas-dos's MSXDOS2.SYS and COMMAND2.COM, as probes/dos2/dos2basic.py.
CLEAN-ROOM: registers at the published entry of our own disk ROM, on a machine without any other disk ROM. No ROM byte is read.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", x) for x in ("lib", "disk", "programs")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_msxdos2  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "dos2pages_probe.out")
TCL = ("!proc pg_x {} { mr_note \"| [expr {[reg f]&1?{W}:{R}}][reg de]/[reg b]@[format %04X [reg hl]]\" }; debug set_bp 0x4010 {[pc_in_slot 3 1]} pg_x; "
       "debug set_watchpoint write_io 0x2E {} {mr_note \"|#$::wp_last_value\"}")


def run(machine):
    com = probe_tmp.tmp("dos2pages") + ".com"
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "dos2pages.asm"), com], check=True, capture_output=True)
    disk = bytearray(random_msxdos2.disk())
    fat12_add(disk, "BIG", "DAT", bytes((i >> 8) ^ (i & 255) for i in range(40960)))
    fat12_add(disk, "X", "COM", open(com, "rb").read())
    s = msxrun.session(machine, ["", TCL, "X"], disks={"a": bytes(disk)}, limit=200, silent=25)
    lines = []
    for part in "".join(str(s.notes)).split("#")[1:]:
        n, rest = part.split("|", 1) if "|" in part else (part, "")
        calls = [f"{c}@{a}" for c, a in re.findall(r"([RW]\d+/\d+)@([0-9A-F]{4})", rest)
                 if not (c.endswith("/1") and (0xA000 <= int(a, 16) < 0xBE00 or int(a, 16) & 0x3FFF > 0x3E00))]
        lines.append(f"{int(re.sub(r'[^0-9]', '', n))}: {' '.join(calls)}")
    # the end of the program: its last write, then the directory and the shell again
    return [x if i < 25 else x.split(" ")[0] + " " + x.split(" ")[1] for i, x in enumerate(lines)]


def main(argv):
    got = run("zerobas_MSX2_EU_DISK" + ("+msxdos2" if argv == ["--record"] else "+zerobas-dos2"))
    if argv == ["--record"]:
        open(OUT, "w").write("# command: python3 probes/dos2/dos2pages_probe.py --record\n" + "\n".join(got) + "\n")
        print("\n".join(got))
        return len(got) != 26
    want = open(OUT).read().splitlines()[1:]
    for a, b in zip(want, got):
        if a != b:
            print(f"DIFF 2.20: {a}\n     ours: {b}")
    print(f"dos2pages: {sum(a == b for a, b in zip(want, got))} of {len(want)} transfers as kernel 2.20")
    return want != got


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
