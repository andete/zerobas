#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Two chips as a program finds them: the clock chip's alarm after the first start and after a later one, and what the sound chip's
registers give back after 255 was written to them (0-6, 8-13).

A new machine's clock chip has never been set. The program shows the alarm (registers 2-8 of block 1), writes another one, starts the
machine again through address 0 and shows it once more. The sound chip is written and read in a routine of our own with interrupts off.

--check also looks at our turbo R ROMs: behind CALL $FD9A in the interrupt routine has to be a CALL to IN A,($99) and one harmless byte,
which a cartridge adapted to the turbo R copies over that CALL (docs/game-internal-addresses.md).

CLEAN-ROOM: BASIC programs of our own; I/O ports; the printer's output.

  python3 evidence/chips_probe.py --record          the originals -> evidence/chips_probe.out
  python3 evidence/chips_probe.py --check
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "chips_probe.out")
ALARM = """10 GOSUB 100:LPRINT L$:IF V=5 THEN LPRINT "kept":END
20 IF VPEEK(&H3FFF)=77 THEN LPRINT "cleared at each start":END
30 VPOKE &H3FFF,77:OUT &HB4,13:OUT &HB5,9:FOR R=2 TO 8:OUT &HB4,R:OUT &HB5,5 AND (3-(R>2)*4):NEXT:OUT &HB4,13:OUT &HB5,8
40 GOSUB 100:LPRINT L$:DEFUSR=0:A=USR(0)
100 OUT &HB4,13:OUT &HB5,9:L$="alarm":FOR R=2 TO 8:OUT &HB4,R:V=INP(&HB5) AND 15:L$=L$+STR$(V):IF R=4 THEN W=V
110 NEXT:OUT &HB4,13:OUT &HB5,8:V=W:RETURN
"""
SOUND = """10 DEFUSR=&HE000:FOR I=0 TO 18:READ A$:POKE &HE000+I,VAL("&H"+A$):NEXT
20 DATA F3,3E,0,D3,A0,3E,FF,D3,A1,DB,A2,32,20,E0,AF,D3,A1,FB,C9
30 L$="sound":FOR I=0 TO 13:IF I<>7 THEN POKE &HE002,I:A=USR(0):L$=L$+STR$(PEEK(&HE020))
40 NEXT:BEEP:LPRINT L$
"""
SETS = [("clock", ALARM, ["Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"],
         ["zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]),
        ("sound MSX2+", SOUND, ["Panasonic_FS-A1WSX"], ["zerobas_MSX2P_JP_DISK"]),
        ("sound turbo R", SOUND, ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"], ["zerobas_MSXTR_JP_DISK"])]


def answers(program, machines):
    return {m: [x.strip() for x in a.printer] or ["nothing printed"] for m, a in basrun.run(program, machines, {}, 60).items()}


def interrupt_call(rom):
    """The three bytes such a cartridge takes, or None when it finds no place for them."""
    at = rom[0x39] + 256 * rom[0x3A]
    i = rom.find(b"\xCD\x9A\xFD\xCD", at, at + 256)
    to = rom[i + 4] + 256 * rom[i + 5] if i >= 0 else 0
    return rom[to:to + 3].hex() if i >= 0 else None


def main():
    if sys.argv[1:] == ["--record"]:
        text = "# command: python3 evidence/chips_probe.py --record\n"
        for name, program, refs, _ in SETS:
            got = answers(program, refs)
            if len({tuple(x) for x in got.values()}) != 1 or "nothing printed" in got[refs[0]]:
                sys.exit(f"{name}: the originals differ, or one printed nothing: {got}")
            text += f"## {name}: {' '.join(refs)}\n" + "\n".join(got[refs[0]]) + "\n"
        open(OUT, "w").write(text)
        print(text, end="")
        return 0
    if sys.argv[1:] != ["--check"]:
        sys.exit(__doc__)
    want = {b.split(":")[0]: b.splitlines()[1:] for b in open(OUT).read().split("## ")[1:]}
    bad = n = 0
    for name, program, _, ours in SETS:
        for m, got in answers(program, ours).items():
            n += 1
            if got != want[name]:
                bad += 1
                print(f"{name} {m}:\n  original {want[name]}\n  ours     {got}")
    for f in sorted(glob.glob(os.path.join(HERE, "..", "build", "msxtr", "main_??*.rom"))):
        n += 1
        got = interrupt_call(open(f, "rb").read())
        if got != "db99b7":
            bad += 1
            print(f"{os.path.basename(f)}: the interrupt routine's second CALL gives {got}, not db99b7")
    print(f"{n - bad} of {n} as the originals")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
