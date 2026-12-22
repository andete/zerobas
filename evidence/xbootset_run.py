#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When the start-up of an MSX2 / MSX2+ machine applies the clock chip's settings: the screen state that a cartridge's
INIT finds, that H.STKE finds after the cartridges, and that is there in the end.

    python3 evidence/xbootset_run.py [MACHINE ...] > evidence/AE_xbootset_msx2.out

Each case boots the machine with the chip's memory filled beforehand and a 16 KB cartridge of our own whose INIT is a RET.
The runs have an openMSX home of their own, so no machine's saved clock memory is touched.
CLEAN-ROOM: own code; breakpoints at our own cartridge's INIT and at the published hook H.STKE; published work-area cells, the
VDP's registers and palette, and the clock chip's registers; no ROM byte is read."""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402

MACHINES = ["Philips_NMS_8250", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
CELLS = [("SCRMOD", 0xFCAF), ("LINL40", 0xF3AE), ("LINL32", 0xF3AF), ("LINLEN", 0xF3B0), ("CLMLST", 0xF3B2),
         ("FORCLR", 0xF3E9), ("BAKCLR", 0xF3EA), ("BDRCLR", 0xF3EB), ("CLIKSW", 0xF3DB), ("CNSDFG", 0xF3DE),
         ("CSRY", 0xF3DC), ("CSRX", 0xF3DD), ("NTMSXP", 0xF417), ("LOW", 0xF406), ("RG1SAV", 0xF3E0), ("RG7SAV", 0xF3E6),
         ("RG9SAV", 0xFFE8), ("RG16SAV", 0xFFEF), ("RG18SAV", 0xFFF1), ("RG21SAV", 0xFFF4), ("RG22SAV", 0xFFF5)]
# registers 0-12: ID, adjust X Y, mode, width (2), three colours, switches, beep, title colour, the last
CASES = [("an empty chip", [0] * 13),
         ("SCREEN 0 width 38, colours 12 5 6, all switches off, adjust 3 14", [10, 3, 14, 0, 6, 2, 12, 5, 6, 0, 2, 2, 9]),
         ("SCREEN 0 width 80, colours 12 5 6, all switches on, adjust 3 14", [10, 3, 14, 0, 0, 5, 12, 5, 6, 15, 2, 2, 9]),
         ("SCREEN 1 width 30, colours 9 1 8, interlace, key line and 2400 baud on", [10, 0, 0, 3, 14, 1, 9, 1, 8, 9, 1, 0, 0])]


def boot(machine, b2):
    with tempfile.TemporaryDirectory(prefix="xbootset_") as d:
        out, tcl, rom = (os.path.join(d, n) for n in ("out", "run.tcl", "cart.rom"))
        with open(rom, "wb") as f:
            f.write(b"AB\x10\x40".ljust(16, b"\0") + b"\xC9".ljust(0x4000 - 16, b"\0"))
        fill = "\n".join(f"debug write {{Real time clock SRAM}} {26 + i} {v}" for i, v in enumerate(b2 + [0] * 13))
        cells = " ".join(str(a) for _, a in CELLS)
        with open(tcl, "w") as f:
            f.write(f'''set throttle off
{fill}
set o [open {{{out}}} w]
proc shot {{name}} {{
  set l [list $name]
  foreach a {{{cells}}} {{ lappend l [debug read memory $a] }}
  foreach r {{0 1 7 9 18}} {{ lappend l [debug read {{VDP regs}} $r] }}
  puts $::o $l
  flush $::o
}}
debug set_bp 0x4010 {{[pc_in_slot 1]}} {{ shot INIT }}
debug set_bp 0xFEDA {{}} {{ shot H.STKE }}
after time 40 {{ shot end; close $::o; exit }}
''')
        env = dict(os.environ, OPENMSX_HOME=d)
        env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
        r = subprocess.run([omsx_preflight.find_omsx(), "-machine", machine, "-carta", rom, "-command", "set renderer none",
                            "-script", tcl], env=env, capture_output=True, text=True, timeout=200)
        lines = [x.split() for x in open(out).read().splitlines()] if os.path.exists(out) else []
        if not lines or lines[-1][0] != "end":
            sys.exit(f"{machine}: no reading: {r.stderr[-300:]}")
        first = [x[0] for x in lines].index("INIT")     # the hook's address also comes by before the machine is set up
        return [x for i, x in enumerate(lines) if i >= first and x != lines[i - 1]]


def main():
    machines = sys.argv[1:] or MACHINES
    print("# command: python3 evidence/xbootset_run.py " + " ".join(sys.argv[1:]))
    print("# machines: " + ",".join(machines))
    with ThreadPoolExecutor(4) as pool:
        res = {(m, k): pool.submit(boot, m, c[1]) for m in machines for k, c in enumerate(CASES)}
    for m in machines:
        print("\n" + m)
        for k, (name, b2) in enumerate(CASES):
            print(f"  {name}: block 2 " + "".join(f"{v:X}" for v in b2))
            for where, *v in res[m, k].result():
                v = list(map(int, v))
                print(f"    {where:7}" + " ".join(f"{n}={x:02X}" for (n, _), x in zip(CELLS, v))
                      + " R0/1/7/9/18=" + " ".join(f"{x:02X}" for x in v[len(CELLS):]))


main()
