#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: command lines of our own go in, the screens and the disk come out (probes/lib/msxrun.py); nothing of a ROM or of a DOS file is read.
"""Random MSX-DOS commands on a disk that fails: the questions and what follows have to be as on an original machine.

    python3 probes/programs/random_baddos.py --check                ours against the recorded answers
    python3 probes/programs/random_baddos.py --hunt FIRST-LAST      new sessions, the originals and ours side by side; shows what differs
    python3 probes/programs/random_baddos.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/baddos.json

    --dos2 in front: the same with MSX-DOS 2, against kernel 2.20 (typed/baddos2.json)
    --turbor in front: the same on a turbo R, whose own kernel is 2.31 (typed/baddos2r.json); one drive only
    --two in front: two drives, one of them with the disk that fails; also with --dos2 (typed/baddosb.json, baddos2b.json)

Each seed is eight commands on a disk that is write-protected or full, or has an unreadable sector: in a file, the directory, the FAT or a free
cluster; from seed 10001 on it can't be written either. `Abort, Retry, Ignore?` gets A or R. I is left out: there ours differs on purpose (docs/known-differences.md). Compared are the screens
and, without an unreadable sector, the disk."""
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "..", "evidence")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402
import random_msxdos as base  # noqa: E402
import random_msxdos2  # noqa: E402
import random_msxdosb  # noqa: E402

TURBOR = random_msxdos2.TURBOR
DOS2 = "--dos2" in sys.argv or TURBOR
TWO = "--two" in sys.argv
base.ANSWERS = os.path.join(HERE, "random_basic", "typed", "baddos" + "2" * DOS2 + "r" * TURBOR + "b" * TWO + ".json")
if TWO:
    base.REFS, base.OURS = (["Philips_NMS_8255+msxdos2"], ["zerobas_MSX2_EU+zerobas-dos2+zerobas-disk-2drives"]) if DOS2 else (random_msxdosb.REFS, random_msxdosb.OURS)
elif DOS2:
    base.REFS, base.OURS = random_msxdos2.REFS, random_msxdos2.OURS[1:]
FILES = {**base.FILES, "BIG.TXT": b"".join(b"%04d a line of the big file\r\n" % i for i in range(160))}
NAMES = ["A.TXT", "LONG.DAT", "BIG.TXT", "AA.DAT", "BIG.TXT", "LONG.DAT", "C"]
# the next letter of ab_a for each question that has stood on the screen for a second; A when none is left
ANSWER = """!proc ab_l {} { set s [get_screen]; if {$s ne $::ab_s} { set ::ab_s $s; set ::ab_t [machine_info time]; set ::ab_d 0 } elseif {!$::ab_d
 && [machine_info time] - $::ab_t > 1 && [regexp {(Abort, Retry, Ignore\\?|Abort.*Retry.*\\(A/R(/I)?\\)\\?) *[^!-~]*$} $s]} { set ::ab_d 1; set k [string index $::ab_a 0];
 set ::ab_a [string range $::ab_a 1 end]; __key [expr {$k eq "" ? "A" : $k}] }; after time 0.1 ab_l };
 set ::ab_s ""; set ::ab_d 0; set ::ab_t 0; set ::ab_a "%s"; ab_l""".replace("\n", "")


def gen(seed, n=8):
    if TWO:
        return random_msxdosb.both(seed + 5000, n)
    r = random.Random(seed * 15485863)
    c, out = r.choice, []
    while len(out) < n:
        new = c(("NEW.TXT", "Q.DAT", "A.TXT", "BIG.TXT"))
        out.append(c(["DIR", "DIR *.TXT", "TYPE " + c(NAMES), "TYPE " + c(NAMES), "COPY %s %s" % (c(NAMES), new), "COPY %s %s" % (c(NAMES), new), "COPY %s %s/V" % (c(NAMES), new),
                      "COPY %s+%s %s" % (c(NAMES), c(NAMES), new), "COPY *.TXT *.BAK", "REN %s %s" % (c(NAMES), new), "DEL " + c(NAMES), "DEL *.TXT", "E", "VERIFY ON", "DIR/W"]
                     + ["MD SUB", "COPY %s SUB" % c(NAMES), "ATTRIB +R %s" % c(NAMES), "MOVE %s SUB" % c(NAMES), "CONCAT %s + %s %s" % (c(NAMES), c(NAMES), new), "VOL"] * DOS2))
    return out


def disk(seed):
    """What is wrong, the answers to the questions, and the disk's image with the unreadable sector (None: there is none)."""
    r = random.Random(seed * 32452843)
    kind = r.choice(("prot", "bad", "bad", "bad", "bad", "full", "full"))
    letters = "".join(r.choice("AAAR") for _ in range(12))

    def image(files):
        return random_msxdos2.disk(files) if DOS2 else msxrun.disk(files, base=base.DISK)
    plain = image(dict(FILES))
    free = base.files(plain)[1]
    if kind == "full":
        return kind, letters, image({**FILES, "FILL": b"F" * (1024 * (free - r.randrange(6)))}), None
    if kind == "prot":
        return kind, letters, plain, None
    fat = plain[512:512 * 4]
    what = r.choice(("data", "data", "data", "dir", "fat", "free"))
    if what == "data":
        name = r.choice(NAMES)
        entry = next(plain[i:i + 32] for i in range(7 * 512, 14 * 512, 32) if plain[i:i + 11] == b"%-8s%-3s" % tuple(x.encode() for x in (name + ".").split(".")[:2]))
        bad = 14 + (entry[26] + 256 * entry[27] - 2) * 2 + r.randrange(max(1, (len(FILES[name]) + 511) // 512))
    elif what == "free":
        used = max(q for q in range(2, 715) if (fat[q * 3 // 2] | fat[q * 3 // 2 + 1] << 8) >> (4 if q & 1 else 0) & 0xFFF)
        bad = 14 + (used - 1) * 2 + r.randrange(8)
    else:
        bad = r.choice((7, 8)) if what == "dir" else r.choice((1, 2, 4))
    return f"{what} {bad}", letters, plain, bad


def run(job):
    seed, machine = job
    kind, letters, image, bad = disk(seed)
    path = probe_tmp.tmp(f"baddos{seed}{machine.replace('+', '-')}") + (".dsk" if bad is None else ".dmk")
    with open(path, "wb") as f:
        f.write(image if bad is None else random_baddisk.unwritable(image, bad) if seed > random_baddisk.DEAD else dskierr_probe.dmk(image, {bad}))
    if kind == "prot":
        os.chmod(path, 0o444)
    lines = ["", "VERIFY OFF" if DOS2 else "MODE 37", random_msxdosb.CALM, ANSWER % letters]
    if not TWO:
        s = msxrun.session(machine, lines + ["!diska {%s}" % path] + gen(seed), limit=600, silent=40, disks={"a": image})
        return [[base.clean(x) for x in s.screens[5:]], base.files(open(path, "rb").read()) if bad is None else 0]
    drive = "ab"[seed % 2]
    good = random_msxdos2.disk(dict(random_msxdosb.FILES_B)) if DOS2 else msxrun.disk(dict(random_msxdosb.FILES_B), base=base.DISK)
    s = msxrun.session(machine, lines + ["!disk%s {%s}" % (drive, path)] + gen(seed), limit=2400, silent=600, disks={"a": image if drive == "a" else good, "b": good})
    b = base.files(s.disks["b" if drive == "a" else "a"])
    f = base.files(open(path, "rb").read()) if bad is None else [{}]
    return [[base.clean(x) for x in s.screens[5:]], [{**f[0], **{"good:" + k: v for k, v in b[0].items()}}, *f[1:], *b[1:]]]


def answers(seeds, machines):
    with ProcessPoolExecutor(8) as ex:
        got = list(ex.map(run, [(s, m) for s in seeds for m in machines]))
    return {s: {m: got[i * len(machines) + j] for j, m in enumerate(machines)} for i, s in enumerate(seeds)}


if __name__ == "__main__":
    base.answers, base.gen = answers, gen
    base.compare.__defaults__ = (gen,)
    sys.exit(base.main([a for a in sys.argv[1:] if a not in ("--dos2", "--two", "--turbor")]))
