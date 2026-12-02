#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/docs_tier.py (D-GATEKNIFESKIP (2)): the DOCS gate tier runs only the units that read prose, so its
allowlist is the whole safety argument. A path let through that a skipped unit reads is an under-gated commit:
  - a docs-only range (docs page, item files, TODO.md, a scratchpad write-up) is ACCEPTED;
  - ONE .py / .asm / .inc / probe / *_rules.py / Makefile / scratchpad .out among them REFUSES the range;
  - a spec page (spec-live reads it) and a page carrying a spec_rules GENERATED table are refused, the latter by its
    content wherever it lives (on either side of the change);
  - an empty range is refused, not waved through;
and the tier's unit list must stay classified: every unit run_gates runs was audited, and every DOCS unit exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import docs_tier as D  # noqa: E402

DOCS = ["docs/dev-workflow.md", "docs/concepts/disk.md", "todo/open/D-GATEKNIFESKIP.md", "todo/done/D-X.md",
        "TODO.md", "scratchpad/notes.md"]


def main():
    fails = []

    def check(ok, msg):
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")
        if not ok:
            fails.append(msg)

    plain = lambda p: "# prose\n"
    check(D.refusals(DOCS, plain) == [], "a docs / TODO / scratchpad-note range is ACCEPTED")
    for bad in ("tools/gate_wt.py", "basic/interp.asm", "sub/sysvars.inc", "probes/basic/basic_probe_width.py",
                "probes/bios/spec/xchput_rules.py", "Makefile", "tests/test_x.py", "scratchpad/kwknife.py",
                "scratchpad/XCH2_fix4.out", "disk/docs/tier2-STATE.md", "README.md", "docs/x.txt",
                "todo/open/sub/x.md", "scratchpad/sub/x.md"):
        r = D.refusals(DOCS + [bad], plain)
        check([p for p, _ in r] == [bad], f"one non-prose path refuses the range, and is named: {bad}")
    for page in ("docs/bios/CHPUT.md", "docs/keywords/RND.md", "docs/bdos/CONIN.md", "docs/disk/DSKIO.md"):
        check([p for p, _ in D.refusals([page], plain)] == [page], f"a spec page is refused: {page}")
    gen = lambda p: ("x\n" + D.GENERATED_MARK + " from probes/bios/spec/x_rules.py -->\n") if p == "docs/a.md" \
        else "prose\n"
    check([p for p, _ in D.refusals(["docs/a.md", "TODO.md"], gen)] == ["docs/a.md"],
          "a page OUTSIDE the spec trees carrying a spec_rules GENERATED table is refused by its content")
    check(D.refusals(["docs/a.md"], None) == [], "(no reader: the path rules alone)")
    check(D.refusals(["docs/tier-status.md", "docs/ram-map.md"], plain) == [],
          "the generated tier sheet and RAM map are ACCEPTED: their checks (tiers-md-check, ram-map-check) run")
    check({"tiers-md-check", "ram-map-check"} <= set(D.DOCS_UNITS), "... and those two checks ARE in the tier")
    r = D.refusals([], plain)
    check(len(r) == 1 and r[0][0] == "(no change)", "an EMPTY range is refused")

    import run_gates  # chdirs to the repo root; imported last
    units = set(run_gates.STATIC) | set(run_gates.MUTATORS) | set(run_gates.POSTCHECKS)
    new = sorted(units - D.AUDITED)
    check(not new, "every unit run_gates runs was classified by the prose audit"
          + (f" -- UNCLASSIFIED: {' '.join(new)} (measure what it reads, then add it to docs_tier.AUDITED and, "
             f"if it reads prose, to DOCS_UNITS)" if new else ""))
    check(set(D.DOCS_UNITS) <= units, "every DOCS unit is a real run_gates unit")
    check(all(os.path.isfile(os.path.join(os.path.dirname(HERE), p)) for p in D.PROSE_SELFTESTS),
          "every prose selftest script exists")
    print()
    print(f"{len(fails)} CHECK(S) FAILED" if fails else "ALL CHECKS PASSED")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
