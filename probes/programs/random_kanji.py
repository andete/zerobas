#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: typed lines of our own go in; read back are the VDP's registers, published cells and the text of the screen (evidence/kanjitext_probe.py). No picture of a letter is kept.
"""Random lines and keys on the text screen of CALL KANJI: ours has to show what the two Japanese originals show.

    python3 probes/programs/random_kanji.py --check                ours against the recorded answers
    python3 probes/programs/random_kanji.py --hunt FIRST-LAST      new cases, the originals and ours side by side; shows what differs
    python3 probes/programs/random_kanji.py --record A-B,C-D       run the originals and write probes/programs/random_basic/typed/kanji.json

Each seed is one screen: a kanji mode, sometimes a width and colours, and then PRINT with kanji, control characters and ESC sequences, and typed edits over it.
From seed 10000 on it is one long line with kanji, and keys that change it around the end of its row.
Left out: CTRL+F and CTRL+B on the wide screens, where the originals stop at places that look empty."""
import concurrent.futures
import json
import os
import random
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "..", "evidence")]
import kanjitext_probe as kt  # noqa: E402

RECORD = os.path.join(HERE, "random_basic", "typed", "kanji.json")
REFS, OURS = ["Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"], ["zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
KANJI = ["\x88\x9f", "\x93\xfa", "\x96\x7b", "\x82\xa0"]
EDITS = 10000             # from this seed on: a long line typed and edited around the end of its row
WIDTHS = {0: (20, 32), 1: (20, 40), 2: (30, 64), 3: (40, 80)}


def edits(seed):
    r = random.Random(seed * 7919)
    mode = r.randrange(4)
    most = WIDTHS[mode][1]
    w = most if r.random() < .5 else r.randrange(WIDTHS[mode][0], most + 1)
    out = [f"CALL KANJI{mode}\r"] + [f"WIDTH {w}\r"] * (w < most)
    # a line that fills its row to about the last place, then letters and kanji by turns
    line, room = [], w - r.randrange(0, 6)
    while room > 0:
        line.append(r.choice(KANJI) if r.random() < .1 else r.choice("abcdefgh"))
        room -= len(line[-1])
    line += [r.choice(KANJI + ["x", "y"]) for _ in range(r.randrange(2, 9))]
    keys = ["".join(line[i:i + 8]) for i in range(0, len(line), 8)] + ["\x1d" * r.randrange(0, 9)]
    one = {"\x1d": 7, kt.RIGHT: 5, "\x1e": 1, "\x1f": 1, kt.BS: 5, kt.DEL: 5, kt.INS: 2, "\x05": .4, "\x15": .1, "X": 2, "YZ": 1, "*": 4}
    if mode < 2:
        one |= {"\x06": .5, "\x02": .5}
    for _ in range(r.randrange(4, 14)):
        k = r.choices(list(one), list(one.values()))[0]
        keys.append(r.choice(KANJI) if k == "*" else k)
    return out + [k for k in keys if k]


def case(seed):
    if seed >= EDITS:
        return edits(seed)
    r = random.Random(seed * 7919)
    mode = r.randrange(4)
    most = WIDTHS[mode][1]
    w = most if r.random() < .5 else r.randrange(WIDTHS[mode][0], most + 1)
    out = [f"CALL KANJI{mode}\r"]
    if w < most:
        out.append(f"WIDTH {w}\r")
    if r.random() < .2:
        out.append(f"COLOR {r.choice([1, 15])},{r.choice([4, 11])},7\r")
    if r.random() < .2:
        out.append("KEY OFF\r")
    out.append('A$="":FOR I=1 TO 8:READ A:A$=A$+CHR$(A):NEXT\r')
    out.insert(-1, "9 DATA 136,159,147,250,150,123,130,160\r")

    def item():
        k = r.random()
        if k < .3:
            return r.choice(["A$", "LEFT$(A$,2)", "MID$(A$,3,4)", "A$+A$", "LEFT$(A$,2)"])
        if k < .5:
            return f"STRING$({r.choice([1, 2, 3, r.randrange(1, w), r.randrange(1, w)])},{r.randrange(66, 91)})"
        if k < .6:
            return '"' + r.choice(["ab", "X Y", "123", "."]) + '"'
        if k < .66:
            return f"CHR$({r.choice([177, 184, 192, 160, 223])})"           # half-width kana
        if k < .8:
            c = r.choice([8, 9, 10, 11, 13, 28, 29, 30, 31, 28, 29, 30, 31, 127])
            return f"STRING$({r.randrange(1, 9)},{c})" if r.random() < .6 else f"CHR$({c})"
        if k < .92:
            return 'CHR$(27)+"' + r.choice(["A", "B", "C", "D", "H", "J", "K", "l", "L", "M", "Y%c%c" % (32 + r.randrange(0, 11), 35 + r.randrange(0, w - 1) % 80)]).replace('"', "#") + '"'
        return r.choice([f"TAB({r.randrange(0, w)})", f"SPC({r.randrange(0, 9)})", "POS(0)", "CSRLIN"])

    for _ in range(r.randrange(2, 5)):
        k = r.random()
        if k < .6:
            start = r.choice(["", "", "CLS:", f"LOCATE {r.randrange(0, w)},{r.randrange(0, 11)}:"])
            out.append(start + "PRINT " + r.choice([";", ";", ";", ","]).join(item() for _ in range(r.randrange(1, 6))) + r.choice(["", "", ";"]) + "\r")
        elif k < .7:
            out.append(r.choice(["CLS\r", f"FOR I=1 TO {r.randrange(3, 14)}:PRINT I;A$:NEXT\r", "LIST\r", f"WIDTH {r.randrange(*WIDTHS[mode])}\r"]))
        else:
            keys = r.choice([kt.UP * r.randrange(1, 6), kt.UP, "\x0b"]) + kt.RIGHT * r.randrange(0, w)
            for _ in range(r.randrange(1, 5)):
                keys += r.choice(["X", "yz", r.choice(KANJI), kt.DEL, kt.DEL * 2, kt.BS, kt.BS * 3, "\x05", "\x0e", "\x06", "\x02", "\x15", kt.RIGHT * 3, "\x1d" * 2, kt.INS + r.choice(["Q", "QRS", r.choice(KANJI)]) + "\x1d", "\x09"])
            if w > most // 2 and mode > 1:
                keys = keys.replace("\x06", "\x1d").replace("\x02", "\x1d")
            out += [keys[i:i + 12] for i in range(0, len(keys), 12)]      # inserting takes time: more keys at once would get lost
    return out


def part(job):
    machine, seeds = job
    kt.CASES.update({str(s): case(s) for s in seeds})
    return machine, kt.part((machine, [str(s) for s in seeds]))


def run(machines, seeds):
    got = {m: {} for m in machines}
    n = min(max(1, len(seeds) // 4), 12)
    with concurrent.futures.ProcessPoolExecutor(6) as pool:
        for m, answers in pool.map(part, [(m, seeds[i::n]) for i in range(n) for m in machines]):
            got[m].update(answers)
    return got


def compare(got, right, seeds):
    bad = 0
    for s in seeds:
        for m, ref in zip(OURS, REFS):
            g, want = got[m].get(str(s), ["no answer"]), right(ref, str(s))
            if g != want:
                bad += 1
                print(f"--- seed {s} on {m}: {case(s)}")
                for x in want:
                    print(("   original " if x not in g else "          . ") + x)
                for x in g:
                    if x not in want:
                        print("   ours     " + x)
    print(f"kanji: {len(seeds)} screens on {len(OURS)} machines, {bad} differ")
    return bad


def stamp(seeds):
    return zlib.crc32(repr([case(s) for s in seeds]).encode())


def main(argv):
    if argv[:1] == ["--check"]:
        with open(RECORD) as f:
            rec = json.load(f)
        if stamp(rec["seeds"]) != rec["programs"]:
            sys.exit("random_kanji: the cases have changed: record them again")
        return bool(compare(run(OURS, rec["seeds"]), lambda ref, s: rec["answers"][s].get(ref) or rec["answers"][s]["all"], rec["seeds"]))
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        sys.exit(__doc__)
    seeds = [s for part in argv[1].split(",") for first, last in [map(int, part.split("-"))] for s in range(first, last + 1)]
    if argv[0] == "--hunt":
        got = run(REFS + OURS, seeds)
        print(f"the originals differ from each other in {sum(got[REFS[0]].get(str(s)) != got[REFS[1]].get(str(s)) for s in seeds)}")
        return bool(compare(got, lambda ref, s: got[ref].get(s), seeds))
    got = run(REFS, seeds)
    answers = {str(s): {"all": got[REFS[0]][str(s)]} if got[REFS[0]][str(s)] == got[REFS[1]][str(s)] else {m: got[m][str(s)] for m in REFS} for s in seeds}
    with open(RECORD, "w") as f:
        json.dump({"command": f"python3 probes/programs/random_kanji.py --record {argv[1]}", "machines": REFS, "programs": stamp(seeds), "seeds": seeds, "answers": answers}, f, indent=0, sort_keys=True)
        f.write("\n")
    print(f"{len(answers)} screens recorded")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
