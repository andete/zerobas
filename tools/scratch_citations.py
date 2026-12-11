#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""scratch_citations -- which tracked scratchpad/ files does something cite, and which does nothing.

A citation is a reference to a scratchpad/ path from a tracked file outside scratchpad/: a relative path
(../../scratchpad/X), a bare scratchpad/X, scratchpad/X@sha:line, a GitHub permalink .../blob/<sha>/scratchpad/X
(the form the shipped disk pages use), or a path built as join("scratchpad", "X"). A glob, a directory or a
%-format that stops at a prefix cites every file under that prefix.

The graph is followed to a fixed point: a cited scratchpad file that names another scratchpad file (a path, a
bare file name, a Python import of a scratchpad module) cites it too. A bare file name (g8_vdp_char8.py) in
any tracked file counts too, and so does a Python import of a scratchpad module from code that mentions
scratchpad at all (tools, tests, probes, Makefile, CI), because such code often holds the directory in a
variable.

The scan is deliberately generous: a mention that might be a citation counts as one, so an uncited file is one
that nothing names under any spelling the scan knows.

  scratch_citations.py [--report PATH] [--uncited PATH]

Writes the full report (default scratchpad/AE_scratch_citations.out) and the uncited paths, one per line
(default scratchpad/scratch_uncited.txt); prints the totals. Exit 0."""
import argparse
import fnmatch
import os
import re
import subprocess
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = "scratchpad/"
MAX_READ = 64 * 1024 * 1024

PATHRE = re.compile(r"scratchpad/([A-Za-z0-9_.+@:,=%{}*?\[\]$~-]*(?:/[A-Za-z0-9_.+@:,=%{}*?\[\]$~-]*)*)")
JOINRE = re.compile(r"""["']scratchpad["']\s*,\s*["']([^"']+)["']""")
TOKEN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*")
IMPORT = re.compile(r"^\s*(?:import\s+([A-Za-z0-9_, \t]+)|from\s+([A-Za-z0-9_]+)\s+import)", re.M)
CODE_OUTSIDE = re.compile(r"(^|/)(Makefile[^/]*|[^/]*\.(py|sh|mk|yml|yaml|cfg|toml|lua|tcl))$|^\.github/|^tools/|^tests/|^probes/")
GLOB = set("*?[{%$")


RANGE = re.compile(r"^(.*?)(\d+)\.\.(\d+)(\.[A-Za-z0-9]+)$")
HISTORY = re.compile(r"^(docs/TODO-done\.md|todo/history/)")


def pin_history(listfile):
    """A Markdown link to one of the listed files, or a bare `scratchpad/X` path, becomes a link to the file at
    its last commit (disk_docs_links' permalink), so it keeps resolving once the file leaves the tree. A bare
    file name is prose and is left as written."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from disk_docs_links import permalink
    listed = {ln.strip() for ln in open(os.path.join(ROOT, listfile)) if ln.strip()}
    pages = [p for p in git_files() if HISTORY.match(p)]
    link = re.compile(r"\[([^\]\n]*)\]\(((?:\.\./)*)(scratchpad/[A-Za-z0-9_.\-/]+)([#)][^)\s]*\)?)")
    bare = re.compile(r"(`?)(?<![/\w.\-])(?:\.\./)*(scratchpad/[A-Za-z0-9_.\-/]+)(`?)")
    total = 0
    for page in pages:
        with open(os.path.join(ROOT, page), encoding="utf-8") as f:
            text = f.read()             # read() is latin-1, good for finding paths, not for rewriting
        n = 0

        def on_link(m):
            nonlocal n
            path = m.group(3)
            if path not in listed:
                return m.group(0)
            n += 1
            label = m.group(1).replace(path, os.path.basename(path))
            return f"[{label}]({permalink(path)}{m.group(4)[:-1] if m.group(4) != ')' else ''})"

        def on_bare(m):
            nonlocal n
            path = m.group(2).rstrip(".")
            if path not in listed:
                return m.group(0)
            n += 1
            tail = m.group(2)[len(path):]
            return f"[`{os.path.basename(path)}`]({permalink(path)}){tail}"

        out = []
        for piece in re.split(r"(\[[^\]\n]*\]\([^)\s]*\))", text):
            if piece.startswith("[") and "](" in piece:
                out.append(link.sub(on_link, piece))
            else:
                out.append(bare.sub(on_bare, piece))
        if n:
            open(os.path.join(ROOT, page), "w", encoding="utf-8").write("".join(out))
            print(f"{page}: {n} citation(s) pinned")
            total += n
    print(f"pin-history: {total} citation(s) pinned")
    return 0


def git_files():
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8", "surrogateescape").split("\0") if p]


def read(path):
    full = os.path.join(ROOT, path)
    try:
        if os.path.islink(full) or os.path.getsize(full) > MAX_READ:
            return ""
        with open(full, "rb") as f:
            return f.read().decode("latin-1")
    except OSError:
        return ""


class Index:
    def __init__(self, scratch):
        self.scratch = sorted(scratch)
        self.unscoped = set()
        self.set = set(scratch)
        self.by_base = defaultdict(list)
        self.by_stem = defaultdict(list)
        for p in self.scratch:
            b = os.path.basename(p)
            self.by_base[b].append(p)
            if b.endswith(".py"):
                self.by_stem[b[:-3]].append(p)

    def prefix(self, pre):
        return [p for p in self.scratch if p.startswith(pre)]

    def resolve(self, cand, nxt):
        """Files a scratchpad/ path candidate names; cand is the text after 'scratchpad/'."""
        hits = set()
        if not cand.strip(".,:;-"):
            return hits  # the bare directory name is not a file
        variants = {cand}
        for sep in "@:,=":
            variants |= {v.split(sep)[0] for v in list(variants)}
        for v in list(variants):
            variants.add(v.rstrip(".,:;-"))
        for v in variants:
            if not v:
                continue
            full = SP + v
            if full in self.set:
                hits.add(full)
            if v.endswith("/") or any(c in v for c in GLOB) or (nxt and nxt in GLOB):
                cut = min([i for i, c in enumerate(v) if c in GLOB] or [len(v)])
                pat = re.sub(r"%[-0-9.]*[sdx]|\{[^}]*\}|\$\w+|\$\{[^}]*\}", "*", v)
                pat = pat + ("*" if nxt in GLOB and not any(c in pat for c in "*?[") else "")
                literal = re.sub(r"[*?\[\]]", "", pat)
                if cut == 0 and len(literal) < 6:
                    # a pattern such as scratchpad/*.out describes a class of files, not a citation of any
                    self.unscoped.add(SP + v + (nxt if nxt in GLOB else ""))
                    continue
                hits.update(p for p in self.prefix(SP + v[:cut]) if fnmatch.fnmatchcase(p, SP + pat))
        if not hits and cand:
            base = cand.rstrip(".,:;-")
            d = SP + base + "/"
            hits.update(self.prefix(d))
        if not hits:
            # a partial name such as a build tag followed by a suffix: keep everything it could begin
            stem = re.split(r"[@:,=]", cand)[0].rstrip(".,:;-")
            if stem:
                hits.update(p for p in self.scratch if p.startswith(SP + stem) and len(stem) >= 6)
        return hits


def path_refs(text, idx):
    hits = set()
    for m in PATHRE.finditer(text):
        nxt = text[m.end():m.end() + 1]
        hits |= idx.resolve(m.group(1), nxt)
        r = RANGE.match(m.group(1).rstrip(".,:"))
        if r:                               # `x_run1..4.out` names x_run1.out .. x_run4.out
            for k in range(int(r.group(2)), int(r.group(3)) + 1):
                hits |= idx.resolve(f"{r.group(1)}{k}{r.group(4)}", "")
    for m in JOINRE.finditer(text):
        hits |= idx.resolve(m.group(1), "")
    return hits


def loose_refs(text, idx, imports=True):
    """Bare file names, and Python imports when asked, that name a scratchpad file."""
    hits = set()
    for tok in set(TOKEN.findall(text)):
        for t in {tok, tok.rstrip(".-+")}:
            if t in idx.by_base:
                hits.update(idx.by_base[t])
    for m in IMPORT.finditer(text) if imports else ():
        names = m.group(1).split(",") if m.group(1) else [m.group(2)]
        for n in names:
            n = n.strip().split(" ")[0]
            hits.update(idx.by_stem.get(n, ()))
    return hits


def sizes(paths):
    return sum(os.path.getsize(os.path.join(ROOT, p)) for p in paths if os.path.isfile(os.path.join(ROOT, p)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", default="scratchpad/AE_scratch_citations.out")
    ap.add_argument("--uncited", default="scratchpad/scratch_uncited.txt")
    ap.add_argument("--history-pins", action="store_true",
                    help="the done list and todo/history/ keep no file: they cite by permalink instead")
    ap.add_argument("--pin-history", metavar="LIST",
                    help="rewrite the history's path citations of the files in LIST into commit permalinks, then stop")
    a = ap.parse_args()

    if a.pin_history:
        return pin_history(a.pin_history)
    files = git_files()
    # this tool's own outputs list files; they cite nothing
    own = {a.report, a.uncited, ap.get_default("report"), ap.get_default("uncited"),
           "scratchpad/AE_scratch_archive.out", "scratchpad/scratch_archive.txt"}
    scratch = [p for p in files if p.startswith(SP) and p not in own]
    outside = [p for p in files if not p.startswith(SP)]
    history = [p for p in outside if HISTORY.match(p)]
    if a.history_pins:
        outside = [p for p in outside if not HISTORY.match(p)]
    idx = Index(scratch)

    direct = {}
    for p in outside:
        text = read(p)
        found = path_refs(text, idx) if "scratchpad" in text else set()
        found |= loose_refs(text, idx, CODE_OUTSIDE.search(p) is not None and "scratchpad" in text)
        for s in found:
            direct.setdefault(s, set()).add(p)

    cited = set(direct)
    via = {}
    work = list(cited)
    while work:
        p = work.pop()
        text = read(p)
        if not text:
            continue
        found = path_refs(text, idx) | loose_refs(text, idx)
        for s in found:
            if s not in cited:
                cited.add(s)
                via[s] = p
                work.append(s)

    trans = cited - set(direct)
    uncited = sorted(set(scratch) - cited)
    rows = [
        ("tracked scratchpad files", scratch),
        ("cited directly", sorted(direct)),
        ("cited transitively", sorted(trans)),
        ("uncited", uncited),
    ]
    lines = []
    for name, paths in rows:
        lines.append(f"{name:28s} {len(paths):6d} files {sizes(paths):13d} bytes ({sizes(paths) / 1048576:8.2f} MB)")
    summary = "\n".join(lines)

    with open(os.path.join(ROOT, a.report), "w", encoding="utf-8") as f:
        f.write("scratch_citations: the citation graph of tracked scratchpad/ files\n\n")
        f.write(summary + "\n\n")
        f.write(f"outside files tracked: {len(outside)}\n")
        f.write(f"patterns with no literal start, not counted as citations: {', '.join(sorted(idx.unscoped)) or 'none'}\n\n")
        f.write(f"== uncited ({len(uncited)}) ==\n")
        f.writelines(p + "\n" for p in uncited)
        f.write(f"\n== cited transitively ({len(trans)}), with the cited file that names each ==\n")
        f.writelines(f"{p}  <- {via[p]}\n" for p in sorted(trans))
        f.write(f"\n== cited directly ({len(direct)}), with the first citing file ==\n")
        f.writelines(f"{p}  <- {sorted(direct[p])[0]}\n" for p in sorted(direct))
    with open(os.path.join(ROOT, a.uncited), "w", encoding="utf-8") as f:
        f.writelines(p + "\n" for p in uncited)
    if a.history_pins:
        # the uncited files the history still names: those lines need a permalink before the file leaves
        named = {}
        for h in history:
            text = read(h)
            for s in path_refs(text, idx) | loose_refs(text, idx, False):
                if s in uncited:
                    named.setdefault(s, set()).add(h)
        with open(os.path.join(ROOT, a.report), "a", encoding="utf-8") as f:
            f.write(f"\n== uncited, but named by the history ({len(named)}): pin those citations first ==\n")
            f.writelines(f"{p}  <- {', '.join(sorted(named[p]))}\n" for p in sorted(named))
        print(f"uncited but named by the history: {len(named)} files")
    print(summary)
    print(f"report: {a.report}; uncited list: {a.uncited}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
