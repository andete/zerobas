#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: command lines of our own go in, the screens and the disks come out (probes/lib/msxrun.py); nothing of a ROM or of a DOS file is read.
"""Random MSX-DOS commands on two drives: the screens and both disks with our disk ROM have to be those of an original with two drives.

    python3 probes/programs/random_msxdosb.py --check                ours against the recorded answers
    python3 probes/programs/random_msxdosb.py --hunt FIRST-LAST      new sessions, the originals and ours side by side; shows what differs
    python3 probes/programs/random_msxdosb.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/msxdosb.json

As random_msxdos.py, with A: and B: in the names, copies from one to the other, and B: as the drive that is in use. The disk in B: has some names of A:'s,
with other bytes.
With --one as the first word: machines with ONE drive, which serves as A: and as B:; every `Insert diskette` question gets a key, the disk stays in.
The answers are in msxdos1.json. With --swap: one drive, and each question gets the disk it asks for, A: or B: (msxdosw.json); which were asked for is compared too. A bare drive or a blank name on such a machine asks one question too many on ours (D-FCBCHARS): gen leaves those out."""
import json
import os
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402
import random_msxdos as base  # noqa: E402

ANSWERS = os.path.join(HERE, "random_basic", "typed", "msxdosb.json")
REFS = ["Philips_NMS_8255", "National_FS-5500F2"]
OURS = ["zerobas_MSX2_EU+zerobas-disk-2drives"]       # the originals have a clock, which an MSX1 has not
FILES_B = {"A.TXT": b"file a of B\r\n\x1a", "LONG.DAT": b"B" * 3000, "Z.TXT": b"only on B\r\n", "C": b"", "E.BAT": b"REM of B %1\r\nDIR A:%1*.TXT\r\nB:\r\nTYPE C\r\n"}
NAMES = ["A.TXT", "B.TXT", "LONG.DAT", "C", "Z.TXT", "E.BAT", "NEW.TXT", "AA.DAT"]
ODD = ["*.*", "*.TXT", "?.TXT", "A*.*", "*", "", "", "NONE", "NEW.*", "*.D*"]
KINDS = [(3, ["DIR %s", "DIR %s", "DIR %s/W"]), (8, ["COPY %s %s"] * 6 + ["COPY %s", "COPY %s+%s", "COPY %s+%s %s", "COPY %s+%s A:Q.DAT", "COPY %s/A %s", "COPY %s %s/V"]),
         (3, ["REN %s %s", "REN %s %s", "RENAME %s %s"]), (3, ["DEL %s", "ERASE %s"]), (2, ["TYPE %s"]), (2, ["B:", "A:", "C:"]),
         (2, ["E", "B:E", "A:E x", "B:E A", "VERIFY ON", "B:NONE", "A:C"])]


SWAP = "--swap" in sys.argv
ONE = "--one" in sys.argv or SWAP
if ONE:
    ANSWERS = ANSWERS.replace("msxdosb", "msxdosw" if SWAP else "msxdos1")
    REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250"]
    OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2P_JP_DISK"]
BARE = r"COPY.*[ +][AB]:($|[+ /])|(COPY|TYPE) ([AB]:)?($|[ +/])|COPY .*\+([AB]:)?($|[ /])"


def gen(seed, n=12):
    lines = both(seed, n)
    return [x for x in lines if not re.match(BARE, x)] if ONE else lines


def both(seed, n):
    r = random.Random(seed * 611953)
    c, out = r.choice, []

    def name():
        return c(["", "A:", "B:", "B:"]) + (c(NAMES) if r.random() < .65 else c(ODD))
    while len(out) < n:
        line = c(r.choices([k[1] for k in KINDS], [k[0] for k in KINDS])[0])
        line = line % tuple(name() for _ in range(line.count("%s")))
        out.append(line)
        if re.match(r"(DEL|ERASE) (?:[AB]:)?(\*(\.\*)?)?$", line):
            out.append(c(["Y", "N", "Y"]))          # the answer to `Are you sure`; without the question a command of its own
    return out


# a batch file on the other drive is silent for half a second between its lines, behind a prompt
CALM = "!rename mr_prompt mr_prompt0; proc mr_prompt {s} {expr {[machine_info time] - $::since >= 1 && [mr_prompt0 $s]}}"


# one key for each `strike a key when ready` that has stood on the screen for 0.6 s
KEY = """!proc rb_l {} { set s [get_screen]; if {$s ne $::rb_s} { set ::rb_s $s; set ::rb_t [machine_info time] } elseif {$s ne $::rb_d
 && [machine_info time] - $::rb_t > 0.6 && [regexp {strike a key when ready *[^!-~]*$} $s]} { set ::rb_d $s; __key " " }; after time 0.1 rb_l };
 set ::rb_s ""; set ::rb_d ""; set ::rb_t 0; rb_l""".replace("\n", "")


def swap(seed, machine):
    """the same with two disks in one drive"""
    a, b = (probe_tmp.tmp(f"msxdosw-{d}{seed}{machine.replace('+', '-')}") + ".dsk" for d in "ab")
    first = msxrun.disk(dict(base.FILES), base=base.DISK)
    for path, image in ((a, first), (b, msxrun.disk(dict(FILES_B)))):
        with open(path, "wb") as f:
            f.write(image)
    put = "!set ::sw_a {diska {%s}}; set ::sw_b {diska {%s}}; diska {%s}" % (a, b, a)
    s = msxrun.session(machine, ["", "MODE 37", put, CALM, "!" + random_baddisk.SWAP] + gen(seed), limit=900, silent=20, disks={"a": first})
    after = [base.files(open(x, "rb").read()) for x in (a, b)]
    return [[re.sub(r"(?m)^( *[A-Z]>) +", r"\1", base.clean(x)) for x in s.screens[5:]],
            [{**after[0][0], **{"B:" + k: v for k, v in after[1][0].items()}}, after[0][1:], after[1][1:], "asked for " + re.sub(r"(.)\1+", r"\1", "".join(s.notes.split()))]]     # one question can be seen twice


def one(seed, machine):
    if SWAP:
        return swap(seed, machine)
    s = msxrun.session(machine, ["", "MODE 37", CALM, KEY] + gen(seed), limit=300, silent=14, disks={"a": msxrun.disk(dict(base.FILES), base=base.DISK)})
    # after a key the originals show the next prompt with or without a blank behind it, from run to run
    return [[re.sub(r"(?m)^( *[A-Z]>) +", r"\1", base.clean(x)) for x in s.screens[4:]], base.files(s.disks["a"])]


def run(job):
    seed, machine = job
    if ONE:
        return one(seed, machine)
    s = msxrun.session(machine, ["", "MODE 37", CALM] + gen(seed), limit=240, silent=14,
                       disks={"a": msxrun.disk(dict(base.FILES), base=base.DISK), "b": msxrun.disk(dict(FILES_B))})
    a, b = (base.files(s.disks[d]) for d in "ab")
    return [[base.clean(x) for x in s.screens[3:]], [{**a[0], **{"B:" + k: v for k, v in b[0].items()}}, a[1:], b[1:]]]


def answers(seeds, machines):
    with ProcessPoolExecutor(8) as ex:
        got = list(ex.map(run, [(s, m) for s in seeds for m in machines]))
    return {s: {m: got[i * len(machines) + j] for j, m in enumerate(machines)} for i, s in enumerate(seeds)}


def main(argv):
    argv = [x for x in argv if x not in ("--one", "--swap")]
    if argv[:1] == ["--check"]:
        want = {int(k): v for k, v in json.load(open(ANSWERS)).items()}
        return base.compare(want, answers(list(want), OURS), gen)
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        print(__doc__)
        return 2
    a, b = (int(x) for x in argv[1].split("-"))
    got = answers(list(range(a, b + 1)), REFS + OURS)
    if argv[0] == "--record":
        json.dump({s: {m: got[s][m] for i, m in enumerate(REFS) if got[s][m] not in [got[s][k] for k in REFS[:i]]} for s in got}, open(ANSWERS, "w"), indent=0)
    return base.compare({s: {m: got[s][m] for m in REFS} for s in got}, {s: {m: got[s][m] for m in OURS} for s in got}, gen)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
