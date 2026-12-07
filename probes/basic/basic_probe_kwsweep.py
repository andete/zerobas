#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Keyword-completeness SWEEP — the MSX1 BASIC reserved-word denominator.

WHY THIS EXISTS
===============
zerobas has twice discovered a missing keyword *by accident*, and both had the
same silent shape — the word parses as an ordinary VARIABLE, so nothing errors
and the program just computes the wrong answer:

  * `TIME`  — found as collateral during the T3 KEY slice (20e04b4). `TIME`
    parses as the variable `TI`, reads 0 forever, and `IF TIME-T<400 GOTO`
    becomes an infinite loop.
  * `TAB(`  — found 2026-07-26 while auditing coverage. Worse: it was recorded
    as "already faithful (NO work)" in docs/spec-basic-df2-2-intarg-coercion.md
    §1.2 because `PRINT TAB(99999)` raises ERR 6 on BOTH sides. It does so for
    the WRONG REASON — zerobas has no `TAB(`, so `TAB` is an ARRAY and the
    subscript bound-check produces the same error code. The probe agreed; the
    feature is absent.

This probe closes that discovery channel by measuring the WHOLE reserved-word
set at once, so "complete MSX1 BASIC" finally has an honest denominator.

TWO LAYERS, BECAUSE ONE IS NOT ENOUGH
=====================================
The `INTERVAL` retraction (60e0ab6) is the standing lesson: a crunch probe
answers a TOKENISATION question, not a SUPPORT question. `INTERVAL` is absent
from every MSX1 keyword table — it is not a keyword at all, it is the
reserved-word compound `INT`+"ER"+`VAL` — and it works perfectly on the
VG-8020. "Absent from the keyword table" != "absent from the language."

The `TAB(` case is the mirror-image trap: identical OBSERVED BEHAVIOUR on one
probe, for structurally different reasons.

So every word is measured twice, and the two layers are reported separately:

  Layer 1 CRUNCH  — store `1 <body>` (tokenised into the program area, never
                    executed) and diff the token bytes ref vs zerobas. Reuses
                    basic_probe_crunch's stored-line capture wholesale.
  Layer 2 SUPPORT — EXECUTE a usage chosen so that "parses as a variable/array"
                    yields a VISIBLY DIFFERENT answer than real support, then
                    compare the OUTCOME CLASS (value vs which error) rather than
                    raw text — zerobas's error wording is lowercase by design
                    (a documented divergence), so a raw text diff would flag
                    every case and classify nothing.

Layer 2 is the load-bearing one. Layer 1 alone would have mis-called both
`INTERVAL` (absent token, works) and `TAB(` (present-looking, absent feature).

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
    python3 probes/basic/basic_probe_kwsweep.py --zb-machine C-BIOS_MSX1_EU_REPACK_DISK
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

import errmsg_alphabet  # D-KWERRWORDS: the derived alphabet, both ROMs' message texts
import cas_decode  # reads the recording back -- the NEEDS-BLANKTAPE: capture
import cas_encode  # the clean-room .cas encoder -- the NEEDS-TAPE: fixture
from bas_tokenise import make_multiline_program
import omsx_repl  # typing-free KEYBUF-injection REPL driver
import rigfw  # the RP2040-Zero input rig (tools/rigfw) -- NEEDS-RIG: rows
import probe_report  # 🔴 D-KWFOOT: I3 -- every exit path that prints
                      # rows ends with a POSITIVE statement of what it measured

MACHINE = "Philips_VG_8020"
# A DISK-EQUIPPED reference, for the rows whose verbs live in Disk BASIC.
#
# This exists because the first full run tripped its own control group: `mki`
# (MKI$, which zerobas implements correctly) came back as the reference raising
# `Illegal function call` while zerobas printed the right answer. The language was
# never the asymmetry — the MACHINES were. The default reference is a DISKLESS
# VG-8020, while the zerobas side is C-BIOS_MSX1_EU_REPACK_**DISK**, so every
# MK$/CV/Disk-BASIC row was comparing "no disk ROM" against "disk ROM" and
# attributing the difference to zerobas. Rows tagged NEEDS-DISK: get their
# reference capture from this machine instead.
#
# 🟢 STATUS 2026-09-12 (D-KWDISK): THE ORACLE READS, AND THE NOTE THAT SAID IT
# DOES NOT IS RETRACTED HERE. The 2026-07-26 filing — "does NOT yet yield a
# readable SCREEN-0 capture ... reports NO-ORACLE rather than a verdict" — was
# already falsified by D-KWORACLE's `MACH_BOOT` / `MACH_RESET_PRE` fix below (a
# 14 s boot and a `SCREEN 0`), which is what `mki` `mks` `mkd` `cvs` `cvd` `cvi`
# now return real verdicts through. The sentence survived the fix that killed it
# [[a-fix-falsifies-the-justification-beside-it]]; NO-ORACLE is still the answer
# when the capture really is unreadable, but that is now an exception, not the
# expected state.
DISK_MACHINE = "National_CF-3300"

# 🔴 AND THE SECOND HALF OF THE SAME BLOCKER: A DISK-EQUIPPED MACHINE WITH NO
# DISK IN IT. Until 2026-09-12 this file named neither `diska` nor an image, so
# every Disk-BASIC row was measured on two machines with an EMPTY drive — which
# is why `DSKF(0)` read 0 and got filed as "reads 0, exactly what a stub reads".
# It reads 707 with the image in. The fixture was never missing: `disk/test720.dsk`
# (`make test-dsk`, tools/make_test_dsk.py) carries TEST.BIN, HI.TXT, PROG.BIN,
# PROG.BAS and PROG2.BAS with known contents, and `ramfree-acceptance` has mounted
# it for months [[a-justification-parenthesis-is-an-unrun-claim]].
# ⚠️ A PRIVATE COPY PER RUN, NEVER THE ORIGINAL: `kill` deletes a file, `copy`,
# `save`, `bsave` and `close` add one, and `dsko` rewrites the first byte of the
# root directory. The image is generated, so `make kwsweep` must declare
# `$(DISK_TEST_DSK)` — `diskdep-check` refuses a target that names it without.
DISK_TEST_DSK = _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__)))), "disk", "test720.dsk")

# 🔴 THE DISK ROWS NEED TIME, AND THE FAILURE LOOKS EXACTLY LIKE A REFUSAL.
# At the shared default (`cap_gap` 2.5) every WRITING row came back BLANK on the
# CF-3300 — no marker, no error, no prompt — which reads as "the reference
# declines this verb" and would have published five divergences that are pure
# apparatus. The capture was simply firing before a real FAT write finished.
# Measured: at `cap_gap` 8 the reference still blanks on all five; at 12/3.5 both
# machines answer; 20/5 is the proven setting and the cost is EMULATED time, not
# wall time. Applied to the NEEDS-DISK group only [[apparatus-is-part-of-the-measurement]].
# 🔴 D-KWRUNFILE: `step` WENT 5.0 -> 8.0, AND `open_c` IS WHY -- TWICE. A case
# SLOWER THAN `step` has its SUCCESSOR typed into a still-running program, and on
# the CF-3300 a row with two open/write/close cycles sits right at the 5 s edge:
# `open_c` read cleanly alone and came back with a BLANK REFERENCE SCREEN as the
# disk group grew, once when `bsave_b` joined it and again when the RUN/LOAD rows
# did. Shrinking the row fixed it the first time and did not the second -- the
# fix belongs to the GROUP, not to whichever row happens to be at the edge.
DISK_TIMING = dict(step=8.0, cap_gap=20.0, timeout=900.0)


def _disk_image() -> str:
    """A writable private copy of the test image, mounted for ONE machine's run.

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
# and not the disk ones [[apparatus-is-part-of-the-measurement]].
# 🔴 `run_gap` IS THE RUN->CAPTURE BUDGET AND THE TAPE ROWS NEEDED ONE
# (D-CAPGAP, fixed 2026-09-23). `cap_gap` is the gap AFTER the capture and buys
# a slow case nothing; the budget was `step` (5 s), which does not cover a tape
# SEARCH -- a 16000-cycle leader alone is ~7 emulated seconds per file and
# `cload` has to skip ZQ to reach ZR.
# 🎯 WHAT IT WAS HIDING WAS A REAL DEFECT, AND A VACUOUS AGREEMENT WAS HIDING IT:
#     ref  'Skip :ZQ'            zb  'Skip :ZQ'            -> SUPPORTED
# Both machines were captured MID-SEARCH, so they agreed on the shared prefix.
# With a real budget the reference finishes and finds the file while we fail:
#     ref  'Skip :ZQ|Found:ZR'   zb  'Skip :ZQ|load error' -> MISSING
# That is this tree's own do-not-award shape: two machines agreeing about
# nothing [[a-case-that-agrees-can-agree-for-the-wrong-reason]], on one of its
# named DENOMINATORS -- exactly the hole the denominator exists to close.
# 🔴 AND IT IS HERE, ON THE TAPE ROWS, RATHER THAN ON THE SUITE. A blanket
# `run_gap` FIXES `cload` AND BREAKS FOUR OTHER ROWS: `stick_hold`,
# `strig_hold`, `onstrig` and `onstrig_b` are `NEEDS-HOLD:` rows, the hold is
# pressed at the capture slot MINUS `step`, and `run_gap` raises that slot --
# so a wide budget moves the PRESS past the program's own 120-tick sampling
# window and all four reference readings flip from held (1/-1) to idle (0).
# MEASURED at ZEROBAS_RUN_GAP=90: `[2d 1 ]`->`[2d 0 ]`, `[1w-1 ]`->`[1w 0 ]`,
# `[1x-1 ]`->`[1x 0 ]`, `[1y 1 ]`->`[1y 0 ]`. **Those four are the instrument
# breaking, not the truth emerging** -- the opposite direction from `cload`, in
# the same run. A per-SUITE budget cannot tell them apart; a per-RIG one can.
TAPE_TIMING = dict(step=5.0, cap_gap=90.0, run_gap=60.0, timeout=1200.0)
TAPE_MARK = "\x00TAPE\x00"
TAPE_NAME = "ZQ"
TAPE_PROGRAM = make_multiline_program([(10, 'PRINT"[Z9]"')], 0x8001)
# 🎯 D-KWTAPE4: A SECOND FILE, AND IT IS WHAT MAKES EITHER `CLOAD` FORM MEAN
# ANYTHING. With ONE file on the tape a named `CLOAD"ZQ"` and a bare `CLOAD` both
# read the same first file and print the same `Found:ZQ` -- two forms, one
# reading, and a CLOAD that ignored its name argument passed both. `ZR` sits
# SECOND, so the named row has to SEARCH PAST a non-matching file to reach it and
# the bare row takes `ZQ` because it is simply the NEXT one.
TAPE_NAME2 = "ZR"
TAPE_PROGRAM2 = make_multiline_program([(10, 'PRINT"[Z8]"')], 0x8001)


def _tape_fixture() -> str:
    """A PREPARED tape for a reading row: a clean-room `.cas` carrying one known
    program under a known name, fresh per machine like the disk images.

    🎯 The program prints a MARKER, so a row can do more than reach `Ok`: the
    reference announces `Found:ZQ` on the screen as it reads, which is the
    machine's own witness that the verb did something and not merely parsed."""
    fh = tempfile.NamedTemporaryFile(suffix=".cas", delete=False)
    # Two logical images back to back IS a two-file tape: each is
    # `sync+header+sync+data`, which is exactly how a multi-program .cas is laid
    # out. Nothing in the encoder needed changing.
    # 🔴 CSAVE-FAITHFUL -- SEVEN TRAILING $00, NOT 16 AND NOT 0 -- AND THIS FIXTURE WAS NOT, WHICH IS
    # WHAT THE `cload` ROW WAS ACTUALLY MEASURING (D-CLOADSKIP, 2026-09-23).
    # `cas_encode.build_cas_basic` appends 16 $00 bytes after the end-link for
    # SINGLE-file framing. On a MULTI-file tape those unread pad bytes leave a
    # SKIPPED tokenised file mid-block so the next TAPION cannot relock -- which
    # `cload.asm`'s `cas_skip_data` states as its own assumption ("assumes the
    # tokenised data block ENDS at the $0000 end-link ... cas_encode's
    # single-file 16-byte pad would leave slack"), and which
    # `basic_probe_cas_match.py:tok_file_nopad` had already built a helper to
    # avoid. This probe kept using the padded builder, so `CLOAD"ZR"` was being
    # asked to skip a file that a real CSAVE never writes.
    # 🔴 D-CASRELOCK (2026-09-28): AND THE UNPADDED FORM WAS NOT FAITHFUL EITHER.
    # "Real CSAVE tapes have no such pad" came from OUR save.asm; decoded off the
    # recordings, CSAVE writes the end-link then SEVEN $00 on the VG-8020, the
    # CF-3300 and zerobas (scratchpad/csavetail_probe.out). On the unpadded tape
    # the VG-8020 never returned from `CLOAD"ZR"` -- `Found:ZR` and no `Ok`, even
    # at 200 s -- and these rows AGREED ANYWAY, because both sides are read
    # mid-search (`Skip :ZQ`). kwtime could not time the reference at all. On
    # the faithful tape zerobas read `load error`: the D-CLOADSKIP defect was
    # real, and is fixed in tape/tape.asm (CAS_SKIP).
    fh.write(cas_encode.build_cas_basic_csave(TAPE_NAME, TAPE_PROGRAM)
             + cas_encode.build_cas_basic_csave(TAPE_NAME2, TAPE_PROGRAM2))
    fh.close()
    if not _TAPE_TEMPS:
        atexit.register(_drop_tape_temps)
    _TAPE_TEMPS.append(fh.name)
    return fh.name


def _tape_blank() -> str:
    """A path for a BLANK recording tape. openMSX's `cassetteplayer new` creates
    the file itself, so this hands back a name that does NOT exist yet -- for this
    rig the fixture IS the absence."""
    fh = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    fh.close()
    _os.unlink(fh.name)
    if not _TAPE_TEMPS:
        atexit.register(_drop_tape_temps)
    _TAPE_TEMPS.append(fh.name)
    return fh.name


def _tape_readback(path: str, subject: bool = False) -> str:
    """The BYTES on the recorded tape, as one hex string -- this rig's reading.

    🔴 IT IS DECODED IN PYTHON, NOT HEXED THROUGH Tcl like the printer log: a
    recording is ~580 KB, and the `screen_printer` capture would push more than a
    megabyte of hex per case through the control socket. The probe created the
    file, so it can simply read it."""
    # 🔴 AN ABSENT TAPE IS AN APPARATUS FAILURE, NOT A READING, and it must not be
    # allowed to look like one: the first cut RETURNED "<no tape written>" and the
    # row scored SUPPORTED because both sides returned it -- two missing fixtures
    # agreeing with each other. (The cause was this rig recovering the path by
    # slicing its own Tcl string at the wrong offset.)
    # 🔴 D-KNIFENOREAD (2026-09-24): BUT ONLY ON THE REFERENCE. The knife cuts
    # CSAVE on the SUBJECT side and the subject then writes no tape -- which is
    # exactly the defect this row exists to see, and the blanket refusal turned
    # it into "nothing was measured" (and the knife scored that as proof). A
    # reference that records nothing IS a broken rig; a subject that records
    # nothing is a READING, and it can never agree with the reference's real
    # tape, so the two-missing-fixtures trap above stays shut.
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


# 🔴 THE PRINTER IS A RIG TOO, AND ITS ABSENCE IS A HANG, NOT A BLANK.
# Measured (scratchpad/kwdrain_lptchk.py): with a printer PLUGGED, `LPOS(0)`
# reads 0 at rest, 3 after `LPRINT"ABC";` and 7 after seven bytes, IDENTICALLY on
# zerobas and the VG-8020. With NOTHING on the port the same rows produce no
# output at all -- the LSTOUT hazard the TODO warned about is real, and it is why
# the plug is load-bearing rather than decoration.
# 🎯 AND THE LOG IS NOT NEEDED FOR THESE TWO. `LPOS` is the head's COLUMN and it
# reaches the SCREEN, so the filed blocker ("a reader for the PRINTER LOG -- the
# output never reaches the screen") is true of the printed TEXT and not of these
# rows. `LLIST` and `LFILES` DO need the log (their subject is the text), and the
# slice that adds a `screen_printer` capture group is the one to take them.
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


# 🟢 D-KWLOG (2026-09-13): `NEEDS-LOG:` IS THE THIRD RIG, and it is a CAPTURE
# rather than a device -- it implies the printer plug and then READS the log
# instead of merely keeping the port ready. `LLIST` is why: measured, the program
# STOPS at it on both machines so nothing reaches the screen, direct mode has no
# program to list, and its printed bytes are IDENTICAL on both. The verb is fine;
# what it lacked was a path from the verb to a reading
# (scratchpad/kwdrain_llistchk.out).
# 🟢 D-KWTAPE2: `NEEDS-TAPE:` mounts a PREPARED tape carrying a known program.
# A WRITING row would need the opposite fixture -- a blank tape openMSX creates --
# and no row needs one yet, because CSAVE turns out to have no screen-observable
# consequence at all (see the item): that rig arrives with the row that uses it.
# 🟢 D-KWAUTO: `NEEDS-BOOT:` IS THE SEVENTH RIG AND THE SMALLEST -- it asks for
# NOTHING but a boot of its own. Every other rig that needs boot-per-case gets it
# as a SIDE EFFECT of the device it wants (the printer log is never truncated, a
# blank tape must be re-created), so a row whose only requirement is isolation had
# no way to say so and had to be LAST BY PLACEMENT instead. `AUTO` is why: it
# leaves the machine in LINE-ENTRY MODE, which ate 21 following rows once, and
# placement can only ever protect ONE such row.
_RIG_TAGS = {"NEEDS-DISK:": "disk", "NEEDS-PRINTER:": "printer",
             "NEEDS-LOG:": "log", "NEEDS-TAPE:": "tape",
             "NEEDS-BLANKTAPE:": "tapew", "NEEDS-BOOT:": "boot"}

# 🟢 D-KWHOLD: THE SIXTH RIG IS THE KEY MATRIX, AND IT IS THE ONLY ONE THAT TAKES
# AN ARGUMENT. `NEEDS-HOLD:<row>,<mask>` holds ONE matrix bit down for the whole
# of the case's RUN -- row 8 bit 0 is the SPACE bar, row 8 bits 4/5/6/7 are
# left/up/down/right, row 6 bit $20 is F1 (the published MSX work-area layout, and
# the same constants basic_probe_input_devices.py and basic_probe_key_trap.py
# already drive).
# 🔴 IT EXISTS BECAUSE KEYBUF INJECTION CANNOT REACH A MATRIX SCAN. Every other
# delivery here writes DECODED characters into the ROM's type-ahead buffer, which
# bypasses the matrix entirely -- so STICK/STRIG (GTSTCK/GTTRIG) and the ON KEY /
# ON STRIG traps read IDLE no matter what the driver "types", and idle is 0, which
# is exactly what a stub returns [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
# `omsx_repl.run_cases` has carried the `holds=` seam since the input-devices arc;
# this only routes it per row.
# ⚠️ THE ARGUMENT IS PART OF THE GROUP KEY, so two rows holding DIFFERENT keys are
# captured in different batches -- one `holds` value per batch is all the timeline
# can express.
_HOLD_TAG = "NEEDS-HOLD:"

# 🟢 D-KWPLUG: THE SEVENTH RIG PLUGS A DEVICE INTO A JOYSTICK PORT.
# `NEEDS-PLUG:<port>,<device>` becomes openMSX's `plug joyport<port> <device>`,
# run ONCE before the timeline (the connectors exist at script start, so this
# needs no scheduling).
# 🔴 IT EXISTS BECAUSE A DEVICE THAT IS MERELY PLUGGED ALREADY CHANGES WHAT THE
# REFERENCE REPORTS, AND NOTHING ELSE HERE CAN DRIVE ONE. openMSX offers no host
# mouse or paddle to turn, so a PDL value cannot be DRIVEN -- but a plugged paddle
# reads **128** where an empty port idles at 255, and an arkanoidpad answers
# PAD(0) = -1 where an empty port reads 0. Those are the only teeth PDL and PAD
# have: their unplugged rows read the IDLE line, and 255 is as much a constant as
# 0 is [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
# The values are `basic_probe_input_devices.py`'s own measured table (its PHASE D
# and PHASE E), not guesses.
_PLUG_TAG = "NEEDS-PLUG:"

# 🟢 D-RIGFW: THE EIGHTH RIG IS A REAL USB JOYSTICK. `NEEDS-RIG:<state>` puts the
# RP2040-Zero (tools/rigfw/rigfw.ino, driven by probes/lib/rigfw.py) into a
# state -- `upright`, `trig1`, `downleft+trig2` -- BEFORE each machine's boot and
# holds it for the whole group, then centres it. The prologue binds openMSX's
# `msxjoystick1` (port A) to that host stick.
# 🔴 IT EXISTS BECAUSE NOTHING ELSE CAN MOVE A JOYSTICK PORT. Every STICK/STRIG
# row before it read the KEYBOARD forms (n=0) or the idle 0 a stub returns;
# openMSX's Tcl cannot drive a joystick (D-RIGBLOCK), and the PSG-latch injection
# fakes a TRIGGER behind GTTRIG's back but never a direction. The board is a
# genuine HID device, so SDL enumerates it even headless (measured, D-RIGFW).
# ⚠️ THE STATE IS WRITTEN INTO THE PROLOGUE TEXT (`set ::zb_rig_state ...`) so
# that the reference cache keys on it: the board is set OUTSIDE run_cases, and
# two groups with different states would otherwise share one cached answer.
# ⚠️ NO BOARD, NO NEW READING: without a board answering `id`, these rows run
# crunch-only. 🏗️ Joost, 2026-09-26: *"carry last verdict; ask me to plug in the
# board when really needed"* -- he does not keep the board attached. So each one
# CARRIES its last board-backed verdict from the previous pin, marked `carried`
# with the date it was really measured, and the report lists them apart; a row
# never measured on the board stays unscored. A carried verdict is from an OLDER
# build by construction -- plug the board in when a change touches STICK/STRIG.
# 🔴 THE CARRY LIVES IN A TRACKED FILE, NOT IN THE PIN. The first cut carried
# from build/kwsweep-verdicts.json and was proven with `ZEROBAS_RIG=off` at the
# prompt -- then the battery's own kwsweep, which runs after `rm -rf build`, found
# no pin, carried nothing, and turned STICK/STRIG PARTIAL (tiers-md-check red).
# RIG_CARRY survives a clean build, and git shows when it was last measured. It
# is written ONLY by a run that found the board, so it only ever holds readings
# a board really produced.
RIG_CARRY = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__)))), "scratchpad", "kwsweep-rig-carry.json")
_RIG_TAG = "NEEDS-RIG:"
# 🪟 D-PADWIN: `NEEDS-WINDOW:<state>` -- a row whose input reaches openMSX ONLY
# through its own focused WINDOW (the touchpad's pen and switch are host mouse
# events; headless, the board's mouse reaches nothing). kwsweep has no windowed
# runner, so such a row is CRUNCH-ONLY in SWEEP (exec None -- which is also what
# keeps kwknife from ever choosing it as a witness) and its verdict is CARRIED
# from WIN_CARRY, a tracked file written from a real windowed measurement.
# 🏗️ Joost, 2026-09-28: *"as pad is very much a leaf command it makes sense to
# have a stored verdict, having it go invalid on any rom change seems harsh"* --
# so a carried window verdict does NOT expire with the ROM. What it records
# beside the verdict is a digest of `gtpad`'s own INSTRUCTIONS (tape/tape.asm,
# comments and blanks stripped), and a mismatch WARNS -- re-measure windowed --
# without dropping the verdict.
_WIN_TAG = "NEEDS-WINDOW:"
WIN_CARRY = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__)))), "scratchpad", "kwsweep-window-carry.json")


def _win_state(note: str) -> str | None:
    """The window state a row asks for (NEEDS-WINDOW:<state>), or None."""
    for tok in _row_prefix_tags(note):
        if tok.startswith(_WIN_TAG):
            return tok[len(_WIN_TAG):]
    return None


def _gtpad_digest() -> str:
    """sha1[:12] of gtpad's instructions: tape/tape.asm from `gtpad:` up to
    `tape_end:`, each line's comment cut and whitespace collapsed, blanks
    dropped -- so a comment edit is not a code change, and any instruction is."""
    import hashlib
    path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__)))), "tape", "tape.asm")
    keep, on = [], False
    for line in open(path, encoding="utf-8", errors="replace"):
        code = " ".join(line.split(";")[0].split())
        if code.startswith("gtpad:"):
            on = True
        elif code.startswith("tape_end:"):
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

    ONE `(row, mask)` for a single key, or a TUPLE of them for a combo --
    `run_cases` takes either. 🔴 D-KWSTOP: the combo exists because Ctrl-STOP is
    TWO keys on DIFFERENT MATRIX ROWS (CTRL row 6 bit $02 + STOP row 7 bit $10),
    which is the whole reason `ON STOP GOSUB` had no row while its five sibling
    trap composites got theirs. Written `NEEDS-HOLD:6,0x02+7,0x10`: the MODIFIER
    FIRST, because the keys go down in the order given and come up in reverse."""
    for r in rigs:
        if r.startswith("hold:"):
            spec = r[len("hold:"):].split("@")[0]
            keys = tuple(tuple(int(v, 0) for v in part.split(","))
                         for part in spec.split("+"))
            return keys[0] if len(keys) == 1 else keys
    return None


def _holdtime_of(rigs: tuple[str, ...]) -> tuple[float, float] | None:
    """The `@<lead>/<secs>` a hold tag carries, or None for the defaults.

    🔴 D-KWSTOP: CTRL-STOP NEEDED BOTH, AND THE DEFAULTS BLANK THE REFERENCE'S
    SCREEN. Measured on the VG-8020 with every combination separated one at a
    time (`scratchpad/ctrlstop_probe.py`):
      * the DURATION -- a 2 s Ctrl-STOP reads a clean `Break in 20`; 5 s and the
        12 s default leave the screen COMPLETELY BLANK. CTRL alone and STOP alone
        at 12 s both leave the program running to completion, so it is the COMBO
        and it is the DURATION, and it is the reference's own behaviour at
        command level rather than an injection fault.
      * the LEAD -- pressing at the default RUN+0.3 blanks it too, while
        RUN+step+0.5 (the program already looping) is clean.
    The stop-trap arc's own docstring says the same from the other side: the
    happy path appears with a brief TAP during a delay, never a hold.
    ⚠️ Both are per-CALL `run_cases` kwargs, and the whole tag is part of the
    capture GROUP KEY, so every row in a group shares them."""
    for r in rigs:
        if r.startswith("hold:") and "@" in r:
            lead, secs = r.split("@", 1)[1].split("/")
            return (float(lead), float(secs))
    return None


# A flag tag is a prefix tag that selects no apparatus -- it changes how the
# SCREEN is read, not what is plugged in.
# 🟢 D-KWT3 (2026-09-13, Joost: "add more tests for each keyword proving the
# tier"): `PROVES-T3:` is a row DECLARING WHAT IT PROVES, not what it needs.
# tier_table's own source says the reached column "becomes a measurement only when
# gate rows declare their keyword" -- this is that declaration, made by a row we
# WROTE rather than inferred from a suite we hope is load-bearing.
# 🎚️ TIER 3 is "handles the most common error situations", and the legend's own
# test is the filter: *would a 1985 magazine listing plausibly hit this?* -- Type
# mismatch, Illegal function call on a bad argument, Subscript out of range,
# Division by zero, Out of DATA, File not found. Not nesting depth 11; that is
# TIER 5 and does not belong on one of these rows.
_FLAG_TAGS = ("NOFURN:", "PROVES-T3:")
# 🏗️ D-KWT6 (Joost, 2026-09-27): `PROVES-T6:<code>` -- one error the REFERENCE
# raises for this row's FORM, matched in code AND line. The code is DECLARED on the
# row (e.g. `PROVES-T6:5`) so the tier table can join it against the measured set
# in tools/kwerrset.py; the row must run `stored` (so ` in <line>` is compared) and
# carry a `FORM:` tag. `main` refuses a row that breaks any of the three.
_T6_TAG = "PROVES-T6:"


def row_t6_code(note: str):
    """The error code a `PROVES-T6:<code>` row declares; -1 if malformed; None if
    the row makes no T6 claim.

    🔴 A LEADING `NOECHO:<marker>` IS STEPPED OVER HERE, AND ONLY HERE (D-KWT6
    batch 7, 2026-09-27). A graphics error returns BOTH machines to the text
    screen, which clears the echoed RUN the reader anchors on, so those rows are
    read from the error message's own first word. `NOECHO:` must be a note's
    FIRST token, and `_row_prefix_tags` deliberately does not step past it (that
    would move where `PROVES-T3:` is seen on every row with both) -- so the T6
    reader skips it itself and nothing else changes."""
    if note.startswith("NOECHO:"):
        note = note.split(None, 1)[1] if " " in note else ""
    for tok in _row_prefix_tags(note):
        if tok.startswith(_T6_TAG):
            v = tok[len(_T6_TAG):]
            return int(v) if v.isdigit() and 0 < int(v) < 256 else -1
    return None

# 🎚️ `FORM:<name>` — WHICH SYNTACTIC FORM OF ITS KEYWORD THIS ROW EXERCISES, and
# the reason TIER 1 needs it (Joost, 2026-09-14: "connected + N forms + no open
# item, N depending on the complexity of each individual keyword"). Counting ROWS
# would let three rows of the SAME form satisfy N=3 -- and that is not a
# hypothetical: `psetkw` and `psetkw_b` both drive `PSET(x,y),c`, differing only in
# WHICH colour, so before this tag existed PSET looked like two independent pieces
# of evidence for one form. The name is free text; what the tier table counts is
# DISTINCT names per keyword, against the form list authored in tools/kwforms.py.
_FORM_TAG = "FORM:"


def row_form(note: str) -> str | None:
    """The form name a row declares, or None. `FORM:step-relative` -> that name.

    🔴 SCANS THE WHOLE NOTE, DELIBERATELY NOT THE PREFIX RUN. `NOECHO:` is matched
    with `startswith` and must be the note's FIRST token, so a form tag can never
    precede it on those rows; and widening `_row_prefix_tags` to step past NOECHO
    would change where `PROVES-T3:` is seen on every row that has both. A form name
    selects no apparatus and changes no capture -- it is metadata the tier table
    counts -- so it is parsed independently and cannot disturb rig or flag parsing."""
    for tok in note.split():
        if tok.startswith(_FORM_TAG) and len(tok) > len(_FORM_TAG):
            return tok[len(_FORM_TAG):]
    return None


# 🎚️ D-KWSUBJECT (2026-09-14). WHICH STATEMENT A ROW IS ABOUT CANNOT ALWAYS BE
# DERIVED. The tier table reads the subject off the crunch body -- first keyword,
# or a composite name when the body carries one -- and that is right for most
# rows and MEASURABLY WRONG for the rest:
#   * `using`'s crunch body is `using "##"` and NEVER MENTIONS PRINT. Derivation
#     scores it for USING, a token that is not even in `stmt_table`.
#   * `inputkw`'s body is about `INPUT #1`, but `#` is punctuation and invisible
#     to keyword matching, so it is indistinguishable from bare `INPUT`.
#   * an exec line cannot stand in: it is apparatus-dominated (`inputkw`'s opens
#     a file, reads it, closes it and prints a length).
# Joost ruled the parents tier independently of their composites ("bare print and
# print # and print using have a different function"), so the distinction has to
# survive into the pin. THE ROW DECLARES IT. `_` becomes a space, because a note
# token cannot contain one: `SUBJECT:PRINT_USING` -> `PRINT USING`.
# ⚠️ A DECLARED SUBJECT IS VALIDATED IN `tier_table.stmt_subject`, NOT HERE -- a
# typo that named nothing would otherwise delete the row from its real keyword's
# evidence while looking like a tag that worked.
# ⌨️ D-KWRESPOND (Joost, 2026-09-14: *"Build it"*). BARE CONSOLE `INPUT "x";A$`
# AND `LINE INPUT` HAD NEVER HAD A ROW, and the reason was the row format: the
# harness types the numbered lines and `RUN` and then nothing, so a program that
# blocks on the keyboard simply hangs there.
# 🔴 AND THE UNBLOCK I PROPOSED WAS UNNECESSARY. I offered to stuff KEYBUF ($FBF0)
# with GETPNT/PUTPNT from inside the stored program -- apparatus INSIDE the program
# under test, which is exactly where this session kept getting bitten. Reading
# `probes/basic/basic_probe_input.py` first showed it does nothing of the kind: it
# types the response as a TRAILING RAW LINE AFTER `RUN`, and the line editor
# consumes it in order, so by the time it is injected RUN is executing and the read
# is blocked -- the CR-terminated line lands in KEYBUF by itself and CHGET hands it
# to INPUT. No POKEs, and a mechanism `input-acceptance` has been proving for
# months.
# 🎯 SO A `RESPOND:` ROW IS BUILT AS A **DIRECT** CASE CARRYING ITS OWN NUMBERED
# LINES, `RUN`, AND THE RESPONSES -- exactly the shape `basic_probe_input.spec`
# returns -- because `run_cases` appends `RUN` itself in stored mode and has no
# hook for anything after it. Nothing in omsx_repl changes.
# ⚠️ `_` becomes a space and `|` separates responses, since a note token can hold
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
    """The COMPLETE numbered lines a row types BEFORE its exec line, or None.

    `PROGRAM:10_REM_Z1|20_REM_Z2` -> ['10 REM Z1', '20 REM Z2'] (`_` is a space,
    the same spelling RESPOND: uses). The line NUMBERS are part of the tag on
    purpose: `RENUM` bare is a no-op on a program that already runs 10/20/30, so
    a row must be able to state 5/7/9 and read the renumbering. A row carrying
    this types the lines, then its exec line, then any RESPOND: lines -- and
    never `RUN`, because these verbs are what a user types AT THE PROMPT."""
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

    🔴 THIS EXISTS BECAUSE `NOFURN:` WAS TESTED WITH `startswith` and the tape
    rows are the first to need a rig tag AND a flag: `NEEDS-TAPE: NOFURN: ...`
    silently lost the flag, and the row it lost it on diverged only in the
    reference's function-key line -- a furniture difference reported as a defect."""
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

    🟢 GENERALISED BY THE ROW THAT NEEDED IT, not ahead of it: `lfiles` walks a
    DISK and prints to a PRINTER, and the single-tag form could not express it.
    The tags are a PREFIX RUN of the note -- the first token that is not a known
    tag is where the prose starts -- so a note reads
    `"NEEDS-DISK: " "NEEDS-PRINTER: " "why this row..."`."""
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
    """The run_cases kwargs those rigs need -- a FRESH image and a FRESH log per
    call, so two machines never share one.

    🔴 `log` FORCES BOOT-PER-CASE, and that is not a preference. openMSX holds the
    log open and never truncates it, so BATCHED every case captures the whole log
    and each row would read its predecessors' output as its own -- D-BATCH2
    measured exactly that on `basic_probe_lptverb.py` and both modes still exited
    0, so no exit status can catch it. `batch` is returned here as a kwarg and
    popped by `capture()`."""
    kw: dict = {}
    if "boot" in rigs:
        # 🎯 THE WHOLE RIG. A row that poisons the SESSION rather than the SCREEN
        # cannot be cleaned up by `reset` -- `NEW`/`CLS` are typed INTO whatever
        # mode the previous row left behind -- so the only fix is not to share a
        # boot with anyone.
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
        # 🔴 CSAVE'S OUTPUT NEVER REACHES THE SCREEN -- it reaches the TAPE, which
        # is the same shape `LLIST` had and the same answer: read the artefact,
        # not the display. Boot-per-case for the same reason the printer log needs
        # it, and with a bonus this rig gets for free: `cassetteplayer new`
        # re-creates the file each boot, so every case records onto a FRESH tape
        # instead of appending to its predecessors'.
        kw.update(TAPE_TIMING)
        path = _tape_blank()
        kw["prologue"] = (f"cassetteplayer new {{{path}}}",)
        kw["batch"] = False
        kw["_tape_path"] = path
    if "tape" in rigs:
        # Both tape rigs are SLOW by construction: a 16000-cycle leader is ~7 s of
        # emulated time before a single byte moves, and a search reads the whole
        # tape. The disk timings are nowhere near enough, and at the default
        # cap_gap both rows come back BLANK -- which reads as a refusal.
        kw.update(TAPE_TIMING)
        kw["cassette"] = _tape_fixture()
        # 🔴 D-KWTAPE4: BOOT-PER-CASE, THE MOMENT THERE WAS A SECOND ROW. The
        # capture waits `cap_gap` (90 s) but the NEXT case is typed after `step`
        # (5 s), and a tape read is still running then -- so case 2 would be typed
        # into a machine chewing through a leader. That is the same shape that
        # blanked `open_c`'s reference screen when a slow writer sat upstream of
        # it; here it is structural rather than marginal. A fresh boot also
        # REWINDS the tape, which the bare `CLOAD` row depends on.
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

# Widest direct-mode exec line whose prompt echo still fits ONE SCREEN-0 row, so
# omsx_repl.screen_tail can find it. Anything wider must use mode="stored" (whose
# echoed command is the short "RUN"). Enforced at startup — see main().
# 🔴 36, NOT 38 (D-BOOTWIDTH + D-ZBCRLF, 2026-09-24). 38 silently assumed
# zerobas's screen was 39 wide. zerobas now boots at the VG-8020's 37, and a
# line that exactly FILLS the row wraps the cursor: 37 - 1 = 36. Measured on the
# way there: while `ZB` still shared the typed line's row, 36-37-char rows went
# UNREADABLE (the echo split) and a 35-char one gained a stray row break; Joost
# then ruled the CR/LF after `ZB` (D-ZBCRLF), which gave the 2 columns back. The
# five rows moved to stored mode in between stay stored -- harmless either way.
MAX_DIRECT_ECHO = 36
DISK_ORACLE_WIDTH = 39      # the CF-3300's boot width (D-BOOTWIDTH, measured)

# The MSX1 BASIC reserved-word set. CANDIDATE GENERATOR ONLY — this list decides
# what gets measured, never what the answer is. Sourced from the published
# keyword/token tables (MSX Technical Data Book; MSX2 Technical Handbook Table
# 2.20 — both allowed-sources.md tier B), which is the same provenance the
# existing kwtable.inc token locks already cite.
#
# Each row: (key, crunch_body, exec_line, exec_mode, note)
#   crunch_body — stored as `1 <body>`; never executed
#   exec_line   — the Layer-2 usage; None => crunch-only (also list in SKIP_EXEC)
#   exec_mode   — "direct" (typed at the prompt) or "stored" (numbered + RUN)
#
# The exec_line for a SUSPECTED-MISSING word is designed against the failure mode
# in this file's header: it must distinguish real support from a variable/array
# parse. `PRINT TAB(99999)` is the counter-example of how NOT to write one.

from kwsweep_rows_1 import ROWS as _ROWS_1  # noqa: E402
from kwsweep_rows_2 import ROWS as _ROWS_2  # noqa: E402
from kwsweep_rows_3 import ROWS as _ROWS_3  # noqa: E402
from kwsweep_rows_4 import ROWS as _ROWS_4  # noqa: E402
from kwsweep_rows_5 import ROWS as _ROWS_5  # noqa: E402
from kwsweep_rows_6 import ROWS as _ROWS_6  # noqa: E402

SWEEP: list[tuple[str, str, str | None, str, str]] = (
    _ROWS_1 + _ROWS_2 + _ROWS_3 + _ROWS_4 + _ROWS_5 + _ROWS_6)

# 🔴 A DUPLICATE ROW KEY IS SILENT AND DESTRUCTIVE, AND NOTHING CHECKED FOR ONE
# UNTIL D-KWBATCH5 (2026-09-14). A second `mki_b` was added beside an existing one
# and the sweep RAN BOTH: they printed as two rows with the same name, and the pin
# is a dict keyed by row, so whichever finished last SILENTLY REPLACED the other's
# verdict. The same shape as `GOSUB:ongosub` overwriting GOSUB's good reading --
# merged by key, with no witness that a merge happened.
# 🎯 It is one line to make impossible, and the cost of not having it was a row
# whose reading belonged to a different row entirely.
_dups = sorted({k for k in (r[0] for r in SWEEP)
                if [r[0] for r in SWEEP].count(k) > 1})
if _dups:
    raise AssertionError(
        "SWEEP has duplicate row key(s): %s -- the pin is keyed by row, so one "
        "verdict would silently replace the other" % " ".join(_dups))


# Rows deliberately not executed, with the reason surfaced in the report. Named
# explicitly so a reader can audit the exclusions instead of inferring them from
# a silent absence (no-silent-caps).
SKIP_EXEC = {k for k, _, ex, _, _ in SWEEP if ex is None}

# --------------------------------------------------------------------------
# --- CRUNCH_DIFF_PINNED: the keywords zerobas does not tokenise ------------
# 🔴 UNTIL 2026-09-07 THE CRUNCH LAYER SCORED NOTHING AT ALL. `main()`
# returned 0 unless the ROMs moved mid-run or the CONTROL GROUP failed, so this
# file — collected by `make gates`, green in the 114/114 battery of that morning
# — printed EIGHT words the reference tokenises and zerobas does not, and exited
# 0. Layer 1's states are SAME/DIFF; `MISSING` is a LAYER 2 state, and all eight
# are crunch-only rows that Layer 2 never runs. **A word absent from
# `kwtable.inc` that is also crunch-only was structurally incapable of being
# scored** [[a-coverage-row-whose-geometry-cannot-reach-the-case]].
#
# 🎯 AND THE "NO-ORACLE" REASONING DOES NOT REACH THIS LAYER. The rows are
# tagged NEEDS-DISK because their SUPPORT oracle is a disk-equipped reference;
# the probe declines to attribute a support difference to zerobas. Tokenising
# needs no disk. The reference's bytes are right there, the difference is
# unambiguous (a single token vs the raw ASCII of a variable name), and it IS
# attributable.
#
# The values are ORACLE-SOURCED — read out of the reference's own program area by
# this probe's Layer 1, the same provenance as every token in kwtable.inc.
# 🟢 ATTR$ ($E9) LEFT THIS SET on 2026-09-08 too (D-ATTRFN) — the same class, but
# a FUNCTION, so its handler is an `ev_f` arm and not a stmt_table row. Measured on
# four sides: `PRINT ATTR$` / `A$=ATTR$` / `A$=ATTR$(0)` are ERR 5 and `ATTR$="Z"`
# is ERR 2, both references agreeing, and zerobas now matches all four.
# 🟢 SET ($D2), IPL ($D5) and CMD ($D7) LEFT THIS SET on 2026-09-08 (D-DONOTHING3):
# zerobas now crunches all three and dispatches them to `gb_illegal`, so they read
# SAME. A pinned row that stops diverging is a STALE PIN and this probe returns 5
# on one, which is what removing them here answers.
# 🔴 AND THEY WERE NEVER DISK-BASIC WORDS. This block sat under a Disk-BASIC
# heading and the fix was filed as needing a disk-equipped oracle; measured, the
# DISKLESS VG-8020 answers ERR 5 to `SET`, `IPL`, `CMD` AND to `SET=1` -- so all
# three are reserved in plain MSX BASIC and the VG-8020 is a perfectly good oracle
# for them (scratchpad/donothing_probe.py, four sides).
# D-KWDIVPIN (2026-10-07): support rows that diverge ON PURPOSE, each with its
# measured why. Empty: every known divergence is fixed or filed elsewhere.
# D-KWERRWORDS (2026-10-27): EXTRA rows (the reference errors, zerobas does not)
# redden too now, so a FILED one is pinned here against its item until it is fixed.
SUPPORT_DIVERGENT_PINNED: dict[str, str] = {
    # D-DEFFNPARAM's two rows (t7deffnnumeric2 / t7deffnstringvalued2) left 2026-10-27: fixed.
}

CRUNCH_DIFF_PINNED = {
}
# 🎯 `LFILES` IS THE CONTROL THAT MAKES THIS A LIST AND NOT A CLASS: it is
# a Disk-BASIC word too, it IS in kwtable.inc, and it crunches SAME. So "zerobas
# omits Disk BASIC's keywords" is not the finding — these eight specific words
# are.


# 🔴 EVERY ENTRY MUST STAY LOWERCASE. `classify` below does `low = tail.lower()`
# and then `phrase in low`, so a capitalised entry can NEVER match -- it does not
# fail loudly, it silently reclassifies that row from `error:<phrase>` to
# `value`, which reads as "the keyword ran and printed something".
# ⚠️ D-MSGEXACT nearly broke exactly this. A tree-wide sweep that capitalised
# message literals hit seven of these, because they LOOK like the message
# expectations it was updating. They are not: this is a CLASSIFIER vocabulary,
# not an assertion, and it is deliberately case-insensitive.
# The original reason for lowercasing -- zerobas's own lowercase wording being a
# documented divergence -- is GONE (D-MSGEXACT made every message the
# reference's verbatim text). The lowercasing stays anyway: the CLASS is the
# comparable thing here, and a classifier that is insensitive to case cannot be
# broken by a future wording change.
ERROR_WORDS = (
    "syntax error", "type mismatch", "overflow", "illegal function call",
    "out of memory", "undefined line", "subscript out of range",
    "division by zero", "redimensioned array", "missing operand",
    "illegal direct", "nexus", "bad file", "file not found", "disk offline",
    "device i/o error", "not found", "error",   # bare "error" LAST: catch-all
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

    🔴 THE ECHO-FREE CAPTURE, AND WHY IT HAS TO EXIST (D-KWDRAIN step 4a).
    `screen_tail` anchors on the ECHOED COMMAND, which is why every row in this
    sweep had to leave the display alone: `CLS`, `SCREEN`, `WIDTH` and `COLOR`
    erase or move the echo, so the capture reported ?noecho and the word could
    never be attributed at all. I filed that as "these words cannot take a
    kwsweep row" -- WRONG: it was this probe's choice of anchor, not a limit.
    Other suites (arrays, deffn) have always run `CLS:PRINT"[";...` and read the
    bracketed marker straight off the screen.
    ⚠️ THE MARKER MUST BE UNIQUE PER ROW. Without the echo there is nothing to
    prove the text came from THIS case rather than surviving from the last one,
    so each NOECHO row prints its own tag and this function matches that tag --
    a stale screen then reads as ?nomarker, which is a refusal, not a pass.
    """
    if raw is None:
        return None
    rows = [raw[r * omsx_repl.COLS:(r + 1) * omsx_repl.COLS].strip()
            for r in range(omsx_repl.ROWS)]
    # 🔴 THE **LAST** MATCHING ROW, NOT THE FIRST, AND THAT COST A ROW TO LEARN.
    # The exec line prints the marker, so the marker text is also inside the
    # ECHOED COMMAND. On a machine whose echo SURVIVES the row's own feature
    # (`WIDTH 37` reformats but does not clear on the reference) a first-match
    # anchored on the echo and captured the command plus the answer, while the
    # side whose echo was gone captured the answer alone -- and the row came back
    # DIVERGENT with BOTH sides having printed `[W 37 ]`. The output always
    # follows the echo, so the last match is the answer on both.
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
    """`screen_tail` with the LAST screen row discarded.

    🔴 THE LAST ROW IS MACHINE FURNITURE, NOT OUTPUT, and only one row has ever
    needed to say so: `AUTO` leaves the machine in LINE-ENTRY MODE, which never
    prints a closing prompt — so the ordinary tail runs to the bottom of the
    screen and collects the CF-3300's FUNCTION-KEY DISPLAY, which zerobas does not
    show. The row then reads DIVERGENT for a machine-configuration reason, exactly
    like the `FILES`/`CSRLIN` row this sweep already threw away
    [[readout-blind-to-its-own-subject]].
    🎯 `basic_probe_lptverb.screen_rows` DOES THE SAME `[:-1]` FOR THE SAME
    REASON, in its own words: "Row 24 is the SCREEN-0 function-key display, which
    both references show and zerobas does not; left in, every row would diverge for
    a reason unrelated to the subject."
    ⚠️ POSITION, NEVER CONTENT. The obvious rule — drop a row that reads
    `color auto goto list run` — is wrong here: this sweep's own `keykw` row
    REWRITES that line to `ZZQ auto goto list run`.
    ⚠️ AND IT IS KWSWEEP-LOCAL ON PURPOSE. `omsx_repl.screen_tail` is a shared
    leaf; one row does not justify changing what every other probe reads. The echo
    anchor is still the harness's own `_echo_idx`, so the two differ in the row set
    and in nothing else."""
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
    ⚠️ THE SEPARATOR IS THE FIRST `7c` (a literal `|` byte), so a SCREEN that
    contains the two characters `7c` would split in the wrong place. No row here
    types them, and the lptverb suite has relied on the same rule since D-EDITVERB."""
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
    Comparing the CLASS first is what makes the sweep readable across zerobas's
    lowercase error wording.

    `marker` selects the echo-free capture for rows whose own feature destroys
    the echo -- see marker_tail.

    🔴 `log` IS THE ROW SAYING WHICH HALF IT SCORES, and a `screen_printer`
    capture has two. The CLASS still comes from the SCREEN -- a keyword the
    machine does not have answers `Syntax error` there and prints nothing at all,
    which is the differential -- while the TEXT compared becomes the printer log.
    Scoring the screen half of a log row would compare two blank screens and call
    it agreement [[an-unnamed-outcome-reads-as-no-outcome]]."""
    if log == "tape":
        # The screen says the program RAN (its class), the tape says what CSAVE
        # actually wrote (the text compared) -- the same division of labour as a
        # printer-log row, minus the hex, because this capture is not hex.
        screen, _, tape = (raw or "").partition(TAPE_MARK)
        cls, _ = classify(screen, cmdline, marker, log=False, nofurn=nofurn)
        if cls.startswith("?"):
            return (cls, "")
        return (cls, tape or "<no tape reading>")
    if log:
        # 🔴 BOTH HALVES OF A `screen_printer` CAPTURE ARE HEX, including the
        # screen one -- `__hex_v` does not come back decoded the way a plain
        # "screen" capture does. The first cut passed the raw half straight to
        # screen_tail and every row read `?noecho` on BOTH sides, which is
        # UNREADABLE and therefore honest, but only because the guard existed:
        # with the echo anchor gone there is nothing to compare and two blank
        # readings would otherwise have agreed [[an-unnamed-outcome-reads-as-no-outcome]].
        # (`basic_probe_lptverb.py` never hits this: its screen batteries take the
        # DEFAULT capture and only its printer battery takes this one.)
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
    # 🔴 D-KWERRWORDS (2026-10-27): the hand list above cannot name `NEXT without
    # FOR`, `RETURN without GOSUB`, `Out of DATA`, `Can't CONTINUE`... -- so a row
    # where zerobas raised one of those read as a VALUE, and with the reference
    # erroring it scored EXTRA, which does not redden the sweep (D-ERRORARG's knife,
    # scratchpad/errorarg_knife.out). The derived alphabet (probes/lib/
    # errmsg_alphabet.py, D-ALPHAGATE) names every message either ROM prints; it is
    # consulted BEFORE the bare-"error" catch-all and AFTER the hand list, so every
    # class string the hand list produced is unchanged.
    for msg in ERRMSG_LOWER:
        if msg in low:
            return (f"error:{msg}", tail)
    if ERROR_WORDS[-1] in low:
        return (f"error:{ERROR_WORDS[-1]}", tail)
    return ("value", tail)


def verdict(ref_cls: str, ref_txt: str, zb_cls: str, zb_txt: str,
            crunch_state: str | None) -> str:
    """The six-way call described in the module header.

    `crunch_state` ("SAME"/"DIFF"/None) is what separates SILENT-GAP from a
    plain DIVERGENT: when NEITHER side errors, the answers still differ, AND
    zerobas failed to tokenise the word, the word is being parsed as an ordinary
    variable/array — the TIME / TAB( shape, the failure mode this whole probe
    exists to catch. That inference needs BOTH layers, which is why the support
    pass runs after the crunch pass rather than standalone."""
    if ref_cls.startswith("?") or zb_cls.startswith("?"):
        return "UNREADABLE"
    ref_err = ref_cls.startswith("error")
    zb_err = zb_cls.startswith("error")
    # A DIFF crunch is a DEFINITIVE fact: zerobas did not tokenise the word, so
    # whatever it did instead was a variable/array parse. When it then declines to
    # error, that is a silent wrong answer NO MATTER what the reference did —
    # including when the reference itself refused the case (MKS$/MKD$ on a
    # diskless VG-8020). Checking this before the ref-vs-zb comparison stops such
    # rows being labelled "EXTRA", which would read as zerobas having a feature it
    # provably lacks.
    # AGREEMENT WINS FIRST. An earlier revision tested the DIFF-crunch rule before
    # comparing the outputs, and promptly called DEFSNG/DEFDBL/DEFSTR "SILENT-GAP"
    # while printing two IDENTICAL answers — at the time those three had no
    # kwtable entry by design (they reached the then-ex_def_type as DEF_TOKEN +
    # literal ASCII) and worked fine. A no-entry word that produces the right
    # answer is the INTERVAL shape, not a gap, so identical observable behaviour
    # must be decided before tokenisation is allowed to weigh in at all.
    # ⚠️ THE ORDERING RULE OUTLIVED ITS EXAMPLE: those three got rows and
    # tokens of their own in D-DEFTYPETOK (2026-08-19) and no longer exercise this
    # path. INTERVAL still does, and the rule is kept for the CLASS, not the
    # instance — any word supported without a kwtable entry lands here.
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
    """Hash the ROMs the repack machine actually loads, so a report can never be
    silently attributed to a different build. The machine XML points straight at
    build/*.rom in the project tree, so a concurrent `make` in another session
    changes the measurement target mid-flight — this is the tripwire for that."""
    root = _os.path.dirname(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__))))
    parts = []
    for name in ("zerobas-main-eu.rom", "sub.rom", "disk.rom"):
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
                    help="repack machine with BASIC baked into slot 0")
    ap.add_argument("--only", help="comma-separated word keys to run")
    ap.add_argument("--layer", choices=("crunch", "support", "both"), default="both")
    ap.add_argument("--boot-per-case", dest="boot_per_case", action="store_true",
                    help="isolate each case in its own boot (rule out leakage)")
    args = ap.parse_args()

    # A direct-mode line wider than one SCREEN-0 row wraps, so screen_tail can
    # never match its echo and the case silently reports ?noecho -> UNREADABLE.
    # That is a probe defect masquerading as a measurement, so fail loudly at
    # startup rather than emitting an unreadable row (the T3 KEY lesson: the
    # apparatus is part of the measurement).
    too_long = [(k, len(ex)) for k, _, ex, mode, _ in SWEEP
                if ex is not None and mode == "direct" and len(ex) > MAX_DIRECT_ECHO]
    if too_long:
        print("probe defect — direct-mode exec lines exceed one screen row "
              f"({MAX_DIRECT_ECHO} cols); use mode='stored' for these:")
        for k, n in too_long:
            print(f"    {k:9} {n} chars")
        # 🔴 D-KWFOOT: THIS EXIT PRINTS A DIFFERENT TABLE ENTIRELY, and without a
        # footer a runner holding a kwsweep baseline sees ZERO rows and cannot
        # tell "the probe measured nothing" from "I failed to parse it". The
        # abort is CORRECT; what was missing is it SAYING SO.
        print(probe_report.footer(
            len(too_long), 0,
            "probe defect, nothing measured: the listed words' direct-mode exec "
            "lines exceed one screen row, so their echo can never match"))
        return 2

    # 🏗️ D-KWT6: a T6 row that could not prove what it declares is a PROBE DEFECT,
    # refused before anything runs -- never a row the tier table silently skips.
    bad_t6 = [(k, why) for k, _, _, mode, n in SWEEP if row_t6_code(n) is not None
              for why in (("not `stored` (the line would not be compared)"
                           if mode != "stored" else None),
                          ("no FORM: tag" if not row_form(n) else None),
                          ("malformed code" if row_t6_code(n) == -1 else None))
              if why]
    # ...and a tag written AFTER the prefix run is IGNORED by the parser, the
    # `NOFURN:`-lost-on-the-tape-rows class: refuse it rather than lose it.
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

    # D-RIGFW: find the board ONCE, and only if a selected row needs it. With no
    # board those rows lose their exec line -- crunch-only, listed with the
    # reason under NOT EXECUTED, and never scored.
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

    # D-PADWIN: window rows never execute here; each carries its windowed verdict.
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

    # Route each row's REFERENCE capture to a machine that can actually run it.
    # A Disk-BASIC verb on a diskless reference measures the absence of a disk
    # ROM, not the absence of a language feature — see DISK_MACHINE.
    def ref_machine_for(note: str) -> str:
        return args.disk_machine if "disk" in _row_rigs(note) else args.machine

    # 🔴 D-KWORACLE (2026-09-03): THE SECOND REFERENCE WAS NEVER BOOTED IN TIME,
    # AND ALL FIVE OF ITS WITH-ORACLE ROWS CAME BACK EMPTY. `run_cases` defaults
    # to `boot=8.0`, which is right for the VG-8020 and ~6 s SHORT for the
    # CF-3300; and the CF-3300 boots into a screen mode the scrape cannot read
    # until a `SCREEN 0`. So every NEEDS-DISK row was typed into an unbooted
    # machine: layer 2 got `ref ''` -> NO-ORACLE, and layer 1 read TXTTAB before
    # the line was there -> `<not stored>` -> ABSENT, which called even `MKI$`
    # absent from the reference's own keyword table.
    #
    # 🎯 THE FAMILY CONTROL IS WHAT MADE IT VISIBLE. `mki` is in the row set
    # precisely because MKI$/CVI ship on BOTH sides; when the control reports no
    # oracle, nothing else in the family can be believed. It did, and the summary
    # line -- `NO-ORACLE=5`, with no MISSING count -- reads like a clean bill of
    # health if you do not look at which five.
    #
    # The values here are the SAME ones basic_probe_deffn.SIDES already carries
    # for these machines; the two tables disagreeing is what let this sit.
    MACH_BOOT = {"National_CF-3300": 14.0}
    MACH_RESET_PRE = {"National_CF-3300": ("", "SCREEN 0")}

    def capture(machine_for, specs, sel_rows, mount: bool = True, **kw):
        """Capture `specs`, split by (machine, RIG) and re-interleaved in row
        order. ONE function for both sides on purpose: the subject side needs the
        same disk and the same printer as the reference, and two near-copies is
        how the sweep came to compare a reference holding a disk against a
        zerobas holding none.

        `mount=False` is the crunch layer, which stores a line and never runs it,
        so no row there can reach a disk or a printer."""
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
            # 📏 D-BOOTWIDTH (2026-09-24): THE DISK GROUP COMPARES AT ITS ORACLE'S
            # WIDTH. The references boot at DIFFERENT widths -- the VG-8020 at 37,
            # the CF-3300 (the disk rows' oracle) at 39 -- and zerobas now boots
            # at the VG's 37. Measured: `files_b` then compared FILES packed
            # 2-per-line against 3-per-line, the split and not a FILES defect.
            # zerobas's side of the disk group therefore starts at 39, as before
            # today; a per-row `WIDTH 39` could not do it, because the change
            # re-inits the screen on one side only and wipes the anchor echo.
            if "disk" in rig and mach == args.zb_machine:
                pre = pre + (f"WIDTH {DISK_ORACLE_WIDTH}",)
            if pre:
                mkw["reset"] = pre + tuple(kw.get("reset", ()))
            if mount:
                mkw.update(_rig_kwargs(rig))
                # 🔴 PER CASE, NOT PER CALL: `run_cases` takes one (row, mask) or
                # None per case, aligned with `cases`. Every row in this group
                # asked for the SAME key -- the argument is part of the group key
                # -- so the list is that one hold repeated. `mount=False` is the
                # crunch layer, which stores a line and never RUNs it, so there is
                # nothing for a held key to be read by.
                held = _hold_of(rig)
                if held is not None:
                    mkw["holds"] = [held] * len(idx)
                    ht = _holdtime_of(rig)
                    if ht is not None:
                        mkw["hold_lead"], mkw["hold_secs"] = ht
                # ⚠️ `prologue` is a WHOLE-CALL kwarg, so a plug and a printer log
                # would overwrite one another -- no row asks for both, and the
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
                # 🔴 A MARKER, NOT `screen_printer`'s `7c`: this rig takes the
                # DEFAULT capture, which comes back DECODED, while both halves of a
                # `screen_printer` capture are hex. Appending hex to decoded text
                # made `bytes.fromhex` fail and the row read `?noecho` on both
                # sides -- honest, but only because that guard exists. A NUL cannot
                # appear in a 40x24 screen scrape, so the split is unambiguous.
                got = [(g or "") + TAPE_MARK
                       + _tape_readback(tape_out, subject=mach == args.zb_machine)
                       for g in got]
            return idx, got

        # ⏱ B3 (2026-11-25, gate_time_review): the (machine, rig) groups are independent run_cases calls, so they
        # run on a small pool -- kwsweep was the critical path of every ROM-change SCOPED run, its groups one after
        # another. NOT when a hardware rig board is attached and a group drives it: the board has one state.
        # Results land by row index, so the order of completion cannot reorder a row.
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
                    # D-KWEDIT: an EDITOR row. The program goes in, the exec line
                    # edits it, and a RESPOND: line reads the result back -- with
                    # NO `RUN` anywhere, which is the whole point: these verbs
                    # were closed as unrateable only because they had been
                    # measured from inside a running program.
                    if not _resp:
                        sys.exit("kwsweep: a PROGRAM: row with no RESPOND: types "
                                 "a program and never reads it back -- refusing "
                                 "rather than scoring an unread edit")
                    specs.append(("direct", _prog + [line] + _resp))
                elif _resp:
                    # D-KWRESPOND: numbered lines + RUN + the responses, as a
                    # DIRECT case, because run_cases appends RUN itself in stored
                    # mode and nothing can follow it there.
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
                      "(scratchpad/rigfw_window_probe.py); the verdict is kept")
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
    # would overstate coverage, which is the exact error this probe was built to
    # stop making.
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

    # ---- D-TIERS (2026-09-10): a machine-readable pin for `make tiers` --------
    # Every row here IS a keyword, so this run is the first per-keyword
    # evidence the tier table can read without running an emulator. Written
    # to build/ (regenerated, never tracked) and ONLY when the ROMs held still
    # for the whole run -- a discarded report must not leave a pin behind.
    # 🔴 D-PINONLY (2026-09-24): an `--only` run writes NO pin. A one-row
    # `make kwsweep ONLY=widthkw` overwrote the full pin and tools/tier_table.py
    # drew SQR/PAINT/MOTOR as GAP from it; the reader now refuses a partial pin
    # too, but the writer must not produce one.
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
                              # what the row CLAIMS to prove; absent = TIER 1 only
                              "proves": ("T3" if "PROVES-T3:" in
                                         _row_prefix_tags(notes[key]) else
                                         "T6" if row_t6_code(notes[key]) else None),
                              # D-KWT6: the reference error a T6 row proves
                              **({"t6code": row_t6_code(notes[key])}
                                 if row_t6_code(notes[key]) else {}),
                              # which FORM of the keyword this row exercises
                              "form": row_form(notes[key]),
                              # the statement it is about, when derivation is wrong
                              "subject": row_subject(notes[key]),
                              "stmt": stmt[key],
                              # D-RIGFW: when a rig row was really measured
                              **({"measured": _time.strftime("%Y-%m-%d %H:%M:%S")}
                                 if _rigstate_of(_row_rigs(notes[key])) else {})}
                        for key, s in executed}}
        # D-RIGFW: rig rows with no board this run keep their last board-backed
        # verdict -- visibly: `carried`, and the date of the real measurement.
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
        for key, cv in WCARRY.items():        # D-PADWIN: the same shape
            pin["rows"][key] = {"verdict": cv["verdict"], "weak": False,
                                "proves": None, "form": row_form(notes[key]),
                                "subject": row_subject(notes[key]),
                                "stmt": stmt[key], "carried": True,
                                "measured": cv["measured"]}
        _root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
        pin_path = _os.path.join(_root, "build", "kwsweep-verdicts.json")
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
    # reference, which is not yet readable (see DISK_MACHINE).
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

    # --- the SUPPORT pin (D-KWDIVPIN, 2026-10-07) ------------------------------
    # 🔴 UNTIL HERE NO SUPPORT VERDICT COULD FAIL THIS GATE: a row that turned
    # DIVERGENT printed and the run still exited 0. t8openappend2 (`OPEN "X.TXT"
    # FOR APPEND AS 1,2`: 2 on the CF-3300) read 53 on ours from ed213e5c on and
    # rode four green FULL batteries. A DIVERGENT row now FAILS when BOTH sides
    # gave a real reading -- the shape a regression has -- unless it is pinned
    # below with its why. A blank / unreadable side is reported, not failed: in
    # batch mode the REFERENCE's capture can miss (chanfor, the same night, read
    # blank on the CF-3300 and right on ours, and SUPPORTED alone).
    if args.layer in ("support", "both"):
        import re                                   # (not imported at module level)

        def _readable(txt):
            t = re.sub(r"color\s+auto\s+goto\s+list\s+run", " ", str(txt or ""))
            return bool(re.search(r"[0-9A-Za-z]", re.sub(r"[|\s]+", " ", t)))
        regress = []
        for key, *_ in rows:
            sv = results[key].get("support")
            if (sv and sv[0] == "DIVERGENT" and key not in SUPPORT_DIVERGENT_PINNED
                    and _readable(sv[2]) and _readable(sv[4])):
                regress.append(key)
            # 🔴 D-KWERRWORDS (2026-10-27): EXTRA -- the reference ERRORS and zerobas
            # does not -- is a divergence too, and used to leave this gate green: twice
            # measured hiding a real one (scratchpad/errorarg_knife.out,
            # scratchpad/defusrrange_knife.out). zerobas's side is typically blank (no
            # message), so only the reference's side has to be readable.
            elif (sv and sv[0] == "EXTRA" and key not in SUPPORT_DIVERGENT_PINNED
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
        stale = sorted(k for k in SUPPORT_DIVERGENT_PINNED
                       if (results.get(k, {}).get("support") or ("-",))[0] == "SUPPORTED")
        if stale:
            print(f"\n*** \U0001f534 {len(stale)} SUPPORT PIN(S) NO LONGER DIVERGE: "
                  f"{', '.join(stale)} -- book it: drop the pin")
            return 6

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
