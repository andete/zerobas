#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Hold off macOS idle and system sleep for the life of this process.

A suspended process burns wall-clock time without progress, which the stall
watchdog reports as a frozen emulator; refusals within 0-4 seconds are the
tell, since contention makes work slow while a 0-second refusal means it was
never scheduled. `pmset -g log` showed the cause: macOS sleep.

The assertion lives at a chokepoint, not at call sites: it is made as a side
effect of import, and `probes/lib/omsx_repl.py`, the one function every probe
reaches the emulator through, imports this module, so ad-hoc probes and knife runners
are covered as well as the static tier (tools/run_gates.py) and the morning run (tools/morning.py). One chokepoint
beats 200 call sites that each have to remember (same as `probe_tmp` setting
the temp root).

`caffeinate -i` blocks only idle sleep. It does not block the scheduled
'Maintenance Sleep' / 'Sleep Service' cycle, which fires on AC power with a
probe running. Measured in `pmset -g log`:

    03:51:15  Entering Sleep state due to 'Maintenance Sleep' ... 939 secs
    04:07:39  Entering Sleep state due to 'Sleep Service Back to Sleep' ... 979 secs

One run reported a 977 s stall, which is that 979-second sleep almost to the
second. `-s` (prevent system sleep) covers it; macOS ignores `-s` on battery,
so it is passed unconditionally. A check must name the assertion it needs:
one that only asks whether some assertion is held certifies the exposure
(S6 below names `PreventSystemSleep`).

`caffeinate -i -s -w <pid>` asserts for exactly as long as that pid lives, so
it is released however this process exits: no atexit, no leak if killed.
caffeinate ships with macOS. Concurrent probes each hold their own.

Silent on success, loud on failure: probe stdout is parsed by knife runners,
several of which merge stderr into the same file. A failure prints once,
because an exposed run that says nothing is the case this module prevents.
"""
from __future__ import annotations

import os
import subprocess
import sys

HELD: bool | None = None      # None = not attempted yet
WHY: str = "not attempted"


def hold_awake():
    """-> (held, why). Spawns a caffeinate that dies with this process."""
    if sys.platform != "darwin":
        return False, "not macOS -- no idle-sleep hazard to hold off"
    try:
        # -i: idle sleep.  -s: system sleep, which 'Maintenance Sleep' uses
        # and -i does not touch. Ignored on battery, so no power-source test.
        p = subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            p.wait(0.1)                         # it ends at once when macOS refuses (too many assertions)
            return False, "🔴 macOS refused caffeinate's assertion (see `pmset -g assertions`)"
        except subprocess.TimeoutExpired:
            pass
    except (OSError, subprocess.SubprocessError) as e:
        # Not fatal: the run proceeds exposed. Say so; never claim "held".
        return False, f"🔴 caffeinate unavailable ({type(e).__name__}) -- "
    return True, "caffeinate -i -s held for this run"


def hold_once():
    """Idempotent per process. Safe to call from anywhere; never raises."""
    global HELD, WHY
    if HELD is not None:
        return HELD, WHY
    try:
        HELD, WHY = hold_awake()
    except Exception as e:                      # never break a probe over this
        HELD, WHY = False, f"🔴 hold_awake raised {type(e).__name__}"
    if not HELD and sys.platform == "darwin":
        print(f"⚠️  NOT holding off idle sleep: {WHY}\n"
              f"    A long run may be SUSPENDED, which reads as a stalled "
              f"emulator or a 0-second preflight refusal, not as sleep.",
              file=sys.stderr, flush=True)
    return HELD, WHY


def _selftest() -> int:
    """Collected by `make selftest-check` (tools/check_selftests.py scans
    probes/lib for scripts advertising "--selftest")."""
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else '🔴 FAIL'}  {name}")
        ok = ok and bool(cond)

    held, why = hold_once()
    arm("S3 hold_once never claims 'held' without saying why", bool(why))
    if sys.platform == "darwin":
        a = subprocess.run(["pmset", "-g", "assertions"],
                           capture_output=True, text=True).stdout
        arm("S1 the assertion is ACTUALLY held, per pmset",
            held and "caffeinate" in a)
        # S1 only asks whether some caffeinate assertion is held, and the idle
        # one always is; S6 names PreventSystemSleep, which 'Maintenance Sleep'
        # needs. The assertion must also die with this process (S2).
        sysheld = any(ln.split()[-1] not in ("0", "")
                      for ln in a.splitlines()
                      if "PreventSystemSleep" in ln)
        arm("S6 PreventSystemSleep specifically is held -- `-i` alone does NOT "
            "block macOS 'Maintenance Sleep', which is what actually fired",
            sysheld)
        mine = subprocess.run(["pgrep", "-f", "caffeinate -i -s -w"],
                              capture_output=True, text=True).stdout.split()
        arm("S2 the assertion is bound to THIS pid, so it cannot outlive the run",
            any(str(os.getpid()) in
                subprocess.run(["ps", "-o", "args=", "-p", q],
                               capture_output=True, text=True).stdout
                for q in mine))
    else:
        arm("S1 off macOS this is a no-op and says so",
            not held and "macOS" in why)

    # The assertion is worthless if the chokepoint does not reach it, and
    # nothing else can see that wiring. Both halves are checked: an import
    # with no call holds nothing, and a call with no import cannot run.
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "omsx_repl.py"), errors="replace").read()
    imports = "import probe_awake" in src
    calls = "probe_awake.hold_once()" in src
    arm("S4 omsx_repl -- the chokepoint every probe reaches -- IMPORTS this "
        "module", imports)
    arm("S5 ...and CALLS hold_once(); an import alone holds nothing", calls)

    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    h, w = hold_once()
    print(f"held={h}  why={w}")
