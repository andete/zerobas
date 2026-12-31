#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: keys go in; the text on the screen and published cells (CSRY, CSRX, INSFLG, LINTTB) come out; nothing of a ROM is read.
"""Random keys in the screen editor: ours has to show what the originals show, with the cursor in the same place.

    python3 probes/programs/random_keys.py --check                ours against the recorded answers
    python3 probes/programs/random_keys.py --hunt FIRST-LAST      new keys, the originals and ours side by side; shows what differs
    python3 probes/programs/random_keys.py --record FIRST-LAST    run the originals and write probes/programs/random_basic/typed/keys.json

A case is a screen mode and four bursts of keys: text, cursor keys, INS, DEL, BS, TAB, the CTRL keys of the editor, Enter. After each burst the text screen is kept, with the
cursor's row and column, whether insert mode is on, and which rows go on in the next one. The cases 0 to -12 are chosen ones: a graphic character in insert mode, inserted text
that runs over the right edge, the end of a line of several rows, words, keys behind a CTRL+C in an INPUT. Case numbers that end in 7 or 8 type into an INPUT or a LINE INPUT, those that end in 9 use 80 columns (MSX2 and up)."""
import json
import os
import random
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "random_basic", "typed", "keys.json")
REFS = {"1": ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1"], "2": ["Philips_NMS_8250", "Sony_HB-F700P"], "2+": ["Panasonic_FS-A1WSX"], "r": ["Panasonic_FS-A1GT"]}
OURS = {"1": "zerobas_MSX1_EU_DISK", "2": "zerobas_MSX2_EU_DISK", "2+": "zerobas_MSX2P_JP_DISK", "r": "zerobas_MSXTR_JP_DISK"}
W37 = "SCREEN0:WIDTH37:KEYOFF"
CHOSEN = {0: (W37, ["abcdefg\x1d\x1d\x1d", "\x12\x01A", "x\x01By", "\x01"]),                        # a graphic character in insert mode
          -1: (W37, ["abcdefghij\x1e", "\x12" + "1" * 26, "2", "345"]),                              # inserted text runs over the right edge
          -2: (W37, ["abcdefghij\x1e\x12" + "1" * 27, "\x08", "3", "4"]),
          -3: (W37, ["abcdefghij\x1e\x12" + "1" * 26 + "\t", "3", "\r", "\x1e\x1e\x1e\x0e"]),
          -4: (W37, ["\x0b\x15\x1f\x15" + "k" * 34 + "\x1d\x1d\x12" + "2", "3", "4", "567"]),
          -5: (W37, ["\x1f" * 25 + "z" * 10, "\x12" + "y" * 28, "vw", "\x1d\x1d\x1du"]),               # the same on the bottom row
          -6: (W37, ["abcdefghij\x1e", "1" * 27, "\x123", "4"]),                                     # not inserted: no new row
          -7: (W37, ["\x0babc" + " " * 35, " " * 30 + "de  \x0b\x0e", " " * 38 + "\x0b\x0e", "\x1b\x1e\x1e\x0e"]),  # the end of a line of several rows
          -8: (W37, ["\x0b" + "x" * 37, "x" * 37 + "\x0b\x0e", "y\x0b\x0e", "\x1f\x1f\x0e"]),
          -9: (W37, ["\x0b\x05 ab cd\x02", "\x02", "\x02", "\x06"]),                                    # from word to word at the top of the screen
          -10: (W37, ["\x0b\x05\x1fword\x0b ab\x02\x02", "\x06", "\x06", "\x02"]),
          -11: (W37, ["\x0b" + "\x1f" * 4 + " ab cd.ef", "\x0b" + "\x1f" * 4 + "\x06", "\x0b" + "\x1f" * 4 + "\x1c" * 3 + "\x06", "\x02\x02"]),
          -12: (W37 + "|" + '1 INPUT"q";A$', ["ab\x03xyz", "\x15LIST\r", "RUN\r", "\x03\x03LIST\r"])}    # keys behind a CTRL+C
ASKS = ['1 INPUT"%s";A$:PRINT"["A$"]":GOTO1', '1 LINEINPUT"%s";A$:PRINT"["A$"]":GOTO1', '1 PRINT"%s";:INPUTA$,B$:PRINTA$"/"B$:GOTO1', '1 PRINT"%s";:LINEINPUTA$:PRINTLEN(A$):GOTO1']
NAMES = {"\r": "CR", "\x02": "^B", "\x03": "^C", "\x05": "^E", "\x06": "^F", "\x08": "BS", "\t": "TAB", "\n": "LF", "\x0b": "HOME", "\x0c": "CLS", "\x0e": "^N", "\x12": "INS", "\x15": "^U",
         "\x1c": "RIGHT", "\x1d": "LEFT", "\x1e": "UP", "\x1f": "DOWN", "\x7f": "DEL", "\x01": "GRAPH", "\x1b": "ESC"}


def show(keys):
    return "".join(f"<{NAMES[c]}>" if c in NAMES else c for c in keys)


def case(seed):
    if seed in CHOSEN:
        return CHOSEN[seed]
    r = random.Random(seed)
    mode = r.choice(["SCREEN0:WIDTH37", "SCREEN0:WIDTH40", "SCREEN1:WIDTH29", "SCREEN1:WIDTH32", "SCREEN0:WIDTH" + str(r.randrange(8, 41)), "SCREEN1:WIDTH" + str(r.randrange(8, 33))])
    if seed % 10 == 9:
        mode = "SCREEN0:WIDTH80"

    def text():
        return r.choice([lambda: f"{r.randrange(1, 60)} {r.choice(['PRINT', '?', 'REM', 'A=', 'GOTO 10', chr(39)])}{'x' * r.choice([0, 1, 3, 15, 30])}", lambda: "abc def  ghi1,j.k",
                         lambda: "PRINT" + str(r.randrange(99)), lambda: "x" * r.randrange(1, 38), lambda: '?"' + "ab cd " * r.randrange(1, 5) + '"', lambda: "LIST", lambda: "word",
                         lambda: "\x01" + chr(r.randrange(0x41, 0x60)), lambda: " " * r.randrange(1, 9), lambda: str(r.randrange(60)), lambda: "a b",
                         lambda: "".join(chr(r.choice([r.randrange(128, 255), 32, 46, 65])) for _ in range(r.randrange(1, 12)))])()

    def key():
        k = r.choice("\x1c\x1d\x1e\x1f" * 3 + "\x02\x06\x05\x0b\x0c\x0e\x15\x08\x08\x08\x7f\x7f\x7f\x12\x12\x12\t\n\r\r\r\x03\x1b")
        return k if k in "\x0c\x0b\x1b" else k * r.choice([1, 1, 1, 2, 3, 5, 12])

    bursts = []
    for _ in range(4):
        s, n = "", r.randrange(5, 37)
        while len(s) < n:
            s += text() if r.random() < .4 else key()
        bursts.append(s[:38])
    mode += r.choice([":KEYOFF", ":KEYON"])
    if seed % 10 in (7, 8):
        mode += "|" + r.choice(ASKS) % ("x" * r.choice([0, 0, 1, 4, 20, 45]))
    return mode, bursts


STATE = ("!lappend ::rk [debug read memory 0xF3DC],[debug read memory 0xF3DD],[debug read memory 0xFCA8],[string map {00 + af . AF .} [binary encode hex [debug read_block memory 0xFBB2 24]]]")


def one(job):
    machine, seeds = job
    lines, at = [""], []
    for s in seeds:
        mode, bursts = case(s)
        mode, _, program = mode.partition("|")
        lines += ["~\x03\x15", mode, "NEW", *([program, "CLS", "RUN"] if program else ["CLS"])]
        for b in bursts:
            lines += ["~" + b, STATE]
            at.append(len(lines) - 1)
    got = msxrun.session(machine, [*lines, "!mr_note [join $::rk { }]"], disks={"a": msxrun.disk({})}, silent=2, limit=290)
    states, out = "".join(got.notes).split(), {}
    for n, i in enumerate(at):
        if n >= len(states) or i >= len(got.screens):
            out[f"{seeds[n // 4]}/{n % 4}"] = ["never came back", ""]
            continue
        row, col, ins, rows = states[n].split(",")
        goes_on = [y + 1 for y in range(24) if rows_of(rows)[y]]
        out[f"{seeds[n // 4]}/{n % 4}"] = [f"row {row} column {col}{' insert' if ins != '0' else ''}{' rows that go on: ' + str(goes_on) if goes_on else ''}",
                                         "\n".join(x.rstrip() for x in got.screens[i]).rstrip()]
    return out


def rows_of(text):
    """LINTTB as the Tcl line wrote it -> for each row, whether it goes on in the next one (0; any other value: it ends there)"""
    out = []
    while text:
        if text[0] in "+.":
            out, text = out + [text[0] == "+"], text[1:]
        else:
            out, text = out + [False], text[2:]
    return out + [False] * (24 - len(out))


def run(machines, seeds, jobs=8):
    def fits(m):
        return [s for s in seeds if "WIDTH80" not in case(s)[0] or not any(x in m for x in ("MSX1", "CF-3300", "VG_8020"))]
    work = [(m, fits(m)[i:i + 6]) for m in machines for i in range(0, len(fits(m)), 6)]
    got = {m: {} for m in machines}
    with ThreadPoolExecutor(jobs) as pool:
        for (m, _), x in zip(work, pool.map(one, work)):
            got[m].update(x)
    return got


def compare(ours, right, seeds):
    bad = seen = 0
    for s in seeds:
        for g, m in OURS.items():
            mine = [ours[m].get(f"{s}/{i}") for i in range(4)]
            if mine[0] is None:
                continue
            seen += 1
            wrong = [i for i in range(4) if mine[i] not in right(g, f"{s}/{i}")]
            if wrong:
                bad += 1
                i, (mode, bursts) = wrong[0], case(s)
                ref = right(g, f"{s}/{i}")[0]
                print(f"--- case {s} on {m}: {mode}\n    " + "\n    ".join(map(show, bursts[:i + 1])) + f"\nours:         {mine[i][0]}\nthe original: {ref[0]}")
                a, b = mine[i][1].split("\n"), ref[1].split("\n")
                for y in range(max(len(a), len(b))):
                    x, z = (t[y] if y < len(t) else "" for t in (a, b))
                    if x != z:
                        print(f"  row {y + 1}: {x!r}\n   and not {z!r}")
    print(f"keys: {seen} runs of {len(seeds)} cases, {bad} differ")
    return bad


def stamp(seeds):
    return zlib.crc32(repr([case(s) for s in seeds]).encode())


def main(argv):
    if argv[:1] == ["--check"]:
        with open(RECORD) as f:
            rec = json.load(f)
        if stamp(rec["seeds"]) != rec["cases"]:
            sys.exit("random_keys: the cases have changed: record them again")
        return bool(compare(run(OURS.values(), rec["seeds"]), lambda g, k: rec["answers"][k].get(g) or rec["answers"][k]["all"], rec["seeds"]))
    if len(argv) != 2 or argv[0] not in ("--hunt", "--record"):
        sys.exit(__doc__)
    first, last = map(int, argv[1].split("-"))
    seeds, refs = list(range(first, last + 1)), [m for x in REFS.values() for m in x]
    if argv[0] == "--hunt":
        got = run(refs + list(OURS.values()), seeds)
        return bool(compare(got, lambda g, k: [got[m][k] for m in REFS[g]], seeds))
    seeds = sorted({*CHOSEN, *seeds})
    got, answers = run(refs, seeds), {}
    for k in got["Philips_NMS_8250"]:
        by = {}
        for g, ms in REFS.items():
            v = [got[m][k] for m in ms if k in got[m]]
            if v:
                by[g] = [x for i, x in enumerate(v) if x not in v[:i]]
        answers[k] = {"all": by["2"]} if len(by) == 4 and all(v == by["2"] for v in by.values()) else by
    with open(RECORD, "w") as f:
        json.dump({"command": f"python3 probes/programs/random_keys.py --record {argv[1]}", "machines": refs, "cases": stamp(seeds), "seeds": seeds, "answers": answers}, f, indent=0, sort_keys=True,
                  ensure_ascii=False)
    lost = sum("never" in str(x) for x in answers.values())
    print(f"{len(answers)} answers, {lost} of them missing")
    return bool(lost)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
