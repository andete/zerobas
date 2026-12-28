#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/local_run.py: the two suite lists the local run reads are sound, and the three runs between them cover the
Makefile. Every suite of ci.yml's recorded jobs and every suite of tests/local-suites.txt is a Makefile target, none
is in both, the parsers read what they should, and every `*-acceptance` / `*-check` target is in ci.yml, in
tests/local-suites.txt, in the static tier (tools/run_gates.py) or in tests/manual-suites.txt with a reason."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import local_run as M  # noqa: E402

fails = []


def check(ok, msg):
    print(f"{'PASS' if ok else 'FAIL'}  {msg}")
    if not ok:
        fails.append(msg)


YML = """jobs:
  linux:
    steps:
      - run: ZEROBAS_RECORDED=replay make unrelated-target
  recorded-a:
    steps:
      - run: |
          ZEROBAS_RECORDED=replay make -j4 -k --output-sync=target \\
          one-acceptance two-acceptance \\
          three-acceptance CBIOS=../cbios
  recorded-b:
    steps:
      - run: |
          ZEROBAS_RECORDED=replay make -j4 -k four-acceptance CBIOS=../cbios
  windows:
    steps:
      - run: make five-acceptance
"""
check(M.ci_suites(YML) == ["one-acceptance", "two-acceptance", "three-acceptance", "four-acceptance"],
      "ci_suites reads only the recorded jobs, across continuation lines, without flags or VAR=value words")
check(M.local_suites("# c\na-acceptance  # why\nb-acceptance CHOICES=1,4 # x\n\n") ==
      [("a-acceptance", ["a-acceptance"], "why"), ("b-acceptance", ["b-acceptance", "CHOICES=1,4"], "x")],
      "local_suites reads name, make words and reason, skipping comments and blanks")
check(M.makefile_targets("a b: c\nd:\n\tx := 1\nE := 2\nf: g\n") >= {"a", "b", "d", "f"}
      and "E" not in M.makefile_targets("E := 2\n"), "makefile_targets reads rules, not assignments")
T = {"a", "b", "c"}
check(M.list_problems(["a", "b"], [("c", ["c"], "")], T) == [], "disjoint lists with targets are sound")
check(any("no Makefile target" in x for x in M.list_problems(["a", "zz"], [("c", ["c"], "")], T)),
      "NEGATIVE: a CI suite without a target is reported")
check(any("no Makefile target" in x for x in M.list_problems(["a"], [("zz", ["zz"], "")], T)),
      "NEGATIVE: a local suite without a target is reported")
check(any("in ci.yml and in" in x for x in M.list_problems(["a", "b"], [("b", ["b"], "")], T)),
      "NEGATIVE: a name in both lists is reported")
check(any("twice" in x for x in M.list_problems(["a", "a"], [("c", ["c"], "")], T)),
      "NEGATIVE: a name listed twice is reported")

# the membership rule: a target in no run is reported, a manual entry needs a reason and must not be run already
CI50 = [f"c{i}-acceptance" for i in range(60)]
ST = {f"s{i}-check" for i in range(100)}
POL = set(CI50) | ST | {"loc-acceptance", "hand-acceptance"}


def mp(**kw):
    a = dict(ci=CI50, local=[("loc-acceptance", [], "")], manual={"hand-acceptance": "by hand"}, static=ST, policed=POL)
    a.update(kw)
    return M.membership_problems(**a)


check(mp() == [], "targets in ci, local, static or the manual list are covered")
check(any("is in no run" in x for x in mp(policed=POL | {"x-acceptance"})),
      "NEGATIVE: an acceptance target in no run is reported")
check(any("is in no run" in x for x in mp(policed=POL | {"x-check"})),
      "NEGATIVE: a check target in no run is reported")
check(any("no reason" in x for x in mp(manual={"hand-acceptance": ""})),
      "NEGATIVE: a manual entry with no reason is reported")
check(any("is run now" in x for x in mp(manual={"loc-acceptance": "x"})),
      "NEGATIVE: a manual entry that a run executes is reported")
check(any("no -acceptance" in x for x in mp(manual={"gone-acceptance": "x"})),
      "NEGATIVE: a manual entry naming no target is reported")
check(any("parse broke" in x for x in mp(static=set())),
      "NEGATIVE: an empty parse refuses instead of reporting")
check(M.static_left_out("  SPEC_LIVE_SKIP=a_rules.py,b_rules.py \\\n  run_gates.py --jobs 4 \\\n  --exclude x-check,y-check\n")
      == (["x-check", "y-check"], ["a_rules.py", "b_rules.py"]), "static_left_out reads what GitHub's static job leaves out")
units, rules = M.static_left_out()
check(units and rules and set(units) <= M.static_units() and all(os.path.isfile(os.path.join(M.ROOT, "probes/bios/spec", r)) for r in rules),
      f"every check ci.yml leaves out exists: {units + rules}")
check([bool(M.verify_due(*x)) for x in (({}, "a", 0), ({"openmsx": "b", "time": 0}, "a", 0), ({"openmsx": "a", "time": 0}, "a", 86400 * 29),
                                         ({"openmsx": "a", "time": 0}, "a", 86400 * 31))] == [True, True, False, True],
      "the recorded answers are compared again for another openMSX and after 30 days, and not before")
check(M.static_units('STATIC = """a-check b-check"""\nPOSTCHECKS = ["c-check"]\n') == {"a-check", "b-check", "c-check"},
      "static_units reads the STATIC blob and the POSTCHECKS list")
check(M.manual_suites("# c\nx-acceptance  # why\n\ny-check\n") == {"x-acceptance": "why", "y-check": ""},
      "manual_suites reads name and reason")
check(M.policed_targets("a-acceptance:\n\tx\nb-acceptance: c\nd-check:\n\ty\n.PHONY: e-check\n") == {"a-acceptance", "d-check"},
      "policed_targets takes the targets that have a recipe")
check([x[0] for x in M.after_a_push([("a", ["a"], "why"), ("b", ["b"], "hand-over: why")])] == ["a"],
      "a hand-over suite is left out after a push")
check(0 < len(M.after_a_push(M.local_suites())) < len(M.local_suites()), "the real list has suites of both kinds")
real = M.list_problems()
check(not real, "the real lists are sound" + (": " + "; ".join(real) if real else ""))
realm = M.membership_problems()
check(not realm, "every -acceptance / -check target is in a run or the manual list"
      + (": " + "; ".join(realm) if realm else ""))
print()
print(f"{len(fails)} CHECK(S) FAILED" if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
