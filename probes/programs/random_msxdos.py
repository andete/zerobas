#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: command lines of our own go in, the screens and the disk come out (probes/lib/msxrun.py); nothing of a ROM or of a DOS file is read.
"""Random MSX-DOS commands: the screens and the disk with our disk ROM have to be those of an original machine.

    python3 probes/programs/random_msxdos.py --check                ours against the recorded answers
    python3 probes/programs/random_msxdos.py --hunt FIRST-LAST      new sessions, the originals and ours side by side; shows what differs
    python3 probes/programs/random_msxdos.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/msxdos.json

Each seed is a dozen commands: DIR, COPY, REN, DEL, TYPE, a batch file, VERIFY, with names, wildcards, switches, devices and mistakes. Compared are the
screen after every command (dates and times blanked) and at the end each file's name, size, attribute and bytes, the free clusters and both FATs.
The disk is zerobas-dos's (`make` builds build/zerobas-dos-720k.dsk). Left out: what would wait for keys (CON as a source) and other drives."""
import hashlib
import json
import os
import random
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]
import msxrun  # noqa: E402

DISK = os.path.join(HERE, "..", "..", "build", "zerobas-dos-720k.dsk")
ANSWERS = os.path.join(HERE, "random_basic", "typed", "msxdos.json")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]
FILES = {"A.TXT": b"file a\r\nline 2\r\n\x1a", "B.TXT": b"file b\r\n", "LONG.DAT": b"".join(b"%04d long line of the file\r\n" % i for i in range(70)),
         "C": b"no type", "D.X": b"x\x1ay\r\n", "AB.TXT": b"", "E.BAT": b"REM batch %1 %2\r\nDIR %1*.TXT\r\nTYPE C\r\n", "AA.DAT": b"A" * 1024}
NAMES = ["A.TXT", "B.TXT", "LONG.DAT", "C", "D.X", "AB.TXT", "E.BAT", "NEW.TXT", "F.TXT", "AA.DAT"]
ODD = """*.*|*.TXT|?.TXT|A*.*|*.|*|A?.*|B*.TXT|*.D*|??.TXT|NEW.*|a.txt|.TXT|A.|NONE|A.TXT.X|VERYLONGNAME.TXT|A B|NUL|A:*.TXT|A:|B.*|*.BAK|A:B.TXT|AUX.X|?UL|LST""".split("|")
COPIES = ["COPY %s %s"] * 3 + ["COPY %s+%s", "COPY %s+%s NEW.TXT", "COPY %s", "COPY %s/A %s", "COPY %s/B %s", "COPY %s+%s A.TXT", "COPY %s %s/A", "COPY %s,%s",
                               "copy %s %s/v", "COPY %s+%s/B Q.DAT"]
OTHER = ["E", "E x y", "E.BAT", "VERIFY ON", "VERIFY OFF", "REM hello", "XYZ", "A:", "C:", "MODE 30", "MODE 37", "DIRX", "VERIFY"]
WRONG = [" DIR *.X", ";", "DIR A.TXT B.TXT", "DIR,", "COPY", "REN", "TYPE A.TXT B.TXT", "DEL A.TXT B.TXT", "DIR A.TXT/X", "COPY A.TXT B.TXT C"]


def gen(seed, n=12):
    r = random.Random(seed * 104729)
    c, out = r.choice, []

    def name():
        return c(NAMES) if r.random() < .7 else c(ODD)

    def fill(s):
        return s % tuple(name() for _ in range(s.count("%s")))
    while len(out) < n:
        k = r.randrange(20)
        if k < 4:
            line = "DIR" + c(["", " ", " ", " "]) + (name() if r.random() < .8 else "") + c(["", "", "/W", " /W"])
        elif k < 9:
            line = fill(c(COPIES))
        elif k < 12:
            line = fill(c(["REN %s %s", "REN %s %s", "RENAME %s %s", "REN %s"]))
        elif k < 15:
            line = c(["DEL ", "ERASE ", "DEL ", "DEL"]) + name()
        elif k < 18:
            line = c(["TYPE ", "TYPE ", "type "]) + c(NAMES + ["*.TXT", "NONE", "?.TXT", ""])
        else:
            line = c(OTHER if k == 18 else WRONG)
        if re.search(r"^COPY.*(NUL|AUX|LST|\?UL)", line, re.I) or (line.endswith("A:") and line != "A:" and k > 4):
            continue
        out.append(line)
        if 12 <= k < 15 and ("*" in line or line.endswith("A:")):
            out.append(c(["Y", "N", "Y", "X", ""]))         # the answer to `Are you sure`; without the question a command of its own
    return out


def files(img):
    """the disk: name -> [size, attribute, checksum], a directory's files with its name before them; the free clusters; whether both FATs agree"""
    fat, found = img[512:512 * 4], {}

    def link(q):
        return (fat[q * 3 // 2] | fat[q * 3 // 2 + 1] << 8) >> (4 if q & 1 else 0) & 0xFFF

    def chain(q):
        data, steps = b"", 0
        while 2 <= q < 0xFF0 and steps < 720:
            at = (14 + (q - 2) * 2) * 512
            data, q, steps = data + img[at:at + 1024], link(q), steps + 1
        return data

    def directory(entries, path, depth):
        for i in range(0, len(entries), 32):
            d = entries[i:i + 32]
            if d[0] == 0:
                break
            if d[0] == 0xE5:
                continue
            name, (q, size) = path + d[:11].decode("latin-1"), struct.unpack("<HI", d[26:32])
            data = chain(q)
            found[name] = [size, d[11], "" if d[11] & 0x18 else hashlib.md5(data[:size]).hexdigest()[:8] if len(data) >= size else "broken chain"]
            if d[11] & 0x10 and d[0] != 0x2E and depth < 6:
                directory(data, name + "/", depth + 1)
    directory(img[7 * 512:14 * 512], "", 0)
    return [found, sum(1 for q in range(2, 715) if not link(q)), img[512:512 * 4] == img[512 * 4:512 * 7]]


def clean(screen):
    """a screen as one text, without dates, times and rows of blanks"""
    t = re.sub(r"\d?\d[-/]\d\d[-/]\d\d(\d\d)?|\d?\d:\d\d[ap]?", "#", "\n".join(row.rstrip() for row in screen))
    return re.sub(r" +", " ", t).replace("# #", "#").strip("\n")        # a machine without a clock chip lists no time


def run(job):
    seed, machine = job
    s = msxrun.session(machine, ["", "MODE 37"] + gen(seed), disks={"a": msxrun.disk(dict(FILES), base=DISK)}, limit=110, silent=5)
    return [[clean(x) for x in s.screens[2:]], files(s.disks["a"])]


def answers(seeds, machines):
    jobs = [(s, m) for s in seeds for m in machines]
    with ProcessPoolExecutor(8) as ex:
        got = list(ex.map(run, jobs))
    return {s: {m: got[i * len(machines) + j] for j, m in enumerate(machines)} for i, s in enumerate(seeds)}


def compare(want, got, gen=gen):
    bad = 0
    for seed, ours in got.items():
        refs, lines = list(want[seed].values()), gen(seed)
        short = [m for m, a in list(want[seed].items()) + list(ours.items()) if len(a[0]) != len(lines)]
        if short:
            bad += 1
            print(f"seed {seed}: no full answer on {short}")
            continue
        for m, (screens, disk) in ours.items():
            k = next((k for k in range(len(lines)) if screens[k] not in [r[0][k] for r in refs]), None)
            if k is None and disk in [r[1] for r in refs]:
                continue
            bad += 1
            print(f"seed {seed}, {m}, after {' | '.join(lines[:k + 1] if k is not None else lines)}")
            if k is not None:
                print("    original " + " | ".join(refs[0][0][k].split("\n")[-6:]) + "\n    ours     " + " | ".join(screens[k].split("\n")[-6:]))
            if disk not in [r[1] for r in refs]:
                a, b = refs[0][1], disk
                print("    disk, original and ours:", [(n, a[0].get(n), b[0].get(n)) for n in sorted({*a[0], *b[0]}) if a[0].get(n) != b[0].get(n)][:5], a[1:], b[1:])
    print(f"random_msxdos: {len(got)} sessions, {bad} differ")
    return bad != 0


def main(argv):
    if argv[:1] == ["--check"]:
        want = {int(k): v for k, v in json.load(open(ANSWERS)).items()}
        return compare(want, answers(list(want), OURS))
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        print(__doc__)
        return 2
    a, b = (int(x) for x in argv[1].split("-"))
    seeds = list(range(a, b + 1))
    got = answers(seeds, REFS + OURS)
    if argv[0] == "--record":
        # an original that answers as the one before it is not written again
        want = {s: {m: got[s][m] for i, m in enumerate(REFS) if got[s][m] not in [got[s][x] for x in REFS[:i]]} for s in seeds}
        json.dump(want, open(ANSWERS, "w"), indent=0)
    return compare({s: {m: got[s][m] for m in REFS} for s in seeds}, {s: {m: got[s][m] for m in OURS} for s in seeds})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
