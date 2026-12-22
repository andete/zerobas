#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What the start-up of an MSX2 / MSX2+ machine does to the clock chip's settings (blocks 2 and 3), and which it applies.

    python3 evidence/xclkboot_run.py [MACHINE ...] > evidence/AE_xclkboot_msx2.out

Each case boots the machine with the chip's memory filled beforehand, then reads the memory and published work-area
cells. The runs have an openMSX home of their own, so no machine's saved clock memory is touched.
CLEAN-ROOM: own code; the clock chip's registers and work-area cells only; no ROM byte is read."""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402

MACHINES = ["Philips_NMS_8250", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
CELLS = [("SCRMOD", 0xFCAF), ("LINL40", 0xF3AE), ("LINL32", 0xF3AF), ("FORCLR", 0xF3E9), ("BAKCLR", 0xF3EA),
         ("BDRCLR", 0xF3EB), ("CLIKSW", 0xF3DB), ("CNSDFG", 0xF3DE), ("RG9SAV", 0xFFE8), ("RG18SAV", 0xFFF1),
         ("NTMSXP", 0xF417)]
# registers 0-12: ID, adjust X Y, mode, width (2), three colours, switches, beep, title colour, the last
OWN = [3, 14, 0, 6, 2, 12, 5, 6, 1, 7, 2, 9]          # SCREEN 0 width 38, 12 on 5, border 6, key line off
B3 = [0] + [3, 4, 5, 4] + [0] * 8                     # ID 0, a two-character title "CE"
CASES = [("all 0", [0] * 13, [0] * 13), ("all F", [15] * 13, [15] * 13),
         ("ID A, own settings", [10] + OWN, B3), ("ID 5, own settings", [5] + OWN, B3),
         ("ID 0, own settings", [0] + OWN, B3), ("ID F, own settings", [15] + OWN, B3),
         ("ID A, own settings, block 3 all F", [10] + OWN, [15] * 13)]


def boot(machine, b2, b3):
    with tempfile.TemporaryDirectory(prefix="xclkboot_") as d:
        out, tcl = os.path.join(d, "out"), os.path.join(d, "run.tcl")
        fill = "\n".join(f"debug write {{Real time clock SRAM}} {26 + i} {v}" for i, v in enumerate(b2 + b3))
        cells = " ".join(str(a) for _, a in CELLS)
        with open(tcl, "w") as f:
            f.write(f'''set throttle off
{fill}
after time 40 {{
  set o [open {{{out}}} w]
  set l {{}}
  for {{set i 26}} {{$i < 52}} {{incr i}} {{ lappend l [expr {{[debug read {{Real time clock SRAM}} $i] & 15}}] }}
  foreach a {{{cells}}} {{ lappend l [debug read memory $a] }}
  puts $o $l
  close $o
  exit
}}
''')
        env = dict(os.environ, OPENMSX_HOME=d)
        env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
        subprocess.run([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none",
                        "-script", tcl], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=200)
        return list(map(int, open(out).read().split()))


def main():
    machines = sys.argv[1:] or MACHINES
    print("# command: python3 evidence/xclkboot_run.py " + " ".join(sys.argv[1:]))
    print("# machines: " + ",".join(machines))
    hx = lambda v: "".join(f"{x:X}" for x in v)  # noqa: E731
    with ThreadPoolExecutor(4) as pool:
        res = {(m, k): pool.submit(boot, m, c[1], c[2]) for m in machines for k, c in enumerate(CASES)}
    for m in machines:
        print("\n" + m)
        for k, (name, b2, b3) in enumerate(CASES):
            r = res[m, k].result()
            print(f"  {name}: block 2 {hx(b2)} -> {hx(r[:13])}, block 3 {hx(b3)} -> {hx(r[13:26])}\n    "
                  + " ".join(f"{n}={v:02X}" for (n, _), v in zip(CELLS, r[26:])))


main()
