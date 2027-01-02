#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A machine-code routine called from BASIC puts RAM into page 0 and uses the slot routines the disk ROM left there.

A program that was made for MSX-DOS and is loaded with BLOAD does this. RDSLT, WRSLT, and CALSLT and RST $30 to a BIOS entry have
to work after BASIC has started, and on some machines the interrupt does too. A call to page 1 or 2 (the disk ROM
through $F37D is one) comes back on the VG-8020 only; "no RAM" means that it came back and page 0 was the BIOS meanwhile. probes/bios/page0basic.asm is the routine.

    python3 probes/bios/page0basic_probe.py MACHINE ...            print each machine's answers
    python3 probes/bios/page0basic_probe.py --check MACHINE ...    all have to be ok

CLEAN-ROOM: an own routine and the text screen.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402, F401

SCRIPT = "after time 24 { puts $::out [get_screen]; exit }"
CASES = ["RDSLT", "WRSLT", "CALSLT", "RST $30", "CALSLT page 2", "DSKRST", "RDABS page 0", "interrupt"]
BASIC = ('10 SCREEN0:CLEAR 200,&HC000:BLOAD"P.BIN":DEFUSR=&HC000:POKE&HC003,{}\r\n'
         '20 A=USR(0):PRINT"R";PEEK(&HC004)\r\n')
ANSWERS = {"R 90": "ok", "R 238": "wrong", "R 221": "no RAM"}
LISTED = {"CALSLT page 2", "RDABS page 0"}  # "no RAM" there is a listed difference (disk/docs/overview/differences.md)


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    code = pathlib.Path(tempfile.mkdtemp()) / "p.bin"
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "probes/bios/page0basic.asm"), str(code)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    body = code.read_bytes()
    bload = b"\xfe\x00\xc0" + (0xC000 + len(body) - 1).to_bytes(2, "little") + b"\x00\xc0" + body

    def run(job):
        machine, case = job
        disk = msxrun.disk({"P.BIN": bload, "AUTOEXEC.BAS": BASIC.format(case).encode()})
        rows = [r.strip() for r in msxrun.start(machine, SCRIPT, disks={"a": disk}, timeout=60).out.split("\n")]
        return next((ANSWERS[r] for r in rows if r in ANSWERS), "hangs")

    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(run, [(m, c) for m in machines for c in range(len(CASES))]))
    for i, machine in enumerate(machines):
        print(f"{machine}:", ", ".join(f"{n} {g}" for n, g in zip(CASES, got[i * len(CASES):])))
    bad = sum(g != "ok" and not (g == "no RAM" and CASES[i % len(CASES)] in LISTED) for i, g in enumerate(got))
    if check:
        print("page0basic:", "FAIL" if bad else "PASS")
    return 1 if check and bad else 0


if __name__ == "__main__":
    sys.exit(main())
