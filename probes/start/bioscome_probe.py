#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: two addresses in the BIOS that cartridges call are called from our own program in RAM; only the registers after the return are read.
# No ROM byte is read and no code is followed.
"""bioscome_probe.py -- two addresses inside the BIOS that cartridges call: what the registers are when they are back.

    python3 probes/start/bioscome_probe.py --record           the originals into bioscome_probe.out
    python3 probes/start/bioscome_probe.py --check [OURS]     ours against them

$1504: on an MSX1 A = a music queue's number, 0 to 3, and HL = its block of six bytes in the queue table ($F959); A = C = the distance and B = 0.
From the MSX2 on it is two instructions further in the same routine: the distance is 2 * A + B. A cartridge of 1985 calls it with A = 0 and B = 0.
$0800: a cartridge returns there by mistake, with a value left on its stack. The originals come back with C and DE kept, and from the MSX2 on B and HL as well.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "cartridge")]
import basrun  # noqa: E402
import cartentry_probe as ce  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "bioscome_probe.out")
ROWS = {"$1504": (0x1504, ["0100345678ABCDEF", "FE01000000000000", "0002FF0F88E7F3C0", "0103FFFFFFFFFFC0"]),
        "$0800": (0x0800, ["54000000 1B67 680C".replace(" ", ""), "0155345678AB0020", "FEFF0001FFFF0010", "0080F300 00C0 0018".replace(" ", "")])}
LIKE = {"zerobas_MSX1_EU_DISK": 0, "zerobas_MSX1_JP_DISK": 1, "zerobas_MSX2_EU_DISK": 2, "zerobas_MSX2P_JP_DISK": 4, "zerobas_MSXTR_JP_DISK": 5}


def program(name):
    address, rows = ROWS[name]
    return ce.KEPT.split("100 DATA")[0].replace("@CODE@", ce.code(address, ce.BACK)) + "100 DATA " + ",".join(f'"{r}"' for r in rows) + "\n"


def ask(machines):
    got = {m: [] for m in machines}
    for name in ROWS:
        for m, r in basrun.run(program(name), machines, limit=90).items():
            got[m] += [f"{name} {x.strip()}" for x in r.printer if "->" in x] or [f"{name} nothing came back"]
    return got


def what_counts(line, msx1):
    """$1504 whole; of $0800 that it came back with C and DE, and with B and HL from the MSX2 on"""
    if line.startswith("$1504") or "->" not in line:
        return line
    before, back = line.split("->")
    back = back.strip()
    return before + (back[4:6] + back[8:12] if msx1 else back[4:])


def main():
    if sys.argv[1:] == ["--record"]:
        got = ask(ce.REFS)
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/bioscome_probe.py --record\n# registers as F A C B E D L H, before -> after\n")
            for m, lines in got.items():
                f.write(f"== {m}\n" + "".join(x + "\n" for x in lines))
        print(open(OUT).read())
        return 0
    want = [b.split("\n", 1)[1].strip().splitlines() for b in open(OUT).read().split("== ")[1:]]
    ours = sys.argv[2:] or list(LIKE)
    bad = 0
    for m, lines in ask(ours).items():
        msx1 = "MSX1" in m
        for a, b in zip(lines + ["-"] * 8, want[LIKE[m]]):
            if what_counts(a, msx1) != what_counts(b, msx1):
                bad += 1
                print(f"{m}: {a}   the original: {b}")
    print(f"bioscome: {len(ours)} machines, {bad} answers differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
