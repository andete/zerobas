#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2motor.py -- $401F and $4029, called in the slot at $F348 with an MSX-DOS 2 kernel in charge: which slots' $401F is entered, the registers that
come back, and whether the drive's light goes out within a second and a half.

    python3 probes/dos2/dos2motor.py --rom build/dos2.rom          our kernel against the recorded answers of 2.20
    python3 probes/dos2/dos2motor.py --record                      kernel 2.20 and the turbo Rs, to evidence/dos2k_motor_220.out
It uses evidence/mtoff4029_probe.py, with a disk that has VOL_ID: without it a turbo R starts in its DOS 1 mode.
CLEAN-ROOM: as that probe; no ROM byte is read.
"""
import concurrent.futures
import os
import re
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "evidence"), os.path.join(ROOT, "probes", "lib")]
import probe_tmp  # noqa: E402,F401
import mtoff4029_probe as M  # noqa: E402
import omsx_preflight  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "dos2k_motor_220.out")
NMS = "Philips_NMS_8250"


def answers(machine, rom=None):
    def guarded(cmd):                                       # one drive, and our ROM in the place of an extension
        cmd = list(cmd)
        if "-diskb" in cmd:
            i = cmd.index("-diskb")
            del cmd[i:i + 2]
        if rom:
            i = cmd.index("-ext")
            cmd[i:i + 2] = ["-cart", os.path.abspath(rom), "-romtype", "MSXDOS2"]
        return omsx_preflight.guarded(cmd)
    M.omsx_preflight = types.SimpleNamespace(guarded=guarded, find_omsx=omsx_preflight.find_omsx)
    with tempfile.TemporaryDirectory(prefix="dos2motor_") as td, concurrent.futures.ThreadPoolExecutor(3) as ex:
        img = bytearray(open(os.path.join(ROOT, "disk", "test720.dsk"), "rb").read())
        img[0x20:0x26] = b"VOL_ID"
        dsk = os.path.join(td, "v.dsk")
        open(dsk, "wb").write(img)
        got = list(ex.map(lambda ix: M.one(td, machine, ix, dsk), (0, 0x401F, 0x4029)))
    return dict(zip(("no call", "$401F", "$4029"), got))


def short(what, x):
    """what must agree: the light, the slots, and A and HL; the rest is left over from the calls between slots"""
    m = re.search(r"out after ([\d.]+) s(?:;  AF=(..)..\s.*HL=(\w+) in (\S+);)?", x)
    if not m:
        return f"{what}: {x}"
    return f"{what}: the light goes out " + ("at once" if float(m[1]) < 1.5 else "later") + (f", A={m[2]} HL={m[3]}, in slot {m[4]}" if m[2] else "")


def main():
    a = sys.argv[1:]
    if a[:1] == ["--record"]:
        lines = ["# command: python3 probes/dos2/dos2motor.py --record; in: A=12 HL=BCDE", f"== kernel 2.20, {NMS}"]
        lines += [short(*x) for x in answers(NMS + "+msxdos2").items()]
        for m in ("Panasonic_FS-A1ST", "Panasonic_FS-A1GT"):        # their emulated light does not follow the motor
            lines += [f"== {m}"] + [short(*x) for x in answers(m).items()]
        open(OUT, "w").write("\n".join(lines) + "\n")
        print("\n".join(lines))
        return 0
    want = open(OUT).read().split("== ")[1].splitlines()[1:]
    got = [short(*x) for x in answers(NMS + "+ours", a[1]).items()]
    bad = [f"  2.20: {x}\n  ours: {y}" for x, y in zip(want, got) if x != y]
    print("\n".join(bad) or "dos2motor: the same as kernel 2.20")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
