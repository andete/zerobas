#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""disk_docs_links -- the links of the disk ROM's shipped documentation (disk/docs/).

disk/docs/ ships with the disk ROM, without the rest of this repository, so a page may link by relative path
only to files inside disk/. Anything else it cites -- evidence in scratchpad/, the keyword pages, the archived
notebooks -- is a commit permalink: https://github.com/andete/zerobas/blob/<commit>/<path>, pinned at the last
commit that changed the file, so the link shows the file as it was when the page cited it.

  (default) / --check   refuse: a relative link that does not resolve; a relative link that leaves disk/; a
                        permalink whose commit does not hold the file; a permalink whose file has changed since
                        its commit (stale: re-read the evidence, then --refresh).
  --pin                 rewrite every relative link that leaves disk/ into a permalink.
  --refresh             re-pin the stale permalinks at the file's latest commit.

A permalink whose path no longer exists in the working tree (the file was moved, renamed or archived after the
commit) is frozen: still valid while its commit holds the file, never stale, and --refresh leaves it alone.

Exit 0 clean, 1 refusals (listed), 2 usage."""
import argparse
import functools
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = "disk/docs"
REPO_URL = "https://github.com/andete/zerobas"
LINK = re.compile(r"(\]\()([^)\s#]+)(#[^)\s]*)?(\))")
PERMA = re.compile(re.escape(REPO_URL) + r"/(blob|tree)/([0-9a-f]{7,40})/([^)\s#]+)")


def git(*args, check=True):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, check=check).stdout.strip()


def pages():
    for dp, _, fs in os.walk(os.path.join(ROOT, DOCS)):
        for f in sorted(fs):
            if f.endswith(".md"):
                yield os.path.relpath(os.path.join(dp, f), ROOT)


@functools.lru_cache(maxsize=None)
def last_commit(path):
    return git("log", "-1", "--format=%h", "--abbrev=12", "--", path)


def permalink(path, sha=None):
    kind = "tree" if os.path.isdir(os.path.join(ROOT, path)) else "blob"
    return f"{REPO_URL}/{kind}/{sha or last_commit(path)}/{path}"


@functools.lru_cache(maxsize=None)
def stale(sha, path):
    return bool(git("rev-list", "-1", f"{sha}..HEAD", "--", path))


@functools.lru_cache(maxsize=None)
def at_commit(sha, path):
    r = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", f"{sha}:{path}"], capture_output=True)
    return r.returncode == 0


def run(mode):
    refusals = []
    changed = 0
    for page in pages():
        here = os.path.dirname(page)
        text = open(os.path.join(ROOT, page), encoding="utf-8").read()

        def sub(m):
            target, frag = m.group(2), m.group(3) or ""
            pm = PERMA.match(target)
            if pm:
                sha, path = pm.group(2), pm.group(3)
                if not at_commit(sha, path):
                    refusals.append((page, target, "the commit does not hold this file"))
                elif not os.path.exists(os.path.join(ROOT, path)):
                    pass  # frozen: the file moved or left the tree later; its commit still holds it
                elif stale(sha, path):
                    if mode == "refresh":
                        return m.group(1) + permalink(path) + frag + m.group(4)
                    refusals.append((page, target, "stale: the file changed after this commit (--refresh)"))
                return m.group(0)
            if re.match(r"[a-z]+:", target) or target.startswith("/"):
                return m.group(0)
            path = os.path.normpath(os.path.join(here, target))
            if not os.path.exists(os.path.join(ROOT, path)):
                refusals.append((page, target, "does not resolve"))
                return m.group(0)
            if path == "disk" or path.startswith("disk/"):
                return m.group(0)
            if mode == "pin":
                if not git("ls-files", "--", path):
                    refusals.append((page, target, "leaves disk/ and is not tracked: no commit to pin"))
                    return m.group(0)
                return m.group(1) + permalink(path) + frag + m.group(4)
            refusals.append((page, target, "leaves disk/: a shipped page links outside disk/ by permalink (--pin)"))
            return m.group(0)

        new = LINK.sub(sub, text)
        if new != text:
            open(os.path.join(ROOT, page), "w", encoding="utf-8").write(new)
            changed += 1
    for page, target, why in refusals:
        print(f"{page}: {target}: {why}")
    if mode != "check":
        print(f"disk_docs_links: {changed} page(s) rewritten")
    print(f"disk-docs-links: {'OK' if not refusals else f'{len(refusals)} refusal(s)'}")
    return 1 if refusals else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--pin", action="store_true")
    g.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    sys.exit(run("pin" if a.pin else "refresh" if a.refresh else "check"))


if __name__ == "__main__":
    main()
