#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""No staged line and no commit message holds one of this clone's private words.

The repository is public. What must stay out of it (a home folder, the name of a private folder) can't be listed in it,
so each clone keeps its own list, a regular expression in its git config:

    git config zerobas.privatewords 'one|two'

    python3 tools/check_private_words.py [MESSAGE-FILE]     the added lines of the index, and the message when it is given

Exit 0 clean, or no list in this clone; 1 a hit: the file is named, the word is not printed."""
import re
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace").stdout


def hits(diff, rx):
    """The files whose added lines match, from the text of a `git diff -U0`."""
    out, name = [], "?"
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            name = line[6:]
        elif line.startswith("+") and rx.search(line) and name not in out:
            out.append(name)
    return out


def main():
    words = git("config", "--get", "zerobas.privatewords").strip()
    if not words:
        print("private words: no list in this clone")
        return 0
    rx = re.compile(words)
    bad = hits(git("diff", "--cached", "-U0"), rx)
    if len(sys.argv) > 1 and rx.search(open(sys.argv[1], encoding="utf-8").read()):
        bad.append(sys.argv[1])
    print("private words: " + ("in " + ", ".join(bad) if bad else "none"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
