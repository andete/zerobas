#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How BASIC tells the disk ROM's GET / PUT handler (H.DGET, $FE80) which of the two it is.

    python3 evidence/dgetverb_probe.py > evidence/dgetverb_probe.out
    python3 evidence/dgetverb_probe.py --check            ours against the recorded answers

Two PUTs and two GETs on a random file. At the hook: register C, and the high byte of the third word on the stack, above the return
address and the text. C differs per generation and is the same for both verbs from the MSX2 on; the word is $80 for PUT and 0 for GET on all.
On the VG-8020 and the Canon V-25 the disk ROM is ours, so their screens show whether it understands another maker's BASIC.
CLEAN-ROOM: registers and the stack (RAM) at a published hook; typed lines go in, the screen is read back.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

EXT = "zerobas-disk"
REFS = (("Philips_VG_8020", EXT, 14), ("Canon_V-25", EXT, 14), ("Philips_NMS_8250", None, 20), ("Sony_HB-F700P", None, 20),
        ("Panasonic_FS-A1WSX", None, 20))
OURS = (("zerobas_MSX1_EU", EXT, 12), ("zerobas_MSX2_EU", EXT, 12), ("zerobas_MSXTR_JP", EXT, 14))
LINES = ("", '10 OPEN"T.DAT"AS#1 LEN=16:FIELD#1,16 AS A$', '20 LSET A$="FIRST":PUT#1,1:LSET A$="SECOND":PUT#1,2',
         '30 LSET A$="":GET#1,1:PRINT"1=";A$:GET#1,2:PRINT"2=";A$:PRINT LOF(1):CLOSE', "RUN")


def one(tmp, row):
    machine, ext, start = row
    base = os.path.join(tmp, machine)
    shutil.copy(os.path.join(ROOT, "disk", "empty720.dsk"), base + ".dsk")
    with open(base + ".tcl", "w") as f:
        f.write('set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off\nset r ""\n'
                'proc hk {} { append ::r [format "C=%02X word=%02X; " [reg C] [peek [expr {[reg SP]+5}]]] }\n')
        for i, line in enumerate(LINES):
            text = line.replace('"', '\\"').replace("$", "\\$")
            f.write(f'after time {start + 6 * i} {{ type "{text}\\r" }}\n')
        f.write(f"after time {start + 20} {{ debug set_bp 0xFE80 {{}} hk }}\n"
                f"after time {start + 36} {{ set f [open {{{base}.out}} w]; puts $f $r[get_screen]; close $f; exit }}\n")
    cmd = [omsx_preflight.find_omsx(), "-machine", machine] + (["-ext", ext] if ext else []) + ["-diska", base + ".dsk", "-script", base + ".tcl"]
    subprocess.run(omsx_preflight.guarded(cmd), capture_output=True, timeout=120)
    with open(base + ".out") as f:
        hook, screen = f.read().rsplit("; ", 1)
    lines = [x.strip() for x in screen.split("\n") if x.strip()]
    return hook + " | " + " / ".join(lines[lines.index("RUN") + 1:lines.index("Ok", lines.index("RUN"))])


def words(answer):
    return [x.split("word=")[1] for x in answer.split(" | ")[0].split("; ")]


def main():
    check = "--check" in sys.argv
    rows = OURS + (() if check else REFS)
    with tempfile.TemporaryDirectory(prefix="dget_") as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = dict(zip((r[0] for r in rows), pool.map(lambda r: one(tmp, r), rows)))
    names = [m for m, _, _ in REFS]
    if check:
        with open(os.path.join(HERE, "dgetverb_probe.out")) as f:
            got.update(line.rstrip("\n").split(None, 1) for line in f if line.startswith(tuple(names)))
    else:
        print("# command: python3 evidence/dgetverb_probe.py")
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
