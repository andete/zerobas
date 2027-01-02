#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""asm_warnings -- a build prints only the assembler warnings nobody has accepted, and a gate keeps it so.

The Makefile writes each image's pasmo output to build/<image>.asmlog (image = main, disk, sub) and runs `--show`,
which prints the warnings not in tools/asm-warn-allow.txt. `--check` (make asm-warn-check) fails on any such warning
and on an allow entry that no longer warns, so the list only shrinks.

    python3 tools/asm_warnings.py --show IMAGE LOG   # print the unaccepted warnings of one log; never fails
    python3 tools/asm_warnings.py --check            # every image's log: red on a new warning or a stale entry
    python3 tools/asm_warnings.py --list             # the current warnings, in the allow file's format
    python3 tools/asm_warnings.py --selftest

A name that is never used is no problem: it takes no room in a ROM, and `make deadcode` finds the code that nothing
reaches. An entry of the allow file is an image, the file as pasmo prints it, the kind and `-`; the only kind is `3pass`,
for "Switching to 3 pass mode". Any other warning (e.g. "looks like a non existent instruction") can never be accepted.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOW = os.path.join(ROOT, "tools", "asm-warn-allow.txt")
IMAGES = ("main", "disk")
UNUSED = re.compile(r"^WARNING: Var \S+ is never used on line \d+ of file \S+$")
PASS3 = re.compile(r"^WARNING: Switching to 3 pass mode on line \d+ of file (\S+)$")


def log_path(image):
    return os.path.join(ROOT, "build", image + ".asmlog")


def warnings(image, text):
    """[(key or None, line)] for each distinct WARNING line; key None = can never be accepted."""
    out, seen = [], set()
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln.startswith("WARNING") or ln in seen or UNUSED.match(ln):
            continue
        seen.add(ln)
        m = PASS3.match(ln)
        out.append(((image, m.group(1), "3pass", "-") if m else None, ln))
    return out


def load_allow(path=ALLOW):
    keys = set()
    if os.path.isfile(path):
        for ln in open(path):
            ln = ln.split("#", 1)[0].split()
            if ln:
                keys.add(tuple(ln))
    return keys


def unaccepted(ws, allow):
    return [ln for k, ln in ws if k is None or k not in allow]


def check(logs, allow):
    """(problems, keys seen); logs = {image: text}."""
    bad, seen = [], set()
    for image, text in logs.items():
        ws = warnings(image, text)
        seen |= {k for k, _ in ws if k}
        bad += [f"{image}: {ln}" for ln in unaccepted(ws, allow)]
    bad += [f"stale allow entry (no longer warns): {' '.join(k)}" for k in sorted(allow - seen)]
    return bad


def selftest():
    fails = []

    def arm(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            fails.append(name)

    log = ("WARNING: Var FOO is never used on line 3 of file a.asm\n"
           "WARNING: Switching to 3 pass mode on line 9 of file equates.inc\n")
    allow = {("main", "equates.inc", "3pass", "-")}
    arm("S1 an accepted log is clean, with a name that is never used", check({"main": log}, allow) == [])
    arm("S2 a new switch to 3 passes is red", check({"main": log + "WARNING: Switching to 3 pass mode on line 1 of file b.asm\n"}, allow) != [])
    arm("S3 an odd-instruction warning is red", check({"main": log + "WARNING: looks like a non existent instruction on line 5 of file a.asm\n"}, allow) != [])
    arm("S4 an entry that no longer warns is red", check({"main": log}, allow | {("main", "gone.asm", "3pass", "-")}) != [])
    arm("S5 the same warning in another image is not accepted", check({"disk": log}, allow) != [])
    arm("S6 line numbers do not matter", check({"main": log.replace("line 9", "line 900")}, allow) == [])
    print(f"asm_warnings selftest: {6 - len(fails)}/6 pass")
    return 1 if fails else 0


def main():
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["--show"] and len(a) == 3:
        for ln in unaccepted(warnings(a[1], open(a[2]).read()), load_allow()):
            print(f"asm-warn: {a[1]}: {ln}  (not accepted: tools/asm-warn-allow.txt)")
        return 0
    missing = [i for i in IMAGES if not os.path.isfile(log_path(i))]
    if missing:
        print(f"asm_warnings: no build/<image>.asmlog for {', '.join(missing)}: build first (make basic-reloc)",
              file=sys.stderr)
        return 1
    logs = {i: open(log_path(i)).read() for i in IMAGES}
    if a[:1] == ["--list"]:
        for i in IMAGES:
            for k, _ in warnings(i, logs[i]):
                if k:
                    print(" ".join(k))
        return 0
    if a[:1] == ["--check"]:
        bad = check(logs, load_allow())
        for b in bad:
            print("asm-warn-check: " + b, file=sys.stderr)
        print(f"asm-warn-check: {'RED, ' + str(len(bad)) + ' problems' if bad else 'clean'}")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
