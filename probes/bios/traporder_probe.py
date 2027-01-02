#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Several traps that are due at the same moment: which subroutine runs first, and where does the next one interrupt it?

CLEAN-ROOM: only our own BASIC programs and what they print. An ON ERROR handler switches the traps on and waits; no trap is served
there, so every event waits for the RESUME. The keys are pressed when the program writes to port $2E. Each subroutine has four
statements that add its letter and a number: 1x and 2x KEY(1) and KEY(2), B STOP, S SPRITE, G STRIG(0), I INTERVAL; a to h is the
main program.

  python3 probes/bios/traporder_probe.py --record              the six originals -> evidence/traporder_probe.out
  python3 probes/bios/traporder_probe.py --check [OURS ...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "traporder_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]
CASES = ["INTERVAL ON:SPRITE ON:STRIG(0) ON:STOP ON:KEY(1) ON:KEY(2) ON", "INTERVAL ON:SPRITE ON", "STRIG(0) ON:STOP ON",
         "KEY(1) ON:INTERVAL ON", "SPRITE ON:KEY(2) ON", "STOP ON:KEY(1) ON", "STRIG(0) ON:SPRITE ON", "KEY(2) ON:KEY(1) ON"]
PRESS = {"STRIG(0)": "after time 0.5 {keymatrixdown 8 1; after time 0.2 {keymatrixup 8 1}}",
         "KEY(1)": "after time 1.0 {keymatrixdown 6 32; after time 0.2 {keymatrixup 6 32}}",
         "KEY(2)": "after time 1.5 {keymatrixdown 6 64; after time 0.2 {keymatrixup 6 64}}",
         "STOP ": "after time 2.0 {keymatrixdown 6 2; keymatrixdown 7 16; after time 0.2 {keymatrixup 7 16; keymatrixup 6 2}}"}


def program(on):
    def sub(n, c):
        return f'{n} A$=A$+"{c}1 ":A$=A$+"{c}2 ":A$=A$+"{c}3 ":A$=A$+"{c}4 ":RETURN\n'
    return f'''10 CLEAR 2000:SCREEN 1:SPRITE$(0)=STRING$(8,255):PUT SPRITE 0,(50,50),15,0:PUT SPRITE 1,(52,52),15,0
20 ON INTERVAL=200 GOSUB 300:ON SPRITE GOSUB 310:ON STRIG GOSUB 320:ON STOP GOSUB 330:ON KEY GOSUB 340,350
30 A$="":ON ERROR GOTO 100:ERROR 99
40 A$=A$+"a ":A$=A$+"b ":A$=A$+"c ":A$=A$+"d ":A$=A$+"e ":A$=A$+"f ":A$=A$+"g ":A$=A$+"h "
50 FOR I=1 TO 20:NEXT:INTERVAL OFF:SPRITE OFF:STRIG(0) OFF:STOP OFF:KEY(1) OFF:KEY(2) OFF
60 SCREEN 0:LPRINT A$:END
100 {on}:T=TIME:OUT &H2E,1
110 IF TIME<T+260 THEN 110
120 PUT SPRITE 1,(150,150):T=TIME
130 IF TIME<T+4 THEN 130
140 RESUME 40
''' + sub(300, "I") + sub(310, "S") + sub(320, "G") + sub(330, "B") + sub(340, "1x") + sub(350, "2x")


def answer(job):
    machine, on = job
    keys = "; ".join(tcl for word, tcl in PRESS.items() if word in on)
    r = msxrun.session(machine, ["!proc to_go {} {" + keys + "}; debug set_watchpoint write_io 0x2E {} {to_go}", 'RUN"P.BAS"'],
                       disks={"a": msxrun.disk({"P.BAS": program(on)})}, limit=60, silent=12)
    return r.printer.decode("latin1").strip() or "no answer"


def main(argv):
    mode = argv[0] if argv else ""
    if mode not in ("--record", "--check"):
        print(__doc__)
        return 2
    machines = REFS if mode == "--record" else argv[1:] or OURS
    jobs = [(m, c) for m in machines for c in CASES]
    with ThreadPoolExecutor(7) as pool:
        got = dict(zip(jobs, pool.map(answer, jobs)))
    if mode == "--record":
        split = [c for c in CASES if len({got[m, c] for m in machines}) != 1 or got[machines[0], c] == "no answer"]
        if split:
            print("the originals differ or gave no answer:", split)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/traporder_probe.py --record\n# the same on " + ", ".join(machines) + "\n")
            f.writelines(f"{c} => {got[machines[0], c]}\n" for c in CASES)
        return 0
    want = dict(line.rstrip("\n").split(" => ") for line in open(OUT) if " => " in line)
    bad = 0
    for m in machines:
        wrong = [c for c in CASES if got[m, c] != want[c]]
        for c in wrong:
            print(f"  {c}\n    the originals: {want[c]}\n    here:          {got[m, c]}")
        print(f"{m}: {len(CASES) - len(wrong)} of {len(CASES)} as the originals")
        bad += len(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
