#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/morning.py: the two suite lists the morning run reads are sound. Every suite of ci.yml's recorded jobs and
every suite of tests/morning-local.txt is a Makefile target, none is in both, and the parsers read what they should."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import morning as M  # noqa: E402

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
real = M.list_problems()
check(not real, "the real lists are sound" + (": " + "; ".join(real) if real else ""))
print()
print(f"{len(fails)} CHECK(S) FAILED" if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
