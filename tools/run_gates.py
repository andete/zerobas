#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Run the static tier in parallel: build the shared artifacts once, then fan the static checks out across worker
slots.

The static tier is the checks that read tracked files and the built ROMs: the citation and wall checks, the
generators' freshness, the unit tests, the spec pages' live rules. It is one of the three runs of the test
apparatus (docs/dev-workflow.md): GitHub CI runs it on every push (minus the checks that need a reference ROM,
named by --exclude in .github/workflows/ci.yml), and tools/morning.py runs all of it on the author's Mac. The
emulator suites are not here: ci.yml replays the recorded ones, tests/morning-local.txt lists the rest.

Parallel running is safe because the harness is (the emulated-time watchdog in probes/lib/omsx_repl.py and the
temp-path isolation in tests/_tmp.py -- docs/spec-probe-emutime-watchdog.md). The warm-up builds every shared
artifact (ROMs, reloc sym/rom, the resident-ABI include, the test disk, the repack-machine stamp) first, so in
the parallel phase every unit's file prerequisites are up to date and `make <unit>` runs only its check: no
build/ writes and no races over build artifacts.

The machine config install (`~/.openMSX/share/machines/*.xml`) is the one shared artifact written during a run,
and the warm-up does it once: the stamp in build/ makes a unit's `make` find it up to date and publish nothing.
`openmsx_paths.publish()` writes to a sibling temp and `os.replace`s it, so a reader never sees a partial file
(measured: the non-atomic form tore 412/1200 = 34.3 % of concurrent reads). Keep the atomicity.

Usage:  python3 tools/run_gates.py [--jobs N] [--serial] [--no-retry] [--exclude UNIT,...]
        python3 tools/run_gates.py --docs        only the units that read prose (tools/docs_tier.py)
        make gates-fast                          the same, from make
        python3 tools/run_gates.py --selftest
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight              # noqa: E402  (path set above)
import probe_tmp                   # noqa: E402  -- ROOT for the flake keeper
OUT = "scratch/gate_logs"

WARM = ["repack-machine", "basic-reloc", "subrom-abi-check", "disk/test720.dsk", "disk/empty720.dsk"]

# The static units: what a unit reads is tracked files and the built ROMs, and it boots no machine for a suite.
# Read today's figures from a run log (the tier is dominated by spec-live, unit-test and selftest-check, which boot
# or fork heavily -- docs/gate-time-review-2026-11-25.md).
STATIC = """basic-reloc kwidx-check deps-check subrom-abi-check diskrom-abi-check disk-standalone-check cbios-abi-check rom-parts-check subrom-closure-check unit-test deadcode
wall-assertion-check ram-claim-check ram-map-check pin-check build-assert-check needle-case-check redundant-load-check stubinl-check rowshape-check injector-check
dead-alias-check alias-order-check size-check hostkill-check session-path-check
temp-root-check tracked-inputs-check line-citation-check inputs-unchanged-check todo-marker-check todo-items-check evidence-index-check deferral-pin-check error-alphabet-check chokepoint-check wall-literal-check
filed-pin-check disk-mount-check bios-spec-index-check kw-spec-index-check tool-index-check disk-docs-links-check doc-link-check asm-warn-check spec-rules-check spec-live
shared-body-check probe-reach-check battery-membership-check fixture-integrity-check
hook-equate-check asm-strict-check
preflight-check latch-check diskdep-check switch-build-check
patch-freshness-check refcache-check knife-guard-check knife-rom-guard-check
selftest-check
deffn-selftest
probe-sides-selftest
z80flow-selftest""".split()

# The keyword sweeps are the morning run's (tools/morning.py runs kwsweep as one of its suites and kwtime / kwram
# when their pins are a day old). tiers-md-check reads their pins, so a run keeps them across the build wipe
# below; with none on record the check is left out instead of refusing.
SWEEP_PINS = ("build/kwsweep-verdicts.json", "build/kwtime.json", "build/kwram.json")

# The ROM images the summary prints a hash of. build/disk.rom is in the list: the machines in
# `~/.openMSX/share/machines/*.xml` name all four.
IMAGES = ["build/basic-reloc.rom", "build/sub.rom", "build/zerobas-main-eu.rom",
          "build/disk.rom"]

# A retry is only evidence when the first run did not change the subject. The serial retry separates a
# contention flake from a regression by running a red unit again, which assumes the second run observes the
# same state as the first. `refcache-check` breaks that: its recipe ends `probe_refcache.py --maintain`, which
# prunes the store, so a red run is also a repairing run.
#
# Both verdicts are wrong for it. Green on retry means the first run fixed it, not a flake. Still red does not
# mean real either: a red driven by the clock (the store aging past its 14-day cap) cannot be classified by a
# retry at the same instant. Observed: the battery printed `retry refcache-check: rc 2->2  REAL (still red)`
# and the suite then passed standalone.
#
# Membership is evidence, not a literal: arm S18 reads the target's own recipe and requires a mutating flag in
# it, so this set cannot quietly rot into a suppression list.
SELF_REPAIRING = {
    "refcache-check": "--maintain PRUNES the store, so the red run repairs it",
}


# Stall-kill classifier: a stall kill carries the emulation rate over its final beat
# (probes/lib/omsx_repl.py), the figure that separates a starved emulator from a frozen one. The retry verdict
# is unchanged (an auto-flake on a low rate could hide a real defect on a loaded host); the rates are only
# printed beside it, for the human reading the red.
_STALL_RATE = re.compile(r"final beat interval ran at ([0-9.]+)x realtime"
                         r"|(killed during boot)")


def stall_rates(path):
    """-> the stall-kill rates a unit log names, e.g. ['0.012x', 'boot']."""
    try:
        text = open(path, errors="replace").read()
    except OSError:
        return []
    return [m.group(1) + "x" if m.group(1) else "boot" for m in _STALL_RATE.finditer(text)]


# A red unit's own words, so a red battery's log says WHY without a second run: the lines of its log that
# name a failure, else its last lines. The full log stays in OUT (the retry's, when there was one).
RED_WORDS = re.compile(r"FAIL|REFUS|UNPINNED|🔴|✗|\bRED\b|Traceback|AssertionError|^ERROR|make: \*\*\*")


def print_red_evidence(name, keep=12):
    base = f"{OUT}/{name.replace('/', '_').replace('#', '_')}"
    log = next((p for p in (base + ".retry.log", base + ".log") if os.path.isfile(p)), None)
    if not log:
        print(f"  --- {name}: no log in {OUT}")
        return
    lines = open(log, errors="replace").read().splitlines()
    hits = [l for l in lines if RED_WORDS.search(l)]
    shown = (hits or lines)[-keep:]
    print(f"  --- {name} ({log}, {'the lines naming a failure' if hits else 'its last lines'}):")
    for l in shown:
        print("      " + (l if len(l) <= 400 else l[:400] + " ..."))


def retry_verdict(name, rc):
    """-> (verdict text, counts as a recovered flake).

    A self-repairing target gets INCONCLUSIVE in both directions and is never counted as a
    flake; the battery's pass/fail is unchanged (rc is rc)."""
    if name in SELF_REPAIRING:
        why = SELF_REPAIRING[name]
        side = ("green, but the first run already repaired it"
                if rc == 0 else "still red at the SAME instant")
        return f"INCONCLUSIVE ({side}; {why})", False
    return ("FLAKE (green on retry)" if rc == 0
            else "REAL (still red)"), rc == 0


def _make_n(target):
    try:
        return subprocess.run(["make", "-n", target], cwd=ROOT,
                              capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None

def unknown_units(names):
    """The names of --exclude that are no unit of this tier, sorted."""
    known = set(STATIC) | set(MUTATORS) | set(POSTCHECKS)
    return sorted(set(names) - known)


def selftest():
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)

    arm("S1 the tier lists every unit once", len(STATIC) == len(set(STATIC)) and "basic-reloc" in STATIC)
    arm("S2 the serial units are units of the tier",
        set(MUTATORS) <= set(STATIC) and not set(POSTCHECKS) & set(STATIC))
    arm("S3 an --exclude naming no unit is found",
        unknown_units(["unit-test", "kwsweep"]) == ["kwsweep"])
    arm("S4 NEGATIVE: an --exclude naming only units finds nothing",
        unknown_units(["unit-test", "tiers-md-check", "refcache-check"]) == [])

    # --- the wake assertion ---
    held, why = hold_awake()
    if sys.platform == "darwin":
        import time as _t
        _t.sleep(0.4)                       # let caffeinate register
        a = subprocess.run(["pmset", "-g", "assertions"],
                           capture_output=True, text=True).stdout
        arm("S10 on macOS the assertion is ACTUALLY held, per pmset",
            held and "caffeinate" in a)
        # It must die with us, not leak: a caffeinate bound to a dead pid must not still be asserting.
        pre = subprocess.run(["pgrep", "-f", f"caffeinate -i -s -w"],
                             capture_output=True, text=True).stdout.split()
        arm("S11 the assertion is bound to THIS pid, so it cannot outlive the run",
            any(str(os.getpid()) in
                subprocess.run(["ps", "-o", "args=", "-p", p],
                               capture_output=True, text=True).stdout
                for p in pre) if pre else False)
    else:
        arm("S10 off macOS hold_awake is a no-op and says so", not held and "macOS" in why)
    arm("S12 hold_awake never claims 'held' without saying why", bool(why))

    # ---- S13..S17: the retry arm cannot classify a self-repairing target ----
    arm("S13 an ordinary target green on retry is a FLAKE, and counts",
        retry_verdict("unit-test", 0) == ("FLAKE (green on retry)", True))
    arm("S14 an ordinary target still red is REAL, and does not count",
        retry_verdict("unit-test", 2)[0] == "REAL (still red)"
        and retry_verdict("unit-test", 2)[1] is False)
    # Both directions, because both verdicts were wrong: a fix that only caught the red half would leave a
    # real repair reported as a recovered flake.
    v0, f0 = retry_verdict("refcache-check", 0)
    v2, _f2 = retry_verdict("refcache-check", 2)
    arm("S15 a self-repairing target GREEN on retry is INCONCLUSIVE, never FLAKE",
        v0.startswith("INCONCLUSIVE") and "FLAKE" not in v0)
    arm("S16 ...and is NOT counted as a recovered flake (the claim is about "
        "stochastic behaviour, and a repair is not stochastic)", f0 is False)
    arm("S17 a self-repairing target STILL RED is INCONCLUSIVE, never REAL",
        v2.startswith("INCONCLUSIVE") and "REAL" not in v2)
    # the rate is read out of a stall kill's own wording
    import tempfile as _tf
    with _tf.NamedTemporaryFile("w", suffix=".log", delete=False) as _f:
        _f.write("x\nstall watchdog: ... the final beat interval ran at 0.012x realtime, ...\n"
                 "stall watchdog: ... this run was killed during boot\n")
    _r = stall_rates(_f.name)
    os.unlink(_f.name)
    arm("S17a a stall kill's final-beat rate is read out for the retry line",
        _r == ["0.012x", "boot"])
    arm("S17b a log with no stall kill names no rate", stall_rates(os.devnull) == [])
    # Membership must be earned by the recipe, or this becomes a list of targets someone wanted to stop
    # failing.
    bad = []
    for t in SELF_REPAIRING:
        rec = _make_n(t) or ""
        if not re.search(r"--maintain|--prune|--repair", rec):
            bad.append(t)
    arm("S18 every SELF_REPAIRING member's own recipe shows a mutating flag "
        f"(checked: {' '.join(sorted(SELF_REPAIRING))})", not bad)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1

# Gates that mutate a shared tracked file to self-test, then restore it, run serially before the pool starts.
# Exit-safety is not the hazard (the original is held in memory and put back by try/finally and atexit); a
# concurrent reader is, and a parallel battery is exactly that: pasmo once read basic/sysvars.inc mid-write
# and reported "Unexpected 'EQ' used as instruction on line 4216", the label of a valid `equ` line, and the
# serial retry passed, so the battery called a real race a flake. Same class as the machine-XML race and the
# openMSX settings flake: a shared mutable file read in parallel. `--solo` does not fix it: it only schedules
# a unit first and grants no exclusivity.
#
# Measured, one gate at a time, watching the mtimes of the tracked files each could touch:
#
#   switch-build-check   mutates nothing      ROMs stale after: none
#   diskdep-check        mutates nothing      ROMs stale after: none
#   wall-literal-check   mutates nothing      ROMs stale after: none
#   selftest-check       mutates basic/sysvars.inc, Makefile,
#                        probes/basic/basic_probe_clear.py
#                                             ROMs stale after: both
#
# The first three do not plant: the planting lives behind `--selftest` and their recipes never pass it (`make
# wall-literal-check` runs `check_wall_literals.py` bare). The only unit that passes it is `selftest-check` --
# `check_selftests.py` invokes every advertised `--selftest`, two of which plant into the real tree on
# purpose. The guard belongs on the callers that arm the tools, not the tools: ask not "can this tool mutate"
# but "does this invocation mutate". The three are kept (~5 s serial; their tools are one recipe edit from
# planting, and removing them would trade a measured cost for an unmeasured risk); selftest-check costs ~44 s.
MUTATORS = ["switch-build-check", "diskdep-check", "wall-literal-check",
            "selftest-check"]

# A restored plant keeps its new mtime, and a moved Makefile or sysvars.inc makes the post-mutator refresh
# rebuild everything. So a file whose bytes a mutator put back gets its mtime back too, compared against the
# index blob (a clean file) or a copy taken before (a dirty one). A file whose bytes really changed keeps its
# new mtime, so the refresh rebuilds exactly what changed.
def restorable_snapshot():
    """(stat, index blob hash, dirty bytes) of the tracked files, before a mutator"""
    import hashlib  # noqa: F401
    stat, blob = {}, {}
    for line in subprocess.run(["git", "-C", ROOT, "ls-files", "-s", "-z"], capture_output=True,
                               text=True).stdout.split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        blob[path] = meta.split()[1]
        try:
            st = os.stat(os.path.join(ROOT, path))
            stat[path] = (st.st_mtime_ns, st.st_size)
        except OSError:
            pass
    dirty = {}
    for f in subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "-z"], capture_output=True,
                            text=True).stdout.split("\0"):
        if f and f in stat:
            dirty[f] = open(os.path.join(ROOT, f), "rb").read()
    return stat, blob, dirty


def restore_mtimes(snap):
    """the tracked files a mutator moved but whose bytes are back: their old mtime again -> [paths]"""
    import hashlib
    stat, blob, dirty = snap
    back = []
    for path, (mt, size) in stat.items():
        p = os.path.join(ROOT, path)
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_mtime_ns == mt:
            continue
        data = open(p, "rb").read()
        if path in dirty:
            same = data == dirty[path]
        else:
            same = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob.get(path)
        if same:
            os.utime(p, ns=(st.st_atime_ns, mt))
            back.append(path)
    return back


# --- units that must run after the pool, serially ----------------------------
# `tiers-md-check` reads build/kwsweep-verdicts.json, which the pool's `kwsweep` rewrites, and `main()` opens
# with `rm -rf {OUT} build`, so the pin does not exist before the pool and the check cannot run before it.
# Running after the pool is also the stronger invariant: the check compares the committed doc against the pin
# this battery just measured, not whatever was on disk beforehand. Excluded from the serial flake retry like
# MUTATORS: it already ran alone, so a red cannot be contention.
POSTCHECKS = ["tiers-md-check"]

# Regenerated by a build or a gate, so dirty after a battery is normal for these and only these: the tracked
# paths that are also Makefile targets (enumerated from make's own database).
REGENERATED = ["dist/zerobas-main-eu.ips", "dist/zerobas-main-eu.bps",
               "tape/zerobas-tape-msx1.ips", "tape/zerobas-tape-msx1.bps",
               "sub/basic-resident-abi.inc", "sub/math-coeffs.inc",
               # Not a make target, and in this list on purpose: kwsweep rewrites its needs-rig
               # carry every time the rigfw board answers (the verdicts, and their timestamps),
               # and kwsweep is its only reader, so no pool unit can read it torn. With the
               # board plugged in the battery went rc 2 on a 135/135 run for exactly this.
               "evidence/kwsweep-rig-carry.json"]


def snapshot_tracked():
    """{path: (mtime, size)} for every tracked file a pool unit has no business touching.
    Returns None if git is unusable (unmeasured, never "clean")."""
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    snap = {}
    for f in out.stdout.split("\n"):
        f = f.strip()
        if not f or f in REGENERATED:
            continue
        try:
            st = os.stat(f)
        except OSError:
            continue
        snap[f] = (st.st_mtime, st.st_size)
    return snap


def blame_windows(before, after, windows):
    """Which units were running when each changed file was written.

    The mtime records the instant of the write, so the candidates are the units whose
    [start, end] window contains it: this can attribute, not merely detect. Under parallelism
    that is a candidate set, not a culprit: every unit running at that moment is named (up to
    J), narrowing a battery-wide "something wrote to the tree" to the handful worth re-running
    alone. A restore that also restores the mtime is invisible here; the check compares mtime
    and size, not content."""
    out = []
    for f, (mt, sz) in sorted(after.items()):
        was = before.get(f)
        if was is None or was == (mt, sz):
            continue
        who = sorted(n for n, (s0, s1) in windows.items() if s0 <= mt <= s1)
        out.append((f, was, (mt, sz), who))
    for f in sorted(set(before) - set(after)):
        out.append((f, before[f], None, []))
    return out


def tracked_dirty():
    """Tracked files differing from HEAD, minus the ones a build regenerates."""
    out = subprocess.run(["git", "status", "--porcelain", "-uno"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return sorted(f for f in (l[3:].strip() for l in out.stdout.splitlines() if l.strip())
                  if f not in REGENERATED)


def kwcover_env(name):
    """Tag this unit's typed-line capture with its suite name, so the coverage analyser can say
    which gate runs a keyword. Returns None (inherit) unless the capture is armed, so the
    battery's normal environment is untouched."""
    if not os.environ.get("ZEROBAS_KWCOVER"):
        return None
    return dict(os.environ, ZEROBAS_KWCOVER_TAG=name)


UNIT_CPU: dict[str, float] = {}     # log name -> CPU seconds, descendants included


def sh(argv, log, env=None):
    # guarded() is a no-op passthrough here (argv is make/python3/nice, never a -machine openMSX launch;
    # those live guarded inside the probes), but preflight-check requires it of every spawn site
    # (spec-probe-preflight). os.wait4 gives the unit's CPU (user + sys, every descendant it waited for):
    # the unit seconds a log prints understate a unit with its own inner pool, and a decision should rest
    # on CPU, not wall.
    with open(log, "w") as f:
        proc = subprocess.Popen(omsx_preflight.guarded(argv), stdout=f, stderr=subprocess.STDOUT, env=env)
        _, status, ru = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        UNIT_CPU[os.path.basename(log)] = ru.ru_utime + ru.ru_stime
        return proc.returncode


# A unit may exit 0 while declaring it could not measure anything (the shipped patch pair cannot be
# regenerated without a C-BIOS checkout, for instance). It says so with this sentinel and the tally counts it
# skipped, never green: a check that silently passes when it cannot run is the 0/0-all-converged shape.
SKIP_SENTINEL = "GATE-SKIPPED:"


def skipped_reason(log):
    try:
        with open(log) as f:
            for line in f:
                if line.startswith(SKIP_SENTINEL):
                    return line[len(SKIP_SENTINEL):].strip()
    except OSError:
        pass
    return None


def hashes():
    return [hashlib.sha256(open(p, "rb").read()).hexdigest()[:8]
            if os.path.exists(p) else "ABSENT" for p in IMAGES]



# The battery holds its own wake assertion, and so does every probe and knife runner: probes/lib/omsx_repl.py
# imports it from probes/lib/probe_awake.py, where the implementation and its reasoning live. One definition,
# two callers, so the selftest arms (S10/S11/S12) score the shared implementation.
from probe_awake import hold_awake  # noqa: E402  (probes/lib is on sys.path, l.55)


def main():
    if "--selftest" in sys.argv:
        return selftest()
    awake, awake_why = hold_awake()
    ap = argparse.ArgumentParser(description="Run the static tier (see the module docstring).")
    cpu = os.cpu_count() or 8
    ap.add_argument("--jobs", type=int, default=min(8, max(2, cpu)))
    ap.add_argument("--no-retry", action="store_true",
                    help="do not re-run a red unit serially to tell a contention flake from a real regression")
    ap.add_argument("--serial", action="store_true",
                    help="run units one at a time (no parallelism)")
    ap.add_argument("--exclude", default="",
                    help="comma list of units to leave out (GitHub's static job names the ones that need a "
                         "reference ROM)")
    ap.add_argument("--docs", action="store_true",
                    help="run ONLY the units that read prose (tools/docs_tier.py: DOCS_UNITS) -- for a range "
                         "whose every path `python3 tools/docs_tier.py` accepts")
    a = ap.parse_args()
    excl = set(x for x in a.exclude.split(",") if x)
    stray = unknown_units(excl)
    if stray:
        print(f"--exclude names no unit of the static tier: {' '.join(stray)}", file=sys.stderr)
        return 2
    # --docs: the tier minus every unit that reads no prose. It does not check that the change is docs-only:
    # tools/docs_tier.py does.
    if a.docs:
        import docs_tier
        excl |= set(STATIC + MUTATORS + POSTCHECKS) - set(docs_tier.DOCS_UNITS)
        print(f"=== --docs: ONLY the prose readers ({' '.join(docs_tier.DOCS_UNITS)}) ===", flush=True)
    jobs = 1 if a.serial else a.jobs

    # The sweeps' pins, kept across the wipe (read into memory: build/ is about to go).
    kept_pins = {}
    for _p in SWEEP_PINS:
        try:
            kept_pins[_p] = open(_p, "rb").read()
        except OSError:
            pass
    os.system(f"rm -rf {OUT} build")
    os.makedirs(OUT, exist_ok=True)
    print(f"=== warm-up (serial build of shared artifacts) ===", flush=True)
    t0 = time.time()
    t_start = t0                # the run's start; ttot is measured from here
                            # the phases below time themselves with _t0
    if sh(["make", *WARM], f"{OUT}/_warmup.log") != 0:
        print("WARM-UP FAILED:"); os.system(f"tail -25 {OUT}/_warmup.log")
        return 1
    twarm = time.time() - t0
    print(f"warm-up {twarm:.0f}s", flush=True)

    dirty_at_start = tracked_dirty()

    os.environ["ZB_TEST_TMP"] = os.path.abspath(os.path.join(OUT, "test_tmp"))

    # --- The run measures the subject; it never replays it ---
    #
    # The refcache serves a stored reading when the machine bytes and the typed lines are unchanged. That is
    # right for iterating on a slice and wrong for a gate: a gate that agrees because it was told the answer is
    # a case agreeing for the wrong reason. Every unit runs ZEROBAS_REFCACHE=refs: the VG-8020 and CF-3300 are
    # fixed ROMs whose readings cannot move, so a reference machine is served from the store, while a zerobas
    # machine (by its ROM bytes, then its name; probe_refcache.is_subject) is booted and measured every time,
    # and serving one is a hard stop (refuse_subject_hit). An explicit =verify or =0 from the environment
    # passes through unchanged.
    _rc = os.environ.get("ZEROBAS_REFCACHE", "").strip().lower()
    if _rc in ("0", "no", "off", "false"):
        print(f"=== ZEROBAS_REFCACHE={_rc} from the environment: refcache OFF "
              f"for every unit, nothing replayed ===", flush=True)
    elif _rc in ("verify", "check"):
        # verify does the full emulator work with no cache relief, and at J=8 that starved the stall watchdog.
        if jobs > 4:
            print(f"=== ZEROBAS_REFCACHE={_rc}: --jobs {jobs} -> 4 (verify "
                  f"re-measures every row) ===", flush=True)
            jobs = 4
    else:
        os.environ["ZEROBAS_REFCACHE"] = "refs"
        print("=== refcache REFS for every unit: REFERENCE readings (VG-8020, "
              "CF-3300) are replayed from the store, zerobas is MEASURED on "
              "every run and never replayed (docs/spec-refcache.md §6) ===",
              flush=True)

    # tiers-md-check reads the sweeps' pins, which the wipe took. With the pins on record they go back (the
    # check then compares the committed sheet against the last measurement and says which build it describes);
    # with none the check is left out rather than made to refuse.
    for _p in SWEEP_PINS:
        if _p in kept_pins:
            os.makedirs(os.path.dirname(_p), exist_ok=True)
            open(_p, "wb").write(kept_pins[_p])
    if SWEEP_PINS[0] not in kept_pins:
        excl.add("tiers-md-check")
        print("=== no keyword sweep pin is on record (the morning run measures it): "
              "tiers-md-check NOT RUN ===", flush=True)
        if a.docs:
            # tiers-md-check reads the TODO items and docs/tier-status.md: a docs run without it gates nothing
            # of what it was for
            print("🔴 --docs REFUSES: tiers-md-check cannot run (no kwsweep pin on record) -- run without --docs",
                  flush=True)
            return 1

    # --- the mutators, serially, with the pool not yet running -------------
    mut_results = []
    run_mut = [g for g in MUTATORS if g not in excl]
    # the units of this run, so selftest-check can skip a selftest a unit here already runs
    os.environ["ZEROBAS_BATTERY_UNITS"] = " ".join(g for g in STATIC + POSTCHECKS if g not in excl)
    if run_mut and not a.serial:
        print(f"=== {len(run_mut)} tree-mutating unit(s), SERIAL "
              f"(they rewrite a shared tracked file) ===", flush=True)
        for g in run_mut:
            _t0 = time.time()
            _snap = restorable_snapshot()
            rc = sh(["make", g], f"{OUT}/{g}.log", env=kwcover_env(g))
            _back = restore_mtimes(_snap)
            dt = time.time() - _t0
            if _back:
                print(f"  ({g}: {len(_back)} restored file(s) given back their mtime: {' '.join(_back[:4])})",
                      flush=True)
            mut_results.append((g, rc, dt, None))
            print(f"  rc={rc:<3d} {dt:12.0f}s  {g}", flush=True)
            if rc:
                # Mutators are never retried, so their red log would be eaten unkept by the next run's
                # `rm -rf {OUT}`. Kept under the temp root like a retried unit's.
                try:
                    keep = os.path.join(probe_tmp.ROOT, "gate_flakes", f"{time.strftime('%Y%m%d-%H%M%S')}-{g}")
                    os.makedirs(keep, exist_ok=True)
                    shutil.copy(f"{OUT}/{g}.log", keep)
                    print(f"  (log kept: {keep})", flush=True)
                except OSError:
                    pass
        # A restored plant is not a restored tree. The selftests put the bytes back but the mtime
        # moves, so both repack ROMs are stale when this phase ends, and the pool's first units would
        # race the rebuild their own prerequisites trigger. A probe that reaches its preflight inside
        # that window refuses with "NOTHING WAS MEASURED", scores rc=2 and passes on the serial retry:
        # a real defect wearing a flake's clothes. Rebuilding here costs one relink, once.
        _t0 = time.time()
        if sh(["make", *WARM], f"{OUT}/_refresh.log") != 0:
            print("POST-MUTATOR REFRESH FAILED:")
            os.system(f"tail -25 {OUT}/_refresh.log")
            return 1
        print(f"  (post-mutator refresh {time.time() - _t0:.0f}s -- the plants "
              f"moved mtimes, so the pool would otherwise race a rebuild)",
              flush=True)

    units, bare = [], {}      # bare = the argv of a serial retry
    for g in STATIC:
        if g in excl:
            continue
        bare[g] = ["make", g]
        if g in run_mut:
            continue                        # already run, serially, above
        units.append((g, bare[g]))

    # The torn read has no witness: a unit that writes a tracked file while 40+ others read it surfaces
    # only as an inexplicable red elsewhere, or as a build that quietly used corrupted bytes. MUTATORS was
    # wrong in both directions at once, which is the argument against a hand-maintained list, so this
    # measures instead.
    pool_before = snapshot_tracked()
    windows = {}

    print(f"=== {len(units)} units, J={jobs} ===", flush=True)

    def run(idx_unit):
        idx, (name, argv) = idx_unit
        log = f"{OUT}/{name.replace('/', '_')}.log"
        s = time.time()
        rc = sh(argv, log, env=kwcover_env(name))
        e = time.time()
        windows[name] = (s, e)
        return name, rc, e - s, (skipped_reason(log) if rc == 0 else None)

    results, skips = {}, {}
    for g, rc, dt, _ in mut_results:       # the serial phase counts in the tally
        results[g] = (rc, dt)
    with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
        for name, rc, dt, skip in ex.map(run, enumerate(units)):
            results[name] = (rc, dt)
            if skip:
                skips[name] = skip
            print(f"  rc={rc}{'  SKIPPED' if skip else '        '}  {dt:5.0f}s  "
                  f"{name}", flush=True)

    # --- did any POOL unit write into the tracked tree? ----------------------
    pool_writes = []
    if pool_before is None:
        print("  ⚠️  pool tracked-write check UNMEASURED (git unusable)")
    else:
        after = snapshot_tracked()
        pool_writes = blame_windows(pool_before, after, windows) if after else []
        # Measured here, reported in the summary: it has to be taken before the serial retries (they
        # write the tree themselves and would blur the windows) and printed after the verdict, or an
        # "N/N green" line lands under a red finding and reads as the answer.

    # --- the post-pool serial phase (POSTCHECKS) ----------------------------
    post_results = []
    run_post = [g for g in POSTCHECKS if g not in excl]
    if run_post:
        print(f"=== {len(run_post)} post-pool unit(s), SERIAL (they read what the "
              f"pool just wrote) ===", flush=True)
        for g in run_post:
            # Not `t0`: that holds the run's start and `ttot` is measured from it.
            _t0 = time.time()
            rc = sh(["make", g], f"{OUT}/{g}.log", env=kwcover_env(g))
            dt = time.time() - _t0
            post_results.append((g, rc, dt, None))
            results[g] = (rc, dt)
            print(f"  rc={rc:<3d} {dt:12.0f}s  {g}", flush=True)

    # Retry red units serially, in isolation (docs/spec-probe-emutime-watchdog.md): a unit that boots a machine
    # can drop a capture under concurrency, a contention flake and not a regression. A real fault fails again
    # (deterministic), a flake passes (stochastic), so this never masks a bug.
    flaky = []
    if not a.no_retry and not a.serial:
        # a MUTATOR that goes red already ran alone, so its red cannot be a
        # contention flake -- retrying it would only launder a real failure.
        mut_names = {g for g, *_ in mut_results} | {g for g, *_ in post_results}
        reds = [n for n, (rc, _) in results.items()
                if rc != 0 and n not in mut_names]
        if reds:
            print(f"\n=== retrying {len(reds)} red unit(s) SERIALLY (flake vs "
                  f"real) ===", flush=True)
            for n in reds:
                rc = sh(bare[n], f"{OUT}/{n.replace('/', '_')}.retry.log")
                old = results[n][0]
                results[n] = (rc, results[n][1])
                # Preserve the evidence before the next run eats it: `main()` opens with `rm -rf {OUT}`, so a
                # red unit's log, the only artifact that can diagnose a stochastic failure, survives just until
                # the next run, and a green retry is what stops anyone looking before then. Kept under the
                # sanctioned temp root, untracked, so neither the wipe nor the pool-write detector touches it.
                keep = os.path.join(probe_tmp.ROOT, "gate_flakes",
                                    f"{time.strftime('%Y%m%d-%H%M%S')}-{n.replace('/', '_')}")
                try:
                    os.makedirs(keep, exist_ok=True)
                    for suffix in ("", ".retry"):
                        src = f"{OUT}/{n.replace('/', '_')}{suffix}.log"
                        if os.path.exists(src):
                            shutil.copy(src, keep)
                except OSError:
                    pass
                verdict, is_flake = retry_verdict(n, rc)
                if is_flake:
                    flaky.append(n)
                base = f"{OUT}/{n.replace('/', '_')}"
                rates = [(tag, stall_rates(f"{base}{sfx}.log"))
                         for tag, sfx in (("first", ""), ("retry", ".retry"))]
                shown = "; ".join(f"{tag} {', '.join(r)}" for tag, r in rates if r)
                print(f"  retry {n}: rc {old}->{rc}  {verdict}"
                      + (f"   [stall-kill rate -- {shown}]" if shown else ""), flush=True)

    # A post-check reads what the pool wrote, and a retry is what wrote it, so after a recovered unit a red
    # post-check runs once more, still serially: its inputs may only now exist. A post-check that was red for a
    # real reason is red again, so this cannot launder a failure.
    if flaky:
        again = [g for g, rc, *_ in post_results if rc != 0]
        for g in again:
            _t0 = time.time()
            rc = sh(["make", g], f"{OUT}/{g}.after-retry.log", env=kwcover_env(g))
            dt = time.time() - _t0
            print(f"  post-check {g} re-run after the retries: rc "
                  f"{results[g][0]}->{rc}", flush=True)
            results[g] = (rc, dt)

    ttot = time.time() - t_start
    red = [n for n, (rc, _) in results.items() if rc != 0]
    green = sum(1 for n, (rc, _) in results.items() if rc == 0 and n not in skips)
    total_gates = len([g for g in STATIC + POSTCHECKS if g not in excl])
    print(f"\n=== wall {ttot:.0f}s ({twarm:.0f}s build + "
          f"{ttot-twarm:.0f}s units) ===")
    if UNIT_CPU:
        top = sorted(UNIT_CPU.items(), key=lambda kv: -kv[1])
        print(f"=== CPU {sum(UNIT_CPU.values()):.0f} s over {len(UNIT_CPU)} unit(s); the most: "
              + ", ".join(f"{n[:-4] if n.endswith('.log') else n} {c:.0f}" for n, c in top[:10]) + " ===")
        try:
            with open(os.path.join(OUT, "_cpu.json"), "w") as fh:
                json.dump(dict(top), fh, indent=1)
        except OSError:
            pass
    # A partial run must never print what a whole one prints: the word "green" is qualified the moment
    # anything was left out, and the count of what did not run is on the same line as the count of what did.
    left_out = sorted(set(STATIC + POSTCHECKS) & excl)
    print(f"UNITS: {green}/{total_gates} green"
          + (f", {len(skips)} SKIPPED" if skips else "")
          + (f"  [{'DOCS UNITS ONLY' if a.docs else 'EXCLUDED'}: {len(left_out)} left out]" if left_out else ""))
    if not awake:
        # Said out loud, because an assertion nobody reports is one nobody notices missing, and its
        # absence disguises itself as contention.
        print(f"  ⚠️  RAN WITHOUT AN IDLE-SLEEP ASSERTION — {awake_why}"
              f"if this host can sleep, stalls and 0-4 s preflight refusals below "
              f"may be SUSPENSION, not contention (D-NOSLEEP)")
    for n, why in sorted(skips.items()):
        print(f"  SKIPPED {n}: {why}")
    # the arithmetic must agree with the verdict
    if bool(red) == (green >= total_gates - len(skips)):
        print(f"🔴 UNIT ACCOUNTING IS INCONSISTENT: green={green} "
              f"total={total_gates} skipped={len(skips)} red={red}")
    if red:
        print("RED:", " ".join(red))
        for n in red:
            print_red_evidence(n)
    if flaky:
        print("recovered flakes (green on serial retry):", " ".join(flaky))
    if pool_writes:
        print(f"🔴 THE RUN FAILED ON A POOL WRITE: {len(pool_writes)} TRACKED "
              f"FILE(S) WERE WRITTEN DURING THE PARALLEL POOL. The tally "
              f"above is about the units; this is about the tree they ran on — "
              f"40+ units read these while they changed, and a torn read has no "
              f"witness of its own.")
        for f, was, now, who in pool_writes:
            print(f"     {f}{' (DELETED)' if now is None else ''}")
            print(f"       running at the write: " + (", ".join(who) if who else
                  "(no unit window covers it — the serial phase, a retry, or "
                  "something outside the run)"))
        print("     → re-run each named unit ALONE and diff the tree, then put "
              "the offender in MUTATORS. A legitimately regenerated path goes "
              "in REGENERATED, with its reason.")
    print("hashes: " + " ".join(f"{h}" for h in hashes()))
    # A unit that plants into the tree and does not restore it is invisible otherwise: the NEXT run inherits
    # the plant as if it were the source.
    now_dirty = tracked_dirty()
    if now_dirty is None:
        print("  ⚠️  tracked-tree check UNMEASURED (git unusable)")
    elif set(now_dirty) - set(dirty_at_start or []):
        left = sorted(set(now_dirty) - set(dirty_at_start or []))
        print(f"🔴 THE RUN LEFT {len(left)} TRACKED FILE(S) DIRTY that were "
              f"clean when it started -- a plant that was not restored: "
              + " ".join(left))
    # A pool write is a failure, not an advisory: an advisory nobody reads is the shape `check_selftests.py`
    # was built to end. A legitimate write goes in REGENERATED with its reason, so the list cannot quietly grow.
    return 0 if not (red or pool_writes) else 1


if __name__ == "__main__":
    sys.exit(main())
