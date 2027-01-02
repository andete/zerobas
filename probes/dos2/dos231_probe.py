#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What MSX-DOS 2.31 of the FS-A1GT does in another way than 2.20, and our turbo R with it: sectors by number, formats, the RAM disk, picture files.

    python3 probes/dos2/dos231_probe.py --record      the FS-A1GT's answers, to evidence/dos231_probe.out
    python3 probes/dos2/dos231_probe.py --check       our turbo R (the ROM dos2_msxtr.rom) against them
    python3 probes/dos2/dos231_probe.py --show NAME   a machine's answers, -ext after a +

CLEAN-ROOM: calls of the published entry $F37D by a program of ours, and BASIC statements. Shown are registers, the error routine's arguments, the
parameters of our own disks, and of a sector the number that we wrote in it.
"""
import concurrent.futures
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "dos2"), os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402
import dos2calls as d2  # noqa: E402
import dos2ram  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(HERE, "..", "..", "evidence", "dos231_probe.out")
REF, OURS = "Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"
EMPTY = open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read()
BLOCK = dos2ram.F(0)


def marked(media, boot=None):
    """a disk with its number in each sector; media: 0F9h 720 KB, 0F8h 360 KB, 0FAh 320 KB, 0: no layout at all. boot: another media byte there"""
    total, fat, track, heads = {0xF9: (1440, 3, 9, 2), 0xF8: (720, 2, 9, 1), 0xFA: (640, 1, 8, 1), 0: (1440, 3, 9, 2)}[media]
    b = bytearray(b"".join(b"SEC %04d" % i + bytes(504) for i in range(total)))
    if not media:
        b[512:515] = b"\x11\x22\x33"
        return bytes(b)
    b[:512] = EMPTY[:512]
    b[0x13:0x1C] = total.to_bytes(2, "little") + bytes([media if boot is None else boot, fat, 0, track, 0, heads, 0])
    for k in (1, 1 + fat):
        b[512 * k:512 * (k + fat)] = bytes([media, 255, 255]) + bytes(512 * fat - 3)
    b[512 * (1 + 2 * fat):512 * (8 + 2 * fat)] = bytes(3584)
    return bytes(b)


def media(boot, fat):
    b = bytearray(EMPTY)
    b[0x15] = boot
    b[0x200] = b[0x800] = fat
    return bytes(b)


def rows():
    """name -> (the disk that is put in after the start, the calls); None: the drive is empty then"""
    dta, wait, look = ("SETDTA", 0x1A, dict(DE=0x9400)), ("a pause", 0x19, {}), ("a search", 0x40, dict(DE=d2.S("*.*"), IX=d2.F1))
    sector = lambda n: (f"sector {n}", 0x2F, dict(DE=n, HL=0x0100, fcb=BLOCK, data=1))
    write, dparm = ("write sector 700", 0x30, dict(DE=700, HL=0x0100)), ("DPARM", 0x31, dict(DE=d2.BUF, HL=1, show=d2.BUF))
    boot = lambda t, a: (t, 0x67, dict(A=a, B=8, HL=0x8000, DE=0x4000))
    out = {"no disk, a sector first": (None, [dta, wait, sector(1), sector(5), look, sector(1), write]),
           "no disk, a search first": (None, [dta, wait, look, sector(1), write, dparm, sector(3)])}
    for m in (0xF9, 0xF8, 0xFA, 0):
        out[f"sectors, media {m:02X}, never seen"] = (marked(m), [dta, wait, sector(15), sector(300), sector(700)])
    out["sectors, media F8, after a search"] = (marked(0xF8), [dta, wait, look, sector(15), sector(300), sector(700)])
    for b, f in ((0xF7, 0xF8), (0xF0, 0xF0), (0, 0), (0xF0, 0xF9)):
        out[f"DPARM, media {b:02X} in the boot sector, {f:02X} in the FAT"] = (media(b, f), [wait, dparm, dparm, look])
    look8 = ("a search", 0x40, dict(DE=d2.S("H:*.*"), IX=d2.F1))
    dparm8 = ("DPARM", 0x31, dict(DE=d2.BUF, HL=8, show=d2.BUF))
    out["67h on the RAM disk"] = (EMPTY, [("RAMDISK", 0x68, dict(B=4)), dparm8, boot("a new boot sector FE", 0xFE), boot("80", 0x80), dparm8, boot("FF", 0xFF),
                                          dparm8, look8, boot("format 1", 1), boot("7F", 0x7F), boot("the choice", 0)])
    return out


def calls(machine, name):
    disk, blocks = rows()[name]
    change = "diska eject"
    if disk is not None:
        path = os.path.join(tempfile.mkdtemp(prefix="dos231_"), "d.dsk")
        open(path, "wb").write(disk)
        change = "diska {%s}" % path
    out = []
    for x in d2.run(machine, rom=True, blocks=blocks, extra="after time 16.5 {%s}\n" % change):
        x = x.split("  | ")[0].strip()
        if x.startswith("data"):
            n = re.search(r"SEC (\d+)", x) or re.search(r"53 45 43 20((?: 3\d)+)", x)
            out[-1] += " = number " + (n[1] if n[1].isdigit() else bytes.fromhex(n[1]).decode()) if n else " = no number"
        elif not x.startswith(("block", "disk:", "DISK FAULT")):
            x = re.sub(r" SP=\w+", "", x)
            x = re.sub(r"^(buffer = (?:\w\w ){20})(?!ff ff ff ff|01 02 03 04)(?:[0-7]\w ){4}", r"\1a new id ", x)
            out.append(re.sub(r" HL=\w+", "", x) if x.startswith("67") else x)
    return out


# E = the error; the size of the RAM disk is what a turbo R of 512 KB has left
BASIC = {"CALL RAMDISK": """10 FOR I=1 TO 11:READ N:CALL RAMDISK(0):A=-1:CALL RAMDISK(N,A):LPRINT N;"KB gives";A:NEXT
20 CALL RAMDISK(0)
30 DATA 1,8,15,16,17,33,47,48,4070,4096,32767
""", "COPY of an array to a file": """10 ON ERROR GOTO 90
20 DIM A%(50):A%(0)=16:A%(1)=2:CALL MKDIR("DIR"):OPEN "OPEN" FOR OUTPUT AS #1
30 FOR I=1 TO 11:READ N$:E=0:COPY A% TO N$:LPRINT N$;" error";E:NEXT:END
40 DATA NEW.PIC,DIR,DIR\\IN.PIC,NO\\X.PIC,DIR\\NO\\X,A*.PIC,A?.PIC,A+B.PIC,DIR\\,OPEN,"C:X.PIC"
90 E=ERR:RESUME NEXT
""", "COPY of a file to an array": """10 ON ERROR GOTO 90
20 DIM A%(50):A%(0)=16:A%(1)=2:CALL MKDIR("DIR"):COPY A% TO "DIR\\IN.PIC"
30 FOR I=1 TO 6:READ N$:E=0:COPY N$ TO A%:LPRINT N$;" error";E:NEXT:END
40 DATA DIR\\IN.PIC,NO.PIC,NO\\X.PIC,DIR\\X,DIR\\,"C:X.PIC"
90 E=ERR:RESUME NEXT
"""}


def job(k):
    machine, name = k
    if name in BASIC:
        a = basrun.run(BASIC[name], [machine], limit=60, volume=True)[machine]
        return [x.strip() for x in a.printer] + ([f"stopped: {a.error}"] if a.error else [])
    return calls(["-machine"] + machine.replace("+", " -ext ").split(), name)


def answers(machine):
    names = [*rows(), *BASIC]
    out = []
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for n, v in zip(names, ex.map(job, [(machine, n) for n in names])):
            if len(v) < 3 or any("NOT FINISHED" in x or "stopped" in x for x in v):
                sys.exit(f"dos231_probe: {machine}, {n}: no complete answer: {v}")
            out += [f"== {n}"] + v
    return out


def main():
    if "--show" in sys.argv:
        print("\n".join(answers(sys.argv[-1])))
        return 0
    if "--record" in sys.argv:
        v = answers(REF)
        open(OUT, "w").write(f"# command: python3 probes/dos2/dos231_probe.py --record; -machine {REF}\n" + "\n".join(v) + "\n")
        print(f"{len(v)} lines written")
        return 0
    want, now = open(OUT).read().splitlines()[1:], answers(OURS)
    bad = [f"  {w}\n    now: {n}" for w, n in zip(want, now) if w != n]
    print("\n".join(bad + [f"dos231-probe: {len(want) - len(bad)} of {len(want)} answers as the FS-A1GT's"]))
    return 1 if bad or len(want) != len(now) else 0


if __name__ == "__main__":
    sys.exit(main())
