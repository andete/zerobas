#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Commit and push one change; GitHub does the testing.

    python3 tools/ship.py -F MESSAGE-FILE [FILE ...]     stage the files (default: what is staged already), commit, push
    python3 tools/ship.py --local [SUITE ...]            after the push: the suites GitHub can't run, on the last commit, in a copy
                                                         of their own; without names, those marked `local` in tests/suites.txt

What runs before the push is the commit hook, about ten seconds: it builds the ROMs, renews the generated pages and does the quick
bookkeeping checks. The unit tests, the static tier and the recorded suites run on GitHub, on every push, and not here. When that run
goes red, the next commit repairs it.

A commit that changes a file the disk ROM's pages link to is followed by a second one that renews those links."""
import argparse
import os
import json
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
COPY = "loader"             # tools/agent_wt.py's instance the local suites run in
ROM = ("basic/", "disk/", "disk2/", "cbios/", "music/", "kanji/", "probes/", "tools/", "Makefile")


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"ship: git {args[0]} failed:\n{(r.stdout + r.stderr).strip()}")
    return r.stdout.strip()


def last_run():
    """GitHub's newest run on main and, when that one is not done, the newest finished one; it never stops a push."""
    fields = "databaseId,status,conclusion,displayTitle"
    try:
        r = subprocess.run(["gh", "run", "list", "--branch", "main", "--limit", "12", "--json", fields],
                           cwd=ROOT, capture_output=True, text=True, timeout=30)
        return run_lines(json.loads(r.stdout or "[]"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return "unknown"


def run_lines(runs):
    """The text for last_run: a finished run that is not green says so, with how many before it were not either."""
    if not runs:
        return "unknown"
    done = [r for r in runs if r["status"] == "completed"]
    out = [] if done and done[0] is runs[0] else [f"{runs[0]['databaseId']}  {runs[0]['status']}  {runs[0]['displayTitle']}"]
    if not done:
        return out[0] + "\n  none finished lately"
    bad = next((i for i, r in enumerate(done) if r["conclusion"] == "success"), len(done))
    word = "green" if not bad else f"🔴 NOT GREEN ({done[0]['conclusion']}), {bad} in a row: gh run view {done[0]['databaseId']} --log-failed"
    return "\n  ".join([*out, f"last finished: {done[0]['databaseId']}  {done[0]['displayTitle']}: {word}"])


def commit(*message):
    r = subprocess.run(["git", "commit", "-q", *message], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ship: not committed:\n" + (r.stdout + r.stderr).strip()[-4000:])
    print(git("log", "--oneline", "-1"))


def trailer(path):
    """The message's closing lines (Co-Authored-By: ...), for the second commit."""
    last = open(path, encoding="utf-8").read().strip().split("\n\n")[-1].split("\n")
    return "\n".join(last) if all(": " in x for x in last) else ""


def ship(a):
    print("GitHub's last run:", last_run())
    if a.files:
        removed = set(git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=D").split("\n"))    # `git add` refuses a removal already staged
        if files := [x for x in a.files if x not in removed or os.path.lexists(os.path.join(ROOT, x))]:
            git("add", "-A", "--", *files)
    if not git("diff", "--cached", "--name-only"):
        sys.exit("ship: nothing is staged")
    if subprocess.run([sys.executable, "tools/check_private_words.py", a.message], cwd=ROOT).returncode:
        sys.exit("ship: not committed")
    commit("-F", a.message)
    links = [sys.executable, "tools/disk_docs_links.py"]
    if subprocess.run([*links, "--check"], cwd=ROOT, capture_output=True).returncode:
        subprocess.run([*links, "--refresh"], cwd=ROOT, capture_output=True)
        git("add", "-u", "--", "disk/docs")
        if git("diff", "--cached", "--name-only"):
            commit("-m", "Disk docs: the links follow the files that changed", "-m", trailer(a.message))
        if subprocess.run([*links, "--check"], cwd=ROOT).returncode:
            sys.exit("ship: a link of the disk ROM's pages is wrong; committed, not pushed")
    git("fetch", "-q")
    if git("log", "--oneline", "HEAD..origin/main"):
        sys.exit("ship: origin/main has commits this branch does not; committed, not pushed")
    changed = git("diff", "--name-only", "origin/main..HEAD").split("\n")
    git("push", "-q", "origin", "HEAD:main")
    print("pushed")
    if any(f.startswith(ROM) and not f.endswith(".md") for f in changed):
        print("what GitHub can't run: python3 tools/ship.py --local [SUITE ...]")
    left = git("status", "--short", "--untracked-files=no")
    if left:
        print("not in this commit:\n" + left)


def local(names):
    import local_run
    known = local_run.local_suites()
    for n in names:
        if n in local_run.ci_suites():
            sys.exit(f"ship: {n} runs on GitHub")
        if n not in known:
            sys.exit(f"ship: {n} is not a suite that only runs here (tests/suites.txt)")
    only = ["--only", ",".join(names)] if names else []
    return subprocess.run([sys.executable, "tools/agent_wt.py", COPY, "--rev", git("rev-parse", "HEAD"), "--reset", "--",
                           "python3", "tools/local_run.py", "--suites", *only], cwd=ROOT).returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-F", dest="message", help="the file with the commit message")
    ap.add_argument("--local", action="store_true", help="run the suites GitHub can't run")
    ap.add_argument("files", nargs="*", help="files to stage; with --local: suites")
    a = ap.parse_args()
    if a.local:
        return local(a.files)
    if not a.message:
        ap.error("-F MESSAGE-FILE is needed")
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        sys.exit("ship: this checkout is not on main")
    return ship(a)


if __name__ == "__main__":
    sys.exit(main())
