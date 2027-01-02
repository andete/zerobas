#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""omsx_repl -- typing-free REPL driver for the differential acceptance probes.

Boots openMSX once and drives a batch of BASIC test *cases* by injecting each
REPL line straight into the BIOS type-ahead buffer (KEYBUF), rather than
emulating the keyboard MATRIX with openMSX `type`. `CHSNS`/`CHGET` deliver the
injected bytes and the ROM tokenises them exactly as if typed, but no matrix
scan is involved, so the two matrix-typing flake modes vanish:

  * a leading key can no longer double (`print`->`pprint` -> spurious syntax
    error): the whole line lands atomically via `debug write`;
  * an Enter can no longer be swallowed mid-type: there is no per-char type
    schedule to race.

Published MSX2-TH system-variable contract only, no ROM disassembly:
  KEYBUF $FBF0  40-byte circular type-ahead buffer
  GETPNT $F3FA / PUTPNT $F3F8  read / write cursors (empty when equal)
Verified black-box that C-BIOS honours it (a real MSX1 does by construction).
Lifted from the `__inj` proc in probes/disk/disk_probe_getput.py.

Design (docs/archive/spec-acceptance-harness-rework.md):
  * KEYBUF is the default line driver. A line up to MAX_DIRECT (38) source chars
    injects in one write; a longer line is chunked into <=38-char pieces with
    the submitting CR only on the last, so the ROM line editor accumulates a
    line of up to ~255 chars while the 40-byte buffer never overflows.
  * `as_stored()` + mode="stored" runs a `:`-joined line as a multi-line stored
    program, for where stored-vs-direct semantics differ (e.g. a re-entrant
    FOR/NEXT).
  * The write_block->TXTTAB tokenised-injection fallback (spec s2.2) is not
    needed for line length and remains unbuilt.

The driver draws no conclusions: it delivers bytes and scrapes the SCREEN 0 name
table from VRAM, returning one raw 40x24 screen string per case. Span/tail
extraction (the `[...]` bracket convention) lives in the helpers below.

Granularity -- three layers, batched by default for a whole matrix:
  * `run_case(machine, mode, lines)`  -- one case, one boot: power-on-clean
    variables + default DEF table. The single-case primitive and the isolation
    escape hatch.
  * `run_cases(machine, specs, batch=, reset=)`  -- a whole matrix; batch=True
    (default) ships it in one boot with `reset` between cases (~20x faster).
  * `run_differential(ref, zb, specs, compare, isolate=)`  -- batched delivery
    to both machines plus a self-heal pass that re-runs any disagreeing case
    boot-per-case, so verdicts equal a full boot-per-case run.

Delivery is verified (docs/archive/spec-probe-delivery.md). A batched `mode="stored"`
case can lose a whole program line to an alignment race (measured 1 in 30 at the
default `step` on zerobas, 0 in 30 on the reference), invisibly in the capture.
So every stored case reports the line-number chain the machine actually held,
just before its `RUN`; `run_cases` re-runs a mangled case boot-per-case and says
so, `run_batch` (which is that path) refuses.

A second oracle covers direct mode (docs/archive/spec-probe-echo.md): `_tcl` dumps
SCRMOD, LINLEN and the name table after each slot and `echo_verdicts` compares
it with what was typed. Where both oracles can see they must agree, and
`run_cases` announces when they do not (the only positive control either has).
`ZEROBAS_ECHOGUARD=off` disarms the echo half; `verify_delivery=False` opts a
probe out of both.

The race is removed at source (docs/archive/spec-probe-latch.md): `key_proc` writes at
the current GETPNT and never moves it (100% mangled before, 0% after, with the
injection forced onto the racy boundary by a breakpoint; `make latch-check`).
Both oracles stay armed, because a fix removes a fault and not the need to detect
one, and spec §2.5 names a second, never-observed window.

Batching is safe because zerobas's `NEW`/`CLEAR` clear variables and the DEF
table, as the reference's do (basic/clear.asm + basic/program.asm, gated
`IF ROM_BASE < $4000`: the lean build is byte-full and has no DEFtbl;
basic_probe_var_reset.py proves it reference-identical). `--selftest` reports
"batching AVAILABLE". The residual hazard is a case that wedges the interpreter
(a tokeniser-derail literal spins the machine so no reset recovers it, poisoning
its shared-boot followers); run_differential's `isolate` + self-heal handle it. A
breakpoint-synced probe that freezes the CPU at a landmark (basic_probe_floatlit,
the crunch/tokenise probes on omsx_run.py) cannot share a boot and stays
boot-per-case.
"""
from __future__ import annotations

import glob
import itertools
import functools
import multiprocessing
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omsx_run import find_omsx  # reuse headless-binary discovery
# --- openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.dirname(_zbo.path.abspath(__file__)))
import omsx_preflight  # noqa: E402
import station  # noqa: E402  -- one openMSX for many cases
import provenance  # noqa: E402  -- the header a probe's stdout starts with (stamped once per process)
# Imported for its side effect: it establishes the project temp root (`/tmp/zerobas`),
# see probes/lib/probe_tmp.py. It is imported here, at a chokepoint every probe reaches,
# so a bare `tempfile.*` anywhere lands under the one root.
import probe_tmp  # noqa: E402,F401
# Also a side effect of import: it holds off macOS idle sleep
# (probes/lib/probe_awake.py), for the same chokepoint reason.
import probe_awake  # noqa: E402
probe_awake.hold_once()

# --- published sysvar contract (MSX2 Technical Handbook; no disasm) ----------
KEYBUF = 0xFBF0
GETPNT = 0xF3FA
PUTPNT = 0xF3F8
TXTTAB = 0xF676                  # -> the stored program's text base ($8001 here)
SCRMOD = 0xFCAF                  # current screen mode (0 = 40-column text)
LINLEN = 0xF3B0                  # width of the text window, in columns
KEYBUF_SZ = 40
# A 40-byte circular buffer holds at most 39 bytes unambiguously: with 40 bytes written,
# PUTPNT wraps to equal GETPNT (full is indistinguishable from empty) and the ROM
# re-reads the buffer, so the line executes twice (observed for a 39-char line: 39 + CR
# = 40). An injected line plus its CR must therefore be <= 39, i.e. the line itself at
# most 38 source chars.
MAX_DIRECT = KEYBUF_SZ - 2  # 38: longest line injectable verbatim (CR excluded)

# How long `__key` waits for a non-drained buffer before injecting anyway
# (docs/archive/spec-probe-latch2.md §5.5).
#
# The worst case is a property of the buffer, so it can be priced exactly: 40 circular
# bytes hold at most 39 (MAX_DIRECT + CR), and a pending line of exactly that length
# drains in 10 retries / 20 ms measured (11 B -> 3, 20 B -> 6, 39 B -> 10; ~0.5 ms per
# echoed character). 40 retries is 4x that worst case.
#
# The ceiling is ECHO_GAP (0.8 s) below, since the echo guard dumps the screen that long
# after the scheduled injection and a deferral approaching it would make the guard judge
# a line that had not landed yet, and the 2.5 s default `step`. 40 x 2 ms = 80 ms is 10%
# of the tighter one.
#
# Exhausting the bound is not a failure mode: it injects anyway, the behaviour without
# the guard.
KEY_DEFER_STEP = 0.002
KEY_DEFER_MAX = 40

# A case "line" of the form `@WAIT<seconds>` types nothing and only advances the
# emulated timeline. Padding with `REM` lines costs screen rows, and the screen is 24
# rows deep. A cassette LOAD or SAVE runs ~10-30 emulated seconds while the harness
# keeps injecting on schedule (each __key call overwrites whatever is still pending, so
# lines delivered mid-operation collapse into one), so a tape row needs the clock
# advanced past the operation before its readout is typed. `REM` padding scrolled the
# case's own payload off the top on the CF-3300, whose Disk BASIC prints more per row,
# and the row passed in one run and failed in the next
# (docs/archive/dotgaps-msx1-characterization.md §1.4b). A wait that types nothing is
# deterministic and free.
WAIT_PREFIX = "@WAIT"

# `@BREAK` presses Ctrl-STOP mid-case. KEYBUF injection writes decoded characters and
# Ctrl-STOP is not a character: it is a key-matrix combination (row 6 bit 1 = CTRL, row
# 7 bit 4 = STOP), so only `keymatrixdown` can deliver it and only a routine that scans
# the matrix (BREAKX $00B7) can see it.
#
# Unlike `holds`, which presses one (row, mask) after a case's last line and releases it
# just before the capture, a modal statement has to be broken between typed lines and
# then typed at again (an AUTO session is entered, fed, broken, and only then asked to
# LIST), so this rides the line list where the ordering is explicit.
BREAK_PREFIX = "@BREAK"
BREAK_KEYS = ((6, 0x02), (7, 0x10))     # CTRL, STOP
# Hold it briefly. Measured: at 1.5 emulated seconds the VG-8020 emits about eleven
# blank lines after leaving the session, which scrolls the AUTO command's own echo off a
# 24-row screen and every `aut-` row reads `<NO ECHO>`
# (basic_probe_editverb.anchor_for). 0.4 s is ~24 VDP frames, far more than any matrix
# poll needs, and leaves the screen clean.
BREAK_HOLD = 0.4                        # emulated seconds the pair is held down


def is_wait(line) -> bool:
    """True for a `@WAIT<seconds>` pseudo-line (see WAIT_PREFIX). Callers that
    iterate a case's typed lines (echo guards, screen scrapers, alphabet
    builders) must skip these: nothing was typed, so nothing can be echoed."""
    return isinstance(line, str) and line.startswith(WAIT_PREFIX)


def is_break(line) -> bool:
    """True for a `@BREAK` pseudo-line. Like `is_wait`, callers that iterate a
    case's typed lines must skip these: nothing is typed, so nothing can be
    echoed and nothing can appear in an alphabet."""
    return isinstance(line, str) and line.startswith(BREAK_PREFIX)

# SCREEN 0 name table (both Philips_VG_8020 and zerobas's disk machine boot
# 40-column text; a stock SCREEN-1 machine would need 0x1800/768/32 instead).
SCR_ADDR = 0x0000
COLS, ROWS = 40, 24
SCR_LEN = COLS * ROWS

# Where in a slot the echo dump is taken (docs/archive/spec-probe-echo.md): after the ROM has
# consumed and echoed the line, before the next line is written. A `puts` callback is
# atomic w.r.t. the emulated CPU and costs zero emulated time, so this schedules no new
# alignment; splitting an injection into body-then-CR to get a cleaner window would,
# which is why it is not done.
ECHO_GAP = 0.8

# The most emulated seconds a program line (one with a number) waits for the next one. `step` is also the time a case
# gets after RUN, so a case with step=60 waited a minute after each of its lines.
LINE_GAP = 1.0

# The timetable run early: the same events in the same order, each at its planned distance from the one before, or as soon
# as BASIC has waited READY_FOR emulated seconds for a key. It waits when CHGET was called (its hook H.CHGE, $FDC2) with
# an empty key buffer (GETPNT = PUTPNT) in direct mode (CURLIN $FFFF), and no PLAY music sounds on (MUSICF $FB3F). Only
# on our own machines: the originals' answers are recorded. ZEROBAS_EARLY=0 keeps the timetable everywhere.
READY_FOR = 0.1
EARLY_TCL = r"""
set ::__k 0; set ::__w 0; set ::__wt 0; set ::__hard 0
proc __idle {} { expr {[debug read memory 0xF41C] == 255 && [debug read memory 0xF41D] == 255 &&
  [debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
debug set_bp 0xFDC2 {} { set ::__w [__idle]; set ::__wt [machine_info time] }
proc __next {} {
  set i $::__k; incr ::__k; set c [lindex $::__evc $i]
  if {[string match {*__inj *} $c] || [string match {*__key *} $c]} { set ::__w 0 }
  if {[catch {uplevel #0 $c} e]} { puts stderr "omsx_repl: $e" }
  if {$::__k >= [llength $::__evt]} { return }
  set ::__due [expr {[machine_info time] + [lindex $::__evt $::__k] - [lindex $::__evt $i]}]
  __go }
proc __go {} {
  set n [machine_info time]; set left [expr {$::__due - $n}]
  if {$left < 0.001 || ($::__w && $n - $::__wt >= @READY@ && $n >= $::__hard && [debug read memory 0xFB3F] == 0 && [__idle])} { __next; return }
  after time [expr {$left < 0.05 ? $left : 0.05}] __go }
set ::__due [lindex $::__evt 0]
__go
"""
_EVENT = re.compile(r"after time ([0-9.]+) (\{.*\})\s*$", re.S)


def _early(body: list[str]) -> list[str]:
    """The body's `after time` events as a list that EARLY_TCL walks through; what is no such event stays."""
    ev = [(float(m[1]), m[2]) for m in map(_EVENT.match, body) if m]
    ev.sort(key=lambda e: e[0])                      # stable: events of one instant keep their order
    return ([x for x in body if not _EVENT.match(x)] + ["set ::__evt {}; set ::__evc {}"]
            + [f"lappend ::__evt {t}; lappend ::__evc {c}" for t, c in ev] + [EARLY_TCL.replace("@READY@", str(READY_FOR))])


def _may_be_early(machine, cases, prologue, holds, settle_n, sentinel, sentinel_capture, watch_values) -> bool:
    """Whether a run may leave the timetable: not when it holds a key, reads its own timings or has a clock of its own."""
    return (machine.startswith("zerobas_") and os.environ.get("ZEROBAS_EARLY", "1") != "0"
            and not (any(holds or ()) or settle_n or watch_values or (sentinel and not sentinel_capture))
            and not any("after " in p or "machine_info time" in p for p in prologue)
            and not any(is_break(ln) for _m, lines in cases for ln in lines))


def echo_guard_on() -> bool:
    """False when `ZEROBAS_ECHOGUARD=off`: emission and judgement are skipped and
    the delivered Tcl is byte-identical to the unguarded one. Mirrors
    `ZEROBAS_PREFLIGHT=off`: an operator escape hatch that is also the K1 knife."""
    if os.environ.get("ZEROBAS_ECHOGUARD", "").lower() in ("off", "0", "no"):
        if not getattr(echo_guard_on, "_said", False):
            echo_guard_on._said = True
            sys.stderr.write(
                "⚠️  ZEROBAS_ECHOGUARD=off -- the delivery echo guard is "
                "DISABLED; a mangled line will be reported as a value.\n")
        return False
    return True


def as_stored(line: str) -> list[str]:
    """Split a `:`-joined direct-mode line into body statements for stored mode.
    `A=1:A%=2:PRINT"[";A;"]"` -> ['A=1:A%=2', 'PRINT"[";A;"]"'] chunked so each
    resulting numbered line ("10 " + chunk) fits the 39-char KEYBUF budget. A
    `:` inside a string literal is NOT a statement separator, so split only on
    top-level colons."""
    stmts, cur, in_str = [], [], False
    for ch in line:
        if ch == '"':
            in_str = not in_str
            cur.append(ch)
        elif ch == ":" and not in_str:
            stmts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    stmts.append("".join(cur))
    # greedily pack statements into <=34-char bodies so a numbered line
    # ("NNN " prefix, up to 4 chars) still fits MAX_DIRECT (38); a single
    # statement longer than that is emitted alone and, if the numbered line
    # still overflows, trips the length guard in _tcl (-> TXTTAB fallback).
    bodies, cur_body = [], ""
    for s in stmts:
        cand = s if not cur_body else cur_body + ":" + s
        if len(cand) <= 34:
            cur_body = cand
        else:
            if cur_body:
                bodies.append(cur_body)
            cur_body = s
    if cur_body:
        bodies.append(cur_body)
    return bodies


# The longest line a machine will take. 254 characters is measured: the VG-8020 stores a
# 254-character line intact and saturates there (255, 256, 257, 260 and 300 all store
# exactly 254: the tail is dropped, the line is kept). See
# docs/archive/linemax-vg8020-characterization.md §1, probes/basic/basic_probe_linemax.py `rem`
# battery. A probe that needs to drive a machine past its ceiling raises this
# deliberately.
MAX_BUF = 254


def _cap_expr(capture) -> str:
    """The Tcl expression yielding one case's capture as a hex string.
    "screen" (default) scrapes the SCREEN-0 name table; ("mem_indirect", PTR,
    LEN) reads a 2-byte LE pointer at PTR and dumps LEN bytes from that base --
    used to read the crunched program from TXTTAB ($F676) without freezing the
    CPU (basic_probe_floatlit)."""
    if capture == "screen":
        return f"[__hex_v {SCR_ADDR} {SCR_LEN}]"
    if isinstance(capture, tuple) and capture and capture[0] == "mem_indirect":
        _, ptr, length = capture
        return f"[__hex_mi {ptr} {length}]"
    if isinstance(capture, tuple) and capture and capture[0] == "stored_line":
        _, ptr = capture
        return f"[__hex_line {ptr}]"
    if isinstance(capture, tuple) and capture and capture[0] == "vram":
        # ("vram", addr, len) -> LEN bytes of VRAM from ADDR (the graphics probes read
        # the pattern/colour planes back mid-draw). The case must hold the screen (loop
        # forever) so the capture reads before the prompt corrupts VRAM.
        _, addr, length = capture
        return f"[__hex_v {addr} {length}]"
    if isinstance(capture, tuple) and capture and capture[0] == "vdpregs":
        # ("vdpregs",) -> the VDP's R0..R7 as 16 hex digits
        return "[__hex_vdp]"
    if isinstance(capture, tuple) and capture and capture[0] == "mem_abs":
        # ("mem_abs", [(addr,len),...]) -> absolute CPU-memory segments concatenated
        # as one hex string (graphics tenant RAM: GFX_*, GXPOS/GYPOS, CLOC/CMASK).
        _, segs = capture
        return "".join(f"[__hex_m {a} {l}]" for a, l in segs)
    if isinstance(capture, tuple) and capture and capture[0] == "screen_printer":
        # ("screen_printer", PATH) -> the SCREEN-0 name table, a "7c" ('|') separator,
        # and the whole of openMSX's printer log file so far, all as one hex string.
        #
        # A file and not a port trace: `plug printerport logger` reports READY
        # unconditionally and flushes one byte per strobe edge, so LLIST cannot block
        # and the log is complete the instant the statement ends. The reading is the
        # byte stream the program sent (no 40-column wrap, no scroll-off, no cursor,
        # CR/LF visible as bytes), strictly better than a screen scrape.
        #
        # The log accumulates across a batch and is never truncated: openMSX holds the
        # file open for writing, so truncating it from a second Tcl handle would leave
        # the emulator writing at its old offset into a sparse file. Each case therefore
        # captures the whole log and the probe takes the per-case delta, which needs no
        # cooperation from the emulator and cannot desynchronise.
        _, path = capture
        return "[__hex_v %d %d]7c[__file_hex {%s}]" % (SCR_ADDR, SCR_LEN, path)
    if isinstance(capture, tuple) and capture and capture[0] == "vram_segs":
        # ("vram_segs", [(addr,len),...]) -> the segments concatenated as one hex
        # string (Tcl concatenates bracketed exprs inside the "case.N=..." string).
        _, segs = capture
        return "".join(f"[__hex_v {a} {l}]" for a, l in segs)
    raise ValueError(f"unknown capture spec: {capture!r}")


def key_proc() -> str:
    """The Tcl `__key` proc: write the raw bytes of `s` into KEYBUF so CHGET
    delivers them (no CR).

    It writes at the current GETPNT and never moves GETPNT
    (docs/archive/spec-probe-latch.md §3.2). The obvious injector (write at KEYBUF, set
    GETPNT=KEYBUF, PUTPNT=KEYBUF+n) moves GETPNT backwards, which is the delivery
    race:

      C-BIOS `chget` is  ld hl,(GETPNT) / ld de,(PUTPNT) / rst $20 / ...
                         ^ $1194         ^ $1197

    a callback landing on the one boundary at $1197 leaves HL holding the
    pre-injection GETPNT (left at KEYBUF+len(the previous line incl. CR)) while
    `ld de` reads the fresh PUTPNT. The compare says "a key is waiting" and `ld
    a,(hl)` reads at KEYBUF+N, so the swallow count is exactly the length of the
    preceding injection. Measured, forced with a breakpoint at that address: 100%
    -> 0% under this proc (spec §4.2 K1/K5).

    Writing at GETPNT is immune by construction, not by alignment: C-BIOS only
    holds a stale GETPNT in HL while it still equals the in-memory value, so a
    latched HL points exactly at the first byte written here. Anything pending is
    overwritten, PUTPNT moves to the end of the new payload, and the 39-byte limit
    is unchanged. The buffer is circular and `chget` wraps at KEYBUF+KEYBUF_SZ; a
    payload is at most MAX_DIRECT+1 = 39 bytes, so `g + i` wraps at most once.

    It also may not write into a buffer the machine is still consuming
    (docs/archive/spec-probe-latch2.md §5.5). Writing at GETPNT is immune at $1197 but
    not inside `chget_char`:

      $11A2  chget_char  ld a,(hl)       <-- still safe: HL == GETPNT, and the
      $11A3              push af             payload was written AT GETPNT
      $11A4              inc hl          <-- the window: A already holds the
      $11A5              ld a,l              PRE-injection byte, and HL is
      ...                                    about to be stored one PAST the
      $11AD              ld (GETPNT),hl  <-- payload's first byte

    a callback landing anywhere in $11A3..$11AD is overwritten by that store, so
    the head of the line is lost (measured, forced at every boundary: exactly 1
    byte at 7 boundaries out of 9, spec §4.1). That stray character is not fixable
    by any injector: the machine received it before the injection existed.

    `chget_char` is reached only when GETPNT != PUTPNT, so a non-drained buffer
    is the necessary and sufficient condition for this window, and both pointers
    are published sysvars readable on any machine (a PC-range test would need a
    disassembly of the reference). So while the buffer is non-drained, defer.

    The retry bound is load-bearing. During a cassette LOAD/SAVE the machine is
    not reading the keyboard (see `@WAIT` above) and each __key overwrites what is
    pending, so an unbounded wait would turn that collapse into a hang. After
    KEY_DEFER_MAX attempts this injects anyway; the states in which the bound is
    exhausted are those in which the CPU is not inside `chget_char`.
    KEY_DEFER_STEP * KEY_DEFER_MAX must stay far below ECHO_GAP (0.8 s), or the
    echo guard would dump the screen before the line it is judging has landed.

    On a drained buffer (2039/2039 injections measured) this defers zero times
    and costs one extra `debug read memory`, which is zero emulated time, so no
    probe's alignment moves. `::__zbdefer` / `::__zbforced` count the two paths so
    a gate can prove the guard fired rather than merely that it was present.
   """
    end = KEYBUF + KEYBUF_SZ
    return (
        "set ::__zbdefer 0\n"
        "set ::__zbforced 0\n"
        "proc __key {s {tries 0}} {\n"
        "  set n [string length $s]\n"
        f"  set g [expr {{[debug read memory {GETPNT}]"
        f" + 256*[debug read memory {GETPNT + 1}]}}]\n"
        # --- the drain guard (docs/archive/spec-probe-latch2.md §5.5) -----------
        f"  set q [expr {{[debug read memory {PUTPNT}]"
        f" + 256*[debug read memory {PUTPNT + 1}]}}]\n"
        "  if {$g != $q} {\n"
        f"    if {{$tries < {KEY_DEFER_MAX}}} {{\n"
        "      incr ::__zbdefer\n"
        f"      after time {KEY_DEFER_STEP} "
        "[list __key $s [expr {$tries + 1}]]\n"
        "      return\n"
        "    }\n"
        "    incr ::__zbforced\n"
        "  }\n"
        "  for {set i 0} {$i < $n} {incr i} {\n"
        "    set a [expr {$g + $i}]\n"
        f"    if {{$a >= {end}}} {{ incr a -{KEYBUF_SZ} }}\n"
        "    debug write memory $a [scan [string index $s $i] %c]\n"
        "  }\n"
        "  set p [expr {$g + $n}]\n"
        f"  if {{$p >= {end}}} {{ incr p -{KEYBUF_SZ} }}\n"
        f"  debug write memory {PUTPNT} [expr {{$p & 0xFF}}]\n"
        f"  debug write memory {PUTPNT + 1} [expr {{($p >> 8) & 0xFF}}]\n"
        "}\n")


# `reload STATE {commands}`: go back to a saved state, then run the commands. Not from the running machine's own timer (`after time`), where a
# loadstate throws away the machine whose timer is being served: the emulation pauses and openMSX's own loop does it.
RELOAD = "proc reload {state body} { set ::pause on; after realtime 0.001 \"loadstate $state; set ::pause off; $body\" }"


def run_to_end(cmd, out, timeout=120) -> str:
    """Run an openMSX command whose script writes its answers to the file `out` and the line @@END as the last one; return the text before @@END.

    openMSX sometimes ends by itself halfway, on GitHub's Linux only so far. Such a run has no result, so it is reported with its exit code
    and error text and done again, at most three times. A run that gets to its end counts as it is, whatever it says; one that hangs until `timeout` raises.
    The script can use `reload` (RELOAD)."""
    said = ""
    for attempt in (1, 2, 3, 4):
        if os.path.exists(out): os.remove(out)
        done = subprocess.run(omsx_preflight.guarded([*cmd, "-command", RELOAD]), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace", timeout=timeout)
        text = open(out, encoding="utf-8", errors="replace").read() if os.path.exists(out) else ""
        if "@@END" in text: return text.split("@@END")[0]
        errors = [x for x in done.stderr.splitlines() if x.strip() and not re.search("firmwareswitch|ALSA|sequencer", x)]
        said = f"openMSX ended early (exit code {done.returncode}, {len(text)} characters written): " + " | ".join(errors[-5:])[-600:]
        print(said + (" -- once more" if attempt < 4 else ""), file=sys.stderr, flush=True)
    raise RuntimeError(said)


def tcl_writes(body: str, addr: int) -> bool:
    """True if this Tcl `body` carries a memory write aimed at `addr`.

    The wire format belongs to the module that writes it
    (docs/archive/spec-probe-injsink.md §3.2). A host test asserting that `key_proc()`
    does not move GETPNT must know what a write to GETPNT looks like, and a test
    that restates that format is a file whose string literals compose an
    injector's vocabulary, which `make injector-check` classifies. Stating the
    format once, here, means such files name this predicate and need no
    exemption. It returns a bool because a string exported from this module would
    be a laundering channel (§2.2): a caller can concatenate it into the Tcl it
    hands to openMSX, whereas nothing can be composed out of a predicate.

    The address is a decimal literal in the Tcl this module generates. The
    detector is knifed by its caller: `tests/test_key_drain_guard.py` row R4
    scores it against `latch_check.OLD_KEY`, the frozen old body that does move
    GETPNT, so a gutted predicate reddens rather than passing everything."""
    return bool(re.search(rf"debug write memory\s+{addr}\b", body))


# --- emulated-time heartbeat (parallel-safety) -------------------------------
# openMSX runs `throttle off`, so the wall time to reach a scheduled `after time`
# capture varies with host CPU: a capture that is fine solo can miss a fixed wall
# deadline on a contended core and read as a `None` wedge
# (docs/archive/spec-probe-emutime-watchdog.md). The kill is therefore gated on emulated-time
# progress, not wall time.
#
# The heartbeat beats on a wall cadence (`after realtime`), not an emulated one: beats
# every N emulated seconds would arrive more than HB_STALL apart in wall time whenever
# emulation runs below N/HB_STALL realtime, and the watchdog would false-fire on a
# slow-but-advancing emulator. `after realtime` fires on the host clock while openMSX's
# event loop is alive and self-reschedules, so a stall (no beat for HB_STALL wall-s)
# means the loop is stuck: a frozen/crashed emulator, a guest that escaped the timeline
# and dropped every pending callback, or a starved host (see `_why_missing`). The
# capture+exit are emulated-time `after time` events fired by openMSX independent of
# guest code, so a guest infinite/reset loop still completes at emulated `t`.
#
# Every openMSX process reads and rewrites one shared `settings.xml`, the parallel
# battery's flake: a process starting while another is mid-rewrite reads a torn file,
# refuses to boot and exits 1 within 0 s wall:
#
#   Uncaught exception: Failed to parser settings file 'settings.xml':
#   systemID doesn't match (expected 'settings.dtd' got '')
#
# It showed as a single `<NO CAPTURE>` on a random row with no diagnostic line, because
# openMSX's stderr went to `DEVNULL`; `_why_missing` prints that sentence. So each run
# gets its own copy via `-setting <file>`, deleted with the run's other temp files;
# probe runs no longer write the user's openMSX settings. With no user settings file
# there is nothing to copy or tear, so the flag is omitted.
#
# A copy is a read: a plain `shutil.copyfile` still reads the shared source mid-rewrite
# and the run dies on its own torn copy (`Fatal error: Failed to parser settings file
# '/var/…/repl_XXXX.txt.settings.xml'`). So the source is read through `_settings_read`,
# which validates what it got as XML and retries briefly, because the tear lasts
# microseconds. If it never validates, the flag is omitted rather than handing openMSX a
# file that is certainly broken.
OMSX_SETTINGS = os.path.join(os.environ.get("OPENMSX_USER_DATA")
                             or os.path.expanduser("~/.openMSX/share"), "settings.xml")
SETTINGS_TRIES = 8

HB_WALL = 3.0            # WALL seconds between heartbeats (host clock, not emulated)
HB_STALL = 90.0          # wall seconds with no heartbeat at all -> declare a hang
HB_ABSCAP = 1800.0       # paranoia backstop (wall s); stall detection is primary


def _tcl(out_path: str, cases: list[tuple[str, list[str]]],
         boot: float, step: float, cap_gap: float,
         reset: tuple[str, ...], capture="screen",
         holds: list[tuple[int, int] | None] | None = None,
         hold_secs: float = 12.0, prologue: tuple[str, ...] = (),
         slots_out: list[tuple[int, str]] | None = None,
         hb_path: str | None = None, settle_n: int = 0,
         sentinel: tuple[int, int] | None = None,
         run_gap: float | None = None,
         sentinel_capture: bool = False,
         boot_lines: tuple[str, ...] = (),
         # Last and keyword-only in practice: placing `hold_lead` beside `hold_secs`
         # would shift every positional argument after it (tests/test_echo_oracle.py
         # passes `..., None, 12.0, (), slots_out` positionally).
         hold_lead: float | None = None,
         watch_values: tuple[tuple[int, int], ...] = (), early: bool = False) -> str:
    """Build the whole-batch Tcl timeline. Each scheduled action gets its own
    emulated-time slot spaced by `step`, so the previous chunk is fully consumed
    (CHGET drains KEYBUF into the line editor) before the next write overwrites
    it. Measured drained before 1794/1794 injections.

    `holds` (docs/archive/spec-basic-input-devices.md §8 phase C) optionally holds a
    key-matrix bit down while a case RUNs: one `(row, mask)`, a sequence of them
    for a multi-key combo (Ctrl-STOP is CTRL row 6 bit $02 plus STOP row 7 bit
    $10), or None per case, aligned with `cases`. KEYBUF injection bypasses the
    matrix, so a routine that scans it (STICK/STRIG via GTSTCK/GTTRIG, ON KEY /
    ON STRIG) reads idle no matter what the driver "types"; openMSX's
    `keymatrixdown`/`keymatrixup` drive the matrix directly. The key goes down
    after the case's last line (`RUN` in stored mode) and comes up `hold_secs`
    emulated seconds later, just before the capture, so the sampling loop sees it
    held for its whole span.

    `prologue` is raw Tcl run once, immediately, before the timeline is
    scheduled: the seam for `plug joyporta paddle` and friends. A merely plugged
    device already changes what the reference reports (PDL reads 128 for a
    paddle, PAD(0) reads -1 for an arkanoidpad) with no host input, which is the
    only source of teeth the PDL/PAD gate has: openMSX offers no mouse, so a
    value cannot be driven.

    `slots_out` (docs/archive/spec-probe-echo.md §3.2) collects one
    `(case_index, typed_text)` record per injection slot, in schedule order, and
    each such slot gets an `echo.<k>=` dump at ECHO_GAP into it. The comparison
    is therefore against what this function actually scheduled, not a
    reconstruction, which would have to re-derive the chunking and the `10 *`
    numbering and would agree with a bug in either."""
    # $ZEROBAS_RUN_GAP raises every case's RUN->capture budget, for the budget control
    # (docs/archive/spec-probe-budget.md). A suite whose rows are identical with and without it
    # had an adequate budget; a row that moves was being captured before the machine
    # finished. A reconstruction of a suite's cases in a separate driver would agree
    # with its own mistakes, so the switch acts on the real suite.
    #
    # It lives here, not in `_run_cases_impl`, because this is the one place the
    # schedule is built (`run_batch` walks past the `run_cases` entry point;
    # tests/test_capture_budget.py R4). It only ever raises: the schedule takes max(t,
    # t_run + run_gap), so a case that already asks for more is untouched and no capture
    # is pulled earlier. A test-harness switch, not a tunable: the runner never sets it.
    _rg = os.environ.get("ZEROBAS_RUN_GAP")
    if _rg:
        try:
            run_gap = max(run_gap or 0.0, float(_rg))
        except ValueError:
            sys.stderr.write(f"⚠️  ZEROBAS_RUN_GAP={_rg!r} is not a number; "
                             f"ignored\n")
    body: list[str] = []
    cap = _cap_expr(capture)
    echo = echo_guard_on() and slots_out is not None
    case_idx = 0
    pre: list[str] = []
    if sentinel_capture:
        # one "already captured" flag per case: the sentinel and the scheduled
        # fallback must not both emit a `case.N=` line: the host takes the last match,
        # so a late fallback would overwrite the sentinel's reading.
        pre += [f"set ::__cap({i}) 0" for i in range(len(cases))]

    def emit(t: float, s: str, step: float = step) -> float:
        """Schedule injection of one CR-terminated line `s` at/after time `t`;
        return the next free time. A line longer than the 40-byte KEYBUF cap is
        chunked into <=MAX_DIRECT pieces written with no CR until the last; the
        ROM line editor accumulates them into its own (~255-byte) buffer, so an
        arbitrarily long direct line works without a tokeniser or TXTTAB."""
        if is_wait(s):
            if early:
                body.append(f'after time {t:.1f} {{ set ::__hard [expr {{[machine_info time] + {float(s[len(WAIT_PREFIX):])}}}] }}')
            return t + float(s[len(WAIT_PREFIX):])   # advance the clock, type nothing
        if is_break(s):
            for row, mask in BREAK_KEYS:
                body.append(f'after time {t:.1f} {{ keymatrixdown {row} {mask} }}')
                t += 0.5
            t += BREAK_HOLD
            for row, mask in reversed(BREAK_KEYS):
                body.append(f'after time {t:.1f} {{ keymatrixup {row} {mask} }}')
                t += 0.5
            return t + step
        if len(s) > MAX_BUF:
            raise ValueError(f"line exceeds MSX line buffer (~{MAX_BUF}): "
                             f"{len(s)} chars {s!r}")

        def slot(t: float, proc: str, text: str) -> None:
            # remember when the last REAL injection was scheduled -- see
            # `last_inj` below; a trailing `@WAIT` must not move this.
            last_inj[0] = t
            if "\r" in text or "\x03" in text or text.endswith("\\"):
                # A line that carries a CR: a type-ahead burst, `RUN` + CR + a second
                # line that must wait in KEYBUF until the prompt asks again. A raw CR
                # does not survive the trip to openMSX (measured: `RUN\rPOKE...` arrived
                # as `RUNPOKE...`), so it travels as a placeholder and Tcl's own "\r"
                # escape makes the byte; the text stays braced, so no BASIC character is
                # ever interpreted. No existing caller passes a CR, so their Tcl is
                # unchanged.
                #
                # Ctrl-C ($03) travels the same way: AUTO's line entry is left only by a
                # break, and a type-ahead burst has to carry it.
                #
                # A text that ends on a backslash (`P\`, or a chunk MAX_DIRECT cut there) would
                # escape its own closing brace; its last backslash travels as a placeholder too.
                txt = text.replace("\r", "<CR>").replace("\x03", "<C3>")
                bs = ""
                if txt.endswith("\\"):
                    txt, bs = txt[:-1] + "<BS>", ' "<BS>" "\\\\"'
                body.append(f'after time {t:.1f} {{ {proc} '
                            f'[string map [list "<CR>" "\\r" "<C3>" "\\x03"{bs}] '
                            f'{{{txt}}}] }}')
            else:
                body.append(f'after time {t:.1f} {{ {proc} {{{text}}} }}')
            if echo:
                body.append(f'after time {t + ECHO_GAP * step:.2f} '
                            f'{{ __echo {len(slots_out)} }}')
                slots_out.append((case_idx, text))

        if len(s) <= MAX_DIRECT:
            slot(t, "__inj", s)
            return t + step
        chunks = [s[i:i + MAX_DIRECT] for i in range(0, len(s), MAX_DIRECT)]
        for k, ch in enumerate(chunks):
            # CR only on the last chunk; each chunk is its own slot, and each is
            # judged on its own -- the echo ACCUMULATES, so a chunk's text is a
            # substring of the stream whether or not the line has been submitted.
            slot(t, "__inj" if k == len(chunks) - 1 else "__key", ch)
            t += step
        return t

    # The emulated instant of the last real injection in the current case. It cannot be
    # derived as `t - step`: a case may end in a `@WAIT` (tape cases do), which advances
    # `t` by its own length, so `t - step` lands an arbitrary distance past the last
    # thing typed. Measured: with a trailing `@WAIT120` the sentinel watchpoint armed
    # 117.5 emulated seconds late, after the program had already written its marks, and
    # every timing came back None.
    last_inj = [boot]
    t = boot
    # Typed once at boot, before the first case: a disk in the drive at power-on gets
    # the date question on both references, and a case typed into it reads `Invalid
    # date`.
    for r in boot_lines:
        t = emit(t, r)
    for idx, (mode, lines) in enumerate(cases):
        # a reset line belongs to the case it precedes: a swallowed `NEW` leaks
        # the PREVIOUS case's variables into THIS one, so this one is the reading
        # that was spoiled and this one is what gets re-run.
        case_idx = idx
        for r in reset:                       # power-on-clean vars + DEFtbl + screen
            t = emit(t, r)
        if mode == "stored":
            for ln in [f"{10 * (i + 1)} {ln}" for i, ln in enumerate(lines)]:
                t = emit(t, ln, min(step, LINE_GAP))
            # Ask the machine what it actually stored, just before RUN
            # (docs/archive/spec-probe-delivery.md §3.2). Before RUN, so a case whose own
            # program calls NEW/CLEAR cannot erase the evidence; before the capture, so
            # a case that never reaches its reporting line is still attributable. A line
            # the screen editor rejected is simply absent from the chain, which is
            # exactly the reading needed.
            body.append(f'after time {max(boot, t - min(0.4, step / 5)):.2f} '
                        f'{{ puts $__f "prog.{idx}=[__lines {TXTTAB}]"; flush $__f }}')
            t = emit(t, "RUN")
        else:
            for k, ln in enumerate(lines):      # a numbered line is only stored; the last one may be what is tested
                stored = ln[:1].isdigit() and k < len(lines) - 1
                t = emit(t, ln, min(step, LINE_GAP) if stored else step)
        # Budget instrument (docs/archive/spec-probe-budget.md): sample the capture region
        # `settle_n` times across the gap between the last injected line (`RUN`, in
        # stored mode) and the capture, so the host can say when the machine actually
        # stopped changing it (the actual) against the scheduled capture (the budget).
        # Emitted only when asked; a `puts` callback is atomic w.r.t. the emulated CPU
        # and costs zero emulated time, so the sampled timeline is the un-sampled one
        # (the instrument's own gate compares captures with it on and off).
        # `run_at`/`cap_at` travel with the samples because a margin is meaningless
        # without both ends.
        #
        # t_run is the instant the last line was injected: `emit` has advanced `t` one
        # `step` past it and the capture is scheduled at `t`, so the window the budget
        # buys between RUN and capture is exactly `step`. (`cap_gap` is the gap after
        # the capture, i.e. inter-case spacing, and buys this case nothing.)
        t_run = last_inj[0]
        # `step` is the inter-line injection spacing that guarantees the previous chunk
        # was consumed (the drained-buffer property the injection scheme rests on);
        # `run_gap` is the separate RUN->capture completion budget, and the lines of a
        # stored program wait LINE_GAP at most. Keeping them apart
        # stops a phase that needs a long completion budget paying it on every typed
        # line: a graphics PAINT case would otherwise buy 6 slots x 90 = 540 emulated
        # seconds to cover one 46-second fill. Measured on a bounded PAINT case, capture
        # byte-identical: 2.9s -> 0.5s on the VG-8020, 1.9s -> 0.5s on zerobas, with no
        # budget tighter than its measured need.
        #
        # `run_gap` is a minimum and never pulls the capture earlier: a case may end in
        # an explicit `@WAIT`, which advances the clock on purpose so the readout is
        # taken after a long operation (tape rows). Assigning `t = t_run + run_gap`
        # outright would move such a case's capture from 45.5 back to 15.5, discarding
        # the wait.
        if run_gap is not None:
            t = max(t, t_run + run_gap)
        hold = holds[idx] if holds else None
        if hold:
            # Press at the RUN slot itself (t - step), not after it: the program starts
            # as soon as the line is consumed, so a press one full `step` later can land
            # after a short sampling loop has finished, which reads as an idle-vs-held
            # divergence between machines of different speed rather than as the timing
            # bug it is.
            #
            # One pair or a sequence of them, because Ctrl-STOP is two keys on different
            # matrix rows and a single `(row, mask)` cannot express it. Every key goes
            # down at the same emulated instant in the order given and comes up in the
            # reverse order (modifier pressed first, released last), as
            # basic_probe_stop_trap.py and basic_probe_key_trap.py's `shift_tap` do by
            # hand. Compatible by shape, not by a flag: a 2-tuple of ints is one key, a
            # sequence of pairs is a combo.
            keys = (tuple(hold) if isinstance(hold[0], (tuple, list))
                    else (tuple(hold),))
            # `hold_lead` moves the press after the `RUN`. The default below presses one
            # step early, which is right for a key the program samples, but the
            # reference's ROM flushes the type-ahead buffer while Ctrl-STOP is down, so
            # a press that early ate every injected line and the VG-8020 came back with
            # a blank screen. zerobas does not flush, so its side of the same run typed
            # and ran normally: an apparatus asymmetry that reads exactly like a
            # divergence. A positive `hold_lead` presses that many seconds after the RUN
            # slot, once the line has been consumed and the program is looping.
            down = (max(boot, t - step) + 0.3 if hold_lead is None
                    else t + hold_lead)
            # The release is at t + hold_secs, counted from the same t as the press's
            # lead, not from the press, so with a lead the key is down for hold_secs -
            # hold_lead (lead 0.5 + hold 1.0 / 2.0 gave 24 / 75 frames; hold 0.5 pressed
            # nothing, and hold 0.2 released before it pressed;
            # evidence/framelog_key.out). Gates are measured with this meaning
            # (iscntc, kwsweep, outdlp, screditor), so it is kept; the degenerate case,
            # a press that ends at or before it starts, is refused instead of handed
            # back as a plausible reading.
            if hold_lead is not None and hold_secs <= hold_lead:
                raise ValueError(f"hold_secs {hold_secs} <= hold_lead {hold_lead}: the key "
                                 f"would be down for {hold_secs - hold_lead:+.1f} s -- the "
                                 f"release is counted from the RUN slot, not from the press")
            for row, mask in keys:
                body.append(f'after time {down:.1f} '
                            f'{{ keymatrixdown {row} {mask} }}')
            t += hold_secs
            for row, mask in reversed(keys):
                body.append(f'after time {t:.1f} {{ keymatrixup {row} {mask} }}')
            t += 1.0
        if settle_n > 0 and t > t_run:
            # `settle_n` log-spaced samples over (t_run, t], the window the budget buys.
            # Each records the emulated instant and the capture region, so the host
            # finds the last sample at which the region still changed; everything after
            # it is margin.
            #
            # Log-spaced, not even: an even grid over a 90 s window samples first at
            # 2.25 s, but the operations these budgets are sized for finish far inside
            # that, so every sample came back identical and the readout printed "used
            # 2.25 s / 2.5%" for a circle draw and a text error alike, a reading of the
            # grid and not of the work. Log spacing puts the first sample at window/1000
            # and keeps ~3 decades of resolution where fast cases settle.
            for k in range(1, settle_n + 1):
                ts = t_run + (t - t_run) * 10.0 ** (-3.0 * (1 - k / settle_n))
                body.append(f'after time {ts:.3f} {{ puts $__f '
                            f'"settle.{idx}.{k}={ts:.3f},{cap}"; flush $__f }}')
            body.append(f'after time {t:.3f} {{ puts $__f '
                        f'"span.{idx}={t_run:.3f},{t:.3f}"; flush $__f }}')
        if sentinel is not None:
            # A program-driven emulated-time stopwatch (docs/archive/spec-probe-mark.md). `POKE
            # <addr>,<v>` from the case's own BASIC, watched here, logs the exact
            # emulated instant of each write. Mark before and after an operation and the
            # delta is its precise duration, on the black-box reference machines too,
            # because this watches emulated RAM and needs no ROM knowledge. On its own
            # it only reads the clock; `sentinel_capture` below moves the capture.
            # Emulated time is deterministic (measured bit-identical across repeats), so
            # it is the only basis on which a performance differential can be gated
            # without flaking.
            #
            # Arm it at the last injection, not at script start. Measured: created up
            # front it fired at emulated t=0.458 on both references, during their boot,
            # because they write this address while sizing/clearing RAM, so it timed the
            # boot instead of the program. Hunting for an address no ROM ever touches is
            # not a contract anyone can keep; arming after the program starts is, and it
            # makes the choice of address nearly free. (The value test stays as a second
            # filter.)
            s_addr, s_val = sentinel
            # `sentinel_capture` additionally captures when the program signals, turning
            # the scheduled capture below into a pure failure detector, so the budget
            # stops being a guess that fires whether or not the work finished.
            # `capture="screen"` is allowed with it; `_run_batch` carries the note and
            # the burden. Measured: byte-identical for VRAM captures (9/9); text
            # captures differ by exactly 2 characters on all three machines, the
            # `Ok`/`ZB` prompt, which the interpreter has not printed yet when the
            # program signals. A readout that strips the prompt is unaffected; one that
            # terminates at the prompt (`screen_tail`) may not be converted.
            grab = (f'      set ::__cap({idx}) 1\n'
                    f'      puts $__f "case.{idx}={cap}"\n'
                    f'      puts $__f "sentinel.{idx}=[machine_info time]"\n'
                    f'      flush $__f\n'
                    # Capturing early reclaims nothing unless the run also ends: the
                    # timeline still holds a scheduled exit at the far end. Only on the
                    # last case, since in a shared boot the later cases are scheduled at
                    # fixed times and would be aborted.
                    + (f'      close $__f\n      exit\n'
                       if idx == len(cases) - 1 else ''))
            body.append(
                f'after time {t_run:.3f} {{\n'
                f'  debug set_watchpoint write_mem {s_addr} {{}} {{\n'
                f'    puts $__f "mark.{idx}=[machine_info time],$::wp_last_value"\n'
                f'    flush $__f\n'
                + (f'    if {{$::wp_last_value == {s_val} && !$::__cap({idx})}} {{\n'
                   + grab + '    }\n' if sentinel_capture else '')
                + f'  }}\n'
                f'}}')
        # Extra value-filtered watches, e.g. CURLIN's high byte ($F41D) turning $FF =
        # "the program ended", which both machines publish. Armed at the RUN slot like
        # the sentinel (the boot writes these cells too) and filtered in Tcl on the
        # value, because an unfiltered CURLIN watch logs one line per executed program
        # line. Logged as `watch.<idx>.<addr>=<emulated time>,<value>`.
        for w_addr, w_val in watch_values:
            body.append(
                f'after time {t_run:.3f} {{ debug set_watchpoint write_mem {w_addr} '
                f'{{}} {{ if {{$::wp_last_value == {w_val}}} {{ puts $__f '
                f'"watch.{idx}.{w_addr}=[machine_info time],$::wp_last_value"; '
                f'flush $__f }} }} }}')
        if sentinel_capture:
            body.append(f'after time {t:.1f} {{ if {{!$::__cap({idx})}} {{ '
                        f'set ::__cap({idx}) 1; puts $__f "case.{idx}={cap}"; '
                        f'puts $__f "fallback.{idx}=[machine_info time]"; '
                        f'flush $__f }} }}')
        else:
            body.append(f'after time {t:.1f} {{ puts $__f "case.{idx}='
                        f'{cap}"; flush $__f }}')
        t += cap_gap
    # wall-cadence heartbeat (see HB_* above): __hb self-reschedules on the host clock,
    # so the watchdog's mtime updates every HB_WALL s unless openMSX itself is stuck,
    # whatever the emulation speed under contention.
    if hb_path:
        body.append("after realtime 0 __hb")
    body.append(f"after time {t:.1f} {{ close $__f; exit }}")
    # A redundant emulated-time safety-exit a margin past the real one. The primary exit
    # above is guest-independent (openMSX fires `after time` from its own scheduler, so
    # a BASIC/ROM infinite loop cannot suppress it), but if that callback were ever
    # dropped this bounds the run in emulated time regardless of host speed. Host
    # freezes (emulated clock stops) are caught by the wall-side stall watchdog.
    body.append(f"after time {t + 30.0:.1f} {{ catch {{close $__f}}; exit }}")
    return (
        "set throttle off\n"
        + "".join(f"{p}\n" for p in prologue)
        + f"set __f [open {{{out_path}}} w]\n"
        "proc __hex_v {a l} { binary scan [debug read_block VRAM $a $l] H* h;"
        " return $h }\n"
        "proc __hex_m {a l} { binary scan [debug read_block memory $a $l] H* h;"
        " return $h }\n"
        # __hex_vdp: the VDP's own registers R0..R7 (openMSX's `vdpreg`, the emulated
        # chip's state, no ROM byte). The BIOS's mode / screen entries were otherwise
        # compared only through their RAM shadows (RG0SAV..RG7SAV).
        "proc __hex_vdp {} { set h {}; for {set i 0} {$i < 8} {incr i} {"
        " append h [format %02x [vdpreg $i]] }; return $h }\n"
        # __file_hex: a host file as hex, the printer-log readout. A missing file is the
        # empty string, which is data ("the machine printed nothing"), not a failure: it
        # is the correct reading for `LLIST 30-20`.
        "proc __file_hex {p} {\n"
        "  if {[catch {set h [open $p rb]; set d [read $h]; close $h}]} { return {} }\n"
        "  binary scan $d H* x; return $x\n"
        "}\n"
        # __hex_mi: dereference a 2-byte LE pointer at $p, dump $l bytes from that base
        # as hex (e.g. TXTTAB $F676 -> the stored program).
        "proc __hex_mi {p l} {\n"
        "  set b [expr {[debug read memory $p] + 256*[debug read memory [expr {$p+1}]]}]\n"
        "  binary scan [debug read_block memory $b $l] H* h; return $h\n"
        "}\n"
        # __hex_line: dump the exact first stored program line: deref TXTTAB at $p to
        # the text base, read that line's link (its first 2 bytes = absolute address of
        # the next line), and return base..link (link+lineno+tokens+00). An empty
        # program (link <= base, i.e. the 00 00 end-marker) -> "" (rejected). The link
        # gives the line's precise extent, so an embedded 0x00 in a value byte never
        # truncates it (the crunch/tokenise probes need this).
        "proc __hex_line {p} {\n"
        "  set base [expr {[debug read memory $p] + 256*[debug read memory [expr {$p+1}]]}]\n"
        "  set link [expr {[debug read memory $base] + 256*[debug read memory [expr {$base+1}]]}]\n"
        "  if {$link <= $base} { return \"\" }\n"
        "  binary scan [debug read_block memory $base [expr {$link - $base}]] H* h; return $h\n"
        "}\n"
        # __lines: the stored program's line numbers, comma-joined, for the delivery
        # oracle (docs/archive/spec-probe-delivery.md §3.2). Walks the line-link chain from the
        # text base at $p; an empty program returns "". The 128-iteration cap and the
        # non-advancing-link break are so a corrupted chain cannot spin the emulator
        # instead of reporting.
        "proc __lines {p} {\n"
        "  set cur [expr {[debug read memory $p] + 256*[debug read memory [expr {$p+1}]]}]\n"
        "  set out {}\n"
        "  for {set i 0} {$i < 128} {incr i} {\n"
        "    set link [expr {[debug read memory $cur] + 256*[debug read memory [expr {$cur+1}]]}]\n"
        "    if {$link == 0} { break }\n"
        "    lappend out [expr {[debug read memory [expr {$cur+2}]] +"
        " 256*[debug read memory [expr {$cur+3}]]}]\n"
        "    if {$link <= $cur} { break }\n"
        "    set cur $link\n"
        "  }\n"
        "  return [join $out ,]\n"
        "}\n"
        # __echo: one injection slot's delivery evidence: the screen mode, the width of
        # the text window, and the SCREEN-0 name table (docs/archive/spec-probe-echo.md §3.2).
        # SCRMOD and LINLEN travel with the dump because both differ per machine and per
        # moment: the reference runs a 37-column window, zerobas a 39-column one, and a
        # case left in SCREEN 2 by an untrapped error makes this scrape read the pattern
        # generator table instead of text.
        #
        # `global __f` is load-bearing. Every other emission here is written from an
        # `after time` body, which runs in the global scope where `$__f` resolves;
        # inside a proc it does not, the proc errors, and openMSX drops the callback
        # without a word, so the guard reports nothing while its emission and call site
        # are both present (caught only by the cross-oracle disagreement check, §3.5).
        + (f"proc __echo {{k}} {{ global __f; puts $__f \"echo.$k="
           f"[debug read memory {SCRMOD}],[debug read memory {LINLEN}],"
           f"[__hex_v {SCR_ADDR} {SCR_LEN}]\"; flush $__f }}\n" if echo else "")
        + key_proc()
        # __inj: __key plus the submitting CR (appended here so a literal CR byte never
        # has to survive Tcl brace-quoting).
        + "proc __inj {s} { append s \"\\r\"; __key $s }\n"
        # __hb: rewrite the heartbeat file, then re-arm on the wall clock. The host
        # watchdog watches this file's mtime: a beat that stops arriving means the
        # emulator's event loop is stuck (a frozen/crashed emulator or a guest that
        # escaped the timeline and dropped its callbacks), and both must be killed.
        # Beating on `after realtime` (not `after time`) keeps the cadence on the host
        # clock, so a merely slow emulator still beats and is not killed. `catch` so a
        # transient write error never derails the run.
        + (f"proc __hb {{}} {{ catch {{set __h [open {{{hb_path}}} w];"
           f" puts $__h [machine_info time]; close $__h}};"
           f" after realtime {HB_WALL:g} __hb }}\n" if hb_path else "")
        + "".join(f"{p}\n" for p in pre)
        + "\n".join(_early(body) if early else body) + "\n")


BOOT_PER_CASE_JOBS = 1     # workers for a boot-per-case run_cases call (a caller may raise it)


def run_case(machine: str, mode: str, lines: list[str], **kw) -> str | None:
    """Boot `machine` and drive one case (`mode`, `lines`), returning its raw
    SCREEN-0 name-table string (or None on capture failure). The default entry
    point for one case: one boot per case = power-on-fresh vars + DEFtbl,
    matching the matrix-typing harness this replaces.

    It goes through the reference cache. It is run_cases' boot-per-case path for
    one case with reset=() (the same run_batch call), so it goes through
    run_cases and its refcache wrapper whenever run_cases takes every keyword it
    was given; otherwise it calls run_batch directly. Probes built on it
    (intarg, abort, play, sound, parts of error-trap) would otherwise boot the
    reference live on every battery."""
    import inspect
    if set(kw) <= set(inspect.signature(_run_cases_impl).parameters):
        return run_cases(machine, [(mode, lines)], batch=False, reset=(), **kw)[0]
    return run_batch(machine, [(mode, lines)], reset=(), **kw)[0]


def _settings_read() -> str | None:
    """The user's openMSX settings, read whole -- or None.

    A copy is a read, and the source is the contended file. Every openMSX
    rewrites `~/.openMSX/share/settings.xml` on exit, so reading it during a
    parallel battery can return a torn document; handing that to openMSX as a
    private `-setting` file just relocates the crash (measured: two flakes,
    naming the temp path). A torn read is a return value to check, not a rare
    event to hope past. `fromstring` is the exact test openMSX itself will
    apply, not a heuristic about the first and last line."""
    for _ in range(SETTINGS_TRIES):
        try:
            blob = open(OMSX_SETTINGS, encoding="utf-8", errors="strict").read()
        except OSError:
            return None                 # no settings file at all: nothing to tear
        try:
            if ElementTree.fromstring(blob).tag == "settings":
                return blob
        except ElementTree.ParseError:
            pass
        time.sleep(0.02)                # the tear lasts microseconds
    return None                         # never clean: omit the flag, as before


def _is_scratch(path: str) -> bool:
    """True when `path` already lives in scratch space: the project temp root, the
    per-battery temp tree, or the system temp directory. Such a file is some
    probe's own working copy, not a shared fixture or external material."""
    real = os.path.realpath(path)
    roots = {probe_tmp.ROOT, probe_tmp.BASE, tempfile.gettempdir(), "/tmp"}
    for r in roots:
        r = os.path.realpath(r)
        if real == r or real.startswith(r + os.sep):
            return True
    return False


def _own_copy(image: str | None, dest: str) -> str | None:
    """The path to mount for `image`: the image itself when it is already scratch
    (or does not exist, so openMSX reports it as before), else a fresh copy at
    `dest` that keeps the original's extension (openMSX picks a tape's format
    from it). The copy is made per launch, so every launch starts from the
    source's bytes, which is also what the reference cache keys on."""
    if not image or not os.path.isfile(image) or _is_scratch(image):
        return image
    dest += os.path.splitext(image)[1]
    shutil.copyfile(image, dest)
    return dest


def private_image(image: str, name: str | None = None) -> str:
    """A copy of `image` under this process's own scratch directory, for a probe
    that writes to a disk or tape and then reads back what it wrote (a later
    launch, or the file itself). Mount the returned path; it is scratch, so the
    launcher mounts it as it is and the writes stay visible in it. The source is
    never touched."""
    dest = probe_tmp.tmp(f"{os.getpid()}_{next(_PRIVATE_N)}_"
                         f"{name or os.path.basename(image)}")
    shutil.copyfile(image, dest)
    return dest


_PRIVATE_N = itertools.count()


def _rm(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _why_missing(machine: str, got: int, want: int, killer: str | None,
                 rc: int, elapsed: float, out_lines: int, err_path: str,
                 hb_emu: float | None = None,
                 hb_rate: float | None = None) -> str:
    """One line naming why a capture is missing: the evidence the run already held.

    `<NO CAPTURE>` is the same string for at least four events, and which one it
    was decides what to do next:

      stall     the heartbeat stopped. A host-clock deadline cannot tell a frozen
                emulator from a starved one, so this line reports the last
                emulated instant and its ratio to wall time; emulated time
                advancing means a contended host.
      abscap    the paranoia backstop -- the run was merely enormous.
      exit N    openMSX terminated on its own before its scheduled capture:
                a crash, a bad machine, a busy or missing disk image. Its own
                message is quoted, because it usually says exactly which.
      exit 0    openMSX ran to completion and the capture callback never fired
                -- the guest escaped the timeline, or the schedule is wrong.

    A case whose machine genuinely wedges looks, to `tools/run_gates.py`, exactly
    like a contention flake, and its retry turns it green and prints "FLAKE".
    Nothing else in the tree can tell those apart, so this line is what a red gate
    is read with."""
    tail = ""
    try:
        txt = open(err_path, errors="replace").read().strip()
        if txt:
            last = [l for l in txt.splitlines() if l.strip()][-3:]
            tail = "  emulator said: " + " | ".join(last)[:300]
    except OSError:
        pass
    if killer:
        cause = f"the {killer} watchdog killed it after {elapsed:.0f}s wall"
        if killer == "stall":
            # Report evidence, not an assertion. A host-clock deadline cannot know that
            # a stall is a frozen or crashed emulator and not a slow one: the heartbeat
            # lands on the host clock only if the process is scheduled, so the
            # dependency moved from emulation speed to process scheduling, and both fail
            # under host contention. Measured: two batteries at 3509s and longer against
            # a normal ~420s, 20 stall kills, runs that had written 1886, 90 and 88
            # lines before being declared frozen. A frozen emulator does not write 1886
            # lines.
            #
            # Classifying on a rate threshold ("emulated/wall > 0.02 means starved")
            # fails: 12.4 emulated seconds in 947 wall is 0.013x, plainly advancing and
            # plainly below the line, and the last beat's value cannot separate "froze
            # at 12.4s" from "starved at 12.4s"; only a delta can. A threshold invented
            # to look decisive is the same defect as an assertion. So state the fields
            # that bear on it and stop; `out_lines` is already in this message and is
            # the strongest liveness signal there is.
            emu = (f"last beat at emulated {hb_emu:.1f}s"
                   f" ({hb_emu / elapsed:.3f}x over the whole run)"
                   if hb_emu is not None and hb_emu == hb_emu and elapsed > 0
                   else "no emulated instant was recorded")
            # The rate over the final beat interval says what emulation was doing just
            # before it went quiet; the whole-run average cannot, because a fast boot
            # then a freeze averages to the same place as a slow crawl throughout.
            if hb_rate is None:
                rate = ("fewer than two beats arrived, so there is no final"
                        " interval to rate -- this run was killed during boot")
            elif hb_rate < 0.05:
                rate = (f"the final beat interval ran at {hb_rate:.3f}x realtime"
                        f" -- emulation was ALREADY CRAWLING when the beats"
                        f" stopped, which is what a STARVED host looks like")
            else:
                rate = (f"the final beat interval ran at {hb_rate:.3f}x realtime"
                        f" -- emulation was HEALTHY and then stopped, which is"
                        f" what a genuine freeze or crash looks like")
            cause += (f"  ({emu}; {rate}; a host-clock deadline CANNOT by itself"
                      f" separate a frozen emulator from one starved of CPU --"
                      f" read those figures and the line count below together,"
                      f" and check host load before calling this REAL)")
    elif rc:
        sig = f"signal {-rc}" if rc < 0 else f"exit {rc}"
        cause = (f"openMSX terminated ON ITS OWN ({sig}) after {elapsed:.0f}s "
                 f"wall, before its scheduled capture")
    else:
        cause = (f"openMSX exited CLEANLY (0) after {elapsed:.0f}s wall without "
                 f"writing the capture -- the callback never fired")
    return (f"omsx_repl: {want - got} of {want} capture(s) MISSING on {machine} "
            f"-- {cause}; the run wrote {out_lines} line(s).{tail}")


# When a machine's prompt is there, in emulated seconds, and what to type first; a machine that is not here has it before the default
# start of 8 s, in SCREEN 0. The Japanese machines start in SCREEN 1, which the screen capture does not read.
START = {"Philips_NMS_8250": (14.0, ()), "Sony_HB-F700P": (17.0, ()),
         "Panasonic_FS-A1WSX": (15.0, ("SCREEN 0:WIDTH 37",)), "Panasonic_FS-A1GT": (17.0, ("SCREEN 0:WIDTH 37",))}
START |= {f"zerobas_{m}_JP{d}": (8.0, ("SCREEN 0:WIDTH 37",)) for m in ("MSX2P", "MSXTR") for d in ("", "_DISK")}


def _run_batch(machine: str, cases: list[tuple[str, list[str]]], *,
               boot: float = 8.0, step: float = 2.5, cap_gap: float = 2.5,
               reset: tuple[str, ...] = (), capture="screen",
               holds: list[tuple[int, int] | None] | None = None,
               hold_secs: float = 12.0, hold_lead: float | None = None,
               prologue: tuple[str, ...] = (),
               timeout: float = 240.0, omsx: str | None = None,
               cart: str | None = None, diska: str | None = None,
               cassette: str | None = None,
               stall: float | None = None, abscap: float | None = None,
               settle_n: int = 0, settle_out: dict | None = None,
               sentinel: tuple[int, int] | None = None,
               run_gap: float | None = None, sentinel_capture: bool = False,
               watch_values: tuple[tuple[int, int], ...] = ()
               ) -> tuple[list[str | None], dict[int, list[int]], list]:
    """One boot, `cases` driven, returning `(captures, delivered, echo)` -- the
    raw engine. `delivered` maps a stored-mode case index to the line-number
    chain the machine actually held; `echo` is the echo verdict list, one entry
    per injection slot (empty when the guard is off). Callers go through
    `run_batch` (which verifies and refuses) or `run_cases` (which verifies and
    repairs).

    Boot `machine` once and drive `cases` (each `(mode, lines)`), returning one
    capture per case (or None where that case's capture is missing). `reset`
    injects the given lines before each case; on zerobas's build NEW/CLEAR do
    reset variables and the DEF table, so `reset=("NEW",)` is a valid cheap
    inter-case reset there. Prefer run_case unless a probe has validated its
    reset. mode "direct": inject each line verbatim (<=39 chars). mode "stored":
    `lines` are body statements; numbered 10/20/... + "RUN".

    `capture` selects what each case returns: "screen" (default) -> the raw
    SCREEN-0 name-table string (length SCR_LEN, non-print bytes -> space);
    ("mem_indirect", PTR, LEN) -> the LEN captured bytes as a lowercase hex string
    (dereferenced through the 2-byte LE pointer at PTR); ("stored_line", PTR) ->
    the first stored program line's exact bytes (link+lineno+tokens+00) as hex,
    "" when the program is empty (link == 00 00, i.e. the line was rejected on
    entry); it reads the line's link pointer for its precise extent so an
    embedded 0x00 never truncates it (the crunch/tokenise probes). The probe
    decodes a mem capture itself (e.g. floatlit's marker+trim, crunch's
    header-strip)."""
    if sentinel_capture:
        if sentinel is None:
            raise SystemExit("omsx_repl: sentinel_capture needs a sentinel")
        # `capture="screen"` is allowed with a sentinel. Measured: the sentinel fires
        # before the interpreter prints its `Ok`/`ZB` prompt and `screen_tail`
        # terminates at that prompt, so a raw text capture differs by exactly those 2
        # characters on all three machines. They are what every text readout already
        # throws away (basic_probe_graphics `_answer()`: "the trailing BASIC prompt /
        # 'Ok' / 'No RESUME' text (which differs per machine) is ignored", and `_points`
        # is built on it), so a capture taken before the prompt is the screen without
        # the machine-specific noise the readouts strip.
        #
        # The burden is on the probe: one adopting this for a screen capture must show
        # its own readout is prompt-independent, with a differential taken after
        # normalisation and a teeth control (evidence/sentinel_screen_diff.py@3934b4f4d).
        # Comparing raw screens will still differ by 2 characters, by construction, and
        # that is not a defect.
    binary = find_omsx(omsx)
    own = tempfile.mkdtemp(prefix="repl_")      # everything of this run; the temp root itself can hold thousands of names
    out = own + "/out.txt"
    tcl = out + ".tcl"
    hb = out + ".hb"                     # emulated-time heartbeat (parallel-safety)
    # Every temp name in this function is in the folder `own`, which goes
    # in the `finally` below, so a raise anywhere in between leaks nothing. One raises
    # by design: `omsx_preflight.guarded()` refuses a bad machine at the `Popen` call,
    # after the Tcl has been written. Sweep, do not enumerate: the same class as the
    # `zb_*` files `probe_tmp` exists for.
    try:
        ready, first = START.get(machine, (boot, ()))
        boot = max(boot, ready)
        slots: list[tuple[int, str]] = []
        early = settle_out is None and _may_be_early(machine, cases, prologue, holds, settle_n, sentinel, sentinel_capture, watch_values)
        # one openMSX for many cases (station.py), but not for a call that measures time (`settle_out` without a sentinel that captures);
        # from BASIC's first prompt when there is no disk that the machine's start could read
        shared = ((early or (settle_out is not None and sentinel_capture
                             and _may_be_early(machine, cases, prologue, holds, settle_n, sentinel, sentinel_capture, watch_values)))
                  and not (prologue or cart or cassette) and os.environ.get("ZEROBAS_STATION", "1") != "0" and not os.environ.get("ZEROBAS_EMU_SLOTS"))
        at_prompt = shared and not diska
        if at_prompt:
            boot = 0.1
        with open(tcl, "w") as f:
            f.write(_tcl(out, cases, boot, step, cap_gap, reset, capture,
                         holds, hold_secs, prologue, slots,
                         hold_lead=hold_lead, hb_path=hb,
                         settle_n=settle_n, sentinel=sentinel, run_gap=run_gap,
                         sentinel_capture=sentinel_capture,
                         watch_values=watch_values,
                         early=early,
                         boot_lines=(("",) if diska else ()) + first))
        for p in (out, hb):
            if os.path.exists(p):
                os.unlink(p)

        settings = out + ".settings.xml"    # see OMSX_SETTINGS: the parallel flake
        blob = _settings_read()
        if blob is None:
            settings = None
        else:
            with open(settings, "w") as sf:
                sf.write(blob)

        # openMSX writes a mounted image back (a disk on every write, a tape as
        # it records), so mounting a shared fixture or an external sample would
        # change it. Each launch therefore mounts its own copy under this run's
        # temp name, swept with the rest of `out*` below. An image that already
        # lives in scratch space is the caller's own copy and is mounted as it
        # is, so a probe that reads its image back keeps working; a probe that
        # needs the copy of a fixture takes it first with `private_image`.
        diska_mount = _own_copy(diska, out + ".diska")
        cassette_mount = _own_copy(cassette, out + ".cassette")

        cmd = [binary, "-machine", machine]
        if settings:
            cmd += ["-setting", settings]
        if cart:
            cmd += ["-cart", cart]
        if diska_mount:
            cmd += ["-diska", diska_mount]
        if cassette_mount:
            # The command-line form, which is not the same as the Tcl one. A tape
            # mounted from a `prologue` with `cassetteplayer <file>` is read by
            # zerobas's zerobas machine and by neither reference: VG-8020 and CF-3300,
            # `CLOAD` and `LOAD"CAS:"`, on a clean-room `.cas` and on a WAV zerobas
            # recorded itself, all silent (evidence/kwdrain_casoracle*.out). Every
            # cassette probe in this tree passes `-cassetteplayer` here instead; this is
            # the seam that lets a reference read the tape.
            cmd += ["-cassetteplayer", cassette_mount]
        cmd += ["-command", "set renderer none; set sound_driver null", "-script", tcl]

        # Keep openMSX's stderr and exit status, and spend both when (and only when) a
        # capture goes missing. `<NO CAPTURE>` is the same string for at least four
        # events: the stall watchdog fired, the abscap backstop fired, openMSX died on
        # its own, or the guest genuinely wedged. Flakes measured across six batteries
        # were each one `<NO CAPTURE>` with no diagnostic line, and the retry in
        # `tools/run_gates.py` turned every one green and printed "FLAKE"; a row that
        # wedges for a real reason is indistinguishable from that. See `_why_missing`.
        err = out + ".err"
        if shared:
            proc = station.start(binary, machine, settings, tcl, diska_mount, err, at_prompt)
        else:
            with open(err, "w") as ef:
                proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=ef,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        # Emulated-time watchdog (docs/archive/spec-probe-emutime-watchdog.md). openMSX runs
        # `throttle off`, so wall-time to reach a scheduled capture is
        # host-speed-dependent, and a fixed wall deadline SIGKILLs slow/contended (or
        # E-core) runs mid-timeline and reads as a `None` wedge. Instead, kill only when
        # the heartbeat file stops advancing for `stall` wall-seconds (a frozen/crashed
        # emulator, or a guest that escaped the scheduled timeline and dropped its
        # callbacks), never for merely running slow. A guest infinite loop / reset loop
        # can't hang the run: the capture+exit are openMSX `after time` events fired
        # from its own scheduler, independent of guest code. `abscap` is a generous
        # final backstop only. Env overrides: ZEROBAS_OMSX_STALL / ZEROBAS_OMSX_ABSCAP.
        stall_s = float(os.environ.get("ZEROBAS_OMSX_STALL", stall if stall is not None else HB_STALL))
        abscap_s = max(timeout, float(os.environ.get("ZEROBAS_OMSX_ABSCAP",
                                                     abscap if abscap is not None else HB_ABSCAP)))
        start = time.time()
        last_beat = now = start             # wall time of the most recent heartbeat
        last_mtime = None                   # (`now` pre-bound: the loop may not run)
        # Keep the last two beats, value and wall time. The last value alone cannot
        # separate "froze at 12.4s" from "starved at 12.4s"; two consecutive beats give
        # the instantaneous emulation rate just before the beats stopped:
        #
        #   ~1x then silence    -> the emulator was healthy and then stopped: a genuine
        #                          freeze or crash, and the kill is real.
        #   ~0.01x then silence -> it was already crawling: the host was starving it, and
        #                          the kill is contention, not a defect.
        #
        # The whole-run average already in the message cannot do this: it divides the
        # last instant by total wall.
        beats: list[tuple[float, float]] = []   # (emulated instant, wall time)
        while proc.poll() is None:
            try:                                 # wake at the exit, not up to 50 ms after it
                proc.wait(timeout=0.05)
            except subprocess.TimeoutExpired:
                pass
            now = time.time()
            try:
                m = os.path.getmtime(hb)
            except OSError:
                m = None
            if m is not None and m != last_mtime:
                last_mtime, last_beat = m, now
                try:
                    v = float(open(hb).read().strip() or "nan")
                except (OSError, ValueError):
                    v = float("nan")
                if v == v:                       # not NaN
                    beats.append((v, now))
                    del beats[:-2]               # only the last two are ever read
            if now - last_beat > stall_s or now - start > abscap_s:
                break
        timed_out = proc.poll() is None
        killer = None
        if timed_out:
            # Which watchdog. They mean different things (a stall is a frozen or crashed
            # emulator, an abscap a run that was merely far too long), and "killed"
            # alone tells the operator neither.
            killer = ("stall" if now - last_beat > stall_s else "abscap")
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        rc = proc.wait()
        elapsed = time.time() - start
        # The heartbeat file's content is `[machine_info time]`, the emulated instant of
        # the last beat; its mtime alone cannot separate a frozen emulator from a
        # starved one, which is the distinction the kill message goes on to draw. Read
        # it before unlinking.
        hb_emu = None
        if os.path.exists(hb):
            try:
                hb_emu = float(open(hb).read().strip() or "nan")
            except (OSError, ValueError):
                pass
            os.unlink(hb)
        # The instantaneous rate over the final beat interval, or None when fewer than
        # two beats ever arrived (a run killed during boot has no interval, and saying
        # so is better than dividing by zero).
        hb_rate = None
        if len(beats) == 2:
            d_emu, d_wall = beats[1][0] - beats[0][0], beats[1][1] - beats[0][1]
            if d_wall > 0:
                hb_rate = d_emu / d_wall

        caps: dict[int, str] = {}
        delivered: dict[int, list[int]] = {}
        echoes: dict[int, tuple[int, int, str]] = {}
        out_lines = 0                       # what the run did write, for _why_missing
        if os.path.exists(out):
            out_lines = sum(1 for _ in open(out))
            for ln in open(out):
                d = re.match(r"prog\.(\d+)=([\d,]*)$", ln.strip())
                if d:                              # what the machine stored
                    delivered[int(d.group(1))] = [
                        int(x) for x in d.group(2).split(",") if x]
                    continue
                if settle_out is not None:
                    s = re.match(r"settle\.(\d+)\.(\d+)=([\d.]+),([0-9a-f]*)$",
                                 ln.strip())
                    if s:                          # budget instrument: one sample
                        settle_out.setdefault("samples", {}).setdefault(
                            int(s.group(1)), []).append(
                                (float(s.group(3)), s.group(4)))
                        continue
                    sp = re.match(r"span\.(\d+)=([\d.]+),([\d.]+)$", ln.strip())
                    if sp:                         # the window the budget bought
                        settle_out.setdefault("span", {})[int(sp.group(1))] = (
                            float(sp.group(2)), float(sp.group(3)))
                        continue
                mk = re.match(r"mark\.(\d+)=([\d.]+),(\d+)$", ln.strip())
                if mk:      # (emulated instant, value) for every sentinel write
                    if settle_out is not None:
                        settle_out.setdefault("marks", {}).setdefault(
                            int(mk.group(1)), []).append(
                                (float(mk.group(2)), int(mk.group(3))))
                    continue
                wm = re.match(r"watch\.(\d+)\.(\d+)=([\d.]+),(\d+)$", ln.strip())
                if wm:      # a value-filtered extra watch fired
                    if settle_out is not None:
                        settle_out.setdefault("watch", {}).setdefault(
                            int(wm.group(1)), {}).setdefault(
                                int(wm.group(2)), []).append(
                                    (float(wm.group(3)), int(wm.group(4))))
                    continue
                fb = re.match(r"fallback\.(\d+)=([\d.]+)$", ln.strip())
                if fb:      # the sentinel did not fire; the budget captured instead
                    if settle_out is not None:
                        settle_out.setdefault("fallback", {})[int(fb.group(1))] = \
                            float(fb.group(2))
                    continue
                sn = re.match(r"sentinel\.(\d+)=([\d.]+)$", ln.strip())
                if sn:      # the case announced completion; emulated time it fired
                    if settle_out is not None:
                        settle_out.setdefault("sentinel", {})[int(sn.group(1))] = \
                            float(sn.group(2))
                    continue
                e = re.match(r"echo\.(\d+)=(\d+),(\d+),([0-9a-f]*)$", ln.strip())
                if e:                              # what the machine echoed
                    # decoded exactly as the `screen` capture is (non-print -> blank), so
                    # the comparison sees the same characters a probe's readout does. The
                    # cursor is a live cell in the name table and decodes to a blank on
                    # both machines.
                    raw = bytes.fromhex(e.group(4))
                    echoes[int(e.group(1))] = (
                        int(e.group(2)), int(e.group(3)),
                        "".join(chr(b) if 32 <= b < 127 else " " for b in raw),
                        # which blanks were live cells, for the one question the decoded
                        # text cannot answer.
                        frozenset(i for i, b in enumerate(raw) if not 32 <= b < 127))
                    continue
                m = re.match(r"case\.(\d+)=([0-9a-f]*)", ln.strip())
                # An empty capture is data, not a missing one. `__hex_line` returns ""
                # for an empty program, i.e. "the line was refused on entry", a
                # behaviour a probe has to be able to read. Dropping it here would
                # collapse that into the None a probe also gets when the machine never
                # reached the capture at all (a wedge). Callers that fold both together
                # (`if not raw`) are unaffected.
                if m:
                    if capture == "screen":
                        data = bytes.fromhex(m.group(2))
                        caps[int(m.group(1))] = "".join(
                            chr(b) if 32 <= b < 127 else " " for b in data)
                    else:                      # mem capture: hand back the raw hex
                        caps[int(m.group(1))] = m.group(2)
        if len(caps) < len(cases):
            why = _why_missing(machine, len(caps), len(cases), killer, rc, elapsed,
                               out_lines, err, hb_emu, hb_rate)
            if timed_out and not caps:
                raise SystemExit(why)
            sys.stderr.write(why + "\n")
        return ([caps.get(i) for i in range(len(cases))], delivered,
                echo_verdicts(slots, echoes))
    finally:
        shutil.rmtree(own, ignore_errors=True)


# --- the stored-program delivery oracle --------------------------------------
# docs/archive/spec-probe-delivery.md. A batched case whose program the machine did not store as
# typed has produced no reading. Two graphics-acceptance reds were one case that lost
# `10 ON ERROR GOTO 40` (its ERR then went untrapped, leaving the machine in SCREEN 2,
# whose zeroed pattern table the SCREEN-0 scrape reads as 960 blanks) and one that lost
# its `PRINT"ZK"` line (falling through into the handler, which printed the previous
# case's ERR). Both looked like semantics on both sides.


def expected_lines(mode: str, lines: list[str]) -> list[int] | None:
    """The line-number chain `_tcl` types for a case, or None when the case has
    no stored program to interrogate (`direct` mode, an unguarded class, §9.3)."""
    return [10 * (i + 1) for i in range(len(lines))] if mode == "stored" else None


def mis_delivered(cases, delivered: dict[int, list[int]]) -> list[tuple[int, list, list]]:
    """`(index, typed, stored)` for every case whose stored program differs from
    what was typed. A case with no chain at all is deliberately not flagged: the
    absent chain means the machine never reached the check (a wedge or a
    timeout), which the caller already sees as a None capture, and flagging it
    would turn one apparatus failure into a storm of re-runs that measure the
    same wedge."""
    bad = []
    for i, (mode, lines) in enumerate(cases):
        want = expected_lines(mode, lines)
        got = delivered.get(i)
        if want is not None and got is not None and got != want:
            bad.append((i, want, got))
    return bad


def _delivery_note(machine: str, cases, i: int, want, got) -> str:
    """Name the cause and the remedy, not just the symptom: a message that only
    says "case 22 differs" is the kind that gets an `except: pass` wrapped round
    it."""
    lines = cases[i][1]
    missing = sorted(set(want) - set(got))
    return (f"MIS-DELIVERED case {i} on {machine}: typed "
            f"{','.join(map(str, want))}, machine stored "
            f"{','.join(map(str, got)) or '<none>'}"
            f" -- line(s) {missing or 'n/a'} never entered "
            f"(the screen editor rejected a mangled echo). Body: {lines!r}")


# --- the per-injection echo oracle ----------------------------------
# docs/archive/spec-probe-echo.md. The stored-program oracle above covers `mode="stored"` only.
# The same race mangles a `direct`-mode line (measured: phase O re-expressed in direct
# mode, byte-identical injections on byte-identical slots, mangles the same case 22 on
# the same line), and there it reads as a value. So every injected line is also checked
# against what the machine echoed.


def screen_stream(txt: str, linlen: int) -> str | None:
    """One capture as a contiguous text stream, so a wrapped echo is a plain
    substring. None when the screen carries no text at all.

    Neither the margin nor the width may be hard-coded; the machines disagree on
    both (spec §2.1): `Philips_VG_8020` indents every row by 2 and runs a
    37-column window, `zerobas_MSX1_EU_DISK` indents by 1 and runs 39. A row
    is `[margin][linlen columns][pad]` and a line too long for the window resumes
    at the margin of the next row, so slicing each row to the window and
    concatenating rejoins what wrapping split. The margin is measured per
    capture: the narrowest indent on the screen, which the prompt row always
    supplies (basic_probe_lnblank.py's method). `linlen` is read from the
    machine."""
    rows = [txt[r * COLS:(r + 1) * COLS] for r in range(ROWS)]
    live = [r for r in rows if r.strip()]
    if not live or not 1 <= linlen <= COLS:
        return None
    margin = min(len(r) - len(r.lstrip(" ")) for r in live)
    return "".join(r[margin:margin + linlen] for r in rows)


def echo_verdicts(slots: list[tuple[int, str]],
                  echoes: dict[int, tuple[int, int, str]]) -> list[tuple]:
    """`(slot, case_index, typed, verdict)` per injection slot. Verdicts:

       OK             the typed text is in the screen's text stream
       MANGLED        it is not, the screen only gained, and a proper suffix of
                      the typed text is on it -- a truncated echo
       BLIND/mode     SCRMOD != 0 -- this scrape is not looking at the text plane
       BLIND/rewrote  the screen lost content, so the echo may have been erased
                      rather than never written
       BLIND/noecho   nothing resembling a truncated echo is on the screen
       BLIND/cursor   the line is on screen but for one cell a live (non-printing)
                      byte holds -- the cursor standing on the echo, not a swallow
       NODUMP         no dump arrived for this slot

    A MANGLED verdict carries its own control, because "the typed text is absent"
    alone was measured producing false positives on the corpus:

      * a payload that clears the screen (`CLS`, `SCREEN n`, a `RUN` whose
        program does either) erases its own echo; every case is preceded by a
        `CLS` reset, so a bare absence test would flag every case.
      * a payload whose output scrolls its own echo off the top (`linemax` types a
        254-character line and then `LIST`s it) ends with more rows than before,
        so a row-count growth test cannot see it.
      * a payload that clears and then prints (`WIDTH 40:CLS:PRINT "AB";CHR$(35)`
        leaves `AB#` and `Ok`; the previous screen held only `Ok` and the
        reference's function-key row, which come back after a clear), so a
        "nothing was lost" test cannot see it either.

    So the positive evidence comes from the mechanism, not the shape of the
    screen. The race swallows a prefix of the injected line, exactly as many
    characters as the preceding injection occupied, its CR included (measured at
    4, 8, 9, 14 and 16, spec §2.5), so what the machine echoes is a proper suffix
    of what was typed: `10 ON ERROR GOTO 40` echoes as `N ERROR GOTO 40`. A wiped
    echo leaves no such suffix; a truncated one always does. MANGLED therefore
    needs all three: the typed text absent, the screen having lost nothing (so
    the echo was not erased or scrolled away), and a proper suffix of it present
    (so an echo was written, just not this line's). Anything less refuses.

    Named blind spots: a mangled `CLS`, `SCREEN n`, or `RUN` whose program
    clears, a mangled line on a screen that scrolls, and a mangle that swallows
    the line entire (no suffix survives) are invisible here. The stored-program
    oracle is the second opinion for the stored-mode half (spec §5); the rest is
    a stated coverage limit.

    A blind slot also destroys the baseline, so the slot after it is blind too:
    with no trustworthy previous screen there is nothing to compare against, and
    guessing would manufacture the false positive this function exists to avoid."""
    out: list[tuple] = []
    prev: list[str] | None = None
    for k, (case_idx, typed) in enumerate(slots):
        got = echoes.get(k)
        if got is None:
            out.append((k, case_idx, typed, "NODUMP", []))
            prev = None
            continue
        if any(not 0x20 <= ord(c) < 0x7F for c in typed):
            # A payload the screen cannot spell back. `lnblank` types `2\t0 REMX`; the
            # ROM renders that tab as cursor movement, so the screen holds blanks where
            # the character was and the typed text can never be a substring of it. The
            # capture decodes every byte outside 0x20..0x7E to a blank for the same
            # reason, so neither side of the comparison can represent one. The zero-red
            # control caught this: the guard fired on the reference, which mis-delivers
            # nothing, so it was measuring something other than the race. Refusing keeps
            # the baseline: the screen is perfectly readable, it is this payload that
            # cannot be checked, so the next slot is judged normally.
            out.append((k, case_idx, typed, "BLIND/unprintable", []))
            prev = [r for r in (got[2][i * COLS:(i + 1) * COLS].strip()
                                for i in range(ROWS)) if r]
            continue
        scrmod, linlen, txt = got[:3]
        live = got[3] if len(got) > 3 else frozenset()
        if scrmod != 0:
            # a mode change makes the screens incomparable across this slot, not merely
            # unreadable at it, so the baseline goes too.
            out.append((k, case_idx, typed, "BLIND/mode", []))
            prev = None
            continue
        stream = screen_stream(txt, linlen)
        rows = [r for r in (txt[i * COLS:(i + 1) * COLS].strip()
                            for i in range(ROWS)) if r]
        if stream is not None and typed in stream:
            verdict = "OK"          # positive evidence; it needs no baseline
        elif (stream is None or prev is None
                or any(r not in stream for r in prev)):
            verdict = "BLIND/rewrote"
        elif echoed_suffix(typed, stream) is None:
            verdict = "BLIND/noecho"
        elif _covered_by_live_cell(typed, txt, linlen, live):
            verdict = "BLIND/cursor"
        else:
            verdict = "MANGLED"
        out.append((k, case_idx, typed, verdict, rows))
        prev = rows
    return out


def _covered_by_live_cell(typed: str, txt: str, linlen: int, live) -> bool:
    """True when `typed` is on the screen except for one character whose cell
    holds a non-printing byte: the cursor, standing on the echo.

    Measured false positive: input-devices-acceptance phase C holds a cursor key
    for 8 s across a sampling RUN. When the program ends, the key's auto-repeat
    walks the cursor up the screen, and the dump caught it on column 0 of the
    `RUN` row: `RUN` decoded as ` UN`, a proper suffix with the screen having
    lost nothing -- all three of MANGLED's conditions, on a line that was
    delivered whole. At the capture the same row read `RUN` and the cursor ($FF)
    stood at the top (evidence/upcase_cell_probe.py@a5bdd1314 -> upcase_cell_new.out). A
    swallowed head leaves a blank where the text was; a cursor leaves a live
    cell, and only the raw byte tells them apart, so the parser keeps which cells
    were live."""
    if not live:
        return False
    marked = "".join("\x7f" if i in live else c for i, c in enumerate(txt))
    stream = screen_stream(marked, linlen)
    if stream is None:
        return False
    return any(typed[:j] + "\x7f" + typed[j + 1:] in stream for j in range(len(typed)))


# The shortest suffix worth believing. A 1-character suffix matches almost any screen by
# chance (`Ok`, the reference's function-key row and the case's own output are all in
# the stream) and would buy a false positive for nothing.
MIN_ECHO_SUFFIX = 2


def echoed_suffix(typed: str, stream: str) -> str | None:
    """The longest proper suffix of `typed` that is on the screen, or None.

    Longest, not any: it names how many characters were swallowed, which is the
    measurable quantity the mechanism predicts (spec §2.5: the count equals the
    length of the preceding injection including its CR). Reporting the shortest
    match would throw that away."""
    for cut in range(1, len(typed) - MIN_ECHO_SUFFIX + 1):
        if typed[cut:] in stream:
            return typed[cut:]
    return None


# --- the scrape was pointed at the wrong plane ----------------------
# `BLIND/mode` is a positive reading, not a blind spot: the echo oracle read SCRMOD out
# of the machine's own RAM and found it non-zero, so this scrape is not looking at the
# text plane. `mis_echoed` below counts only MANGLED, correctly (a blind slot is a
# refusal to judge), so these readings are dropped there. Measured: `National_CF-3000`
# booted without the `SCREEN 0` this module's 40-column scrape assumes returned
# `['BLIND/mode', 'BLIND/mode', 'BLIND/mode']`, `mis_echoed() == []`, a capture of the
# SCREEN-1 pattern generator table read as text, and `probe_refcache.storable()` said
# True.
#
# The predicate is `BLIND/mode` specifically, not "all blind": a probe that CLSes early
# legitimately produces `BLIND/rewrote` for every slot, and refusing on that would
# redden correct runs. It refuses to cache, not to run: the readings are still returned
# and printed (an early refusal once buried two real divergences), they just never
# become permanent.
_LAST_SCRAPE_INVALID: str | None = None


def scrape_invalid(echo: list[tuple]) -> str | None:
    """A one-line reason iff every judged slot says the scrape was off-plane."""
    verdicts = [v for _, _, _, v, _ in echo]
    if len(verdicts) >= 2 and all(v == "BLIND/mode" for v in verdicts):
        return (f"all {len(verdicts)} echo slots read BLIND/mode (SCRMOD != 0): "
                f"the capture is not the text plane")
    return None


def mis_echoed(echo: list[tuple]) -> list[tuple[int, int, str, list]]:
    """`(case_index, slot, typed, screen_rows)` for every injection the machine
    did not echo as typed. Only MANGLED counts: a BLIND slot is a refusal to
    judge, not a finding, and treating it as one would re-run most of every
    suite."""
    return [(c, k, t, rows) for k, c, t, v, rows in echo if v == "MANGLED"]


def _echo_note(machine: str, cases, case_idx: int, slot: int, typed: str,
               rows: list[str]) -> str:
    """Carries the screen, because the first question anyone asks of this message
    is "is it real?", and answering it otherwise means re-deriving the probe's
    matrix by hand. What the machine echoed instead is the evidence:
    `ZBN ERROR GOTO 40` under a typed `10 ON ERROR GOTO 40` is the fault,
    whereas a screen that simply does not hold the line is a hint that this
    oracle has found a new blind spot rather than a new mangle."""
    body = cases[case_idx][1] if case_idx < len(cases) else "?"
    suffix = next((s for r in rows
                   for s in [echoed_suffix(typed, r)] if s), None)
    lost = f"{len(typed) - len(suffix)} leading char(s)" if suffix else "its head"
    return (f"MIS-ECHOED case {case_idx} on {machine} (slot {slot}): typed "
            f"{typed!r}, machine echoed {suffix!r} -- {lost} swallowed, and the "
            f"screen lost nothing, so no clear or scroll erased them. The line "
            f"was delivered mangled (docs/archive/spec-probe-echo.md). Body: {body!r}\n"
            f"            screen: {rows!r}")


def _oracle_disagreement(machine: str, bad_stored, bad_echo) -> str | None:
    """The two oracles are the only check each other has (spec §3.5). They are
    independent (one walks the line-link chain from TXTTAB, the other reads the
    screen), so where both can see, they must agree. A self-contained batch of
    identical cases does not reproduce the race (predecessor content moves the
    alignment, docs/archive/spec-probe-delivery.md §8.4), so there is no frozen positive
    control that would not go silent the day a ROM change shifted it; this
    agreement check fires exactly when the race does, whatever provoked it."""
    s, e = {b[0] for b in bad_stored}, {b[0] for b in bad_echo}
    if s == e:
        return None
    return (f"omsx_repl: ORACLES DISAGREE on {machine}: stored-program oracle "
            f"flags {sorted(s) or '{}'}, echo oracle flags {sorted(e) or '{}'}. "
            f"Both repairs still run. Cases only one oracle sees are EXPECTED "
            f"where the other is structurally blind (spec §5): direct mode and "
            f"`RUN` are echo-only; a case typed in SCREEN 2, and any line whose "
            f"own execution clears the screen, are stored-only.\n")


def run_batch(machine: str, cases: list[tuple[str, list[str]]], *,
              verify_delivery: bool = True, **kw) -> list[str | None]:
    """`_run_batch` plus the delivery verdict. This path has no repair to fall
    back on: it is the boot-per-case path itself (`run_case`, and `run_cases`
    with batch=False), the one measured immune. So a mis-delivery here is an
    apparatus failure and is raised, never returned as a value. A guard that
    cannot judge must say so.

    `verify_delivery=False` opts out of both oracles, for a probe that
    deliberately drives line entry to refusal. No probe needs it today (spec
    §3.4)."""
    provenance.stamp([machine])
    caps, delivered, echo = _run_batch(machine, cases, **kw)
    global _LAST_SCRAPE_INVALID
    _LAST_SCRAPE_INVALID = scrape_invalid(echo) if verify_delivery else None
    bad = mis_delivered(cases, delivered) if verify_delivery else []
    bad_echo = mis_echoed(echo) if verify_delivery else []
    if bad or bad_echo:
        raise SystemExit(
            "omsx_repl: APPARATUS FAILURE -- boot-per-case delivery was mangled; "
            "nothing was measured.\n  "
            + "\n  ".join([_delivery_note(machine, cases, *b) for b in bad]
                          + [_echo_note(machine, cases, *b) for b in bad_echo]))
    return caps


# Machines whose preflight has already passed in this process (see run_cases).
_PREFLIGHTED: set = set()


def _kwcover_log(machine, cases):
    """With $ZEROBAS_KWCOVER set, append every line this call types to that file,
    tagged with the suite ($ZEROBAS_KWCOVER_TAG, set by the Makefile recipe) and
    the case label. The keyword-coverage question (which of the 159 keywords the
    collected battery actually runs) cannot be answered by scanning the probes'
    Python strings for BASIC: heuristics scored English prose and Z80 assembly as
    BASIC. The only honest source for what the battery runs is the battery
    running, and this is the one function it all goes through. Costs nothing when
    the variable is unset.
    """
    path = os.environ.get("ZEROBAS_KWCOVER")
    if not path:
        return
    tag = os.environ.get("ZEROBAS_KWCOVER_TAG", "?")
    try:
        with open(path, "a", encoding="utf-8") as fh:
            for label, lines in cases:
                for ln in lines:
                    fh.write(f"{tag}\t{machine}\t{label}\t{ln}\n")
    except OSError:
        pass                        # a capture that cannot write must not break a gate


def _error_in_a_worker(f):
    """In a worker of a multiprocessing.Pool a SystemExit ends the worker without an answer, and the pool then waits for ever. There it becomes
    a RuntimeError, which the pool hands to the script."""
    @functools.wraps(f)
    def call(*args, **kw):
        try:
            return f(*args, **kw)
        except SystemExit as e:
            if multiprocessing.parent_process() is None:
                raise
            raise RuntimeError(f"stopped in a worker: {e}") from e
    return call


@_error_in_a_worker
def run_cases(machine: str, cases: list[tuple[str, list[str]]], **kw):
    """Reference-cache wrapper around `_run_cases_impl` (the real body, below).

    One chokepoint, not 200 call sites. Every probe in the tree reaches the
    emulator through this function, so the cache is installed here rather than in
    a helper each caller must remember to use, the same reasoning that put the
    temp root in one `tempfile.tempdir` assignment instead of a wrapper 140 sites
    had to call.

    The parameters are normalised through the impl's own signature with defaults
    applied, so a caller that omits `boot=8.0` keys identically to one that
    passes it. (Getting that wrong would only ever cause a miss, never a wrong
    hit, but a cache that misses on equivalent calls is not worth having.)
    """
    provenance.stamp([machine])
    _kwcover_log(machine, cases)
    # $ZB_BATCH forces a mode, for the batch-conversion control. `batch=False` is passed
    # by 35 of the tree's 60 emulator probes and dominates the battery (strparen went 35
    # s -> 5 s on the flip), but a wrongly batched suite makes one case's capture a
    # whole log and every later delta silently wrong, so a conversion must be proved by
    # running the suite both ways and diffing its rows. That works because `reset`
    # applies in both modes (see the `if not batch:` branch of `_run_cases_impl`);
    # otherwise forcing the other mode would produce a third behaviour. A test-harness
    # switch, not a tunable: the runner never sets it, and `evidence/batchcheck.py@3934b4f4d` is
    # its only consumer.
    import inspect
    bound = inspect.signature(_run_cases_impl).bind(machine, cases, **kw)
    bound.apply_defaults()
    # Record the matrix size, because forcing `batch=True` on a one-case list batches
    # nothing: probes that loop in Python and call this once per case compare two
    # identical runs and look convertible (the 1.0x "speedup" is the only tell).
    # `evidence/batchcheck.py@3934b4f4d` reads this to refuse that verdict.
    _stat = os.environ.get("ZB_BATCH_STAT")
    if _stat:
        try:
            with open(_stat, "a") as _fh:
                _fh.write(f"{len(cases)}\n")
        except OSError:
            pass
    _force = os.environ.get("ZB_BATCH")
    if _force in ("0", "1"):
        want = (_force == "1")
        bound.arguments["batch"] = want
        kw = dict(kw); kw["batch"] = want
    args = dict(bound.arguments)
    args.pop("machine"); args.pop("cases")
    settle = args.pop("settle_out", None)

    # Recorded reference answers (probes/lib/recorded.py): a reference machine is
    # recorded into, or replayed from, tests/recorded/; zerobas is always booted.
    import recorded
    if recorded.mode() and recorded.is_reference(machine, args.get("cart")):
        return recorded.run(machine, cases, args, settle,
                            lambda: _run_cases_impl(machine, cases, **kw))

    try:
        import probe_refcache as rc
    except Exception:
        rc = None
    if rc is None or not rc.ENABLED:
        return _run_cases_impl(machine, cases, **kw)
    # Under ZEROBAS_REFCACHE=refs (what the battery runs) a zerobas machine (by its ROM
    # bytes, then its name) is measured live, never loaded, never stored.
    if rc.subject_bypass(machine, [args.get("cart")]):
        return _run_cases_impl(machine, cases, **kw)
    # A call that writes a side file the caller reads back (a recorded tape, a printer
    # log read from disk) cannot be replayed: a hit would hand back the screen without
    # the file.
    if rc.side_output(args):
        return _run_cases_impl(machine, cases, **kw)

    key = rc.key_for(machine, cases, args)
    cached, settle_cached = rc.load(key)
    # All-or-nothing: `cached` covers the whole call or none of it, so a batched matrix
    # is never re-composed (see the module header).
    servable = (cached is not None and len(cached) == len(cases)
                and (settle is None or settle_cached is not None))
    if servable and not rc.VERIFY:
        # The staleness guard lives on the hit path. `omsx_preflight.guarded()` is
        # applied at the `Popen` call inside `_run_cases_impl`, so it only runs when the
        # emulator launches, and a served hit returns before that. Without a guard here
        # the refcache silently disables it: with a warm store and a ROM that no longer
        # matches its sources (a failed `make machines` leaves the previous ROM in
        # place, so the cache's ROM-identity key is unchanged), a probe prints a
        # complete, plausible table and says nothing.
        #
        # It sits on the hit path and not at the `run_cases` entry for cost, not safety:
        # a miss goes on to Popen, which is already guarded, so an entry check buys no
        # extra cover and adds a `make -q` to every one of the thousands of run_cases
        # calls a batched probe makes (~20 s per battery). The emulator tier forces
        # ZEROBAS_REFCACHE=0 and never takes this branch, so placement cannot affect it
        # (docs/archive/spec-basic-numstr.md §5.1).
        #
        # Memoised per process: within one process the ROM is fixed, and a knife runner
        # rebuilds between probe invocations, each a fresh process.
        # the hard stop: in `refs` mode a zerobas reading is never served
        rc.refuse_subject_hit(machine, [args.get("cart")])
        if machine not in _PREFLIGHTED:
            omsx_preflight.preflight(machine)
            _PREFLIGHTED.add(machine)
        rc.STATS["hit"] += 1
        if settle is not None:
            # give the caller EXACTLY the dict it would have got, plus the flag
            # that says these instants were replayed rather than measured now
            settle.clear()
            settle.update(settle_cached)
            settle["replayed"] = True
            # which kind of machine was replayed, so probe_signal's marker can say "N
            # REFERENCE, 0 zerobas" rather than just "N"
            settle["replayed_subject"] = rc.is_subject(machine, [args.get("cart")])
            rc.STATS["replayed"] += 1
        # a disk the run wrote; only into a scratch image, as a live run only writes
        # there (a stored entry from before fixtures were copied would otherwise write
        # into the fixture)
        rc.replay_media({k: v for k, v in rc.load_media(key).items()
                         if _is_scratch(args.get(k) or "")}, args)
        return cached

    _media0 = rc.media_snapshot(args)
    result = _run_cases_impl(machine, cases, **kw)
    if rc.VERIFY and cached is not None and len(cached) == len(cases):
        if cached == result:
            rc.STATS["verify_ok"] += 1
        else:
            rc.STATS["verify_bad"] += 1
            bad = [i for i, (a, b) in enumerate(zip(cached, result)) if a != b]
            sys.stderr.write(
                f"🔴 refcache VERIFY MISMATCH on {machine}: case(s) {bad} differ "
                f"between the stored reading and a fresh one. The store is WRONG "
                f"or the machine moved; key {key[:12]}\n")
    else:
        rc.STATS["miss"] += 1
    # never freeze an off-plane scrape into the cache.
    if _LAST_SCRAPE_INVALID:
        sys.stderr.write(
            f"🔴 omsx_repl: NOT CACHING {machine} -- {_LAST_SCRAPE_INVALID}. "
            f"The readings below are returned as measured, but they are a scrape "
            f"of the wrong VRAM plane, not the text screen. A stock MSX1 boots "
            f"SCREEN 1; this module's scrape assumes SCREEN 0 (40 cols at "
            f"{SCR_ADDR:#06x}), so a machine whose `reset` does not put it there "
            f"reads the pattern generator table as if it were text.\n")
    else:
        rc.store(key, result, machine, settle=settle,
                 media=rc.media_changes(_media0))
    return result


def _run_cases_impl(machine: str, cases: list[tuple[str, list[str]]], *,
              batch: bool = True, reset: tuple[str, ...] = ("CLS",),
              capture="screen",
              holds: list[tuple[int, int] | None] | None = None,
              hold_secs: float = 12.0, hold_lead: float | None = None,
              prologue: tuple[str, ...] = (),
              boot: float = 8.0, step: float = 2.5, cap_gap: float = 2.5,
              timeout: float | None = None, omsx: str | None = None,
              cart: str | None = None, diska: str | None = None,
              cassette: str | None = None,
              verify_delivery: bool = True,
              run_gap: float | None = None,
              sentinel: tuple[int, int] | None = None,
              sentinel_capture: bool = False,
              settle_out: dict | None = None,
              watch_values: tuple[tuple[int, int], ...] = ()) -> list[str | None]:
    """Deliver `cases` (each `(mode, lines)`) and return one raw SCREEN-0 string
    per case, aligned with `cases`. The default entry point for a whole probe
    matrix; it picks the delivery granularity:

      batch=True (default): one boot for the whole matrix, `reset` injected
        before each case (see run_batch). This amortises the ~0.5s openMSX boot
        across every case -> ~20x faster than boot-per-case on a large matrix.
        Safe because NEW/CLEAR reset variables + DEFtbl on zerobas's build
        (`omsx_repl --selftest` reports "batching AVAILABLE"). Pick `reset` per
        matrix: ("CLS",) when no case sets a variable; ("NEW", "CLS") when cases
        assign typed vars / DEF defaults that must not leak between cases.

      batch=False: boot-per-case -- each case gets power-on-fresh variables and a
        default DEFtbl, and `reset` is applied to each. The isolation escape
        hatch: when a batched case looks wrong, re-run with --boot-per-case to
        rule out inter-case leakage vs a real divergence.

    `timeout` defaults to a generous cap that scales with the matrix size; the
    batch self-terminates via `exit`, so this is only a safety net.

    `prologue` is raw Tcl run once before the timeline (see `_tcl`). It applies to
    the whole batch, so a matrix that needs several device configurations runs one
    `run_cases` call per configuration.

    `verify_delivery` (default True) checks every stored-mode case's program
    against what was typed and re-runs a mangled one boot-per-case, announcing it
    on stderr. Set it False only for a probe that deliberately drives line entry
    to refusal.

    `run_gap` is the RUN->capture budget; `cap_gap` is not. A case's capture
    fires `run_gap` past its `RUN` when one is given and `step` past it
    otherwise, and `cap_gap`, the gap after the capture, never moves it
    (docs/archive/spec-probe-budget.md §1, pinned by tests/test_capture_budget.py). So a
    case whose program needs longer than `step` needs `run_gap`; raising `cap_gap`
    only delays the next case and the scheduled exit. A capture taken too early
    looks like a defect, not a timeout: a half-drawn screen reads as a hang or a
    silent abort when the program has not reached its later `PRINT`s yet.
    """
    kw = dict(boot=boot, step=step, cap_gap=cap_gap, capture=capture,
              hold_secs=hold_secs, hold_lead=hold_lead, prologue=prologue,
              omsx=omsx, cart=cart, diska=diska, cassette=cassette, run_gap=run_gap,
              sentinel=sentinel, sentinel_capture=sentinel_capture)
    if watch_values:
        kw["watch_values"] = watch_values
    if settle_out is not None:
        kw["settle_out"] = settle_out
    to_single = timeout if timeout is not None else 240.0
    if not batch:
        # The caller's `reset` applies in both modes. If it applied only when batched,
        # every boot-per-case probe would prepend its own reset to each case body, and a
        # generic "run it both ways" control would be impossible: forcing the other mode
        # from outside would produce a third behaviour. Safe because every reset in the
        # tree is idempotent (only NEW / CLS / SCREEN 0 / blank lines): a probe that
        # already prepends its own now runs it twice, which costs a little emulated time
        # and changes nothing observable.
        #
        # Each boot gets its own `settle_out`, merged back under the case's true index.
        # Every per-case entry in it (`marks`, `watch`, `samples`, `span`) is keyed by
        # the case's index within its own boot, always 0 here, so a shared dict would
        # pile every case's readings under key 0 and kwtime's boot-per-case groups would
        # time nothing past a one-row group. A single-case call is unchanged (0 stays
        # 0).
        so = kw.pop("settle_out", None)

        def one_case(i):
            one: dict | None = {} if so is not None else None
            cap = run_batch(machine, [cases[i]], reset=reset, timeout=to_single,
                            holds=[holds[i]] if holds else None,
                            verify_delivery=verify_delivery,
                            **(dict(kw, settle_out=one) if one is not None else kw))[0]
            return cap, one
        # The boots of a boot-per-case call are independent, so a caller may run them on
        # a small pool (BOOT_PER_CASE_JOBS, default 1 = one after another). Results and
        # each case's settle_out are merged back in case order, so nothing downstream
        # can tell.
        if BOOT_PER_CASE_JOBS > 1 and len(cases) > 1:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=BOOT_PER_CASE_JOBS) as ex:
                got = list(ex.map(one_case, range(len(cases))))
        else:
            got = [one_case(i) for i in range(len(cases))]
        out = []
        for i, (cap, one) in enumerate(got):
            out.append(cap)
            for name, per_case in (one or {}).items():
                if isinstance(per_case, dict):
                    for k0, v in per_case.items():
                        so.setdefault(name, {})[i + k0] = v
                else:
                    so[name] = per_case
        return out

    # scale the safety-net timeout with the emulated timeline length
    to = timeout if timeout is not None else max(240.0, 1.5 * len(cases) + 120.0)
    if holds:                           # a held case adds hold_secs+1 to the timeline
        to += (hold_secs + 1.0) * sum(1 for h in holds if h)
    caps, delivered, echo = _run_batch(machine, cases, reset=reset, holds=holds,
                                       timeout=to, **kw)
    # (docs/archive/spec-probe-delivery.md §3.3 and docs/archive/spec-probe-echo.md §3.4): a batched
    # case the machine did not store as typed, or did not echo as typed, produced no
    # reading. Re-run that case alone, on the boot-per-case path measured immune to the
    # race, and say so, because a matrix that genuinely depends on batch context would
    # answer differently on the repair path and the operator has to be able to see it.
    global _LAST_SCRAPE_INVALID
    _LAST_SCRAPE_INVALID = scrape_invalid(echo) if verify_delivery else None
    bad_stored = mis_delivered(cases, delivered) if verify_delivery else []
    bad_echo = mis_echoed(echo) if verify_delivery else []
    notes = ([(i, _delivery_note(machine, cases, i, want, got))
              for i, want, got in bad_stored]
             + [(b[0], _echo_note(machine, cases, *b)) for b in bad_echo])
    if verify_delivery:
        dis = _oracle_disagreement(machine, bad_stored, bad_echo)
        if dis:
            sys.stderr.write(dis)
    # one re-run per case however many lines of it were mangled, and however many
    # oracles saw it: the repair is a fresh boot of the whole case either way.
    for i in sorted({i for i, _ in notes}):
        for _, note in [n for n in notes if n[0] == i]:
            sys.stderr.write("omsx_repl: " + note + "\n")
        sys.stderr.write("            -> re-running that case boot-per-case\n")
        caps[i] = run_batch(machine, [cases[i]], reset=(), timeout=to_single,
                            holds=[holds[i]] if holds else None,
                            verify_delivery=verify_delivery, **kw)[0]
    return caps


def run_differential(ref_machine: str, zb_machine: str,
                     specs: list[tuple[str, list[str]]], compare, *,
                     batch: bool = True, reset: tuple[str, ...] = ("CLS",),
                     isolate: frozenset[int] | set[int] = frozenset(),
                     **kw) -> tuple[list[bool], list[str | None], list[str | None]]:
    """Deliver `specs` (each `(mode, lines)`) to both the reference and zerobas
    machines and return `(verdicts, ref_raws, zb_raws)`, all aligned with `specs`.

    Batched by default (one boot per machine, `reset` between cases -> ~20x). Two
    mechanisms make batching as trustworthy as boot-per-case:

      * `isolate` -- indices of cases known to wedge the interpreter (a
        tokeniser-derail literal like `1e10#` leaves a stray token that spins the
        machine so no `reset` recovers it, and every follower in that shared boot
        captures garbage). Isolated cases skip the batch and run boot-per-case, so
        they never get a chance to poison the batch. Pre-declaring the handful the
        matrix already knows about keeps the batch clean and full-speed.
      * self-heal -- after the batch, `compare(i, ref_raw, zb_raw) -> bool` judges
        each case, and any case that does not agree is re-run boot-per-case on both
        machines and re-judged, its isolated raws replacing the batched ones. This
        catches an undeclared wedger's fallout (its poisoned followers re-run
        clean) and guarantees the final verdicts equal a full boot-per-case run.

    So a clean matrix re-runs nothing (full batch speed); a declared wedger costs
    one boot-per-case pair; an undeclared wedger self-heals at the price of
    re-running the tail it poisoned (add it to `isolate` to reclaim that speed).
    `batch=False` forces boot-per-case throughout (the isolation escape hatch)."""
    provenance.stamp([ref_machine, zb_machine])
    n = len(specs)
    ref_raws: list[str | None] = [None] * n
    zb_raws: list[str | None] = [None] * n

    if batch:
        bidx = [i for i in range(n) if i not in isolate]
        if bidx:
            rb = run_cases(ref_machine, [specs[i] for i in bidx], batch=True,
                           reset=reset, **kw)
            zbb = run_cases(zb_machine, [specs[i] for i in bidx], batch=True,
                            reset=reset, **kw)
            for j, i in enumerate(bidx):
                ref_raws[i], zb_raws[i] = rb[j], zbb[j]
        iso = [i for i in range(n) if i in isolate]
    else:
        iso = list(range(n))            # boot-per-case for everything
    if iso:
        ri = run_cases(ref_machine, [specs[i] for i in iso], batch=False, **kw)
        zi = run_cases(zb_machine, [specs[i] for i in iso], batch=False, **kw)
        for j, i in enumerate(iso):
            ref_raws[i], zb_raws[i] = ri[j], zi[j]

    verdicts = [compare(i, ref_raws[i], zb_raws[i]) for i in range(n)]
    if batch:
        fails = [i for i, ok in enumerate(verdicts) if not ok and i not in isolate]
        if fails:
            r2 = run_cases(ref_machine, [specs[i] for i in fails], batch=False, **kw)
            z2 = run_cases(zb_machine, [specs[i] for i in fails], batch=False, **kw)
            for j, i in enumerate(fails):
                ref_raws[i], zb_raws[i] = r2[j], z2[j]
                verdicts[i] = compare(i, ref_raws[i], zb_raws[i])
    return verdicts, ref_raws, zb_raws


# --- reusable span/tail extraction (the `[...]` bracket convention) ----------
# Machine-agnostic: the reference closes each command with 'Ok', zerobas with a bare 'ZB'
# prompt on a line of its own, so echo matching is ends-with and both prompt shapes
# terminate a tail. Every probe that has to find the end of a command's output goes through
# the PROMPTS tuple (zerobas's prompt is 'ZB').
PROMPTS = ("Ok", "ZB")
# The ZB prompt opens a fresh line (basic/repl.asm) and ends its own row, so the echo
# starts at column 0 of the next, as on the reference, `Ok` apart. On both sides a row
# equal to a prompt is the prompt and an echo row carries no prefix. Stripping a leading
# prompt is harmless (nothing matches); the two echo guards that anchored on `"ZB" +
# line` (diskbasic chancost/lof) anchor on `""`, like the reference.

def result_span(raw: str | None, why: dict | None = None) -> str | None:
    """Text between the last '[' and the following ']' (the printed value).
    None if the ']' never printed (statement aborted before the PRINT).

    `None` means four different things and a caller cannot tell them apart:
    nothing captured, no '[' anywhere, a '[' with no ']', and (in
    `result_span_after_echo`) no echo row to search after. A payload that prints
    no brackets therefore reads `None` on every side, and sides that all failed
    compare equal and report "agrees" (basic_probe_lnblank.py's `dir-print` once
    sat in that state). A sentinel that also means "no reading" is not a
    measurement.

    So pass a `why` dict to get the diagnosis. It is the same out-parameter idiom
    as `settle_out`, and the same cure as `_why_missing`: the evidence was always
    there. Callers that pass nothing are unaffected; the return contract is
    unchanged.
    """
    if raw is None:
        if why is not None:
            why["reason"] = "no capture at all (the run produced no screen)"
        return None
    i = raw.rfind("[")
    if i < 0:
        if why is not None:
            why["reason"] = ("no '[' anywhere in the searched text -- either the "
                             "statement aborted before its PRINT, or THE PAYLOAD "
                             "HAS NO BRACKETS AND CAN NEVER PRODUCE A READING")
        return None
    j = raw.find("]", i)
    if j < 0:
        if why is not None:
            why["reason"] = "a '[' with no ']' after it -- aborted mid-PRINT"
        return None
    if why is not None:
        why["reason"] = "ok"
    return raw[i + 1:j]


def _echo_idx(rows: list[str], cmdline: str) -> int | None:
    key = cmdline.strip()
    idx = None
    for i, r in enumerate(rows):
        if r == key or r.endswith(key):
            idx = i  # keep the LAST occurrence
    return idx


def screen_tail(raw: str | None, cmdline: str) -> str | None:
    """Rows between the echoed command and the closing prompt, right-stripped,
    '|'-joined -- pins error text + abort-vs-continue shape. None if no echo."""
    if raw is None:
        return None
    rows = [raw[r * COLS:(r + 1) * COLS].strip() for r in range(ROWS)]
    idx = _echo_idx(rows, cmdline)
    if idx is None:
        return None
    out: list[str] = []
    for r in rows[idx + 1:]:
        if r in PROMPTS:
            break
        out.append(r)
    while out and out[-1] == "":
        out.pop()
    return "|".join(out)


def result_span_after_echo(raw: str | None, cmdline: str,
                           why: dict | None = None) -> str | None:
    """Like result_span but restricted to rows after the echoed command line, so
    an aborted case's echoed '[' is not misread as printed output. None if the
    echo row can't be found. `why` as in result_span, with one more reason only
    this function can give."""
    if raw is None:
        if why is not None:
            why["reason"] = "no capture at all (the run produced no screen)"
        return None
    rows = [raw[r * COLS:(r + 1) * COLS] for r in range(ROWS)]
    idx = _echo_idx([r.strip() for r in rows], cmdline)
    if idx is None:
        if why is not None:
            why["reason"] = (f"the echo row for {cmdline.strip()!r} was never "
                             f"found, so there is no 'after' to search -- an "
                             f"INSTRUMENT result, not a machine one")
        return None
    return result_span("".join(rows[idx + 1:]), why)


# --- self-test: earn trust by reproduction + fix the batching-safety boundary -
# Reproduction cases, each run boot-per-case (run_case), so power-on-fresh state;
# expectations are hand-verified against MSX-BASIC. Covers: a direct value, an abort
# shape, a stored FOR/NEXT (the resume path), and a long line expressed as a split
# stored program (the KEYBUF 40-byte-cap workaround).
_REPRO = [
    # (label, mode, lines, kind, expect)  kind: value|abort
    ("direct.add",   "direct", ['PRINT"[";1+1;"]"'],                 "value", " 2 "),
    ("direct.abort", "direct", ['A%="X":PRINT"[";1;"]"'],            "abort", None),
    ("stored.fornext", "stored",
        ["FOR I=1 TO 3:NEXT", 'PRINT"[";I;"]"'],                     "value", " 4 "),
    ("stored.split", "stored",
        ["A=1:A%=2:A!=3:A#=4", 'PRINT"[";A;A%;A!;A#;"]"'],           "value", " 4  2  3  4 "),
    # a 44-char DIRECT line (no top-level ':', unsplittable) -> exercises the
    # chunked KEYBUF injection; 1.5-1.5=0 is false so ELSE runs -> prints [y].
    ("direct.long", "direct",
        ['IF 1.5-1.5 THEN PRINT"[n]" ELSE PRINT"[y]"'],             "value", "y"),
]


def _isolation_ok(machine: str, **kw) -> bool:
    """Informational: can multiple cases share one boot? True iff a variable set
    in case 0 is gone (unset -> 0) in case 1 after the reset. When True,
    run_batch multi-case is safe for shared-state matrices."""
    scr = run_batch(machine, [("direct", ['B%=5:PRINT"[";B%;"]"']),
                              ("direct", ['PRINT"[";B%;"]"'])],
                    reset=("NEW", "CLS"), **kw)
    return result_span(scr[1]) == " 0 "


def _selftest(machine: str, omsx: str | None = None,
              cart: str | None = None, diska: str | None = None) -> int:
    kw = dict(omsx=omsx, cart=cart, diska=diska)
    ok = True
    print(f"=== omsx_repl self-test on {machine} ===")
    for label, mode, lines, kind, expect in _REPRO:
        raw = run_case(machine, mode, lines, **kw)
        if kind == "value":
            span = result_span(raw)
            good = span == expect
            print(f"  {'PASS' if good else 'FAIL'}  {label:<16} "
                  f"[{span}] (want [{expect}])")
        else:
            span = result_span_after_echo(raw, lines[-1])
            tail = screen_tail(raw, lines[-1])
            good = span is None and bool(tail)
            print(f"  {'PASS' if good else 'FAIL'}  {label:<16} "
                  f"abort span={span!r} tail={tail!r}")
        ok = ok and good
    iso = _isolation_ok(machine, **kw)
    print(f"--- multi-case batching {'AVAILABLE' if iso else 'UNSAFE'} on this "
          f"build (NEW/CLEAR var-reset {'works' if iso else 'is broken'}); "
          f"{'run_batch ok' if iso else 'use run_case (boot-per-case)'} ---")
    print(f"=== {'ALL PASS' if ok else 'SOME FAILED'} ===")
    return 0 if ok else 1


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", metavar="MACHINE",
                    help="run the reproduction + isolation self-test on MACHINE")
    ap.add_argument("--omsx", help="path to openmsx binary")
    ap.add_argument("--cart", help="cartridge ROM to insert")
    ap.add_argument("--diska", help="disk image for drive A")
    args = ap.parse_args()
    if args.selftest:
        return _selftest(args.selftest, omsx=args.omsx, cart=args.cart, diska=args.diska)
    ap.error("nothing to do; pass --selftest MACHINE (this module is imported by probes)")


if __name__ == "__main__":
    raise SystemExit(main())
