#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Gate: no tracked file cites another file BY LINE NUMBER.

🧭 Joost 2026-12-05: "any line citation is a recipe for breakage". A `<file>.<ext>:<n>` rots
on the next edit above line n, silently: nothing fails, the sentence just starts pointing at
something else (a 2026-08-19 audit found 31 % of the line citations then in the tree still
correct; `check_todo_citations.py --fix` existed only to chase the drift). So a citation names
a file and a STABLE ANCHOR instead:

    asm / inc    the LABEL            basic/interp.asm `raise_error_hl`
    python       the def / class      tools/run_gates.py `main`
    markdown     the HEADING          docs/roadmap.md "Standing rules"
    todo item    the item FILE / id   todo/open/D-NOLINECITE.md
    anything     a commit-PINNED line `basic/main.asm@3f41291:620` (an `@<sha>` makes the
                 reference immutable -- the one allowed form for a line with no anchor)

RED = a line citation `<file>.<ext>:<n>` (or `:<n>-<m>`, or an `.ext#L<n>` link fragment)
where <file> names a tracked file of this repo, in a tracked file that is not exempt.

EXEMPT: `scratchpad/` and `todo/history/` (records: what was true when written),
`docs/TODO-done.md` (the frozen archive), any line carrying `NOT-A-CITATION` (a test vector or
format example), and a file name that is not a file of this repo (a citation of the
C-BIOS source is not ours to anchor). An f-string `f"{a}:{n}"` is not a citation: the
extension and the digits must both be typed in the text.

Usage:  python3 tools/check_line_citations.py            (gate; rc 1 = RED)
        python3 tools/check_line_citations.py --selftest  (rc 2 = instrument fault)
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                                                 # noqa: E402

NOCITE = "NOT-A-CITATION"
EXEMPT_PREFIX = ("scratchpad/", "todo/history/")
EXEMPT_FILES = ("docs/TODO-done.md",)
EXT = r"(?:asm|inc|py|md|txt|tcl|sh)"
# `x.asm@abc1234:5` never matches: after the extension the next char must be `:` or `#L`.
CITE = re.compile(r"(?<![\w@.-])((?:[\w.-]+/)*(?:[\w-]+\.%s|Makefile))"
                  r"(?::(\d+)(?:-(\d+))?|#L(\d+))(?![\w])" % EXT)


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(2)
    return [f for f in out.stdout.split("\n") if f]


def is_repo_file(spelled, files_by_base, files):
    """Does `spelled` (as written in a citation) name a file of this repo?"""
    s = spelled
    while s.startswith("../"):
        s = s[3:]
    if "/" not in s:
        return os.path.basename(s) in files_by_base
    return any(f == s or f.endswith("/" + s) for f in files)


def scan(files, root=ROOT):
    """-> [(file, lineno, citation)] for every non-exempt line citation of a repo file."""
    files = list(files)
    by_base = {os.path.basename(f) for f in files}
    out = []
    for f in files:
        if f.startswith(EXEMPT_PREFIX) or f in EXEMPT_FILES:
            continue
        try:
            text = open(os.path.join(root, f), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if ":" not in text and "#L" not in text:
            continue
        for n, line in enumerate(text.split("\n"), 1):
            if NOCITE in line:
                continue
            for m in CITE.finditer(line):
                pre = line[:m.start()]
                if pre and not pre[-1].isspace() and "://" in pre.rsplit(None, 1)[-1]:
                    continue                       # a URL path, not a repo path
                if is_repo_file(m.group(1), by_base, files):
                    out.append((f, n, m.group(0)))
    return out


def selftest():
    import shutil
    d = probe_tmp.tmp("linecite-selftest")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "docs"))
    os.makedirs(os.path.join(d, "scratchpad"))
    os.makedirs(os.path.join(d, "basic"))

    def put(rel, body):
        with open(os.path.join(d, rel), "w", encoding="utf-8") as fh:
            fh.write(body)

    put("basic/x.asm", "label:\n        ret\n")
    put("docs/red.md", "see basic/x.asm:2 for the return\n")                        # NOT-A-CITATION
    put("docs/range.md", "see basic/x.asm:1-2 and [x](../basic/x.asm#L2)\n")        # NOT-A-CITATION
    put("scratchpad/rec.md", "the record says basic/x.asm:2\n")                      # NOT-A-CITATION
    put("docs/pinned.md", "see basic/x.asm@abc1234:2 (pinned)\n")                    # NOT-A-CITATION
    put("docs/vector.md", "format is `basic/x.asm:2` " + NOCITE + "\n")              # NOT-A-CITATION
    put("docs/fstring.py", 'msg = f"{a}:{n}"\nrel = f"{rel}:{n}"\n')
    put("docs/anchor.md", "see basic/x.asm `label` and docs/red.md \"Heading\"\n")
    put("docs/external.md", "the C-BIOS util.asm:56 and src/main.asm:631 are not ours\n")   # NOT-A-CITATION
    put("docs/url.md", "https://example.org/x/basic/x.asm:2 is a URL\n")                    # NOT-A-CITATION
    put("docs/TODO-done.md", "archive basic/x.asm:2\n")                                      # NOT-A-CITATION
    files = ["basic/x.asm", "docs/red.md", "docs/range.md", "scratchpad/rec.md", "docs/pinned.md",
             "docs/vector.md", "docs/fstring.py", "docs/anchor.md", "docs/external.md", "docs/url.md",
             "docs/TODO-done.md"]
    got = scan(files, root=d)
    hit = {(f, c) for f, _, c in got}
    want = {("docs/red.md", "basic/x.asm:2"), ("docs/range.md", "basic/x.asm:1-2"),
            ("docs/range.md", "x.asm#L2")}
    # `[x](../basic/x.asm#L2)` is spelled with its directory: the citation text is the path part
    hit = {(f, c.split("/")[-1] if "#L" in c else c) for f, c in hit}
    arms = [
        ("A1 a planted `x.asm:2` in docs/ is RED", ("docs/red.md", "basic/x.asm:2") in hit),
        ("A2 a range `x.asm:1-2` is RED", ("docs/range.md", "basic/x.asm:1-2") in hit),
        ("A3 an `.asm#L2` link fragment is RED", ("docs/range.md", "x.asm#L2") in hit),
        ("A4 the same citation in scratchpad/ is skipped", not any(f.startswith("scratchpad/") for f, _ in hit)),
        ("A5 a commit-pinned `x.asm@abc1234:2` passes", not any(f == "docs/pinned.md" for f, _ in hit)),
        ("A6 a NOT-A-CITATION line passes", not any(f == "docs/vector.md" for f, _ in hit)),
        ("A7 an f-string `f\"{a}:{n}\"` passes", not any(f == "docs/fstring.py" for f, _ in hit)),
        ("A8 file + anchor passes", not any(f == "docs/anchor.md" for f, _ in hit)),
        ("A9 a file that is not in the repo (C-BIOS) passes", not any(f == "docs/external.md" for f, _ in hit)),
        ("A10 a URL path passes", not any(f == "docs/url.md" for f, _ in hit)),
        ("A11 docs/TODO-done.md (frozen archive) is exempt", not any(f == "docs/TODO-done.md" for f, _ in hit)),
        ("A12 exactly the three planted offences, nothing else", len(got) == 3),
    ]
    bad = [a for a, ok in arms if not ok]
    for a, ok in arms:
        print(f"  {'PASS' if ok else 'FAIL'}  {a}")
    if bad:
        print(f"selftest: {len(bad)} arm(s) FAILED -- instrument fault")
        return 2
    print(f"selftest: {len(arms)}/{len(arms)} arms pass")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if selftest():
        return 2
    found = scan(tracked())
    for f, n, c in found:
        print(f"{f}:{n} -> {c}")
    if found:
        print(f"🔴 {len(found)} line citation(s): cite the file + a label / def / heading, or a "
              f"commit-pinned <path>@<sha>:<n> (docs: tools/check_line_citations.py header)")
        return 1
    print("🟢 no line citations (scratchpad/, todo/history/, docs/TODO-done.md exempt)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
