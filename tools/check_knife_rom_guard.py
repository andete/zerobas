#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Gate: every knife runner must act on its ROM hash, not just print it.

A knife can be silently inert because the build did not happen. Writing the cut
source and immediately running `make` can leave the previous ROM in place, and
the probe then measures the uncut machine, which reports `moved 0 rows` -- the
same as an arm that legitimately found nothing. The defence is to hash the
images around the plant and refuse the arm when they did not move.

This tool reads the AST rather than pattern-matching, because a regex cannot
count free-form Python reliably: hand classification kept finding an idiom the
previous pass missed and overstating the gap.

A runner acts when some `if` or `assert` test mentions a name bound from a
ROM-hash source: `knife_guard.hashes()`, `knife_guard.build()` (whose first
return value is `moved`), `knife_guard.moved()`, or a module-local `hashes()`
that reads the built images. One rule covers all four idioms because it follows
data flow, not spelling:

    if not moved: ...                      # knife_guard.build
    if after == before: ...                # explicit compare
    assert h[0] != base_h[0], "..."        # paint4 / himdom
    if not knife_guard.moved(b, a): ...

A source hash is not a ROM hash. `banner_knife.py` hashes its own source text to
verify its restore, which is a real check of a different claim. Runners whose
only hashing is over source text are reported as no ROM hash, not as acting.
"""
from __future__ import annotations

import argparse
import ast
import glob
import re
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A call that yields a ROM-hash-derived value.
GUARD_ATTRS = {"hashes", "build", "moved"}
# A module-local def that reads the built images.
LOCAL_HASH_DEF = "hashes"
IMAGE_HINTS = ("basic-reloc.rom", "sub.rom", "zerobas-main-eu.rom", "disk.rom",
               "sub2.rom")   # old runners still name it


def _call_is_romhash(node, local_hash_names):
    """-> True when this Call produces a ROM-hash-derived value."""
    f = node.func
    if isinstance(f, ast.Attribute) and f.attr in GUARD_ATTRS:
        if isinstance(f.value, ast.Name) and f.value.id == "knife_guard":
            return True
    if isinstance(f, ast.Name) and f.id in local_hash_names:
        return True
    return False


def analyse(path):
    """-> (verdict, detail) for one knife runner."""
    src = open(path, encoding="utf-8", errors="replace").read()
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return "unparsable", str(e)

    # A module that references a built ROM image anywhere is ROM-aware, and in
    # a ROM-aware module a local hash function is a ROM-hash source wherever
    # its paths are written. Do not key on spelling: the image path may sit in
    # a module-level list (`ROMS = [...]`) or be built as `f"{rom}.rom"`, and
    # the hash function may have any name. So ask the weak question (does the
    # module deal in ROM images at all) and let the function-level test (its
    # body calls hashlib) carry the precision. selftest S8 pins the real files
    # that broke each narrower rule.
    rom_aware = (any(h in src for h in IMAGE_HINTS) or "knife_guard" in src
                 or ".rom" in src)
    local_hash_names = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        calls_hashlib = any(
            isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
            and isinstance(sub.func.value, ast.Name) and sub.func.value.id == "hashlib"
            for sub in ast.walk(node))
        body = ast.get_source_segment(src, node) or ""
        if calls_hashlib and (rom_aware or any(h in body for h in IMAGE_HINTS)):
            local_hash_names.add(node.name)
        elif node.name == LOCAL_HASH_DEF and (
                rom_aware or any(h in body for h in IMAGE_HINTS)):
            local_hash_names.add(node.name)

    # A function that returns a hash-derived value is a hash source too, even
    # if it calls no hashlib itself (it hashes via a helper and returns the
    # result). Iterate to a fixpoint: the chain can be any depth.
    funcs = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    changed = True
    while changed:
        changed = False
        for fn in funcs:
            if fn.name in local_hash_names:
                continue
            for ret in ast.walk(fn):
                if not isinstance(ret, ast.Return) or ret.value is None:
                    continue
                if any(isinstance(sub, ast.Call)
                       and _call_is_romhash(sub, local_hash_names)
                       for sub in ast.walk(ret.value)):
                    local_hash_names.add(fn.name)
                    changed = True
                    break

    # Names bound from a ROM-hash source (incl. tuple unpacking), then
    # everything derived from them. One level is not enough: values may pass
    # through a local helper such as `moved(base, now)` before the test, so
    # propagate to a fixpoint: any assignment whose value mentions a tainted
    # name is itself tainted.
    tainted = set()
    assigns = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)]

    def _targets(node):
        out = set()
        for tgt in node.targets:
            for sub in ast.walk(tgt):
                if isinstance(sub, ast.Name):
                    out.add(sub.id)
        return out

    for node in assigns:
        if (isinstance(node.value, ast.Call)
                and _call_is_romhash(node.value, local_hash_names)):
            tainted |= _targets(node)

    changed = True
    while changed:
        changed = False
        for node in assigns:
            if any(isinstance(sub, ast.Name) and sub.id in tainted
                   for sub in ast.walk(node.value)):
                new_names = _targets(node) - tainted
                if new_names:
                    tainted |= new_names
                    changed = True

    has_source = bool(tainted) or any(
        _call_is_romhash(n, local_hash_names)
        for n in ast.walk(tree) if isinstance(n, ast.Call))
    if not has_source:
        return "no-rom-hash", "no call yields a ROM-image hash"

    # does any if/assert test depend on one of those names, or call moved()?
    for node in ast.walk(tree):
        test = None
        if isinstance(node, ast.If):
            test = node.test
        elif isinstance(node, ast.Assert):
            test = node.test
        if test is None:
            continue
        for sub in ast.walk(test):
            if isinstance(sub, ast.Name) and sub.id in tainted:
                return "acts", ast.dump(test)[:60]
            if isinstance(sub, ast.Call) and _call_is_romhash(sub, local_hash_names):
                return "acts", ast.dump(test)[:60]
    return "prints-only", f"binds {sorted(tainted)} but no if/assert reads them"


# Runners that build a ROM but cannot hash it are exempted by name, each with
# its reason, so the exemption can be argued with. A runner that builds no ROM
# is detected automatically (below); this dict is only for ones that do build.
EXEMPT = {
    "scratchpad/xreg_knife.py":
        "the subject IS the build's verdict -- K-XR1 requires `make basic-reloc` "
        "to go RED, so there is no post-cut ROM to hash",
}

# A runner that never invokes a ROM-building target has no ROM to hash. The
# source-sweep knives (prologue / seedhole2 / seedprose) knife a source reader;
# seedprose_knives.py says so in its own header: "No ROM is built." They read
# `build/*.sym` but never run make, so mentioning a build path is not building:
# require an actual invocation.
_BUILD_TARGETS = ('repack-machine', 'basic-reloc')


def builds_a_rom(src):
    if 'knife_guard.build(' in src:
        return True
    for t in _BUILD_TARGETS:
        for m in re.finditer(re.escape(t), src):
            # 'make' must appear within the 12 chars before the target,
            # so a bare path like build/basic-reloc.sym does not count.
            if 'make' in src[max(0, m.start() - 12):m.start()]:
                return True
    return False


def runners():
    pats = ("scratchpad/*_knives.py", "scratchpad/*_knife.py",
            "scratchpad/*_knife_run.py")
    out = set()
    for p in pats:
        out |= set(glob.glob(os.path.join(ROOT, p)))
    return sorted(out)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true",
                    help="print every runner and its verdict")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()

    files = runners()
    buckets = {"acts": [], "prints-only": [], "no-rom-hash": [], "unparsable": [],
               "n/a": []}
    for f in files:
        rel = os.path.relpath(f, ROOT)
        v, detail = analyse(f)
        if v != "acts":
            if rel in EXEMPT:
                buckets["n/a"].append((rel, EXEMPT[rel])); continue
            if not builds_a_rom(open(f, errors="replace").read()):
                buckets["n/a"].append((rel, "builds no ROM -- knifes a source reader"))
                continue
        buckets[v].append((rel, detail))

    print(f"check_knife_rom_guard — {len(files)} knife runner(s)\n")
    for name, label in (("acts", "✅ acts on the ROM hash"),
                        ("n/a", "➖ no ROM to hash (reason given)"),
                        ("prints-only", "⚠️  hashes but never reads it back"),
                        ("no-rom-hash", "🔴 no ROM-image hash at all"),
                        ("unparsable", "🔴 unparsable")):
        rows = buckets[name]
        print(f"{label}: {len(rows)}")
        if a.list or name != "acts":
            for rel, detail in rows:
                print(f"    {rel}" + (f"    {detail}" if a.list else ""))
    gap = len(buckets["prints-only"]) + len(buckets["no-rom-hash"]) \
        + len(buckets["unparsable"])
    print(f"\n{len(buckets['acts'])}/{len(files)} act, "
          f"{len(buckets['n/a'])} n/a; {gap} unguarded")
    # The threshold is a ratchet: it may only go down. At 0 a new runner
    # cannot ship without a ROM-hash check or a stated reason.
    ratchet = 0
    if gap > ratchet:
        print(f"🔴 the gap GREW: {gap} > {ratchet} — a new runner shipped without "
              f"a ROM-hash check")
        return 1
    if gap < ratchet:
        print(f"🟢 the gap SHRANK to {gap}; lower the ratchet in this file to {gap}")
    return 0


def selftest():
    """Each arm plants a runner of a known shape and requires the verdict."""
    import tempfile
    ok = True

    def arm(name, cond, got=None):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  (got {got})" if not cond else ""))
        ok = ok and bool(cond)

    # Fixtures go under this process's own scratch dir, never a hardcoded temp
    # path (`temp-root-check` scans text, comments included). probe_tmp owns
    # the root and clears it at exit.
    sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
    import probe_tmp
    d = probe_tmp.tmp("kromguard")
    os.makedirs(d, exist_ok=True)

    def write(n, body):
        p = os.path.join(d, n)
        open(p, "w").write(body)
        return p

    a1 = write("a1_knives.py", "import knife_guard\n"
               "m, af, rc = knife_guard.build('l', b)\n"
               "if not m:\n    raise SystemExit(1)\n")
    arm("S1 `if not moved` from knife_guard.build -> acts", analyse(a1)[0] == "acts",
        analyse(a1)[0])

    a2 = write("a2_knives.py", "import knife_guard\n"
               "before = knife_guard.hashes()\n"
               "after = knife_guard.hashes()\n"
               "if after == before:\n    raise SystemExit(1)\n")
    arm("S2 an explicit before/after compare -> acts", analyse(a2)[0] == "acts",
        analyse(a2)[0])

    a3 = write("a3_knives.py", "def hashes():\n    return open('build/sub.rom','rb')\n"
               "base_h = hashes()\n"
               "h = hashes()\n"
               "assert h[0] != base_h[0], 'did not move'\n")
    arm("S3 `assert h[0] != base_h[0]` over a LOCAL hashes() -> acts",
        analyse(a3)[0] == "acts", analyse(a3)[0])

    a4 = write("a4_knives.py", "import knife_guard\n"
               "before = knife_guard.hashes()\n"
               "after = knife_guard.hashes()\n"
               "print(before, after)\n")
    arm("S4 🔴 hashing and only PRINTING is caught", analyse(a4)[0] == "prints-only",
        analyse(a4)[0])

    a5 = write("a5_knife.py", "import hashlib\n"
               "d = hashlib.sha256(open('src.asm').read().encode()).hexdigest()\n"
               "assert d == d2, 'source not restored'\n")
    arm("S5 a SOURCE hash is not a ROM hash (the banner_knife shape)",
        analyse(a5)[0] == "no-rom-hash", analyse(a5)[0])

    a6 = write("a6_knives.py", "def hashes():\n    return 1\n"
               "h = hashes()\n"
               "assert h != 0\n")
    arm("S6 a local hashes() that reads NO image does not count as one",
        analyse(a6)[0] == "no-rom-hash", analyse(a6)[0])

    # Positive control on the discovery glob: an arm set that only examines
    # files it was handed cannot tell an empty tree from a broken glob.
    arm("S7 positive control: the runner glob finds the real tree",
        len(runners()) > 40, len(runners()))

    # Real files pinned by name on purpose: synthetic fixtures alone cannot
    # catch a rule too narrow for the tree. missop/screen3 define `def hashes()`
    # over a module-level `ROMS = [...]`; the others hash inside differently
    # named helpers, return the hash from build(), or build the path as an
    # f-string.
    for real in ("missop_knives.py", "screen3_knives.py",
                 "circdom_knives.py", "forret_knives.py", "y192_knife.py",
                 "grpac_knife.py"):
        rp = os.path.join(ROOT, "scratchpad", real)
        got = analyse(rp)[0] if os.path.exists(rp) else "<absent>"
        arm(f"S8 {real} (module-level ROMS + local hashes()) reads as acting",
            got == "acts", got)

    # banner_knife.py hashes its own source (anchor + restore) and also checks
    # that the cut reached the ROM; this arm pins that check. The synthetic
    # source-hash negative control is S5.
    bp = os.path.join(ROOT, "scratchpad", "banner_knife.py")
    got = analyse(bp)[0] if os.path.exists(bp) else "<absent>"
    arm("S9 banner_knife.py now acts on a ROM hash, not just its source",
        got == "acts", got)

    import shutil
    shutil.rmtree(d, ignore_errors=True)   # probe_tmp also clears its own root
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
