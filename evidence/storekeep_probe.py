# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What storing a line and DELETE leave behind: the answers on the screen, two machines side by side.

    python3 evidence/storekeep_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed and the screen is read. No ROM byte is read.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_repl as R  # noqa: E402

LINES = ["NEW", "0 REM A", "10 REM B", "DELETE", "LIST", "NEW", "DEFINTA:A=1.7:PRINTA", "10 REM", "A=1.7:PRINTA", "DEFSTRB", "10", 'B="X"', "DEFINTA", "20 REM", "DELETE20", "A=1.7:PRINTA"]


def text(screen):
    """The answer in one line, without the key line and with one name for both prompts."""
    return " ".join("Ok" if w == "ZB" else w for w in str(screen).split("color")[0].split()).removeprefix("Ok ")


def main():
    machines = sys.argv[1:] or ["Philips_VG_8020", "zerobas_MSX1_EU"]
    print("# command: python3 evidence/storekeep_probe.py " + " ".join(machines))
    got = [[text(x) for x in R.run_cases(m, [("direct", [x]) for x in LINES], batch=True, reset=("CLS",))] for m in machines]
    bad = 0
    for row in zip(LINES, *got):
        same = len(set(row[1:])) == 1
        bad += not same
        print("%-24s %s" % (row[0], row[1] if same else "DIFFERS " + " | ".join(row[1:])))
    print(f"# {len(LINES)} lines, {bad} differ")


if __name__ == "__main__":
    main()
