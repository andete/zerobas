#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""battery-membership-check: every `*-acceptance` target is collected, or its
absence has a written reason.

`make gates` collected 22 of the Makefile's 68 `*-acceptance` targets, with
nothing recording or justifying the rest. Running the other 46 by hand found
three red:

  * `cursor-acceptance`  a real divergence (`X=TAB(5)` outside PRINT) and a
                         stale KNOWN_RED exemption whose 8 rows now all agree
  * `namspc-acceptance`  a positive control failing on the reference, so it
                         refuses and measures nothing
  * `time-acceptance`    `is_jiffy` off by one

Same shape as `check_selftests.py` and `check_probe_reach.py`. Probe-reach asks
whether some target runs the probe, which is weaker than whether the battery
does: all 46 passed probe-reach and none was collected.

Excluding a suite is legitimate, silently excluding it is not: an entry in
`tools/battery-exclusions.txt` needs a reason, so the list can grow but never
quietly (as `EXPECT_ARG` and `REGENERATED` already do).

Exit: 0 clean, 1 an acceptance target is neither collected nor excused,
2 the instrument could not measure (a degenerate parse).

    python3 tools/check_battery_membership.py [--selftest]
"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- sets tempfile.tempdir
# the selftest's fixture dir would otherwise escape /tmp/zerobas
EXCL = os.path.join(ROOT, "tools", "battery-exclusions.txt")
MIN_GATES = 40          # a battery smaller than this means the parse broke
MIN_TARGETS = 30        # ditto for the Makefile scan


def battery(src: str) -> set[str]:
    out: set[str] = set()
    for name in ("STATIC", "EMULATOR"):
        m = re.search(rf'^{name}\s*=\s*"""(.*?)"""', src, re.S | re.M)
        if m:
            out |= set(m.group(1).split())
    # POSTCHECKS is a third collected list. It is a python list literal, not a
    # triple-quoted blob, so the patterns above cannot see it. MUTATORS is not
    # added: every name in it is already in STATIC (a scheduling hint only).
    m = re.search(r'^POSTCHECKS\s*=\s*\[(.*?)\]', src, re.S | re.M)
    if m:
        out |= {a or b for a, b in
                re.findall(r'"([^"]+)"|\'([^\']+)\'', m.group(1))}
    return out


# `-check` targets are policed too: the battery's real membership lives in the
# STATIC/EMULATOR lists of `tools/run_gates.py`, a second list that nothing else
# cross-checks, and the static `-check` tier is the one that catches real reds.
SUFFIXES = ("-acceptance", "-check")


def acceptance_targets(mk: str) -> set[str]:
    """Targets in the policed suffixes that actually have a recipe."""
    out, target = set(), None
    for line in mk.splitlines():
        m = re.match(r"^([A-Za-z0-9_./-]+):", line)
        if m and not line.startswith("\t"):
            target = m.group(1)
        elif line.startswith("\t") and target and target.endswith(SUFFIXES):
            out.add(target)
    return out


def exclusions(path: str) -> dict[str, str]:
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, _, reason = line.partition("\t")
        out[name.strip()] = reason.strip()
    return out


# An exclusion that claims a suite is green carries the date it was measured.
# Entries without this phrase (the `citation-check` alias) are not suites and
# are not held to a rotation.
MEASURED = "MEASURED GREEN"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def rotation(exc: dict) -> int:
    """Check that the measured exclusions share one re-measure date.

    A manual rotation that skips one entry is invisible unless every entry is
    read side by side. This checks what is free: whether the entries agree on
    when they were last measured. Whether the recorded green is stale against
    the current ROM costs a real re-run of every suite, so it is not checked.
    """
    dated = {t: max(DATE.findall(r), default=None)
             for t, r in exc.items() if MEASURED in r}
    if not dated:
        return 0
    if any(d is None for d in dated.values()):
        missing = sorted(t for t, d in dated.items() if d is None)
        print(f"🔴 {len(missing)} exclusion(s) claim {MEASURED} with no date: "
              + " ".join(missing))
        return 1
    newest = max(dated.values())
    behind = sorted(t for t, d in dated.items() if d != newest)
    if not behind:
        print(f"   (all {len(dated)} measured exclusion(s) last re-measured "
              f"{newest} — the rotation covered every one)")
        return 0
    print(f"🔴 THE EXCLUSION ROTATION IS INCOMPLETE — {len(behind)} of "
          f"{len(dated)} were not re-measured with the others (newest is "
          f"{newest}):")
    for t in behind:
        print(f"     {t}  last measured {dated[t]}")
    print("     → an excluded target runs in NO battery, so its green is a "
          "snapshot. Re-run these together and date them together; a straggler "
          "is invisible beside four fresh dates.")
    return 1


def check(root=ROOT) -> int:
    src = open(os.path.join(root, "tools", "run_gates.py")).read()
    mk = open(os.path.join(root, "Makefile")).read()
    gates, targets = battery(src), acceptance_targets(mk)
    # Refuse on a degenerate parse: a regex that matches nothing would report an
    # empty battery and call every probe uncollected, a plausible table from a
    # misread input.
    if len(gates) < MIN_GATES or len(targets) < MIN_TARGETS:
        print(f"INSTRUMENT: parsed {len(gates)} gate name(s) and {len(targets)} "
              f"acceptance target(s); floors are {MIN_GATES}/{MIN_TARGETS}. The "
              f"scan broke — nothing was measured.")
        return 2
    exc = exclusions(os.path.join(root, "tools", "battery-exclusions.txt"))
    collected = sorted(t for t in targets if t in gates)
    unlisted = sorted(t for t in targets if t not in gates and t not in exc)
    noreason = sorted(t for t, r in exc.items() if t in targets and not r)
    stale = sorted(t for t in exc if t in gates)

    print(f"battery-membership: {len(targets)} acceptance target(s) — "
          f"{len(collected)} collected by `make gates`, "
          f"{len(targets) - len(collected)} excluded with a reason.")
    rc = 0
    if unlisted:
        print(f"🔴 {len(unlisted)} acceptance target(s) are neither COLLECTED nor "
              f"EXCUSED — a suite nobody runs fails silently, for any reason:")
        for t in unlisted:
            print(f"     {t}")
        print(f"     → add it to run_gates.py's battery, or to "
              f"tools/battery-exclusions.txt WITH ITS REASON.")
        rc = 1
    if noreason:
        print(f"🔴 {len(noreason)} exclusion(s) carry no reason: "
              + " ".join(noreason))
        rc = 1
    if stale:
        print(f"⚠️  {len(stale)} exclusion(s) name a target that IS collected now "
              f"— delete the line: " + " ".join(stale))
        rc = max(rc, 1)
    rc = max(rc, rotation(exc))
    unreviewed = sum(1 for t, r in exc.items()
                     if t in targets and r.startswith("UNREVIEWED"))
    if unreviewed:
        print(f"   ({unreviewed} of the exclusions are still UNREVIEWED — the "
              f"debt is visible and counted, which is the point.)")
    return rc


def selftest() -> int:
    """A planted gap must go RED, and the live tree must be GREEN."""
    import shutil
    import tempfile
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else '🔴 FAIL'}  {name}")
        ok = ok and bool(cond)

    arm("S1 the live tree is clean", check() == 0)
    tmp = tempfile.mkdtemp(prefix="battmem-")
    for rel in ("tools", ):
        os.makedirs(os.path.join(tmp, rel), exist_ok=True)
    shutil.copy(os.path.join(ROOT, "Makefile"), os.path.join(tmp, "Makefile"))
    shutil.copy(os.path.join(ROOT, "tools", "run_gates.py"),
                os.path.join(tmp, "tools", "run_gates.py"))
    src = open(EXCL).read().splitlines(keepends=True)
    # drop the first non-comment entry so that target is unexcused
    kept = [l for l in src if l.lstrip().startswith("#") or not l.strip()]
    body = [l for l in src if l not in kept]
    open(os.path.join(tmp, "tools", "battery-exclusions.txt"), "w").writelines(
        kept + body[1:])
    arm("S2 a target with no entry and no battery slot goes RED",
        check(tmp) == 1)
    open(os.path.join(tmp, "tools", "battery-exclusions.txt"), "w").writelines(
        kept + body)
    arm("S3 ...and putting it back goes green again (the control)",
        check(tmp) == 0)
    open(os.path.join(tmp, "tools", "run_gates.py"), "w").write(
        'STATIC = """basic-reloc"""\nEMULATOR = """deadcode"""\n')
    arm("S4 a degenerate battery parse REFUSES (rc 2), never reports a finding",
        check(tmp) == 2)
    # S5/S6: the rotation arm, planted both ways. A clean live tree does not
    # prove the arm looks at anything (it would pass if rotation() returned 0),
    # so one entry is dragged back to an older date and must be named.
    live = exclusions(EXCL)
    arm("S5 the live exclusions agree on one re-measure date", rotation(live) == 0)
    behind = dict(live)
    victim = next(t for t, r in behind.items() if MEASURED in r)
    behind[victim] = DATE.sub("2001-01-01", behind[victim])
    arm("S6 an entry left behind by the rotation goes RED",
        rotation(behind) == 1)
    shutil.rmtree(tmp, ignore_errors=True)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(check())
