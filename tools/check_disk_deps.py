#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""check_disk_deps -- every make target that runs a probe needing the FAT12 test
image declares `$(DISK_TEST_DSK)` as a prerequisite.

`disk/test720.dsk` is generated (`make test-dsk`), not tracked: `git ls-files`
does not list it. A target that runs a probe needing it without depending on it
works only because some earlier target happened to build it.

The denominator is the hard part, and a text match gets it wrong in both
directions. `diskbasic_probe_badfnum.py` names the image only in its module
docstring (a user for the wrong reason), while its real need comes from
`from diskbasic_probe_lof import run_case`, which a text match cannot see. So:

  * a probe needs the image if any string literal in its AST contains the image
    basename (docstrings included: a probe that talks about the image in prose
    and reaches it through a helper is still a user), or
  * it imports, transitively, a module under probes/ that does.

This check does not claim a missing image is caught at runtime. With the image
moved aside, all sixteen candidates were measured to refuse (`omsx_preflight`
rc 2, an own guard rc 2, or a `shutil.copy` traceback). That is a property of the
current probes; the dependency is what keeps the refusal from ever happening.
docs/spec-probe-diskdep.md.

    python3 tools/check_disk_deps.py            # gate: non-zero if any target lacks it
    python3 tools/check_disk_deps.py --list     # print every target + verdict
    python3 tools/check_disk_deps.py --selftest # calibrate against known positives
"""
from __future__ import annotations

import argparse
import ast
import functools
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
IMAGE = "test720.dsk"
DEP = "DISK_TEST_DSK"

TARGET_RE = re.compile(r'(?m)^([A-Za-z0-9_.-]+):([^\n]*)\n((?:\t[^\n]*\n)*)')
PROBE_RE = re.compile(r'probes/\S+\.py')


# The parse and the probes/ index are cached per process: walk() otherwise re-parses
# every file and rescans probes/ for each import name, and --selftest runs it many
# times. Only probe files are cached (the selftest mutates the Makefile, which walk()
# re-reads every time), and _literals_name_image stays a module-level name so the
# blind vectors can replace it.
@functools.lru_cache(maxsize=None)
def _parse(path: str):
    try:
        return ast.parse(open(path, encoding="utf-8").read(), filename=path)
    except (OSError, SyntaxError):
        return None


@functools.lru_cache(maxsize=None)
def _probe_index() -> dict:
    """stem -> [paths under probes/], in os.walk's order."""
    idx: dict = {}
    for root, _dirs, files in os.walk(os.path.join(REPO, "probes")):
        for f in files:
            if f.endswith(".py"):
                idx.setdefault(f[:-3], []).append(os.path.join(root, f))
    return idx


def _literals_name_image(path: str) -> bool:
    """True iff any string literal in this file's AST contains the basename.

    AST, not `in open(path).read()`: a `#` comment mentioning the image is not a
    use of it and must not enlarge the denominator.
    """
    tree = _parse(path)
    if tree is None:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and IMAGE in node.value:
            return True
    return False


def _local_imports(path: str) -> list[str]:
    """Modules imported by `path` that resolve to a .py file under probes/."""
    tree = _parse(path)
    if tree is None:
        return []
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    out = []
    for n in names:
        out += _probe_index().get(n.split(".")[-1], [])
    return out


def probe_needs_image(path: str, _seen: set | None = None) -> str:
    """'' if not a user, else the reason it is one."""
    _seen = _seen if _seen is not None else set()
    real = os.path.realpath(path)
    if real in _seen:
        return ""
    _seen.add(real)
    if _literals_name_image(path):
        return "names the image"
    for dep in _local_imports(path):
        why = probe_needs_image(dep, _seen)
        if why:
            return f"imports {os.path.basename(dep)} which {why}"
    return ""


def walk() -> list[tuple[str, str, str, str]]:
    """-> [(target, verdict, probe, reason)] for every image-using target."""
    mk = open(os.path.join(REPO, "Makefile"), encoding="utf-8").read()
    rows = []
    for tgt, deps, recipe in TARGET_RE.findall(mk):
        for rel in sorted(set(PROBE_RE.findall(recipe))):
            path = os.path.join(REPO, rel)
            if not os.path.exists(path):
                continue
            why = probe_needs_image(path)
            if why:
                verdict = "OK" if DEP in deps else "MISSING-DEP"
                rows.append((tgt, verdict, rel, why))
                break
    return rows


# --- denominator floor -------------------------------------------------------
# A floor of zero is not a floor. An empty walk exiting 2 only stops the
# 0/0-prints-all-converged shape: narrow the walk to one target and the gate would
# still report "1 of 1 declare it". The count is the claim, so it is pinned, with a
# membership sample spanning every way a target reaches the image.
#
# It is a floor, not an equality: adding a probe or target must not redden the gate,
# only losing coverage may. Raise it when the real count grows well past it, and
# never lower it without saying which targets went away.
MIN_TARGETS = 60
WITNESSES = {
    # one target per route into the class, so a walk blind in one route cannot
    # pass by still finding the others
    "readvar-acceptance",      # diska handed straight to openMSX (preflight's half)
    "lnblank-acceptance",      # copies through a local -- invisible to a name regex
    "badfnum-acceptance",      # a latent import route; only B2 exercises it
    "lptverb-acceptance",      # the <NO DISK FIXTURE> sentinel half
    "diskbasic-acceptance",    # the disk-side runner, dep already present
}


def denominator_fault(rows) -> str:
    """'' if the walk covered its subject, else why it did not."""
    if not rows:
        return ("no image-using target found at all -- the walk has gone blind "
                "(Makefile moved? probes/ renamed?)")
    if len(rows) < MIN_TARGETS:
        return (f"the walk found {len(rows)} image-using target(s), below the "
                f"pinned floor of {MIN_TARGETS}. Either coverage was lost or the "
                f"floor is stale -- say which, do not lower it silently")
    missing = WITNESSES - {t for t, _v, _p, _w in rows}
    if missing:
        return (f"the walk lost witness target(s) {sorted(missing)} -- each is a "
                f"DIFFERENT route into the class, so losing one is a blind spot, "
                f"not a headcount")
    return ""


# --- calibration -------------------------------------------------------------
# A green run is not believed until the check has caught known positives. Each
# vector below is a defect this check exists to catch, applied to an in-memory copy
# of the Makefile text, never to the tree.
SELFTEST = [
    ("dep stripped from a target",
     lambda mk: mk.replace("stmtpend-acceptance: repack-machine $(DISK_TEST_DSK)",
                           "stmtpend-acceptance: repack-machine"),
     "stmtpend-acceptance"),
    ("dep stripped from the OTHER half of a pair",
     lambda mk: mk.replace("dskmsg-characterize: repack-machine $(DISK_TEST_DSK)",
                           "dskmsg-characterize: repack-machine"),
     "dskmsg-characterize"),
    ("dep stripped from a disk-side target",
     lambda mk: mk.replace("diskbasic-acceptance: $(DISK_ROM) $(DISK_TEST_DSK) "
                           "repack-machine",
                           "diskbasic-acceptance: $(DISK_ROM) repack-machine"),
     "diskbasic-acceptance"),
    ("dep spelled as a literal path, which `make test-dsk` does not rebuild",
     lambda mk: mk.replace("namspc-acceptance: repack-machine $(DISK_TEST_DSK)",
                           "namspc-acceptance: repack-machine disk/test720.dsk"),
     "namspc-acceptance"),
]

# Vectors of the other sense. The four above all move a target from OK to
# MISSING-DEP; none can catch a walk that stops seeing targets, which is how this
# gate would go quiet rather than loud. B1 blinds the walk and expects exit 2.
#
# B2 is not a blindness vector. The import route has no live members: every target
# is reached by the literal test, `diskbasic_probe_badfnum.py` included, because it
# names the image in its module docstring as well as importing
# `diskbasic_probe_lof`. Blinding the import walk would change nothing, so a vector
# for it would pass vacuously. The route is latent, not dead: delete that docstring
# sentence and the import walk alone keeps badfnum in the denominator. B2 therefore
# constructs that subject (blind the literal test for badfnum alone) and asserts
# the import route still finds it: a positive control for a route nothing else
# exercises.
BLIND_VECTORS = [
    ("B1  the AST literal test goes blind (denominator collapses)",
     lambda: setattr(sys.modules[__name__], "_literals_name_image",
                     lambda _p: False)),
]

BADFNUM = "diskbasic_probe_badfnum.py"


def import_route_control() -> str:
    """'' if the latent import route works, else why it does not."""
    real = _literals_name_image
    try:
        setattr(sys.modules[__name__], "_literals_name_image",
                lambda p: False if p.endswith(BADFNUM) else real(p))
        hits = [(t, w) for t, _v, p, w in walk() if p.endswith(BADFNUM)]
    finally:
        setattr(sys.modules[__name__], "_literals_name_image", real)
    if not hits:
        return (f"with {BADFNUM}'s literal mention removed the walk LOSES it "
                f"entirely -- the import route is not carrying it")
    if not all(w.startswith("imports") for _t, w in hits):
        return f"found for the wrong reason: {hits[0][1]!r}"
    return ""


def selftest() -> int:
    mk_path = os.path.join(REPO, "Makefile")
    original = open(mk_path, encoding="utf-8").read()
    base = {t for t, v, _p, _w in walk() if v == "MISSING-DEP"}
    caught = 0
    print(f"baseline MISSING-DEP set: {len(base)} target(s)")
    for name, mutate, want in SELFTEST:
        mutated = mutate(original)
        if mutated == original:
            print(f"  FAULT  {name}: the vector matched nothing — it has rotted")
            continue
        try:
            open(mk_path, "w", encoding="utf-8").write(mutated)
            found = {t for t, v, _p, _w in walk() if v == "MISSING-DEP"}
        finally:
            open(mk_path, "w", encoding="utf-8").write(original)
        hit = want in found - base
        caught += hit
        print(f"  {'caught' if hit else 'MISSED'}  {name} ({want})")
    blind = 0
    for name, mutate in BLIND_VECTORS:
        real_lit = _literals_name_image
        try:
            mutate()
            fault = denominator_fault(walk())
        finally:
            setattr(sys.modules[__name__], "_literals_name_image", real_lit)
        blind += bool(fault)
        print(f"  {'caught' if fault else 'MISSED'}  {name}")
    ctl = import_route_control()
    print(f"  {'ok    ' if not ctl else 'FAULT '}  B2  import-route positive "
          f"control{'' if not ctl else ': ' + ctl}")
    total = caught + blind + (not ctl)
    want = len(SELFTEST) + len(BLIND_VECTORS) + 1
    print(f"\nself-test {total}/{want} "
          f"({caught}/{len(SELFTEST)} findings, "
          f"{blind}/{len(BLIND_VECTORS)} blindness, "
          f"{int(not ctl)}/1 latent-route control)")
    return 0 if total == want else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print every target")
    ap.add_argument("--selftest", action="store_true",
                    help="calibrate against known positives")
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    rows = walk()
    fault = denominator_fault(rows)
    if fault:
        print(f"INSTRUMENT FAULT: {fault}")
        return 2
    bad = [r for r in rows if r[1] == "MISSING-DEP"]
    if args.list:
        for tgt, verdict, probe, why in sorted(rows):
            print(f"{verdict:12s} {tgt:28s} {probe}  ({why})")
        print()
    print(f"{len(rows)} make target(s) run a probe needing {IMAGE}; "
          f"{len(rows) - len(bad)} declare $({DEP}), {len(bad)} do not")
    for tgt, _v, probe, why in sorted(bad):
        print(f"  MISSING-DEP  {tgt}: runs {probe} ({why}) with no $({DEP})")
    if bad:
        print(f"\nFIX: add $({DEP}) to each target's prerequisites. "
              f"`disk/{IMAGE}` is generated, not tracked.")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
