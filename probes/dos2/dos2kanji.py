#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2kanji.py -- 16-bit characters in names: what function 5Dh says of each byte, and what the calls on names, files and variables do with them.

    python3 probes/dos2/dos2kanji.py --record              2.20 on a European and a Japanese machine, 2.30 on the FS-A1ST, 2.31 on the FS-A1GT
    python3 probes/dos2/dos2kanji.py --rom build/dos2.rom   our kernel on the machines of 2.20, against that record

CLEAN-ROOM: calls of published entries at $F37D and what they return, as in dos2calls.py; the names on the disk by our own reading of FAT12.
"""
import argparse
import concurrent.futures
import difflib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d  # noqa: E402

OUT = os.path.join(d.ROOT, "evidence", "dos2k_kanji.out")
EXT = ["-ext", "msxdos2"]
MACHINES = [("NMS 8250, 2.20", ["-machine", "Philips_NMS_8250"], EXT), ("zerobas_MSX2_JP_DISK, 2.20", ["-machine", "zerobas_MSX2_JP_DISK"], EXT),
            ("FS-A1ST, 2.30", ["-machine", "Panasonic_FS-A1ST"], []), ("FS-A1GT, 2.31", ["-machine", "Panasonic_FS-A1GT"], [])]
A, KA, SO = "\x82\xa0", "\x83\x5c", "\x83\x7c"      # three Shift-JIS characters; the second bytes of the last two are \ and |
NAMES = [A, A + ".TXT", KA, KA + ".A", "\x83\x61b", SO, "\x83", "\x83.X", "\x83 ", "\x83\\X", "\x83*", "\x83?", "\x83:", "A\x83", "ABCDEF" + KA, "ABCDEFG" + KA, "ABCDEFG" + A + ".TXT", "ABCDEFGH" + KA,
         "X.A" + KA, "X.AB" + KA, "X.ABC" + KA, KA + "\\" + A, "A:" + KA, KA + "*", KA + "?", "\xe0\x5c", "\xfc\x5c", "\xfd\x5c", "\x9f\x5c", "\xa0\x5c", "\x80\x5c", "\x81\x3f", "\x81\x40", "\x81\x7e", "\x81\x7f", "\x81\x80",
         "\x81\xfc", "\x81\xfd", "\x81\xff", "\x81\x2e", "ABCDEFG" + A + "Z", "X.AB" + A + "Z", "ABCDEFG" + A + "*", "ABCDEFG" + KA + A, "\xb1\xb2", "\xe1", "\x84", "\x84a", "\x82\x81\x82\x82"]


def sets():
    out = {}

    def new(name):
        R = out[name] = []
        return lambda label, fn, **k: R.append((label, fn, k))
    for flags in (0, 2):
        r = new(f"j{flags}chars")
        for c in range(256):
            r(f"CHKCHR {c:02X} flags {flags:02X}", 0x5D, DE=flags * 256 + c)
    r = new("jchars")
    for flags in (1, 3, 4, 5, 6, 7, 8, 9, 10, 12, 0x12, 0x82):
        for c in (0, 0x20, 0x3F, 0x40, 0x5C, 0x61, 0x7C, 0x7F, 0x80, 0x81, 0x84, 0xE0, 0xFC, 0xFD):
            r(f"CHKCHR {c:02X} flags {flags:02X}", 0x5D, DE=flags * 256 + c)
    r = new("jnames")
    for i, p in enumerate(NAMES):
        if i == len(NAMES) // 2:
            r = new("jnames2")
        r(f"PARSE {p!r}", 0x5B, DE=d.S(p)); r(f"PFILE {p!r}", 0x5C, DE=d.S(p), HL=d.BUF, show=d.BUF)
        r(f"PARSE {p!r} as a volume name", 0x5B, B=8, DE=d.S(p))
    r = new("jfiles")
    r("CREATE directory", 0x44, DE=d.S(KA), B=0x10)
    for p in (A + ".TXT", KA + "\\" + SO, "ABCDEFG" + KA, "\x83\x61", "\x84a", "\x83", "\x83.X", "X.AB" + KA):
        r(f"CREATE {p!r}", 0x44, DE=d.S(p), save=1); r("CLOSE", 0x45, b=1); r(f"FFIRST {p!r}", 0x40, DE=d.S(p), B=0x10, IX=d.F1, show=d.F1); r("WPATH", 0x5E, DE=d.BUF, show=d.BUF)
    r(f"CHDIR {KA!r}", 0x5A, DE=d.S(KA)); r("GETCD", 0x59, B=0, DE=d.BUF, show=d.BUF); r("FFIRST *.*", 0x40, DE=d.S("*.*"), IX=d.F1, show=d.F1); r("WPATH", 0x5E, DE=d.BUF, show=d.BUF)
    r(f"RENAME {SO!r}", 0x4E, DE=d.S(SO), HL=d.S("\x83\x62*")); r("FFIRST ??", 0x40, DE=d.S("??"), IX=d.F1, show=d.F1)
    r("CHDIR to the root", 0x5A, DE=d.S("\\")); r(f"FFIRST {A[0] + '?'!r}", 0x40, DE=d.S(A[0] + "?.*"), IX=d.F1, show=d.F1); r("FNEXT", 0x41, IX=d.F1, show=d.F1)
    r("SENV", 0x6C, HL=d.S("\x83\x61\x84a"), DE=d.S("v")); r("FENV 9", 0x6D, DE=9, HL=d.BUF, B=64, show=d.BUF); r("GENV", 0x6B, HL=d.S("\x83\x61\x84A"), DE=d.BUF, B=64, show=d.BUF)
    r("FLUSH", 0x5F, B=0xFF)
    r = new("wrong")                        # characters that cannot be in a path: which error comes first, and what "get whole path string" gives then
    r("CREATE directory", 0x44, DE=d.S("DIR"), B=0x10); r("CREATE directory", 0x44, DE=d.S("DIR\\SUB"), B=0x10); r("CREATE X", 0x44, DE=d.S("DIR\\X"), B=0)
    for c in ("\\", "\\DIR"):
        for p in ("NOPE\\A", "SUB\\NO\\A", "DIR\\\\A", "NOPE|", "SUB\\", "SUB\\A|", "DIR X", "CON|", "H:NOPE", "*"):
            for f, k in (("FFIRST", 0x40), ("CHDIR", 0x5A)):
                r(f"CHDIR {c}", 0x5A, DE=d.S(c)); r(f"{f} {p!r}", k, DE=d.S(p), **(dict(IX=d.F1) if k == 0x40 else {})); r("WPATH", 0x5E, DE=d.BUF, show=d.BUF)
    r("CHDIR to the root", 0x5A, DE=d.S("\\"))
    for p in ("A|", "NOPE\\A|", "DIR\\A|", "DIR\\X\\A|", "A B"):
        r(f"CREATE {p!r}", 0x44, DE=d.S(p), B=0); r(f"DELETE {p!r}", 0x4D, DE=d.S(p)); r(f"OPEN {p!r}", 0x43, DE=d.S(p), A=0); r(f"CREATE volume {p!r}", 0x44, DE=d.S(p), B=8)
    r = new("jmore")                        # a second byte that looks like a wildcard, a space or a dot: in patterns, in new names, and on the way back
    for p in ("\x83?", "\x83*", "\x83 A", "\x83 ", "\x83.", "\x83a", "\x82b", "Q\x83?"):
        r(f"CREATE {p!r}", 0x44, DE=d.S(p), save=1); r("CLOSE", 0x45, b=1); r(f"FFIRST {p!r}", 0x40, DE=d.S(p), IX=d.F1, show=d.F1)
    for p in ("\x83??", "\x83?", "??", "?*", "\x83a", "\x83A", "\x82?", "?\x83?"):
        r(f"FFIRST {p!r}", 0x40, DE=d.S(p), IX=d.F1, show=d.F1); r("FNEXT", 0x41, IX=d.F1, show=d.F1); r("FNEXT", 0x41, IX=d.F1, show=d.F1)
    for p, q in (("\x83a", "\x82?"), ("\x82b", "?X"), ("\x83?", "X?"), ("Q\x83?", "\x83?A")):
        r(f"RENAME {p!r} {q!r}", 0x4E, DE=d.S(p), HL=d.S(q))
    r("CREATE directory", 0x44, DE=d.S("\x83 .X"), B=0x10); r("CHDIR", 0x5A, DE=d.S("\x83 .X")); r("GETCD", 0x59, B=0, DE=d.BUF, show=d.BUF); r("CHDIR to the root", 0x5A, DE=d.S("\\"))
    r("CREATE a volume name", 0x44, DE=d.S("\x83/\x82a\x84"), B=8); r("FFIRST the volume name", 0x40, DE=d.S("A:"), B=8, IX=d.F1, show=d.F1)
    for p in ("\x83.\x83", "\x83a.b\x83", "\x83=", "a\x83"):
        r(f"SENV {p!r}", 0x6C, HL=d.S(p), DE=d.S("v")); r(f"GENV {p!r}", 0x6B, HL=d.S(p.replace("a", "A")), DE=d.BUF, B=64, show=d.BUF)
    for i in range(1, 8):
        r(f"FENV {i}", 0x6D, DE=i, HL=d.BUF, B=64, show=d.BUF)
    r("FLUSH", 0x5F, B=0xFF)
    return out


def no_day(line):
    """The day of the run, as a directory shows it, is not part of the answer."""
    t = time.localtime()
    return line.replace(time.strftime("%Y-%m-%d", t), "YYYY-MM-DD").replace(f"date {(t.tm_year - 1980) << 9 | t.tm_mon << 5 | t.tm_mday:04X}", "date DDDD").replace(time.strftime("%m-%d-%y", t), "MM-DD-YY")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true"); ap.add_argument("--rom"); ap.add_argument("--set"); ap.add_argument("--full", action="store_true", help="all registers")
    a = ap.parse_args()
    d.sets = sets
    # ours: what 2.20 does on a European machine, and on a Japanese one what 2.31 does, the only kernel that knows 16-bit characters
    ours = [(MACHINES[0][0], MACHINES[0][1], ["-cart", a.rom, "-romtype", "MSXDOS2"]), (MACHINES[3][0], MACHINES[1][1], ["-cart", a.rom, "-romtype", "MSXDOS2"])]
    jobs = [(f"{m}: {s}", x + e, s) for m, x, e in (ours if a.rom else MACHINES) for s in sets() if a.set in (None, s)]
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = {j[0]: [no_day(y) for y in d.published(x)] for j, x in zip(jobs, ex.map(lambda j: d.run(j[1], rom=True, which=j[2]), jobs))}
    if a.record:
        open(OUT, "w").write("# command: python3 probes/dos2/dos2kanji.py --record\n" + "".join(f"== {n}\n" + "\n".join(v) + "\n" for n, v in got.items()))
        print("\n".join(f"{n}: {len(v)} lines; {v[-1][:200]}" for n, v in got.items()))
        return 0
    want = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("\n== ")[1:]}
    want[jobs[0][0]] = want.get(jobs[0][0]) or open(OUT).read().split("\n== ")[0].split("\n")[2:]
    bad = 0
    for n, v in got.items():
        x = [x for x in difflib.unified_diff(want[n], v, "recorded", "now", lineterm="", n=0) if not x.startswith("@@")]
        bad += bool(x)
        print(f"{n}: " + (f"the same, {len(v)} lines" if not x else "\n".join(x)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
