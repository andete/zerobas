#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Run the acceptance-gate battery in PARALLEL -- build the shared artifacts once,
then fan the per-gate probes out across worker slots.

This is only safe because the harness is parallel-safe (the emulated-time watchdog
in probes/lib/omsx_repl.py and the temp-path isolation in tests/_tmp.py --
docs/spec-probe-emutime-watchdog.md); before those, heavy emulator gates flaked
under load. The warm-up builds every shared artifact (ROMs, reloc sym/rom, the
resident-ABI include, the test disk) FIRST, so in the parallel phase every gate's
FILE prerequisites are up to date and `make <gate>` runs only its probe -- no
build/ writes and no races over build artifacts, which is why this does not
violate "never run make concurrently with a battery".

🔴 WITH ONE MEASURED EXCEPTION, AND IT IS THE IMPORTANT ONE. `repack-machine` is
PHONY, so it re-runs unconditionally -- and **24 of the battery's targets name it
as a prerequisite**, so a single battery RE-PUBLISHES
`~/.openMSX/share/machines/*.xml` up to 24 times, concurrently, while every other
unit is reading it. This paragraph used to end "nothing rebuilds", which was
false for the one artifact that all 41 units share.
⏱ B5 (2026-11-25): NO LONGER. By then 246 units named it (not 24), and it is now a stamp in build/ that the
warm-up makes: a unit's `make` finds it up to date and publishes nothing. The atomic publish below still holds for
the one install the warm-up does.

That is survivable for exactly one reason: `openmsx_paths.publish()` writes to a
sibling temp and `os.replace`s it, so a reader can never see a partial file
(D-MACHXML measured the non-atomic form at 412/1200 = 34.3 % of concurrent reads
TORN). It is also why that race was reproducible at all -- it is not a rare
window, it is two dozen publishes per run. Do not remove the atomicity, and do
not read "nothing rebuilds" as covering the machine config.

`graphics-acceptance` is the tent-pole -- a ~300s monolithic, un-shardable,
memory-bandwidth-sensitive render suite -- so by default it runs at NORMAL
priority while the rest run `nice`d, keeping it off the starved cores. The 210-row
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
OUT = "scratchpad/gate_logs"

WARM = ["repack-machine", "basic-reloc", "subrom-abi-check", "disk/test720.dsk"]

# --- THE TWO TIERS (D-GATESKIP, docs/spec-gateskip.md) ----------------------
# 🎯 SPLIT BY WHAT A UNIT READS, NOT BY WHAT IT IS ABOUT. A STATIC unit reads
# tracked FILES; an EMULATOR unit boots a machine and reads the ROM. Measured
# 2026-08-28 over a full battery: 19 static units = 65 serial-seconds, 31
# emulator units = 2870. The entire cost of a battery is the emulator tier, and
# both of that day's real reds came out of the static one.
# ⏱ W2 (2026-11-25): THOSE FIGURES ARE HISTORY. On 2026-11-25 the STATIC tier was 882 unit-seconds (spec-live and
# unit-test boot or fork heavily) -- docs/gate-time-review-2026-11-25.md. Read today's from a battery log.
STATIC = """basic-reloc kwidx-check deps-check subrom-abi-check diskrom-abi-check disk-standalone-check cbios-abi-check rom-parts-check subrom-closure-check unit-test deadcode
wall-assertion-check ram-claim-check ram-map-check pin-check build-assert-check needle-case-check redundant-load-check stubinl-check rowshape-check injector-check
dead-alias-check alias-order-check size-check hostkill-check session-path-check
temp-root-check tracked-inputs-check todo-citation-check line-citation-check inputs-unchanged-check todo-marker-check todo-items-check deferral-pin-check error-alphabet-check chokepoint-check wall-literal-check
filed-pin-check disk-mount-check bios-spec-index-check kw-spec-index-check spec-rules-check spec-live
shared-body-check probe-reach-check battery-membership-check fixture-integrity-check
hook-equate-check
preflight-check latch-check diskdep-check switch-build-check
patch-freshness-check refcache-check knife-guard-check knife-rom-guard-check
selftest-check
deffn-selftest
probe-sides-selftest
z80flow-selftest""".split()

# 🔴 D-STATICEMU (2026-10-08): kwsweep / kwtime / kwram BOOT THE REFERENCES AND
# OURS FOR EVERY ROW, and they sat in STATIC -- ~26 of its ~27 minutes, and
# gates-fast's whole hour. They were put there (2183bed9) so the post-check
# tiers-md-check always had a FRESH pin, because main() wipes build/. Now they
# are EMULATOR units: a run that leaves them out keeps the PREVIOUS pins across
# the wipe (SWEEP_PINS, below), and pick_gates puts them in every ROM-changing
# SCOPED plan (its CANARY), so a ROM change still gets the keyword net.
SWEEPS = ("kwsweep", "kwtime", "kwram")
SWEEP_PINS = ("build/kwsweep-verdicts.json", "build/kwtime.json", "build/kwram.json")
# D-PINSTALE (2026-10-08): the ROM hashes the pins were MEASURED on. A run that
# would leave the sweeps out re-measures them instead when the built ROM is not
# that one -- D-STATICEMU's first ROM commit rendered the tier sheet from the
# old ROM's pins and FULL's post-check went red (D-PUTDIR, 169/170).
SWEEP_STAMP = "build/sweeps-rom.txt"
# ⏱ DAILY SWEEPS (Joost, 2026-10-13: "it is a tradeoff allowing to move faster").
# kwtime and kwram were ~34 and ~32 of a FULL battery's ~35 minutes and ran on
# EVERY ROM change (gates-fast, then FULL again). Only kwsweep -- the keyword
# net -- is per ROM now; kwtime / kwram run in FULL (daily, and every hand-off,
# tools/pick_gates.py) and their pins are carried between runs, kept in
# SLOW_PIN_KEEP as well so a knife's `rm -rf build` cannot take them.
# ⏱ OUT OF FULL TOO (Joost, 2026-10-31: "do 1, that costs nothing"): the two were
# ~36 minutes each and set a FULL battery's whole ~38-minute wall; the next unit
# is kwsweep at ~15. They are measurements for the tier sheet, not regression
# gates (neither has ever printed a RED of its own; tiers-md-check reads them).
# Every battery now leaves them out and carries their pins; `make gates-sweeps`
# (--slow-sweeps) runs ONLY them (+ the static tier), alone, once a day --
# tools/pick_gates.py says when their pins are older than that.
PER_ROM_SWEEPS = ("kwsweep",)
SLOW_SWEEPS = ("kwtime", "kwram")
# ⏱ Joost 2026-11-01: "run the long stable suites daily" (D-SUITESWEEP). The
# suites that never went red in a logged gate run (scratchpad/suite_census.out)
# and average >= 60 s. Each DID catch a knife in its own subject
# (suitesweep_knives.out: stable, not blind), so they are not dropped: a SCOPED
# run still runs one the planner PICKS for what changed (`--keep`), and
# `make gates-sweeps` runs them all, once a day.
DAILY_SUITES = ("ctrlkeys-acceptance", "screenerr-acceptance", "lnblank-acceptance",
                "math-acceptance", "ifsem-acceptance", "deffn-strict",
                "deffn-acceptance", "width-acceptance", "lineerr-acceptance",
                "arrdim-acceptance", "castail-acceptance", "nodisk-acceptance",
                "pusing-acceptance", "penderr-acceptance",
                # ⏱ A3 (2026-11-25, gate_time_review): its --say twin, daily WITH it -- it ran serially after
                # every FULL among the excluded five (~134 s) while lnblank-acceptance itself was daily
                "lnblank-say-acceptance",
                # D-DISKMSX2HOST (2026-11-27): the disk ROM on all 12 C-BIOS configs (~15 min); the battery runs 3
                "nobasic-all-acceptance")
DAILY_STAMP = "daily_suites.stamp"
SLOW_PIN_KEEP = "scratchpad/gate_pins"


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

# ⚠️ POSTCHECKS IS NOT HERE. `GATES` is what the POOL runs, and a post-pool unit
# must not also be scheduled in it. The DENOMINATOR adds it separately below --
# leaving it out of both printed "41/40 green", a tally that cannot be true.
GATES = STATIC + EMULATOR

# 🔴 `build/disk.rom` WAS MISSING FROM THIS LIST UNTIL 2026-08-28, and nobody
# noticed while the hashes were only a printed footnote. D-GATESKIP turns them
# into the thing a skip is PROVED against, at which point a ROM the machine
# boots but the fingerprint does not cover is a hole you could drive a
# regression through: `~/.openMSX/share/machines/*.xml` names all four.
IMAGES = ["build/basic-reloc.rom", "build/sub.rom", "build/zerobas-main-eu.rom",
          "build/disk.rom"]   # build/sub2.rom (D-SUB2) left with D-SUB2RETIRE 2f

# 🔴 D-LASTGREENPATH (2026-11-19): this was os.path.join(OUT, "..", ...). A path that
# climbs OUT with `..` only resolves when OUT EXISTS, and gate_wt's worktree is
# `git clean -fdx`'d, so pick_gates read "no full green on record" before the
# battery made gate_logs -- and every ROM gate since ran FULL (~19 min, not SCOPED).
LAST_GREEN = os.path.join(os.path.dirname(OUT), "gate_last_green.json")

# What an EMULATOR unit reads BESIDES the ROM: its own code, the harness, and
# the Makefile recipe that launches it. If none of those moved and the ROM did
# not move, the unit cannot return a different verdict -- so skipping it is a
# PROOF, not a judgement about what a diff "can" affect. That distinction is the
# whole design: judgement about blast radius is exactly the reasoning that
# failed three times on 2026-08-26, each caught by a gate nobody expected.
FINGERPRINT_TREES = ("probes", "tests", "tools")
# 🔴 `scratchpad/paint_stopwatch.py` IS THE MEASUREMENT `perf-pin-check` MAKES,
# and scratchpad/ is not a fingerprinted TREE (it churns; fingerprinting it
# would mean never skipping). Named here it is covered file-by-file, and
# `unfingerprinted_scripts` exempts what is named here -- so editing the
# stopwatch invalidates the skip, which is the whole point.
FINGERPRINT_FILES = ("Makefile", "scratchpad/paint_stopwatch.py")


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


# ⏱ A5 (2026-11-25, gate_time_review): UNIT-TEST IS PROVABLY INERT ON A DOCS-ONLY CHANGE, AND IS SKIPPED THEN.
# MEASURED, not assumed: an audit hook on every Python process of a unit-test run (spawned workers included) saw
# 1125 tracked files opened and NONE under docs/, todo/ or TODO.md (scratchpad/AE_speed_ut_audit.out's run; the
# reads were probes/ tests/ tools/ the ROM sources build/ the Makefile and two scratchpad/*.json fixtures -- pasmo
# reads the rest of the ROM sources, which the fingerprint covers whole). So its fingerprint is every tracked file
# but docs/**, todo/**, TODO.md, any *.md, and scratchpad/ other than *.json; a green unit-test records it, and a
# STATIC / SCOPED run (the planner passes --skip-proven) skips unit-test when it is unchanged. FULL always runs it.
# selftest-check does NOT qualify: the same audit saw it open ~650 docs/ and todo/ files.
UT_FP_FILE = os.path.join(SLOW_PIN_KEEP, "unit_test.fp")


def ut_input(f):
    """is tracked file f an input of unit-test? (the audit's answer, see UT_FP_FILE)"""
    return not (f.startswith(("docs/", "todo/")) or f == "TODO.md" or f.endswith(".md")
                or (f.startswith("scratchpad/") and not f.endswith(".json")))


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

    ⚠️ THE STORED RECORD IS ONLY EVER WRITTEN BY A **FULL, FULLY GREEN** RUN, so
    the proof always chains back to a battery that actually booted the machines.
    A skipped run never updates it -- otherwise a chain of skips would eventually
    be vouching for nothing but itself."""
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


# 🔴 THE PROOF HAS A PREMISE, AND UNTIL 2026-08-29 NOTHING CHECKED IT.
# source_fingerprint() covers probes/tests/tools + the Makefile. That makes the
# skip a proof only while every script an EMULATOR unit actually RUNS lives in
# one of those trees -- wire a `scratchpad/` probe into an acceptance recipe and
# the tier can move with the fingerprint unchanged, which is a silent false
# green. `scratchpad/` is tracked here on purpose (knives, probes,
# characterisations), so this is a live hazard, not a hypothetical one.
# 🟢 As measured 2026-08-29 the premise HOLDS -- 0 of the 23 emulator recipes
# reference a script outside the fingerprint -- and it is now RE-DERIVED at every
# skip instead of being true on the day someone looked. ~0.03 s per target.
# [[apparatus-is-part-of-the-measurement]]
SCRIPT_REF = re.compile(r"([\w./-]+\.(?:py|tcl|sh))")
# 🔴 A PATH IN A COMMENT IS A CITATION, NOT A DEPENDENCY. Inside a recipe,
# naming a script IS running it; inside a .py FILE it usually is not, and
# this repo cites its probes in prose everywhere -- the first cut of the
# one-hop scan reported **30** scratchpad paths, 29 of them documentation,
# which would have disabled the emulator skip forever. So a hop only counts
# from a line that actually WIRES something. Measured 2026-09-16: 30 -> 1,
# and the 1 is `check_perf_pins.py`'s stopwatch.
WIRE_LINE = re.compile(r"sys\.path|subprocess|runpy|import_module"
                       r"|spec_from_file_location|Popen|check_call|check_output")


# 🔴 A RETRY IS ONLY EVIDENCE WHEN THE FIRST RUN DID NOT CHANGE THE SUBJECT
# (D-RETRYSUBJ, 2026-09-21; the defect is filed in TODO's refcache-check item).
# The serial retry separates a contention FLAKE from a REGRESSION by running a
# red unit again -- which assumes the second run observes the SAME state as the
# first. `refcache-check` breaks that assumption: its recipe ends
# `probe_refcache.py --maintain`, and maintain PRUNES the store. A red run is
# therefore also a REPAIRING run.
# 🎯 SO BOTH VERDICTS ARE WRONG FOR IT, NOT JUST ONE. Green on retry does not
# mean "flake" -- it means the first run fixed it, and calling that a recovered
# flake launders a real repair [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
# Still red does not mean "real" either: the filed incident was the store aging
# past its 14-day cap, and a second run inside the same battery is a second run
# at the same instant. **A retry that cannot move the clock cannot classify a
# clock-driven red.** Observed 2026-09-19: the battery printed
# `retry refcache-check: rc 2->2  REAL (still red)` and the suite then passed
# standalone.
# ⚠️ MEMBERSHIP IS EVIDENCE, NOT A LITERAL: arm S13 reads the target's own
# recipe and requires a mutating flag in it, so this set cannot quietly rot into
# a suppression list.
SELF_REPAIRING = {
    "refcache-check": "--maintain PRUNES the store, so the red run repairs it",
}


# 🎚️ D-STALLRATE, the classifier half (Joost 2026-10-27: "Print only"): a stall kill
# carries the emulation rate over its final beat (probes/lib/omsx_repl.py), the one
# figure that separates a STARVED emulator from a FROZEN one. The retry verdict
# stays as it is -- an auto-FLAKE on a low rate could hide a real defect on a loaded
# host -- and the rates are only PRINTED beside it, for the human reading the red.
_STALL_RATE = re.compile(r"final beat interval ran at ([0-9.]+)x realtime"
                         r"|(killed during boot)")


def stall_rates(path):
    """-> the stall-kill rates a unit log names, e.g. ['0.012x', 'boot']."""
    try:
        text = open(path, errors="replace").read()
    except OSError:
        return []
    return [m.group(1) + "x" if m.group(1) else "boot" for m in _STALL_RATE.finditer(text)]


def retry_verdict(name, rc):
    """-> (verdict text, counts as a recovered FLAKE).

    A self-repairing target gets INCONCLUSIVE in BOTH directions and is never
    counted as a flake; the battery's pass/fail is unchanged (rc is rc)."""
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
    """-> the set of scripts an EMULATOR recipe runs from outside the fingerprint.

    `read_recipe`/`exists` are injected by the selftest so the arm can drive a
    SYNTHETIC recipe. 🔴 The alternative -- planting a stray reference in the real
    Makefile -- would make this the FOURTH gate that mutates a shared tracked file
    mid-battery, and that class already produces false 'real' verdicts under a
    parallel battery [[exit-safe-is-not-concurrency-safe]]."""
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

    # 🔴 `hop1` IS A LIST BEING APPENDED TO WHILE IT IS WALKED unless `collect`
    # is False -- which is how the first cut of this ran forever: two tools that
    # name each other kept re-queueing one another, silently, for 22 minutes.
    # ONE hop means ONE hop, and each file at most once.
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

    # 🔴 ONE HOP FURTHER, added 2026-09-16 with `perf-pin-check`: a recipe may
    # name a tool that is inside the fingerprint while the WORK it does lives
    # outside it. `check_perf_pins.py` is in tools/; the stopwatch it measures
    # with is in scratchpad/. Reading only recipes, this check called that
    # premise HELD. It does not hold by being inside one file.
    # ⚠️ Only ONE hop, and only for text that LOOKS like a path -- a bare
    # `import foo` is invisible, so a tool reaching out of tree must name the
    # file (`check_perf_pins.py` does, next to its sys.path insert).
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
    """🔴 The premise check must REFUSE a skip when an emulator recipe reaches
    outside the fingerprint -- and must not refuse when it does not."""
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)

    inside = "python3 probes/basic/foo_probe.py --gate\n"
    outside = "python3 scratchpad/foo_probe.py --gate\n"
    seen = lambda _ref: True

    # ⏱ A5: unit-test's inputs, as the audit measured them -- docs never, the ROM sources and tests always
    arm("S-UTSKIP a docs / todo / *.md / scratchpad run-file change is NOT a unit-test input",
        not any(ut_input(f) for f in ("docs/keywords/IF.md", "todo/open/D-X.md", "TODO.md", "disk/docs/x.md",
                                       "scratchpad/AE_x.out")))
    arm("S-UTSKIP NEGATIVE: a ROM source, a test, a tool, a probe, the Makefile, a scratchpad fixture ARE",
        all(ut_input(f) for f in ("basic/interp.asm", "disk/kernel.asm", "tests/run.py", "tools/x.py",
                                   "probes/lib/omsx_repl.py", "Makefile", "scratchpad/g4_pointsets.json")))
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
        == {"scratchpad/foo_probe.py"})
    arm("S3 an unreadable recipe REFUSES the skip rather than passing it",
        unfingerprinted_scripts(lambda t: None, seen) != set())
    # 🔴 A matcher that finds nothing would make S1 pass for the wrong reason.
    arm("S4 positive control: the matcher does find the path it is given",
        SCRIPT_REF.findall(outside) == ["scratchpad/foo_probe.py"])
    # An untracked path is not a hazard -- it is not what the recipe runs.
    arm("S5 a reference to a NON-EXISTENT path is not reported",
        unfingerprinted_scripts(lambda t: outside, lambda _r: False) == set())

    # --- the one-hop arms (D-PERFPIN) --------------------------------------
    # 🔴 S7 is the arm that was MISSING while the hole was open: a recipe naming
    # only an in-tree tool, where the tool itself reaches into scratchpad.
    tool = "python3 tools/x_probe_check.py\n"
    reach = "sys.path: scratchpad/foo_probe.py\n"
    arm("S7 a tool INSIDE the fingerprint reaching OUTSIDE it is caught",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: reach if r == "tools/x_probe_check.py" else "")
        == {"scratchpad/foo_probe.py"})
    arm("S8 a file named in FINGERPRINT_FILES is covered, not stray",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: ("sys.path scratchpad/paint_stopwatch.py\n"
                                 if r == "tools/x_probe_check.py" else ""))
        == set())
    # A tool naming ITSELF (shebang, docstring) is not a hop out of anywhere.
    arm("S9 a tool that only names itself is not reported",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: "tools/x_probe_check.py\n")
        == set())

    # 🔴 S13 is the arm that keeps this check USABLE. Without it the hop would
    # fire on the 29 scratchpad paths this repo names in COMMENTS.
    arm("S13 a scratchpad path merely CITED in a comment is not a dependency",
        unfingerprinted_scripts(
            lambda t, f=EMULATOR[0]: tool if t == f else inside, seen,
            read_file=lambda r: "# see scratchpad/foo_probe.py for the method\n")
        == set())

    arm("S6 the LIVE premise holds: no emulator recipe leaves the fingerprint",
        unfingerprinted_scripts() == set())

    # --- D-NOSLEEP: the wake assertion -------------------------------------
    held, why = hold_awake()
    if sys.platform == "darwin":
        import time as _t
        _t.sleep(0.4)                       # let caffeinate register
        a = subprocess.run(["pmset", "-g", "assertions"],
                           capture_output=True, text=True).stdout
        arm("S10 on macOS the assertion is ACTUALLY held, per pmset",
            held and "caffeinate" in a)
        # 🔴 The arm that matters: it must die with us, not leak. A caffeinate
        # bound to a DEAD pid must not still be asserting.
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

    # ---- S13..S17 the retry arm cannot classify a SELF-REPAIRING target -----
    arm("S13 an ordinary target green on retry is a FLAKE, and counts",
        retry_verdict("unit-test", 0) == ("FLAKE (green on retry)", True))
    arm("S14 an ordinary target still red is REAL, and does not count",
        retry_verdict("unit-test", 2)[0] == "REAL (still red)"
        and retry_verdict("unit-test", 2)[1] is False)
    # 🔴 THE TWO ARMS THIS EXISTS FOR -- both directions, because both
    # verdicts were wrong, and a fix that only caught the red half would leave a
    # real repair still reported as a recovered flake.
    v0, f0 = retry_verdict("refcache-check", 0)
    v2, _f2 = retry_verdict("refcache-check", 2)
    arm("S15 a self-repairing target GREEN on retry is INCONCLUSIVE, never FLAKE",
        v0.startswith("INCONCLUSIVE") and "FLAKE" not in v0)
    arm("S16 ...and is NOT counted as a recovered flake (the claim is about "
        "stochastic behaviour, and a repair is not stochastic)", f0 is False)
    arm("S17 a self-repairing target STILL RED is INCONCLUSIVE, never REAL",
        v2.startswith("INCONCLUSIVE") and "REAL" not in v2)
    # D-STALLRATE print-only: the rate is read out of a stall kill's own wording
    import tempfile as _tf
    with _tf.NamedTemporaryFile("w", suffix=".log", delete=False) as _f:
        _f.write("x\nstall watchdog: ... the final beat interval ran at 0.012x realtime, ...\n"
                 "stall watchdog: ... this run was killed during boot\n")
    _r = stall_rates(_f.name)
    os.unlink(_f.name)
    arm("S17a a stall kill's final-beat rate is read out for the retry line",
        _r == ["0.012x", "boot"])
    arm("S17b a log with no stall kill names no rate", stall_rates(os.devnull) == [])
    # ⚠️ MEMBERSHIP MUST BE EARNED BY THE RECIPE, or this becomes a list of
    # targets someone wanted to stop failing.
    bad = []
    for t in SELF_REPAIRING:
        rec = _make_n(t) or ""
        if not re.search(r"--maintain|--prune|--repair", rec):
            bad.append(t)
    arm("S18 every SELF_REPAIRING member's own recipe shows a mutating flag "
        f"(checked: {' '.join(sorted(SELF_REPAIRING))})", not bad)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1

# 🔴 GATES THAT MUTATE A SHARED TRACKED FILE TO SELF-TEST, THEN RESTORE IT.
# Each one is EXIT-safe already (D-KNIFEGUARD: the original is held in memory and
# put back by try/finally AND atexit), but exit-safety is not the hazard here --
# a CONCURRENT READER is, and a 43-unit parallel battery is exactly that:
#
#   switch-build-check   mutates basic/sysvars.inc  (tools/check_switch_builds.py)
#   diskdep-check        mutates the MAKEFILE       (tools/check_disk_deps.py)
#   wall-literal-check   mutates tracked probe/tool sources (check_wall_literals.py)
#
# 2026-08-28 this cost a red `unit-test`: pasmo read basic/sysvars.inc mid-write
# and reported "Unexpected 'EQ' used as instruction on line 4216" -- the LABEL of
# a valid `equ` line, gone. The serial retry passed, so the battery called it a
# FLAKE. It was not. `unit-test` is deterministic and takes 22 s; it has no
# business flaking, and the retry masked a real race.
#
# Same class as the machine-XML race and the openMSX settings flake: a shared
# mutable file read in parallel. The `--solo` flag does NOT fix it -- solo only
# schedules a unit FIRST, it does not grant exclusivity. These run SERIALLY,
# before the pool starts. Cost: a few seconds of a ~430 s battery.
#
# 🔴 AND THE LIST NAMED THE WRONG UNITS (D-SELFMUT, 2026-09-01). Measured, one
# gate at a time, watching the mtimes of the tracked files each could touch:
#
#   switch-build-check   mutates NOTHING      ROMs stale after: none
#   diskdep-check        mutates NOTHING      ROMs stale after: none
#   wall-literal-check   mutates NOTHING      ROMs stale after: none
#   selftest-check       mutates basic/sysvars.inc, Makefile,
#                        probes/basic/basic_probe_clear.py
#                                             ROMs stale after: BOTH
#
# The three that were serialised do not plant, because the PLANTING lives behind
# `--selftest` and their recipes never pass it (`make wall-literal-check` runs
# `check_wall_literals.py` bare). The only unit that passes it is
# `selftest-check` -- `check_selftests.py` invokes every advertised `--selftest`,
# two of which plant into the real tree on purpose -- and it was in the PARALLEL
# POOL. The guard was aimed at the tools instead of at the CALLERS that arm them.
# 🎯 Same shape as the coverage rows whose geometry cannot reach their case: ask
# not "can this tool mutate" but "does THIS INVOCATION mutate".
#
# The three are kept: they cost ~5 s serial, their tools are one recipe edit away
# from planting, and removing them would trade a measured cost for an unmeasured
# risk. selftest-check is the one that was doing the damage, and it is ~44 s.
MUTATORS = ["switch-build-check", "diskdep-check", "wall-literal-check",
            "selftest-check"]

# ⏱ B2 (2026-11-25, gate_time_review): A RESTORED PLANT KEEPS ITS NEW MTIME, and a moved Makefile or sysvars.inc
# makes the post-mutator refresh rebuild everything. A mutator that put a file's BYTES back gets its MTIME back too:
# compared against the index blob (a clean file) or a copy taken before (a dirty one). A file whose bytes really
# changed keeps its new mtime, so the refresh still rebuilds exactly what changed.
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


# --- units that must run AFTER the pool, serially ----------------------------
# 🔴 D-TIERDOC, and the placement was WRONG TWICE BEFORE IT WAS RIGHT. The first
# version put `tiers-md-check` in MUTATORS, reasoning that it READS
# build/kwsweep-verdicts.json while the pool's `kwsweep` REWRITES it, so it had to
# run before the pool. It went red every run, and the refusal it printed named the
# real cause: **`main()` OPENS WITH `rm -rf {OUT} build`**, so the pin is GONE for
# the whole battery until the pool's own kwsweep recreates it. Nothing can read
# that pin before the pool; there is no "before" to run in.
# 🎯 AND THE RIGHT PLACEMENT IS THE STRONGER INVARIANT ANYWAY: run after the pool
# and the check compares the committed doc against the pin THIS battery just
# measured, not against whatever happened to be on disk beforehand.
# ⚠️ Excluded from the serial flake retry for the same reason MUTATORS are -- it
# already ran alone, so a red cannot be contention.
POSTCHECKS = ["tiers-md-check"]

# Regenerated by a build or a gate, so DIRTY AFTER A BATTERY IS NORMAL for these
# and only these. The list is the class D-GENFRESH enumerated from make's own
# database (a tracked path that is also a Makefile target), which is exactly the
# set a battery may legitimately refresh under you.
REGENERATED = ["zerobas-main-eu.ips", "zerobas-main-eu.bps",
               "tape/zerobas-tape-msx1.ips", "tape/zerobas-tape-msx1.bps",
               "sub/basic-resident-abi.inc", "sub/math-coeffs.inc",
               # NOT a make target, and in this list on purpose: kwsweep rewrites
               # its NEEDS-RIG carry every time the rigfw board answers (the
               # verdicts, and their timestamps), and kwsweep is its ONLY reader,
               # so no pool unit can read it torn. With the board plugged in the
               # battery went rc 2 on a 135/135 run for exactly this (2026-09-27).
               "scratchpad/kwsweep-rig-carry.json"]


def snapshot_tracked():
    """{path: (mtime, size)} for every tracked file a pool unit has no business
    touching. Returns None if git is unusable -- UNMEASURED, never "clean"."""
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
    """Which units were RUNNING when each changed file was written.

    🎯 THE MTIME IS A TIMESTAMP, WHICH IS WHY THIS CAN ATTRIBUTE AND NOT MERELY
    DETECT: the file itself records the instant of the write, so the candidates
    are the units whose [start, end] window contains it.
    ⚠️ UNDER PARALLELISM THAT IS A CANDIDATE SET, NOT A CULPRIT. Every unit
    running at that moment is named; with J=8 that is up to 8 names. It narrows
    a battery-wide "something wrote to the tree" down to the handful worth
    re-running alone, and it says so rather than pretending to a single answer.
    A restore that also restores the mtime is invisible here, and that limit is
    real -- it is the reason this checks mtime AND size rather than content."""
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
    """D-KWCOVER: tag this unit's typed-line capture with its suite name, so the
    coverage analyser can say WHICH gate runs a keyword and not merely that one
    does. Returns None (inherit) unless the capture is armed, so the battery's
    normal environment is untouched."""
    if not os.environ.get("ZEROBAS_KWCOVER"):
        return None
    return dict(os.environ, ZEROBAS_KWCOVER_TAG=name)


UNIT_CPU: dict[str, float] = {}     # ⏱ (2026-11-25, gate_time_review): log name -> CPU seconds, descendants included


def sh(argv, log, env=None):
    # guarded() is a no-op passthrough here (argv is make/python3/nice, never a
    # -machine openMSX launch -- those live guarded inside the probes), but it is
    # what preflight-check requires of every spawn site (spec-probe-preflight).
    # ⏱ os.wait4: the unit's CPU (user + sys, every descendant it waited for) -- the unit-SECONDS a log prints
    # understate a unit with its own inner pool, and a later decision should rest on CPU, not wall.
    with open(log, "w") as f:
        proc = subprocess.Popen(omsx_preflight.guarded(argv), stdout=f, stderr=subprocess.STDOUT, env=env)
        _, status, ru = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        UNIT_CPU[os.path.basename(log)] = ru.ru_utime + ru.ru_stime
        return proc.returncode


# A unit may exit 0 while declaring it could not measure anything -- the shipped
# patch pair cannot be regenerated without a C-BIOS checkout, for instance. It
# says so with this sentinel and the tally counts it SKIPPED, never green: a
# check that silently passes when it cannot run is the 0/0-ALL-CONVERGED shape.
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


# 🔴 D-NOSLEEP (2026-08-30): THE BATTERY HOLDS ITS OWN WAKE ASSERTION -- and
# since D-AWAKE (same day) it is NOT THE ONLY THING THAT DOES, and no longer owns
# the code. The record of the night it cost, and the reasoning, live with the
# implementation in `probes/lib/probe_awake.py`; that module is imported by
# `probes/lib/omsx_repl.py` so EVERY probe and knife runner holds one too, not
# just `make gates`.
# ⚠️ ONE DEFINITION, TWO CALLERS. This used to be a private copy here; a second
# copy in the probe lib would have been two places to fix the day the mechanism
# changes. The selftest arms below (S10/S11/S12) still exercise THIS name, so
# they now score the shared implementation.
from probe_awake import hold_awake  # noqa: E402  (probes/lib is on sys.path, l.55)


def record_green(via, root=None):
    """D-GATERERUN (2026-12-04): write LAST_GREEN for the tree at `root` (default this one) -- only tools/gate_wt.py
    --tier rerun-red calls it, with its worktree as `root` (whose own run_gates may predate this), after it proved a
    FULL's reds were re-run green on unchanged code (ROM trees and fingerprinted sources)."""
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
    # D-GATEKNIFESKIP (2): the DOCS tier is the static tier minus every unit that reads no prose. It does NOT check
    # that the change is docs-only -- tools/docs_tier.py does, and gate_wt.py --tier docs refuses without it.
    if a.docs:
        import docs_tier
        a.static = True
        excl |= set(GATES + MUTATORS + POSTCHECKS) - set(docs_tier.DOCS_UNITS) - {"selftest-check"}
        os.environ["ZEROBAS_SELFTEST_ONLY"] = " ".join(docs_tier.PROSE_SELFTESTS)
        print(f"=== --docs: ONLY the prose readers ({' '.join(docs_tier.DOCS_UNITS)}; selftest-check limited to "
              f"{' '.join(docs_tier.PROSE_SELFTESTS)}) ===", flush=True)
    # Units left out BY SCHEDULE, not by request: kwtime / kwram (their own run,
    # 2026-10-31) and the daily suites (Joost 2026-11-01). They do not stop a
    # run from being the full green the 24 h rule reads -- see LAST_GREEN below.
    sched = set()
    solo = set(x for x in a.solo.split(",") if x)
    jobs = 1 if a.serial else a.jobs

    # D-STATICEMU: the sweeps' pins, kept across the wipe for a run that does
    # not re-measure them (read into memory: build/ is about to go).
    kept_pins = {}
    for _p in SWEEP_PINS + (SWEEP_STAMP,):
        try:
            kept_pins[_p] = open(_p, "rb").read()
        except OSError:
            pass
    for _g, _p in zip(SWEEPS, SWEEP_PINS):          # ⏱ the slow pins' kept copy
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
    t_start = t0                # ⏱ W1 (2026-11-25): the battery's start -- ttot is measured from HERE; the phases
                                # below time themselves with _t0 (the mutator phase reassigned t0, and every printed
                                # wall left out the warm-up and the mutators: ~105 s of serial time, gate_time_review)
    if sh(["make", *WARM], f"{OUT}/_warmup.log") != 0:
        print("WARM-UP FAILED:"); os.system(f"tail -25 {OUT}/_warmup.log")
        return 1
    twarm = time.time() - t0
    print(f"warm-up {twarm:.0f}s", flush=True)

    dirty_at_start = tracked_dirty()

    os.environ["ZB_TEST_TMP"] = os.path.abspath(os.path.join(OUT, "test_tmp"))

    # --- 🔴 THE BATTERY MEASURES THE SUBJECT; IT NEVER REPLAYS IT -----------
    # D-REFCACHE serves a stored reading when the machine bytes and the typed
    # lines are unchanged. That is right for ITERATING on a slice and wrong for
    # a GATE: with a warm store, `make graphics-acceptance` on an unchanged tree
    # serves all 315 rows from disk, boots nothing, and prints ALL PASS.
    # 🎯 I FOUND THIS BY DOING IT TO MYSELF -- a bisect run "passed" without
    # measuring anything, and only probe_signal's `REPLAYED` marker gave it
    # away. A gate that agrees because it was told the answer is the purest form
    # of a case agreeing for the wrong reason.
    # So the two mechanisms get DISJOINT jobs: the cache is for iteration, and
    # D-GATESKIP is what makes an unchanged tree cheap for the battery -- loudly,
    # with the skip named in the report. An explicit ZEROBAS_REFCACHE=verify (an
    # audit, which serves nothing and re-measures everything) is passed through.
    # [[a-case-that-agrees-can-agree-for-the-wrong-reason]]
    # 🟢 D-REFSONLY (Joost 2026-11-03, asked whether batteries should use the
    # cache: "References only"). The finding above was about replaying the
    # SUBJECT; the VG-8020 and CF-3300 are fixed ROMs whose readings cannot
    # move. So every unit now runs ZEROBAS_REFCACHE=refs: a reference machine is
    # served from the store, a zerobas machine (by its ROM bytes, then its name;
    # probe_refcache.is_subject) is booted and measured EVERY time, and serving
    # one is a hard stop (refuse_subject_hit). The subject is still measured on
    # every battery run; only constants are replayed, and every unit's tally
    # line says how many REFERENCE readings were and that 0 zerobas ones were.
    # An explicit =verify or =0 from the environment passes through unchanged.
    _rc = os.environ.get("ZEROBAS_REFCACHE", "").strip().lower()
    if _rc in ("0", "no", "off", "false"):
        print(f"=== ZEROBAS_REFCACHE={_rc} from the environment: refcache OFF "
              f"for every unit, nothing replayed ===", flush=True)
    elif _rc in ("verify", "check"):
        # verify does the FULL emulator work with no cache relief, and at J=8
        # that starved the tent-pole into the stall watchdog. An audit is worth
        # more correct than fast.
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

    # --- D-GATESKIP: is the emulator tier provably unable to move? ----------
    # ⏱ A5: unit-test's proof (see UT_FP_FILE)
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
    # ⏱ 2026-10-31: kwtime / kwram are their own run (`make gates-sweeps`).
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
    # D-STATICEMU: a run that does not re-measure the sweeps checks the tier sheet
    # against the pins the LAST run wrote -- said out loud -- and, with none on
    # record at all, does not run the check rather than have it refuse.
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
                # tiers-md-check reads the TODO items and docs/tier-status.md: a DOCS run without it gates nothing
                # of what it was for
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
    # ⏱ A4 (2026-11-25): the units of THIS run, so selftest-check can skip a selftest a unit here already runs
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
                # 🔴 D-FLAKEKEEP for MUTATORS TOO (2026-11-26): they are never retried, so their red log was the
                # one the next battery's `rm -rf {OUT}` ate unkept -- selftest-check went red once in a B4 A/B
                # run (OFF3) and nothing could say why. Kept under the temp root like a retried unit's.
                try:
                    keep = os.path.join(probe_tmp.ROOT, "gate_flakes", f"{time.strftime('%Y%m%d-%H%M%S')}-{g}")
                    os.makedirs(keep, exist_ok=True)
                    shutil.copy(f"{OUT}/{g}.log", keep)
                    print(f"  (log kept: {keep})", flush=True)
                except OSError:
                    pass
        # 🔴 A RESTORED PLANT IS NOT A RESTORED TREE. The selftests put the
        # bytes back but the MTIME moves, so both repack ROMs are stale the
        # moment this phase ends -- and the pool's first units then race the
        # rebuild their own prerequisites trigger. Whichever probe reaches its
        # preflight inside that window refuses with "NOTHING WAS MEASURED",
        # scores rc=2, and passes on the serial retry: a REAL defect wearing a
        # flake's clothes, seen twice in one day on float-acceptance and earlier
        # on math-acceptance. Rebuilding here costs one relink, once.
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

    # 🔴 THE TORN READ HAS NO WITNESS (D-SELFMUT residual). The stale-ROM half of
    # that race announces itself because a preflight refuses; a unit that writes
    # a tracked file while 40+ others read it surfaces only as an inexplicable
    # red somewhere else, or as a build that quietly used corrupted bytes.
    # Serialising the one known offender fixed today; nothing stopped the next
    # planting `--selftest` from landing in a POOL unit -- and MUTATORS had
    # already been wrong in BOTH directions at once, which is the argument
    # against a list maintained by hand. This measures instead.
    pool_before = snapshot_tracked()
    windows = {}

    print(f"=== {len(units)} units, J={jobs}"
          + (f", lineerr in {a.lineerr_shards} shards"        # ⏱ W10: only when lineerr is IN this run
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
        # ⚠️ MEASURED HERE, REPORTED IN THE SUMMARY. It has to be taken before
        # the serial retries run (they would write the tree themselves and
        # blur the windows); it has to be PRINTED after the verdict, or a
        # "N/N green" line lands underneath a red finding and reads as the
        # answer [[an-unnamed-outcome-reads-as-no-outcome]].

    # D-PINSTALE: the pins this pool just wrote belong to THIS ROM -- record it,
    # but only when all three sweeps ran and passed (a red one's pin is suspect).
    # ⏱ the stamp is kwsweep's alone now (kwtime / kwram are daily).
    if all(results.get(g, (1,))[0] == 0 for g in PER_ROM_SWEEPS):
        with open(SWEEP_STAMP, "w") as fh:
            fh.write(rom_now + "\n")
    if a.slow_sweeps and all(results.get(g, (1,))[0] == 0 for g in DAILY_SUITES
                             if g in results):
        os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
        with open(os.path.join(SLOW_PIN_KEEP, DAILY_STAMP), "w") as fh:
            fh.write(" ".join(hashes()) + "\n")
    for _g, _p in zip(SWEEPS, SWEEP_PINS):          # ⏱ keep a measured slow pin
        if _g in SLOW_SWEEPS and results.get(_g, (1,))[0] == 0 and os.path.exists(_p):
            os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
            shutil.copyfile(_p, os.path.join(SLOW_PIN_KEEP, os.path.basename(_p)))

    # ⏱ THE SHEET FOLLOWS THE PINS THIS POOL JUST MEASURED (2026-10-13). With
    # kwtime / kwram daily, docs/tier-status.md is rendered BEFORE a FULL from
    # their previous pins (and says "measured on an earlier build"); the FULL
    # re-measures them on THIS build, so the staged sheet cannot match by
    # construction -- the first FULL after the cadence change went red on
    # tiers-md-check for exactly that. When a slow sweep ran green here, render
    # the sheet from the fresh pins first (after the pool-write check, so it is
    # not a pool write), say so, and let tiers-md-check verify it; the commit
    # must STAGE docs/tier-status.md.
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
            # ⚠️ NOT `t0` -- that name holds the battery's start and `ttot` is
            # measured from it at the end. Shadowing it printed "wall 0s (7s
            # build + -7s gates)", a summary line that was arithmetically absurd
            # and still got past a green run.
            _t0 = time.time()
            rc = sh(["make", g], f"{OUT}/{g}.log", env=kwcover_env(g))
            dt = time.time() - _t0
            post_results.append((g, rc, dt, None))
            results[g] = (rc, dt)
            print(f"  rc={rc:<3d} {dt:12.0f}s  {g}", flush=True)

    # RETRY red units SERIALLY, in isolation (docs-spec-probe-emutime-watchdog):
    # heavy emulator gates can drop a capture under concurrency (a `ref=None` on a
    # random row) -- a contention FLAKE, not a regression. Re-run each red unit
    # alone: a real fault fails again (deterministic), a flake passes (stochastic),
    # so this never masks a bug. Serial, so at most a couple of tent-poles re-run.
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
                # 🔴 PRESERVE THE EVIDENCE BEFORE THE NEXT BATTERY EATS IT
                # (D-FLAKEKEEP, 2026-09-02). `main()` opens with
                # `rm -rf {OUT}`, so a red unit's log -- the ONLY artifact that
                # can diagnose a stochastic failure -- survives just until the
                # next run. And a green retry is exactly what stops anyone
                # looking before then: badfnum-acceptance named its diverging
                # row correctly and the line was gone by the time it was wanted.
                # Kept under the sanctioned temp root, untracked, so neither the
                # wipe nor the pool-write detector touches it.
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

    # 🔴 D-FASTPIN (2026-09-26): A POST-CHECK READS WHAT THE POOL WROTE, AND A
    # RETRY IS WHAT WROTE IT. tiers-md-check ran BEFORE the retries, so when the
    # pool's kwsweep flaked (rc 2 at 0 s) and was retried green, the check had
    # already read NO pin and gone red -- twice in one day, a false red each
    # time (both preserved logs end `KeyError: 'tokenise'`, the msxtest temp-name
    # race, since fixed). So after a recovered unit, a RED post-check runs once
    # more, still serially: its inputs may only now exist. A post-check that was
    # red for a real reason is red again, so this cannot launder a failure.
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
    # 🔴 `+ int(lineerr_ok)` USED TO BE UNCONDITIONAL, AND THE FIRST `gates-fast`
    # RUN PRINTED "21/21 green" WITH A RED UNIT ON THE NEXT LINE. lineerr_ok is
    # VACUOUSLY true when no shard ran, so excluding the emulator tier minted a
    # phantom green that exactly covered the real red. A count that agrees for
    # the wrong reason is worse than no count.
    # [[a-case-that-agrees-can-agree-for-the-wrong-reason]]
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
    # 🔴 A PARTIAL BATTERY MUST NEVER PRINT WHAT A FULL ONE PRINTS. The whole
    # risk of D-GATESKIP is a skipped run being MISTAKEN for a complete one --
    # by a person scrolling back, or by me quoting it in a commit message. So
    # the word "green" is qualified the moment anything was skipped, and the
    # count of what did not run is on the same line as the count of what did.
    tier = "" if not skip_emu else (" [DOCS TIER ONLY]" if a.docs else " [STATIC TIER ONLY]")
    print(f"GATES: {green}/{total_gates} green{tier}"
          + (f", {len(skips)} SKIPPED" if skips else "")
          + ("" if lineerr_ok else "  (lineerr shard FAILED)"))
    if skip_emu:
        print(f"  ⚠️  {len(EMULATOR)} EMULATOR TARGET(S) NOT RUN — {skip_why}")
        print(f"  ⚠️  this is NOT a full battery; `make gates-full` to force one")
    elif not awake:
        # 🔴 SAID OUT LOUD, because an assertion nobody reports is one nobody
        # notices missing -- and its absence disguises itself as contention.
        print(f"  ⚠️  RAN WITHOUT AN IDLE-SLEEP ASSERTION — {awake_why}"
              f"if this host can sleep, stalls and 0-4 s preflight refusals below "
              f"may be SUSPENSION, not contention (D-NOSLEEP)")
    for n, why in sorted(skips.items()):
        print(f"  SKIPPED {n}: {why}")
    # the arithmetic must agree with the verdict, and now it says so out loud
    if bool(red) == (green >= total_gates - len(skips)):
        print(f"🔴 GATE ACCOUNTING IS INCONSISTENT: green={green} "
              f"total={total_gates} skipped={len(skips)} red={red}")
    if red:
        print("RED:", " ".join(red))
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
    # 🔴 A POOL WRITE IS A FAILURE, NOT AN ADVISORY. An advisory nobody reads is
    # the shape `check_selftests.py` was built to end (a script red for months
    # with no one collecting its exit code). If a write turns out to be
    # legitimate it goes in REGENERATED with its reason, the way EXPECT_ARG
    # entries do -- the list cannot quietly grow.
    ok = not (red or not lineerr_ok or pool_writes)
    if results.get("unit-test", (1,))[0] == 0:          # ⏱ A5: a green unit-test vouches for its fingerprint
        try:
            os.makedirs(SLOW_PIN_KEEP, exist_ok=True)
            with open(UT_FP_FILE, "w") as fh:
                fh.write(ut_fp + "\n")
        except OSError:
            pass
    # --- record the proof, and ONLY from a full, fully green, unexcluded run --
    # ⚠️ A SKIPPED RUN NEVER WRITES THIS. If it did, a chain of skips would end
    # up vouching for nothing but the first link, and the proof would decay into
    # a habit. Every skip traces to a battery that really booted the machines.
    # 🔴 `not excl` alone (until 2026-11-03) was never true again once kwtime /
    # kwram (10-31) and then the daily suites (11-01) left every battery BY
    # SCHEDULE: no record was written after 2026-10-31 20:55, so pick_gates.py
    # asked for FULL on every commit. A unit excluded on request, or a skipped
    # emulator tier, still disqualifies; a scheduled one does not.
    if ok and not skip_emu and not skips and not (excl - sched):
        try:
            with open(LAST_GREEN, "w") as fh:
                # `when`: tools/pick_gates.py forces a full battery once this is
                # 24 h old (Joost, 2026-10-13; it counted commits from `sha`
                # for the every-5th rule of 2026-09-24).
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
