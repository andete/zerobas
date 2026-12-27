#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Scratch probes that type a drive verb must mount a disk.

Booting `zerobas_MSX1_EU_DISK` without `diska=` makes
`OPEN"TS.TXT"FOR OUTPUT AS #1` answer ERR 59, which is exactly what a
channel-ceiling violation looks like. An apparatus fault reads as a language
rule, so a probe that hits it reports a BASIC finding that does not exist.

`probe_sides.diska()` hands the image only to machines that have a drive, and
`require_disk()` refuses outright for a probe whose rows are meaningless
without one. This tool counts the scratch probes that still type a disk verb at
a machine with no image mounted.

A naive scan is wrong: not every `OPEN"` needs a drive. `LPT:`, `CRT:`, `CAS:`
and `GRP:` are device channels and `LOAD"CAS:"`/`SAVE"CAS:"` are tape, so a probe
that only mentions those is correct with no disk. Counting them would claim
apparatus debt that does not exist.

A file is reported only when both hold:
  * some string literal in it types a verb that reaches the drive, after the
    device and cassette forms are excluded; and
  * no `diska` appears anywhere in the file or the tracked modules it imports.

The scan parses with `ast` and tests only string literals that are not
docstrings, the strings a probe could actually type at a machine. A textual scan
matched `FILES` or `LOAD"file"` inside docstrings and a Python list of keyword
names. It also follows imports: a probe can mount through a framework such as
`basic_probe_fldwidth`, whose `"dsk"` row tag selects a config that hands
`run_cases` a writable copy.

A no-mount is sometimes correct: `nodisk_probe` types `DSKF(0)` at the diskless
target on purpose, because the absence of a drive is its subject. Files whose
text names the diskless machine are reported separately rather than counted as
debt.

The output is a shortlist, not a verdict. Every hit prints the literal that
triggered it, so a false positive of a new shape can be recognised.
"""
from __future__ import annotations

import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH = os.path.join(ROOT, "evidence")
# Imported for its side effect: it points `tempfile` at the /tmp/zerobas root,
# which `temp-root-check` requires of every bare tempfile call below.
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                                                  # noqa: E402,F401

# Verbs that reach the drive. `OPEN`/`LOAD`/`SAVE`/`BLOAD`/`BSAVE` are handled
# separately because their DEVICE forms must be excluded first.
DRIVE_VERBS = re.compile(
    r"\b(FILES|LFILES|KILL|NAME\s+\"|COPY\s+\"|DSKI\$|DSKO\$|DSKF)\b")
FILE_OPEN = re.compile(r"\b(OPEN|LOAD|SAVE|BLOAD|BSAVE|MERGE|RUN)\s*\"([^\"]*)\"")
DEVICE = re.compile(r"^(LPT|CRT|CAS|GRP|COM)\s*:", re.I)


# Known-benign hits, each with the reason read out of the file. The set may
# shrink freely; it grows only in a visible diff carrying a sentence, like the
# other pinned sets in tools/.
ALLOW = {
    "diskmount_machine_edit.py":
        "the edit script of starts_machine() itself (2026-12-05): it writes the selftest's planted probe text, "
        "a drive verb AND a launcher, into this file; it starts no machine",
    "xfbhook.py":
        "D-FOREIGNBASIC (2026-12-03): its own cartridge claims the Disk BASIC hooks on a DISKLESS Philips VG-8020 "
        "(or zerobas_MSX1_EU) -- no disk ROM present is the method: the drive verbs it types reach OUR "
        "handlers, never a drive",
    "oldedges_probe.py":
        "`OPEN \":\"` on two machines WITHOUT a drive (Philips VG-8020, zerobas_MSX1_EU): the name is the "
        "cassette's there, and its error number is what is measured",
    "filesguard2_knife.py":
        "the literal is the knife's own VERDICT MESSAGE ('...every plain LFILES "
        "control held...'), printed to stdout and never typed at a machine",
    "strtm_probe.py":
        "`KILL 5` is a Type-mismatch row (t.kill, expecting 'bail-missed') -- a "
        "NUMERIC argument raises before any drive access, so no image is needed",
    # Five probes whose subject is the absence of a disk. They run `FILES` on the
    # CF-3300 with no image so the verb fails on the medium: what is measured is
    # the call path (which slot each hook points at, when the inter-slot stub
    # fires, who reads the argument), not the directory listing. Mounting an image
    # would add a real directory read and lengthen the trace being examined.
    "cf_stubfind.py":
        "`FILES 5` drives the inter-slot trace, not a drive. 🔴 AND THIS PROBE IS "
        "KEPT AS A RECORDED BLIND INSTRUMENT: at t=22 s the CF-3300 is still at "
        "the disk ROM's `Enter date` prompt, so it typed into that prompt and saw "
        "page 1 permanently in slot 3-1. Its readings are VOID",
    "cf_trace.py":
        "`FILES 5` is the traced statement; the reading is the ordered "
        "CLPRIM/RST30/CALSLT/$A8 event list, and a numeric argument raises before "
        "any drive access anyway",
    "cf_whoreads.py":
        "`FILES A$+\".BAS\"` is traced to see WHICH SLOT reads KBUF and the "
        "variable entry; the medium failing is expected and is not the reading",
    "cf_whoreads2.py":
        "same statement as cf_whoreads.py, with RAM dumps added to confirm the "
        "variable entry and string body being read",
    "cf_whoreads3.py":
        "bare `FILES` and the literal form, to show the call-back is SKIPPED when "
        "there is no argument -- the absence of a disk is the point",
}


def needs_drive(line: str) -> str | None:
    m = DRIVE_VERBS.search(line)
    if m:
        return m.group(1)
    for verb, arg in FILE_OPEN.findall(line):
        if DEVICE.match(arg.strip()):
            continue          # device or cassette channel: no drive needed
        if not arg.strip():
            continue          # `RUN ""` and friends: not a filename
        return f'{verb}"{arg[:20]}"'
    return None


SEARCH_DIRS = ("evidence", os.path.join("probes", "basic"),
               os.path.join("probes", "lib"))


def imported_modules(src: str):
    """Top-level module names this file imports."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module.split(".")[0]


def mounts(src: str, seen=None) -> bool:
    """True if this file, or a module it imports, mentions `diska`.

    Only one level of import is followed: the frameworks in this tree mount
    directly, and chasing the whole graph would turn a shortlist into a static
    analyser.
    """
    if "diska" in src:
        return True
    for mod in imported_modules(src):
        for d in SEARCH_DIRS:
            cand = os.path.join(ROOT, d, mod + ".py")
            if os.path.exists(cand):
                try:
                    if "diska" in open(cand, errors="replace").read():
                        return True
                except OSError:
                    pass
    return False


# A script that starts no machine types nothing. Edit scripts carry drive verbs in
# the asm / docs text they write (sliceB_edit.py, chanload_item_edit.py ...), which
# would otherwise need an ALLOW entry each. A file counts as a probe only if it, or
# one level of what it imports (as in `mounts`), names a launcher.
LAUNCHERS = ("omsx_repl", "openmsx", "omsx_preflight", "probe_sides", "run_cases", "-machine")


def starts_machine(src: str) -> bool:
    if any(w in src for w in LAUNCHERS):
        return True
    for mod in imported_modules(src):
        for d in SEARCH_DIRS:
            cand = os.path.join(ROOT, d, mod + ".py")
            if os.path.exists(cand):
                try:
                    if any(w in open(cand, errors="replace").read() for w in LAUNCHERS):
                        return True
                except OSError:
                    pass
    return False


def typed_strings(src: str):
    """Every string literal in the file except docstrings.

    A docstring is prose about the probe; a literal anywhere else is something
    the probe may hand to the machine.
    """
    tree = ast.parse(src)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docs.add(id(body[0].value))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in docs):
            yield node.value


def scan(scratch=SCRATCH, floor=50) -> int:
    files = sorted(f for f in os.listdir(scratch) if f.endswith(".py"))
    if len(files) < floor:
        print(f"🔴 REFUSING: only {len(files)} scratch .py found; the "
              f"corpus is hundreds. The scan broke, and an empty finding would "
              f"read as good news.")
        return 2
    hits, mounted, clean, excused = [], 0, 0, []
    for name in files:
        path = os.path.join(scratch, name)
        try:
            src = open(path, errors="replace").read()
        except OSError:
            continue
        trig = None
        try:
            lits = list(typed_strings(src))
        except SyntaxError:
            continue
        for lit in lits:
            t = needs_drive(lit)
            if t:
                trig = (t, lit.strip()[:96].replace("\n", " "))
                break
        if not trig or not starts_machine(src):
            clean += 1
            continue
        if mounts(src):
            mounted += 1
            continue
        if name in ALLOW:
            excused.append(name)
            continue
        hits.append((name, trig, "nodisk" in src.lower()))

    # Only the real corpus can make an excuse stale: the excuses name files in
    # evidence/, and any other directory trivially fails to trip them.
    stale = (sorted(set(ALLOW) - set(excused))
             if os.path.abspath(scratch) == os.path.abspath(SCRATCH) else [])
    print(f"disk-mount: {len(files)} scratch .py — no drive verb {clean}, "
          f"drive verb AND mounts {mounted}, excused {len(excused)}, "
          f"🔴 unmounted {len(hits)}")
    deliberate = [h for h in hits if h[2]]
    debt = [h for h in hits if not h[2]]
    for name, (verb, ln), _ in debt:
        print(f"  {name}")
        print(f"      typed literal {verb}   {ln}")
    if deliberate:
        print(f"\n  \U0001f7e2 {len(deliberate)} more name the DISKLESS target, "
              f"where having no drive is the subject rather than an omission:")
        for name, (verb, _), _ in deliberate:
            print(f"     {name}  ({verb})")
    hits = debt
    if not hits:
        print("  none — every scratch probe that types a drive verb mounts an "
              "image, or is excused with a reason.")
    if stale:
        print(f"🔴 {len(stale)} STALE excuse(s) — the file no longer "
              f"trips the scan, so the entry hides nothing and should go: "
              + " ".join(stale))
    print("\n⚠️  TEXTUAL SHORTLIST, NOT A VERDICT: a hit may be a verb "
          "inside a docstring, or a probe that mounts through a helper not "
          "spelled `diska`. Read the line before believing it.")
    return 1 if (hits or stale) else 0





def selftest() -> int:
    """Plant both directions: a gate over a clean corpus would print the same
    zero if its matcher had rotted to `return None`."""
    import tempfile
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else '🔴 FAIL'}  {name}")
        ok = ok and bool(cond)

    arm("S1 the live scratchpad is clean", scan() == 0)
    with tempfile.TemporaryDirectory() as d:
        for i in range(60):                      # clear the degenerate floor
            open(os.path.join(d, f"filler{i}.py"), "w").write("X = 1\n")
        arm("S2 a corpus with no drive verb is green", scan(d) == 0)
        open(os.path.join(d, "offender_probe.py"), "w").write(
            'OMSX = "openmsx"\nCASES = [("r.one", \'OPEN"TS.DAT"AS #1 LEN=128\')]\n')
        arm("S3 a probe that types OPEN\"TS.DAT\" with no mount goes RED",
            scan(d) == 1)
        # The same file with a mount is green: the arm keys on the mounting,
        # not merely on the verb.
        open(os.path.join(d, "offender_probe.py"), "a").write(
            'kw = {"diska": "copy.dsk"}\n')
        arm("S4 ...and adding a diska= makes it green (the control)", scan(d) == 0)
        # A device channel must not trip it: the false-positive class this scan avoids.
        open(os.path.join(d, "device_probe.py"), "w").write(
            'OMSX = "openmsx"\nCASES = [("r.lpt", \'OPEN"LPT:" FOR OUTPUT AS #1\')]\n')
        arm("S5 a DEVICE channel (LPT:) is not a drive verb", scan(d) == 0)
        # An edit script (no launcher) carries a drive verb in the text it writes
        # and is not a hit; the same file once it starts a machine is (the control:
        # starts_machine keys the arm, not the file name).
        open(os.path.join(d, "x_edit.py"), "w").write("NEW = 'FILES then KILL\"A.TXT\"'\n")
        arm("S6 a script that starts no machine is not a hit (an edit script's text)", scan(d) == 0)
        open(os.path.join(d, "x_edit.py"), "a").write("OMSX = 'openmsx'\n")
        arm("S6 ...and the same file starting a machine IS (the control)", scan(d) == 1)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(scan())
