#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Standing asymmetric performance check.

Proposed in `docs/archive/spec-basic-paintvram.md`: red only when an operation is
significantly slower than both references, never when it is faster (policy:
faster or comparable is fine, significantly slower is not).

That rule cannot gate on its own: an operation can be slow for a known, filed
reason (PAINT measured 2x slower than the references when this was written),
and a gate red on arrival teaches nothing. Instead:

    RED when an operation is slower than its own pinned baseline by more than
    the margin. The reference columns are reported for context and never gate.

It fires only on getting slower, never on being slow.

The pin is needed because drift already happened unwatched: the paint flood
read 29.742824 on 2026-08-25 and 30.922748 on 2026-09-16 (+4.0 %, ratio 2.02x
-> 2.10x) and nothing in the battery saw it.

A pin is legitimate because the stopwatch is exact and deterministic: the
case's own BASIC POKEs a watched cell either side of the operation and openMSX
logs the emulated instant of each write, so the difference is the duration and
repeats bit-identically (`docs/archive/spec-probe-budget.md` §6). A wall-clock timer
could not be pinned this tightly.

Margin 3 %: above the 0 % the determinism would allow, so a pin refresh is not
needed for noise, and far below the 4 % drift that went unnoticed.
"""
from __future__ import annotations
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The measurement lives in `probes/basic/paint_stopwatch.py`. The path is
# spelled out here so the one-hop premise check sees it: a bare
# `import paint_stopwatch` is invisible to that check.
sys.path.insert(0, os.path.dirname(os.path.join(ROOT, "probes/basic/paint_stopwatch.py")))
import paint_stopwatch as sw                                       # noqa: E402

MARGIN = 0.03

# label: (pinned zb seconds, date, why this number)
# The rule since 2026-12-24 is "never slower than the reference": BASIC was rewritten to the reference's size, and PAINT gave up the
# whole-cell scan that made it four times as fast. A pin plus its margin stays under the faster of the two references.
PINS = {
    "paint.flood":  (14.087301, "2026-12-27", "0.96x the VG-8020; was 3.595617 (2026-10-20) before the rewrite"),
    "paint.circle": (3.656041,  "2026-12-27", "0.94x; was 1.454911"),
    "circle":       (0.309464,  "2026-12-27", "0.76x; was 0.267453"),
    "line":         (0.112349,  "2026-12-27", "0.83x; was 0.114851"),
}


def main() -> int:
    print(f"{'operation':<14} {'vg8020':>11} {'cf3300':>11} {'zb':>11} "
          f"{'pin':>11} {'drift':>8}   verdict")
    bad, unread = [], []
    for label, op in sw.OPS:
        d = {}
        for side in ("vg8020", "cf3300", "zb"):
            dur, marks = sw.measure(side, op)
            d[side] = dur
            if dur is None:
                unread.append(f"{label}/{side}")
        if any(v is None for v in d.values()):
            print(f"{label:<14} {'':>11} {'':>11} {'':>11} {'':>11} {'':>8}   "
                  f"🔴 NO MARKS — not a reading")
            continue
        pin = PINS.get(label)
        best = min(d["vg8020"], d["cf3300"])
        ratio = d["zb"] / best
        if pin is None:
            verdict, drift = "⚠️ UNPINNED", ""
            bad.append(f"{label}: no pin")
        else:
            drift_f = (d["zb"] - pin[0]) / pin[0]
            drift = f"{drift_f:+.1%}"
            if drift_f > MARGIN:
                verdict = f"🔴 SLOWER than its pin ({ratio:.2f}x vs refs)"
                bad.append(f"{label}: {drift} over pin {pin[0]:.6f}")
            elif drift_f < -MARGIN:
                verdict = f"🟢 FASTER than its pin — re-pin it ({ratio:.2f}x)"
            else:
                verdict = f"✅ held ({ratio:.2f}x vs refs)"
        print(f"{label:<14} {d['vg8020']:>11.6f} {d['cf3300']:>11.6f} "
              f"{d['zb']:>11.6f} {pin[0] if pin else 0:>11.6f} {drift:>8}   {verdict}")

    print()
    if unread:
        print(f"🔴 INSTRUMENT FAULT (rc 2): {len(unread)} side(s) produced NO "
              f"MARKS — {', '.join(unread)}. A missing duration is not a fast one.")
        return 2
    if bad:
        print("🔴 PERF PIN(S) BROKEN — an operation got SLOWER than its own "
              "recorded baseline:")
        for b in bad:
            print(f"     {b}")
        print("   The reference columns do NOT gate: this fires only on drift "
              "against the pin, never on being slow.")
        return 1
    print("perf pins: every operation held within "
          f"{MARGIN:.0%} of its pinned baseline.")
    print("  (the reference columns are context, never the gate: this check "
          "fires only on getting slower than the pin)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
