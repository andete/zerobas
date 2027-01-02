#!/usr/bin/env python3
r"""kwtime — the T2/T5 row type: each keyword's test program, timed on both sides.

Rulings (TODO §"WHAT PROVES A RUNG?"):
  T2  "reasonable time" = the keyword's test program completes within 10x the
      VG-8020's time.
  T5  "on-par speed"    = track the ratio, set no bar yet: the ratio is shown
      and never ticked.
Both rungs are one measurement, zerobas / VG-8020 for the same program, with
completion as the watchdog. `tools/tier_table.py` reads the pin this probe
writes (`build/kwtime.json`) and joins it with kwsweep's.

The clock is the program-written mark (docs/archive/spec-probe-mark.md), not `TIME`.
`TIME` counts 1/50 s, so a short row would be a ratio of two small integers;
the mark reads the emulated instant of a RAM write, which is deterministic
(measured bit-identical across two runs) and needs no ROM knowledge on either
machine. Nothing is quantised, so there is no "too short to time" rule. A short
row is dominated by the marks' own cost (an empty program measured 1.3 ms ref /
3.3 ms zb), and the report says so per row.

A mark must not move the row's own line numbers: 34 plain rows name a line
(`GOTO 40`, `ON ERROR GOTO 20`, `RESTORE 50`) in the 10/20/30 numbering the
harness gives a stored program. So the case is typed with explicit numbers
(kwsweep's `RESPOND:` shape), the start mark on line 5 (before 10) and the end
mark one line past the row's last.
The row's text is not changed either, which is why this is a separate suite and
not a mark added to kwsweep's rows: a mark is BASIC text, and a row whose
reading is an address (`VARPTR`, `FRE`) would move by the mark's length
(spec-probe-mark.md rule 3).

Status of a row:
  OK          both sides reach the end mark; zb/ref <= 10
  SLOW        both reach it; zb/ref > 10                       -> T2 not proven
  HANG        the reference reaches it and zerobas does not     -> T2 not proven
  UNTIMEABLE  neither reaches it -- the row ENDs, errors or RUNs away before its
              last line, so this shape cannot time it; not a verdict on speed
  REF-ONLY-MISSING  zerobas reaches it and the reference does not -- no ratio
A `CLS` precedes the start mark: without it a batched run's accumulated screen
makes `PRINT` scroll, and zerobas's scroll is slower. Measured: batched deltas
drifted +1.7..3.4 ms from boot-per-case without the `CLS`, and with it they agree
to within one interrupt's service time (~0.25 ms).

    python3 probes/basic/basic_probe_kwtime.py [--zb-machine M] [--only KEYS]
    python3 probes/basic/basic_probe_kwtime.py --negative   # live NEGATIVE control
    python3 probes/basic/basic_probe_kwtime.py --selftest   # pure arms, no emulator

Exit: 0 measured (SLOW/HANG rows are findings, reported, not gate failures --
they feed the sheet); 2 the instrument could not measure (degenerate run, ROM
changed mid-run, a row that writes the mark values).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
sys.path[:0] = [os.path.join(_ROOT, "probes", "lib"), _HERE]

import probe_tmp  # noqa: F401,E402  -- one temp root for every tempfile user
import omsx_repl  # noqa: E402
import basic_probe_kwsweep as kw  # noqa: E402
sys.path.insert(0, os.path.join(_ROOT, "tools"))
import tier_table  # noqa: E402  -- stmt_subject: which keyword a row is ABOUT
import re  # noqa: E402

REF = "Philips_VG_8020"
MARK_ADDR = 0xE000
START, END = 201, 202        # values no kwsweep row writes (peek_b writes 66 here)
BAR = 10.0                   # T2 bar: zb/ref within 10x
PIN = os.path.join(_ROOT, "build", "kwtime.json")
# The rows that have read OK, tracked: a row in it that reads SLOW or HANG fails the run. The pin above is an
# untracked build file and the tier sheet counts per keyword (a keyword keeps T2 while any of its rows is OK), so
# neither notices one row getting slower; this does. A full run adds the rows that read OK and drops the rows the
# sweep no longer has; taking a row out on purpose is an edit of this file.
RATCHET = os.path.join(_ROOT, "tests", "kwtime-ok.txt")
RATCHET_HEAD = ("# kwtime's ratchet: the rows that have read OK (zb/ref within the T2 bar). One row key per line.\n"
                "# probes/basic/basic_probe_kwtime.py writes it after a full run (rows that read OK are added, rows\n"
                "# the sweep no longer has are dropped) and fails when a row listed here reads SLOW or HANG.\n")
# A degenerate run is refused, not pinned: a boot that went wrong times nothing on
# either side, and a pin of zero OK rows would read as "no keyword completes in
# reasonable time" on the sheet.
REF_FLOOR = 100
# The disk rows are timed against the CF-3300: the VG-8020 has no drive, so a disk
# verb has no time there. The CF-3300 is the reference kwsweep already scores
# those rows against (disk-only cells take it; the RAM rung prefers the VG-8020).
# Its boot is ~6 s longer than the VG's (kwsweep's MACH_BOOT).
DISK_REF = "National_CF-3300"
DISK_REF_BOOT = 14.0
# The rigs a row may carry alone and still be timed. kwtime reads RAM marks,
# never the artefact, so a rig only has to be present: the printer plugged, a
# blank tape in the deck. `tape` (CLOAD) needs the type-ahead end mark: the load
# replaces the program, and the mark waiting in KEYBUF runs when the prompt comes
# back. `hold`/`plug` rows are not here yet.
TIMEABLE_RIGS = {("disk",): "disk", ("printer",): "printer", ("tapew",): "tapew",
                 # `log` is a printer whose output is logged; kwtime reads marks, so
                 # a plugged printer is all it needs. `disk`+`printer` (LFILES) gets
                 # its own group against the CF-3300.
                 ("log",): "printer", ("disk", "printer"): "diskprinter",
                 ("tape",): "tape",
                 # AUTO's rows boot per case (it leaves the machine in line entry);
                 # their burst leaves AUTO with a Ctrl-C (ta_tail)
                 ("boot",): "boot"}
GROUP_RIGS = {"diskprinter": ("disk", "printer")}
# A row whose timed work is a restart: `runkw_b` ends its first pass in `RUN`,
# which re-runs the case's own START-mark line; delta() would take that second
# START as the next case's and refuse the END. The row declares how many.
RESTARTS = {"runkw_b": 1}
MARK_LITERALS = [f"{a},{v}" for a in ("&HE000", "-8192") for v in (START, END)]


# T5 = the keyword alone. Each row gets a twin with every top-level statement
# that carries the row's keyword deleted (see twin_bodies); a row's whole program
# is T2, the keyword alone is T5:
# T5 = (zb row - zb twin) / (ref row - ref twin).
# For a function (`ABS` inside `PRINT`) the carrying statement is the whole PRINT,
# so the reading includes that statement's own cost: it is the keyword's statement
# alone, and the sheet says so.
# Control: `SCREEN2:SCREEN0` is 552 ms on the VG-8020 and 167 ms here, so the PAINT
# row reads 0.47 while PAINT alone measured 1.76.
NOISE = 0.0005            # 2x one interrupt's service time (~0.25 ms, measured)
# A relative floor too, because the absolute one was calibrated on short rows.
# Measured with the interrupt-synced start: whole rows agree batch vs alone within
# 0.2%, but a no-op `WIDTH` costs a few ms of an 800-2200 ms row, so its
# keyword-alone ratio is a ratio of two noise-sized differences (widthkw_c read
# 3.93 batched, 3.32 alone). A difference must clear 1% of its own row on each
# side (5x the measured row jitter) or the reading is `~`.
NOISE_REL = 0.01
# A bound on the ratio itself: each difference clearing the floor is not enough,
# because a ratio of two differences carries both sides' jitter, NOISE/dr +
# NOISE/dz relative. Measured on one pin, 24 of 198 readings were wider than
# +-25 % (vpoke: dr 0.84 ms, dz 0.71 ms, +-130 %). Such a reading is `~`, as below
# the floor.
T5_UNC = 0.25
_KWSET = None


def row_keyword(crunch, note):
    """The keyword a row is about, the way tier_table scores it; a composite
    (`ON ERROR GOTO`) contributes its first word, which is the token to find."""
    global _KWSET
    if _KWSET is None:
        _KWSET = set(tier_table.keywords())
    subj = tier_table.stmt_subject(crunch or "", _KWSET, kw.row_subject(note))
    return subj.split()[0] if subj else None


def split_stmts(line):
    """Top-level statements; a `:` inside a string literal is not a separator."""
    out, cur, in_str = [], [], False
    for ch in line:
        if ch == '"':
            in_str = not in_str
        if ch == ":" and not in_str:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def carries(stmt, word):
    """Does `stmt` contain the keyword as a token, outside string literals?
    `OR` must not match inside `COLOR`, nor `ON` inside `SCREEN0`'s neighbours."""
    bare = re.sub(r'"[^"]*("|$)', '""', stmt.upper())
    pat = r"(?<![A-Z])" + re.escape(word)
    if word[-1].isalpha():
        pat += r"(?![A-Z])"
    return re.search(pat, bare) is not None


def twin_bodies(line, word, nth=None):
    """The row's packed body lines with every statement carrying the keyword
    deleted, or None when nothing carries it (a twin identical to the row
    measures nothing).

    Delete, do not replace: a padded no-op `Z9=0` was not one. Creating a
    variable measured 3.0 ms on the VG-8020 and 6.8 ms here, so the twin carried
    extra work heavier on zerobas's side and `abs` read 0.38 alone (its PRINT is
    8.0 vs 8.6 ms). Working on the already-packed lines needs no padding: no line
    is re-packed, so every number the row names holds. A line left empty becomes
    `REM`, because an empty numbered line would delete the line.
    That `REM` is one statement dispatch the twin runs and the row does not, on
    both sides; dispatch is indexed on both machines, so it stays, and the
    sheet's T5 legend says the reading includes it."""
    if not word:
        return None
    # A row may declare which occurrence is timed: `TIMED:<n>` in its note. A row
    # that sets up its state with the keyword and then exercises it
    # (`WIDTH 36:WIDTH 37`) declares the exercise, and only that statement is
    # deleted. The default stays "every carrying statement": "the last" measured
    # wrong, since in `vdp_d` the last `VDP` statement restores R1 after
    # `VDP(1)=V AND 223` cleared the interrupt enable, so the twin left zerobas
    # with VDP interrupts off and 107 later zerobas twins came back empty. Neither
    # "first" nor "last" names the form in general; a row says so.
    bodies = omsx_repl.as_stored(line)
    split = [split_stmts(b) for b in bodies]
    hits = [(bi, pi) for bi, parts in enumerate(split)
            for pi, p in enumerate(parts) if carries(p, word)]
    if not hits:
        return None
    if nth is not None:
        if not 1 <= nth <= len(hits):
            return None
        hits = [hits[nth - 1]]
    drop = set(hits)
    out = []
    for bi, parts in enumerate(split):
        keep = [p for pi, p in enumerate(parts) if (bi, pi) not in drop]
        out.append(":".join(keep) if keep else "REM")
    return out


def twin_line(line, word, nth=None):
    """The twin as one line, for display and the selftest (None = no twin)."""
    b = twin_bodies(line, word, nth)
    return None if b is None else ":".join(b)


def alone(r, z, rt, zt):
    """T5's reading: the keyword statement's own time, zb over ref -- or None when
    either side's difference is within interrupt noise or a twin did not run."""
    if None in (r, z, rt, zt):
        return None
    dr, dz = r - rt, z - zt
    if dr <= max(NOISE, NOISE_REL * r) or dz <= max(NOISE, NOISE_REL * z):
        return None
    if NOISE / dr + NOISE / dz > T5_UNC:
        return None                 # the ratio's own band is too wide
    return dz / dr


SYNCVAR = "X7"                 # the interrupt-sync variable; K26 keeps it unused
RESET = "SCREEN0:WIDTH37"       # the per-case starting state (see case_lines)
FORMS: dict = {}               # row key -> its kwsweep FORM (T5 is per form)
TIMED: dict = {}               # row key -> the declared timed occurrence, or None
GROUP: dict = {}               # row key -> "plain" or a rig group (disk, printer, ...)


def select_rows(only=None):
    """kwsweep's plain rows that declare a FORM -- the rows T1 counts.

    Plain = no rig (printer/tape/hold/plug), not an editor (`PROGRAM:`) row, not a
    `RESPOND:` row: those need machinery this shape does not drive, and a keyword
    whose only rows are rigged simply has no T2 reading yet. A row whose only rig
    is the disk is selected (mounting a fresh image is all it needs) and timed in
    its own group against DISK_REF. A disk row with a second rig (`lfiles`: disk +
    printer) is not."""
    out = []
    for key, _crunch, line, mode, note in kw.SWEEP:
        rigs = kw._row_rigs(note)
        if line is None or (rigs and rigs not in TIMEABLE_RIGS) \
                or kw.row_program(note) or not kw.row_form(note):
            continue
        if only and key not in only:
            continue
        GROUP[key] = TIMEABLE_RIGS[rigs] if rigs else "plain"
        out.append((key, line, mode, row_keyword(_crunch, note)))
        FORMS[key] = kw.row_form(note)
        RESP[key] = kw.row_respond(note)   # typed in the burst
        m = re.search(r"(?<!\S)TIMED:(\d+)(?!\S)", note)
        TIMED[key] = int(m.group(1)) if m else None
    return out


# A typed line over 38 characters is not delivered whole. kwsweep's stored mode
# gets past a long single statement through the harness's TXTTAB fallback; a
# typed, explicitly numbered line has no such path, and one mangled delivery
# poisons the whole batch. Such rows are left out and named, never dropped quietly.
MAX_TYPED = 38


def too_long(rows):
    return [r[0] for r in rows
            if any(len(l) > MAX_TYPED for l in case_lines(r[1], resp=RESP.get(r[0])))]


# A row that ENDs, STOPs, LISTs, RENUMs... never reaches its end-mark line, and
# CURLIN is a different event per machine for those paths (DIRECT_RETURNERS). So
# its second pass types `RUN` + CR + the END mark in one KEYBUF burst: the mark
# line waits in the type-ahead buffer and runs only when the prompt asks for input
# again, right after the command finished, on both machines through the same BIOS
# buffer. Symmetric by construction; RAM marks only; no ROM address observed.
# Measured (evidence/kwt2_typeahead_run.out@a5bdd1314): LIST of 30 lines 1304/1329 ms vs of
# 3 lines 188/337 ms, so the reading is the command's work (LIST does not eat the
# waiting line); the fixed prompt round-trip is ~30 ms VG-8020 / ~79 ms here,
# included on both sides.
TA_TAIL = f"RUN\rPOKE&H{MARK_ADDR:04X},{END}"
# A `RESPOND:` row (INPUT at the console, CONT after a STOP) waits for typed
# input. Its burst carries the response lines between `RUN` and the mark: INPUT
# takes its answer from the buffer, the program reaches its own end-mark line, and
# the trailing mark is only a backstop.
RESP: dict = {}


def ta_tail(resp=None, esc=False):
    """The type-ahead burst: RUN, then any response lines, then the END mark.
    `esc` puts a Ctrl-C before the mark: AUTO's line entry takes every typed line
    as program text, and only a break leaves it."""
    if not resp and not esc:
        return TA_TAIL
    return "\r".join(["RUN", *(resp or [])]) + "\r" + ("\x03" if esc else "") + \
        f"POKE&H{MARK_ADDR:04X},{END}"


def case_lines(line, pad=None, bodies=None, typeahead=False, resp=None, esc=False):
    """The row as explicitly numbered lines, bracketed by the two marks.
    `bodies` (already packed) overrides `line` -- the twin's shape.
    `typeahead` ends it with TA_TAIL instead of a plain `RUN`."""
    body = omsx_repl.as_stored(line) if bodies is None else bodies
    # Sync the start to the interrupt: an unsynced start mark landed at an
    # arbitrary phase of the 50 Hz interrupt, so a timed stretch held one
    # interrupt service more or less by chance (measured, the same rows read up to
    # ~10% apart alone vs in a batch on their keyword-alone difference). Lines 5-6
    # wait for TIME to tick, so line 7's mark fires just after an interrupt on
    # both machines. `SYNCVAR` is a name no kwsweep row uses (K26 re-checks that
    # every run), created before the mark so its cost is not timed.
    first = f"7 POKE&H{MARK_ADDR:04X},{START}"
    if pad:                                   # --negative: slow this side only
        first += ":" + pad
    lines = [f"5 CLS:{SYNCVAR}=TIME", f"6 IF TIME={SYNCVAR} THEN 6", first] + \
        [f"{10 * (i + 1)} {b}" for i, b in enumerate(body)]
    lines.append(f"{10 * (len(body) + 1)} POKE&H{MARK_ADDR:04X},{END}")
    # Every case opens with Ctrl-Stop, then its own `NEW`: the twin of `sprite_on`
    # deletes `ON SPRITE GOSUB`/`SPRITE ON` and then waits forever for a collision
    # that can no longer fire, and in a batched boot every later case was typed
    # into that running program (113 twins came back empty). A hang must cost its
    # own reading and nothing else. The harness's own inter-case reset is off
    # (`reset=()`): it types before a case's lines, into the buffer of whatever is
    # still running.
    # Every case starts from one state: the same twin program read 831.5 ms in one
    # run and 787.1 ms in the next, the only difference a neighbour's twin, since
    # screen mode and width leak from case to case and `NEW` resets neither.
    # `SCREEN0:WIDTH37` puts both machines in the same mode and width before the
    # start mark.
    tail = ta_tail(resp, esc) if (typeahead or resp or esc) else "RUN"
    return [omsx_repl.BREAK_PREFIX, "NEW", RESET] + lines + [tail]


def delta(marks, restarts=0):
    """Emulated seconds from this case's START mark to its END mark, or None.

    In a batched boot every case arms its own watchpoint and none is removed, so
    case i's log also holds later cases' writes. Take the first START, then the
    first END after it, but only if it comes before the next START, or a case
    that never finished would borrow the next case's END."""
    starts = [t for t, v in marks if v == START]
    if not starts:
        return None
    t0 = starts[0]
    # a row that declares `restarts` re-runs its own START line that many times;
    # the END must come after those and before the next case's START
    k = 1 + restarts
    if restarts and len(starts) < k:
        return None
    lo = starts[k - 1]
    nxt = starts[k] if len(starts) > k else float("inf")
    ends = [t for t, v in marks if v == END and lo < t < nxt]
    return (ends[0] - t0) if ends else None


def status(ref, zb):
    if ref is None and zb is None:
        return "UNTIMEABLE"
    if zb is None:
        return "HANG"
    if ref is None:
        return "REF-ONLY-MISSING"
    return "OK" if zb / ref <= BAR else "SLOW"


CURLIN_HI = 0xF41D             # CURLIN's high byte: $FF = direct mode


def curlin_end(marks, watch):
    """Emulated seconds from this case's START mark to the first CURLIN := $FFFF
    after it (the program has ended and BASIC is back in direct mode), or None.

    The end signal for rows that END before their own end mark; both machines
    publish CURLIN. `RUN` itself runs as a direct line, so a $FFFF lands just
    before the start mark: only a write after it counts, and before the next
    case's START."""
    starts = [t for t, v in marks if v == START]
    if not starts:
        return None
    t0 = starts[0]
    nxt = starts[1] if len(starts) > 1 else float("inf")
    ends = [t for t, _v in watch if t0 < t < nxt]
    return (ends[0] - t0) if ends else None


def resolve(pair, bias):
    """One case's time: the END mark when it fired, else CURLIN's end corrected
    by this machine's measured bias. -> (seconds or None, "mark"|"curlin"|None)."""
    mark, curl = pair
    if mark is not None:
        return mark, "mark"
    if curl is not None and bias is not None:
        return curl - bias, "curlin"
    return None, None


def machine_bias(pairs):
    """-> (median, min, max) of CURLIN-end minus MARK-end over the cases that
    have both: the time each machine takes from a program's end to publishing
    $FFFF. Measured asymmetric: `abs` read +2.48 ms on the VG-8020 and +0.25 ms
    here, so an uncorrected CURLIN time would flatter zerobas."""
    d = sorted(c - m for m, c in pairs if m is not None and c is not None)
    if not d:
        return None, None, None
    return d[len(d) // 2], d[0], d[-1]


# CURLIN's end is the same event on both machines only for an `END` path.
# Measured: rows that end in a Break or an error message (stopkw 0.26, attrkw 0.29,
# onkw_b 0.28) or in a statement that returns to direct mode itself (listkw 239x)
# read ratios no program can have, since the reference publishes $FFFF at a
# different point in those paths than zerobas does. So CURLIN is accepted only for
# a row that has an END statement, names none of these, and whose screen shows no
# "... in <line>" message on either side.
DIRECT_RETURNERS = ("LIST", "LLIST", "NEW", "STOP", "CONT", "RUN")
ERR_LINE = re.compile(r"\bin \d+\b")


def curlin_ok(line, caps):
    """May this row be timed from CURLIN? (see DIRECT_RETURNERS)"""
    up = re.sub(r'"[^"]*("|$)', '""', line.upper())
    words = set(re.findall(r"[A-Z]+", up))
    if "END" not in words or words & set(DIRECT_RETURNERS):
        return False
    return not any(c and ERR_LINE.search(c) for c in caps)


def group_kwargs(group, machine):
    """-> the extra run_cases kwargs a group needs on `machine`, built fresh per
    call: the disk rig hands out a private copy of the test image each time, so
    the plain run and its twin both start from the image as shipped; a row that
    KILLs or NAMEs a file cannot change what the next measurement sees."""
    if group == "plain":
        return {}
    extra = kw._rig_kwargs(GROUP_RIGS.get(group, (group,)))
    # the artefact is not read here, only the marks, so the rig's own capture
    # override and tape path are dropped; its `batch` is kept: the tape-write rig
    # needs a boot per case (a fresh tape each time).
    extra.pop("capture", None)
    extra.pop("_tape_path", None)
    if "diska" in extra:
        # A boot per case on the image as shipped (run_cases copies a fixture afresh for every launch): batched,
        # a row ran on whatever the rows before it had written, so adding or reordering one row moved the time of
        # every later row, on both machines, with nothing changed in them.
        extra["batch"] = False
        extra["diska"] = kw.DISK_TEST_DSK
    if machine == DISK_REF:
        extra["boot"] = DISK_REF_BOOT
    return extra


def calibrate(machine, extra=None):
    """-> this machine's END-path bias: from the end mark to CURLIN := $FFFF when
    the program then runs `END`. Live every run, never a constant (measured
    +0.40 ms ref / +0.30 ms zb over falling off the end)."""
    lines = ([omsx_repl.BREAK_PREFIX, "NEW", RESET,
              f"5 CLS:{SYNCVAR}=TIME", f"6 IF TIME={SYNCVAR} THEN 6",
              f"7 POKE&H{MARK_ADDR:04X},{START}", "10 A=1",
              f"20 POKE&H{MARK_ADDR:04X},{END}:END", "RUN"])
    so: dict = {}
    rk = dict(batch=True, capture="screen", boot=8.0, sentinel=(MARK_ADDR, END),
              settle_out=so, watch_values=((CURLIN_HI, 0xFF),))
    rk.update(extra or {})
    omsx_repl.run_cases(machine, [("direct", lines)], reset=(), **rk)
    mk = so.get("marks", {}).get(0, [])
    w = [t for t, _v in so.get("watch", {}).get(0, {}).get(CURLIN_HI, [])]
    te = [t for t, v in mk if v == END]
    tf = [t for t in w if te and t > te[0]]
    return (tf[0] - te[0]) if te and tf else None


def measure(machine, rows, pad=None, twin=False, caps_out=None, extra=None,
            typeahead=False):
    """Time `rows` in one batched boot -> [(mark_seconds, curlin_seconds)].
    `twin=True` times each row's twin; a row with no twin gets (None, None)
    without being typed."""
    bods = [twin_bodies(r[1], r[3], TIMED.get(r[0])) if twin
            else omsx_repl.as_stored(r[1])
            for r in rows]
    idx = [i for i, b in enumerate(bods) if b is not None]
    if not idx:
        return [(None, None)] * len(rows)
    specs = [("direct", case_lines(None, pad, bods[i], typeahead, RESP.get(rows[i][0]),
                                   esc=rows[i][3] == "AUTO"))
             for i in idx]
    so: dict = {}
    rk = dict(batch=True, capture="screen", boot=8.0, sentinel=(MARK_ADDR, END),
              settle_out=so, watch_values=((CURLIN_HI, 0xFF),))
    rk.update(extra or {})
    caps = omsx_repl.run_cases(machine, specs, reset=(), **rk)
    if caps_out is not None:
        caps_out[:] = [None] * len(rows)
        for j, i in enumerate(idx):
            caps_out[i] = caps[j] if caps else None
    marks = so.get("marks", {})
    watch = so.get("watch", {})
    out = [(None, None)] * len(rows)
    for j, i in enumerate(idx):
        mk = marks.get(j, [])
        out[i] = (delta(mk, RESTARTS.get(rows[i][0], 0)),
                  curlin_end(mk, watch.get(j, {}).get(CURLIN_HI, [])))
    return out


def rom_part(fp):
    """The ROM hashes of a fingerprint, without the git revision: two pins from
    one battery share ROMs; a commit in between must not make them disagree."""
    return " ".join(p for p in (fp or "").split() if not p.startswith("git="))


def negative(zb_machine):
    """Live negative control: the same rows, zerobas's side padded with a delay
    loop inside the timed window. Every one must come back SLOW; if any reads OK,
    the ratio or the bar is not doing what the sheet will claim."""
    rows = select_rows({"abs", "mid", "sgn"})
    if len(rows) != 3:
        print(f"kwtime --negative: expected 3 control rows, found {len(rows)}")
        return 2
    ref = [p[0] for p in measure(REF, rows)]
    zb = [p[0] for p in measure(zb_machine, rows, pad="FOR Q9=1 TO 200:NEXT")]
    # The disk group gets its own arm, because it is a different route (another
    # reference machine, a mounted image, its own kwargs), and a route that
    # silently timed the wrong machine or nothing would still print plausible
    # ratios. `lof` is the shortest disk row (~1.2 s on the CF-3300), so its pad is
    # proportionate: ~14 s of delay puts zerobas's side near 12x, where 200
    # iterations would not move a one-second row at all. Not more: ~29 s ran past
    # the disk rig's 20 s capture window and read HANG, which would pass for a
    # different reason than the SLOW this arm asserts.
    # The pad is priced in time, not iterations, so it does not move with the cost
    # of NEXT (an int-valued NEXT takes an int16 fast path, ~2 ms a pass; a
    # default-type loop is float arithmetic, ~7 ms): wait until TIME has advanced
    # 700 ticks (14 s at the EU machines' 50 Hz). Q7 is -1 while waiting (NEXT
    # steps it to 0, <= 0, continue) and 0 once the time is up (NEXT steps it to 1,
    # past the limit, exit).
    drow = select_rows({"lof"})
    if len(drow) != 1 or GROUP.get("lof") != "disk":
        print("kwtime --negative: expected the disk control row `lof`")
        return 2
    rows = rows + drow
    ref += [p[0] for p in measure(DISK_REF, drow,
                                  extra=group_kwargs("disk", DISK_REF))]
    zb += [p[0] for p in measure(zb_machine, drow,
                                 pad="Q9=TIME:FOR Q7=0 TO 0:Q7=(TIME-Q9<700):NEXT",
                                 extra=group_kwargs("disk", zb_machine))]
    bad = 0
    for (key, _l, _m, _w), r, z in zip(rows, ref, zb):
        st = status(r, z)
        ratio = f"{z / r:.1f}x" if r and z else "-"
        ok = st == "SLOW"
        bad += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {key:6} padded zb/ref {ratio:>7}  -> {st}")
    print("kwtime --negative:", "GREEN -- a slowed side is caught" if not bad
          else f"RED -- {bad} padded row(s) were NOT caught")
    return 0 if not bad else 1


def read_ratchet(path):
    """the row keys of the ratchet file (comments and blank lines skipped); empty when there is none"""
    if not os.path.isfile(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")}


def ratchet(base, res, all_keys):
    """-> (regressed, new_base). regressed: rows of base that read SLOW or HANG in res, sorted. new_base: base plus
    the rows of res that read OK, less the rows not in all_keys (the sweep no longer has them). A row res does not
    hold (an --only run, a row too long to type) keeps its place."""
    regressed = sorted(k for k in base if res.get(k, {}).get("status") in ("SLOW", "HANG"))
    ok = {k for k, v in res.items() if v.get("status") == "OK"}
    return regressed, (set(base) | ok) & set(all_keys)


def apply_ratchet(res, all_keys, update):
    """check res against the ratchet file and, when update, write the new one -> 0, or 3 on a regression"""
    base = read_ratchet(RATCHET)
    regressed, new = ratchet(base, res, all_keys)
    if update and new != base:
        with open(RATCHET, "w", encoding="utf-8") as fh:
            fh.write(RATCHET_HEAD + "".join(k + "\n" for k in sorted(new)))
        print(f"ratchet: {len(new - base)} row(s) added, {len(base - new)} dropped -> "
              f"{os.path.relpath(RATCHET, _ROOT)} ({len(new)} rows)")
    if regressed:
        print(f"ratchet: RED -- {len(regressed)} row(s) that read OK before read SLOW or HANG now:")
        for k in regressed:
            v = res[k]
            print(f"  {k:16} {v['status']}  zb/ref " + (f"{v['ratio']:.2f}" if v.get("ratio") else "-"))
        return 3
    print(f"ratchet: every one of its {len(base & set(res))} row(s) in this run still reads OK")
    return 0


def selftest():
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and cond
    arm("K1 a START then END gives the delta", delta([(1.0, START), (1.5, END)]) == 0.5)
    arm("K2 no END is None", delta([(1.0, START)]) is None)
    arm("K3 NEGATIVE: an END after the NEXT case's START is not borrowed",
        delta([(1.0, START), (2.0, START), (2.5, END)]) is None)
    arm("K4 other values at the address are ignored (peek_b writes 66)",
        abs(delta([(1.0, START), (1.2, 66), (1.4, END)]) - 0.4) < 1e-9)
    arm("K5 ratio <= 10 is OK", status(1.0, 9.9) == "OK")
    arm("K6 NEGATIVE: ratio 20 is SLOW, not OK", status(1.0, 20.0) == "SLOW")
    arm("K7 exactly 10x is OK (\"within 10x\")", status(1.0, 10.0) == "OK")
    arm("K8 reference finishes, zerobas does not: HANG", status(1.0, None) == "HANG")
    arm("K9 neither finishes: UNTIMEABLE, not HANG", status(None, None) == "UNTIMEABLE")
    ta_lines = case_lines("LIST", typeahead=True)
    arm("K40 the type-ahead case ends RUN + CR + the END mark, in ONE line",
        ta_lines[-1] == f"RUN\rPOKE&H{MARK_ADDR:04X},{END}")
    arm("K41 NEGATIVE: without typeahead the case ends in a plain RUN",
        case_lines("LIST")[-1] == "RUN")
    arm("K43 a RESPOND row's burst carries the response between RUN and the mark",
        ta_tail(["HELLO"]) == f"RUN\rHELLO\rPOKE&H{MARK_ADDR:04X},{END}"
        and case_lines("INPUT A$", resp=["HELLO"])[-1].startswith("RUN\rHELLO\r"))
    arm("K44 NEGATIVE: a row with no response keeps the plain burst",
        ta_tail(None) == TA_TAIL)
    arm("K45 a declared restart: the END after the second START is this case's",
        abs(delta([(1.0, START), (1.5, START), (1.9, END)], 1) - 0.9) < 1e-9)
    arm("K46 NEGATIVE: without the declaration the restart's START fences it off",
        delta([(1.0, START), (1.5, START), (1.9, END)]) is None)
    arm("K47 NEGATIVE: a declared restart that never ended cannot borrow the next case's END",
        delta([(1.0, START), (1.5, START), (2.0, START), (2.4, END)], 1) is None)
    arm("K48 an AUTO burst puts a Ctrl-C before the mark, after any response",
        ta_tail(["REM Z"], esc=True) == f"RUN\rREM Z\r\x03POKE&H{MARK_ADDR:04X},{END}")
    arm("K49 NEGATIVE: no Ctrl-C unless asked",
        "\x03" not in ta_tail(["REM Z"]) and "\x03" not in TA_TAIL)
    # A boot-per-case group's readings must land under each case's own index; a
    # fake run_batch stands in for the boot, so this runs with no emulator. A
    # reading filed under the wrong index fails silently, so the arm checks it.
    def fake_rb(machine, cases, **kw):
        so = kw.get("settle_out")
        if so is not None:
            so.setdefault("marks", {})[0] = [cases[0][0]]
        return [cases[0][0]]
    real_rb, omsx_repl.run_batch = omsx_repl.run_batch, fake_rb
    try:
        so50: dict = {}
        omsx_repl._run_cases_impl("M", [("a", []), ("b", []), ("c", [])],
                                  batch=False, settle_out=so50)
        so51: dict = {}
        omsx_repl._run_cases_impl("M", [("a", [])], batch=False, settle_out=so51)
    finally:
        omsx_repl.run_batch = real_rb
    arm("K50 boot-per-case marks land under each case's own index",
        so50.get("marks") == {0: ["a"], 1: ["b"], 2: ["c"]})
    arm("K51 NEGATIVE: a one-case call keeps key 0 and nothing else",
        so51.get("marks") == {0: ["a"]})
    arm("K42 the type-ahead burst fits one KEYBUF injection",
        len(ta_lines[-1]) <= omsx_repl.MAX_DIRECT)
    ls = case_lines('A=0:GOSUB 20:PRINT"[G";A;"]":END:A=7:RETURN')
    arm("K10 the row keeps its own 10/20/30 numbering (GOSUB 20 still lands)",
        ls[6].startswith("10 ") and any(l.startswith("20 ") for l in ls))
    arm("K22 every case opens with Ctrl-STOP then NEW -- a hung case cannot "
        "poison the next", ls[0] == omsx_repl.BREAK_PREFIX and ls[1] == "NEW"
        and ls[2] == RESET)
    arm("K11 the start mark is line 5 and the end mark the last numbered line",
        ls[5].startswith("7 ") and "POKE&HE000,201" in ls[5]
        and ls[4] == f"6 IF TIME={SYNCVAR} THEN 6"
        and f",{END}" in ls[-2] and ls[-1] == "RUN")
    arm("K12 the fingerprint join ignores the git revision",
        rom_part("git=abc main=1 sub=2") == rom_part("git=def main=1 sub=2")
        and rom_part("git=abc main=1") != rom_part("git=abc main=9"))
    arm("K14 NEGATIVE: a 41-char statement is named as too long, not typed",
        too_long([("x", 'IF 0 THEN PRINT"[1i]" ELSE PRINT"[1h]"', "stored")]) == ["x"]
        and too_long([("y", 'PRINT"[";ABS(-5);"]"', "direct")]) == [])
    _used = [k for k, _c, l, _m, _n in kw.SWEEP
             if l and re.search(r"(?<![A-Z0-9])" + SYNCVAR, l.upper())]
    arm(f"K26 NEGATIVE: no kwsweep row uses the sync variable {SYNCVAR} "
        "(the first choice, Q8, was used by five)", not _used)
    arm("K28 a row that ENDS early is timed from CURLIN, minus the machine's bias",
        resolve((None, 0.0158), 0.0025) == (0.0158 - 0.0025, "curlin"))
    arm("K29 NEGATIVE: the end mark wins when it fired -- CURLIN is only the fallback",
        resolve((0.0094, 0.0119), 0.0025) == (0.0094, "mark"))
    arm("K30 NEGATIVE: a $FFFF BEFORE the start mark (RUN is a direct line) is ignored",
        curlin_end([(1.0, START)], [(0.9, 255), (1.2, 255)]) is not None
        and abs(curlin_end([(1.0, START)], [(0.9, 255), (1.2, 255)]) - 0.2) < 1e-9)
    arm("K31 the bias is the MEDIAN over cases with both signals, with its spread",
        machine_bias([(1.0, 1.002), (2.0, 2.003), (3.0, 3.0025), (None, 5.0)])[0]
        == machine_bias([(1.0, 1.002), (2.0, 2.003), (3.0, 3.0025)])[0])
    arm("K32 NEGATIVE: no case with both signals -> no bias, so no CURLIN time",
        resolve((None, 0.5), machine_bias([(None, 0.5)])[0]) == (None, None))
    arm("K33 an END-terminated row may use CURLIN",
        curlin_ok('A=0:GOSUB 20:PRINT"[G";A;"]":END:A=7:RETURN', ("[G 7]", "[G 7]")))
    arm("K34 NEGATIVE: LIST / STOP / NEW end their own way -- never CURLIN",
        not curlin_ok('PRINT"[A]":LIST', ("", "")) and not curlin_ok('A=1:STOP:END', ("", ""))
        and not curlin_ok('NEW:END', ("", "")))
    arm("K35 NEGATIVE: an error MESSAGE on either screen disqualifies the row",
        not curlin_ok('ERROR 7:END', ("Out of memory in 10", "")))
    arm("K36 NEGATIVE: END inside a string literal is not an END statement",
        not curlin_ok('PRINT"END"', ("", "")))
    arm("K13 no selected row writes a mark value itself",
        not [r[0] for r in select_rows() if any(m in r[1] for m in MARK_LITERALS)])
    tw = twin_line('SCREEN2:LINE(10,10)-(20,20),15,B:PAINT(15,15),15:SCREEN0', "PAINT")
    arm("K15 the twin DELETES only the keyword's statement and creates nothing",
        tw is not None and "PAINT" not in tw and "LINE(10,10)" in tw
        and "SCREEN0" in tw and "Z9" not in tw)
    arm("K16 NEGATIVE: a twin that removes nothing is None, not a copy of the row",
        twin_line('PRINT"[";ABS(-5);"]"', "SQR") is None)
    arm("K17 NEGATIVE: OR is not found inside COLOR, nor a keyword inside a string",
        not carries("COLOR 15", "OR") and not carries('PRINT"OR"', "OR")
        and carries("A=5 OR 3", "OR"))
    _g = 'A=0:GOSUB 20:PRINT"[G";A;"]":END:A=7:RETURN:REM ZZZZZZZZZZZZZZZZZZZZ'
    arm("K18 the twin keeps every line number (no re-pack): GOSUB 20 still lands",
        [l.split()[0] for l in case_lines(None, bodies=twin_bodies(_g, "GOSUB"))]
        == [l.split()[0] for l in case_lines(_g)])
    arm("K23 a declared TIMED:2 deletes only the exercise -- the setup WIDTH stays",
        twin_line('WIDTH 36:WIDTH 37:PRINT"[W"', "WIDTH", 2) == 'WIDTH 36:PRINT"[W"')
    arm("K24 NEGATIVE: with no declaration EVERY carrying statement goes -- a "
        "restore is never the one left out (vdp_d)",
        "VDP" not in twin_line('V=VDP(1):VDP(1)=V AND 223:A=1:VDP(1)=V', "VDP")
        and "A=1" in twin_line('V=VDP(1):VDP(1)=V AND 223:A=1:VDP(1)=V', "VDP"))
    arm("K25 NEGATIVE: a TIMED:n past the last occurrence gives no twin, not a guess",
        twin_line('WIDTH 37:PRINT"[W"', "WIDTH", 3) is None)
    arm("K21 a line the deletion empties becomes REM, never an empty (deleting) line",
        twin_bodies("CLS", "CLS") == ["REM"])
    arm("K19 alone(): the keyword's own time is the DIFFERENCE, zb over ref",
        abs(alone(0.624, 0.294, 0.552, 0.167) - (0.127 / 0.072)) < 1e-9)
    arm("K27 NEGATIVE: a no-op's few ms on a LONG row is below the relative floor "
        "(widthkw_c: 2 ms of 800 ms) -> no reading",
        alone(0.800, 2.269, 0.798, 2.266) is None)
    arm("K20 NEGATIVE: a difference inside interrupt noise gives no reading",
        alone(0.010, 0.012, 0.0099, 0.0118) is None and alone(None, 1, 1, 1) is None)
    arm("K28 NEGATIVE: two differences that each clear the floor but whose RATIO "
        "is +-130 % wide (vpoke 2026-11-06: 0.84 / 0.71 ms) -> no reading",
        alone(0.010, 0.012, 0.00916, 0.01129) is None)
    arm("K28 POSITIVE: the same row at 10x the differences reads its ratio",
        alone(0.020, 0.020, 0.0116, 0.0129) is not None)
    r = {"a": {"status": "OK"}, "b": {"status": "SLOW"}, "c": {"status": "HANG"},
         "d": {"status": "UNTIMEABLE"}, "e": {"status": "OK"}}
    reg, new = ratchet({"a", "b", "c", "d", "gone", "notrun"}, r, ["a", "b", "c", "d", "e", "notrun"])
    arm("K29 ratchet: a listed row that reads SLOW or HANG is a regression; OK and UNTIMEABLE are not",
        reg == ["b", "c"])
    arm("K30 ratchet: a row read OK joins, a row the sweep lost leaves, a row not run keeps its place",
        new == {"a", "b", "c", "d", "e", "notrun"})
    arm("K30 NEGATIVE: an empty ratchet catches nothing", ratchet(set(), r, list(r))[0] == [])
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zb-machine", default=os.environ.get(
        "ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK"))
    ap.add_argument("--only", default="")
    ap.add_argument("--negative", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ratchet-from-pin", action="store_true",
                    help="check (and update) the ratchet against the last pin, booting nothing")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.ratchet_from_pin:
        with open(PIN, encoding="utf-8") as fh:
            pinned = json.load(fh)["rows"]
        return apply_ratchet(pinned, [r[0] for r in select_rows(None)], update=True)
    if a.negative:
        return negative(a.zb_machine)
    only = set(a.only.split(",")) - {""} or None
    rows = select_rows(only)
    if only and only - {r[0] for r in rows}:
        print(f"kwtime: REFUSING -- no such row(s): {' '.join(sorted(only - {r[0] for r in rows}))} (a row's key, as `gosubkw`)")
        return 2
    long_rows = too_long(rows)
    rows = [r for r in rows if r[0] not in long_rows]
    if long_rows:
        print(f"kwtime: {len(long_rows)} row(s) NOT TIMED -- a statement over "
              f"{MAX_TYPED} typed characters: {' '.join(long_rows)}")
    clash = [r[0] for r in rows if any(m in r[1] for m in MARK_LITERALS)]
    if clash:
        print(f"kwtime: REFUSING -- row(s) {clash} write a mark value themselves")
        return 2
    # The boot-per-case groups (disk, printer, tape) run their boots four at a time; every reading is emulated
    # time, so how many run at once cannot move one.
    omsx_repl.BOOT_PER_CASE_JOBS = max(1, int(os.environ.get("KWTIME_CASE_JOBS") or 4))
    fp_before = kw._rom_fingerprint()
    res = {}
    tally: dict = {}
    n_alone = 0
    n_curlin = 0
    n_ta = [0]
    timed = 0
    biases = {}
    print(f"{'row':16} {'ref ms':>9} {'zb ms':>9} {'zb/ref':>7} {'alone':>6}  status")
    for group, refm in (("plain", REF), ("disk", DISK_REF),
                        ("printer", REF), ("tapew", REF),
                        ("diskprinter", DISK_REF), ("tape", REF), ("boot", REF)):
        grows = [r for r in rows if GROUP[r[0]] == group]
        if not grows:
            continue
        rcap, zcap = [], []
        ref = measure(refm, grows, caps_out=rcap,
                      extra=group_kwargs(group, refm))
        zb = measure(a.zb_machine, grows, caps_out=zcap,
                     extra=group_kwargs(group, a.zb_machine))
        ref_t = measure(refm, grows, twin=True,
                        extra=group_kwargs(group, refm))
        zb_t = measure(a.zb_machine, grows, twin=True,
                       extra=group_kwargs(group, a.zb_machine))
        rfall, zfall = machine_bias(ref), machine_bias(zb)
        rend = calibrate(refm, group_kwargs(group, refm))
        zend = calibrate(a.zb_machine, group_kwargs(group, a.zb_machine))
        biases[group] = {"ref_machine": refm,
                         "ref": {"fall_off": rfall, "end_path": rend},
                         "zb": {"fall_off": zfall, "end_path": zend}}
        for side, b, e in (("ref", rfall, rend), ("zb", zfall, zend)):
            print(f"kwtime: [{group}] {side} CURLIN bias -- fall-off "
                  + ("none" if b[0] is None else
                     f"{b[0] * 1e3:.3f} ms (spread {b[1] * 1e3:.3f}..{b[2] * 1e3:.3f})")
                  + " · END path " + ("none" if e is None else f"{e * 1e3:.3f} ms"))
        rb, zbb = (rend,), (zend,)
        for (key, _l, _m, word), rp, zp, rtp, ztp, rc_, zc_ in zip(
                grows, ref, zb, ref_t, zb_t, rcap, zcap):
            if not curlin_ok(_l, (rc_, zc_)):
                # CURLIN is not the same event here (see DIRECT_RETURNERS)
                rp, zp, rtp, ztp = ((p[0], None) for p in (rp, zp, rtp, ztp))
            r, rv = resolve(rp, rb[0])
            z, zv = resolve(zp, zbb[0])
            rt, _ = resolve(rtp, rb[0])
            zt, _ = resolve(ztp, zbb[0])
            if rv and zv and rv != zv:
                # one side reached its end mark and the other only ended: the two
                # machines took different paths through the same program, a
                # behaviour difference, never a timing
                st, r, z, rt, zt = "PATH-DIFFERS", None, None, None, None
            else:
                st = status(r, z)
                n_curlin += rv == "curlin" and st == "OK"
            tally[st] = tally.get(st, 0) + 1
            ratio = z / r if r and z else None
            al = alone(r, z, rt, zt)
            n_alone += al is not None
            res[key] = {"ref": r, "zb": z, "ratio": ratio, "status": st,
                        "via": rv if rv == zv else None,
                        "word": word, "form": FORMS.get(key),
                        "twin_ref": rt, "twin_zb": zt, "alone": al,
                        "ref_machine": refm}
            print(f"{key:16} {r * 1e3 if r else float('nan'):9.3f} "
                  f"{z * 1e3 if z else float('nan'):9.3f} "
                  f"{(f'{ratio:.2f}' if ratio else '-'):>7} "
                  f"{(f'{al:.2f}' if al else '~'):>6}  {st}"
                  + ("" if group == "plain" else f"  [{group}: {refm}]"))
        timed += sum(1 for p in ref if p[0] is not None)
        # Pass 2: the rows neither side could end, re-timed by a type-ahead end
        # mark (see TA_TAIL). Marks only, never CURLIN.
        ta = [r for r in grows if res.get(r[0], {}).get("status") == "UNTIMEABLE"]
        if ta:
            tr = measure(refm, ta, extra=group_kwargs(group, refm), typeahead=True)
            tz = measure(a.zb_machine, ta, extra=group_kwargs(group, a.zb_machine),
                         typeahead=True)
            for (key, _l, _m, word), rp, zp in zip(ta, tr, tz):
                r, z = rp[0], zp[0]
                st = status(r, z)
                tally["UNTIMEABLE"] -= 1
                tally[st] = tally.get(st, 0) + 1
                ratio = z / r if r and z else None
                res[key].update({"ref": r, "zb": z, "ratio": ratio, "status": st,
                                 "via": "typeahead" if st != "UNTIMEABLE" else None})
                print(f"{key:16} {r * 1e3 if r else float('nan'):9.3f} "
                      f"{z * 1e3 if z else float('nan'):9.3f} "
                      f"{(f'{ratio:.2f}' if ratio else '-'):>7} {'~':>6}  {st}"
                      "  [type-ahead end]")
                n_ta[0] += st == "OK"
    fp_after = kw._rom_fingerprint()
    print("\nkwtime: " + " · ".join(f"{k}={v}" for k, v in sorted(tally.items()))
          + f"  ({len(rows)} rows, bar {BAR:g}x; keyword-alone reading on {n_alone};"
          f" {n_curlin} timed via CURLIN, {n_ta[0]} via a type-ahead end)")
    if only is None and timed < REF_FLOOR:
        print(f"kwtime: APPARATUS FAILURE -- only {timed} row(s) timed on the "
              f"reference (floor {REF_FLOOR}); refusing to pin a degenerate run")
        return 2
    if fp_before != fp_after:
        print("kwtime: the ROMs CHANGED during the run -- NOT pinned")
        return 2
    if only is None:
        import time as _t
        os.makedirs(os.path.dirname(PIN), exist_ok=True)
        with open(PIN, "w", encoding="utf-8") as fh:
            json.dump({"written": _t.strftime("%Y-%m-%d %H:%M:%S"),
                       "rom_fingerprint": fp_after, "bar": BAR, "rows": res,
                       "curlin_bias": biases},
                      fh, indent=1, sort_keys=True)
        print(f"pin: {len(res)} timed row(s) -> {PIN}")
    return apply_ratchet(res, [r[0] for r in select_rows(None)], update=only is None)


if __name__ == "__main__":
    sys.exit(main())
