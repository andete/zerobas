#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_new_evidence_header -- a newly added evidence output must say how it was made.

The shared writers stamp every new output with a provenance header (probes/lib/provenance.py). This check
runs at commit time on the files the staged commit ADDS to evidence/ and refuses an output whose first lines
carry no '# command:' line. An output is any file that tools/evidence_index.py would index as one: not a
script, note, program or patch (.py .tcl .sh .md .bas .patch .asm .com), not INDEX.tsv. Files that are only
modified or moved stay as they are: the cited bytes are never rewritten.

  check_new_evidence_header.py [--dir DIR]   exit 1 listing the offenders, else 0
  check_new_evidence_header.py --selftest    plants cases in a temporary git repository, both directions

The directory defaults to evidence/."""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)
import probe_tmp  # noqa: E402

NOT_OUTPUT_EXT = (".py", ".tcl", ".sh", ".md", ".bas", ".patch", ".asm", ".com")
SKIP_NAMES = ("INDEX.tsv", "README.md")
HEAD_LINES = 15


def git(root, *args):
    r = subprocess.run(omsx_preflight.guarded(["git", "-c", "core.quotepath=off", "-C", root, *args]),
                       capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout


def is_output(path):
    base = os.path.basename(path)
    return base not in SKIP_NAMES and not base.endswith(NOT_OUTPUT_EXT)


def has_header(data):
    """True when one of the first lines starts '# command:'."""
    text = data[:8192].decode("utf-8", "replace")
    return any(ln.startswith("# command:") for ln in text.split("\n")[:HEAD_LINES])


def offenders(root, dirname):
    names = git(root, "diff", "--cached", "--name-only", "--diff-filter=A", "--", dirname + "/").split("\n")
    bad = []
    for p in sorted(n for n in names if n and is_output(n)):
        r = subprocess.run(omsx_preflight.guarded(["git", "-C", root, "show", ":" + p]), capture_output=True)
        if r.returncode == 0 and not has_header(r.stdout):
            bad.append(p)
    return bad


def check(root, dirname):
    bad = offenders(root, dirname)
    if not bad:
        print("OK: no newly added %s/ output lacks a '# command:' header" % dirname)
        return 0
    print("REFUSED: %d newly added %s/ output(s) without a '# command:' line in the first %d lines"
          % (len(bad), dirname, HEAD_LINES))
    for p in bad[:20]:
        print("  " + p)
    if len(bad) > 20:
        print("  ... %d more" % (len(bad) - 20))
    print("  run the probe again so its writer stamps the header (probes/lib/provenance.py), or add the lines by hand")
    return 1


def selftest():
    repo = probe_tmp.tmp("evhdr_selftest")
    os.makedirs(repo)
    g = lambda *a: subprocess.run(omsx_preflight.guarded(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a]),
                                  capture_output=True, text=True, check=True)
    g("init", "-q")
    ev = os.path.join(repo, "evidence")
    os.makedirs(ev)

    def put(name, text):
        with open(os.path.join(ev, name), "w") as f:
            f.write(text)

    put("old.out", "no header, but already committed\n")
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    good = "# command: python3 probes/x.py\n# describe: abc\n# machines: -\n# roms: -\nbody\n"
    put("good.out", good)
    put("late.out", "\n" * 3 + good)                       # inside the first 15 lines
    put("tool.py", "print(1)\n")                           # a script is not an output
    put("INDEX.tsv", "path\n")
    put("notes.md", "words\n")
    put("bare.out", "just output\n")
    put("deep.log", "\n" * 20 + good)                      # header too far down
    put("wrongkey.out", "# describe: abc\nbody\n")
    with open(os.path.join(ev, "old.out"), "a") as f:     # a modified file is never refused
        f.write("more\n")
    g("add", "-A")
    bad = offenders(repo, "evidence")
    want = ["evidence/bare.out", "evidence/deep.log", "evidence/wrongkey.out"]
    ok = bad == want
    print("%s  offenders %s" % ("PASS" if ok else "FAIL", bad))
    for p in want:
        os.remove(os.path.join(repo, p))
    g("add", "-A")
    ok2 = offenders(repo, "evidence") == []
    print("%s  clean once the three are gone" % ("PASS" if ok2 else "FAIL"))
    return 0 if ok and ok2 else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default="evidence")
    ap.add_argument("--selftest", action="store_true")
    try:
        a = ap.parse_args()
    except SystemExit as e:
        sys.exit(2 if e.code else 0)
    if a.selftest:
        return selftest()
    return check(git(os.getcwd(), "rev-parse", "--show-toplevel").strip(), a.dir.strip("/"))


if __name__ == "__main__":
    sys.exit(main())
