#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""bootcall_probe -- a boot sector that has BASIC run CALL SYSTEM: BASIC closes its files first, so none may look open at that moment.

    python3 probes/start/bootcall_probe.py --record         the originals, into bootcall_probe.out
    python3 probes/start/bootcall_probe.py --check          ours against that

The disk is the zerobas-dos disk with more code in its boot sector: at the first call (no carry, the BIOS in page 0) it calls BASIC's NEWSTT ($4601) through CALBAS
with the statement in RAM, after $FF in $F346, which allows it, as the system disk of the FS-A1GT does. Said of each machine: what starts,
and whether MSX-DOS shows its title, which it does not when it starts warm.

CLEAN-ROOM: the text on the screen only.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "bootcall_probe.out")
DISK = os.path.join(ROOT, "build", "zerobas-dos-720k.dsk")
REFS = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
CODE, TEXT = 0xC080, 0xC0A0
# JR NC / the loader's first instruction after its RET NC, and on / LD SP,(STKTOP) / $F346 := $FF / EI
# / LD HL,TEXT / LD IX,$4601 / JP $0159
CODE_BYTES = "3005 DDE5 C321C0 ED7B74F6 3EFF 3246F3 FB 21A0C0 DD210146 C35901"
SCRIPT = r"""set throttle off
proc bc_end {} { puts stderr "BC [join [split [get_screen] "\n"] "|"]"; exit }
proc bc_look {} { if {[regexp {Ok|ersion x|date .*:|rror} [get_screen]]} { after time 2 bc_end } else { after time 1 bc_look } }
after time 3 bc_look
after time 40 bc_end
after realtime 80 exit
"""


def disk():
    image = bytearray(open(DISK, "rb").read())
    assert image[0x1E:0x21] == b"\xD0\xDD\xE5" and not any(image[0x60:0x1FE])      # RET NC / PUSH IX
    code = bytes.fromhex(CODE_BYTES)
    image[0x1E:0x21] = bytes([0xC3, CODE & 255, CODE >> 8])
    image[CODE - 0xC000:CODE - 0xC000 + len(code)] = code
    text = b":\xCASYSTEM\0"
    image[TEXT - 0xC000:TEXT - 0xC000 + len(text)] = text
    return bytes(image)


def run(machine):
    r = msxrun.start(machine, SCRIPT, disks={"a": disk()}, timeout=90)
    text = "".join(x[3:] for x in (str(r.messages or "") + str(r.out or "")).splitlines() if x.startswith("BC "))
    if "-v" in sys.argv:
        print(machine, [x.strip() for x in text.split("|") if x.strip()])
    if "COMMAND version" in text:
        return "MSX-DOS, with its title" if "MSX-DOS version" in text else "MSX-DOS, without its title"
    return "BASIC" if "Ok" in text else "neither"


def main():
    record = "--record" in sys.argv
    machines = REFS if record else OURS
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, machines))
    lines = ["%s: after CALL SYSTEM from the boot sector: %s" % x for x in zip(machines, got, strict=True)]
    print("\n".join(lines))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/bootcall_probe.py --record\n" + "\n".join(lines) + "\n")
        return 0
    want = {x.rsplit(": ", 1)[1] for x in open(OUT).read().splitlines() if not x.startswith("#")}
    return 0 if {*got} == want and len(want) == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
