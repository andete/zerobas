#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""What does `LOF(#n)` report, for every way a channel can be opened?

The filed row `OPEN "ZQ.DAT" FOR OUTPUT AS #1 : PRINT LOF(1)` reads 0 on the
CF-3300 and -1 on zerobas. That row cannot say why, and it walks only one of the
paths that make a channel's size field live. This battery answers three
questions it cannot:

  1. Is the -1 a stale value?  `stale_prev`/`stale_big` open a known-size file,
     close it, then create a new one. If the size field is never initialised on
     the create path, zerobas must print the previous file's size (26 / 2048),
     not -1. If it prints -1 there too, something actively stores $FFFF and the
     diagnosis is wrong; this row can refute the fix before it is written.

  2. Which rule does the reference follow?  "0 on a new OUTPUT channel" fits both
     "the size field is zeroed at OPEN" and "LOF reads the directory entry, which
     is 0 for a just-created file". A second instrument separates them: every
     case's /tmp disk image is parsed after the run and the on-disk directory
     size is reported beside the LOF reading (`dir` column). `exist_out` opens an
     existing 26-byte file FOR OUTPUT; if LOF says 0 while the directory still
     says 26, LOF is not reading the directory.
     The verdict compares both columns, each with its own oracle lock
     (REF_EXPECT / DIR_EXPECT) and filed-divergence list (KNOWN_DIVERGE /
     DIR_DIVERGE), so a row can go red on either instrument.

  3. What is the denominator?  A channel's size field is made live by several
     paths: INPUT (fat_io_open), OUTPUT (fat_io_create), APPEND on an existing
     file, APPEND on a missing file (falls into create), RANDOM on an existing
     file, and RANDOM on a missing file (fat_rand_open's fro_create).
     `append_*`/`rand_*` walk the ones the filed row does not, so the fix is
     aimed at the class rather than at the one row that was noticed.

APPARATUS -- inherited from diskbasic_probe_chancost.py, for the reason documented
there: `omsx_repl` scrapes the SCREEN 0 name table at $0000/40 columns, and
CF-3300 Disk BASIC boots to SCREEN 1 ($1800/32 columns). This probe measures
`scrmod` out of RAM and picks the name table from it, so it reads both machines.
The reference's SCREEN 1 name table is 32 cells wide but Disk BASIC boots it at
`linlen=$1d` = 29 columns with a left margin of 2, so a typed line over 29
characters wraps mid-echo. That does not affect the reading; it is why
`echo_missing` matches with whitespace removed rather than slicing rows to an
assumed width.

CONTROLS -- rows that must agree on both machines, so a red row elsewhere is
attributable to the subject rather than to the harness:
  * `ctl_syntax`  types a misspelled keyword and must show `Syntax error`. If it
    comes back clean the harness is not typing and every reading is worthless.
  * `lof_input`   `OPEN "HI.TXT" FOR INPUT` -> 26 on both (the filed control).
  * `lof_bin`     `OPEN "TEST.BIN" FOR INPUT` -> 2048 on both. A second known
    size, so the control is not a single point that could agree by accident.
  * `lof_closed`  `LOF(1)` with nothing open -> ERR 59 on both.
  * `trap_lof_closed`  the same LOF(1) under an armed `ON ERROR GOTO`, handler
    prints ERR -> 59 on both. Green before the not-open fix as well as after,
    which makes it a control: without it, a red `trap_print_closed` could not
    tell "the fix does not trap" from "this probe cannot read a trap". The
    handler prints the code, so `0` reads as "no error was raised" and the three
    outcomes stay distinguishable.
  * `roundtrip`   write, CLOSE, re-open FOR INPUT -> the real size on both. This
    catches a "fix" that zeroes the size field and lets the zero reach the
    directory at CLOSE.

CLEAN-ROOM: black-box only -- typed BASIC in, screen + documented sysvars out,
plus the FAT12 directory of the machine's own scratch disk image. No reference
ROM is read or disassembled.

DISK SAFETY: every case runs on a /tmp copy of the test image; the committed
.dsk is never mounted (OPEN FOR OUTPUT would mutate it).
"""
from __future__ import annotations

import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
_sys.path.insert(0, _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "lib"))

import argparse
import concurrent.futures as cf
import os
import re
import shutil
import signal
import struct
import subprocess
import tempfile
import time
# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402
import probe_refcache  # noqa: E402

OMSX = shutil.which("openmsx") or "/Applications/openMSX.app/Contents/MacOS/openmsx"
SRC_DSK = os.path.join(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "disk", "test720.dsk")

# side -> (machine, has-date-prompt, boot instant in emulated seconds, prompt).
# The prompt is what the echo guard anchors on, and it must be exact. The
# reference echoes a typed line at the start of its own row (after the SCREEN 1
# left margin, which the guard squeezes away); zerobas does too, so both sides
# anchor on "". Anchoring is what makes an inserted character visible -- a plain
# substring test passes `ZBPPRINT LOF(1)` because the correct text is still in
# there. If a prompt changes, every row fails loudly, which is the right
# direction for a guard to break in.
MACHINES = {
    "ref": ("National_CF-3300", True, 12.0, ""),
    "zb":  (os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"),
            False, 8.0, ""),  # `ZB` ends its row, like `Ok`
}

# The committed test image's directory, for reference:
#   TEST.BIN 2048 | HI.TXT 26 | PROG.BIN 57 | PROG.BAS 16 | PROG2.BAS 17
# ZQ.DAT does not exist on it -- that is what makes it the "freshly created" name.

# label -> (typed lines, directory name for the `dir` column or None).
# At most 6 lines (the 24-row screen scrolls) and 32 chars per line (SCREEN 1).
CASES = [
    # --- harness control: if this row comes back clean, nothing below is real.
    ("ctl_syntax",   (["OPEM \"HI.TXT\" FOR INPUT AS #1"], None)),

    # --- the filed defect, and its "still 0 after a write" half.
    ("new_out",      (['OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    ("new_out_wr",   (['OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                       'PRINT #1,"ABCDE"',
                       "PRINT LOF(1)"], "ZQ      DAT")),

    # --- is it stale? Open a known-size file, close it, then create a new one on
    # the same channel. "Never initialised" predicts the previous size; -1 would
    # mean something stores $FFFF and the diagnosis is wrong.
    ("stale_prev",   (['OPEN "HI.TXT" FOR INPUT AS #1',
                       "CLOSE",
                       'OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                       "PRINT LOF(1)"], None)),
    # ...and a second, different previous size, so a match cannot be coincidence.
    ("stale_big",    (['OPEN "TEST.BIN" FOR INPUT AS #1',
                       "CLOSE",
                       'OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                       "PRINT LOF(1)"], None)),

    # --- which rule? An existing 26-byte file opened FOR OUTPUT (truncate).
    # "Zeroed at OPEN" -> 0; "LOF reads the directory" -> 26 until the entry is
    # rewritten. The `dir` column holds what the directory has at dump time.
    ("exist_out",    (['OPEN "HI.TXT" FOR OUTPUT AS #1',
                       "PRINT LOF(1)"], "HI      TXT")),
    ("exist_out_wr", (['OPEN "HI.TXT" FOR OUTPUT AS #1',
                       'PRINT #1,"ABCDE"',
                       "PRINT LOF(1)"], "HI      TXT")),

    # --- the denominator: the other paths that make a size field live.
    ("append_new",   (['OPEN "ZQ.DAT" FOR APPEND AS #1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    # ...and the row that separates "the channel was never opened" from "it was
    # opened and LOF is broken". `append_new` cannot: its value is the last error
    # on screen, and `File not open` from the trailing `PRINT LOF(1)` is what it
    # reads whatever OPEN did. This row drops LOF and pokes the channel with a
    # different verb, so its value is the PRINT# rejection: an error means the
    # write was refused because of channel state, not LOF.
    ("append_new_wr", (['OPEN "ZQ.DAT" FOR APPEND AS #1',
                       'PRINT #1,"X"'], "ZQ      DAT")),
    ("append_exist", (['OPEN "HI.TXT" FOR APPEND AS #1',
                       "PRINT LOF(1)"], "HI      TXT")),
    ("rand_new",     (['OPEN "ZQ.DAT" AS #1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    ("rand_exist",   (['OPEN "HI.TXT" AS #1',
                       "PRINT LOF(1)"], "HI      TXT")),
    # does a RANDOM write move LOF while the channel is still open?
    ("rand_put",     (['OPEN "ZQ.DAT" AS #1',
                       "FIELD #1,10 AS A$",
                       'LSET A$="X"',
                       "PUT #1,1",
                       "PRINT LOF(1)"], "ZQ      DAT")),

    # --- docs/spec-basic-randput-dir-stamp.md ---------------------------------
    # `rand_put` exits with the channel still open, so "the reference does not
    # stamp the directory" is only licensed as "has not stamped it yet". Three
    # worlds reproduce that row: the reference stamps at CLOSE and zerobas does it
    # early (timing only); both stamp different numbers (user-visible); the
    # reference never stamps. These rows separate them.
    #
    # `rnd_put_cl` prints LOF(1) after the CLOSE on purpose. Its subject is the
    # `dir` column, but a row whose only reading is `dir` cannot tell "CLOSE ran
    # and stamped 0" from "the CLOSE line never arrived". The trailing read must be
    # FNO, an independent witness that the channel closed (a sentinel that also
    # means "no reading" is not a measurement).
    ("rnd_put_cl",   (['OPEN "ZQ.DAT" AS #1',
                       "FIELD #1,10 AS A$",
                       'LSET A$="X":PUT #1,1:CLOSE',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    # The user-visible round trip: what a later program reads. Re-opens RANDOM, not
    # FOR INPUT, because `rand_exist` pins that a RANDOM open of an existing file
    # seeds LOF from the directory (26 for HI.TXT, both machines), so this row's
    # LOF is the directory read through BASIC. Its attribution control is
    # `roundtrip`: a sequential write -> CLOSE -> re-open reads 8 on both machines,
    # so a red row here is attributable to the RANDOM path, not to CLOSE in general.
    ("rnd_put_rt",   (['OPEN "ZQ.DAT" AS #1',
                       "FIELD #1,10 AS A$",
                       'LSET A$="X":PUT #1,1:CLOSE',
                       'OPEN "ZQ.DAT" AS #1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    # The one measured cell agrees with two different rules. `rand_put` reads 256,
    # and `OPEN ... AS #1` with no LEN= defaults reclen to 256 (files.asm
    # `opr_default`), so 256 is both `recno * reclen` (1 x 256) and "one 256-byte
    # sector". A fix aimed at the wrong rule would reproduce that cell and be wrong
    # elsewhere. LEN=16 predicts 16 under the first, 256 under the second. (LEN=16,
    # not 10: zerobas requires a power-of-two reclen (basic/files.asm@4c2831f:256),
    # so LEN=10 would measure the LEN= parser.)
    ("rnd_put_len",  (['OPEN "ZQ.DAT" AS #1 LEN=16',
                       "FIELD #1,16 AS A$",
                       'LSET A$="X":PUT #1,1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
    # Assign or grow: decides what this item is worth. A PUT "grows" the field only
    # if it is max(old,new); nothing else rules out a plain assign. TEST.BIN already
    # holds 2048 bytes: `2048` here means grow, `256` means assign. If zerobas
    # assigned and also stamped the directory early, the entry would become 256 and
    # 1792 bytes unreachable -- data loss, not a timing cosmetic.
    # (Mutating TEST.BIN is safe: every case runs on its own /tmp copy.)
    ("rnd_put_big",  (['OPEN "TEST.BIN" AS #1',
                       "FIELD #1,10 AS A$",
                       'LSET A$="X":PUT #1,1',
                       "PRINT LOF(1)"], "TEST    BIN")),

    # --- CONTROLS: must agree on both machines.
    ("lof_input",    (['OPEN "HI.TXT" FOR INPUT AS #1',
                       "PRINT LOF(1)"], "HI      TXT")),
    ("lof_bin",      (['OPEN "TEST.BIN" FOR INPUT AS #1',
                       "PRINT LOF(1)"], "TEST    BIN")),
    ("lof_closed",   (["PRINT LOF(1)"], None)),
    # Attribution control for `append_new_wr`: the same PRINT# into an unopened
    # channel with no OPEN typed, so whatever it reports is a property of
    # PRINT#-on-a-closed-channel and nothing to do with APPEND. If this row and
    # `append_new_wr` diverge the same way, that is a pre-existing class.
    ("ctl_prwr_closed", (['PRINT #1,"X"'], None)),

    # --- docs/spec-basic-chan-notopen-err59.md -------------------------------
    # The closed-channel denominator. `ctl_prwr_closed` covers PRINT#; INPUT# and
    # LINE INPUT# are named by the same item and need rows too. All three raise
    # ERR 59 on the CF-3300 (measured).
    ("closed_input",   (["INPUT #1,A$"], None)),
    ("closed_lineinp", (["LINE INPUT #1,A$"], None)),

    # Trappability: what makes this a semantics fix, not a wording fix. zerobas's
    # `load_error` is a ret-based print path: it prints and the program continues,
    # so an armed ON ERROR GOTO never sees it. The handler prints ERR, so the
    # reading is the code, and `0` means no error was raised at all; that keeps
    # "trapped", "not trapped" and "nothing happened" three distinct values.
    ("trap_print_closed", (["10 ON ERROR GOTO 100", '20 PRINT #1,"X"',
                            "100 PRINT ERR", "RUN"], None)),
    ("trap_input_closed", (["10 ON ERROR GOTO 100", "20 INPUT #1,A$",
                            "100 PRINT ERR", "RUN"], None)),
    # ...and its green control: LOF on the same never-opened channel already raised
    # 59 and trapped. Without it, a red trap row above could not tell "the fix does
    # not trap" from "this probe cannot read a trap".
    ("trap_lof_closed",   (["10 ON ERROR GOTO 100", "20 A=LOF(1)",
                            "100 PRINT ERR", "RUN"], None)),

    # --- docs/spec-basic-gpfi-notopen-err59.md --------------------------------
    # The four verbs the previous item measured and left. `closed_get` and
    # `closed_field` were its allowlisted pins; `PUT` and `INPUT$` had no row. All
    # four raise ERR 59 on the CF-3300 with the channel never opened.
    ("closed_get",     (["GET #1,1"], None)),
    ("closed_field",   (['FIELD #1,10 AS A$'], None)),
    ("closed_put",     (["PUT #1,1"], None)),
    ("closed_inpd",    (["A$=INPUT$(3,#1)"], None)),
    # ...and their trappability, read as the code the handler printed. These four
    # already trapped (via stmt_error -> raise_error), just with ERR 2, so this is a
    # code change, not a control-flow one; these rows say so.
    ("trap_get_closed",   (["10 ON ERROR GOTO 100", "20 GET #1,1",
                            "100 PRINT ERR", "RUN"], None)),
    ("trap_put_closed",   (["10 ON ERROR GOTO 100", "20 PUT #1,1",
                            "100 PRINT ERR", "RUN"], None)),
    ("trap_field_closed", (["10 ON ERROR GOTO 100", "20 FIELD #1,10 AS A$",
                            "100 PRINT ERR", "RUN"], None)),
    ("trap_inpd_closed",  (["10 ON ERROR GOTO 100", "20 A$=INPUT$(3,#1)",
                            "100 PRINT ERR", "RUN"], None)),

    # Green controls: the channel modes that are correct for each verb must raise
    # nothing (`0`) on both machines. Without them, a "fix" that raised 59 or 61
    # unconditionally would turn every row green.
    # `ok_in_inpd` is load-bearing for the INPUT$ mode test, which runs ahead of
    # fch_select: it is the only row that notices if INPUT$ stopped reading.
    # `rand_put` (LOF 256) is the matching control for FIELD+PUT on a RANDOM channel.
    ("ok_in_inpd",     (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" FOR INPUT AS #1',
                         "30 A$=INPUT$(3,#1)", "100 PRINT ERR", "RUN"], None)),
    ("ok_rnd_get",     (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" AS #1',
                         "30 FIELD #1,10 AS A$:GET #1,1",
                         "100 PRINT ERR", "RUN"], None)),

    # The wrong-mode column. The reference answers five distinct codes across this
    # grid (5/55/58/59/61); these seven rows cover each rule and each rule's
    # boundary once, rather than all 17 cells.
    #   * wm_in_get + wm_app_put  -- GET/PUT on a disk channel that is not RANDOM
    #     -> 61, pinned at both ends of the disk modes and on both verbs.
    #   * wm_lpt_get vs wm_lpt_fld -- same LPT: channel, the reference answers 58
    #     for GET but 5 for FIELD. A fix that collapsed "device -> one code" goes
    #     red on exactly one of these two.
    #   * wm_rnd_inpd vs wm_out_inpd -- INPUT$'s two rules. RANDOM is 61, every
    #     other open mode is 55. Sampling only one is how a wrong rule gets
    #     carried forward as settled.
    ("wm_in_get",      (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" FOR INPUT AS #1',
                         "30 GET #1,1", "100 PRINT ERR", "RUN"], None)),
    ("wm_app_put",     (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" FOR APPEND AS #1',
                         "30 PUT #1,1", "100 PRINT ERR", "RUN"], None)),
    ("wm_lpt_get",     (["10 ON ERROR GOTO 100", '20 OPEN "LPT:" FOR OUTPUT AS #1',
                         "30 GET #1,1", "100 PRINT ERR", "RUN"], None)),
    ("wm_in_field",    (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" FOR INPUT AS #1',
                         "30 FIELD #1,10 AS A$", "100 PRINT ERR", "RUN"], None)),
    ("wm_lpt_fld",     (["10 ON ERROR GOTO 100", '20 OPEN "LPT:" FOR OUTPUT AS #1',
                         "30 FIELD #1,10 AS A$", "100 PRINT ERR", "RUN"], None)),
    ("wm_rnd_inpd",    (["10 ON ERROR GOTO 100", '20 OPEN "HI.TXT" AS #1',
                         "30 A$=INPUT$(3,#1)", "100 PRINT ERR", "RUN"], None)),
    ("wm_out_inpd",    (["10 ON ERROR GOTO 100", '20 OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                         "30 A$=INPUT$(3,#1)", "100 PRINT ERR", "RUN"], None)),

    # The ERR 52 class: a different class, rejected one check earlier (fch_valid),
    # so the not-open fixes do not move it.
    ("closed_ch2",     (['PRINT #2,"X"'], None)),

    # write -> CLOSE -> re-open: catches a fix that lets its zero reach the dir.
    ("roundtrip",    (['OPEN "ZQ.DAT" FOR OUTPUT AS #1',
                       'PRINT #1,"ABCDE"',
                       "CLOSE",
                       'OPEN "ZQ.DAT" FOR INPUT AS #1',
                       "PRINT LOF(1)"], "ZQ      DAT")),
]

# --- Oracle lock -------------------------------------------------------------
# The reference's measured answer per row. A change here is oracle drift (a
# different machine/ROM/disk), not a zerobas result, and fails the run on its own.
REF_EXPECT: dict = {
    "ctl_syntax":   "SYNTAX",
    "new_out":      0,       # a created file is 0 bytes...
    "new_out_wr":   0,       # ...and a SEQUENTIAL write does not move it
    "stale_prev":   0,       # ...whatever was open on the channel before
    "stale_big":    0,
    "exist_out":    0,       # ...even when the file existed and is truncated
    "exist_out_wr": 0,
    "append_new":   "FNO",   # APPEND of a MISSING file: `File not found`, no
                             # channel opened, no directory entry made -- so the
                             # following LOF reports ERR 59 (§4 of the
                             # characterization).
    "append_new_wr": "FNO",  # ...and the PRINT# into that unopened channel is
                             # refused with ERR 59 too (measured, not assumed: it
                             # could have been ERR 52). No LOF is typed, so this
                             # reading does not go through LOF at all.
    "append_exist": 26,      # APPEND of an existing file: its current size
    "rand_new":     0,
    "rand_exist":   26,
    "rand_put":     256,     # a RANDOM PUT moves the field LIVE (recno*reclen)
    # --- docs/spec-basic-randput-dir-stamp.md, all measured on the CF-3300.
    "rnd_put_cl":   "FNO",   # LOF read after the CLOSE -> `File not open`: the
                             # witness that the CLOSE ran. A number here would
                             # mean the channel was still open and the `dir`
                             # reading would be about something else.
    "rnd_put_rt":   256,     # ...and a later program re-opening the file reads
                             # 256, the same value: the round trip agrees.
    "rnd_put_len":  16,      # LEN=16 -> 16, not 256. The rule is `recno*reclen`;
                             # "one 256-byte sector" is refuted. `rand_put`'s 256
                             # could not tell them apart (1 x 256 either way).
    "rnd_put_big":  2048,    # PUT #1,1 (256 bytes) into an existing 2048-byte
                             # file leaves LOF at 2048: the field is not assigned.
                             # Neither this row nor `rand_put` pins max() alone:
                             # `rand_put` shows it grows (0 -> 256), this one that
                             # it does not shrink. The pair is the rule.
    "lof_input":    26,
    "lof_bin":      2048,
    "lof_closed":   "FNO",
    "ctl_prwr_closed": "FNO",   # PRINT# into an unopened channel: ERR 59 as well
                                # (measured; attribution control for append_new_wr)
    # --- docs/spec-basic-chan-notopen-err59.md, all measured on the CF-3300.
    "closed_input":   "FNO",    # INPUT# on a never-opened channel: ERR 59
    "closed_lineinp": "FNO",    # ...and LINE INPUT#, which shares the same arm
    "trap_print_closed": 59,    # the handler ran and printed 59, so the
    "trap_input_closed": 59,    # reference's ERR 59 here is trappable; a `0`
    "trap_lof_closed":   59,    # would mean no error was raised at all
    # --- docs/spec-basic-gpfi-notopen-err59.md, all measured on the CF-3300.
    "closed_get":     "FNO",    # GET on a never-opened channel: ERR 59...
    "closed_field":   "FNO",    # ...FIELD...
    "closed_put":     "FNO",    # ...PUT...
    "closed_inpd":    "FNO",    # ...and INPUT$. All four, one rule.
    "trap_get_closed":   59,    # and all four trap: the handler ran and printed
    "trap_put_closed":   59,    # the code. A `0` would mean nothing was raised,
    "trap_field_closed": 59,    # so trapped / not trapped / nothing happened
    "trap_inpd_closed":  59,    # stay distinct.
    "ok_in_inpd":      0,       # control: INPUT$ on a channel open FOR INPUT reads
                                # normally -- nothing is raised.
    "ok_rnd_get":      0,       # control: FIELD + GET on a real RANDOM channel.
    # The wrong-mode grid: five distinct codes, each measured:
    "wm_in_get":      61,       # GET,   disk channel not RANDOM -> bad file mode
    "wm_app_put":     61,       # PUT,   ditto at the APPEND end of the disk modes
    "wm_lpt_get":     58,       # GET,   DEVICE channel -> sequential i/o only
    "wm_in_field":    61,       # FIELD, disk channel not RANDOM -> bad file mode
    "wm_lpt_fld":      5,       # FIELD, DEVICE channel -> illegal function call,
                                # not 58: the same LPT: channel answers 58 to GET
                                # and 5 to FIELD. This row and wm_lpt_get keep
                                # those two apart.
    "wm_rnd_inpd":    61,       # INPUT$ on RANDOM -> bad file mode...
    "wm_out_inpd":    55,       # ...but on any other open mode -> input past end.
                                # Measuring only one of the two INPUT$ rules is how
                                # a wrong rule gets carried forward.
    "closed_ch2":     "BFN",    # #2 > MAXFILES=1 -> ERR 52 `bad file number`, a
                                # different class from 59, rejected one check
                                # earlier. It does not generalise: `PRINT #0,"X"`
                                # measures FNO, not BFN, because channel 0 is a
                                # legal channel number that is merely not open, so
                                # the checker is shared with two exceptions (CLOSE
                                # and OPEN) rather than "route the rejects to 52".
                                # The full 12x6 grid lives in
                                # diskbasic_probe_badfnum.py; this row is the seam
                                # between the two gates.
    "roundtrip":    8,       # "ABCDE" + CRLF + Ctrl-Z
}

# The directory oracle: the second instrument's own lock, one entry per case that
# names a directory. A row agrees only if both the LOF and the `dir` columns
# agree; a column that is printed but not compared cannot make a row red.
DIR_EXPECT: dict = {
    "new_out":      0,
    "new_out_wr":   0,       # a SEQUENTIAL write does not reach the directory
    "exist_out":    0,       # OPEN FOR OUTPUT truncates the entry at open
    "exist_out_wr": 0,
    "append_new":   "absent",   # the whole point: no entry is made
    "append_new_wr": "absent",
    "append_exist": 26,
    "rand_new":     0,
    "rand_exist":   26,
    "rand_put":     0,       # ...while LOF already reads 256 (characterization §3)
    # --- docs/spec-basic-randput-dir-stamp.md, measured on the CF-3300.
    "rnd_put_cl":   256,     # the reference does stamp the root-directory entry,
                             # at CLOSE. `rand_put`'s 0 only meant "not stamped
                             # yet".
    "rnd_put_rt":   256,     # ...and it is still 256 after a later RANDOM re-open,
                             # so nothing about the re-open moves it either.
    "rnd_put_len":  0,       # LEN=16, no CLOSE: same pre-CLOSE 0 as `rand_put`.
    "rnd_put_big":  2048,    # an existing 2048-byte entry is not truncated by a
                             # 256-byte PUT on either machine: the early stamp is
                             # a timing difference, not data loss.
    "lof_input":    26,
    "lof_bin":      2048,
    "roundtrip":    8,
}

# --- Gate: filed and expected divergences, keyed by their (ref, zb) values, so a
# row that starts diverging differently still trips the gate. Everything not
# listed must match the reference. `--gate` fails on a filed entry that has
# stopped diverging, so an entry cannot rot silently.
#
# `OPEN ... FOR APPEND` on a missing file refuses on both machines
# (docs/spec-basic-append-missing-refuse.md). A parity claim must cite a probe
# that exercises the case: disk_probe_append.py only appends to an existing file.
# PRINT#/INPUT#/LINE INPUT# on a not-open channel raise the trappable ERR 59 the
# CF-3300 does (docs/spec-basic-chan-notopen-err59.md), by calling the classifier
# LOF already reaches (`fch_mode_class`, basic/expr.asm). The rejected-channel
# class (12 verbs x 6 channel classes) is gated by diskbasic_probe_badfnum.py
# (docs/spec-basic-badfnum-channel-class.md).
#
# The list is empty, and empty is an asserted state: an allowlist that must keep
# matching is a control, one that only suppresses is rot, and with no entries the
# stopped-diverging check is vacuous. An entry parked here must be filed with its
# measurement and an attribution control.
#   wm_lpt_fld  FIELD on a file opened to LPT: -- the reference 5 (Illegal function call), ours 61 (Bad file
#               mode); D-LPTFIELD (todo/open/D-LPTFIELD.md), left for the disk ROM's room. The control is the row
#               itself: any other pair trips the gate.
KNOWN_DIVERGE: dict = {"wm_lpt_fld": (5, 61)}

# The same, for the directory column.
#
# These two entries are permanent, by a decision
# (docs/spec-basic-randput-dir-stamp.md), so the reason carries its own
# measurement. A RANDOM `PUT` stamps the root-directory size field on zerobas
# immediately (recno * reclen) while the reference leaves the entry alone until
# `CLOSE`. Rows that exit with the channel still open only license "not stamped
# yet", so the CLOSE rows settle it:
#   rnd_put_cl  PUT then CLOSE          -> ref dir 256 (and LOF reads FNO, the
#                                          witness that the CLOSE really ran)
#   rnd_put_rt  ...then re-open and LOF -> 256 on both machines
# The round trip agrees, so no BASIC program can observe the difference: it is a
# when, not a what. `rnd_put_big` shows a 256-byte PUT does not truncate an
# existing 2048-byte entry on either machine, so the early stamp is not data
# loss, so it is left.
# Unmeasured: a machine reset between the PUT and the CLOSE leaves the two disks
# different. No probe here can reset mid-program, and the reference merely loses
# the write in that window (TODO.md).
#
# These rows also falsify the gate itself: their LOF columns agree and only `dir`
# separates the machines, so a dir comparison that stayed green here would be
# measuring nothing.
DIR_DIVERGE: dict = {
    "rand_put":     (0, 256),   # default reclen 256, no CLOSE
    # ...and the same divergence at a different value: the early stamp follows
    # `recno * reclen` (16), not a 256-shaped coincidence of the sector size.
    "rnd_put_len":  (0, 16),    # LEN=16, no CLOSE
}

ERR_CLASSES = {
    "SYNTAX": ("syntax error",),
    "IFC":    ("illegal function call",),
    "FNF":    ("file not found",),
    "BFN":    ("bad file number",),
    "FNO":    ("file not open",),
    "OOM":    ("out of memory",),
    # The wrong-mode codes. Present so a reference message this battery can produce
    # never classifies as `None`, which also reads as "nothing went wrong".
    "BFM":    ("bad file mode",),        # ERR 61
    "SIO":    ("sequential i/o only",),  # ERR 58
    "IPE":    ("input past end",),       # ERR 55
    "DIO":    ("disk i/o error", "disk offline"),
    # zerobas's own lowercase catch-all for the file/channel family (bload.asm
    # `load_error`). The reference never prints it, so LOADERR is always a
    # zerobas-side reading. Without it `load error` classifies as None, which is
    # also what a row reads when nothing went wrong: on `append_new_wr` those are
    # the two opposite outcomes the row separates (write silently accepted vs
    # refused). A value that means both is not a measurement.
    "LOADERR": ("load error",),
}


def err_class(text: str):
    """Map a screen line to an error class, or None if it is not an error."""
    low = text.lower()
    for cls, needles in ERR_CLASSES.items():
        for n in needles:
            if n in low:
                return cls
    return None


def dir_size(dsk_path: str, name11: str):
    """The FAT12 root-directory size field for an 11-byte 8.3 name, or None.

    The second instrument: read from the machine's own scratch image after it
    exits, so `LOF` is compared against what the directory holds rather than
    against another reading of the same cell. Returns "absent" if no entry matches.
    """
    try:
        with open(dsk_path, "rb") as fh:
            d = fh.read()
    except OSError:
        return None
    if len(d) < 512:
        return None
    bps = struct.unpack("<H", d[11:13])[0]
    res = struct.unpack("<H", d[14:16])[0]
    nfat = d[16]
    nroot = struct.unpack("<H", d[17:19])[0]
    spf = struct.unpack("<H", d[22:24])[0]
    if bps != 512:
        return None
    root = (res + nfat * spf) * bps
    want = name11.encode("ascii")
    for i in range(nroot):
        e = d[root + i * 32: root + i * 32 + 32]
        if len(e) < 32 or e[0] == 0:
            break
        if e[0] == 0xE5 or (e[11] & 0x18):
            continue
        if e[:11] == want:
            return struct.unpack("<I", e[28:32])[0]
    return "absent"


def tcl_quote(s: str) -> str:
    # CR must be the escape \r; a raw 0x0d breaks Tcl's line parsing and the
    # Enter event is silently dropped.
    out = []
    for ch in s:
        if ch == "\r":
            out.append("\\r")
        elif ch in '"\\[]$':
            out.append("\\" + ch)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def build_tcl(out_path: str, lines, date_prompt: bool, boot_t: float,
              step: float = 14.0) -> str:
    L = ["set throttle off",
         f"set __f [open {{{out_path}}} w]",
         "proc __hex {a l} { binary scan [debug read_block memory $a $l] H* h; return $h }",
         "proc __hex_v {a l} { binary scan [debug read_block VRAM $a $l] H* h; return $h }",
         "proc __dump {} {",
         "  global __f",
         '  puts $__f "meta scrmod=[__hex 0xFCAF 1] linlen=[__hex 0xF3B0 1]"',
         '  puts $__f "scr0=[__hex_v 0x0000 960]"',
         '  puts $__f "scr1=[__hex_v 0x1800 768]"',
         "  flush $__f",
         "}"]
    t = boot_t
    if date_prompt:
        L.append(f'after time {t} {{ type "\\r" }}')   # clear "Enter date"
        t += 4.0
    else:
        # zerobas's date question, answered at 4 s so the typed lines keep their
        # times (moving them later realigned them with the repeat countdown and
        # doubled first characters: scratchpad/step7c_lof_v.out).
        L.append('after time 4 { type "\\r" }')
    for ln in lines:
        # openMSX drops a CR that shares a burst with text under `throttle off`,
        # so each Enter is its own event ~3s after its command.
        #
        # 14.0 s per line, not chancost's 4.5 (measured). At 4.5 the CF-3300 ate
        # whole chunks of the line after any line that touched the disk
        # (`PRINT LOF(1)` arrived as `PRO)`, `OPEN "ZQ.DAT" FOR INPUT AS #1` as
        # `OZQ R INPUT AS #1`) and answered with a real `Syntax error`. Disk BASIC
        # does not poll the keyboard while the FDC is busy but `type` keeps
        # injecting; chancost's cadence is safe only because its rows are FRE(0)
        # reads. At 9.0 the drops stopped but zerobas duplicated the first
        # character of the line after a create (`PRINT LOF(1)` -> `PPRINT LOF(1)`)
        # on both `stale_*` rows: the same busy-FDC window, as an inserted
        # character. 14.0 clears both, on both machines, across the battery.
        # A mangled line cannot be told from a semantic failure by its answer. The
        # delay makes mangling rare; the echo guard (echo_missing) makes it loud
        # and is the load-bearing half. Neither replaces the other.
        L.append(f"after time {t} {{ type {tcl_quote(ln)} }}")
        L.append(f'after time {t + 3.0} {{ type "\\r" }}')
        t += step
    L.append(f"after time {t + 2.0} {{ __dump }}")
    L.append(f"after time {t + 4.0} {{ close $__f; exit }}")
    return "\n".join(L) + "\n"


def decode_raw(hexv: str, cols: int):
    """The name table as a list of unstripped rows, one string per screen row."""
    data = bytes.fromhex(hexv)
    return ["".join(chr(c) if 32 <= c < 127 else " "
                    for c in data[r * cols:(r + 1) * cols])
            for r in range(len(data) // cols)]


def decode(hexv: str, cols: int):
    return [r.strip() for r in decode_raw(hexv, cols)]


def echo_missing(raw_rows, lines, prompt: str):
    """Which typed lines are not echoed on screen, i.e. arrived mangled.

    The apparatus guard. A dropped keystroke turns `PRINT LOF(1)` into `PRO)`, and
    the machine answers with a real `Syntax error`, which reads as a finding about
    LOF. Concatenating the rows gives the screen as one string, and a wrapped echo
    is contiguous in it, so a substring test covers wrapped and unwrapped lines.

    Match with all whitespace removed, from both sides:
      * the name table is 32 cells wide but CF-3300 Disk BASIC boots SCREEN 1 at
        `linlen=$1d` = 29 columns, so a 30-character line wraps and the unused
        cells land between the halves of the echo; comparing against full 32-wide
        rows flagged 10 of 16 rows with perfect screens;
      * slicing to `linlen` is also wrong: the reference indents SCREEN 1 by a left
        margin of 2 (measured; C-BIOS uses 1), so `r[:29]` cuts the last two
        characters off a full-width line.
    Stripping whitespace is independent of margin, `linlen` and wrap point, so it
    needs no per-machine constant. The cost is that a dropped space no longer
    trips the guard; acceptable, because the drops this catches swallow whole
    chunks, and BASIC ignores spacing anyway.
    Assumes nothing scrolls off: keep every case at <= 5 typed lines.
    """
    squeeze = lambda s: "".join(s.split())
    # every row, and every run of 2 or 3 consecutive rows, as one squeezed string
    # (a wrapped echo spans rows; nothing here wraps past three).
    cand = set()
    for i in range(len(raw_rows)):
        for n in (1, 2, 3):
            cand.add(squeeze("".join(raw_rows[i:i + n])))
    return [ln for ln in lines if prompt + squeeze(ln) not in cand]


def run_case(side: str, label: str, lines, dirname, step: float = 14.0):
    machine, date_prompt, boot_t, prompt = MACHINES[side]
    dsk = tempfile.NamedTemporaryFile(suffix=".dsk", prefix=f"lof_{side}_{label}_",
                                      delete=False).name
    shutil.copy(SRC_DSK, dsk)              # /tmp copy -- never the committed image
    out = f"/tmp/lof_{side}_{label}.txt"
    tcl = out + ".tcl"
    with open(tcl, "w") as fh:
        fh.write(build_tcl(out, lines, date_prompt, boot_t, step))
    if os.path.exists(out):
        os.unlink(out)
    cmd = [OMSX, "-machine", machine, "-diska", dsk,
           "-command", "set renderer none; set sound_driver null", "-script", tcl]

    def launch():
        proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.time() + 240
        while proc.poll() is None and time.time() < deadline:
            try:                                  # wake at the exit
                proc.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                pass
        if proc.poll() is None:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return "TIMEOUT"
        return "ok"
    # The reference's run goes through the store (cached_run); the disk is an
    # in-out (the second instrument reads the directory the machine left); zerobas
    # is measured every time.
    if probe_refcache.cached_run(cmd, [out], launch, inouts=[dsk], ok=lambda v: v == "ok")[1] == "TIMEOUT":
        os.unlink(dsk)
        return side, label, None, ["TIMEOUT"], "", None
    # the SECOND instrument: read the directory the machine left behind.
    dsz = dir_size(dsk, dirname) if dirname else None
    os.unlink(dsk)
    if not os.path.exists(out):
        return side, label, None, ["NO CAPTURE (machine/ROMs missing?)"], "", dsz
    s0, s1, r0, r1, meta, scrmod, linlen = [], [], [], [], "", 0, 0
    for line in open(out):
        line = line.rstrip("\n")
        if line.startswith("scr0="):
            r0 = decode_raw(line.partition("=")[2], 40)
            s0 = [r.strip() for r in r0]
        elif line.startswith("scr1="):
            r1 = decode_raw(line.partition("=")[2], 32)
            s1 = [r.strip() for r in r1]
        else:
            meta = line
            for tok in line.split():
                if tok.startswith("scrmod="):
                    scrmod = int(tok.split("=")[1], 16)
                elif tok.startswith("linlen="):
                    linlen = int(tok.split("=")[1], 16)
    # geometry measured, not assumed
    rows = [r for r in (s1 if scrmod == 1 else s0) if r]
    # the apparatus guard runs before any answer is read off the screen.
    missing = echo_missing(r1 if scrmod == 1 else r0, lines, prompt)
    if missing:
        return (side, label, "MANGLED", rows + [f"NOT ECHOED: {missing!r}"],
                meta, dsz)
    value = None
    for r in rows:                                   # an error outranks a number
        cls = err_class(r)
        if cls:
            value = cls
    if value is None:
        nums = [int(r) for r in rows if re.fullmatch(r"-?\d+", r)]
        value = nums[-1] if nums else None
    return side, label, value, rows, meta, dsz


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated case labels")
    ap.add_argument("--side", choices=("ref", "zb", "both"), default="both")
    ap.add_argument("--gate", action="store_true",
                    help="fail on oracle drift or on any unfiled divergence")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    ap.add_argument("--line-delay", type=float, default=14.0,
                    help="emulated seconds per typed line (default 14.0, the "
                         "measured-safe value). Settable mainly so the echo "
                         "guard can be shown to CUT: at 4.5 the CF-3300 drops "
                         "keystrokes on disk-busy lines and zerobas doubles them.")
    ap.add_argument("-v", "--verbose", action="store_true", help="print screens")
    args = ap.parse_args()
    if not os.path.isfile(SRC_DSK):
        print(f"missing test image: {SRC_DSK}")
        return 2
    cases = CASES
    if args.only:
        want = {s.strip() for s in args.only.split(",") if s.strip()}
        cases = [c for c in CASES if c[0] in want]
        if not cases:
            print(f"--only matched no cases: {sorted(want)}")
            return 2
    sides = ("ref", "zb") if args.side == "both" else (args.side,)
    jobs = [(s, lbl, lines, dn, args.line_delay)
            for lbl, (lines, dn) in cases for s in sides]
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        results = list(ex.map(lambda j: run_case(*j), jobs))
    by = {(s, l): (v, rows, meta, dsz) for s, l, v, rows, meta, dsz in results}

    print(f"{'case':<14} {'ref LOF':>9} {'ref dir':>9} "
          f"{'zb LOF':>9} {'zb dir':>9}   verdict")
    print("-" * 78)
    oracle_bad, diverge, mangled = [], [], []
    for label, _ in cases:
        rv, rd = (by.get(("ref", label), (None, [], "", None))[0],
                  by.get(("ref", label), (None, [], "", None))[3])
        zv, zd = (by.get(("zb", label), (None, [], "", None))[0],
                  by.get(("zb", label), (None, [], "", None))[3])
        note = ""
        # Checked first, never folded into the comparison: two MANGLED sides
        # compare equal and would print "agree", a row that measured nothing
        # reading as a row that passed.
        if "MANGLED" in (rv, zv):
            note = "MANGLED (a typed line was not echoed -- NOT a reading)"
            mangled.append(label)
        elif "ref" in sides and label in REF_EXPECT and rv != REF_EXPECT[label]:
            note = f"ORACLE DRIFT (recorded {REF_EXPECT[label]!r})"
            oracle_bad.append(label)
        elif ("ref" in sides and label in DIR_EXPECT
                and rd != DIR_EXPECT[label]):
            note = f"DIR ORACLE DRIFT (recorded {DIR_EXPECT[label]!r})"
            oracle_bad.append(label)
        elif args.side == "both":
            # Both columns, each named in the verdict. The LOF reading and the
            # directory reading are two independent instruments (§5b of
            # docs/spec-basic-append-missing-refuse.md); a row where only one
            # separates the machines is what a single-column verdict would call
            # `agree`.
            vok = rv == zv
            dok = rd == zd
            vfiled = KNOWN_DIVERGE.get(label) == (rv, zv)
            dfiled = DIR_DIVERGE.get(label) == (rd, zd)
            bad = []
            if not (vok or vfiled):
                bad.append("LOF")
            if not (dok or dfiled):
                bad.append("dir")
            if bad:
                note = "DIVERGES (" + "+".join(bad) + ")"
                diverge.append((label, (rv, rd), (zv, zd)))
            elif vfiled or dfiled:
                note = "diverges (FILED: " + "+".join(
                    (["LOF"] if vfiled else []) + (["dir"] if dfiled else [])) + ")"
            else:
                note = "agree"
        print(f"{label:<14} {str(rv):>9} {str(rd):>9} "
              f"{str(zv):>9} {str(zd):>9}   {note}")
        if args.verbose:
            for s in sides:
                for r in by.get((s, label), (None, [], "", None))[1]:
                    print(f"      {s} | {r}")

    print()
    if "ref" in sides:
        print("meta(ref):", by.get(("ref", cases[0][0]), (None, [], "", None))[2])
    if "zb" in sides:
        print("meta(zb) :", by.get(("zb", cases[0][0]), (None, [], "", None))[2])

    # --- the harness control has to have bitten, or nothing above is a reading.
    ctl = [by.get((s, "ctl_syntax"), (None, [], "", None))[0] for s in sides
           if ("ctl_syntax") in {c[0] for c in cases}]
    if ctl and any(c != "SYNTAX" for c in ctl):
        print("\n*** HARNESS CONTROL FAILED: ctl_syntax did not report a syntax "
              f"error ({ctl}). Every reading above is worthless.")
        return 3

    # --- oracle completeness: a row with no recorded oracle is not locked and can
    # only ever report "agree", never "the reference moved". Adding a case without
    # recording its answer must be loud, so it is a gate failure.
    unlocked = [lbl for lbl, (_, dn) in cases
                if lbl not in REF_EXPECT
                or (dn is not None and lbl not in DIR_EXPECT)]
    if unlocked and "ref" in sides:
        print(f"\n*** ORACLE NOT RECORDED for {unlocked} -- add the measured "
              f"answer to REF_EXPECT (and DIR_EXPECT if the case names a "
              f"directory). Until then those rows are unlocked.")

    print(f"\n{len(cases)} cases, {len(diverge)} unfiled divergence(s), "
          f"{len(oracle_bad)} oracle drift(s), {len(mangled)} mangled")
    for label, rv, zv in diverge:
        print(f"  DIVERGES {label}: ref=(LOF,dir){rv!r} zb=(LOF,dir){zv!r}")
    if mangled:
        print(f"  MANGLED (re-run; raise the per-line delay): {mangled}")
        return 3        # always fatal, gate or not: not a measurement.
    if args.gate and (diverge or oracle_bad or (unlocked and "ref" in sides)):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
