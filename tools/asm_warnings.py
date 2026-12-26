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

A warning's key is (image, file as pasmo prints it, kind, symbol): `unused` for "Var X is never used", `3pass` for
"Switching to 3 pass mode" (symbol `-`); line numbers are left out so an edit above does not churn the list. Any
other warning (e.g. "looks like a non existent instruction") has no key and can never be accepted. Unused symbols in
the GENERATED import tables are accepted by file: an import table lists more than one image uses. So is an unused
EQU defined in an .inc file (Joost 2026-12-09): a shared include defines names for every image that reads it, and one
image not using a name is no finding; C-BIOS's definition files (CBIOS_DEFS) count as such includes, and C-BIOS's
own sources' unused names are C-BIOS's (cbios_own). A label or a `ds` in an .inc still needs its entry.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOW = os.path.join(ROOT, "tools", "asm-warn-allow.txt")
IMAGES = ("main", "disk", "overflow")
GENERATED = {"basic-resident-abi.inc", "math-coeffs.inc", "math-consts.inc"}
UNUSED = re.compile(r"^WARNING: Var (\S+) is never used on line \d+ of file (\S+)$")
EQU = re.compile(r"^\s*([A-Za-z_.][\w.]*)\s*:?\s+equ\b", re.I)
IMAGE_DIR = {"main": "basic", "disk": "disk", "overflow": "overflow"}
_equs = {}


# C-BIOS's definition files (work area, hooks, I/O ports): shared includes of the same kind as an .inc.
CBIOS_DEFS = {"cbios/src/hardware.asm", "cbios/src/systemvars.asm", "cbios/src/hooks.asm"}


def inc_equs(image, f):
    """the names an .inc file (or one of C-BIOS's definition files) defines with EQU; pasmo prints the file
    relative to the image's directory or ROOT"""
    if not f.endswith(".inc") and f not in CBIOS_DEFS:
        return set()
    for path in (os.path.join(ROOT, IMAGE_DIR.get(image, ""), f), os.path.join(ROOT, f)):
        if os.path.isfile(path):
            if path not in _equs:
                _equs[path] = {m.group(1) for m in map(EQU.match, open(path, errors="replace")) if m}
            return _equs[path]
    return set()


def cbios_own(f):
    """a C-BIOS source as pasmo names it inside the merged build: a bare file name (zerobas's carry their
    directory, basic/x.asm) of a file in cbios/src. Its unused names are C-BIOS's, as in C-BIOS's own build."""
    return "/" not in f and os.path.isfile(os.path.join(ROOT, "cbios", "src", f))


def auto_ok(k):
    """an unused-name warning nobody has to list: a generated import table's, an .inc file's EQU, or C-BIOS's own"""
    return k[2] == "unused" and (k[1] in GENERATED or k[3] in inc_equs(k[0], k[1]) or cbios_own(k[1]))


PASS3 = re.compile(r"^WARNING: Switching to 3 pass mode on line \d+ of file (\S+)$")


def log_path(image):
    return os.path.join(ROOT, "build", image + ".asmlog")


def warnings(image, text):
    """[(key or None, line)] for each distinct WARNING line; key None = can never be accepted."""
    out, seen = [], set()
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln.startswith("WARNING") or ln in seen:
            continue
        seen.add(ln)
        m = UNUSED.match(ln)
        if m:
            out.append(((image, m.group(2), "unused", m.group(1)), ln))
            continue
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
    return [ln for k, ln in ws if k is None or (k not in allow and not auto_ok(k))]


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
           "WARNING: Switching to 3 pass mode on line 9 of file equates.inc\n"
           "WARNING: Var BAR is never used on line 4 of file math-coeffs.inc\n")
    allow = {("main", "a.asm", "unused", "FOO"), ("main", "equates.inc", "3pass", "-")}
    arm("S1 an accepted log is clean", check({"main": log}, allow) == [])
    arm("S2 a new unused symbol is red", check({"main": log + "WARNING: Var NEW is never used on line 1 of file "
                                                           "a.asm\n"}, allow) != [])
    arm("S3 an odd-instruction warning is red even if its text were listed",
        check({"main": log + "WARNING: looks like a non existent instruction on line 5 of file a.asm\n"}, allow))
    arm("S4 a stale allow entry is red", check({"main": log}, allow | {("main", "a.asm", "unused", "GONE")}) != [])
    arm("S5 NEGATIVE: the same symbol in another image is not accepted",
        check({"disk": log.replace("math-coeffs", "x")}, allow) != [])
    arm("S6 a generated import table's unused symbol is accepted by file",
        unaccepted(warnings("main", log), allow) == [])
    arm("S7 line numbers do not matter", check({"main": log.replace("line 3", "line 300")}, allow) == [])
    print(f"asm_warnings selftest: {7 - len(fails)}/7 pass")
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
                if k and not auto_ok(k):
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
