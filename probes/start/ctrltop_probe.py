#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CTRL held at the start: what is left of it when BASIC and MSX-DOS follow each other, and where a program's memory ends in MSX-DOS.

A disk with zerobas-dos starts. A program of ours prints the word at $0006; then `BASIC`, where HIMEM is shown; then `CALL SYSTEM` and the
program again. `lowered`: BASIC first takes &H200 off the disk system's reserved top (the word at $F349), as MemMan does.

    python3 probes/start/ctrltop_probe.py [MACHINE ...]          five originals, or the machines named
    python3 probes/start/ctrltop_probe.py --check MACHINE ...    ours against the originals' rule

With --check also `top`, that word itself after `BASIC`: with CTRL it goes up as HIMEM does. MemMan, installed after a start with CTRL, sits
right above the new HIMEM on the NMS 8250 and the HB-F700P, 616 bytes higher than without CTRL. On the originals the word is not read here.

CLEAN-ROOM: typed commands, our own COM program, HIMEM and the text screen.
"""
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
# at $0100: ld a,(7) / call hex / ld a,(6) / call hex / ret, then hex: A as two digits by BDOS function 2
COM = bytes.fromhex("3A0700" "CD0D01" "3A0600" "CD0D01" "C9" "F5" "0F0F0F0F" "CD1601" "F1" "E60F" "C690" "27" "CE40" "27" "5F" "0E02" "C30500")
CTRL = "after time 0.3 { keymatrixdown 6 2 }\nafter time 9 { keymatrixup 6 2 }\n"
TOP = {"plain": "DF93", "CTRL": "E593", "CTRL, lowered": "DD93"}
CASES = [("plain", "", []), ("CTRL", CTRL, []), ("CTRL, lowered", CTRL, ["POKE&HF34A,&HDD"])]
WANT = {"plain": "D606 | HIMEM DE7. | D606", "CTRL": "D606 | HIMEM E48. | D606", "CTRL, lowered": "D606 | HIMEM E48. | D406"}


def run(job):
    machine, (name, before, extra) = job
    disk = msxrun.disk({"X.COM": COM}, base=str(ROOT / "build/zerobas-dos-720k.dsk"))
    check = "--check" in sys.argv
    top = ["?HEX$(PEEK(&HF34A)*256+PEEK(&HF349))"] if check else []
    lines = ["", "", "X", "BASIC", "?HEX$(PEEK(&HFC4B)*256+PEEK(&HFC4A))", *extra, *top, "CALL SYSTEM", "", "X"]
    s = msxrun.session(machine, lines, disks={"a": disk}, before=before, silent=12, limit=250)
    text = ["\n".join(r.strip() for r in q) for q in s.screens] + [""] * len(lines)
    word = [(re.findall(r"^([0-9A-F]{4})$", text[n], re.M) or ["?"])[-1] for n in (2, 4, len(lines) - 1)]
    if check:
        text.append((re.findall(r"^([0-9A-F]{4})$", text[5 + len(extra)], re.M) or ["?"])[-1])
    return f"{word[0]} | HIMEM {word[1]} | {word[2]}" + (f" | top {text[-1]}" if check else "")


def main():
    check = "--check" in sys.argv
    names = [a for a in sys.argv[1:] if a != "--check"]
    if check and not (names and all(m.startswith("zerobas_") and "+" not in m for m in names)):
        sys.exit("--check reads the word at $F349: name machines of ours")
    jobs = [(m, c) for m in (names or REFS) for c in CASES]
    bad = 0
    with ThreadPoolExecutor(5) as ex:
        for (machine, case), got in zip(jobs, ex.map(run, jobs)):
            wrong = check and not re.fullmatch((WANT[case[0]] + " | top " + TOP[case[0]]).replace("|", r"\|"), got)
            bad += wrong
            print(f"{machine}, {case[0]}: {got}" + ("   WRONG" if wrong else ""))
    if check:
        print("FAIL" if bad else "ALL PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
