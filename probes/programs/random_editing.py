#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs and commands of our own go in, the screen and the printed listing come out (probes/lib/msxrun.py); nothing of a ROM is read.
"""Random programs that typed commands renumber, cut, merge, save and load: ours has to say and list what the originals do.

    python3 probes/programs/random_editing.py --check                ours against the recorded answers
    python3 probes/programs/random_editing.py --hunt FIRST-LAST      new programs, the originals and ours side by side; shows what differs
    python3 probes/programs/random_editing.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/editing.json

Each seed is a program with many line numbers in it and four commands. After each command the screen and an LLIST are kept. Every third seed is a program that can run
through, so that its line numbers have become addresses. Seed 0 is a list of all places where RENUM finds a line 0."""
import json
import os
import random
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]
import msxrun  # noqa: E402

NAME = "editing"               # random_direct.py uses the rest of this file with its own name, cases and session
COMMANDS = 4
REFS = {"1": ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1"], "2": ["Philips_NMS_8250", "Sony_HB-F700P"], "2+": ["Panasonic_FS-A1WSX"], "r": ["Panasonic_FS-A1GT"]}
OURS = {"1": "zerobas_MSX1_EU_DISK", "2": "zerobas_MSX2_EU_DISK", "2+": "zerobas_MSX2P_JP_DISK", "r": "zerobas_MSXTR_JP_DISK"}
ZERO = ["10 ON ERROR GOTO 0", "20 GOTO 0", "30 GOSUB 0", "40 RESUME 0", "50 IF A THEN 0", "60 ON A GOTO 0,0", "70 ERROR GOTO 0", "80 ON ERROR GOTO 0,0", "90 ON ERROR GOTO5",
        "110 ERROR 5:GOTO 0", "120 ON ERROR GOSUB 0", "130 ON ERROR A GOTO 0", "160 DELETE 0", "180 ON ERROR  GOTO  0:GOTO 0", "200 IF A THEN ON ERROR GOTO 0 ELSE 0", "210 ON ERROR GOTO ,0", "220 ERROR,GOTO 0"]


def record():
    return os.path.join(HERE, "random_basic", "typed", NAME + ".json")


def line(r, nums):
    n = lambda: str(r.choice(nums + [r.randrange(0, 700), r.choice(nums), r.choice(nums)]))
    one = lambda: r.choice([
        f"GOTO {n()}", f"GOSUB {n()}", f"IF A THEN {n()}", f"IF A THEN {n()} ELSE {n()}", f"IF A GOTO {n()} ELSE GOSUB {n()}", f"ON A GOTO {n()},{n()},{n()}", f"ON A GOSUB {n()},,{n()}",
        f"RESTORE {n()}", f"RUN {n()}", f"RESUME {n()}", "RESUME NEXT", "RESUME 0", f"ON ERROR GOTO {n()}", "ON ERROR GOTO 0", f"IF ERL={n()} THEN {n()}", f"IF ERL<>{n()} THEN PRINT {n()}", f"IF {n()}=ERL THEN BEEP",
        f"ON STOP GOSUB {n()}", f"ON KEY GOSUB {n()},{n()},,{n()}", f"ON INTERVAL=60 GOSUB {n()}", f"ON STRIG GOSUB ,{n()}", f"RETURN {n()}", f"DELETE {n()}-{n()}", f"LIST {n()}-", f"LLIST -{n()}", f"AUTO {n()}",
        f"RENUM {n()},{n()}", f"PRINT \"GOTO {n()}\"", f"DATA GOTO {n()},{n()}", f"GOTO{n()}", f"GO TO {n()}", f"PRINT {n()};ERL;{n()}", f"A={n()}:B={n()}", f"IF ERL=A THEN {n()}", f"IF ERL={n()}+1 THEN END",
        f"IF A THEN PRINT 1 ELSE {n()}", f"IF A THEN {n()}:PRINT {n()}", f"RUN \"X\",R", f"CALL FOO({n()})", f"GOTO {n()} ,{n()}", f"GOSUB  {n()}  :B=1", f"ON A GOTO {n()} , {n()}"])
    k = r.choice([1, 1, 1, 2, 2, 3])
    s = ":".join(one() for _ in range(k))
    return s + r.choice(["", "", "", f"'GOTO {n()}", f":REM GOTO {n()}"])


def quiet(r, nums):
    """statements that a program can run through: their line numbers become addresses"""
    n = lambda: str(r.choice(nums + nums + [r.randrange(0, 700)]))
    return ":".join(r.choice([f"RESTORE {n()}", f"ON ERROR GOTO {n()}", "ON ERROR GOTO 0", f"ON STOP GOSUB {n()}", f"ON KEY GOSUB {n()},,{n()}", f"ON INTERVAL=600 GOSUB {n()}", f"IF 0 THEN {n()} ELSE RESTORE {n()}",
                              f"IF 1 THEN RESTORE {n()} ELSE {n()}", f"ON 0 GOTO {n()},{n()}", f"DATA {n()},GOTO {n()}", f"B=B+1:IF B<3 THEN {n()}", f"PRINT ERL;:IF ERL={n()} THEN {n()}", "B=B+1:IF B>5 THEN END", f"ON STRIG GOSUB {n()}",
                              f"IF B=0 THEN B=1:GOSUB {n()}", f"IF B=1 THEN B=2:GOTO {n()}", "REM"]) for _ in range(r.choice([1, 1, 2])))


def case(seed):
    if seed == 0:
        return ZERO, ["RENUM 1000,,10", "RENUM", "0 REM", "RENUM 100"]
    r = random.Random(seed)
    if seed % 3 == 0:
        return runs_through(seed, r)
    nums = sorted(r.sample(range(1, 60), r.randrange(4, 11)))
    step = r.choice([1, 5, 10, 10, 10, 1000])
    nums = [x * step for x in nums]
    prog = [f"{x} {line(r, nums)}" for x in nums]
    any_ = lambda: r.choice(nums + [r.randrange(0, 700), r.choice(nums) + 1])
    cmds = []
    for _ in range(4):
        cmds.append(r.choice([
            lambda: "RENUM", lambda: f"RENUM {any_()}", lambda: f"RENUM {any_()},{any_()}", lambda: f"RENUM {any_()},{any_()},{r.choice([1, 2, 5, 10, 100, 7000, 0])}", lambda: f"RENUM ,,{r.choice([1, 3, 50])}",
            lambda: f"RENUM ,{any_()}", lambda: f"RENUM {r.choice([65000, 65529, 65530, 0, 1])}", lambda: f"DELETE {any_()}", lambda: f"DELETE {min(nums)}-{any_()}", lambda: f"DELETE -{any_()}", lambda: f"DELETE {any_()}-",
            lambda: f"DELETE {any_()}-{any_()}", lambda: f"{any_()}", lambda: f"{any_()} {line(r, nums)}", lambda: f"{any_()} {line(r, nums)}", lambda: f"  {any_()}   {line(r, nums)}", lambda: "DELETE .", lambda: "LIST ."])())
    return prog, cmds


def runs_through(seed, r):
    nums = [x * 10 for x in sorted(r.sample(range(1, 40), r.randrange(4, 9)))]
    prog = [f"{x} B=B+1:IF B>9 THEN END ELSE {quiet(r, nums)}" for x in nums]
    any_ = lambda: r.choice(nums + [r.randrange(0, 700), r.choice(nums) + 1])
    cmds = [r.choice([lambda: "RUN", lambda: "RUN", lambda: f"RUN {any_()}", lambda: f"RESTORE {any_()}", lambda: "RENUM", lambda: f"RENUM {any_()},{any_()},{r.choice([1, 3, 10])}", lambda: f"DELETE {any_()}",
                      lambda: f"DELETE -{any_()}", lambda: f"{any_()} {line(r, nums)}", lambda: f"MERGE\"P{seed - 1}.BAS\"", lambda: 'SAVE"X.BAS",A:LOAD"X.BAS"', lambda: 'SAVE"X.BAS":LOAD"X.BAS"', lambda: 'SAVE"X.BAS":RUN"X.BAS"',
                      lambda: "NEW", lambda: "CLEAR", lambda: "CONT", lambda: "ON ERROR GOTO 0"])() for _ in range(4)]
    cmds[0] = r.choice(["RUN", cmds[0]])
    return prog, cmds


def one(job):
    machine, seeds, silent = job
    files, typed = {}, ["", "SCREEN0:WIDTH37:KEYOFF"]
    for s in sorted({max(x - 1, 0) for x in seeds} | set(seeds)):
        files[f"P{s}.BAS"] = "\n".join(case(s)[0])
    for s in seeds:
        typed += [f'LOAD"P{s}.BAS"', "CLS"]
        for i, c in enumerate(case(s)[1]):
            typed += [c, f'LPRINT"#{s}/{i}":CLS:LLIST']
    got = msxrun.session(machine, typed, disks={"a": msxrun.disk(files)}, silent=silent, limit=280 if silent < 20 else 900)         # an original saves for seconds
    printed = got.printer.decode("latin-1").replace("\r", "")
    listing = dict(x.split("\n", 1) for x in printed.split("#")[1:] if "\n" in x)
    out, at = {}, 2
    for s in seeds:
        at += 2
        for i in range(COMMANDS):
            rows = [x.strip() for x in got.screens[at] if x.strip()] if at < len(got.screens) else ["never came back"]
            out[f"{s}/{i}"] = ["|".join(rows), listing.get(f"{s}/{i}")]
            at += 2
    return out


def run(machines, seeds, jobs=8, silent=14):
    work = [(m, seeds[i:i + 6], silent) for i in range(0, len(seeds), 6) for m in machines]
    got = {m: {} for m in machines}
    with ThreadPoolExecutor(jobs) as pool:
        for (m, *_), x in zip(work, pool.map(one, work)):
            got[m].update(x)
    return got


def compare(ours, right, seeds):
    bad = 0
    for s in seeds:
        for g, m in OURS.items():
            wrong = [i for i in range(COMMANDS) if ours[m][f"{s}/{i}"] not in right(g, f"{s}/{i}") or ours[m][f"{s}/{i}"][0] == "never came back"]
            if wrong:
                bad += 1
                i = wrong[0]
                program, commands = case(s)
                print(f"--- seed {s} on {m} after {commands[:i + 1]}\nours:         {ours[m][f'{s}/{i}']}\nthe original: {right(g, f'{s}/{i}')[0]}\nthe program: {program}")
    print(f"{NAME}: {len(seeds)} programs, {len(seeds) * COMMANDS} commands on {len(OURS)} machines, {bad} differ")
    return bad


def stamp(seeds):
    return zlib.crc32(repr([case(s) for s in seeds]).encode())


def main(argv):
    if argv[:1] == ["--check"]:
        with open(record()) as f:
            rec = json.load(f)
        if stamp(rec["seeds"]) != rec["programs"]:
            sys.exit(f"random_{NAME}: the programs have changed: record them again")
        return bool(compare(run(OURS.values(), rec["seeds"]), lambda g, k: rec["answers"][k].get(g) or rec["answers"][k]["all"], rec["seeds"]))
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        sys.exit(sys.modules["__main__"].__doc__)
    first, last = map(int, argv[1].split("-"))
    seeds = list(range(first, last + 1))
    refs = [m for x in REFS.values() for m in x]
    if argv[0] == "--hunt":
        got = run(refs + list(OURS.values()), seeds)
        # a program that prints for minutes is read too early: those that differ run once more, each alone, to their end
        for s in (s for s in seeds if any(got[m][f"{s}/{i}"] not in [got[x][f"{s}/{i}"] for x in REFS[g]] for g, m in OURS.items() for i in range(COMMANDS))):
            for m, x in run(got, [s], silent=150).items():
                got[m].update(x)
        return bool(compare(got, lambda g, k: [got[m][k] for m in REFS[g]], seeds))
    seeds = [0] + [s for s in seeds if s]
    got, answers = run(refs, seeds), {}
    for k in got[refs[0]]:
        by = {g: [x for i, x in enumerate(v) if x not in v[:i]] for g, v in ((g, [got[m][k] for m in ms]) for g, ms in REFS.items())}
        answers[k] = {"all": by["1"]} if all(v == by["1"] for v in by.values()) else by
    lost = [k for k, v in answers.items() if "never came back" in str(v)]
    if lost:
        sys.exit(f"random_{NAME}: no answer from an original for {lost[:5]}: nothing recorded")
    with open(record(), "w") as f:
        json.dump({"command": f"python3 probes/programs/random_{NAME}.py --record {argv[1]}", "machines": refs, "programs": stamp(seeds), "seeds": seeds, "answers": answers}, f, indent=0, sort_keys=True)
    print(f"{len(answers)} answers, {sum('all' not in x for x in answers.values())} not the same on all generations")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
