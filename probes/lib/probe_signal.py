#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""probe_signal: capture-on-signal, the plumbing every probe shares.

A case's own BASIC POKEs a watched address the instant its readout is final.
`omsx_repl`'s `sentinel=` / `sentinel_capture=` watch that address and capture
then, so the scheduled budget is only a failure detector: it fires if the case
never signalled at all.

The address, the kwargs and the tally are shape-free, so one copy here keeps
every probe watching the same address. Where the mark goes is not shareable: it
depends on the program a probe builds, and it is the only part that can be
silently wrong. `mark_ends` below is the rule the error-shaped suites need; a
probe whose programs have another shape states its own
(basic_probe_graphics.py's `paint_mark` handles four).

A mark placed too early is the failure this mechanism can cause, and the tally
cannot see it. A mark never reached shows up as a fallback and is loud. A mark
that fires before the work is done captures a half-finished machine on both
sides and can agree wrongly. The only check with teeth is a row-by-row diff of
the probe's whole report against a run taken before the conversion
(evidence/sncap/rowdiff.py@3934b4f4d).

Three rules decide whether a site can be converted:

  1. Batched matrices cannot benefit. With `batch=True` the later cases are
     scheduled at fixed emulated instants and the generated Tcl only exits early
     on the last case, so capturing early reclaims nothing. Convert
     `batch=False` (boot-per-case) sites only.
  2. A case that raises never reaches its poke. It falls back to the budget: no
     saving, no harm, measured (an `ONERRORGOTO` row fell back at 113.0 s).
     Pass no sentinel for error-path phases, so they are not counted as
     fallbacks either.
  3. A layout-sensitive readout cannot take a mark in its own program. The mark
     is BASIC text: it makes the tokenised program ~8 bytes longer per marked
     line, VARTAB sits directly above the program text, so every reading that is
     a RAM address moves by exactly that much. `basic_probe_deffn.py`'s five
     `ADDR` rows report `VARPTR`s and are left unmarked because marking would
     move the answer. Ask of any probe: does its readout name a place, or a
     value?

The `capture="screen"` burden: a screen captured at signal time is missing the
`Ok`/`ZB` prompt (2 characters, measured on all three machines). A probe
adopting it for a text readout must show its own readout is prompt-independent.
`omsx_repl.result_span` (the last `[`..`]` span) and `basic_probe_deffn.face`
(the first such span) are, because neither prompt is a bracket.
`omsx_repl.screen_tail` terminates at the prompt, so no probe may convert a row
that reads through it.
"""
from __future__ import annotations

import re

MARK_ADDR = 0xE000
MARK_VAL = 255
# The BASIC that signals. One constant: the watchpoint's value filter and the
# POKE must agree, or the sentinel never fires and the tally reads "fell back"
# with nothing looking broken.
POKE = f"POKE&H{MARK_ADDR:04X},{MARK_VAL}"

# `<n> END`, the one terminal shape `:END` cannot match.
_NUM_END = re.compile(r"^(\d+\s+)END$")


def kwargs(out: dict) -> dict:
    """The capture-on-signal kwargs, wired to record how each capture happened.

    Use a fresh `out` per `run_cases` call: every call indexes its cases from 0,
    so a dict reused across calls overwrites earlier entries and the tally
    under-counts silently. Within one call each case has its own key."""
    return dict(sentinel=(MARK_ADDR, MARK_VAL), sentinel_capture=True,
                settle_out=out)


def mark_ends(lines: list[str], poke: str = POKE) -> list[str]:
    """Put the signal immediately before every `END` in `lines`.

    Every one, not the first: a trapped scaffold has a normal exit and a handler
    exit. The error-shaped suites converge both onto one printer (`RESUME 50`),
    but `basic_probe_deffn.py`'s ends at line 60 or at line 900, and marking only
    the first would leave the error half of that matrix falling back.

    The mark must be the last thing that runs on its line. Before `END` that is
    automatic: everything the readout needs has been PRINTed by then.

    Raises rather than returning `lines` unchanged when nothing matched: a probe
    that silently marked nothing captures on the budget forever and reports a
    clean 0-of-0 tally."""
    out, marked = list(lines), 0
    for i, ln in enumerate(out):
        if ln == "END":
            out[i], marked = f"{poke}:END", marked + 1
        elif ln.endswith(":END"):
            out[i], marked = f"{ln[:-4]}:{poke}:END", marked + 1
        else:
            m = _NUM_END.match(ln)
            if m:
                out[i], marked = f"{m.group(1)}{poke}:END", marked + 1
    if not marked:
        raise AssertionError(
            f"probe_signal.mark_ends: no `END` to mark in {lines!r} -- this "
            "program has no terminal point, so it can never signal and the "
            "budget would silently stay the only capture")
    return out


class Tally:
    """How every capture in this probe actually happened. It must be printed,
    or the adoption is unfalsifiable.

    A case whose sentinel never fires falls back to the budget and passes
    identically, so a green probe says nothing about whether capture-on-signal
    is happening at all. This line separates the two.

    The emulated instants are the deterministic figure; wall time moves with host
    contention."""

    def __init__(self) -> None:
        self.hit = 0
        self.fell_back = 0
        self.at: list[float] = []      # emulated instant of each signal capture
        self.missed: list[str] = []    # which case never signalled
        self.replayed = 0              # served from the store: these instants
                                       # describe an earlier run
        self.replayed_subject = 0      # of those, zerobas readings (0 under
                                       # the battery's `refs` mode)
        self.replayed_from = "the refcache"    # or tests/recorded (recorded.py)

    def add(self, *outs: dict, label: str | None = None) -> None:
        """Fold one `run_cases` call's `settle_out` in. Pass `label`: an
        unnamed fallback cannot say which row fell back. A count says the
        detector fired; only the label says what it caught."""
        for o in outs:
            # A replayed record is not a reading of this run: served from the
            # store, its instants say how an earlier run captured. Counted
            # separately so `line()` never reports a recording as live health.
            if o.get("replayed"):
                self.replayed += 1
                self.replayed_from = o.get("replayed_from", self.replayed_from)
                if o.get("replayed_subject"):
                    self.replayed_subject += 1
            sig = o.get("sentinel", {})
            self.hit += len(sig)
            self.at += list(sig.values())
            fb = o.get("fallback", {})
            self.fell_back += len(fb)
            self.missed += [label or "?"] * len(fb)

    def line(self, budget: float | None = None, indent: str = "    ") -> str:
        b = ("the scheduled budget" if budget is None
             else f"the {budget:.0f}s budget")
        s = (f"{indent}capture-on-signal: {self.hit} on signal, "
             f"{self.fell_back} fell back to {b}")
        if self.replayed:
            s += (f"   \u26a0\ufe0f {self.replayed} REPLAYED from {self.replayed_from} "
                  f"-- not measured on this run "
                  f"({self.replayed - self.replayed_subject} REFERENCE, "
                  f"{self.replayed_subject} zerobas)")
        if self.at:
            s += (f"   [signalled at {min(self.at):.1f}-{max(self.at):.1f} "
                  f"emulated s]")
        if self.fell_back:
            s += ("\n" + indent + "  ⚠️ NEVER SIGNALLED (captured on the budget, "
                  "as before this conversion): " + ", ".join(self.missed))
        return s
