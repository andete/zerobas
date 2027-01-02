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
    todo item    the item FILE / id   todo/done/D-NOLINECITE.md
    anything     a commit-PINNED line `basic/main.asm@3f41291:620` (an `@<sha>` makes the  NOT-A-CITATION
                 reference immutable -- the one allowed form for a line with no anchor)

RED = a line citation `<file>.<ext>:<n>` (or `:<n>-<m>`, or an `.ext#L<n>` link fragment)
where <file> names a tracked file of this repo, in a tracked file that is not exempt.
Two further shapes are caught, because a line number rots the same way when it is written
differently:

    a wrapped file name    `str-engine.asm`:988   "x.py":34   [init.asm](../init.asm):609   NOT-A-CITATION
    a bare fragment        `:470` in `ev_f`       `ev_f` (`:470`)       , :34   NOT-A-CITATION
                           a `:<n>` of two or more digits that is not glued to a word, in
                           markdown (any line) and in COMMENT text of .py .asm .inc .sh .tcl
                           and Makefile (a Python slice `[:12]`, a time `12:34`, a dict
                           `{a:12}`, an `ERR 5:20` and a pinned `@sha:120` are not matched)

PIN RULE: a pin must name the FULL repo-relative path, that path must exist at that commit, and the
line (or the end of the range) must not be past the end of the file there; RED otherwise. A bare
`arrays.asm@sha:n` is ambiguous (basic/ and overflow/ both hold one) and a pin whose line is past the end was
bound to the wrong file.

EXEMPT: `evidence/` and `todo/history/` (records: what was true when written),
`docs/archive/TODO-done.md` (the frozen archive), any line carrying `NOT-A-CITATION` (a test vector or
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
EXEMPT_PREFIX = ("evidence/", "todo/history/")
EXEMPT_FILES = ("docs/archive/TODO-done.md",)
EXT = r"(?:asm|inc|py|md|txt|tcl|sh)"
# `x.asm@abc1234:5` never matches  NOT-A-CITATION: after the extension the next char must be `:` or `#L`.
CITE = re.compile(r"(?<![\w@.-])((?:[\w.-]+/)*(?:[\w-]+\.%s|Makefile))"
                  r"(?::(\d+)(?:-(\d+))?|#L(\d+))(?![\w])" % EXT)


# a file name wrapped in a backtick / quote / link before the colon: `x.asm`:5  "x.py":5  [x.md](u):5  [x.md]:5
WRAPPED = re.compile(r"(?<![\w@.-])((?:[\w.-]+/)*(?:[\w-]+\.%s|Makefile))"
                     r"(?:[`\"']|\]\([^)\s]*\)|\])\s?:(\d+)(?:[-\u2013](\d+))?(?![\w])" % EXT)
# a bare `:<n>` (two or more digits) standing alone; `[:12]`, `12:34`, `{a:12}`, `x@sha:12` all have a glued char before
BARE = re.compile(r"(?<![\w.@#:/\]\[)$\"'])~?:(\d{2,5})(?:[-\u2013]\d+)?(?![\w:])")
COMMENT_EXT = (".py", ".asm", ".inc", ".sh", ".tcl")


def comment_text(f, text):
    """-> {lineno: comment text} for a code file (only comment and docstring text is scanned)."""
    out = {}
    lines = text.split("\n")
    if f.endswith(".py"):
        import io
        import tokenize
        try:
            for tok in tokenize.generate_tokens(io.StringIO(text).readline):
                if tok.type == tokenize.COMMENT:
                    out[tok.start[0]] = tok.string
                elif tok.type == tokenize.STRING and tok.string.lstrip("rbfuRBFU")[:3] in ('"""', "'''"):
                    for k, part in enumerate(tok.string.split("\n")):
                        out[tok.start[0] + k] = part
        except (tokenize.TokenError, IndentationError, SyntaxError):
            pass
        return out
    mark = "#" if (f.endswith((".sh", ".tcl")) or os.path.basename(f) == "Makefile") else ";"
    for n, line in enumerate(lines, 1):
        i = line.find(mark)
        if i >= 0:
            out[n] = line[i:]
    return out


# a commit pin: <path>@<sha>:<n> or :<n>-<m>
PIN = re.compile(r"(?<![\w@.-])((?:[\w.-]+/)*(?:[\w-]+\.%s|Makefile))@([0-9a-f]{7,40}):(\d+)(?:[-\u2013](\d+))?(?![\w])" % EXT)


def git_lookup(pairs):
    """{(sha, path): line count, or None when sha:path does not exist}, one cat-file process."""
    pairs = sorted(set(pairs))
    res = {}
    if not pairs:
        return res
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)
    out = proc.communicate(("".join(f"{s}:{p}\n" for s, p in pairs)).encode())[0]
    pos = 0
    for key in pairs:
        eol = out.index(b"\n", pos)
        head = out[pos:eol].decode().split()
        pos = eol + 1
        if len(head) == 3 and head[1] == "blob":
            size = int(head[2])
            blob = out[pos:pos + size]
            pos += size + 1
            res[key] = blob.count(b"\n") + (0 if blob.endswith(b"\n") or not blob else 1)
        else:
            res[key] = None
    return res


def check_pins(files, root=ROOT, lookup=git_lookup):
    """-> [(file, lineno, pin, why)] for every pin that does not resolve to a real line."""
    found = []
    for f in files:
        if f.startswith(EXEMPT_PREFIX) or f in EXEMPT_FILES:
            continue
        try:
            text = open(os.path.join(root, f), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if "@" not in text:
            continue
        for n, line in enumerate(text.split("\n"), 1):
            if NOCITE in line or "@" not in line:
                continue
            for m in PIN.finditer(line):
                found.append((f, n, m))
    res = lookup([(m.group(2), m.group(1)) for _, _, m in found])
    bad = []
    for f, n, m in found:
        path, sha = m.group(1), m.group(2)
        last = int(m.group(4) or m.group(3))
        if "/" not in path and path not in ("Makefile", "README.md", "TODO.md", "PROVENANCE.md", "MISSION.md", "LICENSE"):
            why = "a bare basename: name the full repo path"
        else:
            cnt = res.get((sha, path))
            if cnt is None:
                why = f"{path} does not exist at {sha} (or {sha} is not a commit)"
            elif last > cnt:
                why = f"line {last} is past the end ({cnt} lines) of {path} at {sha[:7]}"
            else:
                continue
        bad.append((f, n, m.group(0), why))
    return bad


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
        lines = text.split("\n")
        if f.endswith(".md"):
            bare_lines = {n: line for n, line in enumerate(lines, 1)}
        elif f.endswith(COMMENT_EXT) or os.path.basename(f) == "Makefile":
            bare_lines = comment_text(f, text)
        else:
            bare_lines = {}
        for n, line in enumerate(lines, 1):
            if NOCITE in line:
                continue
            for m in CITE.finditer(line):
                pre = line[:m.start()]
                if pre and not pre[-1].isspace() and "://" in pre.rsplit(None, 1)[-1]:
                    continue                       # a URL path, not a repo path
                if is_repo_file(m.group(1), by_base, files):
                    out.append((f, n, m.group(0)))
            for m in WRAPPED.finditer(line):
                pre = line[:m.start()]
                if pre and not pre[-1].isspace() and "://" in pre.rsplit(None, 1)[-1]:
                    continue
                if is_repo_file(m.group(1), by_base, files):
                    out.append((f, n, m.group(0)))
            btext = bare_lines.get(n)
            if btext:
                for m in BARE.finditer(btext):
                    out.append((f, n, m.group(0)))
    return out


def selftest():
    import shutil
    d = probe_tmp.tmp("linecite-selftest")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "docs", "archive"))
    os.makedirs(os.path.join(d, "evidence"))
    os.makedirs(os.path.join(d, "basic"))

    def put(rel, body):
        with open(os.path.join(d, rel), "w", encoding="utf-8") as fh:
            fh.write(body)

    put("basic/x.asm", "label:\n        ret\n")
    put("docs/red.md", "see basic/x.asm:2 for the return\n")                        # NOT-A-CITATION
    put("docs/range.md", "see basic/x.asm:1-2 and [x](../basic/x.asm#L2)\n")        # NOT-A-CITATION
    put("evidence/rec.md", "the record says basic/x.asm:2\n")                      # NOT-A-CITATION
    put("docs/pinned.md", "see basic/x.asm@abc1234:2 (pinned)\n")                    # NOT-A-CITATION
    put("docs/vector.md", "format is `basic/x.asm:2` " + NOCITE + "\n")              # NOT-A-CITATION
    put("docs/fstring.py", 'msg = f"{a}:{n}"\nrel = f"{rel}:{n}"\n')
    put("docs/anchor.md", "see basic/x.asm `label` and docs/red.md \"Heading\"\n")
    put("docs/external.md", "the C-BIOS util.asm:56 and src/main.asm:631 are not ours\n")   # NOT-A-CITATION
    put("docs/url.md", "https://example.org/x/basic/x.asm:2 is a URL\n")                    # NOT-A-CITATION
    put("docs/archive/TODO-done.md", "archive basic/x.asm:2\n")                                      # NOT-A-CITATION
    files = ["basic/x.asm", "docs/red.md", "docs/range.md", "evidence/rec.md", "docs/pinned.md",
             "docs/vector.md", "docs/fstring.py", "docs/anchor.md", "docs/external.md", "docs/url.md",
             "docs/archive/TODO-done.md"]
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
        ("A4 the same citation in evidence/ is skipped", not any(f.startswith("evidence/") for f, _ in hit)),
        ("A5 a commit-pinned `x.asm@abc1234:2` passes", not any(f == "docs/pinned.md" for f, _ in hit)),  # NOT-A-CITATION
        ("A6 a NOT-A-CITATION line passes", not any(f == "docs/vector.md" for f, _ in hit)),
        ("A7 an f-string `f\"{a}:{n}\"` passes", not any(f == "docs/fstring.py" for f, _ in hit)),
        ("A8 file + anchor passes", not any(f == "docs/anchor.md" for f, _ in hit)),
        ("A9 a file that is not in the repo (C-BIOS) passes", not any(f == "docs/external.md" for f, _ in hit)),
        ("A10 a URL path passes", not any(f == "docs/url.md" for f, _ in hit)),
        ("A11 docs/archive/TODO-done.md (frozen archive) is exempt", not any(f == "docs/archive/TODO-done.md" for f, _ in hit)),
        ("A12 exactly the three planted offences, nothing else", len(got) == 3),
    ]
    # the wrapped-file and bare-fragment shapes, each on its own file so an arm names its subject
    put("docs/w_tick.md", "see `x.asm`:2 here\n")                                            # NOT-A-CITATION
    put("docs/w_quote.md", 'see "x.asm":2 here\n')                                           # NOT-A-CITATION
    put("docs/w_link.md", "see [x.asm](../basic/x.asm):2 here\n")                           # NOT-A-CITATION
    put("docs/w_range.md", "see `basic/x.asm`:1-2 here\n")                                  # NOT-A-CITATION
    put("docs/b_md.md", "the site `:470` in `ev_f`, and :34\n")                             # NOT-A-CITATION
    put("docs/b_asm.asm", "        ret             ; :470 site keeps it\n        nop\n")   # NOT-A-CITATION
    put("docs/b_py.py", "x = 1  # see :470 for the rest\n")                                 # NOT-A-CITATION
    put("docs/b_doc.py", 'def f():\n    """the site at :470 matters"""\n    return 0\n')   # NOT-A-CITATION
    put("docs/b_mk.sh", "echo hi  # the :470 arm\n")                                        # NOT-A-CITATION
    put("docs/f_slice.py", "a = b[:12]\nd = {1:12}\nq = {'k':12}\ns = f\"{x}:{n}\"\n")
    put("docs/f_comment.py", "a = b[:12]  # a[:12] slice, a {k:12} dict, 12:34 time, ERR 5:20\n")
    put("docs/f_md.md", "at 12:34 the slice `a[:12]` and `{k:12}` and ERR 5:20 and `x.asm@abc1234:120`\n"  # NOT-A-CITATION
                        "a lone colon : and `:name` and `:<n>` and a one-digit :5\n")
    put("docs/f_marked.md", "the site `:470` here " + NOCITE + "\n")
    put("evidence/b_rec.md", "the record says `:470` and `x.asm`:2\n")                    # NOT-A-CITATION
    shapes = ["docs/w_tick.md", "docs/w_quote.md", "docs/w_link.md", "docs/w_range.md", "docs/b_md.md",
              "docs/b_asm.asm", "docs/b_py.py", "docs/b_doc.py", "docs/b_mk.sh", "docs/f_slice.py",
              "docs/f_comment.py", "docs/f_md.md", "docs/f_marked.md", "evidence/b_rec.md", "basic/x.asm"]
    got2 = {f for f, _, _ in scan(shapes, root=d)}
    arms += [
        ("B1 a backticked file then `:n` is RED", "docs/w_tick.md" in got2),
        ("B2 a double-quoted file then `:n` is RED", "docs/w_quote.md" in got2),
        ("B3 a markdown link then `:n` is RED", "docs/w_link.md" in got2),
        ("B4 a backticked path with a range is RED", "docs/w_range.md" in got2),
        ("B5 a bare `:470` / `, :34` in markdown is RED", "docs/b_md.md" in got2),
        ("B6 a bare `:470` in an asm comment is RED", "docs/b_asm.asm" in got2),
        ("B7 a bare `:470` in a python comment is RED", "docs/b_py.py" in got2),
        ("B8 a bare `:470` in a python docstring is RED", "docs/b_doc.py" in got2),
        ("B9 a bare `:470` in a shell comment is RED", "docs/b_mk.sh" in got2),
        ("B10 python code `b[:12]`, `{1:12}`, `{'k':12}`, f-string is green", "docs/f_slice.py" not in got2),
        ("B11 a comment holding a slice / dict / time / ERR n:m is green", "docs/f_comment.py" not in got2),
        ("B12 markdown time, slice, dict, ERR n:m, pinned @sha:n, lone colon is green", "docs/f_md.md" not in got2),
        ("B13 a NOT-A-CITATION bare line is green", "docs/f_marked.md" not in got2),
        ("B14 a bare fragment in evidence/ is exempt", "evidence/b_rec.md" not in got2),
    ]
    # the pin rule, against a fake object store
    put("docs/p_good.md", "see `basic/x.asm@abc1234:2` and `basic/x.asm@abc1234:1-2`\n")           # NOT-A-CITATION
    put("docs/p_past.md", "see `basic/x.asm@abc1234:99`\n")                                       # NOT-A-CITATION
    put("docs/p_bare.md", "see `x.asm@abc1234:2`\n")                                              # NOT-A-CITATION
    put("docs/p_nosha.md", "see `basic/x.asm@fffffff:2`\n")                                       # NOT-A-CITATION
    put("docs/p_nofile.md", "see `basic/y.asm@abc1234:2`\n")                                      # NOT-A-CITATION
    put("docs/p_marked.md", "see `x.asm@abc1234:2` " + NOCITE + "\n")  # NOT-A-CITATION
    store = {("abc1234", "basic/x.asm"): 2}
    look = lambda pairs: {k: store.get(k) for k in pairs}
    pf = ["docs/p_good.md", "docs/p_past.md", "docs/p_bare.md", "docs/p_nosha.md", "docs/p_nofile.md", "docs/p_marked.md"]
    pbad = {f for f, _, _, _ in check_pins(pf, root=d, lookup=look)}
    real = git_lookup([("deadbeef0000", "basic/main.asm")])
    arms += [
        ("P1 a pin with a full path, a real sha and a line inside the file is green", "docs/p_good.md" not in pbad),
        ("P2 a pin whose line is past the end of the file is RED", "docs/p_past.md" in pbad),
        ("P3 a pin naming a bare basename is RED", "docs/p_bare.md" in pbad),
        ("P4 a pin at a sha that does not exist is RED", "docs/p_nosha.md" in pbad),
        ("P5 a pin naming a path absent at that sha is RED", "docs/p_nofile.md" in pbad),
        ("P6 a NOT-A-CITATION pin line is skipped", "docs/p_marked.md" not in pbad),
        ("P7 the real object store answers None for an unknown commit", real == {("deadbeef0000", "basic/main.asm"): None}),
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
    files = tracked()
    found = scan(files)
    for f, n, c in found:
        print(f"{f}:{n} -> {c}")
    pins = check_pins(files)
    for f, n, c, why in pins:
        print(f"{f}:{n} -> {c}: {why}")
    found = found + pins
    if found:
        print(f"🔴 {len(found)} line citation(s): cite the file + a label / def / heading, or a "
              f"commit-pinned <path>@<sha>:<n> (docs: tools/check_line_citations.py header)")
        return 1
    print("🟢 no line citations (evidence/, todo/history/, docs/archive/TODO-done.md exempt)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
