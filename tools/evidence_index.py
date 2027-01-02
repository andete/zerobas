#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""evidence_index -- a generated INDEX.tsv beside the tracked evidence files.

The evidence directory holds thousands of recorded outputs that are cited as proof and must stay the exact
bytes that were cited, so they carry no header of their own. This tool writes one row per tracked file in that
directory saying where it came from, in <dir>/INDEX.tsv:

  path  added  producer  args  machine  confidence  source

  added       short sha of the newest commit that added the file; a commit that merely moved the file between
              the old (scratchpad/) and new (evidence/) directory name is skipped, so the real first add shows.
  producer    the script or make target that made the output, with its args and openMSX machine when known.
  confidence  stated   the file's first lines name the producer ('# producer:', '# command:', a script path
                       ending in .py/.tcl/.sh, or a 'make <target>' line); source is 'file'
              inferred a tracked script's name is a prefix of the file's name (source 'name'), or a tracked
                       file outside the directory cites the file on a line that also names a script or make
                       target (source 'cite:<path>')
              unknown  neither; the output is a record, not a recipe
              n/a      the file is a script, note, program or patch, not an output

  evidence_index.py [--dir DIR] [--write | --check | --strict]

--check (the default) exits 1 when INDEX.tsv is missing, has a row for a path git does not track, or lacks a
row for a tracked file; row contents are not compared, so editing a citing document never fails it. --strict
also exits 1 when any row differs from what --write would now produce. --write regenerates the file. Exit 2
on a usage error. The directory defaults to evidence/ when it exists, else scratchpad/."""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)
import suites  # noqa: E402

OLD_NAMES = ("scratchpad", "evidence")
HEADER = ("path", "added", "producer", "args", "machine", "confidence", "source")
SCRIPT_EXT = (".py", ".tcl", ".sh")
NOT_OUTPUT_EXT = SCRIPT_EXT + (".md", ".bas", ".patch", ".asm", ".com")
HEAD_LINES = 15
MIN_STEM = 4
TEMP_RE = re.compile(r"/(?:var|tmp|private)/")   # a throwaway script of the run, not a producer

SCRIPT_RE = re.compile(r"[\w./+~-]+\.(?:py|tcl|sh)\b")
MAKE_RE = re.compile(r"\bmake\s+(?:-\S+\s+)*([A-Za-z0-9_.-]+)")
MACHINE_RE = re.compile(r"-{1,2}machine[= ]+([A-Za-z0-9_.+-]+)")
HEADER_RE = re.compile(r"^#\s*(producer|command|describe|machines|roms):\s*(.*)$")


def git(root, *args):
    r = subprocess.run(omsx_preflight.guarded(["git", "-c", "core.quotepath=off", "-C", root, *args]),
                       capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout


def norm(path):
    """The path with the old/new directory name made one, so a renamed file keeps its identity."""
    for n in OLD_NAMES:
        if path.startswith(n + "/"):
            return "@/" + path[len(n) + 1:]
    return path


def add_commits(root, dirs):
    """normalized path -> sha of the newest commit that added it, one git pass; pure moves are skipped."""
    out = git(root, "log", "--no-renames", "--name-status", "--abbrev=12", "--format=\x01%h", "--", *dirs)
    added = {}
    for block in out.split("\x01")[1:]:
        lines = block.split("\n")
        sha, adds, dels = lines[0], [], set()
        for ln in lines[1:]:
            st, _, p = ln.partition("\t")
            if st == "A":
                adds.append(norm(p))
            elif st == "D":
                dels.add(norm(p))
        for p in adds:
            if p not in dels and p not in added:    # newest first: the first sighting is the newest add
                added[p] = sha
    return added


def read_text(path, limit=None):
    try:
        with open(path, "rb") as f:
            data = f.read(limit) if limit else f.read()
    except OSError:
        return None
    if b"\0" in data[:2048]:
        return None
    return data.decode("utf-8", "replace")


def make_targets(root):
    text = suites.makefile_text(root)
    return set(re.findall(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", text, re.M))


def parse_head(text, targets):
    """(producer, args, machine) when the first lines name their own producer, else None; plus machines."""
    head = [ln[:400] for ln in text.split("\n")[:HEAD_LINES]]    # a capped line keeps the regexes linear
    machines = []
    for ln in head:
        for m in MACHINE_RE.findall(ln):
            if m not in machines:
                machines.append(m)
    producer = args = None
    hdr = {}
    for ln in head:
        m = HEADER_RE.match(ln)
        if m:
            hdr.setdefault(m.group(1), m.group(2).strip())
    if "machines" in hdr and hdr["machines"]:
        machines = [x for x in re.split(r"[,\s]+", hdr["machines"]) if x]
    if "producer" in hdr and hdr["producer"]:
        producer = hdr["producer"]
    elif "command" in hdr and hdr["command"]:
        cmd = hdr["command"]
        m = MAKE_RE.search(cmd)
        s = SCRIPT_RE.search(cmd)
        if s and (not m or s.start() < m.start()):
            producer, args = s.group(0), cmd[s.end():].strip()
        elif m:
            producer, args = "make " + m.group(1), cmd[m.end():].strip()
        else:
            producer, args = cmd, ""
    if producer is None:
        for ln in head:
            m = MAKE_RE.search(ln)
            if m and m.group(1) in targets:
                producer, args = "make " + m.group(1), ln[m.end():].strip()
                break
            s = next((x for x in SCRIPT_RE.finditer(ln) if not TEMP_RE.match(x.group(0))), None)
            if s:
                producer = s.group(0)
                before = ln[:s.start()]
                is_cmd = not before.strip() or re.search(r"\b(python3?|sh|bash|tclsh)\s+$", before)
                args = ln[s.end():].strip() if is_cmd else ""
                break
    return producer, args, machines


def citations(root, tracked, dirname, targets, outputs):
    """output path -> (producer, 'cite:<path>') for the first citing line that names a script or target."""
    names = set(OLD_NAMES) | {dirname}
    ref_re = re.compile(r"(?<![\w-])(?:%s)/([A-Za-z0-9_./+-]+)" % "|".join(sorted(names)))
    found = {}
    for path in sorted(tracked):
        if path == dirname or path.startswith(dirname + "/"):
            continue
        size = os.path.getsize(os.path.join(root, path)) if os.path.exists(os.path.join(root, path)) else 0
        if not size or size > 4_000_000:
            continue
        text = read_text(os.path.join(root, path))
        if text is None or not any(n + "/" in text for n in names):
            continue
        for no, ln in enumerate(text.split("\n"), 1):
            refs = []
            for m in ref_re.finditer(ln):
                p = m.group(1).rstrip(".,;:)>]'\"`*")
                full = dirname + "/" + p
                if full in outputs and full not in found:
                    refs.append(full)
            if not refs:
                continue
            producer = None
            for s in SCRIPT_RE.finditer(ln):
                tok = s.group(0)
                if os.path.basename(tok) in {os.path.basename(r) for r in refs} or tok.endswith(".so"):
                    continue
                producer = re.sub(r"^(?:\.\./)+", "", tok)
                producer = re.sub(r"^(?:%s)/" % "|".join(names), dirname + "/", producer)
                break
            if producer is None:
                for m in MAKE_RE.finditer(ln):
                    if m.group(1) in targets:
                        producer = "make " + m.group(1)
                        break
            if producer:
                for r in refs:
                    found[r] = (producer, "cite:" + path)
    return found


def script_stems(tracked, dirname):
    """stem -> script path; the evidence dir wins over probes/ over tools/ when stems collide."""
    rank = {dirname: 0, "probes": 1, "tools": 2}
    stems = {}
    for p in sorted(tracked):
        top = p.split("/", 1)[0]
        if top in rank and p.endswith(SCRIPT_EXT):
            stem = os.path.splitext(os.path.basename(p))[0]
            if len(stem) >= MIN_STEM and (stem not in stems or rank[top] < rank[stems[stem].split("/", 1)[0]]):
                stems[stem] = p
    return stems


def build_rows(root, dirname):
    tracked = [p for p in git(root, "ls-files", "--", dirname).split("\n") if p]
    index = dirname + "/INDEX.tsv"
    files = sorted(p for p in tracked if p != index)
    all_tracked = [p for p in git(root, "ls-files").split("\n") if p]
    targets = make_targets(root)
    added = add_commits(root, sorted(set(OLD_NAMES) | {dirname}))
    outputs = {p for p in files if not p.endswith(NOT_OUTPUT_EXT) and "." in os.path.basename(p)}
    outputs |= {p for p in files if "." not in os.path.basename(p)}
    cites = citations(root, all_tracked, dirname, targets, outputs)
    stems = script_stems(all_tracked, dirname)
    rows = []
    for p in files:
        sha = added.get(norm(p), "")
        if p not in outputs:
            rows.append((p, sha, "", "", "", "n/a", ""))
            continue
        text = read_text(os.path.join(root, p), 8192)
        producer = args = ""
        machines = []
        conf = "unknown"
        source = ""
        if text is not None:
            pr, ar, machines = parse_head(text, targets)
            if pr:
                producer, args, conf, source = pr, ar or "", "stated", "file"
        if conf == "unknown":
            stem = os.path.splitext(os.path.basename(p))[0]
            for n in range(len(stem), MIN_STEM - 1, -1):
                if stem[:n] in stems:
                    producer, conf, source = stems[stem[:n]], "inferred", "name"
                    break
        if conf == "unknown" and p in cites:
            producer, source = cites[p]
            conf = "inferred"
        row = [p, sha, producer, args, ",".join(machines), conf, source]
        rows.append(tuple(re.sub(r"[\t\r\n]+", " ", c)[:300] for c in row))
    return rows


def render(rows):
    return "".join("\t".join(r) + "\n" for r in [HEADER] + rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", help="evidence directory (default evidence/ if present, else scratchpad/)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--write", action="store_true", help="regenerate INDEX.tsv")
    g.add_argument("--check", action="store_true", help="coverage only: every tracked file has a row (default)")
    g.add_argument("--strict", action="store_true", help="every row equals what --write would produce")
    try:
        a = ap.parse_args()
    except SystemExit as e:
        sys.exit(2 if e.code else 0)
    root = git(os.getcwd(), "rev-parse", "--show-toplevel").strip()
    dirname = (a.dir or ("evidence" if os.path.isdir(os.path.join(root, "evidence")) else "scratchpad")).strip("/")
    if not os.path.isdir(os.path.join(root, dirname)):
        print("no such directory: %s" % dirname, file=sys.stderr)
        return 2
    want = render(build_rows(root, dirname))
    path = os.path.join(root, dirname, "INDEX.tsv")
    if a.write:
        with open(path, "w", newline="\n") as f:
            f.write(want)
        print("wrote %s: %d rows" % (path, want.count("\n") - 1))
        return 0
    if not os.path.exists(path):
        print("REFUSED: %s/INDEX.tsv is missing (run --write)" % dirname)
        return 1
    with open(path, newline="") as f:
        have = f.read()
    hl, wl = have.split("\n")[1:], want.split("\n")[1:]
    hp = {l.split("\t")[0]: l for l in hl if l}
    wp = {l.split("\t")[0]: l for l in wl if l}
    missing, extra = sorted(set(wp) - set(hp)), sorted(set(hp) - set(wp))
    changed = sorted(p for p in set(hp) & set(wp) if hp[p] != wp[p]) if a.strict else []
    if not (missing or extra or changed):
        print("OK: %s/INDEX.tsv covers %d files" % (dirname, want.count("\n") - 1))
        return 0
    print("REFUSED: %s/INDEX.tsv is stale: %d files without a row, %d rows for untracked paths, %d rows differ (run --write)"
          % (dirname, len(missing), len(extra), len(changed)))
    for label, items in (("not indexed", missing), ("not tracked", extra), ("differs", changed)):
        for p in items[:5]:
            print("  %s: %s" % (label, p))
        if len(items) > 5:
            print("  %s: ... %d more" % (label, len(items) - 5))
    return 1


if __name__ == "__main__":
    sys.exit(main())
