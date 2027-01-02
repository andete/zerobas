#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a BASIC program of our own on our own machines in openMSX, and its disks read back by a FAT12 reader of our own.
"""Two drives with disks of different formats, files open on both at once: is every byte where it belongs?

    python3 probes/disk/twoformats_probe.py [MACHINE...]        (default: the MSX1 and the MSX2)

A program writes to one file on A: and two on B: in turn, copies both ways, deletes one, and changes records in a random-access file on A:
while it reads one on B:. Then both images are checked: the files' contents, both copies of the FAT, no cluster in two files or in none,
nothing written into the free part of the directory. The formats: a pair of 720 KB and 360 KB (one side) each way round, and 720 KB with
the two formats of 8 sectors a track. The last row starts without a disk and reads a sector with DSKI$ before any file statement."""
import os
import struct
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "probes", "lib"))
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
import msxrun  # noqa: E402

# media ID: sectors, sectors per FAT, sectors a track, sides (all: 112 entries, 2 sectors per cluster)
FORMATS = {0xF9: (1440, 3, 9, 2), 0xF8: (720, 2, 9, 1), 0xFB: (1280, 2, 8, 2), 0xFA: (640, 1, 8, 1)}
N = 900
PROGRAM = """5 MAXFILES=3
10 OPEN"A:ONE"FOR OUTPUT AS#1:OPEN"B:TWO"FOR OUTPUT AS#2:OPEN"B:THREE"FOR OUTPUT AS#3
20 FORI=1TO%d:PRINT#1,"A LINE";I:PRINT#2,"B LINE";I*2:PRINT#3,"C";I:NEXT:CLOSE
30 COPY"A:ONE"TO"B:FOUR":COPY"B:TWO"TO"A:FIVE":KILL"B:THREE"
40 PRINT"FREE";DSKF(1);DSKF(2)
50 OPEN"B:TWO"AS#1LEN=32:OPEN"A:FIVE"AS#2LEN=32:FIELD#1,32ASA$:FIELD#2,32ASB$
60 FORI=1TO90STEP7:GET#1,I:GET#2,I:IFA$<>B$THENPRINT"DIFFERENT";I
70 LSETB$=STRING$(32,"X"):PUT#2,I:NEXT:CLOSE:PRINT"DONE"
""" % N


def blank(media):
    total, spf, spt, sides = FORMATS[media]
    b = bytearray(b"\xE5" * (total * 512))
    head = 1 + 2 * spf + 7
    b[:head * 512] = bytes(head * 512)
    b[0:11] = b"\xEB\xFE\x90ZEROBAS "
    struct.pack_into("<HBHBHHBHHH", b, 11, 512, 2, 1, 2, 112, total, media, spf, spt, sides)
    b[30] = 0xC9
    for k in (0, 1):
        b[(1 + k * spf) * 512:(1 + k * spf) * 512 + 3] = bytes([media, 255, 255])
    return b


def read(img, media):
    """({name: contents}, [what is wrong], free clusters)"""
    total, spf, _, _ = FORMATS[media]
    root, data, bad, files, used = 1 + 2 * spf, 1 + 2 * spf + 7, [], {}, set()
    fat = img[512:512 + spf * 512]
    if fat != img[(1 + spf) * 512:(1 + 2 * spf) * 512]:
        bad.append("the FAT's copies differ")

    def link(c):
        v = fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF
    last, end = (total - data) // 2 + 1, False
    for i in range(112):
        e = img[root * 512 + 32 * i:root * 512 + 32 * i + 32]
        end = end or not e[0]
        if end and any(e):
            bad.append("something written behind the directory's end")
            break
        if end or e[0] == 0xE5:
            continue
        c, out = e[26] | e[27] << 8, b""
        while 2 <= c <= last and c not in used:
            used.add(c)
            out += img[(data + (c - 2) * 2) * 512:(data + (c - 1) * 2) * 512]
            c = link(c)
        if c < 0xFF8:
            bad.append("a broken chain in " + e[:8].decode("latin1"))
        files[e[:8].decode("latin1").strip()] = out[:struct.unpack("<I", e[28:32])[0]]
    if {c for c in range(2, last + 1) if link(c)} != used:
        bad.append("clusters taken that no file has")
    return files, bad, last - 1 - len(used)


def lines(word, step):
    return "".join("%s %d \r\n" % (word, i * step) for i in range(1, N + 1)).encode() + b"\x1a"


def emulate(machine, typed, disks):
    """the last screen, or what went wrong, and the disks"""
    got = msxrun.session(machine + ("" if machine.endswith("_DISK") else "+zerobas-disk-2drives"), typed, disks=disks, silent=400, limit=1500, timeout=400)
    return "\n".join(got.screens[-1]) if len(got.screens) == len(typed) else got.messages, got.disks


def two(machine, ma, mb):
    a = blank(ma)
    msxrun.fat12_add(a, "T", "BAS", (PROGRAM.replace("\n", "\r\n") + "\x1a").encode())
    screen, disks = emulate(machine, ['RUN"T.BAS"'], {"a": a, "b": blank(mb)})
    (fa, bada, freea), (fb, badb, freeb) = read(disks["a"], ma), read(disks["b"], mb)
    one, two_ = lines("A LINE", 1), lines("B LINE", 2)
    five = bytearray(two_)
    for i in range(1, 91, 7):
        five[(i - 1) * 32:i * 32] = b"X" * 32
    bad = ["A: " + x for x in bada] + ["B: " + x for x in badb]
    bad += [n for d, n, want in ((fa, "ONE", one), (fa, "FIVE", bytes(five)), (fb, "TWO", two_), (fb, "FOUR", one)) if d.get(n) != want]
    if "THREE" in fb or "DONE" not in screen or "FREE %d  %d" % (freea, freeb) not in screen:
        bad.append("on the screen: " + " / ".join(x.strip() for x in screen.splitlines() if x.strip())[-200:])
    return bad


def late(machine):
    with tempfile.TemporaryDirectory() as t:
        a = blank(0xF9)
        a[20 * 512:20 * 512 + 9] = b"SECTOR 20"
        with open(t + "/a.dsk", "wb") as f:
            f.write(a)
        screen, _ = emulate(machine, ["!diska {%s/a.dsk}" % t, 'A$=DSKI$(1,20)', 'P=PEEK(&HF351)+256*PEEK(&HF352)', 'FORI=PTOP+8:?CHR$(PEEK(I));:NEXT'], {})
    return [] if "SECTOR 20" in screen else ["on the screen: " + " / ".join(x.strip() for x in screen.splitlines() if x.strip())[-200:]]


def main():
    machines = sys.argv[1:] or ["zerobas_MSX1_EU", "zerobas_MSX2_EU"]
    rows = [(m, a, b) for m in machines for a, b in ((0xF9, 0xF8), (0xF8, 0xF9), (0xF9, 0xFB), (0xFA, 0xF9), (0, 0))]
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(lambda r: two(*r) if r[1] else late(r[0]), rows))
    for (m, a, b), bad in zip(rows, got):
        print("%-4s %s %s%s" % ("FAIL" if bad else "ok", m, "A: %02X, B: %02X" % (a, b) if a else "no disk at the start, then DSKI$", "".join("\n       " + x for x in bad)))
    print("ALL PASS" if not any(got) else "%d of %d rows fail" % (sum(map(bool, got)), len(rows)))
    return any(got)


if __name__ == "__main__":
    sys.exit(main())
