#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""`LPRINT` / `LPOS` / `LFILES`, the rest of the printer surface.

Measurement `docs/archive/lptverb-msx1-characterization.md`, spec
`docs/archive/spec-basic-lptverb.md`. It reuses the apparatus of
`docs/archive/editverb-msx1-characterization.md`: the `printerport logger` readout,
`screen_printer` capture and boot-per-case discipline.

Three batteries, each with its own readout and side set:

  `lpr-`  the printer log. `LPRINT` is `PRINT` with the sink re-pointed, so the
          answer is the byte stream, framing included -- `X\\r\\n`, not `X`.
  `lps-`  the screen. `LPOS(n)` returns a number, so the reading is what `PRINT`
          put on screen. Its subject is accumulated printer state, so this
          battery boots per case.
  `lfl-`  the printer log and the screen (LFL_SCREEN says which per row), on
          two sides only (LFILES_SIDES), over two disk fixtures (LFL_EMPTY says
          which per row): the populated `test720.dsk` and the empty-directory
          `empty720.dsk` (docs/archive/spec-basic-dskmsg.md §3).

Every battery plugs a printer, including the screen one. With no printer
plugged the VG-8020's `LSTOUT` tight-polls port $90 forever and the machine
hangs; a `logger` pluggable reports READY unconditionally and changes no screen
output, so plugging it everywhere costs nothing.

The `lps-` battery boots per case. The printer column counter is machine state
that survives a case: batched, `lps-init` ("a fresh printer head is at
column 0") would read the column the previous case's `LPRINT` left behind, and
read it identically on every repeat because openMSX is deterministic. Such a
reading is plausible, wrong, and invisible to `--repeat`. Accumulated state
means boot-per-case.

`run_cases(batch=False, reset=())` ignores `reset`, so every boot-per-case
battery carries the side's reset inside the case. The CF-3300's reset is not
cosmetic: the leading "" answers its boot date prompt and `SCREEN 0` puts it in
the 40-column mode this scrape reads. Without them every CF-3300 row reads
`<NO ECHO>` while the other sides agree, an apparatus failure that looks like
one machine disagreeing.

The controls are needed because zerobas is expected to read empty here. All
three words lack a `kwtable.inc` entry at the baseline, so the zb column reads
`Syntax error` / `<nothing printed>` for the subject rows, and an empty printer
log then has two candidate causes: no verb, or no working printer path.
`lpr-ctl` drives the same sink through `OPEN"LPT:"`, which already ships, so
any other empty reading is attributable to the verb alone. `lfl-ctlf` does the
same for the disk: it proves the fixture is readable before any LFILES row is
believed.

A control covers the image it mounts, not "the disk". The empty-directory rows
read `File not found` / `<nothing>` on a fixture `lfl-ctlf` never touches, so
they carry their own control, `lfl-emptyctl`, which SAVEs to the empty volume
and lists the result. Its `CTL     .BAS` is the positive text that separates
"this directory is empty" from "this machine cannot mount or write", the class
that scores 8/8 on a dead disk ROM.

Clean-room: typed inputs and observed outputs only, no reference-ROM
disassembly. See CONTRIBUTING.md.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import omsx_repl                                                 # noqa: E402
import probe_tmp                                                 # noqa: E402

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE",
                            "zerobas_MSX1_EU_DISK")
TEST_DSK = os.environ.get("ZEROBAS_TEST_DSK", "disk/test720.dsk")
# The empty-directory fixture (docs/archive/spec-basic-dskmsg.md §3):
# `python3 tools/make_test_dsk.py --empty`. Same geometry, no files.
EMPTY_DSK = os.environ.get("ZEROBAS_EMPTY_DSK", "disk/empty720.dsk")

SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW",)),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "SCREEN 0", "NEW")),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5, reset=("NEW",)),
}
REF_SIDES = ("vg8020", "cf3300")

# LFILES is a Disk BASIC word and the VG-8020 has no disk ROM, so that side
# cannot measure it: it would measure the absence of a disk interface, not of a
# language feature. `basic_probe_kwsweep.py`'s `lfiles` row carries two reasons,
# `NEEDS-DISK` and printer-bound; only the printer-bound one was refuted. The
# battery is two-sided by construction and says so in the report rather than
# leaving a reader to infer it from a silent absence.
LFILES_SIDES = ("cf3300", "zb")

# --- the LPRINT battery: readout is the PRINTER LOG ---------------------------
# (label, typed lines)
LPR = [
    # The sink control. Not about LPRINT: it proves the printer path works on
    # the side under test, so an empty log elsewhere is the verb.
    ("lpr-ctl",     ['OPEN"LPT:" FOR OUTPUT AS #1', 'PRINT#1,"CTL"',
                     "CLOSE#1"]),
    ("lpr-str",     ['LPRINT"X"']),
    ("lpr-num",     ["LPRINT 5"]),
    ("lpr-neg",     ["LPRINT -5"]),
    ("lpr-semi",    ['LPRINT"A";"B"']),
    ("lpr-comma",   ['LPRINT"A","B"']),
    ("lpr-trsemi",  ['LPRINT"A";']),
    ("lpr-bare",    ["LPRINT"]),
    ("lpr-two",     ['LPRINT"A":LPRINT"B"']),
    # Does the statement end the line (LLIST does) or continue (PRINT does)?
    # The printer half: whether B reaches the printer.
    ("lpr-tail",    ['LPRINT"A":B=9']),
    # Is the screen sink restored for the next statement? exec_stmt resets
    # PRDEST at the top of every statement on zerobas, so this row says whether
    # the reference agrees.
    ("lpr-sink",    ['LPRINT"A":PRINT"SCR"']),
    ("lpr-using",   ['LPRINT USING"##";5']),
    ("lpr-tab",     ['LPRINT TAB(5);"A"']),
    # `lpr-tab` starts with the printer and the screen at column 0, so "TAB from
    # the printer's column" and "TAB from CSRX" coincide. These two separate
    # them: the printer mid-line with the screen at 0, and the screen mid-line
    # with the printer at 0.
    ("lpr-tabmid",  ['LPRINT"ABCDEFGH";TAB(12);"X"']),
    ("lpr-tabscr",  ['PRINT"ABCDEFGH";:LPRINT TAB(12);"X"']),
    ("lpr-spc",     ['LPRINT SPC(3);"A"']),
    ("lpr-chr9",    ['LPRINT"AB";CHR$(9);"C";CHR$(9);"D"']),   # a TAB goes out as spaces, to a multiple of 8
    # Does LPRINT accept a #channel like PRINT does?
    ("lpr-hash",    ['LPRINT#1,"A"']),
    ("lpr-inprog",  ['10 LPRINT"P"', "RUN"]),
]

# --- the LPOS battery: readout is the SCREEN ----------------------------------
#
# Every row is guarded with `L=7`; without it this battery could agree for the
# wrong reason. `POS` is a keyword (`basic/kwtable.inc`), so on a machine with
# no `LPOS` entry `LPOS(0)` does not fail: it crunches as the variable `L`
# followed by the function `POS(0)`, and `PRINT LPOS(0)` prints two numbers.
# Measured on zerobas at the baseline: `0  3`.
#
# The first of those numbers is `L`, which defaults to 0, exactly what the
# references print for `LPOS(0)` on a fresh printer head. So an unguarded
# `lps-init` would have a reference answer of `0` and an accidental-parse
# answer whose leading value is also `0`, and any normalisation that dropped
# the second number would score AGREE on a machine with no LPOS at all. This is
# the TAB( mistake documented in `kwsweep-msx1-coverage.md`: a case that agrees
# can agree for the wrong reason.
#
# `L=7` makes the two parses disjoint by construction: the references still
# print `0` (LPOS does not read L), the accidental parse prints
# `7  <screen column>`. It cannot coincide, whatever POS returns.
LPS = [
    # The instrument control. POS(0) is the screen analogue and already ships
    # on all three sides, so this row says the `PRINT <fn>(0)` readout itself
    # works; without it a uniform `Syntax error` cannot be told from a broken
    # reading. It is not a claim about LPOS.
    ("lps-ctl",     ["PRINT POS(0)"]),
    ("lps-init",    ["L=7", "PRINT LPOS(0)"]),
    ("lps-after",   ["L=7", 'LPRINT"ABC";:PRINT LPOS(0)']),
    ("lps-crlf",    ["L=7", 'LPRINT"ABC":PRINT LPOS(0)']),
    ("lps-arg1",    ["L=7", "PRINT LPOS(1)"]),
    ("lps-argbig",  ["L=7", "PRINT LPOS(255)"]),
    ("lps-argneg",  ["L=7", "PRINT LPOS(-1)"]),
    # Added because R-LS4 claimed something no row measured. R-LS4 reads "there
    # is no domain check -- not even for a negative or an out-of-byte value",
    # but its evidence is `LPOS(1)`, `LPOS(255)`, `LPOS(-1)`, and 255 is in byte
    # range. `lps-argneg` alone cannot separate the clauses either: a
    # `ld a,d / or a` byte-domain check reddens the negative and the 300
    # identically. 300 is int16, positive and outside 0..255: the smallest case
    # that separates "no domain check at all" from "a byte-domain check that a
    # negative also happens to trip". Three sides -- LPOS is core MSX BASIC, not
    # Disk BASIC.
    ("lps-argover", ["L=7", "PRINT LPOS(300)"]),
    ("lps-noparen", ["L=7", "PRINT LPOS"]),
    ("lps-tab",     ["L=7", 'LPRINT TAB(10);:PRINT LPOS(0)']),
    # Three constraints on the shape of this row:
    #  1. `LPRINT"<40 chars>";:PRINT LPOS(0)` as one line is 43 characters: the
    #     prompt echo wraps at 40 columns, the anchor is never found, and both
    #     references read `<NO ECHO>` (visible only because that sentinel is
    #     kept distinct from `<nothing>`).
    #  2. Separate commands avoid the wrap but change the subject: both
    #     references then read 0, because a return to command level flushes the
    #     partial printer line (R-LP16). That measures the flush, which
    #     `scr-lposflush` already measures, not the counter.
    #  3. One line with a 14-character payload: 37 characters, nothing wraps,
    #     and the counter is read before any flush.
    # The printer's own width wrap is not measured and not claimed: a payload
    # long enough to reach a printer's right margin cannot be typed into a
    # 40-column echo readout. Filed in the characterization §7.
    ("lps-multi",   ["L=7", 'LPRINT"01234567890123";:PRINT LPOS(0)']),
]

# --- the SCREEN halves of the printer rules -----------------------------------
# A printer-log row is blind to half of its own rule: the log is byte-identical
# whether or not the verb ends the line (knife K3 scored MISS against
# `llt-tail` for this reason). "Does the statement continue to the next one" and
# "did the error message appear" are screen facts. Every printer row whose rule
# has a screen half gets its partner here, named for the row it completes.
SCR = [
    # The screen instrument itself, so a uniform `Syntax error` on the zb side
    # cannot be confused with a dead readout.
    ("scr-ctl",       ['PRINT"CTL"']),
    # Does LPRINT end the line (LLIST does) or continue (PRINT does)? The log
    # cannot say; B can.
    ("scr-lprtail",   ['LPRINT"A":B=9', "PRINT B"]),
    # The log shows SCR did not reach the printer. This shows it reached the
    # screen; without it, "both empty" is also consistent with PRINT breaking.
    ("scr-lprsink",   ['LPRINT"A":PRINT"SCR"']),
    # `lpr-hash` printed nothing, which is consistent with a Syntax error and
    # with a silent accept that wrote elsewhere. The message decides.
    ("scr-lprhash",   ['LPRINT#1,"A"']),
    # `lpr-trsemi` (`LPRINT"A";`) logs a trailing CRLF while `lps-after`
    # (`LPRINT"ABC";:PRINT LPOS(0)`) reads 3, so no CRLF had been sent yet at
    # that point in the same line: the CRLF arrives later than the statement.
    # This row separates the two candidate explanations by asking LPOS from a
    # separate command: if BASIC flushes a partial printer line on the return to
    # command level, LPOS reads 0 here and 3 in `lps-after`; if not, both read 3
    # and the log's CRLF needs another explanation.
    ("scr-lposflush", ['LPRINT"A";', "PRINT LPOS(0)"]),
]

# --- the LFILES battery: readout is the PRINTER LOG, two sides ----------------
LFL = [
    # Three controls, because this battery has three ways to read empty: no
    # verb, no printer, and no disk. The third is `lfl-emptyctl`, at the bottom;
    # it is not interchangeable with `lfl-ctlf` because it mounts the other
    # fixture.
    ("lfl-ctlf",    ["FILES"]),
    # `lfl-ctlp`: the printer path works on this side.
    ("lfl-ctlp",    ['OPEN"LPT:" FOR OUTPUT AS #1', 'PRINT#1,"CTL"',
                     "CLOSE#1"]),
    ("lfl-all",     ["LFILES"]),
    ("lfl-wild",    ['LFILES"*.BAS"']),
    ("lfl-none",    ['LFILES"NOSUCH.XXX"']),
    # The screen half of `lfl-none`: an empty log says nothing about whether a
    # message was printed. Same blindness as `scr-lpr*` above.
    ("lfl-noneb",   ['LFILES"NOSUCH.XXX"']),
    ("lfl-sink",    ['LFILES:PRINT"SCR"']),
    # The row that pins do_files' op-selector park. It has to be `LFILES`, not
    # `FILES`. `do_files` parks its dirverb selector on the stack across the
    # filespec parse (+5 B) because `str_eval` can run `INPUT$(n,#ch)`, which
    # reaches the drive through `fatprim_bounce` and overwrites DISKOP_OP
    # (measured: 7, DISKOP_SEL_FAT_READ_FILE_SECTOR). `f.filesinp` in
    # namspc-acceptance used `FILES INPUT$(...)`; it holds under a faithful
    # pre-fix knife, for the reason below.
    # Every consumer of DISKOP_OP inside the tenant is the same binary test:
    # sub/dirverb.asm reads it at four more places past the dispatch (trailing
    # CR/LF, field layout, the printer's own space, the sink CHPUT vs LPTOUT),
    # and each is `cp DISKOP_SEL_LFILES`. FILES is 2, LFILES is 3, the clobber
    # is 7, so for FILES the clobber is invisible by construction: 2 and 7 are
    # both "not 3" and take the identical branch at all four. No `FILES` row can
    # pin this guard, however the refill is arranged.
    # For `LFILES` the same clobber is loud: 3 takes the LFILES branch and 7
    # does not, so an unparked selector flips the sink from printer to screen and
    # the layout from one-per-line to packed. That is what these two rows read.
    # `CLEAR 1000` goes first, before the OPEN: two 255-byte reads do not fit
    # the default 200-byte pool, and `CLEAR` closes channels. The two reads leave
    # the channel 2 bytes short of the sector boundary so the filespec's own
    # `INPUT$(3,#1)` crosses it and forces the refill; otherwise the whole file
    # is already buffered and no FAT primitive is reached. `LEFT$(...,0)`
    # discards the bytes, so the filespec stays the same literal `lfl-wild` uses
    # and the only variable is whether a drive access happened during the parse.
    ("lfl-inp",     ['CLEAR 1000', 'OPEN"TEST.BIN"FOR INPUT AS #1',
                     'A$=INPUT$(255,#1):A$=INPUT$(255,#1)',
                     'LFILES"*.BAS"+LEFT$(INPUT$(3,#1),0)']),
    # The screen half, as for `lfl-none`/`lfl-noneb`: an empty printer log says
    # nothing about whether the listing went somewhere else.
    ("lfl-inpb",    ['CLEAR 1000', 'OPEN"TEST.BIN"FOR INPUT AS #1',
                     'A$=INPUT$(255,#1):A$=INPUT$(255,#1)',
                     'LFILES"*.BAS"+LEFT$(INPUT$(3,#1),0)']),
    # This row is about `FILES`, not `LFILES` (docs/archive/spec-basic-lfiles.md §2.2).
    # R-LF4 says LFILES's no-match prints `File not found`; zerobas raises no
    # message on a no-match, and the cheapest fix is in the shared walk both
    # verbs run. That change lands on `FILES` too, and a change to a verb this
    # battery does not measure is a change made blind. This row asks the screen
    # what the reference's own `FILES` says when the pattern matches nothing.
    #
    # It decides a design fork: if the reference answers `File not found` here,
    # the message belongs in the shared walk; if it answers nothing, it belongs
    # behind the LFILES op alone and `FILES` keeps its silence.
    ("lfl-nonef",   ['FILES"NOSUCH.XXX"']),

    # --- the empty-directory arm (docs/archive/spec-basic-dskmsg.md §3) --------------
    # "No files at all on the disk" is not "no file matches the filespec".
    # R-LF4/R-LF6 above were both taken with a pattern. These three rows are
    # the other arm, and they mount a different fixture (EMPTY_DSK) from every
    # row above.
    #
    # The subject rows' expected answer may be nothing, which is also what a
    # dead disk prints: an unmounted drive, an all-$00 disk ROM and an empty
    # directory are indistinguishable by "the listing was empty" (8/8 on a dead
    # disk ROM). `lfl-ctlf` does not close that: it mounts the other image.
    # `lfl-emptyctl` is the positive control on this image: it SAVEs a program
    # to it and lists the result, so the row asserts positive text (`CTL`) and a
    # silent build cannot satisfy it. It runs on its own /tmp copy because it
    # writes.
    ("lfl-emptyctl", ["10 REM", 'SAVE"CTL.BAS"', "FILES"]),
    ("lfl-emptyf",  ["FILES"]),
    ("lfl-emptyp",  ["LFILES"]),
    # The screen half of `lfl-emptyp`, and not optional: the same blindness
    # `lfl-none`/`lfl-noneb` exist for, one arm over. The CF-3300 answers an
    # empty listing on the printer (measured: `<nothing printed>`) because
    # R-LF4's message resolves through `raise_error` to the screen, not through
    # the listing's sink. So the printer row alone cannot tell "LFILES refused
    # with a message" from "LFILES did nothing at all", and a build with no
    # empty-directory disposition would pass it.
    ("lfl-emptypb", ["LFILES"]),
]

# Rows in the LFILES battery whose readout is the screen, not the printer log.
# Named explicitly: deriving it from the label would make adding a row a guess.
LFL_SCREEN = {"lfl-ctlf", "lfl-noneb", "lfl-nonef",
              "lfl-emptyctl", "lfl-emptyf", "lfl-emptypb",
              "lfl-inpb"}          # the screen half of lfl-inp
# Rows that mount the empty fixture instead of test720.dsk. Named explicitly
# too: a battery whose rows disagree about which disk they are looking at has
# two candidate causes for any divergence.
LFL_EMPTY = {"lfl-emptyctl", "lfl-emptyf", "lfl-emptyp", "lfl-emptypb"}
# Rows that write to the image they mount, on a correct build. Boot-per-case
# reboots the machine but keeps mounting the same file, so a control that SAVEs
# would otherwise make the "empty" directory non-empty for every later row in
# its group, and for the whole of a `--repeat 2` second pass.
# This set is documentary, not a dispatch key: every row gets its own copy (see
# the loop in `run_side`), because which rows write is a property of the build,
# and a knife exists to run builds that are not this one.
LFL_WRITES = {"lfl-emptyctl"}
assert LFL_WRITES <= {r[0] for r in LFL}, "LFL_WRITES names a row that is not in LFL"

PROMPTS = omsx_repl.PROMPTS


def screen_rows(raw):
    """The capture as 40-column rows, without the function-key row and with the
    machine's left margin stripped.

    Row 24 is the SCREEN-0 function-key display, which both references show and
    zerobas does not; left in, every row would diverge for a reason unrelated to
    the subject. The margin differs by machine (C-BIOS renders at column 1, the
    VG-8020 at column 2), so rows are fully stripped. That discards the sign
    space in a number like ` 0`, a real loss and the right trade: the sign space
    is gated by the print battery, and keeping it would make every row here
    diverge on the margin instead.

    So `lps-` reads `0`, not ` 0 `: a rule about LPOS's own number format cannot
    be stated from this battery, only its value."""
    txt = raw or ""
    return [txt[i:i + 40].strip() for i in range(0, len(txt), 40)][:-1]


def strip_prompt(row):
    """Drop a leading machine prompt: the references open with `Ok` and zerobas
    with `ZB`. A row that starts with one is an echo; a row equal to one is a
    bare prompt (omsx_repl.PROMPTS' own note)."""
    for p in PROMPTS:
        if row.startswith(p):
            return row[len(p):]
    return row


def anchor_for(lines):
    """The typed line the reading starts after, derived, never hand-listed.

    The reading must span everything the subject printed, so the anchor is the
    line carrying the verb under test, not the last line typed. Anchoring on a
    trailing `LIST` measures the listing only: every message the verb emitted
    falls outside the window, and a machine that printed nothing passes. Deriving
    the anchor means a new row cannot quietly reintroduce a narrow window.

    For `lps-` the verb and the reading are on the same line, so the anchor is
    that line and the reading is what follows its echo."""
    for ln in lines:
        for verb in ("LPRINT", "LPOS", "LFILES", "FILES", "RUN", "PRINT"):
            if verb in ln:
                return ln
    return lines[-1] if lines else ""


def reading(raw, anchor):
    """Everything printed after the anchor command's echo.

    Two distinct empty sentinels, never one: `<NO ECHO>` says the apparatus lost
    the anchor and nothing was measured; `<nothing>` says the machine printed
    nothing, which for some rows is the answer. Collapsing them would let an
    apparatus failure compare equal across sides and score as agreement."""
    rows = [strip_prompt(r) for r in screen_rows(raw)]
    idx = None
    for i, r in enumerate(rows):
        if r == anchor:
            idx = i
    if idx is None:
        return "<NO ECHO>"
    out = [r for r in rows[idx + 1:] if r and r not in PROMPTS]
    return " / ".join(out) if out else "<nothing>"


def prn_reading(raw):
    """The printer half of a `screen_printer` capture, with CR and LF visible.

    The framing is part of the answer -- `X\\r\\n` is the rule and `X` is not --
    so it may not be stripped."""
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


def run_side(side, only):
    """Every battery this side can measure -> {label: reading}."""
    cfg = SIDES[side]
    out = {}

    def sel(rows):
        return [r for r in rows
                if not only or any(r[0].startswith(o) for o in only)]

    log = probe_tmp.tmp(f"zb_lptverb_{side}.log")
    plug = (f"set printerlogfilename {{{log}}}", "plug printerport logger")

    # zerobas boots at the VG-8020's width of 37, the CF-3300 (this probe's disk
    # oracle) at 39. FILES packs to the live width, so a disk row would compare
    # 2-per-line against 3-per-line: the reference split, not a defect. zerobas's
    # side of a disk case starts at the oracle's width.
    def disk_width(diska):
        return ["WIDTH 39"] if (side == "zb" and diska) else []

    def prn_battery(rows, diska=None):
        """A printer-log battery: boot-per-case, reset carried into the case.

        openMSX truncates the log when the pluggable is plugged, i.e. once per
        boot. Batched, the log accumulates and each case's output is a delta,
        which goes silently wrong as soon as one case is re-run boot-per-case
        (that capture is a whole log). One boot per case makes every capture
        exactly that case's own output."""
        cases = [(("direct"), list(cfg["reset"]) + disk_width(diska) + list(lines))
                 for _, lines in rows]
        caps = omsx_repl.run_cases(
            cfg["machine"], cases, batch=False, reset=(),
                # Boot-per-case is load-bearing here, measured:
                # `evidence/batchcheck.py@3934b4f4d` ran this suite both ways. Batched,
                # the printer log accumulates, so `lpr-comma` reads
                #   'CTL\r\nX\r\n 5 \r\n-5 \r\nAB\r\nA             B\r\n'
                # where boot-per-case reads 'A             B\r\n'.
                # Both modes report ok and rc=0, so no exit status catches this;
                # only the row diff does. Do not switch this to batch=True.
                 boot=cfg["boot"],
            step=cfg["step"], prologue=plug,
            capture=("screen_printer", log), diska=diska)
        for (label, _), raw in zip(rows, caps):
            out[label] = prn_reading(raw)

    lpr = sel(LPR)
    if lpr:
        prn_battery(lpr)

    lps = sel(LPS)
    if lps:
        # boot-per-case: the printer column is accumulated state (docstring).
        cases = [("direct", list(cfg["reset"]) + list(lines))
                 for _, lines in lps]
        caps = omsx_repl.run_cases(
            cfg["machine"], cases, batch=False, reset=(), boot=cfg["boot"],
            step=cfg["step"], prologue=plug)
        for (label, lines), raw in zip(lps, caps):
            out[label] = reading(raw, anchor_for(lines))

    scr_rows = sel(SCR)
    if scr_rows:
        # Screen readout. Batched would be sound (no modal state and no
        # accumulated printer column is read), but they are cheap and three of
        # them write the printer, so they boot per case like `lps-`: a leftover
        # printer column is what `scr-lposflush` measures, and inheriting one
        # would answer its question for it.
        cases = [("direct", list(cfg["reset"]) + list(lines))
                 for _, lines in scr_rows]
        caps = omsx_repl.run_cases(
            cfg["machine"], cases, batch=False, reset=(), boot=cfg["boot"],
            step=cfg["step"], prologue=plug)
        for (label, lines), raw in zip(scr_rows, caps):
            out[label] = reading(raw, anchor_for(lines))

    def scr_battery(rows, diska=None):
        """A screen-readout battery on a mounted image: boot-per-case."""
        cases = [("direct", list(cfg["reset"]) + disk_width(diska) + list(lines))
                 for _, lines in rows]
        caps = omsx_repl.run_cases(
            cfg["machine"], cases, batch=False, reset=(), boot=cfg["boot"],
            step=cfg["step"], prologue=plug, diska=diska)
        for (label, lines), raw in zip(rows, caps):
            out[label] = reading(raw, anchor_for(lines))

    lfl = sel(LFL)
    if lfl and side in LFILES_SIDES:
        # Two fixtures; which one a row mounts is data, not a guess.
        for src, rows in ((TEST_DSK, [r for r in lfl if r[0] not in LFL_EMPTY]),
                          (EMPTY_DSK, [r for r in lfl if r[0] in LFL_EMPTY])):
            if not rows:
                continue
            if not os.path.exists(src):
                # A distinct sentinel, not an agreement: the gate treats any
                # `<NO ...>` as a divergence, so a missing fixture can never
                # read as "both sides printed nothing".
                for label, _ in rows:
                    out[label] = "<NO DISK FIXTURE>"
                continue
            tag = os.path.basename(src).replace(".dsk", "")
            # Every row gets its own copy, not just the rows that write on a
            # correct build. The committed fixture is never the file openMSX is
            # handed, and neither is any other row's: sharing one working copy
            # is wrong for any build other than a correct one, and a knife
            # exists to run other ones. Measured: under the `do_files`
            # op-selector cut, `lfl-inpb` wrote its own wildcard FCB into the
            # image's first directory entry, so `lfl-all`, `lfl-wild` and
            # `lfl-sink` each read `????????.BAS` on a later boot. `lfl-all` run
            # alone under the same cut is byte-identical to baseline.
            # Boot-per-case reboots the machine; it does not re-mount a clean
            # disk. `scr_battery` and `prn_battery` are separate `run_cases`
            # invocations, so RAM cannot carry between them and the image is the
            # only state they share. The cost is one ~720 KB copy per row in the
            # per-process scratch directory `probe_tmp` removes at exit.
            for row in rows:
                dsk = probe_tmp.tmp(f"zb_lptverb_{side}_{tag}_{row[0]}.dsk")
                shutil.copy(src, dsk)
                if row[0] in LFL_SCREEN:
                    scr_battery([row], diska=dsk)
                else:
                    prn_battery([row], diska=dsk)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sides", default="vg8020,cf3300,zb")
    ap.add_argument("--only", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 unless every row agrees across the sides that "
                         "can measure it")
    a = ap.parse_args()

    sides = [s for s in a.sides.split(",") if s]
    only = [o for o in a.only.split(",") if o]
    for s in sides:
        if s not in SIDES:
            sys.stderr.write(f"unknown side {s!r}\n")
            return 2

    results = {}
    for s in sides:
        for r in range(a.repeat):
            got = run_side(s, only)
            if r and got != results[s]:
                sys.stderr.write(
                    f"⚠️  {s}: repeat {r + 1} disagrees with repeat 1 -- the "
                    "reading is not stable, so no verdict is possible\n")
                for k in sorted(set(got) | set(results[s])):
                    if got.get(k) != results[s].get(k):
                        sys.stderr.write(
                            f"    {k}: {results[s].get(k)!r} vs {got.get(k)!r}\n")
                return 2
            results[s] = got

    labels = ([r[0] for r in LPR] + [r[0] for r in LPS]
              + [r[0] for r in SCR] + [r[0] for r in LFL])
    labels = [l for l in labels if any(l in results[s] for s in sides)]

    print(f"D-LPTVERB — LPRINT / LPOS / LFILES   sides: {', '.join(sides)}")
    print("=" * 78)
    # One side is a characterization, not a comparison. Scoring a single-side
    # run as agree/diff would print DIFF on every row of a good measurement, a
    # verdict the run cannot support either way. Say so instead.
    if len(sides) < 2:
        for label in labels:
            for s in sides:
                if label in results[s]:
                    print(f"     {label:<12} {results[s][label]!r}")
        print("=" * 78)
        print(f"{len(labels)} row(s) measured on {sides[0]} — CHARACTERIZATION, "
              "no agreement verdict is possible from one side")
        if a.gate:
            sys.stderr.write("lptverb: --gate needs at least two sides\n")
            return 2
        return 0

    agree = dis = 0
    for label in labels:
        # A row is scored over the sides that can measure it. LFILES has no
        # VG-8020 answer by construction, and calling that a divergence would
        # make the gate red for a fact about the hardware.
        vals = {s: results[s][label] for s in sides if label in results[s]}
        ok = len(set(vals.values())) == 1 and len(vals) > 1
        if any(v.startswith("<NO ") or v.startswith("<BAD ")
               for v in vals.values()):
            ok = False          # an apparatus sentinel is never an agreement
        note = ""
        if len(vals) < len([s for s in sides]):
            missing = [s for s in sides if label not in results[s]]
            note = f"   [not measurable on: {','.join(missing)}]"
        agree += ok
        dis += not ok
        print(f"{'ok ' if ok else 'DIFF'} {label:<12} "
              + ("  ".join(f"{s}={vals[s]!r}" for s in vals)
                 if not ok else repr(next(iter(vals.values()))))
              + note)
    print("=" * 78)
    print(f"{agree}/{agree + dis} rows agree")
    print(f"LFILES battery sides: {','.join(LFILES_SIDES)} — the VG-8020 has no "
          "disk ROM and CANNOT measure it (stated, not silently dropped)")
    # No silent caps: if a battery was not selected, say which and why, so a
    # green headline cannot be mistaken for whole-surface coverage.
    ran = {l for l in labels}
    for name, rows, why in (
            ("lfl- (LFILES)", LFL, "excluded by --only"),
            ("lpr- (LPRINT)", LPR, "excluded by --only"),
            ("lps- (LPOS)", LPS, "excluded by --only"),
            ("scr- (screen halves)", SCR, "excluded by --only")):
        if not any(r[0] in ran for r in rows):
            print(f"NOT GATED: {name} — {why}")
    if a.gate and dis:
        sys.stderr.write(f"lptverb: {dis} row(s) diverge\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
