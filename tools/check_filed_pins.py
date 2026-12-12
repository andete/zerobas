#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Gate: every pin in `tools/filed-row-known.txt` must still be reachable by the sweep.

The file pins, per probe, the divergent rows an open TODO.md item owns. A
divergence in the file is measured-and-known; one not in it is
measured-and-unnoticed. That only holds while the file tracks reality.

`filed_row_sweep.py` builds its corpus from the probes cited by open items, so
when an item closes its probe leaves the corpus and its pin stays behind,
unvalidatable: the sweep can neither confirm it nor call it stale. Only
`--check-orphans` notices, and only when someone runs it.

This gate is that caller. It imports the sweep and calls
`filed_row_sweep.check_orphans()` rather than reimplementing it: "which probes
are in the corpus" and "which probes are pinned" are questions the sweep already
answers, and a second answer would be a second denominator free to drift from
the first. The import direction (tools/ -> probes/basic/) is deliberate.

Not covered: it never boots a machine, so it cannot tell a pin whose rows
stopped diverging from one whose rows still diverge (the sweep's own "no longer
diverging" arm, which costs a full serial run with the refcache off). It covers
only the failure that is free to detect: a pin the sweep can no longer reach.

<1 s, read-only, no emulator.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWEEP = os.path.join(ROOT, "probes", "basic", "filed_row_sweep.py")

# Imported for its side effect: `probe_tmp` sets `tempfile.tempdir` at import, so
# the selftest's bare `tempfile.TemporaryDirectory()` calls land under the
# `/tmp/zerobas` root (checked by `temp-root-check`) and are cleaned up at exit.
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                                                  # noqa: E402,F401

# `check_orphans()` finds pins with `([a-z0-9_]+_probe):`; `known_rows()` finds
# them with `": " in line`. Two scans over one file can disagree.
ORPHAN_SCAN = re.compile(r"([a-z0-9_]+_probe):")
# A pin the orphan scan cannot name can never be reported orphaned, so it must
# declare that something else validates it.
DECLARE = "NOT-IN-SWEEP"


def load_sweep():
    if not os.path.exists(SWEEP):
        print(f"🔴 REFUSING: {SWEEP} is missing. This gate delegates to it; "
              f"without it there is no corpus definition to check against, and "
              f"a green here would mean nothing.")
        raise SystemExit(2)
    spec = importlib.util.spec_from_file_location("filed_row_sweep", SWEEP)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_orphans(sweep) -> tuple[int, str]:
    """Run check_orphans() and return (rc, captured stdout)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = sweep.check_orphans()
    return rc, buf.getvalue()


def reconcile(sweep, pins) -> int:
    """Return 1 if a pin exists that the orphan scan cannot name and that does not declare itself.

    The scan that finds orphans and the scan that reads pins must see the same
    set. `basic_probe_nodisk` does not end in `_probe`, so `check_orphans()`
    cannot name it, and `CITE` only matches `evidence/<x>_probe.py`, so it is
    not in the corpus either: a permanent blind spot. It is harmless because its
    rows are also pinned inside `basic_probe_nodisk.PINNED`, so `nodisk-acceptance`
    reddens if either column moves. The exception stays, but must declare itself
    with `NOT-IN-SWEEP`, so the next such pin does not get the blind spot silently.
    """
    lines = {}
    for ln in open(sweep.KNOWN_FILE, errors="replace"):
        st = ln.strip()
        if not st or st.startswith("#") or ": " not in st:
            continue
        lines[st.split(": ", 1)[0]] = st
    bad = []
    for name in pins:
        ln = lines.get(name, "")
        if ORPHAN_SCAN.match(name + ":"):
            continue                      # the orphan scan can name it
        if DECLARE in ln:
            continue                      # declared, with its reason in the line
        bad.append(name)
    if not bad:
        return 0
    print(f"🔴 {len(bad)} PIN(S) THE ORPHAN SCAN CANNOT NAME, and undeclared:")
    for b in bad:
        print(f"     {b}")
    print(f"  A pin whose name the orphan scan cannot match is invisible to it "
          f"forever -- it can never be reported stale. Either rename it to end "
          f"in `_probe`, or add `{DECLARE}` to its line WITH the thing that "
          f"validates it instead.")
    return 1


def selftest(sweep) -> bool:
    """Plant both failure directions and check each goes red.

    A gate that only sees the green case cannot tell "no orphans" from "the
    check no longer looks". Returns True if every plant behaves as expected.
    """
    real = sweep.KNOWN_FILE
    try:
        body = open(real, errors="replace").read()
        # (a) control: the committed file, unmodified.
        rc_ctl, out_ctl = run_orphans(sweep)
        # (b) a pin naming a probe no open item cites; it cannot be in the
        #     corpus, which comes from TODO.md citations.
        with tempfile.TemporaryDirectory() as d:
            planted = os.path.join(d, "planted.txt")
            with open(planted, "w") as fh:
                fh.write(body + "\nzzz_nosuch_probe: r.one -- PLANTED BY SELFTEST\n")
            sweep.KNOWN_FILE = planted
            rc_bad, out_bad = run_orphans(sweep)
            # (c) the same probe declared NO-VERDICT: it pins no divergence,
            #     so nothing can go stale and it must stay green.
            nover = os.path.join(d, "noverdict.txt")
            with open(nover, "w") as fh:
                fh.write(body + "\nzzz_nosuch_probe: NO-VERDICT -- PLANTED BY SELFTEST\n")
            sweep.KNOWN_FILE = nover
            rc_nv, out_nv = run_orphans(sweep)
    finally:
        sweep.KNOWN_FILE = real

    ok = True
    if rc_bad == 0 or "zzz_nosuch_probe" not in out_bad:
        print(f"🔴 SELFTEST: a planted orphan did NOT go red (rc={rc_bad}). "
              f"This gate cannot see the thing it exists for.")
        ok = False
    if "zzz_nosuch_probe" in out_nv:
        print("🔴 SELFTEST: an unowned NO-VERDICT declaration was reported as an "
              "orphan, though it pins no divergence that could go stale.")
        ok = False
    if rc_ctl != 0 and "ORPHANED" not in out_ctl:
        print("🔴 SELFTEST: the control run failed for a reason that is not an "
              "orphan — the check is broken, not the pin file.")
        ok = False
    # Second arm: an undeclared pin the orphan scan cannot name. Without it
    # reconcile() could rot to `return 0` and every run would still print green.
    with tempfile.TemporaryDirectory() as d:
        planted = os.path.join(d, "unnameable.txt")
        with open(planted, "w") as fh:
            fh.write(body + "\nzzz_nosuch_thing: r.one -- PLANTED BY SELFTEST\n")
        real2 = sweep.KNOWN_FILE
        try:
            sweep.KNOWN_FILE = planted
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_un = reconcile(sweep, sweep.known_rows())
        finally:
            sweep.KNOWN_FILE = real2
    if rc_un == 0 or "zzz_nosuch_thing" not in buf.getvalue():
        print(f"🔴 SELFTEST: an undeclared pin the orphan scan cannot name did "
              f"NOT go red (rc={rc_un}).")
        ok = False
    if ok:
        print(f"selftest: a planted orphan goes RED (rc={rc_bad}) and names "
              f"itself; an undeclared unnameable pin goes RED (rc={rc_un}); the "
              f"committed file is judged by the same code ✅")
    return ok


def main() -> int:
    sweep = load_sweep()
    # `known_rows()` raises if fewer than five probes parse, so an emptied or
    # mangled pin file fails this gate instead of scoring every divergence as new.
    pins = sweep.known_rows()
    if not selftest(sweep):
        return 2
    rc, out = run_orphans(sweep)
    sys.stdout.write(out)
    rc |= reconcile(sweep, pins)
    print(f"filed-pin-check: {len(pins)} pinned probe(s) parsed")
    if rc:
        print("  ➡️ An orphaned pin is not automatically WRONG — it is "
              "UNVALIDATABLE. Re-run that probe by hand with the refcache OFF; "
              "if its rows now agree, the pin leaves the set, and if they still "
              "diverge the owning entry closed with the divergence live.")
    return 1 if rc else 0


if __name__ == "__main__":
    sys.exit(main())
