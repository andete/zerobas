#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Keyword-completeness sweep: the MSX1 BASIC reserved-word denominator.

Measures the whole reserved-word set at once, so a missing keyword cannot go
unnoticed. A missing keyword is silent: the word parses as an ordinary
variable or array, nothing errors, and the program computes the wrong answer.
  * `TIME` parses as the variable `TI`, reads 0 forever, and
    `IF TIME-T<400 GOTO` becomes an infinite loop.
  * `TAB(` parses as an array, so `PRINT TAB(99999)` raises ERR 6 on both
    sides for different reasons: the subscript bound-check gives the same error
    code and the feature is absent (docs/archive/spec-basic-df2-2-intarg-coercion.md
    §1.2).

Every word is measured twice and the layers are reported separately, because a
crunch probe answers a tokenisation question, not a support question.
`INTERVAL` is absent from every MSX1 keyword table (it is the reserved-word
compound `INT`+"ER"+`VAL`) and works on the VG-8020; `TAB(` is the mirror-image
trap, identical observed behaviour for structurally different reasons.

  Layer 1 CRUNCH  — store `1 <body>` (tokenised into the program area, never
                    executed) and diff the token bytes ref vs zerobas. Reuses
                    basic_probe_crunch's stored-line capture wholesale.
  Layer 2 SUPPORT — EXECUTE a usage chosen so that "parses as a variable/array"
                    yields a visibly different answer than real support, then
                    compare the outcome class (value vs which error) rather
                    than raw text.

Layer 2 is the load-bearing one: Layer 1 alone would mis-call both `INTERVAL`
(absent token, works) and `TAB(` (present-looking, absent feature).

READING THE VERDICT
===================
  SUPPORTED    both sides produce the same outcome class and the same text
  DIVERGENT    both sides run it, but the answers differ  <- a faithfulness bug
  MISSING      the reference runs it, zerobas errors       <- a coverage gap
  SILENT-GAP   BOTH sides "succeed" but zerobas's answer betrays a
               variable/array parse (the TIME / TAB( shape)  <- the worst kind
  EXTRA        zerobas runs it, the reference errors
  SKIPPED      not safely executable in a batch (see SKIP_EXEC) — crunch only

Clean-room: this only *compares observed outputs*. No disassembly; the reference
ROM is a black box. The candidate word list is a generator only — every verdict
comes from measurement. See the clean-room firewall (CONTRIBUTING.md).

USAGE
    python3 probes/basic/basic_probe_kwsweep.py --zb-machine zerobas_MSX1_EU_DISK
    ... --only tab,spc,locate      # a subset, by word key
    ... --layer crunch|support     # one layer only
    ... --boot-per-case            # isolation escape hatch
"""
from __future__ import annotations

# --- zerobas probes: locate shared infra (probes/lib) + sibling probes ---
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # sibling probes
_sys.path.insert(0, _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "lib"))  # shared infra

import argparse
import atexit
import hashlib
import shutil
import subprocess
import tempfile

_sys.path.insert(0, _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "disk"))  # bas_tokenise

import errmsg_alphabet  # derived alphabet of both ROMs' message texts
import cas_decode  # reads the recording back (NEEDS-BLANKTAPE: rows)
import cas_encode  # clean-room .cas encoder (NEEDS-TAPE: fixture)
from bas_tokenise import make_multiline_program
import omsx_repl  # typing-free KEYBUF-injection REPL driver
import rigfw  # the RP2040-Zero input rig (tools/rigfw) -- NEEDS-RIG: rows
import probe_report  # every exit that prints rows ends with a footer saying
                      # what was measured

MACHINE = "Philips_VG_8020"
# A disk-equipped reference, for the rows whose verbs live in Disk BASIC
# (NEEDS-DISK: rows take their reference capture from it). The default
# reference is a diskless VG-8020 while the zerobas side is
# zerobas_MSX1_EU_DISK, so every MK$/CV/Disk-BASIC row would compare "no
# disk ROM" against "disk ROM" and attribute the difference to zerobas.
#
# Its capture is readable thanks to MACH_BOOT / MACH_RESET_PRE below (a 14 s
# boot and a `SCREEN 0`); NO-ORACLE is the answer only when a capture really is
# unreadable.
DISK_MACHINE = "National_CF-3300"

# The disk rows also need a disk in the drive: with an empty one `DSKF(0)`
# reads 0, with the image in it reads 707. `disk/test720.dsk` (`make test-dsk`,
# tools/make_test_dsk.py) carries TEST.BIN, HI.TXT, PROG.BIN, PROG.BAS and
# PROG2.BAS with known contents.
#
# Each run mounts a private copy, never the original: `kill` deletes a file,
# `copy`, `save`, `bsave` and `close` add one, and `dsko` rewrites the first
# byte of the root directory. The image is generated, so `make kwsweep` must
# declare `$(DISK_TEST_DSK)`; `diskdep-check` refuses a target that names it
# without.
DISK_TEST_DSK = _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__)))), "disk", "test720.dsk")

# The disk rows need time, and a failure looks exactly like a refusal. At the
# shared default (`cap_gap` 2.5) every writing row came back blank on the
# CF-3300 (no marker, no error, no prompt) because the capture fired before a
# real FAT write finished. Measured: at `cap_gap` 8 the reference still blanks
# on all five; at 12/3.5 both machines answer; 20/5 is the proven setting, and
# the cost is emulated time, not wall time. Applied to the NEEDS-DISK group
# only.
#
# `step` must exceed the slowest disk row: a case slower than `step` has its
# successor typed into a still-running program, and the successor's CLS wipes
# the answer before the capture, so the reference reads blank and the row
# proves nothing. The slowest is `chanfor` (four OPENs, two CLOSEs, six
# writes), 9.25 s on the CF-3300 by kwtime; the next is 6.6 s. The fix belongs
# to the group, not to whichever row is at the edge.
DISK_TIMING = dict(step=12.0, cap_gap=20.0, timeout=900.0)


def _disk_image() -> str:
    """A writable private copy of the test image, mounted for one machine's run.

    Each side gets its own, so a row that writes on zerobas cannot change what
    the reference reads two rows later -- the two runs must see the same disk
    evolve the same way, which they only do if neither can touch the other's."""
    fh = tempfile.NamedTemporaryFile(suffix=".dsk", delete=False)
    fh.close()
    shutil.copy(DISK_TEST_DSK, fh.name)
    if not _DISK_TEMPS:
        atexit.register(_drop_disk_images)
    _DISK_TEMPS.append(fh.name)
    return fh.name


# Tape rows are the slowest in the sweep; see _rig_kwargs for why these figures
# and not the disk ones.
# `run_gap` is the run->capture budget the tape rows need. `cap_gap` is the gap
# after the capture and buys a slow case nothing, and `step` (5 s) does not
# cover a tape search: a 16000-cycle leader alone is ~7 emulated seconds per
# file, and `cload` has to skip ZQ to reach ZR. Without a real budget both
# machines are captured mid-search and agree on the shared prefix (`Skip :ZQ`
# on both), which hides that zerobas fails where the reference finds the file
# (ref `Skip :ZQ|Found:ZR`, zb `Skip :ZQ|load error`): two machines agreeing
# about nothing.
#
# It is set on the tape rows, not on the suite: a blanket `run_gap` fixes
# `cload` and breaks four other rows. `stick_hold`, `strig_hold`, `onstrig` and
# `onstrig_b` are `NEEDS-HOLD:` rows, the hold is pressed at the capture slot
# minus `step`, and `run_gap` raises that slot, so the press moves past the
# program's own 120-tick sampling window. Measured at ZEROBAS_RUN_GAP=90: `[2d
# 1 ]`->`[2d 0 ]`, `[1w-1 ]`->`[1w 0 ]`, `[1x-1 ]`->`[1x 0 ]`, `[1y 1 ]`->`[1y
# 0 ]`: the instrument breaking, not the truth emerging. A per-suite budget
# cannot tell the two groups apart; a per-rig one can.
TAPE_TIMING = dict(step=5.0, cap_gap=90.0, run_gap=60.0, timeout=1200.0)
TAPE_MARK = "\x00TAPE\x00"
TAPE_NAME = "ZQ"
TAPE_PROGRAM = make_multiline_program([(10, 'PRINT"[Z9]"')], 0x8001)
# A second file is what makes either `CLOAD` form mean anything: with one file,
# a named `CLOAD"ZQ"` and a bare `CLOAD` both read the first file and print
# `Found:ZQ`, and a CLOAD that ignored its name argument passed both. `ZR` sits
# second, so the named row has to search past a non-matching file to reach it
# and the bare row takes `ZQ` because it is the next one.
TAPE_NAME2 = "ZR"
TAPE_PROGRAM2 = make_multiline_program([(10, 'PRINT"[Z8]"')], 0x8001)


def _tape_fixture() -> str:
    """A prepared tape for a reading row: a clean-room `.cas` carrying known
    programs under known names, fresh per machine like the disk images.

    The programs print a marker, so a row can do more than reach `Ok`: the
    reference announces `Found:ZQ` on the screen as it reads, the machine's own
    witness that the verb did something and not merely parsed."""
    fh = tempfile.NamedTemporaryFile(suffix=".cas", delete=False)
    # Two logical images back to back is a two-file tape: each is
    # `sync+header+sync+data`, which is how a multi-program .cas is laid out.
    #
    # The framing is CSAVE-faithful: the end-link followed by seven trailing
    # $00, not 16 and not 0. `cas_encode.build_cas_basic` appends 16 $00 for
    # single-file framing; on a multi-file tape those unread pad bytes leave a
    # skipped tokenised file mid-block so the next TAPION cannot relock
    # (a reader that follows the links assumes the block ends at the $0000
    # end-link; `basic_probe_cas_match.py:tok_file_nopad` has a helper to avoid
    # the pad). The unpadded form is not faithful either: decoded off the
    # recordings, CSAVE writes the end-link then seven $00 on the VG-8020, the
    # CF-3300 and zerobas (evidence/csavetail_probe.out@a5bdd1314). On the unpadded
    # tape the VG-8020 never returned from `CLOAD"ZR"` (`Found:ZR` and no `Ok`,
    # even at 200 s) and these rows agreed anyway, both sides being read
    # mid-search; on the faithful tape zerobas read `load error`, which
    # tape/tape.asm@b9fe47e1a (CAS_SKIP) now handles.
    fh.write(cas_encode.build_cas_basic_csave(TAPE_NAME, TAPE_PROGRAM)
             + cas_encode.build_cas_basic_csave(TAPE_NAME2, TAPE_PROGRAM2))
    fh.close()
    if not _TAPE_TEMPS:
        atexit.register(_drop_tape_temps)
    _TAPE_TEMPS.append(fh.name)
    return fh.name


def _tape_blank() -> str:
    """A path for a blank recording tape. openMSX's `cassetteplayer new` creates
    the file itself, so this hands back a name that does not exist yet -- for this
    rig the fixture is the absence."""
    fh = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    fh.close()
    _os.unlink(fh.name)
    if not _TAPE_TEMPS:
        atexit.register(_drop_tape_temps)
    _TAPE_TEMPS.append(fh.name)
    return fh.name


def _tape_readback(path: str, subject: bool = False) -> str:
    """The bytes on the recorded tape, as one hex string: this rig's reading.

    It is decoded in Python, not hexed through Tcl like the printer log: a
    recording is ~580 KB, and a `screen_printer` capture would push more than a
    megabyte of hex per case through the control socket. The probe created the
    file, so it can simply read it."""
    # An absent tape on the reference is an apparatus failure, not a reading,
    # and must not look like one: returning "<no tape written>" scored
    # SUPPORTED because both sides returned it (two missing fixtures agreeing
    # with each other).
    #
    # On the subject side it is a reading: the knife cuts CSAVE there and the
    # subject then writes no tape, which is the defect the row exists to see.
    # It can never agree with the reference's real tape, so the
    # two-missing-fixtures trap stays shut.
    if not _os.path.exists(path) and subject:
        return "<no tape written>"
    if not _os.path.exists(path):
        raise SystemExit(
            "kwsweep: APPARATUS FAILURE -- the NEEDS-BLANKTAPE: rig recorded no "
            f"tape at {path}. `cassetteplayer new` did not create it, so nothing "
            "was measured; do not read the row's verdict.")
    data, _info = cas_decode.decode_file(path, stop_bits=1)
    if not data:
        return "<tape unreadable>"
    return " ".join("%02X" % c for c in data)


def _drop_tape_temps() -> None:
    """Same `atexit` reasoning as the disk images and the printer logs."""
    while _TAPE_TEMPS:
        try:
            _os.unlink(_TAPE_TEMPS.pop())
        except OSError:
            pass


_TAPE_TEMPS: list[str] = []


# The printer is a rig too, and its absence is a hang, not a blank. Measured
# (evidence/kwdrain_lptchk.py@a5bdd1314): with a printer plugged, `LPOS(0)` reads 0 at
# rest, 3 after `LPRINT"ABC";` and 7 after seven bytes, identically on zerobas
# and the VG-8020. With nothing on the port the same rows produce no output at
# all (the LSTOUT hazard), which is why the plug is load-bearing.
#
# The log is not needed for these two: `LPOS` is the head's column and it
# reaches the screen. `LLIST` and `LFILES` do need the log, since their subject
# is the printed text.
def _printer_log() -> str:
    """A private printer log file for one machine's run."""
    fh = tempfile.NamedTemporaryFile(suffix=".prn", delete=False)
    fh.close()
    if not _RIG_TEMPS:
        atexit.register(_drop_rig_temps)
    _RIG_TEMPS.append(fh.name)
    return fh.name


def _printer_plug(path: str) -> tuple[str, ...]:
    """The openMSX prologue that puts a logging printer on the port. For a
    `NEEDS-PRINTER:` row the log is never READ -- only its existence keeps the
    port ready, so `LPRINT` cannot block. A `NEEDS-LOG:` row reads it."""
    return (f"set printerlogfilename {{{path}}}", "plug printerport logger")


# `NEEDS-LOG:` is a capture rather than a device: it implies the printer plug
# and then reads the log instead of merely keeping the port ready. `LLIST` is
# why: measured, the program stops at it on both machines so nothing reaches
# the screen, direct mode has no program to list, and its printed bytes are
# identical on both (evidence/kwdrain_llistchk.out@a5bdd1314).
#
# `NEEDS-TAPE:` mounts a prepared tape carrying a known program. A writing row
# needs the opposite fixture, a blank tape openMSX creates
# (`NEEDS-BLANKTAPE:`).
#
# `NEEDS-BOOT:` asks for nothing but a boot of its own. Every other rig that
# needs boot-per-case gets it as a side effect of its device, so a row whose
# only requirement is isolation had no way to say so. `AUTO` is why: it leaves
# the machine in line-entry mode, which ate 21 following rows once, and
# placement can protect only one such row.
_RIG_TAGS = {"NEEDS-DISK:": "disk", "NEEDS-PRINTER:": "printer",
             "NEEDS-LOG:": "log", "NEEDS-TAPE:": "tape",
             "NEEDS-BLANKTAPE:": "tapew", "NEEDS-BOOT:": "boot"}

# `NEEDS-HOLD:<row>,<mask>` holds one key-matrix bit down for the whole of the
# case's RUN: row 8 bit 0 is the SPACE bar, row 8 bits 4/5/6/7 are
# left/up/down/right, row 6 bit $20 is F1 (the published MSX work-area layout,
# and the constants basic_probe_input_devices.py and basic_probe_key_trap.py
# drive). It is the only rig tag that takes an argument.
#
# It exists because KEYBUF injection cannot reach a matrix scan: every other
# delivery here writes decoded characters into the ROM's type-ahead buffer,
# bypassing the matrix, so STICK/STRIG (GTSTCK/GTTRIG) and the ON KEY / ON
# STRIG traps read idle, which is 0, which is what a stub returns.
# `omsx_repl.run_cases` carries the `holds=` seam; this routes it per row.
#
# The argument is part of the group key, so rows holding different keys are
# captured in different batches: the timeline can express one `holds` value per
# batch.
_HOLD_TAG = "NEEDS-HOLD:"

# `NEEDS-PLUG:<port>,<device>` becomes openMSX's `plug joyport<port> <device>`,
# run once before the timeline (the connectors exist at script start, so this
# needs no scheduling).
#
# It exists because a device that is merely plugged already changes what the
# reference reports, and nothing else here can drive one: openMSX offers no
# host mouse or paddle to turn, but a plugged paddle reads 128 where an empty
# port idles at 255, and an arkanoidpad answers PAD(0) = -1 where an empty port
# reads 0. Those are the only teeth PDL and PAD have, since their unplugged
# rows read the idle line, and 255 is as much a constant as 0: a case that
# agrees can agree for the wrong reason. The values are
# `basic_probe_input_devices.py`'s own measured table (its PHASE D and PHASE
# E).
_PLUG_TAG = "NEEDS-PLUG:"

# `NEEDS-RIG:<state>` puts the RP2040-Zero (tools/rigfw/rigfw.ino, driven by
# probes/lib/rigfw.py) into a state (`upright`, `trig1`, `downleft+trig2`)
# before each machine's boot and holds it for the whole group, then centres it.
# The prologue binds openMSX's `msxjoystick1` (port A) to that host stick.
#
# It exists because nothing else can move a joystick port: openMSX's Tcl cannot
# drive a joystick, and PSG-latch injection fakes a trigger behind GTTRIG's
# back but never a direction. The board is a genuine HID device, so SDL
# enumerates it even headless (measured).
#
# The state is written into the prologue text (`set ::zb_rig_state ...`) so the
# reference cache keys on it: the board is set outside run_cases, and two
# groups with different states would otherwise share one cached answer.
#
# Without a board answering `id`, these rows run crunch-only. Each then carries
# its last board-backed verdict, marked `carried` with the date it was really
# measured, and the report lists them apart; a row never measured on the board
# stays unscored. A carried verdict is from an older build by construction:
# plug the board in when a change touches STICK/STRIG.
#
# The carry lives in a tracked file, not in the pin: a carry read from
# build/kwsweep-verdicts.json was lost when the battery's kwsweep ran after `rm
# -rf build`, carried nothing, and turned STICK/STRIG PARTIAL (tiers-md-check
# red). RIG_CARRY survives a clean build, and git shows when it was last
# measured. Only a run that found the board writes it, so it holds only
# readings a board really produced.
RIG_CARRY = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__)))), "evidence", "kwsweep-rig-carry.json")
_RIG_TAG = "NEEDS-RIG:"
# `NEEDS-WINDOW:<state>`: a row whose input reaches openMSX only through its
# own focused window (the touchpad's pen and switch are host mouse events;
# headless, the board's mouse reaches nothing). kwsweep has no windowed runner,
# so such a row is crunch-only here (exec None, which also keeps kwknife from
# choosing it as a witness) and its verdict is carried from WIN_CARRY, a
# tracked file written from a real windowed measurement.
#
# A carried window verdict does not expire with the ROM, since pad is a leaf
# command. The file records beside the verdict a digest of `gtpad`'s own
# instructions (C-BIOS's, cbios/src/main.asm, comments and blanks stripped); a mismatch warns,
# to re-measure windowed, without dropping the verdict.
_WIN_TAG = "NEEDS-WINDOW:"
WIN_CARRY = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__)))), "evidence", "kwsweep-window-carry.json")


def _win_state(note: str) -> str | None:
    """The window state a row asks for (NEEDS-WINDOW:<state>), or None."""
    for tok in _row_prefix_tags(note):
        if tok.startswith(_WIN_TAG):
            return tok[len(_WIN_TAG):]
    return None


def _gtpad_digest() -> str:
    """sha1[:12] of gtpad's instructions: cbios/src/main.asm from `gtpad:` up to the
    first label not named gtpad*, each line's comment cut and whitespace collapsed,
    blanks dropped -- so a comment edit is not a code change, and any instruction is."""
    import hashlib
    path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__)))), "cbios", "src", "main.asm")
    keep, on = [], False
    for line in open(path, encoding="utf-8", errors="replace"):
        code = " ".join(line.split(";")[0].split())
        label = code.split(":")[0] if code and not line[0].isspace() and ":" in code else None
        if label == "gtpad":
            on = True
        elif on and label and not label.startswith("gtpad"):
            break
        if on and code:
            keep.append(code)
    if not keep:
        return "NO-GTPAD"               # refuse to digest an empty span
    return hashlib.sha1("\n".join(keep).encode()).hexdigest()[:12]


def _rigstate_of(rigs: tuple[str, ...]) -> str | None:
    """The rigfw state a rig tuple asks for, or None."""
    for r in rigs:
        if r.startswith("rig:"):
            return r[len("rig:"):]
    return None


def _plug_of(rigs: tuple[str, ...]) -> tuple[str, ...]:
    """The openMSX `plug` prologue a rig tuple asks for, or ()."""
    out = []
    for r in rigs:
        if r.startswith("plug:"):
            port, dev = r[len("plug:"):].split(",")
            out.append(f"plug joyport{port} {dev}")
    return tuple(out)


def _hold_of(rigs: tuple[str, ...]):
    """What a rig tuple asks to hold down, or None.

    One `(row, mask)` for a single key, or a tuple of them for a combo;
    `run_cases` takes either. The combo exists because Ctrl-STOP is two keys on
    different matrix rows (CTRL row 6 bit $02 + STOP row 7 bit $10). Written
    `NEEDS-HOLD:6,0x02+7,0x10`: the modifier first, because the keys go down in
    the order given and come up in reverse."""
    for r in rigs:
        if r.startswith("hold:"):
            spec = r[len("hold:"):].split("@")[0]
            keys = tuple(tuple(int(v, 0) for v in part.split(","))
                         for part in spec.split("+"))
            return keys[0] if len(keys) == 1 else keys
    return None


def _holdtime_of(rigs: tuple[str, ...]) -> tuple[float, float] | None:
    """The `@<lead>/<secs>` a hold tag carries, or None for the defaults.

    Ctrl-STOP needs both, and the defaults blank the reference's screen.
    Measured on the VG-8020 with each combination separated
    (`evidence/ctrlstop_probe.py@3934b4f4d`):
      * duration: a 2 s Ctrl-STOP reads a clean `Break in 20`; 5 s and the 12 s
        default leave the screen completely blank. CTRL alone and STOP alone at
        12 s both leave the program running to completion, so it is the combo
        and the duration, the reference's own behaviour at command level.
      * lead: pressing at the default RUN+0.3 blanks it too, while
        RUN+step+0.5 (the program already looping) is clean.
    The stop-trap arc's docstring says the same: the happy path is a brief tap
    during a delay, never a hold.
    Both are per-call `run_cases` kwargs, and the whole tag is part of the
    capture group key, so every row in a group shares them."""
    for r in rigs:
        if r.startswith("hold:") and "@" in r:
            lead, secs = r.split("@", 1)[1].split("/")
            return (float(lead), float(secs))
    return None


# A flag tag is a prefix tag that selects no apparatus: it changes how the
# screen is read, not what is plugged in.
#
# `PROVES-T3:` is a row declaring what it proves, not what it needs:
# tier_table's reached column becomes a measurement only when gate rows declare
# their keyword. Tier 3 is "handles the most common error situations", filtered
# by whether a 1985 magazine listing would plausibly hit it: Type mismatch,
# Illegal function call on a bad argument, Subscript out of range, Division by
# zero, Out of DATA, File not found. Not nesting depth 11; that is tier 5.
_FLAG_TAGS = ("NOFURN:", "PROVES-T3:")
# `PROVES-T6:<code>`: one error the reference raises for this row's form,
# matched in code and line. The code is declared on the row (e.g.
# `PROVES-T6:5`) so the tier table can join it against the measured set in
# tools/kwerrset.py; the row must run `stored` (so ` in <line>` is compared)
# and carry a `FORM:` tag. `main` refuses a row that breaks any of the three.
_T6_TAG = "PROVES-T6:"


def row_t6_code(note: str):
    """The error code a `PROVES-T6:<code>` row declares; -1 if malformed; None if
    the row makes no T6 claim.

    A leading `NOECHO:<marker>` is stepped over here, and only here: a graphics
    error returns both machines to the text screen, which clears the echoed RUN
    the reader anchors on, so those rows are read from the error message's own
    first word. `NOECHO:` must be a note's first token, and `_row_prefix_tags`
    deliberately does not step past it (that would move where `PROVES-T3:` is
    seen on every row with both)."""
    if note.startswith("NOECHO:"):
        note = note.split(None, 1)[1] if " " in note else ""
    for tok in _row_prefix_tags(note):
        if tok.startswith(_T6_TAG):
            v = tok[len(_T6_TAG):]
            return int(v) if v.isdigit() and 0 < int(v) < 256 else -1
    return None

# `FORM:<name>`: which syntactic form of its keyword a row exercises. Tier 1
# needs it because counting rows would let three rows of the same form satisfy
# N=3: `psetkw` and `psetkw_b` both drive `PSET(x,y),c`, differing only in
# which colour. The name is free text; the tier table counts distinct names per
# keyword against the form list authored in tools/kwforms.py.
_FORM_TAG = "FORM:"


def row_form(note: str) -> str | None:
    """The form name a row declares, or None. `FORM:step-relative` -> that name.

    Scans the whole note, deliberately not the prefix run: `NOECHO:` is matched
    with `startswith` and must be the note's first token, so a form tag can
    never precede it, and widening `_row_prefix_tags` to step past NOECHO would
    change where `PROVES-T3:` is seen on every row that has both. A form name
    selects no apparatus and changes no capture, so it is parsed independently
    and cannot disturb rig or flag parsing."""
    for tok in note.split():
        if tok.startswith(_FORM_TAG) and len(tok) > len(_FORM_TAG):
            return tok[len(_FORM_TAG):]
    return None


# `SUBJECT:<name>`: which statement a row is about, when it cannot be derived.
# The tier table reads the subject off the crunch body (first keyword, or a
# composite name) and that is wrong for some rows:
#
#   * `using`'s crunch body is `using "##"` and never mentions PRINT, so
#     derivation scores it for USING, a token that is not in `stmt_table`.
#
#   * `inputkw`'s body is about `INPUT #1`, but `#` is punctuation and
#     invisible to keyword matching, so it looks like bare `INPUT`.
#
#   * an exec line cannot stand in: it is dominated by apparatus (`inputkw`'s
#     opens a file, reads it, closes it and prints a length).
#
# The parents tier independently of their composites (bare print, print # and
# print using have different functions), so the distinction must survive into
# the pin. `_` becomes a space, because a note token cannot contain one:
# `SUBJECT:PRINT_USING` -> `PRINT USING`.
#
# A declared subject is validated in `tier_table.stmt_subject`, not here: a
# typo that named nothing would otherwise delete the row from its real
# keyword's evidence while looking like a tag that worked.
# `RESPOND:<lines>`: the lines a row types after `RUN`, for a program that
# blocks on the keyboard (bare console `INPUT "x";A$` and `LINE INPUT`). The
# harness types the numbered lines and `RUN` and then nothing, so such a
# program would hang.
#
# No apparatus inside the program is needed: as in
# `probes/basic/basic_probe_input.py`, the response is typed as a trailing raw
# line after `RUN`; the line editor consumes it in order, so by the time it is
# injected RUN is executing and the read is blocked, and the CR-terminated line
# lands in KEYBUF and CHGET hands it to INPUT.
#
# So a `RESPOND:` row is built as a direct case carrying its own numbered
# lines, `RUN`, and the responses (the shape `basic_probe_input.spec` returns),
# because `run_cases` appends `RUN` itself in stored mode and has no hook for
# anything after it.
#
# `_` becomes a space and `|` separates responses, since a note token can hold
# neither.
_RESPOND_TAG = "RESPOND:"


def row_respond(note: str) -> list[str] | None:
    """The lines a row types AFTER `RUN`, or None. `RESPOND:42` -> ['42']."""
    for tok in note.split():
        if tok.startswith(_RESPOND_TAG) and len(tok) > len(_RESPOND_TAG):
            return [p.replace("_", " ")
                    for p in tok[len(_RESPOND_TAG):].split("|")]
    return None


_PROGRAM_TAG = "PROGRAM:"


def row_program(note: str) -> list[str] | None:
    """The complete numbered lines a row types before its exec line, or None.

    `PROGRAM:10_REM_Z1|20_REM_Z2` -> ['10 REM Z1', '20 REM Z2'] (`_` is a
    space, the same spelling RESPOND: uses). The line numbers are part of the
    tag on purpose: bare `RENUM` is a no-op on a program that already runs
    10/20/30, so a row must be able to state 5/7/9 and read the renumbering. A
    row carrying this types the lines, then its exec line, then any RESPOND:
    lines, and never `RUN`, because these verbs are what a user types at the
    prompt."""
    for tok in note.split():
        if tok.startswith(_PROGRAM_TAG) and len(tok) > len(_PROGRAM_TAG):
            return [p.replace("_", " ")
                    for p in tok[len(_PROGRAM_TAG):].split("|")]
    return None


_SUBJECT_TAG = "SUBJECT:"


def row_subject(note: str) -> str | None:
    """The statement a row declares itself to be about, or None to derive it.

    Parsed exactly like `row_form` above, and for the same reasons: whole note,
    never the prefix run, no effect on rig or flag parsing."""
    for tok in note.split():
        if tok.startswith(_SUBJECT_TAG) and len(tok) > len(_SUBJECT_TAG):
            return tok[len(_SUBJECT_TAG):].replace("_", " ")
    return None


def _row_prefix_tags(note: str) -> tuple[str, ...]:
    """The prefix run of tags on a note, rig and flag tags in any order.

    A rig tag and a flag can both lead a note (`NEEDS-TAPE: NOFURN: ...`);
    testing `NOFURN:` with `startswith` lost the flag, and the row it was lost
    on diverged only in the reference's function-key line, a furniture
    difference reported as a defect."""
    out = []
    for tok in note.split():
        if (tok in _RIG_TAGS or tok in _FLAG_TAGS or tok.startswith(_T6_TAG)
                or tok.startswith(_HOLD_TAG) or tok.startswith(_PLUG_TAG)
                or tok.startswith(_RIG_TAG) or tok.startswith(_WIN_TAG)):
            out.append(tok)
        else:
            break
    return tuple(out)


def _row_rigs(note: str) -> tuple[str, ...]:
    """Every rig a row needs, as a stable tuple (the capture group key).

    A row can need several (`lfiles` walks a disk and prints to a printer). The
    tags are a prefix run of the note: the first token that is not a known tag
    is where the prose starts, so a note reads `"NEEDS-DISK: " "NEEDS-PRINTER:
    " "why this row..."`."""
    def _one(t):
        if t in _RIG_TAGS:
            return _RIG_TAGS[t]
        if t.startswith(_HOLD_TAG):
            return "hold:" + t[len(_HOLD_TAG):]
        if t.startswith(_RIG_TAG):
            return "rig:" + t[len(_RIG_TAG):]
        return "plug:" + t[len(_PLUG_TAG):]
    return tuple(_one(t) for t in _row_prefix_tags(note)
                 if t in _RIG_TAGS or t.startswith(_HOLD_TAG)
                 or t.startswith(_PLUG_TAG) or t.startswith(_RIG_TAG))


def _rig_kwargs(rigs: tuple[str, ...]) -> dict:
    """The run_cases kwargs those rigs need -- a fresh image and a fresh log per
    call, so two machines never share one.

    `log` forces boot-per-case: openMSX holds the log open and never truncates
    it, so batched every case captures the whole log and each row reads its
    predecessors' output as its own. Measured on `basic_probe_lptverb.py`: both
    modes still exited 0, so no exit status can catch it. `batch` is returned
    here as a kwarg and popped by `capture()`."""
    kw: dict = {}
    if "boot" in rigs:
        # A row that poisons the session rather than the screen cannot be
        # cleaned up by `reset` (`NEW`/`CLS` are typed into whatever mode the
        # previous row left behind), so the only fix is not to share a boot
        # with anyone.
        kw["batch"] = False
    if "disk" in rigs:
        kw.update(DISK_TIMING)
        kw["diska"] = _disk_image()
    if "printer" in rigs or "log" in rigs:
        path = _printer_log()
        kw["prologue"] = _printer_plug(path)
        if "log" in rigs:
            kw["capture"] = ("screen_printer", path)
            kw["batch"] = False
    if "tapew" in rigs:
        # CSAVE's output reaches the tape, not the screen: the same shape
        # `LLIST` had and the same answer, read the artefact, not the display.
        # Boot-per-case for the same reason as the printer log; `cassetteplayer
        # new` also re-creates the file each boot, so every case records onto a
        # fresh tape instead of appending to its predecessors'.
        kw.update(TAPE_TIMING)
        path = _tape_blank()
        kw["prologue"] = (f"cassetteplayer new {{{path}}}",)
        kw["batch"] = False
        kw["_tape_path"] = path
    if "tape" in rigs:
        # Both tape rigs are slow by construction: a 16000-cycle leader is ~7 s
        # of emulated time before a single byte moves, and a search reads the
        # whole tape. The disk timings are nowhere near enough; at the default
        # cap_gap both rows come back blank, which reads as a refusal.
        kw.update(TAPE_TIMING)
        kw["cassette"] = _tape_fixture()
        # Boot-per-case: the capture waits `cap_gap` (90 s) but the next case
        # is typed after `step` (5 s), while a tape read is still running, so
        # case 2 would be typed into a machine chewing through a leader (the
        # shape that blanked `open_c`'s reference screen when a slow writer sat
        # upstream of it). A fresh boot also rewinds the tape, which the bare
        # `CLOAD` row depends on.
        kw["batch"] = False
    return kw


def _drop_rig_temps() -> None:
    """Remove every private printer log, on the same `atexit` reasoning as the
    disk images."""
    while _RIG_TEMPS:
        try:
            _os.unlink(_RIG_TEMPS.pop())
        except OSError:
            pass


_RIG_TEMPS: list[str] = []


def _drop_disk_images() -> None:
    """Remove every private copy. `atexit`, not a `finally`: a run that dies
    inside the emulator must not leave 720 KB images behind, and this file has
    several early `return`s between the first mount and the report."""
    while _DISK_TEMPS:
        try:
            _os.unlink(_DISK_TEMPS.pop())
        except OSError:
            pass


_DISK_TEMPS: list[str] = []
TXTTAB = 0xF676   # sysvar: 2-byte LE pointer to the BASIC text base (both machines)

# Widest direct-mode exec line whose prompt echo still fits one SCREEN-0 row,
# so omsx_repl.screen_tail can find it. Anything wider must use mode="stored"
# (whose echoed command is the short "RUN"). Enforced at startup, see main().
#
# 36, not 38: zerobas boots at the VG-8020's 37 columns, and a line that
# exactly fills the row wraps the cursor (37 - 1 = 36). Measured: while `ZB`
# shared the typed line's row, 36-37-char rows went unreadable (the echo split)
# and a 35-char one gained a stray row break; the CR/LF after `ZB` gave the 2
# columns back. The rows moved to stored mode stay stored, which is harmless
# either way.
MAX_DIRECT_ECHO = 36
DISK_ORACLE_WIDTH = 39      # the CF-3300's boot width (measured)

# The MSX1 BASIC reserved-word set. A candidate generator only: this list
# decides what gets measured, never what the answer is. Sourced from the
# published keyword/token tables (MSX Technical Data Book; MSX2 Technical
# Handbook Table 2.20, both allowed-sources.md tier B), the same provenance the
# kwtable.inc token locks already cite.
#
# Each row: (key, crunch_body, exec_line, exec_mode, note)
#   crunch_body — stored as `1 <body>`; never executed
#   exec_line   — the Layer-2 usage; None => crunch-only (also list in SKIP_EXEC)
#   exec_mode   — "direct" (typed at the prompt) or "stored" (numbered + RUN)
#
# The exec_line for a suspected-missing word is designed against the failure
# mode in this file's header: it must distinguish real support from a
# variable/array parse. `PRINT TAB(99999)` is the counter-example of how not to
# write one.

from kwsweep_rows_1 import ROWS as _ROWS_1  # noqa: E402
from kwsweep_rows_2 import ROWS as _ROWS_2  # noqa: E402
from kwsweep_rows_3 import ROWS as _ROWS_3  # noqa: E402
from kwsweep_rows_4 import ROWS as _ROWS_4  # noqa: E402
from kwsweep_rows_5 import ROWS as _ROWS_5  # noqa: E402
from kwsweep_rows_6 import ROWS as _ROWS_6  # noqa: E402

SWEEP: list[tuple[str, str, str | None, str, str]] = (
    _ROWS_1 + _ROWS_2 + _ROWS_3 + _ROWS_4 + _ROWS_5 + _ROWS_6)

# A duplicate row key is silent and destructive: both rows would run and print
# under one name, and the pin is a dict keyed by row, so whichever finished
# last would silently replace the other's verdict, with no witness that a merge
# happened. It is one line to make impossible.
_dups = sorted({k for k in (r[0] for r in SWEEP)
                if [r[0] for r in SWEEP].count(k) > 1})
if _dups:
    raise AssertionError(
        "SWEEP has duplicate row key(s): %s -- the pin is keyed by row, so one "
        "verdict would silently replace the other" % " ".join(_dups))


# Rows deliberately not executed, with the reason surfaced in the report. Named
# explicitly so a reader can audit the exclusions instead of inferring them
# from a silent absence (no-silent-caps).
SKIP_EXEC = {k for k, _, ex, _, _ in SWEEP if ex is None}

# --------------------------------------------------------------------------
# --- CRUNCH_DIFF_PINNED: the keywords zerobas does not tokenise ------------
# The crunch layer must score. A word absent from `kwtable.inc` that is also
# crunch-only was structurally incapable of being scored: Layer 1's states are
# SAME/DIFF, and `MISSING` is a Layer 2 state that a crunch-only row never
# reaches. `main()` therefore fails on any crunch DIFF not pinned here.
#
# The "no-oracle" reasoning does not reach this layer. The rows are tagged
# NEEDS-DISK because their support oracle is a disk-equipped reference, and the
# probe declines to attribute a support difference to zerobas without one.
# Tokenising needs no disk: the reference's bytes are right there, the
# difference (a single token vs the raw ASCII of a variable name) is
# unambiguous, and it is attributable.
#
# The values are oracle-sourced: read out of the reference's own program area
# by Layer 1, the same provenance as every token in kwtable.inc.
#
# A pinned row that stops diverging is a stale pin, and this probe returns 5 on
# one. SET ($D2), IPL ($D5) and CMD ($D7) are not Disk BASIC words: the
# diskless VG-8020 answers ERR 5 to `SET`, `IPL`, `CMD` and `SET=1`, so all
# three are reserved in plain MSX BASIC and the VG-8020 is a good oracle for
# them (evidence/donothing_probe.py@3934b4f4d, four sides).
#
# SUPPORT_DIVERGENT_PINNED holds support rows that diverge on purpose, each
# with its measured why. EXTRA rows (the reference errors, zerobas does not)
# redden the sweep too, so a filed one is pinned here against its item until it
# is fixed. A pinned row that is also WEAK reads a race: it diverges in some
# batches and not in others, so its agreeing is not a stale pin.
SUPPORT_DIVERGENT_PINNED: dict[str, str] = {
    "playkw": "a PSG register race in the full sweep (see the row's WEAK note)",
    "playkw_x": "the same PSG register race as playkw (see the row's WEAK note)",
}

# The same for a run beside a newer generation (--machine). There the list compares the generation's own reference with our machine of it.
SUPPORT_DIVERGENT_NEWER: dict[str, str] = {
    "t6vpeek5": "VPEEK(16384) is a video memory cell nothing has written: the start-up's leftover differs from machine to machine",
}
# These read a sound register while the interrupt's keyboard and music work uses the sound chip's address: which of the two answers comes
# out depends on the moment, so they may agree or not.
NEWER_TIMING = ("sound_b", "playkw_f")
# Lines that are an error on an MSX1 and work from MSX2 on, where they clear the screen with the line the test looks for: there the row
# reads what the statement did.
NEWER_EXEC: dict[str, tuple[str, str]] = {
    "t6screenm5": ('SCREEN 4:A=PEEK(&HFCAF):SCREEN 0:PRINT"[4s";A;"]"', "stored"),
    "t9widthtextwidth5": ('WIDTH 41:A=PEEK(&HF3B0):WIDTH 37:PRINT"[4w";A;"]"', "stored"),
    "width_t3": ('WIDTH 80:A=PEEK(&HF3B0):WIDTH 37:PRINT"[4x";A;"]"', "stored"),
}
# No cassette port, so openMSX has no player to put a tape in.
NO_TAPE = ("Panasonic_FS-A1GT", "Panasonic_FS-A1ST")

CRUNCH_DIFF_PINNED = {
}
# `LFILES` is the control that makes this a list and not a class: it is a Disk
# BASIC word too, it is in kwtable.inc, and it crunches SAME. So "zerobas omits
# Disk BASIC's keywords" is not the finding; specific words are.


# Every entry must stay lowercase. `classify` below does `low = tail.lower()`
# and then `phrase in low`, so a capitalised entry can never match: it does not
# fail loudly, it silently reclassifies that row from `error:<phrase>` to
# `value`, which reads as "the keyword ran and printed something". This is a
# classifier vocabulary, not an assertion, so a tree-wide sweep that
# capitalises message literals must not touch it.
#
# The lowercasing stays deliberately: the class is the comparable thing here,
# and a classifier that is insensitive to case cannot be broken by a future
# wording change.
ERROR_WORDS = (
    "syntax error", "type mismatch", "overflow", "illegal function call",
    "out of memory", "undefined line", "subscript out of range",
    "division by zero", "redimensioned array", "missing operand",
    "illegal direct", "nexus", "bad file", "file not found", "disk offline",
    "device i/o error", "not found", "error",   # bare "error" last: catch-all
)
ERRMSG_LOWER = tuple(m.lower() for m in errmsg_alphabet.MESSAGES)   # longest first
assert ERROR_WORDS[-1] == "error", "the catch-all must stay last (classify splits on it)"


def tokens(raw: str | None) -> bytes | None:
    """Body tokens from a stored_line capture — the bytes after the 4-byte
    header (link + line number). None when the line was never stored (a crunch
    that errored on entry leaves the program empty)."""
    if not raw:
        return None
    b = bytes.fromhex(raw)
    return b[4:] if len(b) >= 5 else None


def marker_tail(raw: str | None, marker: str) -> str | None:
    """Rows from the one carrying `marker` to the closing prompt, '|'-joined.

    The echo-free capture. `screen_tail` anchors on the echoed command, so rows
    had to leave the display alone: `CLS`, `SCREEN`, `WIDTH` and `COLOR` erase
    or move the echo, and the capture reported ?noecho. That is this probe's
    choice of anchor, not a limit: other suites (arrays, deffn) run
    `CLS:PRINT"[";...` and read the bracketed marker straight off the screen.

    The marker must be unique per row. Without the echo there is nothing to
    prove the text came from this case rather than surviving from the last one,
    so each NOECHO row prints its own tag and this function matches it; a stale
    screen then reads as ?nomarker, a refusal, not a pass.
    """
    if raw is None:
        return None
    rows = [raw[r * omsx_repl.COLS:(r + 1) * omsx_repl.COLS].strip()
            for r in range(omsx_repl.ROWS)]
    # The last matching row, not the first. The exec line prints the marker, so
    # the marker text is also inside the echoed command. On a machine whose
    # echo survives the row's own feature (`WIDTH 37` reformats but does not
    # clear on the reference) a first match anchored on the echo and captured
    # the command plus the answer, while the side whose echo was gone captured
    # the answer alone, and the row came back DIVERGENT with both sides having
    # printed `[W 37 ]`. The output always follows the echo, so the last match
    # is the answer on both.
    idx = next((i for i in range(len(rows) - 1, -1, -1) if marker in rows[i]), None)
    if idx is None:
        return None
    out: list[str] = []
    for r in rows[idx:]:
        if r in omsx_repl.PROMPTS:
            break
        out.append(r)
    while out and out[-1] == "":
        out.pop()
    return "|".join(out)


def screen_tail_nofurn(raw: str | None, cmdline: str) -> str | None:
    """`screen_tail` with the last screen row discarded.

    The last row is machine furniture, not output. `AUTO` leaves the machine in
    line-entry mode, which never prints a closing prompt, so the ordinary tail
    runs to the bottom of the screen and collects the CF-3300's function-key
    display, which zerobas does not show. `basic_probe_lptverb.screen_rows`
    does the same `[:-1]` for the same reason.

    Position, never content: dropping a row that reads `color auto goto list
    run` is wrong, since this sweep's `keykw` row rewrites that line to `ZZQ
    auto goto list run`.

    It is kwsweep-local on purpose: `omsx_repl.screen_tail` is a shared leaf,
    and one row does not justify changing what every other probe reads. The
    echo anchor is still the harness's `_echo_idx`, so the two differ in the
    row set and in nothing else."""
    if raw is None:
        return None
    rows = [raw[r * omsx_repl.COLS:(r + 1) * omsx_repl.COLS].strip()
            for r in range(omsx_repl.ROWS)][:-1]
    idx = omsx_repl._echo_idx(rows, cmdline)
    if idx is None:
        return None
    out: list[str] = []
    for r in rows[idx + 1:]:
        if r in omsx_repl.PROMPTS:
            break
        out.append(r)
    while out and out[-1] == "":
        out.pop()
    return "|".join(out)


def printer_text(raw: str | None) -> str:
    """The PRINTER half of a `screen_printer` capture, with CR and LF VISIBLE.

    The framing is part of the answer -- `X\\r\\n` is the rule and `X` is not --
    so it may not be stripped. Same decode as `basic_probe_lptverb.prn_reading`.
    The separator is the first `7c` (a literal `|` byte), so a screen that
    contains the two characters `7c` would split in the wrong place. No row here
    types them, and the lptverb suite has relied on the same rule."""
    if raw is None:
        return "<NO CAPTURE>"
    _, _, prn = raw.partition("7c")
    if not prn:
        return "<nothing printed>"
    try:
        b = bytes.fromhex(prn)
    except ValueError:
        return "<BAD CAPTURE>"
    return "".join({13: "\\r", 10: "\\n"}.get(c, chr(c) if 32 <= c < 127 else
                                              f"\\x{c:02x}") for c in b)


def classify(raw: str | None, cmdline: str,
             marker: str | None = None,
             log: bool | str = False, nofurn: bool = False) -> tuple[str, str]:
    """(outcome_class, text) for one executed case.

    class is "value" (ran, printed something), "error:<phrase>", or "?<reason>".
    Comparing the class first keeps the sweep readable across wording
    differences between the two ROMs.

    `marker` selects the echo-free capture for rows whose own feature destroys
    the echo -- see marker_tail.

    `log` is the row saying which half it scores, and a `screen_printer`
    capture has two. The class still comes from the screen (a keyword the
    machine does not have answers `Syntax error` there and prints nothing at
    all, which is the differential) while the text compared becomes the printer
    log. Scoring the screen half of a log row would compare two blank screens
    and call it agreement."""
    if log == "tape":
        # The screen says the program ran (its class), the tape says what CSAVE
        # actually wrote (the text compared): the same division of labour as a
        # printer-log row, minus the hex, because this capture is not hex.
        screen, _, tape = (raw or "").partition(TAPE_MARK)
        cls, _ = classify(screen, cmdline, marker, log=False, nofurn=nofurn)
        if cls.startswith("?"):
            return (cls, "")
        return (cls, tape or "<no tape reading>")
    if log:
        # Both halves of a `screen_printer` capture are hex, including the
        # screen one: `__hex_v` does not come back decoded the way a plain
        # "screen" capture does. Passing the raw half straight to screen_tail
        # read `?noecho` on both sides, unreadable and so honest, but only
        # because that guard exists: with the echo anchor gone there is nothing
        # to compare, and two blank readings would otherwise agree.
        # (`basic_probe_lptverb.py` never hits this: its screen batteries take
        # the default capture and only its printer battery takes this one.)
        half, _, _ = raw.partition("7c") if raw is not None else ("", "", "")
        try:
            screen = bytes.fromhex(half).decode("latin-1") if half else ""
        except ValueError:
            screen = ""
        cls, txt = classify(screen or None, cmdline, marker)
        if cls.startswith("?") or cls.startswith("error"):
            return (cls, txt)
        return ("value", printer_text(raw))
    if marker is not None:
        tail = marker_tail(raw, marker)
        if tail is None:
            return ("?nomarker", "")
    else:
        tail = (screen_tail_nofurn if nofurn else omsx_repl.screen_tail)(raw, cmdline)
        if tail is None:
            return ("?noecho", "")
    low = tail.lower()
    for phrase in ERROR_WORDS[:-1]:
        if phrase in low:
            return (f"error:{phrase}", tail)
    # The hand list above cannot name `NEXT without FOR`, `RETURN without
    # GOSUB`, `Out of DATA`, `Can't CONTINUE`..., so a row where zerobas raised
    # one read as a value, and with the reference erroring it scored EXTRA
    # (evidence/errorarg_knife.out). The derived alphabet
    # (probes/lib/errmsg_alphabet.py) names every message either ROM prints; it
    # is consulted after the hand list and before the bare-"error" catch-all,
    # so every class string the hand list produced is unchanged.
    for msg in ERRMSG_LOWER:
        if msg in low:
            return (f"error:{msg}", tail)
    if ERROR_WORDS[-1] in low:
        return (f"error:{ERROR_WORDS[-1]}", tail)
    return ("value", tail)


def verdict(ref_cls: str, ref_txt: str, zb_cls: str, zb_txt: str,
            crunch_state: str | None) -> str:
    """The six-way call described in the module header.

    `crunch_state` ("SAME"/"DIFF"/None) separates SILENT-GAP from a plain
    DIVERGENT: when neither side errors, the answers differ, and zerobas failed
    to tokenise the word, the word is being parsed as an ordinary variable/array
    (the TIME / TAB( shape). That inference needs both layers, which is why the
    support pass runs after the crunch pass rather than standalone."""
    if ref_cls.startswith("?") or zb_cls.startswith("?"):
        return "UNREADABLE"
    ref_err = ref_cls.startswith("error")
    zb_err = zb_cls.startswith("error")
    # Agreement wins first: identical observable behaviour is decided before
    # tokenisation weighs in at all. Otherwise a word supported without a
    # kwtable entry (the INTERVAL shape, not a gap) is called SILENT-GAP while
    # both sides print identical answers.
    #
    # A DIFF crunch is then definitive: zerobas did not tokenise the word, so
    # whatever it did instead was a variable/array parse. When it then declines
    # to error, that is a silent wrong answer no matter what the reference did,
    # including when the reference itself refused the case (MKS$/MKD$ on a
    # diskless VG-8020). Checking this before the ref-vs-zb comparison stops
    # such rows being labelled "EXTRA", which would read as zerobas having a
    # feature it provably lacks.
    if not ref_err and not zb_err and ref_txt.strip() == zb_txt.strip():
        return "SUPPORTED"
    if crunch_state == "DIFF" and not zb_err:
        return "SILENT-GAP"
    if not ref_err and zb_err:
        return "MISSING"
    if ref_err and not zb_err:
        return "EXTRA"
    if ref_err and zb_err:
        # both refuse it — same class = faithful refusal, different = divergent
        return "SUPPORTED" if ref_cls == zb_cls else "DIVERGENT"
    return "SILENT-GAP" if crunch_state == "DIFF" else "DIVERGENT"


def _rom_fingerprint() -> str:
    """Hash the ROMs zerobas's machine actually loads, so a report can never be
    silently attributed to a different build. The machine XML points straight at
    build/*.rom in the project tree, so a concurrent `make` in another session
    changes the measurement target mid-flight — this is the tripwire for that."""
    root = _os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__))))
    parts = []
    for name in ("zerobas-main-eu.rom", "disk.rom"):
        p = _os.path.join(root, "build", name)
        try:
            with open(p, "rb") as fh:
                parts.append(f"{name}={hashlib.sha256(fh.read()).hexdigest()[:12]}")
        except OSError:
            parts.append(f"{name}=<missing>")
    try:
        rev = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        rev = "?"
    return f"git={rev} " + " ".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default=MACHINE,
                    help="reference machine (built-in BASIC oracle; default VG-8020)")
    ap.add_argument("--disk-machine", dest="disk_machine", default=DISK_MACHINE,
                    help="disk-equipped reference for NEEDS-DISK rows (default "
                         f"{DISK_MACHINE}); the default VG-8020 has no disk ROM, "
                         "so Disk-BASIC verbs would compare machines, not languages")
    ap.add_argument("--zb-machine", dest="zb_machine", required=True,
                    help="zerobas machine with BASIC baked into slot 0")
    ap.add_argument("--only", help="comma-separated word keys to run")
    ap.add_argument("--layer", choices=("crunch", "support", "both"), default="both")
    ap.add_argument("--boot-per-case", dest="boot_per_case", action="store_true",
                    help="isolate each case in its own boot (rule out leakage)")
    args = ap.parse_args()

    # A direct-mode line wider than one SCREEN-0 row wraps, so screen_tail can
    # never match its echo and the case reports ?noecho -> UNREADABLE. That is
    # a probe defect masquerading as a measurement, so fail loudly at startup
    # (the apparatus is part of the measurement).
    too_long = [(k, len(ex)) for k, _, ex, mode, _ in SWEEP
                if ex is not None and mode == "direct" and len(ex) > MAX_DIRECT_ECHO]
    if too_long:
        print("probe defect — direct-mode exec lines exceed one screen row "
              f"({MAX_DIRECT_ECHO} cols); use mode='stored' for these:")
        for k, n in too_long:
            print(f"    {k:9} {n} chars")
        # This exit prints a different table entirely; without a footer, a
        # runner holding a kwsweep baseline sees zero rows and cannot tell "the
        # probe measured nothing" from "I failed to parse it".
        print(probe_report.footer(
            len(too_long), 0,
            "probe defect, nothing measured: the listed words' direct-mode exec "
            "lines exceed one screen row, so their echo can never match"))
        return 2

    # A T6 row that could not prove what it declares is a probe defect, refused
    # before anything runs, never a row the tier table silently skips.
    bad_t6 = [(k, why) for k, _, _, mode, n in SWEEP if row_t6_code(n) is not None
              for why in (("not `stored` (the line would not be compared)"
                           if mode != "stored" else None),
                          ("no FORM: tag" if not row_form(n) else None),
                          ("malformed code" if row_t6_code(n) == -1 else None))
              if why]
    # ...and a tag written after the prefix run is ignored by the parser (the
    # `NOFURN:`-lost-on-the-tape-rows class): refuse it rather than lose it.
    bad_t6 += [(k, "PROVES-T6: is not in the note's prefix run, so it is ignored")
               for k, _, _, _, n in SWEEP
               if _T6_TAG in n and row_t6_code(n) is None]
    if bad_t6:
        print("probe defect — PROVES-T6: rows that cannot prove their claim:")
        for k, why in bad_t6:
            print(f"    {k:9} {why}")
        print(probe_report.footer(
            len(bad_t6), 0, "probe defect, nothing measured: malformed PROVES-T6: rows"))
        return 2

    rows = SWEEP
    if args.only:
        want = {s.strip() for s in args.only.split(",")}
        rows = [r for r in rows if r[0] in want]
        missing = want - {r[0] for r in rows}
        if missing:
            print(f"unknown word keys: {', '.join(sorted(missing))}")
            print(probe_report.footer(
                0, 0, "nothing measured: --only named word keys this sweep does "
                      "not have"))
            return 2
    batch = not args.boot_per_case
    pinned = dict(SUPPORT_DIVERGENT_PINNED)
    if args.machine != MACHINE:
        pinned |= SUPPORT_DIVERGENT_NEWER | dict.fromkeys(NEWER_TIMING, "a sound register read at a moment that differs")
        rows = [(k, c, *NEWER_EXEC[k], "NOECHO:" + NEWER_EXEC[k][0].split('PRINT"')[1][:3] + " " + n) if k in NEWER_EXEC else
                (k, c, ex, m, n.replace("+7,0x10@0.5/2.0", "+7,0x10@0.5/0.8")) for k, c, ex, m, n in rows]
    if args.machine in NO_TAPE:
        rows = [(k, c, None, m, "NOT RUN -- this machine has no cassette port. " + n) if {"tape", "tapew"} & set(_row_rigs(n)) else (k, c, ex, m, n)
                for k, c, ex, m, n in rows]

    # Find the board once, and only if a selected row needs it. With no board
    # those rows lose their exec line: crunch-only, listed with the reason
    # under NOT EXECUTED, and never scored.
    RIG = {"port": None}
    CARRY: dict[str, dict] = {}         # rig rows carrying a board-backed verdict
    if any(_rigstate_of(_row_rigs(r[4])) for r in rows if r[2] is not None):
        RIG["port"] = rigfw.find()
        print(f"rig: {RIG['port'] or 'NO BOARD -- NEEDS-RIG: rows run crunch-only'}")
        if RIG["port"] is None:
            try:
                import json as _json
                _prev = _json.load(open(RIG_CARRY))
            except (OSError, ValueError):
                _prev = {"rows": {}}
            for k, c, ex, m, n in rows:
                pr = _prev.get("rows", {}).get(k)
                if _rigstate_of(_row_rigs(n)) and ex is not None and pr \
                        and pr.get("measured"):
                    CARRY[k] = {"verdict": pr["verdict"], "measured": pr["measured"]}
            rows = [(k, c, None, m,
                     "NOT RUN -- NEEDS-RIG: no rigfw board answered `id` on "
                     "/dev/cu.usbmodem* (tools/rigfw). " + n)
                    if _rigstate_of(_row_rigs(n)) else (k, c, ex, m, n)
                    for k, c, ex, m, n in rows]

    # Window rows never execute here; each carries its windowed verdict.
    WCARRY: dict[str, dict] = {}
    if any(_win_state(r[4]) for r in rows if len(r) > 4):
        try:
            import json as _json
            _w = _json.load(open(WIN_CARRY))
        except (OSError, ValueError):
            _w = {"rows": {}}
        for k, c, ex, m, n in rows:
            pr = _w.get("rows", {}).get(k)
            if _win_state(n) and pr and pr.get("measured"):
                WCARRY[k] = pr

    fp_before = _rom_fingerprint()
    print(f"build under measurement: {fp_before}\n")

    results: dict[str, dict] = {k: {} for k, *_ in rows}

    # Route each row's reference capture to a machine that can run it. A
    # Disk-BASIC verb on a diskless reference measures the absence of a disk
    # ROM, not the absence of a language feature (see DISK_MACHINE).
    def ref_machine_for(note: str) -> str:
        return args.disk_machine if "disk" in _row_rigs(note) else args.machine

    # `run_cases` defaults to `boot=8.0`, right for the VG-8020 and ~6 s short
    # for the CF-3300, which also boots into a screen mode the scrape cannot
    # read until a `SCREEN 0`. Without these, every NEEDS-DISK row was typed
    # into an unbooted machine: layer 2 got `ref ''` -> NO-ORACLE, and layer 1
    # read TXTTAB before the line was there -> `<not stored>` -> ABSENT, which
    # called even `MKI$` absent from the reference's own keyword table.
    #
    # `mki` is in the row set as the family control: MKI$/CVI ship on both
    # sides, so when the control reports no oracle nothing else in the family
    # can be believed. The summary line (`NO-ORACLE=5`, with no MISSING count)
    # reads like a clean bill of health unless you look at which five.
    #
    # The values are the same ones basic_probe_deffn.SIDES carries for these
    # machines.
    MACH_BOOT = {"National_CF-3300": 14.0}
    MACH_RESET_PRE = {"National_CF-3300": ("", "SCREEN 0")}
    # On the newer generations SCREEN 4 and up and WIDTH 41 and up work, and would hide every row after them.
    if args.machine != MACHINE:
        MACH_RESET_PRE |= {m: ("SCREEN 0:WIDTH 37",) for m in (args.machine, args.disk_machine, args.zb_machine)}

    def capture(machine_for, specs, sel_rows, mount: bool = True, **kw):
        """Capture `specs`, split by (machine, rig) and re-interleaved in row
        order. One function for both sides on purpose: the subject side needs
        the same disk and the same printer as the reference, and two
        near-copies compare a reference holding a disk against a zerobas
        holding none.

        `mount=False` is the crunch layer, which stores a line and never runs
        it, so no row there can reach a disk or a printer."""
        out: list[str | None] = [None] * len(specs)
        keys: list[tuple[str, str]] = []
        for r in sel_rows:
            k = (machine_for(r[4]), _row_rigs(r[4]))
            if k not in keys:
                keys.append(k)
        def _group(mach, rig):
            idx = [i for i, r in enumerate(sel_rows)
                   if (machine_for(r[4]), _row_rigs(r[4])) == (mach, rig)]
            mkw = dict(kw)
            mkw["boot"] = MACH_BOOT.get(mach, 8.0)
            pre = MACH_RESET_PRE.get(mach, ())
            # The disk group compares at its oracle's width. The references
            # boot at different widths (the VG-8020 at 37, the CF-3300, the
            # disk rows' oracle, at 39) and zerobas boots at the VG's 37.
            # Measured: `files_b` compared FILES packed 2-per-line against
            # 3-per-line, a split and not a FILES defect. So zerobas's side of
            # the disk group starts at 39; a per-row `WIDTH 39` cannot do it,
            # because the change re-inits the screen on one side only and wipes
            # the anchor echo.
            if "disk" in rig and mach == args.zb_machine and args.disk_machine == DISK_MACHINE:
                pre = pre + (f"WIDTH {DISK_ORACLE_WIDTH}",)
            if pre:
                mkw["reset"] = pre + tuple(kw.get("reset", ()))
            if mount:
                mkw.update(_rig_kwargs(rig))
                # Per case, not per call: `run_cases` takes one (row, mask) or
                # None per case, aligned with `cases`. Every row in this group
                # asked for the same key (the argument is part of the group
                # key), so the list is that one hold repeated. `mount=False` is
                # the crunch layer, which stores a line and never RUNs it, so
                # there is nothing for a held key to be read by.
                held = _hold_of(rig)
                if held is not None:
                    mkw["holds"] = [held] * len(idx)
                    ht = _holdtime_of(rig)
                    if ht is not None:
                        mkw["hold_lead"], mkw["hold_secs"] = ht
                # `prologue` is a whole-call kwarg, so a plug and a printer log
                # would overwrite one another; no row asks for both, and the
                # group key would separate them anyway.
                plugs = _plug_of(rig)
                if plugs:
                    assert "prologue" not in mkw, (
                        "a NEEDS-PLUG: row cannot also need the printer rig: "
                        "both own `prologue`")
                    mkw["prologue"] = plugs
                rstate = _rigstate_of(rig)
                if rstate is not None:
                    assert "prologue" not in mkw, (
                        "a NEEDS-RIG: row cannot also plug a device or a printer: "
                        "all three own `prologue`")
                    mkw["prologue"] = rigfw.prologue(rstate)
            else:
                rstate = None
            # a rig may force its own delivery mode (see _rig_kwargs: `log` needs
            # boot-per-case or every row reads its predecessors' printer output)
            tape_out = mkw.pop("_tape_path", None)
            if tape_out is not None:
                assert len(idx) == 1, (
                    "a NEEDS-BLANKTAPE: group holds ONE row: the rig re-creates "
                    "one tape per boot, so only the last case's recording survives")
            import contextlib
            pulser = contextlib.nullcontext()
            if rstate is not None:
                rigfw.set_state(RIG["port"], rstate)
                _d, _trigs, _pulse = rigfw.parse_state(rstate)
                if _pulse:
                    pulser = rigfw.Pulser(RIG["port"], _trigs)
            try:
                with pulser:
                    got = omsx_repl.run_cases(mach, [specs[i] for i in idx],
                                              batch=mkw.pop("batch", batch), **mkw)
            finally:
                if rstate is not None:
                    rigfw.set_state(RIG["port"], "centre")
            if tape_out is not None:
                # A marker, not `screen_printer`'s `7c`: this rig takes the
                # default capture, which comes back decoded, while both halves
                # of a `screen_printer` capture are hex. Appending hex to
                # decoded text made `bytes.fromhex` fail and the row read
                # `?noecho` on both sides. A NUL cannot appear in a 40x24
                # screen scrape, so the split is unambiguous.
                got = [(g or "") + TAPE_MARK
                       + _tape_readback(tape_out, subject=mach == args.zb_machine)
                       for g in got]
            return idx, got

        # The (machine, rig) groups are independent run_cases calls, so they
        # run on a small pool: kwsweep was the critical path of every
        # ROM-change scoped run, its groups one after another. Not when a
        # hardware rig board is attached and a group drives it: the board has
        # one state. Results land by row index, so the order of completion
        # cannot reorder a row.
        hw = RIG["port"] is not None and any(_rigstate_of(rig) is not None for _, rig in keys)
        jobs = 1 if hw else max(1, int(_os.environ.get("KWSWEEP_JOBS") or 4))
        if jobs > 1 and len(keys) > 1:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
                done = list(ex.map(lambda k: _group(*k), keys))
        else:
            done = [_group(*k) for k in keys]
        for idx, got in done:
            for i, g in zip(idx, got):
                out[i] = g
        return out

    def ref_capture(specs, sel_rows, **kw):
        return capture(ref_machine_for, specs, sel_rows, **kw)

    def zb_capture(specs, sel_rows, **kw):
        return capture(lambda note: args.zb_machine, specs, sel_rows, **kw)

    # ---- Layer 1: CRUNCH ---------------------------------------------------
    if args.layer in ("crunch", "both"):
        specs = [("direct", [f"1 {body}"]) for _, body, _, _, _ in rows]
        ref_raws = ref_capture(specs, rows, mount=False, reset=("NEW",),
                               capture=("stored_line", TXTTAB))
        zb_raws = omsx_repl.run_cases(args.zb_machine, specs, batch=batch,
                                      reset=("NEW",),
                                      capture=("stored_line", TXTTAB))
        for (key, body, _, _, _), rr, zr in zip(rows, ref_raws, zb_raws):
            ref, zb = tokens(rr), tokens(zr)
            results[key]["crunch"] = (
                "SAME" if (ref is not None and ref == zb) else "DIFF",
                " ".join(f"{b:02X}" for b in ref) if ref else "<not stored>",
                " ".join(f"{b:02X}" for b in zb) if zb else "<not stored>",
                body,
            )

    # ---- Layer 2: SUPPORT --------------------------------------------------
    if args.layer in ("support", "both"):
        ex_rows = [r for r in rows if r[2] is not None]
        if ex_rows:
            specs = []
            for _, _, line, mode, _rnote in ex_rows:
                _resp = row_respond(_rnote)
                _prog = row_program(_rnote)
                if _prog:
                    # An editor row: the program goes in, the exec line edits
                    # it, and a RESPOND: line reads the result back, with no
                    # `RUN` anywhere. These verbs were closed as unrateable
                    # only because they had been measured from inside a running
                    # program.
                    if not _resp:
                        sys.exit("kwsweep: a PROGRAM: row with no RESPOND: types "
                                 "a program and never reads it back -- refusing "
                                 "rather than scoring an unread edit")
                    specs.append(("direct", _prog + [line] + _resp))
                elif _resp:
                    # Numbered lines + RUN + the responses, as a direct case,
                    # because run_cases appends RUN itself in stored mode and
                    # nothing can follow it there.
                    specs.append(("direct",
                                  [f"{10 * (i + 1)} {b}" for i, b in
                                   enumerate(omsx_repl.as_stored(line))]
                                  + ["RUN"] + _resp))
                else:
                    specs.append((mode,
                                  omsx_repl.as_stored(line) if mode == "stored"
                                  else [line]))
            ref_raws = ref_capture(specs, ex_rows,
                                   reset=("NEW", "CLS"), capture="screen")
            zb_raws = zb_capture(specs, ex_rows,
                                 reset=("NEW", "CLS"), capture="screen")
            for (key, _, line, mode, rnote), rr, zr in zip(ex_rows, ref_raws, zb_raws):
                cmd = "RUN" if mode == "stored" else line
                # NOECHO:<tag> -- this row's own feature erases or moves the
                # echoed command, so it is captured by its unique marker instead
                # (see marker_tail). Everything else keeps the echo anchor.
                mk = (rnote.split(":", 2)[1].split()[0]
                      if rnote.startswith("NOECHO:") else None)
                rrigs = _row_rigs(rnote)
                # `tapew` reads its artefact through the same two-half split as the
                # printer log, for the same reason: the verb's output is not on the
                # screen. The second half is the reading; the screen half only says
                # the program ran.
                islog = ("tape" if "tapew" in rrigs
                         else ("log" in rrigs))
                nofurn = "NOFURN:" in _row_prefix_tags(rnote)
                rc, rt = classify(rr, cmd, mk, log=islog, nofurn=nofurn)
                zc, zt = classify(zr, cmd, mk, log=islog, nofurn=nofurn)
                cs = results[key].get("crunch", (None,))[0]
                note = next(n for k, _, _, _, n in rows if k == key)
                if "disk" in _row_rigs(note) and rc.startswith("?"):
                    # The oracle for this row is the disk-equipped reference, and
                    # it produced nothing readable. Refuse to compare rather than
                    # silently fall back to the diskless default and call the
                    # resulting machine difference a language difference.
                    v = "NO-ORACLE"
                else:
                    v = verdict(rc, rt, zc, zt, cs)
                results[key]["support"] = (v, rc, rt, zc, zt, line)

    fp_after = _rom_fingerprint()

    # ---- report ------------------------------------------------------------
    print("=" * 78)
    print("LAYER 1 — CRUNCH (tokenisation only; NOT a support answer)")
    print("=" * 78)
    for key, *_ in rows:
        c = results[key].get("crunch")
        if not c:
            continue
        state, ref, zb, body = c
        print(f"{state:5}  {key:9} {body}")
        if state == "DIFF":
            print(f"           ref: {ref}")
            print(f"           zb : {zb}")

    print()
    print("=" * 78)
    print("LAYER 2 — SUPPORT (the load-bearing layer)")
    print("=" * 78)
    order = {"SILENT-GAP": 0, "MISSING": 1, "DIVERGENT": 2, "EXTRA": 3,
             "UNREADABLE": 4, "NO-ORACLE": 5, "SUPPORTED": 6}
    executed = [(key, results[key]["support"]) for key, *_ in rows
                if "support" in results[key]]
    notes = {k: n for k, _, _, _, n in rows}
    for key, s in sorted(executed, key=lambda kv: order.get(kv[1][0], 9)):
        v, rc, rt, zc, zt, line = s
        weak = notes[key].startswith("WEAK:")
        print(f"{v:10}{'  ! WEAK' if weak else '  '}  {key:9} {line}")
        print(f"            ref  [{rc}] {rt!r}")
        if v != "SUPPORTED" or weak:
            print(f"            zb   [{zc}] {zt!r}")
        if weak:
            print(f"            {notes[key]}")

    # ---- the combined view: absence (layer 1) + consequence (layer 2) --------
    # Neither layer is readable alone. Layer 1 says whether zerobas TOKENISES the
    # word; layer 2 says what a program actually observes. INTERVAL is why: SAME
    # crunch, no support. TAB( is why: value on both sides, no support.
    if args.layer == "both":
        print()
        print("=" * 78)
        print("COMBINED — tokenised? x observable consequence")
        print("=" * 78)
        print(f"{'word':10} {'crunch':7} {'support':11} consequence")
        print("-" * 78)
        for key, *_ in rows:
            c = results[key].get("crunch")
            s = results[key].get("support")
            cs = c[0] if c else "-"
            tok = {"SAME": "present", "DIFF": "ABSENT", "-": "-"}[cs]
            if s:
                sv = s[0]
                cons = f"ref {s[2]!r} vs zb {s[4]!r}" if sv != "SUPPORTED" else "match"
            else:
                sv, cons = "not-run", "crunch-only — support UNKNOWN"
            print(f"{key:10} {tok:7} {sv:11} {cons}")

    if CARRY:
        print()
        print("=" * 78)
        print(f"CARRIED -- {len(CARRY)} rig row(s): no board answered, so each keeps its "
              "last\nBOARD-BACKED verdict (Joost 2026-09-26). Not measured on this build.")
        print("=" * 78)
        for k, cv in CARRY.items():
            print(f"  {k:12} {cv['verdict']:10} measured {cv['measured']}")
    if WCARRY:
        print()
        print("=" * 78)
        print(f"CARRIED -- {len(WCARRY)} WINDOW row(s): input that reaches openMSX only "
              "through its\nfocused window; each keeps its windowed verdict and does "
              "NOT expire with the ROM\n(Joost 2026-09-28). Not measured on this build.")
        print("=" * 78)
        live = _gtpad_digest()
        for k, cv in WCARRY.items():
            print(f"  {k:14} {cv['verdict']:10} measured {cv['measured']}  "
                  f"({cv.get('source', '?')})")
            if cv.get("code_digest") != live:
                print(f"  ⚠️  {k}: gtpad CHANGED since it was measured (then "
                      f"{cv.get('code_digest')}, now {live}) -- re-measure windowed "
                      "(evidence/rigfw_window_probe.py@3934b4f4d); the verdict is kept")
    skipped = [(k, n) for k, _, ex, _, n in rows if ex is None]
    if skipped:
        print()
        print("=" * 78)
        print(f"NOT EXECUTED — {len(skipped)} words, crunch-only. Reasons below; these "
              "are\nCOVERAGE HOLES IN THIS PROBE, not evidence of support.")
        print("=" * 78)
        for k, n in skipped:
            print(f"  {k:9} {n}")

    # ---- summary + the apparatus tripwire ----------------------------------
    # WEAK rows are excluded from the tally: counting a known-false SUPPORTED
    # would overstate coverage, which is the exact error this probe was built
    # to stop making.
    tally: dict[str, int] = {}
    for key, s in executed:
        tally["WEAK(excluded)" if notes[key].startswith("WEAK:") else s[0]] = \
            tally.get("WEAK(excluded)" if notes[key].startswith("WEAK:") else s[0], 0) + 1
    print()
    print("=" * 78)
    print("SUMMARY  " + "  ".join(f"{k}={v}" for k, v in
                                  sorted(tally.items(), key=lambda kv: order.get(kv[0], 9))))
    print(f"         executed {len(executed)} / {len(rows)} words; "
          f"{len(skipped)} crunch-only")
    print("=" * 78)
    print(probe_report.footer(
        len(rows), len(executed),
        f"{len(skipped)} crunch-only word(s) carry no support reading and are "
        f"printed but not scored"))

    # ---- a machine-readable pin for `make tiers` ------------------------------
    # Every row here is a keyword, so this run is the first per-keyword
    # evidence the tier table can read without running an emulator. Written to
    # build/ (regenerated, never tracked) and only when the ROMs held still for
    # the whole run: a discarded report must not leave a pin behind.
    #
    # An `--only` run writes no pin: a run of one row
    # overwrote the full pin and tools/tier_table.py drew SQR/PAINT/MOTOR as
    # GAP from it. The reader now refuses a partial pin too, but the writer
    # must not produce one.
    if args.only:
        print("pin: NOT written -- an --only run measures a subset, and the pin "
              "is the whole sweep")
    elif fp_before == fp_after:
        import json
        import time as _time
        stmt = {key: st for key, st, *_ in rows}
        pin = {"written": _time.strftime("%Y-%m-%d %H:%M:%S"),
               "rom_fingerprint": fp_after,
               "rows": {key: {"verdict": s[0],
                              "weak": notes[key].startswith("WEAK:"),
                              # what the row claims to prove; absent = tier 1 only
                              "proves": ("T3" if "PROVES-T3:" in
                                         _row_prefix_tags(notes[key]) else
                                         "T6" if row_t6_code(notes[key]) else None),
                              # the reference error a T6 row proves
                              **({"t6code": row_t6_code(notes[key])}
                                 if row_t6_code(notes[key]) else {}),
                              # which FORM of the keyword this row exercises
                              "form": row_form(notes[key]),
                              # the statement it is about, when derivation is wrong
                              "subject": row_subject(notes[key]),
                              "stmt": stmt[key],
                              # when a rig row was really measured
                              **({"measured": _time.strftime("%Y-%m-%d %H:%M:%S")}
                                 if _rigstate_of(_row_rigs(notes[key])) else {})}
                        for key, s in executed}}
        # Rig rows with no board this run keep their last board-backed verdict,
        # visibly: `carried`, and the date of the real measurement.
        if RIG["port"] is not None:
            # a board answered: these rig verdicts are real -- keep them for
            # the runs that will not have the board (RIG_CARRY)
            _carry = {"note": "kwsweep NEEDS-RIG: verdicts from the last run that "
                              "FOUND the rigfw board; board-less runs carry these "
                              "(Joost 2026-09-26). Written by basic_probe_kwsweep.py.",
                      "rom_fingerprint": fp_after,
                      "rows": {k: {"verdict": r["verdict"], "measured": r["measured"]}
                               for k, r in pin["rows"].items() if "measured" in r}}
            try:
                with open(RIG_CARRY, "w", encoding="utf-8") as fh:
                    json.dump(_carry, fh, indent=1, sort_keys=True)
                    fh.write("\n")
            except OSError as e:
                print(f"rig carry: NOT written ({e})")
        for key, cv in CARRY.items():
            pin["rows"][key] = {"verdict": cv["verdict"], "weak": False,
                                "proves": None, "form": row_form(notes[key]),
                                "subject": row_subject(notes[key]),
                                "stmt": stmt[key], "carried": True,
                                "measured": cv["measured"]}
        for key, cv in WCARRY.items():        # the same shape
            pin["rows"][key] = {"verdict": cv["verdict"], "weak": False,
                                "proves": None, "form": row_form(notes[key]),
                                "subject": row_subject(notes[key]),
                                "stmt": stmt[key], "carried": True,
                                "measured": cv["measured"]}
        _root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        pin_path = _os.path.join(_root, "build", "kwsweep-verdicts.json" if args.machine == MACHINE
                                 else f"kwsweep-{args.machine}.json")
        try:
            _os.makedirs(_os.path.dirname(pin_path), exist_ok=True)
            with open(pin_path, "w", encoding="utf-8") as fh:
                json.dump(pin, fh, indent=1, sort_keys=True)
            print(f"pin: {len(pin['rows'])} row verdict(s) -> {pin_path}")
        except OSError as e:
            print(f"pin: NOT written ({e}) -- `make tiers` will show no kwsweep evidence")

    if fp_before != fp_after:
        print("\n*** APPARATUS WARNING — the ROMs changed DURING this run:")
        print(f"      before: {fp_before}")
        print(f"      after : {fp_after}")
        print("    Another session rebuilt the tree. DISCARD this report and re-run.")
        print(probe_report.footer(
            len(executed), 0,
            "DISCARDED: the ROMs changed during the run, so every row above was "
            "taken from more than one machine"))
        return 3

    # NEEDS-DISK rows cannot be controls: their oracle is the disk-equipped
    # reference (see DISK_MACHINE).
    controls = [k for k, _, ex, _, n in rows
                if ex is not None and n.startswith("control")]
    bad = [k for k in controls
           if results[k].get("support", ("?",))[0] != "SUPPORTED"]
    if bad:
        print(f"\n*** CONTROL GROUP FAILED: {', '.join(bad)}")
        print("    The apparatus is not measuring what it claims. Every other row "
              "in this\n    report is untrustworthy until this is explained.")
        print(probe_report.footer(
            len(executed), 0,
            f"NOT SCORED: the control group failed ({', '.join(bad)}), so the "
            f"apparatus is not measuring what it claims"))
        return 4

    # --- the crunch pin: a MISSING keyword has no other way to be scored ----
    if args.layer in ("crunch", "both"):
        diffs = {k for k in results
                 if results[k].get("crunch", (None,))[0] == "DIFF"}
        new_d = sorted(diffs - set(CRUNCH_DIFF_PINNED))
        gone = sorted(set(CRUNCH_DIFF_PINNED) - diffs)
        print("\n=== CRUNCH PIN — words the reference tokenises and zerobas "
              "does not ===")
        for k in sorted(CRUNCH_DIFF_PINNED):
            mark = "still DIFF" if k in diffs else "\U0001f7e2 NO LONGER DIFF"
            print(f"    {k:9s} {CRUNCH_DIFF_PINNED[k]:44s} {mark}")
        if new_d:
            print(f"\n*** \U0001f534 {len(new_d)} UNPINNED CRUNCH DIFF(S): "
                  f"{', '.join(new_d)}")
            print("    The reference tokenises these and zerobas does not, so "
                  "zerobas is\n    MISSING the keyword and parses it as an "
                  "ordinary VARIABLE -- the silent\n    shape this whole probe "
                  "exists to catch (TIME, TAB(). Implement it, or\n    pin it in "
                  "CRUNCH_DIFF_PINNED with its oracle-measured token and a why.")
            return 5
        if gone:
            print(f"\n*** \U0001f534 {len(gone)} PIN(S) NO LONGER DIVERGE: "
                  f"{', '.join(gone)}")
            print("    Good news, and it must be BOOKED: drop them from "
                  "CRUNCH_DIFF_PINNED,\n    or a stale pin hides the next real "
                  "one.")
            return 5

    # --- the support pin ----------------------------------------------------
    # No support verdict could otherwise fail this gate: a row that turned
    # DIVERGENT printed and the run still exited 0 (t8openappend2, `OPEN
    # "X.TXT" FOR APPEND AS 1,2`, which reads 2 on the CF-3300, read 53 on ours
    # and rode four green FULL batteries). A DIVERGENT row now fails when both
    # sides gave a real reading, the shape a regression has, unless it is
    # pinned below with its why. A blank or unreadable side is reported, not
    # failed: in batch mode the reference's capture can miss (chanfor read
    # blank on the CF-3300 and right on ours, and SUPPORTED alone).
    if args.layer in ("support", "both"):
        import re                                   # (not imported at module level)

        def _readable(txt):
            t = re.sub(r"color\s+auto\s+goto\s+list\s+run", " ", str(txt or ""))
            return bool(re.search(r"[0-9A-Za-z]", re.sub(r"[|\s]+", " ", t)))
        regress = []
        for key, *_ in rows:
            sv = results[key].get("support")
            if (sv and sv[0] == "DIVERGENT" and key not in pinned
                    and _readable(sv[2]) and _readable(sv[4])):
                regress.append(key)
            # EXTRA (the reference errors and zerobas does not) is a divergence
            # too, twice measured hiding a real one
            # (evidence/errorarg_knife.out,
            # evidence/defusrrange_knife.out@a5bdd1314). zerobas's side is typically
            # blank (no message), so only the reference's side has to be
            # readable.
            elif (sv and sv[0] == "EXTRA" and key not in pinned
                    and _readable(sv[2])):
                regress.append(key)
        if regress:
            print(f"\n*** \U0001f534 {len(regress)} UNPINNED SUPPORT DIVERGENCE(S) "
                  f"(DIVERGENT: both sides read; EXTRA: the reference errored): "
                  f"{', '.join(regress)}")
            print("    A row the reference and zerobas BOTH answered, differently. "
                  "Fix it, or pin it in\n    SUPPORT_DIVERGENT_PINNED with its "
                  "measured why.")
            return 6
        stale = sorted(k for k in pinned
                       if (results.get(k, {}).get("support") or ("-",))[0] == "SUPPORTED"
                       and k not in NEWER_TIMING and not notes.get(k, "").startswith("WEAK:"))
        if stale:
            print(f"\n*** \U0001f534 {len(stale)} SUPPORT PIN(S) NO LONGER DIVERGE: "
                  f"{', '.join(stale)} -- book it: drop the pin")
            return 6

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
