#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-GATEWT -- gate a COMMIT in a worktree of its own, so work goes on here meanwhile.

    python3 tools/gate_wt.py --tier full|scoped|static|docs [--rev REV] [--no-knives]
    python3 tools/gate_wt.py --tier rerun-red --from SHA [--rev REV]   # D-GATERERUN: a FULL's reds alone

`rerun-red` (Joost 2026-12-04): SHA's FULL went red, the reds were bookkeeping, and SHA..REV changed no code (the ROM
trees, probes/ tests/ tools/, the Makefile -- RERUN_FROZEN). It re-runs ONLY those reds at REV and, green, writes the
records a green FULL writes. Refused otherwise, with the reason.

The tier is always named by the caller and is exactly what runs: this tool never picks one and never changes
one. Which tier a change needs is the caller's decision (docs/roadmap.md); `tools/pick_gates.py` only advises.

Why the old rule was "touch nothing in the repo while a gate runs": the installed
openMSX machines name THIS checkout's build/*.rom by absolute path, so a plain `make`
here changed what a running gate booted, and `make repack-machine` rewrote the shared
machine XMLs. openMSX reads `$OPENMSX_USER_DATA` as its user share dir (machines,
extensions, settings.xml, systemroms), so the gate worktree gets machines of its OWN
under the SAME names (tools/openmsx_paths.find_user_share and every site that uses it).

What a run does, in order (the log: scratchpad/gate_wt/<sha>.log, and its last line
is the verdict, `GATEWT <sha> GREEN` or `GATEWT <sha> RED: ...`):
  0. the base: the last PUSHED commit (`git merge-base REV @{upstream}`), so every
     unpushed commit up to REV is planned and knifed together;
  1. a detached worktree at REV beside this checkout (`../zerobas-gate`, or
     $ZEROBAS_GATE_WT), reset hard and `git clean -fdx`'d: a CLEAN build every time;
  2. a private share in it: the user share's `machines/` and `extensions/` COPIED with
     this checkout's path rewritten to the worktree's, `settings.xml` copied (the
     user's own is never written), everything else (systemroms, scripts, ...) linked;
  3. the gate state run_gates keeps under scratchpad/ (gate_last_green.json,
     gate_pins/) copied in;
  4. `make repack-machine test-dsk` there (the test disks are generated, untracked);
  5. a commit touching basic/ sub/ disk/: the knives (kwknife --all, --allfn) and the
     tape corpus ($TAPECORPUS_DIR, required), as the loop does before a commit, then `make tiers-md` against the
     re-pinned knives (2026-11-28: the tier sheet is generated from the pin). A TRACKED file they change (the
     knife pin, the tier sheet) is reported and copied to scratchpad/gate_wt/<sha>.changed/: the
     battery then gates the tree WITH it, and the commit is amended with those exact
     bytes before the push;
  6. the gate. First: when a `scoped` / `static` / `docs` run builds ROMs byte-identical to ones a green `scoped` or
     `full` gate passed (scratchpad/gate_wt/rom_green.json), no battery runs -- only the changed tests/test_*.py
     and a compile of every changed .py (Joost 2026-12-07). Otherwise: `full` is run_gates --full plus the five excluded suites; `scoped` is `make gates-scoped`,
     the suites the change reaches, and it goes RED (refused) when tools/pick_gates.py plans FULL for the
     change -- a SCOPED run never turns into a FULL one; `static` is run_gates --static; `docs` (D-GATEKNIFESKIP (2),
     2026-12-02) is run_gates --docs -- only the units that read prose -- and is REFUSED, before any
     worktree work, unless every path of base..REV passes tools/docs_tier.py's allowlist (docs/**/*.md
     outside the spec-page trees, todo/{open,done,history}/*.md, TODO.md, scratchpad/*.md); the refusal names
     each offending path and exits 1, so a code change can never be gated by it;
  7. on green, the gate state copied back (the full-green record is what later
     skips are proven against).

While this runs, this checkout may run emulator probes too (Joost, 2026-11-10: "I
thought we solved that restriction?"): the worktree has its own machines and, through
ZEROBAS_TMP, its own probe temp root. What can still collide is a suite with a
hard-coded /tmp name (beeptrace, playtrace, zpu ...) run in BOTH places at once --
so here, run probes and single suites, never the battery or a suite the gate is in
the middle of. Builds, unit tests and the static tools were always fine.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import openmsx_paths  # noqa: E402
import docs_tier  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402

WT = os.path.abspath(os.environ.get("ZEROBAS_GATE_WT")
                     or os.path.join(os.path.dirname(ROOT), "zerobas-gate"))
OUTDIR = os.path.join(ROOT, "scratchpad", "gate_wt")
# D-GATEKNIFESKIP (2026-11-17): the knives and the tape corpus read only the built ROM images
# (and their .sym) and their own harness. A pass is remembered by a hash of exactly those, and a
# commit whose build hashes the same skips them: the same bytes were already knifed. A docs /
# probe commit stacked on unpushed ROM commits re-ran ~3.5 min of knives for nothing.
KNIFE_STAMP = os.path.join(OUTDIR, "knife_inputs.json")


# D-GATERERUN (2026-12-04): what may differ between a red FULL and the commit its reds are re-run on -- nothing a
# battery unit reads as code: the ROM trees and run_gates' fingerprinted sources.
RERUN_FROZEN = ("basic/", "sub/", "disk/", "tape/", "cbios-repack/", "probes/", "tests/", "tools/", "Makefile",
                "scratchpad/paint_stopwatch.py")


def rerun_targets(log_text: str, changed: list[str], excluded5=None) -> tuple[list[str], str]:
    """-> (the make targets to re-run, "") or ([], why refused). Pure: the selftest drives it."""
    excluded5 = EXCLUDED5 if excluded5 is None else excluded5
    if "--- gate FULL:" not in log_text:
        return [], "that log ran no FULL battery"
    verdict = [ln for ln in log_text.splitlines() if ln.startswith("GATEWT ")]
    if not verdict or " RED: " not in verdict[-1]:
        return [], "that FULL did not end RED"
    fails = verdict[-1].split(" RED: ", 1)[1].split(" (log ")[0].split(", ")
    by_name = {t.split()[0]: t for t in excluded5}
    out = []
    for f in fails:
        if f == "full battery":
            red = [ln for ln in log_text.splitlines() if ln.startswith("RED: ")]
            if not red:
                return [], "the battery's own `RED:` line is missing"
            out += red[-1][5:].split()
        elif f in by_name:
            out.append(by_name[f])
        else:
            return [], f"{f!r} is not a battery unit (build / knives / corpus / tier sheet reds re-run as a gate)"
    frozen = [p for p in changed if p.startswith(RERUN_FROZEN)]
    if frozen:
        return [], f"the code changed since that FULL: {' '.join(frozen[:4])} -- gate it"
    return out, ""


def _selftest() -> int:
    bad = 0
    LOG = "--- gate FULL: x\nRED: todo-marker-check ramatlas-acceptance\nGATEWT 3929802e RED: full battery (log x)\n"
    X5 = ("bdos-acceptance", "fmtdos-acceptance CHOICES=1,4")
    rr = (("D-GATERERUN the battery's reds, docs changed since", (LOG, ["todo/open/x.md"]),
           ["todo-marker-check", "ramatlas-acceptance"]),
          ("D-GATERERUN an excluded-five red keeps its arguments",
           (LOG.replace("full battery", "full battery, fmtdos-acceptance"), []),
           ["todo-marker-check", "ramatlas-acceptance", "fmtdos-acceptance CHOICES=1,4"]),
          ("D-GATERERUN NEGATIVE: a ROM tree changed since", (LOG, ["disk/kernel.asm"]), []),
          ("D-GATERERUN NEGATIVE: a fingerprinted tool changed since", (LOG, ["tools/x.py"]), []),
          ("D-GATERERUN NEGATIVE: a knife red", (LOG.replace("full battery", "knives"), []), []),
          ("D-GATERERUN NEGATIVE: a SCOPED log", (LOG.replace("gate FULL", "gate SCOPED"), []), []),
          ("D-GATERERUN NEGATIVE: a GREEN log", ("--- gate FULL: x\nGATEWT 1 GREEN\n", []), []))
    for label, args, want in rr:
        got = rerun_targets(*args, excluded5=X5)[0]
        bad += got != want
        print(f"  {'ok  ' if got == want else 'FAIL'}  {label}: {got}")
    kh = (("knives run when only the knife harness changed", ["probes/lib/knife_guard.py"], True),
          ("knives run when a sweep row file changed", ["probes/basic/kwsweep_rows_3.py"], True),
          ("NEGATIVE: an unrelated tool does not trigger them", ["tools/tool_index.py"], False))
    for label, ch, want in kh:
        got = knife_harness_changed(ch)
        bad += got != want
        print(f"  {'ok  ' if got == want else 'FAIL'}  {label}: {got}")
    arms = rr + kh
    print(f"{len(arms) - bad}/{len(arms)} selftest arms pass")
    return 1 if bad else 0
KNIFE_HARNESS = ("scratchpad/kwknife.py", "probes/lib/knife_guard.py", "scratchpad/knife_guard.py", "tools/tier_table.py",
                 "probes/basic/basic_probe_kwsweep.py", "scratchpad/tapecorpus_run.py")


def knife_harness_changed(changed: list[str]) -> bool:
    """True when the commit touches a file knife_key hashes as harness: such a change must run the knives
    even when no ROM tree changed, or the harness is never exercised."""
    return any(f in KNIFE_HARNESS or re.fullmatch(r"probes/basic/kwsweep_rows_\d+\.py", f) for f in changed)


def knife_key(wt: str) -> str:
    """sha256 over the built ROMs, their .sym files and the knife / corpus harness, by path."""
    files = sorted(glob.glob(os.path.join(wt, "build", "*.rom"))
                   + glob.glob(os.path.join(wt, "build", "*.sym")))
    if not files:
        raise SystemExit("FAIL: knife_key: no built ROM in the worktree -- refusing to key a skip "
                         "on an empty build")
    h = hashlib.sha256()
    harness = [os.path.join(wt, x) for x in KNIFE_HARNESS]
    harness += sorted(glob.glob(os.path.join(wt, "probes", "basic", "kwsweep_rows_*.py")))   # the sweep's rows
    for f in files + harness:
        h.update(os.path.relpath(f, wt).encode() + b"\0")
        h.update(open(f, "rb").read())
    return h.hexdigest()
# Joost 2026-12-07: when every built ROM is byte-identical to one a gate passed and the bookkeeping is green,
# no battery runs ("if we get a byte-identical rom, why run any gate at all?"); changed tool / test code runs alone.
ROM_STAMP = os.path.join(OUTDIR, "rom_green.json")


def rom_key(wt: str) -> str:
    """sha256 over the built ROM images (build/*.rom, *.bin), by path; .sym and the harness are not in it."""
    files = sorted(glob.glob(os.path.join(wt, "build", "*.rom")) + glob.glob(os.path.join(wt, "build", "*.bin")))
    if not files:
        raise SystemExit("FAIL: rom_key: no built ROM in the worktree")
    h = hashlib.sha256()
    for f in files:
        h.update(os.path.relpath(f, wt).encode() + b"\0")
        h.update(open(f, "rb").read())
    return h.hexdigest()


def changed_code_argvs(changed: list[str], root: str = ROOT) -> list[list[str]]:
    """What a byte-identical gate still runs: each changed tests/test_*.py, every test that names a changed file
    (test_docs_tier reads run_gates.py: a unit added there went unclassified past a skipped battery, 2026-12-07),
    and a compile of every changed .py."""
    py = [f for f in changed if f.endswith(".py")]
    names = {os.path.splitext(os.path.basename(f))[0] for f in changed
             if f.endswith((".py", ".txt", ".json")) or os.path.basename(f) == "Makefile"}
    tests = set(f for f in py if f.startswith("tests/test_"))
    for t in glob.glob(os.path.join(root, "tests", "test_*.py")):
        txt = open(t, errors="replace").read()
        if any(re.search(rf"\b{re.escape(n)}\b", txt) for n in names):
            tests.add(os.path.relpath(t, root))
    out = [["python3", f] for f in sorted(tests)]
    if py:
        out.append(["python3", "-m", "py_compile", *py])
    return out


LOCK = os.path.join(OUTDIR, "running.pid")
STATE = ("scratchpad/gate_last_green.json", "scratchpad/gate_pins")
SWEEP_PINS = ("build/sweeps-rom.txt", "build/kwsweep-verdicts.json", "build/kwtime.json", "build/kwram.json")
REWRITE_DIRS = ("machines", "extensions")
ROM_TREES = ("basic/", "sub/", "disk/", "tape/", "cbios-repack/")   # = pick_gates.ROM_TREES (D-TAPEPLAN)
# ⚖️ Joost 2026-11-27 (memory ruled-test-vs-build-balance): the tape corpus only when the MAIN ROM changed --
# a disk-ROM-only commit runs the knives, not the tape corpus
MAIN_ROM_TREES = ("basic/", "sub/", "tape/", "cbios-repack/")
# files under basic/ that ONLY the disk ROM assembles: a change to them is not a main-ROM change (the tape corpus was
# demanded three times on 2026-12-02 for basic/fat-prim-body.inc, whose sub-ROM copy went 2026-10-19). Checked at each
# run: a file listed here that something outside disk/ includes makes the gate refuse (disk_only_check).
# 2026-12-03: and every other basic/ file only disk/ includes -- e73a5bd1's FULL went RED on "tape corpus" for a
# carve in basic/fat-delete-body.inc alone (scratchpad/AE_ch_gatewt.out).
DISK_ONLY_BASIC = ("basic/fat-prim-body.inc", "basic/fat-delete-body.inc", "basic/fatfits-body.inc",
                   "basic/fatio-body.inc", "basic/sv-bsvdisk.inc", "basic/sv-diskwr.inc", "basic/sv-savdisk.inc")


def disk_only_check(root: str) -> list[str]:
    """Each DISK_ONLY_BASIC file must be `include`d (a real line, not a comment) only from disk/."""
    bad = []
    for f in DISK_ONLY_BASIC:
        name = os.path.basename(f)
        for d in ("basic", "sub", "tape", "cbios-repack"):
            for path in glob.glob(os.path.join(root, d, "**", "*.*"), recursive=True):
                if not path.endswith((".asm", ".inc")):
                    continue
                for ln in open(path, errors="replace"):
                    code = ln.split(";", 1)[0]
                    if "include" in code and name in code:
                        bad.append(f"{os.path.relpath(path, root)} includes {f}")
    return bad
EXCLUDED5 = ("bdos-acceptance", "bdos-cfhost-acceptance", "bdos-nobasic-acceptance", "diskbasic-acceptance", "fat-error-acceptance",
             "input-devices-acceptance",
             "dskfmt-acceptance CHOICES=1,4",
             "fmtdos-acceptance CHOICES=1,4")   # D-DSKFMT: the two extremes (1 side x 40,
                                                # 2 x 80); all four take ~15 min


def git(*args, cwd=ROOT, check=True):
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def user_share_real() -> str:
    """The user's OWN share dir -- never the private one, even when run nested."""
    return os.path.join(openmsx_paths.find_user(), "share")


def seed_share(dst: str) -> None:
    src = user_share_real()
    os.makedirs(dst)
    old, new = ROOT + "/", WT + "/"
    for name in sorted(os.listdir(src)):
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if name in REWRITE_DIRS and os.path.isdir(s):
            os.makedirs(d)
            for fn in sorted(os.listdir(s)):
                fs = os.path.join(s, fn)
                if not os.path.isfile(fs):
                    os.symlink(fs, os.path.join(d, fn))
                    continue
                with open(fs, "rb") as fh:
                    blob = fh.read()
                with open(os.path.join(d, fn), "wb") as fh:
                    fh.write(blob.replace(old.encode(), new.encode()))
        elif name == "settings.xml":
            shutil.copyfile(s, d)           # openMSX rewrites it on exit: a COPY
        else:
            os.symlink(s, d)


def stamp_only(old: str, new: str) -> bool:
    """True when two JSON texts differ in nothing but a top-level "written" stamp."""
    try:
        a, b = json.loads(old), json.loads(new)
    except ValueError:
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        a.pop("written", None)
        b.pop("written", None)
    return a == b


def _pin_written(raw):
    """a sweep pin's own `written` stamp ("YYYY-MM-DD HH:MM:SS", sortable), or None"""
    if not raw:
        return None
    m = re.search(rb'"written"\s*:\s*"([^"]+)"', raw)
    return m.group(1) if m else None


def copy_state(src_root: str, dst_root: str) -> None:
    for rel in STATE:
        s, d = os.path.join(src_root, rel), os.path.join(dst_root, rel)
        if os.path.isdir(s):
            shutil.copytree(s, d, dirs_exist_ok=True)
        elif os.path.isfile(s):
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--tier", choices=("full", "scoped", "static", "docs", "rerun-red"))
    ap.add_argument("--from", dest="from_sha", default="",
                    help="rerun-red: the commit whose FULL went red only on what is re-run (D-GATERERUN)")
    ap.add_argument("--no-knives", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="the rerun-red arms, nothing gated")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    if not a.tier:
        ap.error("--tier is required: the caller names the tier, this tool never picks one")

    os.makedirs(OUTDIR, exist_ok=True)
    if os.path.exists(LOCK):
        pid = int(open(LOCK).read().split()[0])
        try:
            os.kill(pid, 0)
            sys.exit(f"REFUSE: a gate_wt run is live (pid {pid}); one at a time")
        except ProcessLookupError:
            pass                            # stale lock
    with open(LOCK, "w") as fh:
        fh.write(f"{os.getpid()} {time.time():.0f}\n")
    try:
        prune_outdir()
        return run(a)
    finally:
        os.remove(LOCK)


PRUNE_DAYS = 14
RUN_ENTRY = re.compile(r'^[0-9a-f]{8}\.(log|changed)$')


def prune_outdir() -> None:
    """Drop run logs and .changed/ copies older than PRUNE_DAYS: this directory is the
    tool's working output, not evidence (a log worth keeping is copied out and cited).
    The .changed/ of the knife stamp's run is kept whatever its age: a byte-identical
    later run brings it in."""
    try:
        keep = (json.load(open(KNIFE_STAMP)).get("sha") or "")[:8]
    except (OSError, ValueError):
        keep = ""
    cutoff = time.time() - PRUNE_DAYS * 86400
    for name in os.listdir(OUTDIR):
        path = os.path.join(OUTDIR, name)
        if not RUN_ENTRY.match(name) or name == f"{keep}.changed" or os.path.getmtime(path) >= cutoff:
            continue
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)


def run(a) -> int:
    sha = git("rev-parse", a.rev).strip()
    short = sha[:8]
    # the base is the last PUSHED commit: with two unpushed commits the parent alone
    # would plan (and knife) only the second one
    parent = git("merge-base", sha, "@{upstream}").strip()
    log_path = os.path.join(OUTDIR, f"{short}.log")
    log = open(log_path, "w", buffering=1)

    def say(msg):
        print(msg, flush=True)
        log.write(msg + "\n")

    def sh(argv, env, what):
        say(f"--- {what}: {' '.join(argv)}")
        t0 = time.time()
        r = subprocess.run(omsx_preflight.guarded(argv), cwd=WT, env=env, stdout=log,
                           stderr=subprocess.STDOUT)
        say(f"--- {what}: rc={r.returncode} ({time.time() - t0:.0f} s)")
        return r.returncode

    say(f"GATEWT {short}: worktree {WT}, tier {a.tier}")
    rerun = []
    if a.tier == "rerun-red":
        old = git("rev-parse", a.from_sha).strip() if a.from_sha else ""
        old_log = os.path.join(OUTDIR, f"{old[:8]}.log")
        if not old or not os.path.isfile(old_log):
            say(f"GATEWT {short} REFUSED: --tier rerun-red needs --from SHA with a gate log ({old_log or 'none'})")
            return 1
        rerun, why = rerun_targets(open(old_log, errors="replace").read(),
                                   [f for f in git("diff", "--name-only", old, sha).splitlines() if f])
        if not rerun:
            say(f"GATEWT {short} REFUSED: --tier rerun-red from {old[:8]}: {why}")
            return 1
        say(f"rerun-red: {old[:8]}'s FULL went red only on {' '.join(rerun)}; {old[:8]}..{short} leaves the code alone")
        a.no_knives = True                  # the code is unchanged: the red FULL's knives stand
    if a.tier == "docs":
        bad = docs_tier.refusals(docs_tier.range_changes(parent, sha), docs_tier.range_reader(parent, sha))
        if bad:
            for p, why in bad:
                say(f"  {p}: {why}")
            say(f"GATEWT {short} REFUSED: --tier docs, {len(bad)} path(s) of {parent[:8]}..{short} are not prose "
                f"(tools/docs_tier.py) -- gate it with --tier static")
            return 1
    if not os.path.isdir(os.path.join(WT, ".git")) and not os.path.isfile(os.path.join(WT, ".git")):
        git("worktree", "add", "--detach", WT, sha)
    git("checkout", "-q", "--detach", "-f", sha, cwd=WT)
    git("reset", "-q", "--hard", sha, cwd=WT)
    # ⏱ D-STATICSLOW (2) (2026-11-22): the keyword-sweep pins and the ROM they were measured on survive the clean.
    # Wiped, run_gates found "no recorded ROM" every time and re-ran kwsweep in EVERY gate, docs-only ones too
    # (162 s in 77d3567a's). Kept, its D-PINSTALE check still re-measures whenever the built ROM is another.
    git("clean", "-q", "-fdx", "-e", "build/sweeps-rom.txt", "-e", "build/kwsweep-verdicts.json",
        "-e", "build/kwtime.json", "-e", "build/kwram.json", cwd=WT)
    share = os.path.join(WT, ".omsx-share")
    seed_share(share)
    copy_state(ROOT, WT)
    # The slow sweeps' pins, from THIS checkout when they are newer than the worktree's own (kept across its clean,
    # above): `make gates-sweeps` runs in the checkout, and a worktree that rendered docs/tier-status.md from its
    # older kwtime / kwram reds tiers-md-check on the very commit that stages the fresh render (2026-11-23).
    # The pin's own ROM record goes with it, so D-PINSTALE still re-measures when the built ROM is another.
    # NOT by mtime: run_gates restores the pins it kept across its own wipe with a plain write, so a STALE pin in
    # the worktree carries a recent mtime (the first version of this compared mtimes and copied nothing). The
    # sweeps run in the checkout, so its pin wins whenever the two differ -- unless both record when they were
    # written and the worktree's is the later.
    for rel in SWEEP_PINS:
        s_, d_ = os.path.join(ROOT, rel), os.path.join(WT, rel)
        if not os.path.isfile(s_):
            continue
        sb = open(s_, "rb").read()
        db = open(d_, "rb").read() if os.path.isfile(d_) else None
        if sb == db or (_pin_written(db) and _pin_written(sb) and _pin_written(db) > _pin_written(sb)):
            continue
        os.makedirs(os.path.dirname(d_), exist_ok=True)
        open(d_, "wb").write(sb)
    # ZEROBAS_TMP: the probes' shared temp root (probe_tmp) is the worktree's own, so a
    # probe run in the main checkout meanwhile cannot meet the gate's files there
    # OUTSIDE every checkout: refcache-check's arms tell a repo-built ROM from a
    # foreign one by path, and a temp root inside the worktree read as repo-built
    # (KS2 / KS6 red, the first gate run with it)
    tmp = os.path.join(tempfile.gettempdir(), "zerobas-gatewt")
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, OPENMSX_USER_DATA=share, ZEROBAS_GATE_BASE=parent,
               ZEROBAS_TMP=tmp, PYTHONUNBUFFERED="1",
               # 🔴 (2026-11-26): its EXCLUDED5 run here is outside run_gates, whose REFS mode does not reach it --
               # the default mode serves zerobas readings from the store (pick_gates had the same hole)
               ZEROBAS_REFCACHE=os.environ.get("ZEROBAS_REFCACHE") or "refs")
    fails = []

    # test-dsk: disk/test720.dsk and empty720.dsk are GENERATED and untracked, so a
    # cleaned worktree has none -- the knives' disk rows read NO-VERDICT without them
    # (the first ROM run of this tool, 2026-11-10: 21 cuts)
    if sh(["make", "-s", "repack-machine", "test-dsk"], env, "build + repack"):
        fails.append("build")
    changed = [f for f in git("diff", "--name-only", parent, sha).splitlines() if f]
    rom = any(f.startswith(ROM_TREES) for f in changed)
    bad = disk_only_check(WT)
    if bad:
        fails.append("DISK_ONLY_BASIC is wrong: " + "; ".join(bad))
    main_rom = any(f.startswith(MAIN_ROM_TREES) and f not in DISK_ONLY_BASIC for f in changed)
    key = knife_key(WT) if not fails and (rom or knife_harness_changed(changed)) and not a.no_knives else None
    try:
        last = json.load(open(KNIFE_STAMP)) if key else {}
    except (OSError, ValueError):
        last = {}
    if key and last.get("key") == key:
        say(f"knives + tape corpus SKIPPED: the built ROMs and the knife / corpus harness are "
            f"byte-identical to the last passing run ({last.get('sha')}; D-GATEKNIFESKIP)")
        key = None
        # D-GATERERUN (2026-12-04): what that run's knives MOVED (the pin, the tier sheet) is this tree's too. Not
        # brought in, the battery gated the commit WITHOUT them and tiers-md-check went red on a re-pin already made
        # (22c7d929, after 59bee1a9's knives).
        prev = os.path.join(OUTDIR, f"{last.get('sha')}.changed")
        if os.path.isdir(prev):
            got = []
            for dp, _dn, fns in os.walk(prev):
                for fn in fns:
                    rel = os.path.relpath(os.path.join(dp, fn), prev)
                    os.makedirs(os.path.dirname(os.path.join(WT, rel)), exist_ok=True)
                    shutil.copy2(os.path.join(dp, fn), os.path.join(WT, rel))
                    got.append(rel)
            moved = [f for f in got if git("diff", "--name-only", "--", f, cwd=WT).strip()]
            if moved:
                say(f"TRACKED FILES MOVED by the knives / corpus of {last.get('sha')} (amend the commit with "
                    f"{prev}/* before the push): {' '.join(sorted(moved))}")
    ran_knives = bool(key)
    if key:
        for argv, what in ((["python3", "-u", "scratchpad/kwknife.py", "--all"], "knives"),
                           (["python3", "-u", "scratchpad/kwknife.py", "--allfn"], "fn knives")):
            if sh(argv, env, what):
                fails.append(what)
        if not main_rom:
            say("tape corpus SKIPPED: no main-ROM tree changed (Joost 2026-11-27: the tape corpus only then)")
        elif not env.get("TAPECORPUS_DIR"):
            fails.append("tape corpus (TAPECORPUS_DIR unset)")
        elif sh(["python3", "-u", "scratchpad/tapecorpus_run.py"], env, "tape corpus"):
            fails.append("tape corpus")
        # the tier sheet is GENERATED from the knife pin: regenerate it here, against the pin the knives just wrote,
        # so the battery's tiers-md-check sees a consistent pair and the sheet travels back in .changed/ with the pin.
        # Before this every disk-ROM commit went RED on tiers-md-check (the committed sheet was made with the OLD pin)
        # and was re-pinned by hand in the main tree -- the knife run twice (Joost 2026-11-28, "gate in parallel").
        if sh(["make", "-s", "tiers-md"], env, "tier sheet (against the re-pinned knives)"):
            fails.append("tiers-md")
        moved = [f for f in git("diff", "--name-only", cwd=WT).splitlines() if f]
        # a re-pin whose ONLY change is its "written" stamp is the same pin: restore it,
        # so the battery gates exactly the commit and nothing needs an amend
        for f in [m for m in moved if m.endswith(".json")]:
            if stamp_only(git("show", f"HEAD:{f}", cwd=WT), open(os.path.join(WT, f)).read()):
                git("checkout", "-q", "--", f, cwd=WT)
                moved.remove(f)
                say(f"(re-pinned {f}: only its \"written\" stamp moved -- restored)")
        if moved:
            keep = os.path.join(OUTDIR, f"{short}.changed")
            for f in moved:
                os.makedirs(os.path.dirname(os.path.join(keep, f)), exist_ok=True)
                shutil.copy2(os.path.join(WT, f), os.path.join(keep, f))
            say(f"TRACKED FILES MOVED by the knives / corpus (amend the commit with "
                f"{keep}/* before the push): {' '.join(moved)}")
    if ran_knives and not fails:            # a pass is remembered only when it PASSED
        os.makedirs(OUTDIR, exist_ok=True)
        with open(KNIFE_STAMP, "w") as fh:
            json.dump({"key": key, "sha": short, "written": time.strftime("%Y-%m-%d %H:%M")}, fh)

    ident = None
    if not fails and a.tier in ("scoped", "static", "docs"):
        try:
            ident = json.load(open(ROM_STAMP))
        except (OSError, ValueError):
            ident = {}
        ident = ident.get("sha") if ident.get("key") == rom_key(WT) else None
    if ident:
        say(f"battery SKIPPED: every built ROM is byte-identical to green {ident}; only the changed code runs")
        for argv in changed_code_argvs([f for f in changed if os.path.exists(os.path.join(WT, f))], WT):
            if sh(argv, env, " ".join(argv[:3])):
                fails.append("changed code")
    elif not fails:
        if a.tier == "full":
            if sh(["python3", "tools/run_gates.py", "--full"], env, "gate FULL"):
                fails.append("full battery")
            for t in EXCLUDED5:
                if sh(["make", "-s", *t.split()], env, t):
                    fails.append(t.split()[0])
        elif a.tier == "scoped":
            if sh(["make", "-s", "gates-scoped"], env, "gate SCOPED"):
                fails.append("gate")
        elif a.tier == "docs":
            if sh(["python3", "tools/run_gates.py", "--docs"], env, "gate DOCS"):
                fails.append("gate")
        elif a.tier == "rerun-red":
            for t in rerun:
                if sh(["make", "-s", *t.split()], env, t):
                    fails.append(t.split()[0])
            if not fails and sh(["python3", os.path.join(ROOT, "tools/run_gates.py"), "--record-green",
                                     f"rerun-red of {a.from_sha}", WT],
                                env, "record the full green"):
                fails.append("record")
        else:
            if sh(["python3", "tools/run_gates.py", "--static"], env, "gate STATIC"):
                fails.append("gate")

    if not fails:
        copy_state(WT, ROOT)
        if a.tier in ("scoped", "full") and not ident:   # only a battery run vouches for these bytes
            os.makedirs(OUTDIR, exist_ok=True)
            with open(ROM_STAMP, "w") as fh:
                json.dump({"key": rom_key(WT), "sha": short, "written": time.strftime("%Y-%m-%d %H:%M")}, fh)
        say(f"GATEWT {short} GREEN")
        return 0
    say(f"GATEWT {short} RED: {', '.join(fails)} (log {log_path})")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
