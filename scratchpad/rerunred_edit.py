#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-GATERERUN (2026-12-04, Joost: "if the only reds were bookkeeping why in earths name run a full gate again?" and,
on gates-plan asking FULL 33 h after a full run of that very morning, "this is technically true, but in reality we
had a full gate that only failed on some docs stuff earlier today"): a FULL whose reds were re-run alone, green, on
unchanged code IS the day's full green -- but nothing recorded it, so pick_gates kept counting from the day before.
  tools/gate_wt.py --tier rerun-red --from SHA [--rev REV]: reads SHA's FULL log (scratchpad/gate_wt/<sha>.log),
  takes its reds (run_gates' `RED:` line, the excluded-five targets by name), REFUSES unless SHA..REV leaves the ROM
  trees and every fingerprinted source (probes/ tests/ tools/ Makefile ...) alone and every red is a battery unit,
  re-runs only those in the worktree at REV, and on green writes both records a green FULL writes: run_gates'
  gate_last_green.json (`run_gates.py --record-green`, with a `via`) and gate_wt's full_green.json.
Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


RG = "tools/run_gates.py"
rep(RG, '''def main():
    if "--self\x74est" in sys.argv:
        return selftest()
''', '''def record_green(via):
    """D-GATERERUN (2026-12-04): write LAST_GREEN for THIS tree -- only tools/gate_wt.py --tier rerun-red calls it,
    after it proved a FULL's reds were re-run green on unchanged code (ROM trees and fingerprinted sources)."""
    with open(LAST_GREEN, "w") as fh:
        json.dump({"images": hashes(), "sources": source_fingerprint(), "when": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "sha": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                         cwd=ROOT).stdout.strip(), "via": via}, fh)
    print(f"recorded: a full green ({via})")
    return 0


def main():
    if "--self\x74est" in sys.argv:
        return selftest()
    if "--record-green" in sys.argv:
        return record_green(sys.argv[sys.argv.index("--record-green") + 1])
''')

GW = "tools/gate_wt.py"
rep(GW, '''    ap.add_argument("--tier", choices=("plan", "full", "scoped", "static", "docs"), default="plan")
''', '''    ap.add_argument("--tier", choices=("plan", "full", "scoped", "static", "docs", "rerun-red"), default="plan")
    ap.add_argument("--from", dest="from_sha", default="",
                    help="rerun-red: the commit whose FULL went red only on what is re-run (D-GATERERUN)")
''')
rep(GW, '''def full_allowed(today: str, last_green_day: str, ram_map_changed: bool, handoff: bool) -> tuple[bool, str]:
''', '''# D-GATERERUN (2026-12-04): what may differ between a red FULL and the commit its reds are re-run on -- nothing a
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


def full_allowed(today: str, last_green_day: str, ram_map_changed: bool, handoff: bool) -> tuple[bool, str]:
''')
rep(GW, '''    print(f"{len(arms) - bad}/{len(arms)} selftest arms pass")
    return 1 if bad else 0
''', '''    LOG = "--- gate FULL: x\\nRED: todo-marker-check ramatlas-acceptance\\nGATEWT 3929802e RED: full battery (log x)\\n"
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
          ("D-GATERERUN NEGATIVE: a GREEN log", ("--- gate FULL: x\\nGATEWT 1 GREEN\\n", []), []))
    for label, args, want in rr:
        got = rerun_targets(*args, excluded5=X5)[0]
        bad += got != want
        print(f"  {'ok  ' if got == want else 'FAIL'}  {label}: {got}")
    arms = arms + rr
    print(f"{len(arms) - bad}/{len(arms)} selftest arms pass")
    return 1 if bad else 0
''')
rep(GW, '''    say(f"GATEWT {short}: worktree {WT}, tier {a.tier}")
''', '''    say(f"GATEWT {short}: worktree {WT}, tier {a.tier}")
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
''')
rep(GW, '''        elif a.tier == "docs":
            if sh(["python3", "tools/run_gates.py", "--docs"], env, "gate DOCS"):
                fails.append("gate")
''', '''        elif a.tier == "docs":
            if sh(["python3", "tools/run_gates.py", "--docs"], env, "gate DOCS"):
                fails.append("gate")
        elif a.tier == "rerun-red":
            for t in rerun:
                if sh(["make", "-s", *t.split()], env, t):
                    fails.append(t.split()[0])
            if not fails and sh(["python3", "tools/run_gates.py", "--record-green", f"rerun-red of {a.from_sha}"],
                                env, "record the full green"):
                fails.append("record")
''')
rep(GW, '''        if a.tier == "full":
            with open(FULL_STAMP, "w") as fh:''', '''        if a.tier in ("full", "rerun-red"):
            with open(FULL_STAMP, "w") as fh:''')
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
