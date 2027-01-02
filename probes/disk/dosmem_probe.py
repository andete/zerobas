#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Memory that something under BASIC has reserved below HIMEM, after `CALL SYSTEM`: MSX-DOS ends below it and leaves it alone.

From MSX-DOS to BASIC, there the case's lines, and `CALL SYSTEM`. probes/disk/dosmem.asm then writes a file with the word at $0006, HIMEM
and how many bytes of the reserved memory changed, and `COPY CON` writes a second file. Then `BASIC` writes a file, and after another
`CALL SYSTEM` the program runs again. `reserve`: a program's memory from an address up,
filled with our own pattern, with the disk system's reserved top (the word at $F349) lowered to it, as MemMan does.

The originals' rule, for everything that reserves memory: $0006 is the page of HIMEM - $901, 0 bytes changed, both files written, and
the same $0006 and 0 bytes the second time. (BASIC's
own layout and a CLEAR alone reserve nothing: $0006 is $D606 then. With `reserve` HIMEM is the address itself, set by CLEAR.) With CTRL
held at power-on only the files and the bytes are compared. HIMEM the second time is $11C below the reserved top.

    python3 probes/disk/dosmem_probe.py [--check] [MACHINE ...]       four originals, or the machines named

CLEAN-ROOM: typed commands, our own COM program and our own bytes in memory; $F349 is only written, never read.
"""
import os
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib"), str(ROOT / "probes/kanji")]
import kanjikeys_probe  # noqa: E402
import msxrun  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

REFS = ["National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WX", "Panasonic_FS-A1WSX"]
CTRL = "\nafter time 0.3 { keymatrixdown 6 2 }\nafter time 9 { keymatrixup 6 2 }\n"
KANJI, MUSIC = "CALLKANJI0", "CALLMUSIC"
CLEAR = "CLEAR200,&HD000"
# name: BASIC's lines (or the first reserved address), for machines with the kanji mode only
CASES = {"nothing": ([], False), "CLEAR": ([CLEAR], False), "reserve DB50": (0xDB50, False), "reserve D950": (0xD950, False),
         "kanji": ([KANJI], True), "kanji, ANK": ([KANJI, "CALLANK"], True), "CLEAR, kanji": ([CLEAR, KANJI], True), "music": ([MUSIC], True),
         "kanji, music": ([KANJI, MUSIC], True), "CTRL, kanji": ([KANJI], True), "CTRL, kanji, music": ([KANJI, MUSIC], True)}


def run(job):
    machine, name, com = job
    todo = CASES[name][0]
    com, wait = bytearray(com), 3
    lines = [(14, ""), (4, ""), (4, "BASIC"), (5, "")]
    if isinstance(todo, int):
        com[3:5] = todo.to_bytes(2, "little")
        lines += [(3, f"CLEAR200,&H{todo:X}"), (2, f"10 FORI=&H{todo:X}TO&HDE66"), (2, "20 L=IAND255:H=(IAND&HFF00)\\256"),
                  (2, "30 POKEI,(LXORH)AND255:NEXT"), (2, "RUN"), (40, f"POKE&HF349,&H{todo & 255:X}:POKE&HF34A,&H{todo >> 8:X}")]
    else:
        lines += [(wait, x) for x in todo]
    lines += [(wait, "CALLSYSTEM"), (6, "W"), (5, "COPY CON K.TXT"), (2, "hello"), (1, "\x1a"), (4, "REN W.TXT V.TXT"), (4, "BASIC"),
              (8, 'OPEN"B.TXT"FOROUTPUTAS1'), (4, '?#1,"hello"'), (2, "CLOSE"), (3, "CALLSYSTEM"), (8, "W"), (6, "")]
    s, t = omsx_repl.key_proc() + (CTRL if name.startswith("CTRL") else ""), 0.0
    for wait, x in lines:
        t += wait
        x += "\r"
        for i in range(0, len(x), 30):
            s += f"\nafter time {t:.1f} {{{kanjikeys_probe.typed(x[i:i + 30]).replace(chr(26), chr(92) + 'x1a')}}}"
            t += 1.2 if i + 30 < len(x) else 0
    s += f"\nafter time {t + 2:.1f} {{puts $::out done; close $::out; exit}}\n"
    d = msxrun.start(machine, s, disks={"a": msxrun.disk({"W.COM": bytes(com)}, base=str(ROOT / "build/zerobas-dos-720k.dsk"))}, timeout=150).disks["a"]
    got = {}
    for e in range(7 * 512, 14 * 512, 32):
        if d[e:e + 11] in (b"W       TXT", b"K       TXT", b"V       TXT", b"B       TXT"):
            at = (10 + 2 * int.from_bytes(d[e + 26:e + 28], "little")) * 512
            got[chr(d[e])] = d[at:at + 14].decode("latin-1")
    return got.get("V", "no file"), got.get("W", "no file"), all(got.get(n, "")[:5] == "hello" for n in "KB")


def right(name, row):
    word, again, kept = row
    if not kept or any(len(w) != 14 or not w.endswith(" 0000") for w in (word, again)) or word[:4] != again[:4]:
        return False
    if name.startswith("CTRL"):
        return True
    top, himem = (int(x, 16) for x in word.split()[:2])
    if name in ("nothing", "CLEAR"):
        return top == 0xD606
    return top == (himem - 0x901 & 0xFF00) + 6 and int(again.split()[1], 16) == himem - 0x11C


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    com = str(probe_tmp.tmp("dosmem.com"))
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "probes/disk/dosmem.asm"), com], check=True, capture_output=True)
    code = pathlib.Path(com).read_bytes()
    kanji = [m for m in args or REFS if "MSX2P" in m or "MSXTR_JP" in m or "Panasonic" in m]
    jobs = [(m, n, code) for n, (_, jp) in CASES.items() for m in args or REFS if m in kanji or not jp]
    bad = 0
    with ThreadPoolExecutor(8) as ex:
        for (m, name, _), row in zip(jobs, ex.map(run, jobs)):
            ok = right(name, row)
            bad += not ok
            print(f"{m}, {name}: $0006, HIMEM, changed {row[0]}, after BASIC {row[1]}, other files {'written' if row[2] else 'missing'}" + ("" if ok else "   WRONG"))
    if "--check" in sys.argv:
        print(f"{len(jobs)} cases, {bad} wrong")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
