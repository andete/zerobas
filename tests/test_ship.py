#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/ship.py and tools/check_private_words.py: a suite that GitHub runs is refused here, and a private word in an added line is found."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import check_private_words as W  # noqa: E402
import local_run                   # noqa: E402
import ship                      # noqa: E402

fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {msg}")


def refusal(name):
    ship.subprocess = None      # nothing may be started
    try:
        ship.local([name])
    except SystemExit as e:
        return str(e)
    except AttributeError:
        return "started"


check("runs on GitHub" in refusal(local_run.ci_suites()[0]), "a suite of ci.yml is refused")
check("is not in" in refusal("no-such-acceptance"), "an unknown suite is refused")
check(refusal(local_run.local_suites()[0][0]) == "started", "a suite of tests/local-suites.txt is started")
DIFF = "+++ b/one.md\n+a secret line\n+++ b/two.md\n-a secret line\n+an open line\n"
check(W.hits(DIFF, re.compile("secret")) == ["one.md"], "a private word counts in an added line only, and names its file")
sys.exit(1 if fails else 0)
