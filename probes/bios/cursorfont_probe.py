#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where the text cursor's picture is made: in the letters' table that CGPBAS ($F924) says, not in the one of the SCREEN mode.

CLEAN-ROOM: our own BASIC program: it points the published cell CGPBAS at $1800, puts a pattern of its own there for the space and
shows the cursor; VPEEK then says in which table character 255 has changed.

  python3 probes/bios/cursorfont_probe.py --record     the originals -> evidence/cursorfont_probe.out
  python3 probes/bios/cursorfont_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "cursorfont_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSXTR_JP_DISK"]
PROGRAM = """10 DEFINT A-Z:FOR M=0 TO 1:SCREEN M:WIDTH 29:KEY OFF
20 S=&H1900:FOR I=0 TO 7:VPOKE S+I,I*8:NEXT
30 VPOKE &H7FF,3:VPOKE &HFFF,3:VPOKE &H1FFF,3
40 PRINT CHR$(27);"x5";:P=PEEK(&HF925):POKE &HF925,&H18
50 PRINT CHR$(27);"y5";:PRINT " ";:PRINT CHR$(27);"x5";:POKE &HF925,P
60 LPRINT "SCREEN";M;"$07FF";VPEEK(&H7FF);"$0FFF";VPEEK(&HFFF);"$1FFF";VPEEK(&H1FFF)
70 NEXT:SCREEN 0:END
"""


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = {m: [x.strip() for x in a.printer if x.strip()] for m, a in basrun.run(PROGRAM, machines, {}, 60).items()}
    if record:
        if any(got[m] != got[machines[0]] or len(got[m]) != 2 for m in machines):
            print(got, "\nREFUSED: no answer, or the originals differ")
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/cursorfont_probe.py --record\n# the same on: " + ", ".join(machines) + "\n" + "\n".join(got[machines[0]]) + "\n")
        print(open(OUT).read())
        return 0
    want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
    bad = [f"{m}: want {want}, got {got[m]}" for m in machines if got[m] != want]
    print(*bad, f"cursorfont: {len(machines) - len(bad)} of {len(machines)} as the originals", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
