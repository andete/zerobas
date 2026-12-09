#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""D-FILESIZE (Joost, 2026-10-23: "set up 1 and 2 with a 1 MB limit") -- no file over
1 MiB goes into the repository unless tools/large-files-allow.txt names it.

0b417fb3 pushed a 21 MB probe log (an uncapped breakpoint's output) to the PUBLIC repo;
d0a6fb6e trimmed it, the history keeps it. Nothing stopped it: the gates ran with the
file staged and passed. Two layers now, one script:

  --staged   the pre-commit hook (tools/git-hooks/pre-commit): every file the commit
             adds or changes, at its STAGED size
  (default)  the gate (`make size-check`, in the static tier): every tracked file, at
             its size in the index -- catches a clone without the hook
  --selftest the check bites: a planted oversized entry is refused, an allowlisted one
             passes, and the real allowlist names only files that exist

📂 ONE FILE PER ITEM (2026-11-23): TODO.md is now the roadmap's skeleton and keeps its
allowlist entry; its items, todo/open/*.md and todo/done/*.md, are NOT allowlisted and
sit under the plain 1 MiB limit like any other file (an allowlisted path exempts only
itself, never a directory beside it).

Sizes come from git's own objects (`git cat-file`), not the working tree: the commit
carries what is staged, whatever the file on disk says now.

LINES (Joost 2026-12-05: "a source file with more then 1000 lines (comments included) is
poor form"): no .asm / .inc / .py file outside scratchpad/ over 1,000 lines unless
tools/long-files-allow.txt names it, and a named file may not grow past its own `max=`.
An entry whose file is back under the limit, or gone, is reported too. ADVISORY since Joost
2026-12-09: reported, never refused -- a line count is a proxy; ROM bytes and pinned
addresses are the real constraint, and the assembler and the pad checks enforce those.
"""
import os
import subprocess
import sys

LIMIT = 1 << 20     # 1 MiB
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOW = os.path.join(ROOT, "tools", "large-files-allow.txt")
LINE_LIMIT = 1000
LONG_ALLOW = os.path.join(ROOT, "tools", "long-files-allow.txt")
SOURCE_EXT = (".asm", ".inc", ".py")


def git(*args, inp=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=inp, capture_output=True,
                          text=True, check=True).stdout


def allowlist(path=ALLOW):
    """{path: cap} from `path  [max=BYTES]  reason` lines (# comments and blank lines
    skipped). No `max=` is no cap at all; a cap is the file's own, higher limit."""
    out = {}
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, rest = line.partition(" ")
            tok = rest.split()
            out[name] = int(tok[0][4:]) if tok and tok[0].startswith("max=") else None
    return out


def index_entries(staged_only):
    """(path, blob) for every index entry, or only those the commit adds / changes."""
    want = None
    if staged_only:
        want = set(git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split("\0")) - {""}
    out = []
    for rec in git("ls-files", "-s", "-z").split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, blob, _stage = meta.split()
        if mode == "160000":            # a submodule: no blob of ours
            continue
        if want is None or path in want:
            out.append((path, blob))
    return out


def sizes(entries):
    """blob sizes in one `cat-file --batch-check` round trip."""
    if not entries:
        return {}
    res = git("cat-file", "--batch-check=%(objectname) %(objectsize)",
              inp="".join(b + "\n" for _, b in entries))
    by_blob = dict(l.split() for l in res.splitlines() if l)
    return {p: int(by_blob[b]) for p, b in entries}


def offenders(path_sizes, allow):
    def cap(p):
        if p not in allow:
            return LIMIT
        return allow[p] if allow[p] is not None else float("inf")
    return sorted((s, p) for p, s in path_sizes.items() if s > max(LIMIT, cap(p)))


def is_source(p):
    return p.endswith(SOURCE_EXT) and not p.startswith("scratchpad/")


def line_counts(entries):
    """newline counts of the source blobs, in one `cat-file --batch` round trip."""
    entries = [(p, b) for p, b in entries if is_source(p)]
    if not entries:
        return {}
    raw = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, check=True, capture_output=True,
                         input="".join(b + "\n" for _, b in entries).encode()).stdout
    counts, pos = {}, 0
    for p, _ in entries:
        nl = raw.index(b"\n", pos)
        size = int(raw[pos:nl].split()[2])
        counts[p] = raw.count(b"\n", nl + 1, nl + 1 + size)
        pos = nl + 1 + size + 1
    return counts


def long_offenders(counts, allow, tracked=None):
    """messages: a source file over the limit and not named, a named file over its own cap, and (when
    `tracked` is given) a stale entry -- its file gone or back under the limit."""
    out = []
    for p, n in sorted(counts.items()):
        cap = allow.get(p, LINE_LIMIT) or LINE_LIMIT
        if n > max(cap, LINE_LIMIT):
            out.append(f"{p}: {n} lines, over {'its own max=' + str(cap) if p in allow else LINE_LIMIT}")
    if tracked is not None:
        for p in sorted(allow):
            if p not in tracked:
                out.append(f"{p}: named in the list but not tracked -- drop the entry")
            elif p in counts and counts[p] <= LINE_LIMIT:
                out.append(f"{p}: {counts[p]} lines, under the limit -- drop the entry")
    return out


def selftest():
    fails = []
    if long_offenders({"basic/x.asm": 1001}, {}) != ["basic/x.asm: 1001 lines, over 1000"]:
        fails.append("a new source file over 1,000 lines is not refused")
    if long_offenders({"basic/x.asm": 1000, "scratchpad/y.py": 1}, {}):
        fails.append("a source file at exactly 1,000 lines is refused")
    if long_offenders({"basic/x.asm": 1500}, {"basic/x.asm": 1500}):
        fails.append("a named file at its own cap is refused")
    if long_offenders({"basic/x.asm": 1501}, {"basic/x.asm": 1500}) != [
            "basic/x.asm: 1501 lines, over its own max=1500"]:
        fails.append("a named file that grew past its cap is not refused")
    if not long_offenders({"basic/x.asm": 900}, {"basic/x.asm": 1500}, tracked={"basic/x.asm"}):
        fails.append("a stale entry (file back under the limit) is not refused")
    if is_source("scratchpad/big.py") or not is_source("disk/kernel.asm"):
        fails.append("the source filter is wrong")
    tracked_long = set(git("ls-files", "-z").split("\0"))
    gone_long = [p for p in allowlist(LONG_ALLOW) if p not in tracked_long]
    if gone_long:
        fails.append(f"the line list names untracked files: {gone_long}")
    big, small = LIMIT + 1, LIMIT
    if offenders({"scratchpad/x.out": big}, {}) != [(big, "scratchpad/x.out")]:
        fails.append("a planted file one byte over the limit is not refused")
    if offenders({"scratchpad/x.out": small}, {}):
        fails.append("a file exactly at the limit is refused")
    if offenders({"docs/x.md": big}, {"docs/x.md": None}):
        fails.append("an allowlisted, uncapped file is refused")
    if offenders({"TODO.md": 2 * LIMIT}, {"TODO.md": 3 * LIMIT}):
        fails.append("an allowlisted file under its own cap is refused")
    if offenders({"TODO.md": 3 * LIMIT + 1}, {"TODO.md": 3 * LIMIT}) != [(3 * LIMIT + 1, "TODO.md")]:
        fails.append("an allowlisted file over its own cap is not refused")
    if offenders({"todo/open/D-X.md": big, "todo/done/D-Y.md": small, "TODO.md": big},
                 {"TODO.md": 3 * LIMIT}) != [(big, "todo/open/D-X.md")]:
        fails.append("an item file over the plain limit is not refused (or TODO.md's cap leaks to todo/)")
    tracked = set(git("ls-files", "-z").split("\0"))
    gone = [p for p in allowlist() if p not in tracked]
    if gone:
        fails.append(f"the allowlist names untracked files: {gone}")
    for f in fails:
        print("SELFTEST FAIL:", f)
    print("size-check selftest:", "FAIL" if fails else "PASS (14 arms)")
    return 1 if fails else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    staged = "--staged" in sys.argv
    allow = allowlist()
    entries = index_entries(staged)
    ps = sizes(entries)
    bad = offenders(ps, allow)
    long_allow = allowlist(LONG_ALLOW)
    tracked = None if staged else {p for p, _ in entries}
    long_bad = long_offenders(line_counts(entries), long_allow, tracked)
    if long_bad:                    # advisory: the ROM's bytes and pins are the real limit, checked elsewhere
        print(f"ADVISORY (not a refusal): {len(long_bad)} source file(s) against the {LINE_LIMIT}-line guide "
              "(tools/long-files-allow.txt):")
        for m in long_bad:
            print("  " + m)
        print("Split a file at its own section boundaries when that reads better; never trim lines to fit.")
    what = "staged file(s)" if staged else "tracked file(s)"
    if bad:
        print(f"REFUSED: {len(bad)} {what} over {LIMIT // 1024} KiB "
              f"(tools/large-files-allow.txt names the exceptions):")
        for s, p in bad:
            print(f"  {s / 1048576:6.1f} MiB  {p}")
        print("Trim a log to its meaningful head; a probe's breakpoint handlers each need a cap.")
        return 1
    print(f"size-check: {len(ps)} {what}, none over {LIMIT // 1024} KiB "
          f"outside the allowlist ({len(allow)} entr{'y' if len(allow) == 1 else 'ies'}); "
          f"{len(long_allow)} source files listed over {LINE_LIMIT} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
