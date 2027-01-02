#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/suites.py and tools/local_run.py: the table of the suites is read as it is meant, and every check of the Makefile is in a run."""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import local_run as M  # noqa: E402
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
import suites  # noqa: E402

fails = []


def check(ok, msg):
    print(f"{'PASS' if ok else 'FAIL'}  {msg}")
    if not ok:
        fails.append(msg)


S, bad = suites.parse("# c\na-acceptance  a disk  # why\n    probes/a.py --x\n\nb-check  local dos  # so\n    X=1 probes/b.py\n    make c\n")
check(not bad and [(s.name, s.run, s.needs, s.what) for s in S] == [("a-acceptance", "a", ["disk"], "why"), ("b-check", "local", ["dos"], "so")],
      "a suite has a name, a run, its needs and what it checks")
check(S[0].shell() == ["python3 -u probes/a.py --x"] and S[0].rule() == "a-acceptance: machines $(DISK_TEST_DSK)", "a script alone is run with python3")
check(S[1].shell() == [f"ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) {c}" for c in ("X=1 python3 -u probes/b.py", "make c")],
      "variables stay in front, and `dos` names the disk")
with tempfile.TemporaryDirectory() as d:
    two, _ = suites.parse("x  a  # w\n    echo one; false\n    echo two\n")
    with open(os.path.join(d, "Makefile"), "w") as f:
        f.write("machines:\n" + suites.make_rules(two))
    r = subprocess.run(["make", "-C", d, "x"], capture_output=True, text=True)
    check(r.returncode != 0 and "one" in r.stdout.split("\n") and "two" in r.stdout.split("\n"), "the commands after a failed one still run, and the suite fails")
_, real = suites.check()
check(not real, "tests/suites.txt is sound" + (": " + "; ".join(real) if real else ""))
with open(M.CI_YML, encoding="utf-8") as f:
    parts = re.search(r"part: \[(.*?)\]", f.read())
check(parts and tuple(parts[1].split(", ")) == suites.GITHUB, "GitHub runs every part")

# a check in no run is reported
KNOWN = [f"c{i}-acceptance" for i in range(60)]
ST = {f"s{i}-check" for i in range(100)}
POL = set(KNOWN) | ST
check(M.membership_problems(KNOWN, ST, POL) == [], "suites and static checks are in a run")
check(any("is in no run" in x for x in M.membership_problems(KNOWN, ST, POL | {"x-check"})), "NEGATIVE: a check in no run is reported")
check(any("parse broke" in x for x in M.membership_problems(KNOWN, set(), POL)), "NEGATIVE: an empty parse refuses instead of reporting")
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
check(M.policed_targets("a-acceptance:\n\tx\nb-acceptance: c\nd-check:\n\ty\n.PHONY: e-check\n") == {"a-acceptance", "d-check"},
      "policed_targets takes the targets that have a recipe")
check(0 < len(M.local_suites(after_push=True)) < len(M.local_suites()), "after a push the suites for a hand-over are left out")
realm = M.membership_problems()
check(not realm, "every check of the Makefile is in a run" + (": " + "; ".join(realm) if realm else ""))
print()
print(f"{len(fails)} CHECK(S) FAILED" if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
