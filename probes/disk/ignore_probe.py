#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Ignore as the answer to a disk error under MSX-DOS: a file with one sector that cannot be read.

    python3 probes/disk/ignore_probe.py --record              the six original machines, to ignore_probe.out
    python3 probes/disk/ignore_probe.py --check MACHINE...    ours against that

CLEAN-ROOM: our own program (ignore_probe.asm) and our own file on the free MSX-DOS disk; documented calls only, and the
documented pointer to the disk-error routine at $F323. Of the buffer only a letter per 128 bytes is printed: f the file's
bytes, . untouched, x a mix.

The program reads a file of ten sectors, the fourth unreadable, with its own error routine that answers Ignore. A row: the
function, the record size, the registers that come back, the file block's record numbers, the buffer, and how often the
routine was asked, with its registers A and C.

Two differences are meant. The originals leave out everything behind the bad sector in one big read, though they count
it as read; ours reads on, so `f` where they have `.` is fine. And they hand the routine the number of sectors left in B; ours
hands it 1. So B, also as RDABS returns it, is left out.

The typed part is ours alone: TYPE and COPY of a text with a bad sector, Ignore once, then the whole text.
"""
import concurrent.futures as cf
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), HERE]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX",
        "Panasonic_FS-A1GT"]
OUT = os.path.join(HERE, "..", "..", "evidence", "ignore_probe.out")
BASE = os.path.join(REPO, "build", "zerobas-dos-720k.dsk")
DAT = bytes(((n >> 8) * 7 + (n & 255) + 1) & 255 for n in range(5120))
TEXT = "".join("LINE %03d ABCDEFGHIJ\r\n" % n for n in range(150)).encode()


def build(sector):
    """X.COM; `sector` = where the file starts, for RDABS."""
    src = open(os.path.join(HERE, "ignore_probe.asm")).read().replace("SECTOR", str(sector))
    t = probe_tmp.tmp("ignore_probe")
    with open(t + ".asm", "w") as f:
        f.write(src)
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", t + ".asm", t + ".com"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(t + ".com", "rb") as f:
        return f.read()


def start(image, name):
    """The first sector of a file on the image."""
    for a in range(7 * 512, 14 * 512, 32):
        if image[a:a + 11] == name:
            return 10 + 2 * int.from_bytes(image[a + 26:a + 28], "little")
    raise SystemExit("ignore_probe: no " + repr(name))


def disks():
    """(the disk for X.COM, the disk for the typed part), each with one bad sector."""
    base = msxrun.disk({"B.DAT": DAT, "X.COM": bytes(len(build(0)))}, base=BASE)
    first = start(base, b"B       DAT")
    im = msxrun.disk({"B.DAT": DAT, "X.COM": build(first)}, base=BASE)
    tx = msxrun.disk({"T.TXT": TEXT}, base=BASE)
    return dskierr_probe.dmk(im, {first + 3}), dskierr_probe.dmk(tx, {start(tx, b"T       TXT") + 2})


def one(job):
    machine, image, lines = job
    p = probe_tmp.tmp("ign" + "".join(c for c in machine if c.isalnum()) + str(len(lines))) + ".dmk"
    with open(p, "wb") as f:
        f.write(image)
    s = msxrun.session(machine, ["", ""] + lines, disks={"a": p}, silent=40 if len(lines) == 1 else 15, limit=400, timeout=250)
    rows = s.printer.decode("latin-1").replace("\r", "").split("\n")
    return [r for r in rows if r.strip()]


def plain(row):
    """The row without B: of a call of the error routine (its second byte) and of RDABS."""
    w = row.split()
    k = next(i for i, x in enumerate(w) if re.fullmatch(r"[f.x]{40}", x))
    asked = sorted({x[0:2] + x[4:6] for x in w[k + 2:]})
    regs = w[1:k]
    if w[0].startswith("2F"):
        regs = [regs[0], regs[1][2:]] + regs[-1:]
    elif w[0].startswith("27"):
        regs = regs[:2] + regs[-1:]
    return " ".join([w[0]] + regs + [w[k], w[k + 1]] + asked)


def same(ref, ours):
    a, b = ref.split(), ours.split()
    return len(a) == len(b) and all(x == y or (len(x) == 40 == len(y) and further(x, y)) for x, y in zip(a, b))


def further(ref, ours):
    """The buffer `ours` holds all that `ref` does, and more of the file or nothing behind it (x = where the file ends)."""
    return bool(re.fullmatch(r"f*x?\.*", ours)) and ours.count("f") >= ref.count("f")


def main():
    if ARGS[:1] == ["--record"]:
        im, _ = disks()
        with cf.ThreadPoolExecutor(3) as ex:
            got = list(ex.map(one, [(m, im, ["X"]) for m in REFS]))
        rows = [[plain(r) for r in g] for g in got]
        if any(r != rows[0] for r in rows) or len(rows[0]) != 11:
            for m, r in zip(REFS, rows):
                print(m, len(r), *r, sep="\n  ")
            raise SystemExit("ignore_probe: the originals differ, or a run was cut short: nothing recorded")
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/ignore_probe.py --record\n# " + ", ".join(REFS) + "\n" + "\n".join(rows[0]) + "\n")
        print("\n".join(rows[0]))
        return 0
    want = [x for x in open(OUT).read().split("\n") if x and x[0] != "#"]
    bad = 0
    im, tx = disks()
    machines = ARGS[1:]
    typed = ["TYPE T.TXT", "~I", "COPY T.TXT N.TXT", "~I", "MODE 40", "TYPE N.TXT"]
    with cf.ThreadPoolExecutor(4) as ex:
        runs = [ex.submit(one, (m, im, ["X"])) for m in machines]
        shown = [ex.submit(screens, m, tx, typed) for m in machines]
        for m, r, s in zip(machines, runs, shown):
            got = [plain(x) for x in r.result()]
            for i, w in enumerate(want):
                g = got[i] if i < len(got) else "(none)"
                if not same(w, g):
                    bad += 1
                    print(f"{m}: WRONG\n  originals {w}\n  ours      {g}")
            for what, text in zip(("TYPE", "COPY's question", "the copy"), s.result()):
                if text:
                    bad += 1
                    print(f"{m}: WRONG {what}: {text}")
    print(f"ignore_probe: {len(machines) * (len(want) + 3)} answers, {bad} wrong")
    return 1 if bad else 0


def screens(machine, image, lines):
    """What is wrong on the screen after each of the typed commands ('' = nothing)."""
    p = probe_tmp.tmp("ignt" + "".join(c for c in machine if c.isalnum())) + ".dmk"
    with open(p, "wb") as f:
        f.write(image)
    s = msxrun.session(machine, ["", ""] + lines, disks={"a": p}, silent=15, limit=500, timeout=250)
    rows = [[r.strip() for r in x if r.strip()] for x in s.screens[2:]]
    if len(rows) < len(lines):
        return ["cut short"] * 3
    end = ["LINE %03d ABCDEFGHIJ" % n for n in range(140, 150)] + ["A>"]
    return ["" if rows[1][-11:] == end else repr(rows[1][-4:]),
            "" if rows[3][-2:] == ["1 file copied", "A>"] else repr(rows[3][-3:]),
            "" if rows[5][-11:] == end else repr(rows[5][-4:])]


if __name__ == "__main__":
    sys.exit(main())
