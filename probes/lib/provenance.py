#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""provenance -- the header a run output starts with, so the file says how it was made.

A recorded output is cited as proof long after the run, and without a header nobody can tell which command
made it, on which commit, on which machine or with which ROM. The shared writers put this block at the very
start of each new output (a file they write, or what a probe prints on stdout):

  # command:  the script (relative to the repository root) and its arguments, shell-quoted
  # describe: `git describe --always --dirty` of the checkout, '?' when git cannot say
  # machines: the openMSX machine names the run uses, comma separated; '-' when not known
  # roms:     name=first 8 hex digits of the sha256 of each build/*.rom that exists; '-' for none

tools/evidence_index.py reads these lines from the first 15 lines of a file, and tools/check_new_evidence_header.py
refuses a newly cited output without a '# command:' line. A reader of an output skips lines that start with
'# ' at the top.

  header(machines=None)   the four lines as text, each ending in a newline
  stamp(machines=None)    print the header to stdout once per process; the later calls do nothing
"""
import hashlib
import os
import shlex
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)

_done = False
_describe = None


def _command():
    argv = list(sys.argv)
    if argv and argv[0]:
        script = os.path.abspath(argv[0])
        if script == ROOT or script.startswith(ROOT + os.sep):
            argv[0] = os.path.relpath(script, ROOT)
    return " ".join(["python3"] + [shlex.quote(a) for a in argv]).replace("\n", " ")


def _git_describe():
    global _describe
    if _describe is None:
        try:
            r = subprocess.run(omsx_preflight.guarded(["git", "-C", ROOT, "describe", "--always", "--dirty"]),
                               capture_output=True, text=True, timeout=30)
            _describe = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "?"
        except (OSError, subprocess.SubprocessError):
            _describe = "?"
    return _describe


def _roms():
    out = []
    build = os.path.join(ROOT, "build")
    try:
        names = sorted(n for n in os.listdir(build) if n.endswith(".rom"))
    except OSError:
        names = []
    for n in names:
        try:
            with open(os.path.join(build, n), "rb") as f:
                out.append("%s=%s" % (n, hashlib.sha256(f.read()).hexdigest()[:8]))
        except OSError:
            pass
    return " ".join(out) or "-"


def header(machines=None):
    """The provenance block for the running script."""
    ms = ",".join(dict.fromkeys(m for m in (machines or ()) if m)) or "-"
    return ("# command: %s\n# describe: %s\n# machines: %s\n# roms: %s\n"
            % (_command(), _git_describe(), ms, _roms()))


def stamp(machines=None):
    """Print the header to stdout the first time it is called in this process."""
    global _done
    if _done:
        return
    _done = True
    sys.stdout.write(header(machines))
    sys.stdout.flush()


if __name__ == "__main__":
    sys.stdout.write(header(sys.argv[1:]))
