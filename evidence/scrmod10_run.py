#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which work-area values BASIC's SCREEN 8, 10, 11 and 12 leave on the MSX2+ reference (Panasonic FS-A1WSX).

    python3 evidence/scrmod10_run.py > evidence/AE_scrmod10_wsx.out

A BASIC program sets each mode and PEEKs published work-area cells into free RAM; the debugger then reads that RAM and
the VDP's register 25. CLEAN-ROOM: no ROM byte is read."""
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402

CELLS = [("SCRMOD", 0xFCAF), ("RG25SAV", 0xFFFA), ("MODE", 0xFAFC), ("RG0SAV", 0xF3DF), ("RG1SAV", 0xF3E0),
         ("RG8SAV", 0xFFE7), ("RG9SAV", 0xFFE8), ("FORCLR", 0xF3E9), ("ATRBYT", 0xF3F2), ("LINLEN", 0xF3B0)]
MODES = [8, 10, 11, 12, 5, 8]
PROG = ["10 CLEAR 200,&HCFFF:A=&HD000",
        "20 READ S:IF S<0 THEN POKE &HCFFF+1+240,165:GOTO 60",
        "30 SCREEN S:RESTORE 80:FOR I=1 TO %d:READ B:POKE A,PEEK(B):A=A+1:NEXT" % len(CELLS),
        "40 POKE A,VDP(26):A=A+1:K=K+1:RESTORE 70:FOR I=1 TO K:READ B:NEXT",
        "50 GOTO 20", "60 GOTO 60",
        "70 DATA " + ",".join(map(str, MODES)) + ",-1",
        "80 DATA " + ",".join("&H%04X" % c for _, c in CELLS)]


def main():
    d = tempfile.mkdtemp(prefix="scrmod10_")
    out, tcl = os.path.join(d, "out"), os.path.join(d, "run.tcl")
    text = "\\r".join(PROG + ["RUN", ""]).replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
    with open(tcl, "w") as f:
        f.write(f'''set throttle off
proc finish {{}} {{
  set o [open {{{out}}} w]
  set l {{}}
  for {{set i 0}} {{$i < 241}} {{incr i}} {{ lappend l [debug read memory [expr {{0xD000 + $i}}]] }}
  puts $o $l
  if {{[catch {{get_screen}} s]}} {{ set s {{no text screen}} }}
  puts $o $s
  close $o
  exit
}}
after time 30 {{ type "{text}" }}
after time 120 finish
''')
    subprocess.run([omsx_preflight.find_omsx(), "-machine", "Panasonic_FS-A1WSX", "-command", "set renderer none",
                    "-script", tcl], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    lines = open(out).read().split("\n")
    v = list(map(int, lines[0].split()))
    print("# command: python3 evidence/scrmod10_run.py")
    print("# machine: Panasonic_FS-A1WSX")
    if v[240] != 0xA5:
        sys.exit("NO READING\n" + "\n".join(lines[1:]))
    n = len(CELLS) + 1
    for k, m in enumerate(MODES):
        r = v[n * k:n * k + n]
        print(f"SCREEN {m:2}: " + " ".join(f"{c}=${x:02X}" for (c, _), x in zip(CELLS, r)) + f" VDP(26)=${r[-1]:02X}")


main()
