#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own go in, what they print comes out (probes/lib/basrun.py); nothing of a ROM is read.
"""Random BASIC programs: ours has to print what the originals print.

    python3 probes/programs/random_programs.py --check [KIND...]           ours against the recorded answers
    python3 probes/programs/random_programs.py --hunt KIND FIRST-LAST      new programs, the originals and ours side by side; shows what differs
    python3 probes/programs/random_programs.py --record KIND FIRST-LAST    run the originals and write probes/programs/random_basic/answers/KIND.json

KIND is a generator in probes/programs/random_basic/. Each has gen(seed) -> the program's text; line 100+i of it prints `100+i:` and that test's answer on the
printer. A kind with disk_files(program) puts more files on the disk. A seed always gives the same program; the record holds its checksum, so a generator that was changed asks for a new recording.
--check runs each program on two of our generations, a next program on the next two: that is half the time. Of the kinds in NO_DRIVE every second program for
the MSX1 comes from tape, on the machine without a disk ROM.
An answer of ours is right when an original of the same generation gives it. The 14th digit of a number may differ, as ours is more exact there.
--hunt keeps programs and answers in scratch/random/. With --dos2 it compares our MSX-DOS 2 ROM with the cartridge of kernel 2.20, both in an NMS 8250; with
--dos2r our turbo R with the kernel 2.31 of the FS-A1GT; with --tape our MSX1 without a disk ROM with the VG-8020 (programs that
save a file end there). --jobs N: this many openMSX at a time (4)."""
import concurrent.futures
import glob
import importlib
import json
import os
import re
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GEN = os.path.join(HERE, "random_basic")
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), GEN]
import basrun  # noqa: E402

REFS = {"1": ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300"], "2": ["Philips_NMS_8250", "Sony_HB-F700P"], "2+": ["Panasonic_FS-A1WSX"], "r": ["Panasonic_FS-A1GT"],
        "1d": ["Philips_NMS_8255", "National_FS-5500F2"], "2d": ["Philips_NMS_8255", "National_FS-5500F2"]}      # two drives
OURS = {"1": "zerobas_MSX1_EU_DISK", "2": "zerobas_MSX2_EU_DISK", "2+": "zerobas_MSX2P_JP_DISK", "r": "zerobas_MSXTR_JP_DISK",
        "1d": "zerobas_MSX1_EU+zerobas-disk-2drives", "2d": "zerobas_MSX2_EU+zerobas-disk-2drives"}
NO_DRIVE = {"bios", "crunch", "flow", "graphics", "grptext", "listing", "mix", "play", "printer", "screen", "trapped", "using"}      # the same answers without a disk ROM
VOLUME = []          # not empty: a disk with which a turbo R stays in its MSX-DOS 2 mode
NUMBER = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:E[-+]\d\d)?")


def cut(printer):
    return {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^(\d{3,4}):(.*?)(?=^\d{3,4}:|\Z)", "\n".join(printer))}


def near(a, b):
    """the same but for the 14th digit of a number, and one blank more behind it when that digit is a 0"""
    if a is None or b is None or re.sub("n +", "n ", NUMBER.sub("n", a)) != re.sub("n +", "n ", NUMBER.sub("n", b)):
        return False
    for p, q in zip(NUMBER.findall(a), NUMBER.findall(b)):
        if p != q:
            if all(len(re.sub(r"E.*|[-.]", "", x).lstrip("0")) < 12 for x in (p, q)) or abs(float(p) - float(q)) > 5e-13 * abs(float(p)):
                return False
    return NUMBER.findall(a) != NUMBER.findall(b)


def generations(kind):
    if "1" not in REFS:
        return list(REFS)               # --dos2
    if getattr(kind, "MSX2P", False):
        return ["2+", "r"]
    if hasattr(kind, "GENERATIONS"):
        return kind.GENERATIONS
    return [g for g in ("1", "2", "2+", "r") if g != "1" or not getattr(kind, "MSX2", False)]


def answers(kind, program, machines):
    got = basrun.run(program, machines, files=kind.disk_files(program) if hasattr(kind, "disk_files") else None, limit=getattr(kind, "LIMIT", 300), before=getattr(kind, "BEFORE", ""), volume=bool(VOLUME))
    for m, a in got.items():
        if a.error and not a.printer:
            print(f"{kind.__name__}: {m} gave no answer: {a.error}")
    return {m: getattr(kind, "cut", cut)(a.printer) for m, a in got.items()}


def wrong(kind, want, got):
    """want: {generation: [the originals' answers]}, got: {generation: our answers} -> [(test, generation)]"""
    same = getattr(kind, "same", None) or (lambda x, y: x == y or near(x, y))
    tests = sorted({t for a in want.values() for d in a for t in d} | {t for d in got.values() for t in d}, key=int)
    return [(t, g) for t in tests for g in got if not any(same(d.get(t), got[g].get(t)) for d in want[g])]


def pack(want):
    """one text for a test when all originals agree, else the texts per generation; a machine that did not come to a test has none"""
    tests = sorted({t for a in want.values() for d in a for t in d}, key=int)
    out = {}
    for t in tests:
        v = {g: list(dict.fromkeys(d.get(t) for d in a)) for g, a in want.items()}
        first = next(iter(v.values()))
        out[t] = first[0] if len(first) == 1 and all(x == first for x in v.values()) else v
    return out


def unpack(packed, gens):
    want = {g: [{}, {}] for g in gens}
    for t, v in packed.items():
        for g in gens:
            texts = v[g] if isinstance(v, dict) else [v]
            for d, x in zip(want[g], texts * 2):
                if x is not None:
                    d[t] = x
    return want


def show(kind, seed, program, bad, want, got):
    lines = {x.split(" ", 1)[0]: x for x in program.split("\r\n") if x}
    for t in dict.fromkeys(t for t, _ in bad):
        print(f"{kind.__name__} seed {seed}, test {t}: {lines.get(t, '')}")
        k = re.search(r"(?:GOSUB|GOTO) (\d{5})", lines.get(t, ""))
        k = int(k[1]) if k else 0
        while k and str(k) in lines and not re.match(r"\d+ (?:RETURN|GOTO)\b", lines[str(k)]):
            print("      " + lines[str(k)])
            k += 1
        for g in got:
            print(f"   {'original':8} {g:2} " + " | ".join(dict.fromkeys(repr(d.get(t)) for d in want[g])))
            print(f"   {'WRONG' if (t, g) in bad else 'ours':8} {g:2} {got[g].get(t)!r}")


def each(jobs, work, items):
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        yield from pool.map(work, items)


def check(kinds, jobs):
    todo = []
    for name in kinds or sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(GEN, "answers", "*.json"))):
        kind = importlib.import_module(name)
        gens = generations(kind)
        for i, (seed, rec) in enumerate(json.load(open(os.path.join(GEN, "answers", name + ".json"))).items()):
            todo += [(kind, int(seed), rec, g) for g in ((gens * 2)[i % len(gens)], (gens * 2)[i % len(gens) + len(gens) // 2])]

    def work(x):
        kind, seed, rec, g = x
        program = kind.gen(seed)
        if zlib.crc32(program.encode()) != rec["program"]:
            return x, program, None
        m = "zerobas_MSX1_EU" if g == "1" and kind.__name__ in NO_DRIVE and seed % 2 else OURS[g]
        return x, program, {g: answers(kind, program, [m])[m]}

    red = tests = 0
    for (kind, seed, rec, g), program, got in each(jobs, work, todo):
        if got is None:
            red += 1
            print(f"{kind.__name__} seed {seed}: the generator makes another program than the recorded one; record it again")
            continue
        want = unpack(rec["answers"], generations(kind))
        bad = wrong(kind, {g: want[g]}, got)
        tests += len(want[g][0])
        red += len(bad)
        show(kind, seed, program, bad, want, got)
    print(f"{tests} tests in {len(todo)} runs, {red} wrong")
    return 1 if red or not todo else 0


def with_originals(name, first, last, jobs, record):
    kind = importlib.import_module(name)
    gens = generations(kind)
    refs = list(dict.fromkeys(m for g in gens for m in REFS[g]))
    keep = os.path.join(ROOT, "scratch", "random" if "1" in REFS else "random2")
    os.makedirs(keep, exist_ok=True)

    def work(seed):
        if hasattr(kind, "unsafe"):         # first a run on ours alone, which has to show that an original may run it
            m = OURS[gens[0]] if "1" in REFS else "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"      # a machine without any original ROM
            why = kind.unsafe(answers(kind, kind.gen(seed, check=True), [m])[m])
            if why:
                raise SystemExit(f"{name} seed {seed}: not run on the originals: {why}")
        program = kind.gen(seed)
        if getattr(kind, "OURS_FIRST", False):      # what is left in a machine's memory would differ between ours too
            more = [] if "1" in REFS else ["zerobas_MSX2_EU+zerobas-dos2+zerobas-disk-2drives"]
            a = answers(kind, program, [OURS[g] for g in gens] + more)
            v = list(a.values())
            if any(x != v[0] for x in v):
                print(f"{name} seed {seed}: not run on the originals: ours differ in {[t for t in v[0] if any(x.get(t) != v[0][t] for x in v)]}")
                return seed, program, {m: {} for m in refs + list(a)}
            return seed, program, {**answers(kind, program, refs), **a}
        return seed, program, answers(kind, program, refs + [OURS[g] for g in gens])

    tests = red = 0
    out = {}
    for seed, program, a in each(max(1, jobs // 4), work, range(first, last + 1)):
        want, got = {g: [a[m] for m in REFS[g]] for g in gens}, {g: a[OURS[g]] for g in gens}
        bad = wrong(kind, want, got)
        tests += len({t for m in refs for t in a[m]})
        red += len({t for t, _ in bad})
        show(kind, seed, program, bad, want, got)
        with open(os.path.join(keep, f"{name}-{seed}.bas"), "w", newline="") as f:
            f.write(program)
        with open(os.path.join(keep, f"{name}-{seed}.json"), "w") as f:
            json.dump(a, f, indent=0)
        if bad and record:
            print(f"{name} seed {seed}: differs, not recorded")
        elif not all(a[m] for m in refs):
            print(f"{name} seed {seed}: an original gave no answer" + ", not recorded" * record)
        else:
            out[str(seed)] = {"program": zlib.crc32(program.encode()), "answers": pack(want)}
    if record:
        path = os.path.join(GEN, "answers", name + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(out, f, indent=0, ensure_ascii=True)
            f.write("\n")
        print(f"{name}: {len(out)} programs recorded")
    print(f"{name} {first}-{last}: {tests} tests, {red} differ")
    return 1 if red else 0


def main(argv):
    jobs = 4
    if "--jobs" in argv:
        i = argv.index("--jobs")
        jobs = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    if "--tape" in argv:
        argv = [a for a in argv if a != "--tape"]
        REFS["1"], OURS["1"] = ["Philips_VG_8020"], "zerobas_MSX1_EU"
        if argv[:1] != ["--hunt"] or "1" not in generations(importlib.import_module(argv[1])):
            sys.exit("--tape goes with --hunt, for a kind that runs on an MSX1")
        importlib.import_module(argv[1]).GENERATIONS = ["1"]
    if "--dos2" in argv:
        argv = [a for a in argv if a != "--dos2"]
        REFS.clear()
        two = "2d" in getattr(importlib.import_module(argv[1]), "GENERATIONS", []) if len(argv) > 1 else False
        REFS["2"] = ["Philips_NMS_8255+msxdos2" if two else "Philips_NMS_8250+msxdos2"]
        OURS["2"] = "Philips_NMS_8255+zerobas-dos2" if two else "Philips_NMS_8250+zerobas-dos2"
        if argv[:1] != ["--hunt"]:
            sys.exit("--dos2 goes with --hunt")
    if "--dos2r" in argv:
        argv = [a for a in argv if a != "--dos2r"]
        REFS.clear()
        REFS["r"] = ["Panasonic_FS-A1GT"]
        VOLUME.append(True)
        if argv[:1] != ["--hunt"]:
            sys.exit("--dos2r goes with --hunt")
    if argv[:1] == ["--check"]:
        return check(argv[1:], jobs)
    if len(argv) == 3 and argv[0] in ("--hunt", "--record"):
        first, last = map(int, argv[2].split("-"))
        return with_originals(argv[1], first, last, jobs, argv[0] == "--record")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
