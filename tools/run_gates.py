#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Run the acceptance-gate battery in parallel: build the shared artifacts once,
then fan the per-gate probes out across worker slots.

Parallel running is safe because the harness is (the emulated-time watchdog in
probes/lib/omsx_repl.py and the temp-path isolation in tests/_tmp.py --
docs/spec-probe-emutime-watchdog.md). The warm-up builds every shared artifact (ROMs,
reloc sym/rom, the resident-ABI include, the test disk, the repack-machine stamp) first,
so in the parallel phase every gate's file prerequisites are up to date and
`make <gate>` runs only its probe: no build/ writes and no races over build artifacts,
which is why this does not violate "never run make concurrently with a battery".

The machine config install (`~/.openMSX/share/machines/*.xml`) is the one shared
artifact written during a battery, and the warm-up does it once: the stamp in build/
makes a unit's `make` find it up to date and publish nothing. `openmsx_paths.publish()`
writes to a sibling temp and `os.replace`s it, so a reader never sees a partial file
(measured: the non-atomic form tore 412/1200 = 34.3 % of concurrent reads). Keep the
atomicity.

`graphics-acceptance` is the tent-pole -- a ~300s monolithic, un-shardable,
memory-bandwidth-sensitive render suite -- so by default it runs at normal priority
while the rest run `nice`d, keeping it off the starved cores. The 210-row
`lineerr-acceptance` is sharded by --only across workers (verdict-preserving: it
boots per case, so its rows have no cross-row state; the positive controls are
replicated into every shard).

Usage:  make gates            (J from CPU count)
        python3 tools/run_gates.py --jobs 8 --lineerr-shards 8
        python3 tools/run_gates.py --serial          (fall back to one-at-a-time)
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

WARM = ["repack-machine", "basic-reloc", "subrom-abi-check", "disk/test720.dsk"]

# --- The two tiers (docs/spec-gateskip.md) ---
#
# Split by what a unit reads, not by what it is about. A static unit reads tracked files; an emulator unit
# boots a machine and reads the ROM. The cost of a battery is the emulator tier. Read today's figures from a
# battery log (the static tier is dominated by spec-live and unit-test, which boot or fork heavily --
# docs/gate-time-review-2026-11-25.md).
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

# The keyword sweeps (kwsweep / kwtime / kwram) boot the references and ours for every row, so they are
# emulator units. A run that leaves them out keeps the previous pins across the build wipe (SWEEP_PINS), and
# pick_gates puts them in every ROM-changing scoped plan (its canary), so a ROM change still gets the keyword
# net.
SWEEPS = ("kwsweep", "kwtime", "kwram")
SWEEP_PINS = ("build/kwsweep-verdicts.json", "build/kwtime.json", "build/kwram.json")
# The ROM hashes the pins were measured on. A run that would leave the sweeps out re-measures them instead
# when the built ROM is not that one, so the tier sheet is never rendered from another ROM's pins.
SWEEP_STAMP = "build/sweeps-rom.txt"
# Only kwsweep (the keyword net) runs per ROM change. kwtime and kwram take ~36 minutes each and are
# measurements for the tier sheet, not regression gates (neither has printed a red of its own; tiers-md-check
# reads them), so every battery leaves them out and carries their pins, kept in SLOW_PIN_KEEP as well so a
# knife's `rm -rf build` cannot take them. `make gates-sweeps` (--slow-sweeps) runs only them (+ the static
# tier), alone, once a day; tools/pick_gates.py says when their pins are older than that.
PER_ROM_SWEEPS = ("kwsweep",)
SLOW_SWEEPS = ("kwtime", "kwram")
# The long stable suites, run daily: they never went red in a logged gate run (evidence/suite_census.out)
# and average >= 60 s. Each did catch a knife in its own subject (suitesweep_knives.out: stable, not blind),
# so they are not dropped. A scoped run still runs one the planner picks for what changed (`--keep`), and
# `make gates-sweeps` runs them all, once a day.
DAILY_SUITES = ("ctrlkeys-acceptance", "screenerr-acceptance", "lnblank-acceptance",
                "math-acceptance", "ifsem-acceptance", "deffn-strict",
                "deffn-acceptance", "width-acceptance", "lineerr-acceptance",
                "arrdim-acceptance", "castail-acceptance", "nodisk-acceptance",
                "pusing-acceptance", "penderr-acceptance",
                # the --say twin of lnblank-acceptance, daily with it
                "lnblank-say-acceptance",
                # the disk ROM on all 12 C-BIOS configs (~15 min); the battery runs 3
                "nobasic-all-acceptance")
DAILY_STAMP = "daily_suites.stamp"
SLOW_PIN_KEEP = "scratch/gate_pins"


def sweeps_needed(sweeps_excluded, stamp, current):
    """-> True when a run that was going to SKIP the keyword sweeps must run
    them: their pins were measured on another ROM, or on no recorded one."""
    return bool(sweeps_excluded) and stamp != current

EMULATOR = """kwsweep kwtime kwram
banner-acceptance string-acceptance str-domain-acceptance strparen-acceptance
penderr-acceptance missing-acceptance error-acceptance error-trap-acceptance
onerr0-acceptance math-acceptance float-acceptance intarg-acceptance
logicops-acceptance lineerr-acceptance screenerr-acceptance tmfp-acceptance
stmtpend-acceptance array-acceptance deffn-strict graphics-acceptance
abort-acceptance interval-trap-acceptance clearpool-acceptance
stackpool-acceptance trapdepth-acceptance trapsvc-acceptance ctlcross-acceptance ctllim-acceptance
gosuboom-acceptance biosregs-acceptance
ramfree-acceptance txtceil-acceptance
runline-acceptance keystr-acceptance loc-acceptance dskio-acceptance copy-acceptance foreignbasic-acceptance screditor-acceptance nodiskerr-acceptance parennest-acceptance
diskascii-acceptance
cursor-acceptance curgeo-acceptance expwrap-acceptance tanbig-acceptance trapstmt-acceptance synchr-acceptance iscntc-acceptance outdlp-acceptance paintbios-acceptance strtms-acceptance catalias-acceptance blds-acceptance slotregs-acceptance fnram-acceptance casquote-acceptance usrdef-acceptance lpterrnl-acceptance inpquote-acceptance inpredo-acceptance posdummy-acceptance errtxt60-acceptance time-acceptance namspc-acceptance arrdim-acceptance
asciidigit-acceptance
arylv-acceptance badfnum-acceptance beep-acceptance binfre-acceptance
perf-pin-check
cassave-acceptance castail-acceptance cas-ascii-acceptance wprotect-acceptance deffn-acceptance direct-ctrl-acceptance
dskmsg-acceptance editverb-acceptance fldary-acceptance fldwidth-acceptance
forvar-acceptance gicini-acceptance graphics-floor-acceptance ifsem-acceptance input-acceptance nodisk-acceptance pusing-acceptance catterm-acceptance catusr-acceptance nameord-acceptance namegate-acceptance
inputary-acceptance key-trap-acceptance linemax-acceptance lnblank-acceptance lnblank-say-acceptance
locarg-acceptance lof-acceptance lptverb-acceptance lrvar-acceptance
lvfix-acceptance nxary-acceptance nxlist-acceptance play-acceptance
play-trace-acceptance readvar-acceptance runtail-acceptance sound-acceptance
sprite-trap-acceptance stop-trap-acceptance strig-trap-acceptance
subrom-acceptance tgtspc-acceptance width-acceptance eofcas-acceptance wrblkalt-acceptance
savedate-acceptance dosdate-acceptance strout-acceptance lstout-acceptance dosbasic-acceptance p1dta-acceptance p1multi-acceptance fdcmasked-acceptance seqmix-acceptance casbaud-acceptance drvinf-acceptance tapebios-acceptance initio-acceptance biosflags-acceptance biosmode-acceptance biostext-acceptance clmlst-acceptance biosvram-acceptance biosvdp-acceptance grphed-acceptance biosq-acceptance biosclr-acceptance p1vec-acceptance bootenv-acceptance
diskfull-acceptance asavechan-acceptance nohash-acceptance ctrlkeys-acceptance closefail-acceptance
clearclose-acceptance dout-acceptance prnumwrap-acceptance savetail-acceptance
loadtail-acceptance inputdn-acceptance bloadofs-acceptance
nodiskopen-acceptance bsavevar-acceptance tapetail-acceptance
nodiskverbs-acceptance readref-acceptance litref-acceptance
asavedev-acceptance casprdir-acceptance casbrk-acceptance
castype-acceptance casbin-acceptance
fcbhdr-acceptance putdir-acceptance readflt-acceptance
recauto-acceptance recbig-acceptance ampb-acceptance pulong-acceptance rg7-acceptance bloadrtail-acceptance wszero-acceptance tapionlead-acceptance basicint-acceptance filesnl-acceptance
filesbare-acceptance callsystem-acceptance bootkey-acceptance dskib-acceptance boot5e10-acceptance diskguard-acceptance verifyread-acceptance dosctl-acceptance bufinctl-acceptance f37dterm-acceptance endclose-acceptance namecase-acceptance cloadverr-acceptance programs-acceptance gcdi-acceptance catcopy-acceptance nodev-acceptance savedev-acceptance pustardol-acceptance putiny-acceptance puneglead-acceptance usrstr-acceptance fullclash-acceptance playeq-acceptance inputcont-acceptance postty-acceptance playarr-acceptance prstr2x-acceptance keyrepaint-acceptance prstrfn-acceptance resnextend-acceptance playqueue-acceptance concat3-acceptance pustype-acceptance relspace-acceptance argspace-acceptance sessions-acceptance
resnext-acceptance readerl-acceptance
dosmode-acceptance dossession-acceptance ramatlas-acceptance bootkeys-acceptance
diskfre-acceptance deepexpr-acceptance fcb0-acceptance prec-acceptance dimedge-acceptance loaddi-acceptance wcache-acceptance fdcdi-acceptance geteject-acceptance
caswbrk-acceptance casrbrk-acceptance subsig-acceptance
casdirect-acceptance autorun-acceptance listflt-acceptance
resetboot-acceptance keyshift-acceptance
opengrp-acceptance instr128-acceptance ceiling-acceptance officialcell-acceptance basicrom-acceptance diskalias-acceptance floorcensus-acceptance biosl-acceptance initslot-acceptance bdosunop-acceptance phydioerr-acceptance bdosf37d-acceptance seqwmode-acceptance ctlout-acceptance dosdrvbx-acceptance allocorder-acceptance nobasic-acceptance nobasic-all-acceptance""".split()

# POSTCHECKS is not in GATES: GATES is what the pool runs, and a post-pool unit must not also be scheduled in
# it. The denominator adds it separately below.
GATES = STATIC + EMULATOR

# build/disk.rom is in the list: the hashes are what a skip is proved against, so a ROM the machine boots but
# the fingerprint does not cover would let a regression through. `~/.openMSX/share/machines/*.xml` names all
# four.
IMAGES = ["build/basic-reloc.rom", "build/sub.rom", "build/zerobas-main-eu.rom",
          "build/disk.rom"]

# Joined from dirname(OUT), not OUT/"..": a path that climbs out with `..` only resolves when OUT exists, and
# gate_wt's worktree is `git clean -fdx`'d, so pick_gates would read "no full green on record" before the
# battery made gate_logs.
LAST_GREEN = os.path.join(os.path.dirname(OUT), "gate_last_green.json")

# What an emulator unit reads besides the ROM: its own code, the harness, and the Makefile recipe that
# launches it. If none of those moved and the ROM did not move, the unit cannot return a different verdict, so
# skipping it is a proof, not a judgement about what a diff can affect (judgement about blast radius failed
# repeatedly, each time caught by a gate nobody expected).
FINGERPRINT_TREES = ("probes", "tests", "tools")
# A file outside the fingerprinted trees that a unit still reads is named here: it is then covered
# file-by-file, and `unfingerprinted_scripts` exempts what is named here.
FINGERPRINT_FILES = ("Makefile",)


def source_fingerprint():
    h = hashlib.sha256()
    for root in FINGERPRINT_TREES:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in sorted(dirnames) if d != "__pycache__"]
            for fn in sorted(filenames):
                if fn.endswith((".py", ".tcl", ".sh")):
                    fp = os.path.join(dirpath, fn)
                    h.update(fp.encode())
                    with open(fp, "rb") as fh:
                        h.update(fh.read())
    for fp in FINGERPRINT_FILES:
        if os.path.exists(fp):
            with open(fp, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:16]


# Unit-test is provably inert on a docs-only change and is skipped then. Measured: an audit hook on every
# Python process of a unit-test run (spawned workers included) saw 1125 tracked files opened and none under
# docs/, todo/ or TODO.md (evidence/AE_speed_ut_audit.out's run; the reads were probes/ tests/ tools/ the
# ROM sources build/ the Makefile and two evidence/*.json fixtures; pasmo reads the rest of the ROM sources,
# which the fingerprint covers whole). So its fingerprint is every tracked file but docs/**, todo/**, TODO.md,
# any *.md, and evidence/ other than *.json. A green unit-test records it, and a static / scoped run (the
# planner passes --skip-proven) skips unit-test when it is unchanged; full always runs it. selftest-check does
# not qualify: the same audit saw it open ~650 docs/ and todo/ files.
UT_FP_FILE = os.path.join(SLOW_PIN_KEEP, "unit_test.fp")


def ut_input(f):
    """is tracked file f an input of unit-test? (the audit's answer, see UT_FP_FILE)"""
    return not (f.startswith(("docs/", "todo/")) or f == "TODO.md" or f.endswith(".md")
                or (f.startswith("evidence/") and not f.endswith(".json")))


def unit_test_fingerprint():
    h = hashlib.sha256()
    files = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True).stdout.split(b"\0")
    for f in sorted(x.decode() for x in files if x):
        if not ut_input(f):
            continue
        try:
            with open(os.path.join(ROOT, f), "rb") as fh:
                h.update(f.encode() + b"\0" + fh.read())
        except OSError:
            h.update(f.encode() + b"\0<missing>")
    return h.hexdigest()[:20]


def inert_against_last_green():
    """-> (True, why) when the emulator tier provably cannot move.

    The record is only ever written by a full, fully green run, so the proof always chains
    back to a battery that booted the machines. A skipped run never updates it, or a chain
    of skips would vouch for nothing but itself."""
    try:
        with open(LAST_GREEN) as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        return False, "no green full battery on record"
    if rec.get("images") != hashes():
        return False, "ROM images differ from the last green battery"
    if rec.get("sources") != source_fingerprint():
        return False, "probes/tests/tools or the Makefile changed"
    stray = unfingerprinted_scripts()
    if stray:
        return False, ("an emulator recipe runs a script OUTSIDE the fingerprint: "
                       + " ".join(sorted(stray)[:4]))
    return True, (f"ROMs and probe/test/tool sources byte-identical to the green "
                  f"full battery of {rec.get('when', '?')}")


# The skip is a proof only while every script an emulator unit runs lives in a fingerprinted tree
# (probes/tests/tools + the Makefile). Wire an `evidence/` probe into an acceptance recipe and the tier could
# move with the fingerprint unchanged, a silent false green. evidence/ is tracked on purpose (knives,
# probes, characterisations), so the hazard is live; the premise is re-derived at every skip (~0.03 s per
# target). Measured: 0 of the 23 emulator recipes referenced a script outside the fingerprint.
SCRIPT_REF = re.compile(r"([\w./-]+\.(?:py|tcl|sh))")
# A path in a comment is a citation, not a dependency. In a recipe, naming a script runs it; in a .py file it
# usually does not (this repo cites probes in prose everywhere), so a hop only counts from a line that wires
# something. Measured: 30 scratchpad paths reduced to 1, `check_perf_pins.py`'s stopwatch.
WIRE_LINE = re.compile(r"sys\.path|subprocess|runpy|import_module"
                       r"|spec_from_file_location|Popen|check_call|check_output")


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


def unfingerprinted_scripts(read_recipe=_make_n, exists=None, read_file=None):
    """-> the set of scripts an emulator recipe runs from outside the fingerprint.

    `read_recipe`/`exists` are injected by the selftest so the arm can drive a synthetic recipe.
    Planting a stray reference in the real Makefile would be one more gate mutating a shared
    tracked file mid-battery, a class that already produces false 'real' verdicts under a
    parallel battery."""
    if exists is None:
        exists = lambda ref: os.path.exists(os.path.join(ROOT, ref))
    if read_file is None:
        def read_file(ref):
            try:
                with open(os.path.join(ROOT, ref)) as fh:
                    return fh.read()
            except OSError:
                return ""
    stray, hop1 = set(), []

    # `hop1` is appended to while it is walked unless `collect` is False: two tools that name each other
    # would re-queue one another forever. One hop means one hop, and each file at most once.
    def consider(ref, collect=True):
        ref = ref.lstrip("./")
        if ref in FINGERPRINT_FILES:
            return                       # covered file-by-file, not by a tree
        if ref.startswith(FINGERPRINT_TREES):
            if collect and ref not in hop1:
                hop1.append(ref)         # inside -- but what does IT reach?
        elif exists(ref):
            stray.add(ref)

    for target in EMULATOR:
        out = read_recipe(target)
        if out is None:
            # Cannot read the recipe -> cannot prove the premise -> do not skip.
            return {f"<make -n {target} failed>"}
        for ref in SCRIPT_REF.findall(out):
            consider(ref)

    # One hop further: a recipe may name a tool inside the fingerprint while the work it does lives
    # outside it (`check_perf_pins.py` is in tools/; the stopwatch it measures with is in evidence/).
    # Only one hop, and only for text that looks like a path: a bare `import foo` is invisible, so a tool
    # reaching out of tree must name the file (`check_perf_pins.py` does, next to its sys.path insert).
    for ref in hop1:
        if not ref.endswith(".py"):
            continue
        for line in read_file(ref).splitlines():
            if not WIRE_LINE.search(line):
                continue
            for inner in SCRIPT_REF.findall(line):
                if inner.lstrip("./") != ref:
                    consider(inner, collect=False)
    return stray


def selftest():
    """The premise check must refuse a skip when an emulator recipe reaches outside the
    fingerprint, and must not refuse when it does not."""
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)

    inside = "python3 probes/basic/foo_probe.py --gate\n"
    outside = "python3 evidence/foo_probe.py --gate\n"
    seen = lambda _ref: True

    # unit-test's inputs, as the audit measured them: docs never, the ROM sources and tests always
    arm("S-UTSKIP a docs / todo / *.md / scratchpad run-file change is NOT a unit-test input",
        not any(ut_input(f) for f in ("docs/keywords/IF.md", "todo/open/D-X.md", "TODO.md", "disk/docs/x.md",
                                       "evidence/AE_x.out")))
    arm("S-UTSKIP NEGATIVE: a ROM source, a test, a tool, a probe, the Makefile, a scratchpad fixture ARE",
        all(ut_input(f) for f in ("basic/interp.asm", "disk/kernel.asm", "tests/run.py", "tools/x.py",
                                   "probes/lib/omsx_repl.py", "Makefile", "evidence/g4_pointsets.json")))
    arm("S1 a recipe wholly inside the fingerprint is clean",
        unfingerprinted_scripts(lambda t: inside, seen) == set())
    arm("S-STATICEMU no emulator-booting sweep is a STATIC unit",
        not set(SWEEPS) & set(STATIC) and set(SWEEPS) <= set(EMULATOR))
    arm("S-PINSTALE the same ROM keeps the skip",
        not sweeps_needed(True, "a b c", "a b c"))
    arm("S-PINSTALE a moved ROM runs the sweeps",
        sweeps_needed(True, "a b c", "a b d"))
    arm("S-PINSTALE no stamp on record runs the sweeps",
        sweeps_needed(True, None, "a b c"))
    arm("S-PINSTALE NEGATIVE: a run that schedules them anyway changes nothing",
        not sweeps_needed(False, None, "a b c"))
    arm("S-STATICEMU NEGATIVE: STATIC is not empty (the arm above is not vacuous)",
        "basic-reloc" in STATIC and "tiers-md-check" not in STATIC)
    arm("S2 a scratchpad script in ONE recipe is caught",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: outside if t == f else inside, seen)
        == {"evidence/foo_probe.py"})
    arm("S3 an unreadable recipe REFUSES the skip rather than passing it",
        unfingerprinted_scripts(lambda t: None, seen) != set())
    # A matcher that finds nothing would make S1 pass for the wrong reason.
    arm("S4 positive control: the matcher does find the path it is given",
        SCRIPT_REF.findall(outside) == ["evidence/foo_probe.py"])
    # An untracked path is not a hazard -- it is not what the recipe runs.
    arm("S5 a reference to a NON-EXISTENT path is not reported",
        unfingerprinted_scripts(lambda t: outside, lambda _r: False) == set())

    # --- the one-hop arms ---
    # S7 covers a recipe naming only an in-tree tool, where the tool itself reaches into scratchpad.
    tool = "python3 tools/x_probe_check.py\n"
    reach = "sys.path: evidence/foo_probe.py\n"
    arm("S7 a tool INSIDE the fingerprint reaching OUTSIDE it is caught",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: reach if r == "tools/x_probe_check.py" else "")
        == {"evidence/foo_probe.py"})
    global FINGERPRINT_FILES
    named = FINGERPRINT_FILES
    FINGERPRINT_FILES = named + ("evidence/foo_covered.py",)
    try:
        s8 = unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: ("sys.path evidence/foo_covered.py\n"
                                 if r == "tools/x_probe_check.py" else ""))
    finally:
        FINGERPRINT_FILES = named
    arm("S8 a file named in FINGERPRINT_FILES is covered, not stray", s8 == set())
    # A tool naming itself (shebang, docstring) is not a hop out of anywhere.
    arm("S9 a tool that only names itself is not reported",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: "tools/x_probe_check.py\n")
        == set())

    # S13 keeps this check usable: without it the hop would fire on the 29 scratchpad paths this repo
    # names in comments.
    arm("S13 a scratchpad path merely CITED in a comment is not a dependency",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: "# see evidence/foo_probe.py for the method\n")
        == set())

    arm("S6 the LIVE premise holds: no emulator recipe leaves the fingerprint",
        unfingerprinted_scripts() == set())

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


def lineerr_shards(k):
    sys.path.insert(0, os.path.join(ROOT, "probes", "basic"))
    sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
    import basic_probe_lineerr as m
    labels = [l for l, _, _, _ in m.CASES]
    ctrl = list(m.CONTROLS)
    buckets = [[] for _ in range(k)]
    for i, lab in enumerate(labels):       # round-robin balances the slow rows
        buckets[i % k].append(lab)
    return [(f"lineerr#{i+1}/{k}", sorted(set(b) | set(ctrl)))
            for i, b in enumerate(buckets)]


# The battery holds its own wake assertion, and so does every probe and knife runner: probes/lib/omsx_repl.py
# imports it from probes/lib/probe_awake.py, where the implementation and its reasoning live. One definition,
# two callers, so the selftest arms (S10/S11/S12) score the shared implementation.
from probe_awake import hold_awake  # noqa: E402  (probes/lib is on sys.path, l.55)


def record_green(via, root=None):
    """Write LAST_GREEN for the tree at `root` (default this one). Only tools/gate_wt.py
    --tier rerun-red calls it, with its worktree as `root` (whose own run_gates may predate
    this), after it proved a full battery's reds were re-run green on unchanged code (ROM
    trees and fingerprinted sources)."""
    if root:
        os.chdir(root)                      # hashes(), source_fingerprint() and LAST_GREEN are cwd-relative
    with open(LAST_GREEN, "w") as fh:
        json.dump({"images": hashes(), "sources": source_fingerprint(), "when": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "sha": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                         cwd=os.getcwd()).stdout.strip(), "via": via}, fh)
    print(f"recorded: a full green ({via})")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if "--record-green" in sys.argv:
        i = sys.argv.index("--record-green")
        return record_green(sys.argv[i + 1], sys.argv[i + 2] if len(sys.argv) > i + 2 else None)
    awake, awake_why = hold_awake()
    ap = argparse.ArgumentParser()
    cpu = os.cpu_count() or 8
    ap.add_argument("--jobs", type=int, default=min(8, max(2, cpu)))
    ap.add_argument("--lineerr-shards", type=int, default=8)
    ap.add_argument("--nice", type=int, default=0,
                    help="nice level for non-solo units (0=off)")
    ap.add_argument("--solo", default="",
                    help="comma list of gates run at normal priority while the "
                         "rest are niced (needs --nice)")
    ap.add_argument("--no-retry", action="store_true",
                    help="do not re-run a red gate serially to tell a contention "
                         "flake from a real regression")
    ap.add_argument("--serial", action="store_true",
                    help="run gates one at a time (no parallelism)")
    ap.add_argument("--exclude", default="")
    ap.add_argument("--keep", default="",
                    help="daily suites to run in THIS battery anyway (the planner's picks)")
    ap.add_argument("--static", action="store_true",
                    help="run ONLY the static tier (~20s) -- the fast loop for "
                         "iterating; never records a green battery")
    ap.add_argument("--docs", action="store_true",
                    help="run ONLY the units that read prose (tools/docs_tier.py: DOCS_UNITS) -- for a range whose "
                         "every path tools/docs_tier.py accepts; gate_wt.py --tier docs proves that first")
    ap.add_argument("--full", action="store_true",
                    help="run the emulator tier even when it is provably inert")
    ap.add_argument("--skip-proven", action="store_true",
                    help="(the planner, below FULL) skip unit-test when its input fingerprint is unchanged since a "
                         "green unit-test (A5)")
    ap.add_argument("--slow-sweeps", action="store_true",
                    help="run ONLY the daily measurements kwtime / kwram (+ the "
                         "static tier); every other run leaves them out")
    a = ap.parse_args()
    excl = set(x for x in a.exclude.split(",") if x)
    # --docs: the static tier minus every unit that reads no prose. It does not check that the change is
    # docs-only: tools/docs_tier.py does, and gate_wt.py --tier docs refuses without it.
    if a.docs:
        import docs_tier
        a.static = True
        excl |= set(GATES + MUTATORS + POSTCHECKS) - set(docs_tier.DOCS_UNITS)
        print(f"=== --docs: ONLY the prose readers ({' '.join(docs_tier.DOCS_UNITS)}) ===", flush=True)
    # Units left out by schedule, not by request: kwtime / kwram and the daily suites. They do not stop a
    # run from being the full green the 24 h rule reads (see LAST_GREEN below).
    sched = set()
    solo = set(x for x in a.solo.split(",") if x)
    jobs = 1 if a.serial else a.jobs

    # The sweeps' pins, kept across the wipe for a run that does not re-measure them (read into memory:
    # build/ is about to go).
    kept_pins = {}
    for _p in SWEEP_PINS + (SWEEP_STAMP,):
        try:
            kept_pins[_p] = open(_p, "rb").read()
        except OSError:
            pass
    for _g, _p in zip(SWEEPS, SWEEP_PINS):          # the slow pins' kept copy
        if _g in SLOW_SWEEPS and _p not in kept_pins:
            try:
                kept_pins[_p] = open(os.path.join(SLOW_PIN_KEEP, os.path.basename(_p)),
                                     "rb").read()
            except OSError:
                pass
    os.system(f"rm -rf {OUT} build")
    os.makedirs(OUT, exist_ok=True)
    print(f"=== warm-up (serial build of shared artifacts) ===", flush=True)
    t0 = time.time()
    t_start = t0                # the battery's start; ttot is measured from here
                            # the phases below time themselves with _t0
                            # (reassigning t0 left the warm-up and the mutators
                            # out of every printed wall)
    if sh(["make", *WARM], f"{OUT}/_warmup.log") != 0:
        print("WARM-UP FAILED:"); os.system(f"tail -25 {OUT}/_warmup.log")
        return 1
    twarm = time.time() - t0
    print(f"warm-up {twarm:.0f}s", flush=True)

    dirty_at_start = tracked_dirty()

    os.environ["ZB_TEST_TMP"] = os.path.abspath(os.path.join(OUT, "test_tmp"))

    # --- The battery measures the subject; it never replays it ---
    #
    # The refcache serves a stored reading when the machine bytes and the typed lines are unchanged. That
    # is right for iterating on a slice and wrong for a gate: with a warm store, `make
    # graphics-acceptance` on an unchanged tree would serve all 315 rows from disk, boot nothing, and
    # print ALL PASS (only probe_signal's `REPLAYED` marker gives it away). A gate that agrees because it
    # was told the answer is a case agreeing for the wrong reason. So the two mechanisms have disjoint
    # jobs: the cache is for iterating, and the skip proof is what makes an unchanged tree cheap for the
    # battery, loudly, with the skip named in the report. An explicit ZEROBAS_REFCACHE=verify (an audit,
    # which serves nothing and re-measures everything) is passed through.
    #
    # Every unit runs ZEROBAS_REFCACHE=refs: the VG-8020 and CF-3300 are fixed ROMs whose readings cannot
    # move, so a reference machine is served from the store, while a zerobas machine (by its ROM bytes,
    # then its name; probe_refcache.is_subject) is booted and measured every time, and serving one is a
    # hard stop (refuse_subject_hit). Every unit's tally line says how many reference readings were
    # replayed and that 0 zerobas ones were. An explicit =verify or =0 from the environment passes through
    # unchanged.
    _rc = os.environ.get("ZEROBAS_REFCACHE", "").strip().lower()
    if _rc in ("0", "no", "off", "false"):
        print(f"=== ZEROBAS_REFCACHE={_rc} from the environment: refcache OFF "
              f"for every unit, nothing replayed ===", flush=True)
    elif _rc in ("verify", "check"):
        # verify does the full emulator work with no cache relief, and at J=8 that starved the
        # tent-pole into the stall watchdog. An audit is worth more correct than fast.
        if jobs > 4:
            print(f"=== ZEROBAS_REFCACHE={_rc}: --jobs {jobs} -> 4 (verify "
                  f"re-measures every row; at J=8 the tent-pole starved) ===",
                  flush=True)
            jobs = 4
    else:
        os.environ["ZEROBAS_REFCACHE"] = "refs"
        print("=== refcache REFS for every unit: REFERENCE readings (VG-8020, "
              "CF-3300) are replayed from the store, zerobas is MEASURED on "
              "every run and never replayed (docs/spec-refcache.md §6) ===",
              flush=True)

    # --- is the emulator tier provably unable to move? ----------
    # unit-test's proof (see UT_FP_FILE)
    ut_fp = unit_test_fingerprint()
    if a.skip_proven and "unit-test" not in excl:
        try:
            ut_prev = open(UT_FP_FILE).read().strip()
        except OSError:
            ut_prev = None
        if ut_prev == ut_fp:
            excl.add("unit-test")
            print(f"=== unit-test SKIPPED (A5): its inputs are byte-identical to a green unit-test's ({ut_fp}) -- "
                  f"no ROM source, test, tool, probe or Makefile change ===", flush=True)
    skip_emu, skip_why = False, ""
    if a.static:
        skip_emu, skip_why = True, ("--docs: only the prose readers ran" if a.docs
                                    else "--static: the emulator tier was NOT run")
    elif not a.full:
        skip_emu, skip_why = inert_against_last_green()
    if skip_emu:
        excl |= set(EMULATOR)
        print(f"=== SKIPPING {len(EMULATOR)} emulator target(s): {skip_why} ===",
              flush=True)
    # kwtime / kwram are their own run (`make gates-sweeps`).
    keep = set(x for x in a.keep.split(",") if x)
    if a.slow_sweeps:
        excl |= set(EMULATOR) - set(SLOW_SWEEPS) - set(DAILY_SUITES)
        print("=== --slow-sweeps: ONLY kwtime / kwram and the daily suites of the "
              "emulator tier ===", flush=True)
    else:
        excl |= set(SLOW_SWEEPS)
        _daily_out = set(DAILY_SUITES) - keep
        excl |= _daily_out
        sched |= set(SLOW_SWEEPS) | _daily_out
        if _daily_out:
            print(f"=== ⏱ {len(_daily_out)} daily suite(s) not in this run (Joost "
                  "2026-11-01; `make gates-sweeps` runs them)"
                  + (f"; kept as picked: {' '.join(sorted(keep & set(DAILY_SUITES)))}"
                     if keep & set(DAILY_SUITES) else "") + " ===", flush=True)
    # A run that does not re-measure the sweeps checks the tier sheet against the pins the last run wrote
    # (said out loud) and, with none on record at all, does not run the check rather than have it refuse.
    rom_now = " ".join(hashes())
    _stamp = kept_pins.get(SWEEP_STAMP, b"").decode().strip() or None
    if sweeps_needed("kwsweep" in excl, _stamp, rom_now):
        excl -= set(PER_ROM_SWEEPS)
        print("=== D-PINSTALE: the kwsweep pin was measured on "
              + (f"ROM {_stamp}" if _stamp else "no recorded ROM")
              + f", this build is {rom_now}: kwsweep RUNS (kwtime / kwram are "
              "daily: their last pins are kept) ===", flush=True)
    for _g, _p in zip(SWEEPS, SWEEP_PINS):          # restore what this run skips
        if _g in excl and _p in kept_pins:
            os.makedirs(os.path.dirname(_p), exist_ok=True)
            open(_p, "wb").write(kept_pins[_p])
    _slow_kept = [g for g in SLOW_SWEEPS if g in excl]
    if _slow_kept:
        print(f"=== ⏱ {' / '.join(_slow_kept)} not in this run (daily, Joost "
              "2026-10-13): the tier sheet reads their last pins and says which "
              "build they describe ===", flush=True)
    if "kwsweep" in excl:
        if SWEEP_STAMP in kept_pins:
            os.makedirs(os.path.dirname(SWEEP_STAMP), exist_ok=True)
            open(SWEEP_STAMP, "wb").write(kept_pins[SWEEP_STAMP])
        if SWEEP_PINS[0] in kept_pins:
            print("=== the keyword sweeps are NOT in this run: tiers-md-check reads "
                  "the PREVIOUS run's pins, kept across the build wipe ===", flush=True)
        else:
            excl.add("tiers-md-check")
            print("=== the keyword sweeps are NOT in this run and no pin is on record: "
                  "tiers-md-check NOT RUN ===", flush=True)
            if a.docs:
                # tiers-md-check reads the TODO items and docs/tier-status.md: a docs run
                # without it gates nothing of what it was for
                print("🔴 --docs REFUSES: tiers-md-check cannot run (no kwsweep pin on record) -- use --static",
                      flush=True)
                return 1
    else:
        print(f"=== emulator tier RUNS: "
              f"{inert_against_last_green()[1] if not a.full else 'forced by --full'} ===",
              flush=True)

    def wrap(name, argv):
        if a.nice > 0 and jobs > 1 and name not in solo:
            return ["nice", "-n", str(a.nice), *argv]
        return argv

    # --- the mutators, serially, with the pool not yet running -------------
    mut_results = []
    run_mut = [g for g in MUTATORS if g not in excl]
    # the units of this run, so selftest-check can skip a selftest a unit here already runs
    os.environ["ZEROBAS_BATTERY_UNITS"] = " ".join(g for g in GATES + MUTATORS + POSTCHECKS if g not in excl)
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
                # Mutators are never retried, so their red log would be eaten unkept by the
                # next battery's `rm -rf {OUT}`. Kept under the temp root like a retried
                # unit's.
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

    solo_u, rest_u, bare = [], [], {}      # bare = un-niced argv for a serial retry
    for g in GATES:
        if g in excl:
            continue
        bare[g] = ["make", g]
        if g in run_mut:
            continue                        # already run, serially, above
        (solo_u if g in solo else rest_u).append((g, wrap(g, bare[g])))
    if "lineerr-acceptance" not in excl and not a.serial:
        rest_u[:] = [u for u in rest_u if u[0] != "lineerr-acceptance"]
        for name, only in lineerr_shards(a.lineerr_shards):
            bare[name] = ["python3", "probes/basic/basic_probe_lineerr.py",
                          "--gate", "--only", ",".join(only)]
            rest_u.append((name, wrap(name, bare[name])))
    units = solo_u + rest_u                # solo first -> grabs a worker at once

    # The torn read has no witness: a unit that writes a tracked file while 40+ others read it surfaces
    # only as an inexplicable red elsewhere, or as a build that quietly used corrupted bytes. MUTATORS was
    # wrong in both directions at once, which is the argument against a hand-maintained list, so this
    # measures instead.
    pool_before = snapshot_tracked()
    windows = {}

    print(f"=== {len(units)} units, J={jobs}"
          + (f", lineerr in {a.lineerr_shards} shards"        # only when lineerr is in this run
             if any(n.startswith("lineerr#") for n, _ in units) else "")
          + f", nice={a.nice} solo={sorted(solo) or None} ===", flush=True)

    def run(idx_unit):
        idx, (name, argv) = idx_unit
        log = f"{OUT}/{name.replace('/', '_').replace('#', '_')}.log"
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

    # The pins this pool just wrote belong to this ROM: record it, but only when every per-ROM sweep ran
    # and passed (a red one's pin is suspect). The stamp is kwsweep's alone (kwtime / kwram are daily).
    if all(results.get(g, (1,))[0] == 0 for g in PER_ROM_SWEEPS):
        with open(SWEEP_STAMP, "w") as fh:
            fh.write(rom_now + "\n")
    if a.slow_sweeps and all(results.get(g, (1,))[0] == 0 for g in DAILY_SUITES
                             if g in results):
        os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
        with open(os.path.join(SLOW_PIN_KEEP, DAILY_STAMP), "w") as fh:
            fh.write(" ".join(hashes()) + "\n")
    for _g, _p in zip(SWEEPS, SWEEP_PINS):          # keep a measured slow pin
        if _g in SLOW_SWEEPS and results.get(_g, (1,))[0] == 0 and os.path.exists(_p):
            os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
            shutil.copyfile(_p, os.path.join(SLOW_PIN_KEEP, os.path.basename(_p)))

    # The sheet follows the pins this pool just measured. With kwtime / kwram daily, docs/tier-status.md
    # is rendered before a full from their previous pins (and says "measured on an earlier build"); the
    # full re-measures them on this build, so the staged sheet cannot match by construction and
    # tiers-md-check would go red. When a slow sweep ran green here, render the sheet from the fresh pins
    # first (after the pool-write check, so it is not a pool write), say so, and let tiers-md-check verify
    # it; the commit must stage docs/tier-status.md.
    if ("tiers-md-check" not in excl
            and any(results.get(g, (1,))[0] == 0 for g in SLOW_SWEEPS)):
        _rc = sh(["make", "tiers-md"], f"{OUT}/_tiers-md-rerender.log")
        print(f"=== ⏱ the daily sweeps ran in this battery: docs/tier-status.md "
              f"re-rendered from their fresh pins (rc={_rc}) -- STAGE IT with the "
              f"commit ===", flush=True)

    # --- the post-pool serial phase (POSTCHECKS) ----------------------------
    post_results = []
    run_post = [g for g in POSTCHECKS if g not in excl]
    if run_post:
        print(f"=== {len(run_post)} post-pool unit(s), SERIAL (they read what the "
              f"pool just wrote) ===", flush=True)
        for g in run_post:
            # Not `t0`: that holds the battery's start and `ttot` is measured from it. Shadowing
            # it printed an absurd "wall 0s (7s build + -7s gates)".
            _t0 = time.time()
            rc = sh(["make", g], f"{OUT}/{g}.log", env=kwcover_env(g))
            dt = time.time() - _t0
            post_results.append((g, rc, dt, None))
            results[g] = (rc, dt)
            print(f"  rc={rc:<3d} {dt:12.0f}s  {g}", flush=True)

    # Retry red units serially, in isolation (docs/spec-probe-emutime-watchdog.md): heavy emulator gates
    # can drop a capture under concurrency (a `ref=None` on a random row), a contention flake and not a
    # regression. A real fault fails again (deterministic), a flake passes (stochastic), so this never
    # masks a bug. Serial, so at most a couple of tent-poles re-run.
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
                rc = sh(bare[n], f"{OUT}/{n.replace('/', '_').replace('#', '_')}.retry.log")
                old = results[n][0]
                results[n] = (rc, results[n][1])
                # Preserve the evidence before the next battery eats it: `main()` opens with
                # `rm -rf {OUT}`, so a red unit's log, the only artifact that can diagnose a
                # stochastic failure, survives just until the next run, and a green retry is
                # what stops anyone looking before then. Kept under the sanctioned temp root,
                # untracked, so neither the wipe nor the pool-write detector touches it.
                keep = os.path.join(probe_tmp.ROOT, "gate_flakes",
                                    f"{time.strftime('%Y%m%d-%H%M%S')}-"
                                    f"{n.replace('/', '_').replace('#', '_')}")
                try:
                    os.makedirs(keep, exist_ok=True)
                    for suffix in ("", ".retry"):
                        src = f"{OUT}/{n.replace('/', '_').replace('#', '_')}{suffix}.log"
                        if os.path.exists(src):
                            shutil.copy(src, keep)
                except OSError:
                    pass
                verdict, is_flake = retry_verdict(n, rc)
                if is_flake:
                    flaky.append(n)
                base = f"{OUT}/{n.replace('/', '_').replace('#', '_')}"
                rates = [(tag, stall_rates(f"{base}{sfx}.log"))
                         for tag, sfx in (("first", ""), ("retry", ".retry"))]
                shown = "; ".join(f"{tag} {', '.join(r)}" for tag, r in rates if r)
                print(f"  retry {n}: rc {old}->{rc}  {verdict}"
                      + (f"   [stall-kill rate -- {shown}]" if shown else ""), flush=True)

    # A post-check reads what the pool wrote, and a retry is what wrote it. tiers-md-check ran before the
    # retries, so when the pool's kwsweep flaked and was retried green, the check had already read no pin
    # and gone red (a false red; both preserved logs end `KeyError: 'tokenise'`, the msxtest temp-name
    # race). So after a recovered unit, a red post-check runs once more, still serially: its inputs may
    # only now exist. A post-check that was red for a real reason is red again, so this cannot launder a
    # failure.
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
    shard_rc = [rc for n, (rc, _) in results.items() if n.startswith("lineerr#")]
    lineerr_ran = bool(shard_rc)
    lineerr_ok = (not shard_rc) or all(rc == 0 for rc in shard_rc)
    red = [n for n, (rc, _) in results.items()
           if rc != 0 and not n.startswith("lineerr#")]
    green = sum(1 for n, (rc, _) in results.items()
                if rc == 0 and not n.startswith("lineerr#")
                and n not in skips) + int(lineerr_ran and lineerr_ok)
    # `+ int(lineerr_ok)` is conditional on lineerr_ran: lineerr_ok is vacuously true when no shard ran,
    # so excluding the emulator tier minted a phantom green that exactly covered a real red ("21/21 green"
    # with a red unit on the next line). A count that agrees for the wrong reason is worse than no count.
    total_gates = len([g for g in GATES + POSTCHECKS if g not in excl])
    print(f"\n=== wall {ttot:.0f}s ({twarm:.0f}s build + "
          f"{ttot-twarm:.0f}s gates) ===")
    if UNIT_CPU:
        top = sorted(UNIT_CPU.items(), key=lambda kv: -kv[1])
        print(f"=== CPU {sum(UNIT_CPU.values()):.0f} s over {len(UNIT_CPU)} unit(s); the most: "
              + ", ".join(f"{n[:-4] if n.endswith('.log') else n} {c:.0f}" for n, c in top[:10]) + " ===")
        try:
            with open(os.path.join(OUT, "_cpu.json"), "w") as fh:
                json.dump(dict(top), fh, indent=1)
        except OSError:
            pass
    # A partial battery must never print what a full one prints: a skipped run must not be mistaken for a
    # complete one, by a person scrolling back or by a commit message quoting it. So the word "green" is
    # qualified the moment anything was skipped, and the count of what did not run is on the same line as
    # the count of what did.
    tier = "" if not skip_emu else (" [DOCS TIER ONLY]" if a.docs else " [STATIC TIER ONLY]")
    print(f"GATES: {green}/{total_gates} green{tier}"
          + (f", {len(skips)} SKIPPED" if skips else "")
          + ("" if lineerr_ok else "  (lineerr shard FAILED)"))
    if skip_emu:
        print(f"  ⚠️  {len(EMULATOR)} EMULATOR TARGET(S) NOT RUN — {skip_why}")
        print(f"  ⚠️  this is NOT a full battery; `make gates-full` to force one")
    elif not awake:
        # Said out loud, because an assertion nobody reports is one nobody notices missing, and its
        # absence disguises itself as contention.
        print(f"  ⚠️  RAN WITHOUT AN IDLE-SLEEP ASSERTION — {awake_why}"
              f"if this host can sleep, stalls and 0-4 s preflight refusals below "
              f"may be SUSPENSION, not contention (D-NOSLEEP)")
    for n, why in sorted(skips.items()):
        print(f"  SKIPPED {n}: {why}")
    # the arithmetic must agree with the verdict
    if bool(red) == (green >= total_gates - len(skips)):
        print(f"🔴 GATE ACCOUNTING IS INCONSISTENT: green={green} "
              f"total={total_gates} skipped={len(skips)} red={red}")
    if red:
        print("RED:", " ".join(red))
        for n in red:
            print_red_evidence(n)
    if flaky:
        print("recovered flakes (green on serial retry):", " ".join(flaky))
    if pool_writes:
        print(f"🔴 BATTERY FAILED ON A POOL WRITE: {len(pool_writes)} TRACKED "
              f"FILE(S) WERE WRITTEN DURING THE PARALLEL POOL. The gate tally "
              f"above is about the gates; this is about the tree they ran on — "
              f"40+ units read these while they changed, and a torn read has no "
              f"witness of its own.")
        for f, was, now, who in pool_writes:
            print(f"     {f}{' (DELETED)' if now is None else ''}")
            print(f"       running at the write: " + (", ".join(who) if who else
                  "(no unit window covers it — the serial phase, a retry, or "
                  "something outside the battery)"))
        print("     → re-run each named unit ALONE and diff the tree, then put "
              "the offender in MUTATORS. A legitimately regenerated path goes "
              "in REGENERATED, with its reason.")
    print("hashes: " + " ".join(f"{h}" for h in hashes()))
    # A unit that plants into the tree and does not restore it is invisible
    # otherwise: the NEXT battery inherits the plant as if it were the source.
    now_dirty = tracked_dirty()
    if now_dirty is None:
        print("  ⚠️  tracked-tree check UNMEASURED (git unusable)")
    elif set(now_dirty) - set(dirty_at_start or []):
        left = sorted(set(now_dirty) - set(dirty_at_start or []))
        print(f"🔴 THE BATTERY LEFT {len(left)} TRACKED FILE(S) DIRTY that were "
              f"clean when it started -- a plant that was not restored: "
              + " ".join(left))
    # A pool write is a failure, not an advisory: an advisory nobody reads is the shape
    # `check_selftests.py` was built to end (a script red for months with no one collecting its exit
    # code). A legitimate write goes in REGENERATED with its reason, so the list cannot quietly grow.
    ok = not (red or not lineerr_ok or pool_writes)
    if results.get("unit-test", (1,))[0] == 0:          # a green unit-test vouches for its fingerprint
        try:
            os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
            with open(UT_FP_FILE, "w") as fh:
                fh.write(ut_fp + "\n")
        except OSError:
            pass
    # --- record the proof, only from a full, fully green, unexcluded run --
    # A skipped run never writes this, or a chain of skips would vouch for nothing but the first
    # link: every skip traces to a battery that really booted the machines. `not excl` alone
    # would never be true once kwtime / kwram and the daily suites leave every battery by
    # schedule (pick_gates.py would then ask for full on every commit). A unit excluded on
    # request, or a skipped emulator tier, still disqualifies; a scheduled exclusion does not.
    if ok and not skip_emu and not skips and not (excl - sched):
        try:
            with open(LAST_GREEN, "w") as fh:
                # `when`: tools/pick_gates.py forces a full battery once this is 24 h old.
                json.dump({"images": hashes(), "sources": source_fingerprint(),
                           "when": time.strftime("%Y-%m-%d %H:%M:%S"),
                           "sha": subprocess.run(["git", "rev-parse", "HEAD"],
                                                 capture_output=True, text=True,
                                                 cwd=ROOT).stdout.strip()}, fh)
            print(f"recorded: this full green battery is now the baseline a "
                  f"future skip must prove itself against")
        except OSError as e:
            print(f"⚠️  could not record the green baseline: {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
