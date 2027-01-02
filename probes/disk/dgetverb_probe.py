#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How BASIC tells the disk ROM's GET / PUT handler (H.DGET, $FE80) which of the two it is.

    python3 probes/disk/dgetverb_probe.py > evidence/dgetverb_probe.out
    python3 probes/disk/dgetverb_probe.py --check            ours against the recorded answers

Two PUTs and two GETs on a random file. At the hook: register C, and the high byte of the third word on the stack, above the return
address and the text. C differs per generation and is the same for both verbs from the MSX2 on; the word is $80 for PUT and 0 for GET on all.
On the VG-8020 and the Canon V-25 the disk ROM is ours, so their screens show whether it understands another maker's BASIC.
CLEAN-ROOM: registers and the stack (RAM) at a published hook; typed lines go in, the screen is read back.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import msxrun  # noqa: E402

EXT = "zerobas-disk"
REFS = (("Philips_VG_8020", EXT), ("Canon_V-25", EXT), ("Philips_NMS_8250",), ("Sony_HB-F700P",), ("Panasonic_FS-A1WSX",))
OURS = (("zerobas_MSX1_EU", EXT), ("zerobas_MSX2_EU", EXT), ("zerobas_MSXTR_JP", EXT))
LINES = ('10 OPEN"T.DAT"AS#1 LEN=16:FIELD#1,16 AS A$', '20 LSET A$="FIRST":PUT#1,1:LSET A$="SECOND":PUT#1,2',
         '30 LSET A$="":GET#1,1:PRINT"1=";A$:GET#1,2:PRINT"2=";A$:PRINT LOF(1):CLOSE', "!debug set_bp 0xFE80 {} hk", "RUN", "!puts stderr hook:$r")
HOOK = '''set r ""
proc hk {} { append ::r [format "C=%02X word=%02X; " [reg C] [peek [expr {[reg SP]+5}]]] }
'''


def one(machine):
    got = msxrun.session(machine, LINES, before=HOOK, disks={"a": msxrun.disk({})})
    if len(got.screens) < len(LINES):
        return "no answer: " + got.messages
    hook = got.messages.split("hook:")[1].split("\n")[0].rstrip("; ")
    screen = "\n".join(got.screens[-1])
    lines = [x.strip() for x in screen.split("\n") if x.strip()]
    return hook + " | " + " / ".join(lines[lines.index("RUN") + 1:lines.index("Ok", lines.index("RUN"))])


def words(answer):
    return [x.split("word=")[1] for x in answer.split(" | ")[0].split("; ")]


def main():
    check = "--check" in sys.argv
    rows = OURS + (() if check else REFS)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = dict(zip((r[0] for r in rows), pool.map(one, rows)))
    names = [r[0] for r in REFS]
    if check:
        with open(os.path.join(HERE, "..", "..", "evidence", "dgetverb_probe.out")) as f:
            got.update(line.rstrip("\n").split(None, 1) for line in f if line.startswith(tuple(names)))
    else:
        print("# command: python3 probes/disk/dgetverb_probe.py")
        for m in names:
            print(f"{m:20} {got[m]}")
    want, bad = got[names[0]], 0
    for m in [r[0] for r in OURS] + ([] if check else ["Canon_V-25"]):         # its BASIC with our disk ROM
        same = words(got[m]) == words(want) and got[m].split(" | ")[1] == want.split(" | ")[1]
        bad += not same
        print(f"{m:20} {got[m]}; {'the same words and screen as' if same else 'UNLIKE'} {names[0]}")
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
