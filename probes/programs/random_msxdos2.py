#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: command lines of our own go in, the screens and the disk come out (probes/lib/msxrun.py); nothing of a ROM or of a DOS file is read.
"""Random MSX-DOS 2 commands: our MSX-DOS 2 ROM against kernel 2.20's cartridge, screen by screen, and the disk at the end.

    python3 probes/programs/random_msxdos2.py --check                ours against the recorded answers
    python3 probes/programs/random_msxdos2.py --hunt FIRST-LAST      new sessions, 2.20 and ours side by side; shows what differs
    python3 probes/programs/random_msxdos2.py --record FIRST-LAST    run 2.20 and write probes/programs/random_basic/typed/msxdos2.json

With --turbor in front: our turbo R against the FS-A1GT, whose kernel is 2.31 (msxdos2r.json). With --swap in front: one drive as A: and B:, and each question gets the disk it asks for (msxdos2w.json); which were asked for is compared too.

As random_msxdos.py, with directories, attributes, MOVE, CONCAT, paths, volume names and the environment. The two system files are zerobas-dos's, from its
build/ ($ZEROBAS_DOS or ~/projects/zerobas-dos)."""
import json
import os
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "disk")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402
import random_msxdos as base  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

SYSTEM = os.path.join(os.environ.get("ZEROBAS_DOS") or os.path.expanduser("~/projects/zerobas-dos"), "build")
ANSWERS = os.path.join(HERE, "random_basic", "typed", "msxdos2.json")
REFS = ["Philips_NMS_8250+msxdos2"]
OURS = ["Philips_NMS_8250+zerobas-dos2", "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"]
SWAP, TURBOR = "--swap" in sys.argv, "--turbor" in sys.argv
if TURBOR:
    REFS, OURS, ANSWERS = ["Panasonic_FS-A1GT"], ["zerobas_MSXTR_JP_DISK"] * 2, ANSWERS.replace("msxdos2", "msxdos2r")
if SWAP:
    ANSWERS = ANSWERS.replace(".json", "w.json")
SETUP = ["MD SUB", "COPY A.TXT SUB\\S1.TXT", "COPY AA.DAT SUB\\S2.DAT", "MD SUB\\DEEP", "COPY B.TXT SUB\\DEEP\\X.Y"]
NAMES = base.NAMES + ["SUB\\S1.TXT", "SUB\\S2.DAT", "SUB", "NEWD", "SUB\\DEEP\\X.Y"]
ODD = r"""*.*|*.TXT|?.TXT|A*.*|*|A?.*|..|.|\|\SUB|..\A.TXT|SUB\|SUB\..|SUB\*.*|.\B.TXT|NONE\A|VERYLONGNAME.TXT|A B|NUL|SUB\NUL|A:|A:SUB|A:\|"A.TXT"|A.TXT\X|\\A|SUB\..\A.TXT|?UL.TXT""".split("|")
KINDS = [(4, ["DIR", "DIR %s", "DIR %s /W", "DIR %s /H", "DIR /P %s", "DIR %s + %s"]),
         (4, ["COPY %s %s", "COPY %s %s", "COPY %s + %s %s", "COPY %s", "COPY %s %s /T", "COPY /H %s %s", "CONCAT %s %s", "CONCAT %s + %s NEW.TXT"]),
         (3, ["REN %s %s", "RENAME %s %s", "REN %s", "MOVE %s %s", "MOVE %s", "RNDIR %s %s", "MVDIR %s %s"]),
         (2, ["DEL %s", "ERASE %s", "DEL %s /H", "ERA %s"]), (2, ["TYPE %s", "TYPE %s /H", "TYPE /B %s", "TYPE %s + %s"]),
         (5, ["CD %s", "CD", "CD %s", "CHDIR %s", "MD %s", "MKDIR %s", "RD %s", "RMDIR %s", "CD \\", "CD .."]),
         (3, ["ATTRIB +R %s", "ATTRIB -R %s", "ATTRIB +H %s", "ATTRIB -H %s", "ATTRIB +H+R %s", "ATDIR +H %s", "ATDIR -H %s", "ATTRIB %s"]),
         (3, ["E", "E x y", "VERIFY", "VERIFY ON", "SET X=1", "SET X", "SET X=", "ECHO hi", "PATH", "PATH SUB", "XYZ", "VOL", "VOL A:", "VOL A:TEST", "REM x", "C:",
              "BUFFERS", "ASSIGN", "CLS", "X.Y", "SUB\\S1"])]


# session 0: a device's name out of a name with a ? or out of the source's, and file names that are nearly one
DEVICES = ["COPY NUL SUB", "CONCAT SUB\\PRN SUB", "COPY A.TXT+NUL SUB", "COPY NUL SUB\\?.X", "COPY A.TXT SUB\\NUL", "COPY A.TXT NAL.TXT", "REN NAL.TXT ?UL", "REN NAL.TXT ?UL.DAT",
           "REN NAL.TXT NUL", "MD NAX", "RNDIR NAX ?UX", "RNDIR NUX ??L", "REN A.TXT ?UL", "DIR SUB", "DIR"]


def gen(seed, n=14):
    if seed == 0:
        return DEVICES
    r = random.Random(seed * 15485863)
    c, out = r.choice, []
    while len(out) < n:
        line = c(r.choices([k[1] for k in KINDS], [k[0] for k in KINDS])[0])
        line = line % tuple(c(NAMES) if r.random() < .65 else c(ODD) for _ in range(line.count("%s")))
        # REN to . or ..: 2.20 has two errors for it, one or the other from file to file. MD with a wildcard: it takes letters of what was found before
        if re.search(r"^(TYPE|MOVE).*NUL|^(REN|RENAME|RNDIR) \S+ \.\.?$|^(MD|MKDIR).*[*?]", line):
            continue
        out.append(line)
        if re.match(r"(DEL|ERASE|ERA) .*(\*|SUB$|\\$|\.$|A:)", line):
            out.append(c(["Y", "N"]))           # the answer to `Erase all files`; without the question a command of its own
    return out


def gen_b(seed, n=12):
    """gen, with B: before about two names in five"""
    r = random.Random(seed * 86028121)
    words = [line.split(" ") for line in gen(seed, n) if not re.match(r"VOL|ASSIGN|C:|BUFFERS|SET|PATH|CLS", line)]
    return [" ".join([w[0]] + ["B:" + x if re.match(r"[A-Z.*?\\]", x) and ":" not in x and r.random() < .4 else x for x in w[1:]]) for w in words]


def swap(seed, machine):
    a, b = (probe_tmp.tmp(f"msxdos2w-{d}{seed}{machine.replace('+', '-')}") + ".dsk" for d in "ab")
    first = disk()
    for path, image in ((a, first), (b, msxrun.disk({"A.TXT": "file a on b\r\n", "C": "c on b", "Z.TXT": "z\r\n" * 300, "LONG.DAT": "b" * 3000}))):
        with open(path, "wb") as f:
            f.write(image)
    put = "!set ::sw_a {diska {%s}}; set ::sw_b {diska {%s}}; diska {%s}" % (a, b, a)
    before = [""] + SETUP + [put, "!" + random_baddisk.SWAP]
    s = msxrun.session(machine, before + gen_b(seed), limit=900, silent=20, disks={"a": first})
    after = [base.files(open(x, "rb").read()) for x in (a, b)]
    return [[base.clean(x) for x in s.screens[len(before):]],
            [{**after[0][0], **{"B:" + k: v for k, v in after[1][0].items()}}, after[0][1:], after[1][1:], "asked for " + re.sub(r"(.)\1+", r"\1", "".join(s.notes.split()))]]


def disk(files=base.FILES):
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    for f in ("MSXDOS2.SYS", "COMMAND2.COM"):
        fat12_add(img, *f.split("."), open(os.path.join(SYSTEM, f), "rb").read())
    for k, v in files.items():
        name, _, ext = k.partition(".")
        fat12_add(img, name, ext, v)
    if TURBOR:
        img[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"      # without it the turbo R starts in its MSX-DOS 1 mode
    return bytes(img)


def run(job):
    seed, machine = job
    if SWAP:
        return swap(seed, machine)
    s = msxrun.session(machine, [""] + SETUP + gen(seed), disks={"a": disk()}, limit=170, silent=8)
    return [[base.clean(x) for x in s.screens[len(SETUP) + 1:]], base.files(s.disks["a"])]


def answers(seeds, machines):
    with ProcessPoolExecutor(8) as ex:
        got = list(ex.map(run, [(s, m) for s in seeds for m in machines]))
    return {s: {m: got[i * len(machines) + j] for j, m in enumerate(machines)} for i, s in enumerate(seeds)}


def main(argv):
    argv, make = [x for x in argv if x not in ("--swap", "--turbor")], gen_b if SWAP else gen
    if not os.path.exists(os.path.join(SYSTEM, "COMMAND2.COM")):
        print(f"random_msxdos2: no COMMAND2.COM in {SYSTEM}")
        return 2
    if argv[:1] == ["--check"]:
        want = {int(k): v for k, v in json.load(open(ANSWERS)).items()}
        return base.compare(want, answers(list(want), OURS[1:]), make)
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        print(__doc__)
        return 2
    a, b = (int(x) for x in argv[1].split("-"))
    got = answers(list(range(a, b + 1)), REFS + OURS)
    want = {s: {m: got[s][m] for m in REFS} for s in got}
    if argv[0] == "--record":
        json.dump(want, open(ANSWERS, "w"), indent=0)
    return base.compare(want, {s: {m: got[s][m] for m in OURS} for s in got}, make)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
