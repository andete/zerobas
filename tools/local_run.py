#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The local run: everything the author's Mac can check that GitHub cannot, in one command.

    python3 tools/local_run.py [--only SUITE,...] [--verify] [--no-knives] [--no-sweeps] [--no-static] [--dry-run] [--jobs N]
    python3 tools/local_run.py --suites [--only SUITE,...]      # step 3 alone (after a push: tools/ship.py --local)
    make local [LOCAL_ARGS="--only prec-acceptance --no-knives"]

It has no fixed time: step 3 after a push that changes a ROM or a probe, all of it before a hand-over.
Nothing is pushed or committed; the run reports. The three runs of the test apparatus are the commit hook, the
GitHub CI of every push (builds, the static tier, and the recorded suites replayed from tests/recorded/), and this
one, which has what GitHub lacks: the reference machines, the tape corpus and an MSX-DOS disk.

What it does, in order:
  1. builds the ROMs, installs the machines and builds the test disks;
  2. when openMSX is another build than at the last green time, or that is over 30 days ago: the suites of
     .github/workflows/ci.yml's recorded-a / recorded-b steps with ZEROBAS_RECORDED=verify: each reference machine is
     booted for real and its answer compared with the recorded one (probes/lib/recorded.py). A DIFFERS is red; a
     NOT RECORDED is listed. The answers are constants of the reference ROMs, so more often tells nothing;
  3. the suites of tests/local-suites.txt (those that cannot run on GitHub), live;
  3b. the static checks GitHub's `static` job leaves out (its --exclude and SPEC_LIVE_SKIP), and no others;
     2 and 3 share one pool of --jobs (default 4) make runs, each with a log of its own;
  4. the knives (kwknife --all, --allfn), the tape corpus ($TAPECORPUS_DIR) and the tier sheet, when the built
     ROMs differ from the last knifed ones (the key and stamp tools/gate_wt.py keeps);
  5. the slow sweeps kwtime / kwram, when their pins are older than a day;
  6. scratch/local/<date>/summary.txt, printed. Exit 0 when all is green and nothing DIFFERS.

A linked git worktree gets an openMSX home of its own under scratch/local/<date>/ (seeded as tools/gate_wt.py
seeds a gate's), so it never rewrites the machines the main checkout's runs boot; the main checkout uses the
normal share. Every file this tool writes lies under scratch/ or the probe temp root.

    python3 tools/local_run.py --check       # the suite lists: every name has a Makefile target, none in both, and
                                           # every *-acceptance / *-check target is in one run or tests/manual-suites.txt
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp       # noqa: E402

CI_YML = os.path.join(ROOT, ".github", "workflows", "ci.yml")
LOCAL_LIST = os.path.join(ROOT, "tests", "local-suites.txt")
CI_JOBS = ("recorded-a", "recorded-b")
SLOW_DAYS = 1.0
SLOW_SWEEPS = ("kwtime", "kwram")          # make targets, run when their pins are older than SLOW_DAYS
SLOW_PIN_KEEP = "scratch/gate_pins"       # the kept copy of the kwtime / kwram pins; tools/tier_table.py reads it too
MANUAL_LIST = os.path.join(ROOT, "tests", "manual-suites.txt")
RUN_GATES = os.path.join(ROOT, "tools", "run_gates.py")
SUITE_TIMEOUT = 3600
VERIFY_STAMP = "scratch/gate_pins/verify.json"   # the last green verify: the openMSX build and the time
VERIFY_DAYS = 30.0


# --- the suite lists -------------------------------------------------------------------------------------------

def ci_suites(text: str | None = None) -> list[str]:
    """The make targets of the `ZEROBAS_RECORDED=replay make ...` steps of the recorded jobs, in file order."""
    if text is None:
        with open(CI_YML, encoding="utf-8") as fh:
            text = fh.read()
    out: list[str] = []
    job = None
    for block in re.split(r"(?m)^(?=  [A-Za-z0-9_-]+:\s*$)", text):
        m = re.match(r"  ([A-Za-z0-9_-]+):", block)
        job = m.group(1) if m else None
        if job not in CI_JOBS:
            continue
        for line in block.replace("\\\n", " ").splitlines():
            if "ZEROBAS_RECORDED=replay make" not in line:
                continue
            words = line.split("make", 1)[1].split()
            out += [w for w in words if not w.startswith("-") and "=" not in w]
    return out


def local_suites(text: str | None = None) -> list[tuple[str, list[str], str]]:
    """tests/local-suites.txt -> (name, make words, reason): `name [VAR=value ...]  # reason` per line."""
    if text is None:
        with open(LOCAL_LIST, encoding="utf-8") as fh:
            text = fh.read()
    out = []
    for raw in text.splitlines():
        body, _, why = raw.partition("#")
        words = body.split()
        if words:
            out.append((words[0], words, why.strip()))
    return out


def after_a_push(suites) -> list:
    """The suites of a run after a push: without those whose reason starts with `hand-over:`."""
    return [x for x in suites if not x[2].startswith("hand-over:")]


def makefile_targets(text: str | None = None) -> set[str]:
    if text is None:
        with open(os.path.join(ROOT, "Makefile"), encoding="utf-8") as fh:
            text = fh.read()
    names: set[str] = set()
    for m in re.finditer(r"(?m)^([A-Za-z0-9_./ -]+?)\s*:(?![=:])", text):
        names.update(m.group(1).split())
    return names


def list_problems(ci=None, local=None, targets=None) -> list[str]:
    """What is wrong with the two suite lists; empty when they are sound."""
    ci = ci_suites() if ci is None else ci
    local = [n for n, _w, _r in (local_suites() if local is None else local)]
    targets = makefile_targets() if targets is None else targets
    bad = []
    if not ci:
        bad.append("no suite parsed from the recorded jobs of ci.yml")
    if not local:
        bad.append("tests/local-suites.txt names no suite")
    for label, names in (("ci.yml", ci), ("tests/local-suites.txt", local)):
        for n in sorted(set(names)):
            if n not in targets:
                bad.append(f"{label}: {n} has no Makefile target")
        for n in sorted({x for x in names if names.count(x) > 1}):
            bad.append(f"{label}: {n} is listed twice")
    for n in sorted(set(ci) & set(local)):
        bad.append(f"{n} is in ci.yml and in tests/local-suites.txt")
    return bad


def manual_suites(text: str | None = None) -> dict[str, str]:
    """tests/manual-suites.txt -> {name: reason}: `name  # reason` per line."""
    if text is None:
        with open(MANUAL_LIST, encoding="utf-8") as fh:
            text = fh.read()
    out = {}
    for raw in text.splitlines():
        body, _, why = raw.partition("#")
        words = body.split()
        if words:
            out[words[0]] = why.strip()
    return out


def static_units(src: str | None = None) -> set[str]:
    """The units of the static tier: the STATIC blob and the POSTCHECKS list of tools/run_gates.py, read as text."""
    if src is None:
        with open(RUN_GATES, encoding="utf-8") as fh:
            src = fh.read()
    out: set[str] = set()
    m = re.search(r'(?m)^STATIC\s*=\s*"""(.*?)"""', src, re.S)
    if m:
        out |= set(m.group(1).split())
    m = re.search(r'(?m)^POSTCHECKS\s*=\s*\[(.*?)\]', src, re.S)
    if m:
        out |= {a or b for a, b in re.findall(r'"([^"]+)"|\'([^\']+)\'', m.group(1))}
    return out


def static_left_out(text: str | None = None) -> tuple[list[str], list[str]]:
    """What GitHub's static job leaves out: (the units of run_gates.py --exclude, the rule files of SPEC_LIVE_SKIP)."""
    if text is None:
        with open(CI_YML, encoding="utf-8") as fh:
            text = fh.read()
    units = re.search(r"--exclude\s+([\w,-]+)", text)
    rules = re.search(r"SPEC_LIVE_SKIP=([\w.,-]+)", text)
    return (units.group(1).split(",") if units else [], rules.group(1).split(",") if rules else [])


POLICED = ("-acceptance", "-check")


def policed_targets(mk: str | None = None) -> set[str]:
    """The Makefile targets that have a recipe and end in -acceptance or -check."""
    if mk is None:
        with open(os.path.join(ROOT, "Makefile"), encoding="utf-8") as fh:
            mk = fh.read()
    out, target = set(), None
    for line in mk.splitlines():
        m = re.match(r"^([A-Za-z0-9_./-]+):", line)
        if m and not line.startswith("\t"):
            target = m.group(1)
        elif line.startswith("\t") and target and target.endswith(POLICED):
            out.add(target)
    return out


def membership_problems(ci=None, local=None, manual=None, static=None, policed=None) -> list[str]:
    """What is wrong with the membership rule: every *-acceptance and *-check target of the Makefile is in ci.yml,
    in tests/local-suites.txt, in the static tier or in tests/manual-suites.txt, and the manual list says why."""
    ci = ci_suites() if ci is None else ci
    local = [n for n, _w, _r in (local_suites() if local is None else local)]
    manual = manual_suites() if manual is None else manual
    static = static_units() if static is None else static
    policed = policed_targets() if policed is None else policed
    if len(static) < 40 or len(policed) < 100 or len(ci) < 50:
        return [f"the parse broke: {len(static)} static unit(s), {len(policed)} policed target(s), {len(ci)} CI suite(s)"]
    bad = []
    runs = set(ci) | set(local) | set(static)
    for t in sorted(policed - runs - set(manual)):
        bad.append(f"{t} is in no run: add it to ci.yml, tests/local-suites.txt or tests/manual-suites.txt (with a reason)")
    for t, why in sorted(manual.items()):
        if not why:
            bad.append(f"tests/manual-suites.txt: {t} has no reason")
        if t in runs:
            bad.append(f"tests/manual-suites.txt: {t} is run now; delete the line")
        if t not in policed and t not in runs:
            bad.append(f"tests/manual-suites.txt: {t} is no -acceptance / -check target with a recipe; delete the line")
    return bad


def all_units(run_gates_src: str | None = None) -> set[str]:
    """Every make target some run executes: the static tier, the CI suites, the local suites and the slow sweeps."""
    return (static_units(run_gates_src) | set(ci_suites()) | {n for n, _w, _r in local_suites()}
            | set(SLOW_SWEEPS))


# --- the private openMSX home of a linked worktree -------------------------------------------------------------

def main_checkout() -> str:
    common = subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip()
    return os.path.dirname(os.path.realpath(os.path.join(ROOT, common)))


def is_linked_worktree() -> bool:
    return os.path.realpath(ROOT) != main_checkout()


def private_share(day_dir: str) -> dict:
    """The environment of a linked worktree: an openMSX home under day_dir seeded as gate_wt seeds a gate's, its
    machine configs naming this worktree's build in place of the main checkout's. {} in the main checkout."""
    if not is_linked_worktree():
        return {}
    import gate_wt
    home = os.path.join(day_dir, "omsx-home")
    if os.path.islink(home):
        sys.exit(f"local run: {home} is a symlink; refusing to write through it")
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(os.path.join(home, "persistent"))
    gate_wt.ROOT, gate_wt.WT = main_checkout(), ROOT      # seed_share rewrites ROOT + "/" to WT + "/"
    gate_wt.seed_share(os.path.join(home, "share"))
    return {"OPENMSX_HOME": home, "OPENMSX_USER_DATA": os.path.join(home, "share")}


# --- running things ---------------------------------------------------------------------------------------------

def run_logged(argv, env, log, timeout=None) -> tuple[int, float]:
    """One command, output into `log`; (rc, seconds). A command past `timeout` is killed with its children (rc 124)."""
    t0 = time.time()
    with open(log, "w") as fh:
        proc = subprocess.Popen(omsx_preflight.guarded(argv), cwd=ROOT, env=env, stdout=fh,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            fh.write(f"\nlocal run: killed after {timeout} s\n")
            rc = 124
    return rc, time.time() - t0


def git_dirty() -> dict[str, str]:
    """tracked files that differ from HEAD -> a hash of what they hold now"""
    names = subprocess.run(["git", "-C", ROOT, "diff", "--name-only"], capture_output=True, text=True).stdout.split()
    out = {}
    for n in names:
        try:
            with open(os.path.join(ROOT, n), "rb") as fh:
                out[n] = hashlib.sha256(fh.read()).hexdigest()
        except OSError:
            out[n] = "missing"
    return out


def read_pin_age(name: str, now: float | None = None):
    """days since the slow pin `name` (kwtime / kwram) was last kept, None when there is none"""
    try:
        return ((now or time.time()) - os.path.getmtime(
            os.path.join(ROOT, SLOW_PIN_KEEP, name + ".json"))) / 86400
    except OSError:
        return None


def openmsx_build() -> str:
    """The openMSX program's hash: another build can read a machine differently."""
    with open(os.path.realpath(omsx_preflight.find_omsx()), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def verify_due(last: dict, build: str, now: float) -> str:
    """Why the recorded answers are compared with the real machines now, or ''."""
    if not last:
        return "no green comparison on record"
    if last.get("openmsx") != build:
        return "openMSX is another build"
    age = (now - last.get("time", 0)) / 86400
    return f"the last green one is {age:.0f} days old" if age >= VERIFY_DAYS else ""


def verify_state() -> dict:
    try:
        with open(os.path.join(ROOT, VERIFY_STAMP)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def knife_state() -> tuple[str, dict]:
    """(current knife key or '' when nothing is built, the last passing run's stamp)"""
    import gate_wt
    try:
        key = gate_wt.knife_key(ROOT)
    except SystemExit:
        key = ""
    try:
        with open(gate_wt.KNIFE_STAMP) as fh:
            last = json.load(fh)
    except (OSError, ValueError):
        last = {}
    return key, last


# --- the plan ---------------------------------------------------------------------------------------------------

def plan(a) -> dict:
    ci, local = ci_suites(), local_suites()
    only = [x for x in a.only.split(",") if x]
    known = set(ci) | {n for n, _w, _r in local}
    unknown = [x for x in only if x not in known]
    if unknown:
        sys.exit(f"local run: --only names no suite of ci.yml or tests/local-suites.txt: {' '.join(unknown)}")
    pick = (lambda n: n in only) if only else (lambda n: True)
    if a.suites and not only:
        local = after_a_push(local)
    why = ("named" if only else "asked for" if a.verify else
           "" if a.suites else verify_due(verify_state(), openmsx_build(), time.time()))
    p = {"ci": [n for n in ci if pick(n)] if why and not a.suites else [], "verify_why": why,
         "local": [(n, w, r) for n, w, r in local if pick(n)],
         "knives": not a.no_knives and not a.suites, "sweeps": not a.no_sweeps and not a.suites,
         "static": not a.no_static and not a.suites}
    p["knife_key"], p["knife_last"] = knife_state() if p["knives"] else ("", {})
    p["pins"] = {n: read_pin_age(n) for n in SLOW_SWEEPS} if p["sweeps"] else {}
    return p


def knives_decision(p) -> tuple[bool, str]:
    """-> (run them, the line to say)"""
    if not p["knives"]:
        return False, "knives: SKIPPED (--no-knives)"
    last = p["knife_last"]
    if p["knife_key"] and last.get("key") == p["knife_key"]:
        return False, f"knives: ROM unchanged since {last.get('written', '?')} ({last.get('sha', '?')})"
    if not p["knife_key"]:
        return True, "knives: RUN (no built ROM yet to compare; built first)"
    return True, "knives: RUN (the built ROMs differ from the last knifed ones)"


def sweeps_due(p) -> list[str]:
    return [n for n, age in p["pins"].items() if age is None or age >= SLOW_DAYS]


def describe(p, a) -> list[str]:
    nci, nloc = len(p["ci"]), len(p["local"])
    out = [f"local run, the plan ({'linked worktree: private openMSX home' if is_linked_worktree() else 'main checkout: normal share'})",
           "  1. build: make -s machines basic-reloc test-dsk",
           f"  2. {nci} CI suite(s) verified against tests/recorded (ZEROBAS_RECORDED=verify), {a.jobs} at a time"
           + (f": {p['verify_why']}" if nci else " (compared under 30 days ago, with this openMSX)" if not a.suites else ""),
           f"  3. {nloc} local suite(s) live (tests/local-suites.txt), in the same pool"]
    if nci <= 8:
        out.append(f"     CI: {' '.join(p['ci']) or '-'}")
    if nloc <= 8:
        out.append(f"     local: {' '.join(n for n, _w, _r in p['local']) or '-'}")
    units, rules = static_left_out()
    out.append(f"  3b. the static checks GitHub leaves out: {' '.join(units + rules)}"
               if p["static"] else "  3b. static checks: SKIPPED")
    run_k, why = knives_decision(p)
    out.append(f"  4. {why}")
    if run_k:
        corpus = os.environ.get("TAPECORPUS_DIR")
        out.append("     kwknife --all, kwknife --allfn, "
                   + ("tape corpus (TAPECORPUS_DIR set)" if corpus else "tape corpus SKIPPED (TAPECORPUS_DIR unset)")
                   + ", make tiers-md")
    if not p["sweeps"]:
        out.append("  5. slow sweeps: SKIPPED (--no-sweeps)")
    else:
        due = sweeps_due(p)
        ages = ", ".join(f"{n} {'no pin' if v is None else f'{v:.1f} d'}" for n, v in p["pins"].items())
        out.append(f"  5. slow sweeps: {'RUN ' + ' '.join(due) if due else 'SKIPPED, pins are under a day old'} ({ages})")
    out.append(f"  6. scratch/local/{datetime.date.today()}/summary.txt")
    runs = nci + nloc + (3 if run_k else 0) + len(sweeps_due(p) if p["sweeps"] else [])
    out.append(f"  estimated: {runs} run(s): {nci} verify + {nloc} local suites"
               + (", knives/corpus/tier sheet" if run_k else "")
               + (f", {len(sweeps_due(p))} slow sweep(s)" if p["sweeps"] and sweeps_due(p) else ""))
    return out


# --- the run ----------------------------------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="", help="comma-separated suites (ci.yml or tests/local-suites.txt names)")
    ap.add_argument("--no-knives", action="store_true")
    ap.add_argument("--no-sweeps", action="store_true")
    ap.add_argument("--no-static", action="store_true", help="leave out the static checks")
    ap.add_argument("--suites", action="store_true", help="only the suites of tests/local-suites.txt that a push needs")
    ap.add_argument("--verify", action="store_true", help="compare every recorded answer with the real machine, due or not")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and stop")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=SUITE_TIMEOUT, help="seconds a single suite may take")
    ap.add_argument("--check", action="store_true", help="check the suite lists and stop")
    a = ap.parse_args()
    if a.check:
        bad = list_problems() + membership_problems()
        print("\n".join(bad) if bad else f"suite lists OK: {len(ci_suites())} CI, {len(local_suites())} local, "
              f"{len(manual_suites())} manual; every -acceptance / -check target is in a run")
        return 1 if bad else 0
    bad = list_problems()
    if bad:
        sys.exit("local run: the suite lists are wrong:\n  " + "\n  ".join(bad))
    p = plan(a)
    if a.dry_run:
        print("\n".join(describe(p, a)))
        return 0

    t_start = time.time()
    day = datetime.date.today().isoformat()
    day_dir = os.path.join(ROOT, "scratch", "local", day)
    if os.path.islink(day_dir) or os.path.islink(os.path.dirname(day_dir)):
        sys.exit(f"local run: {day_dir} is behind a symlink; refusing to write there")
    for sub in ("logs", "reports"):
        shutil.rmtree(os.path.join(day_dir, sub), ignore_errors=True)
        os.makedirs(os.path.join(day_dir, sub))
    env = dict(os.environ, PYTHONUNBUFFERED="1",
               ZEROBAS_TMP=os.path.join(probe_tmp.ROOT, "local"),
               # as the battery runs: a reference reading may come from the store, zerobas is always measured
               ZEROBAS_REFCACHE=os.environ.get("ZEROBAS_REFCACHE") or "refs")
    os.makedirs(env["ZEROBAS_TMP"], exist_ok=True)
    env.update(private_share(day_dir))
    log_dir, rep_dir = os.path.join(day_dir, "logs"), os.path.join(day_dir, "reports")
    lines: list[str] = []
    red: list[str] = []

    def say(s=""):
        print(s, flush=True)

    head = (f"LOCAL RUN {day} {time.strftime('%H:%M')}  tree "
            f"{subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()}"
            f"  {'private share (linked worktree)' if env.get('OPENMSX_USER_DATA') else 'normal share'}")
    say(head)
    for ln in describe(p, a):
        say(ln)

    # 1. build
    rc, secs = run_logged(["make", "-s", "machines", "basic-reloc", "test-dsk"], env,
                          os.path.join(log_dir, "_build.log"))
    build = f"build: rc={rc} ({secs:.0f} s)"
    say(build)
    if rc:
        red.append("build")
        return finish(day_dir, head, build, [], [], {}, ["build FAILED: nothing else was run"], red, t_start, rep_dir, p)
    # The inputs every suite mounts (tracked images, disk/*.dsk, $TAPECORPUS_DIR, $ZB_WATCH_DIRS): hashed now, after
    # the build made disk/*.dsk, and again at the end. A run must not change them (docs/roadmap.md, inputs are
    # read-only; tools/check_inputs_unchanged.py).
    import check_inputs_unchanged as ciu
    inputs_before = ciu._snapshot_now()

    # 2 + 3. the suites, one pool
    jobs = ([(n, ["make", "-s", *w], "local") for n, w, _r in p["local"]]
            + [(n, ["make", "-s", n], "ci") for n in p["ci"]])
    results: dict[str, tuple[int, float, str]] = {}

    def one(job):
        name, argv, kind = job
        e = dict(env)
        if os.environ.get("ZEROBAS_KWCOVER"):
            e["ZEROBAS_KWCOVER_TAG"] = name       # `make kwcover`: the capture names the suite that typed a line
        if kind == "ci":
            e["ZEROBAS_RECORDED"] = "verify"
            e["ZEROBAS_RECORDED_REPORT"] = os.path.join(rep_dir, name + ".txt")
        rc_, s_ = run_logged(argv, e, os.path.join(log_dir, name + ".log"), a.timeout)
        results[name] = (rc_, s_, kind)
        say(f"  {name:32s} rc={rc_} {s_:6.0f} s" + ("" if rc_ == 0 else f"   (log {os.path.relpath(os.path.join(log_dir, name + '.log'), ROOT)})"))

    say(f"suites: {len(jobs)} ({len(p['ci'])} verify, {len(p['local'])} local), {a.jobs} at a time")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        list(pool.map(one, jobs))
    for n, (rc_, _s, kind) in sorted(results.items()):
        if rc_:
            red.append(f"{n} rc={rc_}")

    # the verify report, grouped by suite
    report: dict[str, list[str]] = {}
    for n in p["ci"]:
        path = os.path.join(rep_dir, n + ".txt")
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                report[n] = [ln.rstrip("\n") for ln in fh if ln.strip()]
    differs = sum(1 for v in report.values() for ln in v if ln.startswith("DIFFERS"))
    if differs:
        red.append(f"{differs} DIFFERS")

    extra: list[str] = []
    if len(p["ci"]) == len(ci_suites()) and not differs and not any(k == "ci" and r_ for r_, _s, k in results.values()):
        os.makedirs(os.path.dirname(os.path.join(ROOT, VERIFY_STAMP)), exist_ok=True)
        with open(os.path.join(ROOT, VERIFY_STAMP), "w") as fh:
            json.dump({"openmsx": openmsx_build(), "time": time.time()}, fh)
    # 3b. the static checks GitHub leaves out: they need a reference ROM or a pin of this Mac, or read differently on
    # its older openMSX. The rest of the tier runs there on every push. tiers-md-check reads the knives' pins: after them.
    units, rules = static_left_out() if p["static"] else ([], [])
    for u in [u for u in units if u != "tiers-md-check"] + (["spec-live"] if rules else []):
        argv = ["python3", "-u", "tools/spec_live.py", *[f"probes/bios/spec/{x}" for x in rules]] if u == "spec-live" else ["make", "-s", u]
        rc_, s_ = run_logged(argv, env, os.path.join(log_dir, u + ".log"), None)
        extra.append(f"{u}: rc={rc_} ({s_:.0f} s, log logs/{u}.log)")
        say(extra[-1])
        if rc_:
            red.append(u)
    if not p["static"]:
        extra.append("static checks: SKIPPED")
    # 4. knives, tape corpus, tier sheet
    run_k, why = knives_decision(p)
    extra.append(why)
    if run_k:
        import gate_wt
        key = p["knife_key"] or gate_wt.knife_key(ROOT)
        before = git_dirty()
        fails = []
        steps = [(["python3", "-u", "probes/basic/kwknife.py", "--all"], "knives"),
                 (["python3", "-u", "probes/basic/kwknife.py", "--allfn"], "fn knives")]
        if os.environ.get("TAPECORPUS_DIR"):
            steps.append((["python3", "-u", "probes/tape/tapecorpus_run.py"], "tape corpus"))
        else:
            extra.append("tape corpus: SKIPPED (TAPECORPUS_DIR is not set; point it at the tape corpus to run it)")
        steps.append((["make", "-s", "tiers-md"], "tier sheet"))
        for argv, what in steps:
            rc_, s_ = run_logged(argv, env, os.path.join(log_dir, what.replace(" ", "_") + ".log"), None)
            extra.append(f"{what}: rc={rc_} ({s_:.0f} s)")
            say(extra[-1])
            if rc_:
                fails.append(what)
        after = git_dirty()
        moved = [f for f, h in after.items() if before.get(f) != h]
        for f in [m for m in moved if m.endswith(".json") and m not in before]:
            old = subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{f}"], capture_output=True, text=True).stdout
            with open(os.path.join(ROOT, f)) as fh:
                if gate_wt.stamp_only(old, fh.read()):
                    subprocess.run(["git", "-C", ROOT, "checkout", "-q", "--", f])
                    moved.remove(f)
        if moved:
            extra.append("tracked files moved by the knives / tier sheet (commit them if wanted): " + " ".join(sorted(moved)))
        if fails:
            red.extend(fails)
        else:
            os.makedirs(os.path.dirname(gate_wt.KNIFE_STAMP), exist_ok=True)
            sha = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip()
            with open(gate_wt.KNIFE_STAMP, "w") as fh:
                json.dump({"key": key, "sha": sha, "written": time.strftime("%Y-%m-%d %H:%M")}, fh)

    # 5. slow sweeps
    if not p["sweeps"]:
        extra.append("slow sweeps: SKIPPED (--no-sweeps)")
    else:
        before_sweeps = git_dirty()
        for name in SLOW_SWEEPS:
            age = p["pins"].get(name)
            if age is not None and age < SLOW_DAYS:
                extra.append(f"{name}: SKIPPED, its pin is {age * 24:.0f} h old (under a day)")
                continue
            rc_, s_ = run_logged(["make", "-s", name], env, os.path.join(log_dir, name + ".log"), None)
            extra.append(f"{name}: rc={rc_} ({s_:.0f} s)")
            say(extra[-1])
            if rc_:
                red.append(name)
            else:
                pin = os.path.join(ROOT, "build", name + ".json")
                if os.path.isfile(pin):
                    keep = os.path.join(ROOT, SLOW_PIN_KEEP)
                    os.makedirs(keep, exist_ok=True)
                    shutil.copyfile(pin, os.path.join(keep, name + ".json"))
        # kwtime's ratchet (tests/kwtime-ok.txt) gains the rows that read OK for the first time
        moved = sorted(f for f, h in git_dirty().items() if before_sweeps.get(f) != h)
        if moved:
            extra.append("tracked files moved by the slow sweeps (commit them if wanted): " + " ".join(moved))
    changed = ciu.compare(inputs_before, ciu._snapshot_now())
    extra.append(f"inputs: {len(inputs_before)} watched file(s) byte-identical after the run" if not changed else
                 f"inputs CHANGED by the run ({len(changed)}): " + "; ".join(changed[:10]))
    if changed:
        red.append("inputs")
    return finish(day_dir, head, build, [(n,) + results[n][:2] for n in p["ci"] if n in results],
                  [(n,) + results[n][:2] for n, _w, _r in p["local"] if n in results], report, extra, red, t_start,
                  rep_dir, p)


def finish(day_dir, head, build, ci_rows, local_rows, report, extra, red, t_start, rep_dir, p) -> int:
    out = [head, build, ""]
    out.append(f"CI suites verified against tests/recorded ({len(ci_rows)}):")
    out += [f"  {n:32s} rc={rc} {s:6.0f} s" for n, rc, s in ci_rows] or ["  (none)"]
    out.append("")
    out.append(f"local suites, live ({len(local_rows)}):")
    out += [f"  {n:32s} rc={rc} {s:6.0f} s" for n, rc, s in local_rows] or ["  (none)"]
    out.append("")
    out.append("verify report (reference answers against tests/recorded):")
    if report:
        for n in sorted(report):
            out.append(f"  {n}:")
            out += [f"    {ln}" for ln in report[n]]
    else:
        out.append("  every recorded answer agreed" if ci_rows else "  (no CI suite ran)")
    out.append("")
    out += extra
    out.append("")
    out.append(f"wall {time.time() - t_start:.0f} s")
    out.append("LOCAL RUN GREEN" if not red else "LOCAL RUN RED: " + ", ".join(red))
    text = "\n".join(out) + "\n"
    os.makedirs(day_dir, exist_ok=True)
    with open(os.path.join(day_dir, "summary.txt"), "w") as fh:
        fh.write(text)
    print("\n" + text + f"(summary: {os.path.relpath(os.path.join(day_dir, 'summary.txt'), ROOT)})", flush=True)
    return 1 if red else 0


if __name__ == "__main__":
    raise SystemExit(main())
