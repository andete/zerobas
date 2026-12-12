#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_doc_links -- every relative markdown link in a tracked .md file resolves the way GitHub renders it.

A renderer resolves `[text](target)` from the directory of the file that holds it. Pages written from the repo
root (a spec naming a run file as `scratchpad/<name>`, an item that lived in the one-file TODO before the split)
render as dead links. This gate walks every tracked .md file except under evidence/ (frozen bytes, never
rewritten) and refuses a link whose target is not a file or directory in the working tree.

What counts as a link: an inline link or image `[..](target)` outside fenced blocks and code spans. Skipped: a
placeholder target containing `<`, a target with a URL scheme (so a commit permalink, which disk/docs/ uses for everything outside disk/, is skipped;
see tools/disk_docs_links.py), `mailto:`, and a bare `#anchor`. Before the test the `#fragment`, `?query`, a
line-number suffix (a colon and a number or a range) are stripped and the rest is URL-decoded. A target starting with `/` is read from
the repo root, as GitHub does.

  (default) / --check   list every broken link as `file:line: target`; exit 1 if any
  --fix                 rewrite a broken link whose target resolves under exactly one other reading: from the
                        repo root, or with some leading `../` removed or added. Two readings that name
                        different files are ambiguous and left alone (reported). Exit 1 if any remain
  --selftest            run the checker over a synthetic tree

tools/doc-links-allow.txt (optional) pins links that must stay broken, one `file: target  # reason` per line;
an entry that no longer matches a broken link is refused as stale.
Exit 0 clean, 1 broken links or stale pins, 2 usage."""
import os
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)

FROZEN = ("evidence/",)
ALLOW = os.path.join("tools", "doc-links-allow.txt")
LINK = re.compile(r"!?\[(?:[^\[\]\n]|\[[^\]\n]*\])*\]\(\s*<?([^)>\s]+)")
SCHEME = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:(?!\d+(?:-\d+)?$)|#)")
FENCE = re.compile(r"^\s{0,3}(```+|~~~+)")
SPAN = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)", re.S)


def mask(text):
    """text with fenced blocks and code spans blanked, newlines kept so line numbers hold"""
    out, fence = [], None
    for ln in text.split("\n"):
        m = FENCE.match(ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and ln.strip() == m.group(1):
                fence = None
            out.append(" " * len(ln))
        elif m:
            fence = m.group(1)
            out.append(" " * len(ln))
        else:
            out.append(ln)
    body = "\n".join(out)
    return SPAN.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), body)


def split(target):
    """(path, rest): the filesystem part of a link target, and the fragment/query/line suffix left on it"""
    path, rest = target, ""
    for sep in "#?":
        i = path.find(sep)
        if i >= 0:
            path, rest = path[:i], path[i:] + rest
    m = re.search(r":\d+(?:-\d+)?$", path)
    if m:
        path, rest = path[:m.start()], m.group(0) + rest
    return unquote(path), rest


def links(text):
    """(line, start, end, target) of every checkable link; start..end spans the target text"""
    body = mask(text)
    for m in LINK.finditer(body):
        t = m.group(1)
        if SCHEME.match(t) or "<" in t:   # a URL, an anchor, or a placeholder like `<line>`
            continue
        yield body.count("\n", 0, m.start(1)) + 1, m.start(1), m.end(1), t


def resolve(root, rel_file, path):
    if path == "":
        return None
    base = root if path.startswith("/") else os.path.join(root, os.path.dirname(rel_file))
    return os.path.normpath(os.path.join(base, path.lstrip("/") if path.startswith("/") else path))


def exists(root, rel_file, path):
    """A link resolves when its target is inside the repository and present; one that leaves the repository is
    dead on GitHub even if a sibling checkout on this machine happens to hold the file."""
    p = resolve(root, rel_file, path)
    return p is None or ((p == root or p.startswith(root + os.sep)) and os.path.exists(p))


def candidates(root, rel_file, path):
    """the distinct real files a broken path names under another reading: from the root, with k leading `../`
    removed, with k extra `../` added"""
    reads = [path]
    p = path
    while p.startswith("../"):
        p = p[3:]
        reads.append(p)
    reads += ["../" * k + path for k in (1, 2, 3)]
    found = {}
    for r in reads:
        for base in (os.path.join(root, os.path.dirname(rel_file)), root):
            cand = os.path.normpath(os.path.join(base, r))
            if cand != os.path.normpath(os.path.join(root, os.path.dirname(rel_file), path)) \
               and cand.startswith(root + os.sep) and os.path.exists(cand):
                found[cand] = 1
    return sorted(found)


def tracked(root):
    r = subprocess.run(omsx_preflight.guarded(["git", "-C", root, "ls-files", "-z", "*.md"]),
                       capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit("git ls-files failed: " + r.stderr.strip())
    return sorted(f for f in r.stdout.split("\0") if f and not f.startswith(FROZEN))


def scan(root, files, fix=False):
    """(broken, fixed, ambiguous): broken = [(file, line, target)] still broken after any fix"""
    broken, fixed, ambiguous = [], 0, 0
    for f in files:
        full = os.path.join(root, f)
        if not os.path.isfile(full):
            continue
        text = open(full, encoding="utf-8", errors="surrogateescape").read()
        edits = []
        for line, s, e, t in links(text):
            path, rest = split(t)
            if exists(root, f, path):
                continue
            c = candidates(root, f, path) if fix else []
            if len(c) == 1:
                new = os.path.relpath(c[0], os.path.join(root, os.path.dirname(f)))
                if c[0].endswith(os.sep) or os.path.isdir(c[0]):
                    new = new.rstrip("/")
                edits.append((s, e, new.replace(" ", "%20") + rest))
                fixed += 1
                continue
            if len(c) > 1:
                ambiguous += 1
            broken.append((f, line, t))
        if edits:
            for s, e, new in sorted(edits, reverse=True):
                text = text[:s] + new + text[e:]
            open(full, "w", encoding="utf-8", errors="surrogateescape").write(text)
    return broken, fixed, ambiguous


def read_allow(root):
    out = {}
    p = os.path.join(root, ALLOW)
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            ln = ln.split("  #")[0].strip()
            if ln and not ln.startswith("#"):
                f, _, t = ln.partition(": ")
                out[(f.strip(), t.strip())] = 1
    return out


def run(root, fix=False, quiet=False):
    files = tracked(root)
    broken, fixed, amb = scan(root, files, fix)
    allow = read_allow(root)
    hit = {(f, t) for f, _, t in broken}
    live = [b for b in broken if (b[0], b[2]) not in allow]
    stale = sorted(k for k in allow if k not in hit)
    if not quiet:
        for f, n, t in live:
            print(f"{f}:{n}: {t}")
        for f, t in stale:
            print(f"STALE pin in {ALLOW}: {f}: {t}")
        if fix:
            print(f"check_doc_links: fixed {fixed}, {amb} ambiguous")
        print(f"check_doc_links: {len(live)} broken link(s), {len(broken) - len(live)} pinned, "
              f"{len(stale)} stale pin(s), {len(files)} file(s)")
    return 1 if live or stale else 0


def selftest():
    import probe_tmp
    root = os.path.realpath(probe_tmp.tmp("doclinks_selftest"))
    files = {
        "a/real.md": "x\n",
        "top.md": "x\n",
        "docs/d/other.md": "x\n",
        "docs/d/deep/f.md": "x\n",
        "docs/rootrel.md": "[r](a/real.md) [ok](d/other.md) [sfx](a/real.md:12) [rng](a/real.md:3-9#h)\n",
        "docs/good.md": "[g](d/other.md#frag) ![i](d/other.md)\n",
        "docs/ambig.md": "[x](top.md) [y](a/real.md)\n",
        "docs/code.md": "`[c](nothere.md)`\n```\n[f](nothere.md)\n```\n~~~\n[t](nothere.md)\n~~~\n"
                        "[a](#anchor) [u](https://x.org/nothere.md) [m](mailto:a@b) \n",
        "docs/dead.md": "[d](nowhere/at-all.md)\n",
        "docs/afterfence.md": "```\nsome fenced text here\n```\n[r](a/real.md) `code` [s](a/real.md)\n",
    }
    for rel, body in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        open(os.path.join(root, rel), "w").write(body)
    # ambiguous: `x.md` resolves from the root and from one `../` up, to different files
    os.makedirs(os.path.join(root, "docs", "x"), exist_ok=True)
    open(os.path.join(root, "x.md"), "w").write("x\n")
    open(os.path.join(root, "docs", "x.md"), "w").write("x\n")
    open(os.path.join(root, "docs", "d", "amb.md"), "w").write("[z](x.md)\n")
    bad = []

    def arm(name, ok):
        if not ok:
            bad.append(name)
        print(("ok   " if ok else "FAIL ") + name)

    fs = sorted(files) + ["x.md", "docs/x.md", "docs/d/amb.md"]
    broken, _, _ = scan(root, fs)
    names = {(f, t) for f, _, t in broken}
    arm("root-relative link is reported", ("docs/rootrel.md", "a/real.md") in names)
    arm("already-correct link is not reported", not any(f == "docs/good.md" for f, _ in names))
    arm("`:12` suffix stripped", ("docs/rootrel.md", "a/real.md:12") in names and
        exists(root, "top.md", "top.md"))
    outside = os.path.join(os.path.dirname(root), os.path.basename(root) + "-sibling.md")
    open(outside, "w").write("x\n")
    arm("a link that leaves the repository is broken even when the file exists there",
        not exists(root, "top.md", "../" + os.path.basename(outside)))
    os.unlink(outside)
    arm("code span, fence, anchor, scheme ignored", not any(f == "docs/code.md" for f, _ in names))
    arm("line numbers survive masking", [b[1] for b in broken if b[0] == "docs/code.md"] == [])
    broken, fixed, amb = scan(root, fs, fix=True)
    text = open(os.path.join(root, "docs/rootrel.md")).read()
    arm("--fix: root-relative becomes file-relative", "[r](../a/real.md)" in text)
    arm("--fix: suffix kept", "(../a/real.md:12)" in text and "(../a/real.md:3-9#h)" in text)
    arm("--fix: already-correct untouched", open(os.path.join(root, "docs/good.md")).read() == files["docs/good.md"])
    arm("--fix: ambiguous left broken", ("docs/d/amb.md", "x.md") in {(f, t) for f, _, t in broken} and amb >= 1)
    arm("--fix: dead link left broken", ("docs/dead.md", "nowhere/at-all.md") in {(f, t) for f, _, t in broken})
    arm("--fix: offsets hold after a fence",
        open(os.path.join(root, "docs/afterfence.md")).read() ==
        "```\nsome fenced text here\n```\n[r](../a/real.md) `code` [s](../a/real.md)\n")
    arm("--fix: code untouched", open(os.path.join(root, "docs/code.md")).read() == files["docs/code.md"])
    import shutil
    shutil.rmtree(root, ignore_errors=True)
    print("selftest:", "FAIL " + ", ".join(bad) if bad else "all arms ok")
    return 1 if bad else 0


def main(argv):
    if argv == ["--selftest"]:
        return selftest()
    if argv not in ([], ["--check"], ["--fix"]):
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return 2
    return run(ROOT, fix=argv == ["--fix"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
