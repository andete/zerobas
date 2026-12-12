#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_patch_freshness.py — the shipped BASIC deliverable must match the
sources that are committed beside it.

`dist/zerobas-main-eu.ips` / `.bps` are the shipped BASIC (Makefile header): the
merged repack main ROM diffed against the pristine stock C-BIOS from the pinned
tag. `make release` regenerates them; the Makefile calls that the maintainer's
step before committing a basic/ change. Nothing enforced it, and two ROM-moving
commits shipped without the pair while `make gates` stayed green. Staging with
`git add <paths>` instead of `git add -A` is enough to cause that. The fix is
to remove the blindness, not the omission.

Why it regenerates instead of looking at the tree: `build_patches.py --main`
writes the pair in place in dist/, and `$(MAIN_ROM)` is a real file rule
every gate depends on, so by the time a battery finishes the working copy of the
pair is already refreshed. Comparing the working copy against the sources cannot
see a defect that lives in what was committed. So this regenerates hermetically
(through build_patches.py's own code path, into a temp dir, touching neither
`build/` nor the tracked files) and compares against both the working copy and
HEAD.

The three states (R = regenerated, W = working copy, H = the blob at HEAD):

  R != W            Stale in your tree: a source changed and the pair was never
                    rebuilt. Always a finding. -> `make patches`
  R == W, W != H,
    sources CLEAN   Stale in the last commit: the build refreshed the working
                    copy, the commit did not carry it. -> stage the pair and
                    amend/commit it
  R == W, W != H,
    sources DIRTY   Deferred, and said out loud: mid-slice with uncommitted
                    sources HEAD is expected to disagree. The working-copy
                    clause still ran.

"Sources clean" is asked of make, not of a hand-written list: the prerequisites
of `$(MAIN_ROM)` come out of `make -pn`'s database, so the condition follows the
Makefile. The check is therefore only as complete as that prerequisite list. A
source missing from it reads as clean, the check then compares R against H and
goes red, which points at the real gap. The failure direction is loud, not
silent.

Skip, never pass: regenerating needs a C-BIOS checkout (CBIOS=<path>), and
`patches` is deliberately not a prerequisite of `machines` so the build stays
usable without one (docs/archive/spec-lean-retire-s2-switch.md §4.4). With no
checkout this prints `GATE-SKIPPED:` and exits 0, and `tools/run_gates.py` reads
that sentinel and counts the unit as skipped, not green. A check that silently
passes when it cannot run is worse than nothing.

Exit status: 0 = fresh (or skipped), 1 = stale, 2 = the instrument is broken
(git unusable, the regeneration itself failed, the prerequisite query came back
empty).

Usage:  python3 tools/check_patch_freshness.py [--cbios PATH] [--keep]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "probes" / "lib"))
import probe_tmp                       # noqa: E402,F401  (sets tempfile.tempdir)
import omsx_preflight                  # noqa: E402

# Each entry is a generated file that is also tracked, which can go stale in a
# commit while the build silently refreshes it for every reader. The set is
# enumerated from make's own database (a tracked path that is also a Makefile
# target, outside build/); the class has these members:
#
#   dist/zerobas-main-eu.{ips,bps}   deliverable "main"
#   tape/zerobas-tape-msx1.{ips,bps} deliverable "tape"
#   sub/basic-resident-abi.inc       deliverable "abi"
#   disk/basic-resident-abi.inc      deliverable "abi-disk"
#   sub/math-coeffs.inc              deliverable "coeffs"
#
# The skip conditions differ: the main pair needs a C-BIOS source checkout to
# regenerate, the tape pair only needs a stock ROM, which `resolve_stock()` finds
# inside openMSX. Folding them under one skip would silently un-measure the tape
# half. The abi .inc files self-heal on every build (their rule regenerates them
# from build/basic-reloc.sym), so staleness shows only as a dirty working tree
# and as committed addresses that are wrong for anyone reading the file.
DELIVERABLES = [
    dict(name="main", needs_cbios=True, floor=20,
         make_target="build/zerobas-main-eu.rom",
         pair=["dist/zerobas-main-eu.ips", "dist/zerobas-main-eu.bps"],
         build=["--main"]),
    dict(name="tape", needs_cbios=False, floor=2,
         make_target="tape/zerobas-tape-msx1.ips",
         pair=["tape/zerobas-tape-msx1.ips", "tape/zerobas-tape-msx1.bps"],
         build=["--tape"]),
    # `make_target` names the staleness question, not the shipped file, and for
    # the abi entries they differ. The .inc's own prerequisites are the sym file
    # and the generator, neither a tracked source, so a dirty check against them
    # would be vacuous and every mid-slice HEAD mismatch would read as a hard
    # failure. "May HEAD legitimately disagree right now?" is answered by the
    # tracked sources of `build/basic-reloc.sym`.
    dict(name="abi", needs_cbios=False, floor=20,
         make_target="build/basic-reloc.sym",
         pair=["sub/basic-resident-abi.inc"],
         extra_sources=["tools/gen_resident_abi.py"],
         regen="abi", abi_profile="sub", needs=["build/basic-reloc.sym"]),
    # The disk ROM's bridge is the same kind of generated file as the sub one.
    dict(name="abi-disk", needs_cbios=False, floor=20,
         make_target="build/basic-reloc.sym",
         pair=["disk/basic-resident-abi.inc"],
         extra_sources=["tools/gen_resident_abi.py"],
         regen="abi", abi_profile="disk", needs=["build/basic-reloc.sym"]),
    # The coefficients depend on nothing but their generator, so a floor of 1 is
    # the true floor; the R != W clause catches an un-regenerated edit anyway.
    dict(name="coeffs", needs_cbios=False, floor=1,
         make_target="sub/math-coeffs.inc",
         pair=["sub/math-coeffs.inc"],
         regen="coeffs", subdir="sub"),
]


def sid(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:8]


def git(*args, check=True):
    p = subprocess.run(["git", "-C", str(ROOT), *args],
                       capture_output=True, text=True)
    if check and p.returncode != 0:
        print(f"INSTRUMENT: git {' '.join(args)} failed:\n{p.stderr}")
        sys.exit(2)
    return p


def prereqs_of(target: str) -> list[str]:
    """A target's prerequisites, from make's own database."""
    p = subprocess.run(["make", "-pn", target],
                       cwd=ROOT, capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if line.startswith(target + ":"):
            rhs = line.split(":", 1)[1]
            rhs = rhs.split("|", 1)[0]          # drop order-only prerequisites
            return sorted(set(rhs.split()))
    return []


def dirty_tracked(paths: list[str]) -> list[str]:
    """Which of `paths` differ from HEAD (staged or not)."""
    if not paths:
        return []
    out = git("status", "--porcelain", "--untracked-files=no", "--", *paths).stdout
    return sorted(line[3:].strip() for line in out.splitlines() if line.strip())


def head_blob(path: str) -> bytes | None:
    p = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{path}"],
                       capture_output=True)
    return p.stdout if p.returncode == 0 else None


def check(d, cbios, keep) -> int:
    """One deliverable: regenerate hermetically, compare against tree and HEAD."""
    label = d["name"]
    for need in d.get("needs", []):
        if not (ROOT / need).exists():
            print(f"GATE-SKIPPED: {need} is not built, so the {label} artifact "
                  f"cannot be regenerated and its freshness is UNMEASURED. "
                  f"`make {need}` to measure it.")
            return 0
    if d["needs_cbios"] and cbios is None:
        print(f"GATE-SKIPPED: no C-BIOS checkout — the {label} artifact cannot "
              f"be regenerated, so its freshness is UNMEASURED. Point "
              f"CBIOS=<checkout> at one to measure it.")
        return 0
    for f in d["pair"]:
        if not (ROOT / f).exists():
            print(f"FAIL: {f} is missing from the tree. It is a generated "
                  f"deliverable; regenerate it with `make {f}`.")
            return 1
    prereqs = prereqs_of(d["make_target"])
    # The generator is a source, but make's database for this target does not
    # say so: `abi`/`abi-disk` take their prerequisites from
    # `build/basic-reloc.sym`, whose recipe knows nothing about
    # `tools/gen_resident_abi.py` (it appears only in the .inc's own rule). Left
    # out, a generator change reads as "sources clean" and the group goes red
    # with "stale in the last commit".
    prereqs = sorted(set(prereqs) | set(d.get("extra_sources", ())))
    if len(prereqs) < d["floor"]:
        print(f"INSTRUMENT: make reported {len(prereqs)} prerequisite(s) for "
              f"{d['make_target']}, floor is {d['floor']}. The sources-clean "
              f"condition would be vacuously true.")
        return 2
    dirty = dirty_tracked(prereqs)

    work = tempfile.mkdtemp(prefix=f"patch-freshness-{label}-")
    try:
        print(f"[{label}] regenerating from {len(prereqs)} source(s) into {work} ...")
        cwd = None
        if d.get("regen") == "abi":
            argv = [sys.executable, str(ROOT / "tools" / "gen_resident_abi.py"),
                    str(ROOT / "build" / "basic-reloc.sym"),
                    os.path.join(work, "basic-resident-abi.inc"),
                    f"--profile={d.get('abi_profile', 'sub')}"]
        elif d.get("regen") == "coeffs":
            # Run the shipped path, not the dry-run branch. gen_math_coeffs.py
            # writes to the relative path `sub/math-coeffs.inc`, so running it
            # from `work` redirects `--emit` there and the gate scores the same
            # branch the Makefile does. The dry run would leave the only branch
            # that writes the tracked file unmeasured, and differs by a
            # trailing newline.
            os.makedirs(os.path.join(work, "sub"), exist_ok=True)
            argv, cwd = [sys.executable,
                         str(ROOT / "tools" / "gen_math_coeffs.py"), "--emit"], work
        else:
            argv = [sys.executable, str(ROOT / "tools" / "build_patches.py"),
                    *d["build"], "--out-dir", work]
            if d["needs_cbios"]:
                argv += ["--cbios", str(cbios)]
        # A list literal is exempt from the preflight rule; a variable is not:
        # `make preflight-check` cannot read `argv` to prove it is not an
        # emulator launch. guarded() is a passthrough here and is required at
        # every spawn site (docs/spec-probe-preflight.md §3.5).
        p = subprocess.run(omsx_preflight.guarded(argv), cwd=cwd,
                           capture_output=True, text=True)
        if p.returncode != 0:
            print(f"INSTRUMENT: the {label} regeneration itself failed — nothing "
                  f"was measured:\n" + p.stdout[-3000:] + p.stderr[-3000:])
            return 2

        rc, notes = 0, []
        for f in d["pair"]:
            regen = (Path(work) / d.get("subdir", "") / Path(f).name).read_bytes()
            wc = (ROOT / f).read_bytes()
            head = head_blob(f)
            if regen != wc:
                # Sizes do not discriminate (both sides can have the same byte
                # count), so ids are sha256[:8], the project's ROM convention.
                print(f"FAIL {f}: STALE IN YOUR TREE — the tracked file is "
                      f"{sid(wc)}, regenerating from the current sources gives "
                      f"{sid(regen)}. Run `make {f}` and commit it WITH "
                      f"the source change.")
                rc = 1
            elif head is None:
                notes.append(f"{f}: not in HEAD (new file) — working copy fresh.")
            elif regen != head:
                if dirty:
                    notes.append(f"{f}: working copy fresh; the HEAD comparison "
                                 f"is DEFERRED — {len(dirty)} source(s) are "
                                 f"uncommitted ({', '.join(dirty[:4])}"
                                 f"{' …' if len(dirty) > 4 else ''}).")
                else:
                    print(f"FAIL {f}: STALE IN THE LAST COMMIT. Every source is "
                          f"clean, your working copy is fresh, and HEAD's copy is "
                          f"NOT — the build refreshed the file and the commit did "
                          f"not carry it. Stage and commit it.")
                    rc = 1
            else:
                notes.append(f"{f}: fresh in the tree and at HEAD "
                             f"({sid(regen)}, {len(regen)} B).")
        for n in notes:
            print("  " + n)
        return rc
    finally:
        if keep:
            print(f"  (kept: {work})")
        else:
            shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cbios", default=os.environ.get("CBIOS", "~/projects/cbios"),
                    help="C-BIOS checkout (default $CBIOS or ~/projects/cbios)")
    ap.add_argument("--keep", action="store_true",
                    help="keep the regenerated file(s) for inspection")
    ap.add_argument("--only",
                    help="check just this one (" +
                         "|".join(d["name"] for d in DELIVERABLES) + ")")
    a = ap.parse_args()

    c = Path(os.path.expanduser(a.cbios))
    cbios = c if ((c / ".git").exists() or (c / "src").exists()) else None

    ds = [d for d in DELIVERABLES if not a.only or d["name"] == a.only]
    if not ds:
        sys.exit(f"no such deliverable: {a.only}")
    worst = 0
    for d in ds:
        rc = check(d, cbios, a.keep)
        worst = 2 if 2 in (worst, rc) else max(worst, rc)
    if worst == 0:
        names = "/".join(d["name"] for d in ds)
        print(f"patch-freshness: the shipped {names} deliverable(s) match their "
              f"sources.")
    return worst


if __name__ == "__main__":
    sys.exit(main())
