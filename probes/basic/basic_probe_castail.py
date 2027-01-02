#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""What a machine prints after `RUN"CAS:x"` / `LOAD"CAS:x",R`.

The tape twin of `basic_probe_runtail.py`; the residual that battery filed is
`docs/archive/spec-basic-runtail.md` §9.

    `basic/cload.asm`'s `dl_cas_close` (LOAD"CAS:x",R) and `dr_is_cas`
    (RUN"CAS:x") end in the identical `jp run_prog` from a statement context, so
    the runtail battery's defect A is structurally present there too. That
    battery mounts a disk, not a `.cas`, so no row read them.

The mount needs no library change: `omsx_repl.run_cases` takes a `prologue` seam
that runs raw Tcl before the timeline, and `basic_probe_lnblank`'s `cld` rows
already mount a tape with `cassetteplayer insert`. This battery adds the `@WAIT`
budget per row and the tape fixture.

Each row is a whole-tail exact match (never a substring -- the subject is an
extra screen row):

  `cas-run-hit`        a program loaded from tape and run prints its own output
                       and nothing else
  `cas-run-hit-res`    ...even with a different program already resident
  `cas-loadr-hit`      `LOAD"CAS:x",R` is the same verb by another spelling
  `cas-run-brk`        a tape load aborted with Ctrl-STOP prints one message
  `cas-run-brk-res`    ...and does not then run the program already resident
  `cas-loadr-brk-res`  ...nor does the `LOAD",R` spelling of it
  `bare-run`           control: plain `RUN` is the path this battery does not
                       touch; it must keep printing exactly the program's output
  `cas-load-plain`     control: `LOAD"CAS:x"` without `,R` loads and does not
                       run -- its `:listing` half proves the tape arrived

The `cas2-*` rows read the search itself, on a two-file tape
(docs/archive/spec-basic-cassearch.md). Their subject is the progress line, so they read
their verb's line unfiltered:

  `cas2-load`          `LOAD"CAS:RT"` steps over `SK` and takes `RT`
  `cas2-merge`         ...so does `MERGE"CAS:"`, a different caller of the same
                       search engine
  `cas2-cload`         ...so does `CLOAD`, on the tokenised tape
  `cas2-bare`          `LOAD"CAS:"` with no name takes the first file: a
                       separate arm of the match, reached without the compare
                       loop, and the only row that can hold when the skip arm is
                       knifed
  `cas2-open`          `OPEN"CAS:" FOR INPUT` -- the fourth caller of the search

A tokenised tape that ends inside the program, read with CLOAD and broken with
Ctrl-STOP (knife-checked, one exit each):

  `cas-cut-link`       the tape ends after a link word's low byte -> the
                       loader's link-high failure exit (`ctp_link_err`)
  `cas-cut-body`       the tape ends inside a line's body -> its body-read
                       failure exit (`ctp_err_pop`)
  `cas-cut-hdr`        the tape ends after the header block -> the first
                       read of the data, line 10's link-low byte, fails

The `-res` rows exist because an empty program hides a wrong run. Measured in
the runtail battery under two separate knives: `run-miss` -- a failed load with
nothing resident -- held green over a machine that ran the store anyway, because
running an empty program is silent. "Refused to run" and "ran an empty store"
print the identical string. Every failure row here therefore has `10 PRINT"ZQ1"`
resident and asks whether `ZQ1` is absent.

Every row is scored by cross-side agreement, not against a hand-written want:
the references define the answer. The controls additionally require positive
text in the agreed reading -- two dead machines agree perfectly, and `<nothing>`
is a legitimate answer for one row here.

One string is normalised per side, and only one, as in `basic_probe_runtail`. An
aborted tape read answers `Device I/O error` on the references and on zerobas
(basic_probe_casbrk.py: `19 in 20` on the VG-8020 under ON ERROR). The
normalisation stays per side so the rows keep scoring shape, not wording. A tail
that is exactly that one message reads `<load-failed>` on every side, so the
rows are scored on shape -- how many messages, and did the resident program run
-- without re-opening the wording. A tail that merely contains it is not
normalised: the extra row is the subject.

One class of row is filtered out of the main rows and gets its own rows instead
of a silent normalisation. Every machine prints the BIOS tape-search progress
line -- `Found:NAME` when the search takes a file, `Skip :NAME` when it steps
over one. It is about the search, not about what the verb does after the load, so
scoring it in the main rows would diff all six for a reason none is asking
about. `SEARCH_ROWS` therefore drops those exact strings from those tails, and
the `cas2-*` rows read the search line unfiltered. All three sides print both
rows, so the filter normalises an agreement. It is kept because of
`<load-failed>`: that normalisation fires only when the tail is exactly the
side's own message, so unfiltered, every abort row's tail would be `Skip :RT`
plus the message, nothing would normalise, and all three abort rows would diff on
the quarantined wording divergence this battery holds out of scope.
`cas-load-plain:search` pins the search line per side by value, so the filter
cannot become a normalisation that blesses one machine's silence.

The OPEN rows read the verb's name handling (docs/archive/spec-basic-casopen.md):

  `cas2-openbare`    `OPEN"CAS:"` with no name takes the next file, exactly like
                     bare `LOAD"CAS:"` -- the arm that reaches the match without
                     the compare loop
  `cas2-opencase`    the compare is case-sensitive: `OPEN"CAS:rt"` does not find
                     `RT`. Read filtered, deliberately -- see its comment
  `cas-openout`      `FOR OUTPUT` with a name, read off the tape the machine
  `cas-openoutbare`  wrote (a `cassetteplayer new` recording, decoded by
                     probes/lib/cas_decode.py). The screen cannot answer this
                     one: OPEN"CAS:WX" FOR OUTPUT prints nothing whatever it
                     records

`OPEN"CAS:name" FOR INPUT` name-matches on both references: it steps over a
non-matching file and opens the named one. `cas2-open` and `cas2-open:echo` are
scored rows with a `ZQ9` control (a pin whose three values are identical is a
hand-written want).

Unlike the disk battery, the VG-8020 is a legitimate side. `RUN"A:name"` needs a
disk interface, which is why `basic_probe_runtail` refuses a vg8020 run;
`RUN"CAS:x"` needs a cassette port, which every MSX1 has, and the Philips VG-8020
answers these rows out of its own main ROM. Its agreement with the CF-3300 says
a reading is the MSX1 rule rather than a property of one machine's Disk BASIC.

The `LOAD`/`RUN`/`MERGE`/`OPEN` fixtures are $EA ASCII, forced by the reference.
`LOAD"CAS:"`/`RUN"CAS:"` on a real MSX search the tape for an ASCII file and skip
a tokenised ($D3) one -- past it, to the end of the tape, where they wait forever
(measured in docs/archive/dotgaps-msx1-characterization.md §1.2; zerobas accepts both, a
divergence filed there). A $D3 fixture would hang both references and gate
nothing. `CLOAD` is the exception and gets the `twot` tape: it searches for a
tokenised file, so $D3 is what the reference needs there.

Clean-room: typed inputs and observed outputs only, no reference-ROM
disassembly. See CONTRIBUTING.md.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "disk"))
import omsx_repl                                                 # noqa: E402
import probe_report                                              # noqa: E402
import probe_tmp                                                 # noqa: E402
from basic_probe_cas_ascii import build_ascii_cas                # noqa: E402
from cas_encode import (CAS_SYNC, BASIC_ID, build_cas_basic,      # noqa: E402
                        build_cas_basic_csave)
from bas_tokenise import make_multiline_program                  # noqa: E402
import cas_decode                                                # noqa: E402

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE",
                            "zerobas_MSX1_EU_DISK")
TEST_DSK = os.environ.get("ZEROBAS_TEST_DSK", "disk/test720.dsk")

# `failmsg` is the one string normalised per side -- see the docstring.
SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW",), failmsg="Device I/O error", diska=False),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "SCREEN 0", "NEW"), failmsg="Device I/O error",
                   diska=True),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW",), failmsg="Device I/O error", diska=True),
}

FAILED = "<load-failed>"

# The BIOS tape-search progress rows: dropped from the tails of the main rows
# (where they are not the subject) and read unfiltered by every `cas2-*` row
# (where they are). Exact strings, never a prefix match: a rule wide enough to
# catch any `Found:` is wide enough to eat a program's output. In the knife where
# the emitted row becomes `Found:Skip :` (spec-basic-cassearch.md §5) a prefix
# rule would still drop it; the exact match reds.
SEARCH_ROWS = ("Found:{n}", "Skip :{n}")

# The tape this battery writes and reads back. The program prints, so `ZQ9` in
# the tail says the file arrived, ran and nothing followed it, in one string.
CAS_NAME = "RT"
CAS_PROG = ['10 PRINT"ZQ9"']
TXTBASE = 0x8001

# --- the second and third fixtures ------------------------------------------
# A two-file tape gives the skip arm of the search something to step over; the
# one-file tape above only produces a `Found:`. File 1 is `SK` (prints ZQ8),
# file 2 is `RT` (prints ZQ9), so every `:listing` / `:echo` reading is a control
# that the search stepped over the first file and took the second.
SKIP_NAME = "SK"
SKIP_PROG = ['10 PRINT"ZQ8"']

# --- the output half, read off the tape the machine wrote -------------------
# `OPEN"CAS:name" FOR OUTPUT` writes an $EA header carrying the 6-char name and
# then the text; nothing on the screen says what went into the header. The row
# runs on a `cassetteplayer new` tape and `probes/lib/cas_decode.py` turns the
# WAV back into bytes (the write->read round-trip that module is for). Signal
# edges only, the same decoder on all three sides.
REC_NAME = "WX"
REC_TEXT = "ZQ7"
ALIVE = "ZQ6"
ASCII_ID = 0xEA          # the $EA ASCII-file id, ten times, ahead of the name

# A tape read runs ~10-30 emulated seconds while the harness keeps injecting on
# schedule, and each injection overwrites whatever is still pending, so the clock
# must be advanced past the operation before the next line is typed
# (omsx_repl.WAIT_PREFIX; docs/archive/dotgaps-msx1-characterization.md §1.4b measured it).
W_LOAD = "@WAIT25"       # find + read the first file on the tape
W_SEEK = "@WAIT12"       # let the search run before breaking it
W_AFTER = "@WAIT8"       # let the abort report land
W_LOAD2 = "@WAIT45"      # skip the first file, then find + read the second
W_HDR = "@WAIT10"        # FOR OUTPUT writes the $EA header block's long leader
W_FLUSH = "@WAIT14"      # CLOSE flushes the 256-byte data block behind it

# Each row is (label, lines, subject_index, extra); `extra` is None or a tuple
# of (index, name, drop_search) triples naming further lines of the same case
# that are read as readings of their own. Subject indices are explicit: several
# rows type a verb twice, and any "the line with the verb in it" rule picks the
# wrong one.
RUNCAS = f'RUN"CAS:{CAS_NAME}"'
LOADRCAS = f'LOAD"CAS:{CAS_NAME}",R'
MISSCAS = 'RUN"CAS:NOSUCH"'
MISSLOADR = 'LOAD"CAS:NOSUCH",R'

CASES = [
    ("cas-run-hit",       [RUNCAS, W_LOAD],                            0, None),
    ("cas-run-hit-res",   ['10 PRINT"ZQ1"', RUNCAS, W_LOAD],           1, None),
    ("cas-loadr-hit",     [LOADRCAS, W_LOAD],                          0, None),
    # --- the failure half: a tape read the operator aborts ----------------
    # Ctrl-STOP is the only tape failure a reference reports and returns from. A
    # named file that is not on the tape is not an error there: the machine
    # searches past the end and waits on silence forever. So Ctrl-STOP is the only
    # shape in which "did the resident program run afterwards?" can be asked of a
    # reference.
    ("cas-run-brk",       [MISSCAS, W_SEEK, "@BREAK", W_AFTER],        0, None),
    ("cas-run-brk-res",   ['10 PRINT"ZQ1"', MISSCAS, W_SEEK, "@BREAK",
                           W_AFTER],                                   1, None),
    ("cas-loadr-brk-res", ['10 PRINT"ZQ1"', MISSLOADR, W_SEEK, "@BREAK",
                           W_AFTER],                                   1, None),
    # The two controls. `bare-run` is the REPL's own RUN command path
    # (basic/program.asm dl_run), which reaches run_prog at the depth its `ret`
    # returns to the prompt from -- the shape the tape paths must have. It must
    # not move. `cas-load-plain` is LOAD"CAS:" without `,R`: it must load the tape
    # (the LIST half) and must not run it (the empty tail half).
    ("bare-run",          ['10 PRINT"ZQ1"', "RUN"],                    1, None),
    # `:listing` is the control's positive half (the tape arrived); `:search` is
    # the same LOAD line read unfiltered, and is the pinned row (see PINNED).
    ("cas-load-plain",    ['10 PRINT"ZQ1"', f'LOAD"CAS:{CAS_NAME}"',
                           W_LOAD, "LIST"],                            1,
     ((3, "listing", True), (1, "search", False))),
]

# --- the two-file-tape rows, every subject read unfiltered -------------------
# These rows read the search itself. Three questions decide what a fix may print:
#
#   1. Does a `Skip :` row appear, once per stepped-over file, carrying the
#      skipped file's name -- or is the progress line `Found:`-only?
#   2. Does `CLOAD` (the tokenised search) print the same rows as the ASCII
#      `LOAD"CAS:"` search?
#   3. Do the other two callers of `cas_open_match` print it too? `MERGE"CAS:"`
#      (basic/files.asm merge_cas) and `OPEN"CAS:" FOR INPUT` (oo_dev_cas) share
#      the same search engine, so a print sited inside it prints for them as
#      well. If a reference is silent there, siting it in the shared engine
#      would close one divergence by opening two; only a measurement can say.
#
# Every subject is the search line read unfiltered (`UNFILTERED_SUBJECTS`); the
# `:listing` / `:echo` halves are controls of the skip, not merely of the mount:
# the tape's first file prints ZQ8 and the second ZQ9, so a machine that took the
# wrong file reads ZQ8.
CASES_T2 = [
    ("cas2-load",  [f'LOAD"CAS:{CAS_NAME}"', W_LOAD2, "LIST"],         0,
     ((2, "listing", True),)),
    ("cas2-merge", ['20 PRINT"ZQ1"', f'MERGE"CAS:{CAS_NAME}"', W_LOAD2,
                    "LIST"],                                           1,
     ((3, "listing", True),)),
    ("cas2-open",  ["MAXFILES=1", f'OPEN"CAS:{CAS_NAME}" FOR INPUT AS #1',
                    W_LOAD2, "INPUT#1,A$", "CLOSE", "PRINT A$"],       1,
     ((5, "echo", True),)),
    # --- the two INPUT readings on OPEN's name handling ---------------------
    # `cas2-open` above asks whether OPEN name-matches at all. These two ask what
    # a fix has to know, and neither answer is derivable from that row:
    #
    #   `cas2-openbare`  Does bare `OPEN"CAS:"` take the next file, the way bare
    #                    `LOAD"CAS:"` does (`cas2-bare`)? That is the arm which
    #                    reaches the match without the compare loop, so a fix
    #                    that turns matching on for OPEN must leave it alone --
    #                    and this is the only row that can say whether it did.
    #                    Its `:echo` control wants ZQ8, the first file: on this
    #                    tape taking the wrong file means taking the second.
    #   `cas2-opencase`  Is the compare case-sensitive, as it is for LOAD/CLOAD
    #                    (`CAS_WANT` is byte-exact, CF-3300-confirmed,
    #                    docs/spec-cas-tier3-cload.md A.5)? The tape holds `RT`
    #                    and this row asks for `rt`.
    #
    # `cas2-opencase` is read filtered, which is why it can be scored at all. A
    # case-sensitive machine steps over both files, runs off the end of the tape,
    # waits on silence, and is broken out of with Ctrl-STOP -- so its tail is
    # `Skip :SK / Skip :RT` plus the side's own aborted-load message. Read
    # unfiltered that tail is not exactly the message, `<load-failed>` would not
    # fire, and the row would diff on the quarantined wording divergence instead
    # of on the question it asks. Filtered it is a clean two-valued
    # discriminator: `<load-failed>` = the name was compared and missed,
    # `<nothing>` = something was opened. Its `:alive` half is the positive
    # control -- a row whose answer is an error message is otherwise satisfied by
    # a machine that has stopped answering at all.
    ("cas2-openbare", ["MAXFILES=1", 'OPEN"CAS:" FOR INPUT AS #1', W_LOAD,
                       "INPUT#1,A$", "CLOSE", "PRINT A$"],            1,
     ((5, "echo", True),)),
    ("cas2-opencase", ["MAXFILES=1",
                       f'OPEN"CAS:{CAS_NAME.lower()}" FOR INPUT AS #1',
                       W_LOAD2, "@BREAK", W_AFTER, f'PRINT"{ALIVE}"'], 1,
     ((5, "alive", True),)),
    # The bare form -- `LOAD"CAS:"` with no name -- takes the first file on the
    # tape without comparing anything. It is a separate arm of the match (a
    # `CAS_WANT_ON = 0` shortcut straight to `com_match`, never through the
    # compare loop), so a fix sited at `com_match` serves it and no row above
    # reads it. Its reading is therefore measured, not assumed to follow.
    ("cas2-bare",  ['LOAD"CAS:"', W_LOAD, "LIST"],                     0,
     ((2, "listing", True),)),
    # The same search, run from a program. Both references print no search row for
    # any of the five verbs (evidence/cassayprog_probe.out@a5bdd1314) -- the subject is
    # RUN's tail, read unfiltered, so a `Skip :`/`Found:` row is the divergence
    # and `<nothing>` / the verb's own output is agreement.
    ("cas2p-load",  [f'10 LOAD"CAS:{CAS_NAME}"', "RUN", W_LOAD2, "LIST"],  1,
     ((3, "listing", True),)),
    ("cas2p-merge", [f'10 MERGE"CAS:{CAS_NAME}"', "RUN", W_LOAD2, "LIST"], 1,
     ((3, "listing", True),)),
    ("cas2p-run",   [f'10 RUN"CAS:{CAS_NAME}"', "RUN", W_LOAD2],           1,
     None),
    ("cas2p-open",  ["MAXFILES=1", f'10 OPEN"CAS:{CAS_NAME}" FOR INPUT AS #1',
                     '20 CLOSE:PRINT CHR$(91)+"OK]"', "RUN", W_LOAD2],     3,
     None),
]

CASES_T2T = [
    ("cas2-cload", [f'CLOAD"{CAS_NAME}"', W_LOAD2, "LIST"],            0,
     ((2, "listing", True),)),
    # A second `CLOAD` after a first takes the next file. The first read stops at
    # the end-link, so the second TAPION starts on the seven $00 CSAVE wrote after
    # it -- the same relock the skip above needs, reached by a different verb
    # sequence (no name, no skip). A failed relock keeps the first program, which
    # LIST exposes as ZQ8.
    ("cas2-cload2", ["CLOAD", W_LOAD, "CLOAD", W_LOAD, "LIST"],         0,
     ((4, "listing", True),)),
    # CLOAD run from a program. The load replaces the program, and the VG-8020
    # then stops at `Ok`; a machine that carries on at the stale cursor reads
    # `Syntax error in 3346` out of whatever sat under it
    # (evidence/cload_ta_probe7.out@a5bdd1314). The subject is RUN's tail with the search
    # rows filtered as everywhere else, so it reads `<nothing>` on a machine that
    # stopped; the listing is the control that the load happened.
    ("cas2p-cload", [f'10 CLOAD"{CAS_NAME}"', "RUN", W_LOAD2, "LIST"],     1,
     ((3, "listing", True),)),
    ("cas2-cloadprog", ["7 POKE&HE000,201", f'10 CLOAD"{CAS_NAME}"',
                        "20 POKE&HE000,202", "RUN", W_LOAD2, "LIST"],   3,
     ((5, "listing", True),)),
]

# --- a tokenised tape that ends inside the program ----------------------------
# A tape that stops inside the program reaches CLOAD's two mid-program
# read-failure exits (`basic/cload.asm` `ctp_link_err`, `ctp_err_pop`): the
# device half blocks on silence once a block's data runs out, so the read waits
# until Ctrl-STOP, and the TAPIN that was waiting returns CF:
#
#   `cas-cut-link`  the tape ends after line 20's link-low byte: the link-high
#                   read blocks -> `ctp_link_err`
#   `cas-cut-body`  the tape ends three bytes into line 10's body -> the next
#                   body read blocks -> `ctp_err_pop`
#   `cas-cut-hdr`   the tape ends after the header block (eight $00 behind
#                   it, no leader): the data's TAPION locks onto them and the
#                   first link-low read blocks -> `ctp_line`'s first exit
#
# The last byte before the silence is read on zerobas, so keeping both link
# bytes of line 20 reaches `ctp_err_pop` instead of `ctp_link_err`. All three
# sides answer the same whichever exit is reached, so only a knife on the
# zerobas exit a row names says which exit it reaches; both rows are
# knife-checked that way.
#
# Every side is expected to report its aborted-load message (`<load-failed>`)
# and return to a working prompt (`:alive`).
CUT_PROG = [(10, 'PRINT"ZQ9"'), (20, 'PRINT"ZQ7"')]
CASES_CUTL = [
    ("cas-cut-link", ['10 PRINT"ZQ1"', f'CLOAD"{CAS_NAME}"', W_LOAD, "@BREAK",
                      W_AFTER, f'PRINT"{ALIVE}"'],                     1,
     ((5, "alive", True),)),
]
CASES_CUTB = [
    ("cas-cut-body", ['10 PRINT"ZQ1"', f'CLOAD"{CAS_NAME}"', W_LOAD, "@BREAK",
                      W_AFTER, f'PRINT"{ALIVE}"'],                     1,
     ((5, "alive", True),)),
]
CASES_CUTH = [
    ("cas-cut-hdr", ['10 PRINT"ZQ1"', f'CLOAD"{CAS_NAME}"', W_LOAD, "@BREAK",
                     W_AFTER, f'PRINT"{ALIVE}"'],                      1,
     ((5, "alive", True),)),
]

# --- what `FOR OUTPUT` does with a name -------------------------------------
# The screen cannot answer this: `OPEN"CAS:WX" FOR OUTPUT` prints nothing on any
# of the three sides whether it records the name, records six spaces, or records
# garbage; the only witness is the tape. So these rows run on a recording tape
# (`cassetteplayer new`) and the reading is taken off it: the six bytes after the
# ten-byte $EA run are the header name.
#
# Each row needs its own boot and its own recording (`cassetteplayer new`
# truncates the file at every boot), so each gets its own `run_cases` call -- the
# shape `basic_probe_lnblank`'s `tape-save` rows use.
#
#   `cas-openout`      a named output file: is the name in the header?
#   `cas-openoutbare`  the bare form: what name does an unnamed output file get?
#
# Four readings each: the OPEN line (must print nothing -- no error), `:alive`
# (the machine reached the next prompt and printed), `:tape` (the decoded 6-byte
# header name) and `:data` (the decoded text, up to the Ctrl-Z terminator). The
# last two say the tape was written, not merely that nothing errored.
_REC_TAIL = [W_HDR, f'PRINT#1,"{REC_TEXT}"', "CLOSE", W_FLUSH,
             f'PRINT"{ALIVE}"']

CASES_REC = [
    ("cas-openout",     ["MAXFILES=1", f'OPEN"CAS:{REC_NAME}" FOR OUTPUT AS #1']
                        + _REC_TAIL,                                   1,
     ((6, "alive", True),)),
    ("cas-openoutbare", ["MAXFILES=1", 'OPEN"CAS:" FOR OUTPUT AS #1']
                        + _REC_TAIL,                                   1,
     ((6, "alive", True),)),
]

# The two readings each recording row takes off the host file rather than off the
# screen, in the order `run_rec_group` produces them.
REC_READINGS = ("tape", "data")

# Labels whose subject line is read with the `SEARCH_ROWS` filter off -- for
# these rows the progress line is the subject, so filtering it would leave them
# measuring nothing at all. `cas2-opencase` is deliberately not here -- see its
# comment above.
UNFILTERED_SUBJECTS = {"cas2-load", "cas2-merge", "cas2-open", "cas2-cload",
                       "cas2-bare", "cas2-openbare",
                       # the in-program forms: the absence of the search row
                       # is their subject
                       "cas2p-load", "cas2p-merge", "cas2p-run", "cas2p-open",
                       "cas2p-cload"}

ALL_CASES = CASES + CASES_T2 + CASES_T2T + CASES_CUTL + CASES_CUTB + CASES_CUTH + CASES_REC

# The pinned rows are not agreement rows: each side's exact reading is written
# down, so the day any of them moves the pin rots and this gate fails. This keeps
# `SEARCH_ROWS` from being a normalisation that quietly blesses one machine's
# silence.
PINNED = {
    # Re-measured to what zerobas prints now, never loosened: still a per-side
    # exact match, and the only row in the battery that asserts the search line by
    # value rather than by cross-side agreement.
    "cas-load-plain:search": {
        "vg8020": f"Found:{CAS_NAME}",
        "cf3300": f"Found:{CAS_NAME}",
        "zb":     f"Found:{CAS_NAME}",
    },
    # `cas2-open` and `cas2-open:echo` are not pinned: `basic/files.asm`
    # `oo_dev_cas` captures the name into CAS_WANT (docs/archive/spec-basic-casopen.md), so
    # all three sides read the same thing (both references read `Skip :SK /
    # Found:RT` and `10 PRINT"ZQ9"`), and a pin whose three values are identical
    # is a hand-written want, which this battery does not score by. Both rows are
    # scored, like their siblings `cas2-load` / `cas2-merge` / `cas2-cload`.
    # `cas2-open:echo` is a control asserting `ZQ9`, the second file's text: a
    # machine that takes the wrong file reads ZQ8 and fails it, a dead one reads
    # `<nothing>` and fails it. That covers the degenerate case a bare agreement
    # row is open to.
}

# Rows whose agreed reading must also carry positive text: proof that a program
# actually ran (or, for `cas-load-plain`, that the tape arrived). Without these
# the battery is satisfied by machines that do nothing at all -- one row expects
# `<nothing>` and three expect an error message, and a dead subject produces both
# for free.
CONTROLS = {
    "cas-run-hit":            ("ZQ9",),
    "bare-run":               ("ZQ1",),
    "cas-load-plain:listing": ("ZQ9",),
    # The two-file tape's controls, each a control of the skip: the first file
    # prints ZQ8, so `ZQ9` in the reading says the search stepped over one file
    # and took the next. A broken search reads ZQ8, a dead machine nothing.
    "cas2-load:listing":      ("ZQ9",),
    "cas2-merge:listing":     ("ZQ9", "ZQ1"),
    "cas2-cload:listing":     ("ZQ9",),
    # The second of two CLOADs took the second file. A relock that fails keeps the
    # first program (ZQ8); a dead machine reads nothing.
    "cas2-cload2:listing":    ("ZQ9",),
    # The program CLOAD was run from is gone -- the tape's RT is what LIST shows.
    # A machine that never loaded lists line 7.
    "cas2-cloadprog:listing": ("ZQ9",),
    # Each in-program verb still did its job -- a silent machine that loaded
    # nothing would agree on the missing search row for free.
    "cas2p-load:listing":     ("ZQ9",),
    "cas2p-merge:listing":    ("ZQ9",),
    "cas2p-run":              ("ZQ9",),
    "cas2p-open":             ("[OK]",),
    "cas2p-cload:listing":    ("ZQ9",),
    # The fourth verb's control. ZQ9 is the second file -- the whole claim of
    # `cas2-open` is that the search stepped over the first.
    "cas2-open:echo":         ("ZQ9",),
    # The bare form takes the first file, so ZQ8 -- not ZQ9 -- is the proof.
    "cas2-bare:listing":      ("ZQ8",),
    # --- OPEN name handling ------------------------------------------------
    # The bare OPEN takes the first file too, so ZQ8 is its proof and ZQ9 would be
    # the failure. `cas2-opencase` answers with an error message, which a machine
    # that has stopped answering produces for free, so its liveness half is what
    # says the Ctrl-STOP returned to a working prompt.
    "cas2-openbare:echo":     ("ZQ8",),
    "cas2-opencase:alive":    (ALIVE,),
    # The recording rows. `:tape` and `:data` come off the decoded tape, so they
    # say something was actually written -- the screen halves of these two rows
    # are `<nothing>` and an OPEN that silently did nothing would produce them.
    "cas-openout:alive":      (ALIVE,),
    "cas-openout:tape":       (REC_NAME,),
    "cas-openout:data":       (REC_TEXT,),
    "cas-openoutbare:alive":  (ALIVE,),
    # No control on `cas-openoutbare:tape`, deliberately: its expected value
    # carries no text (an unnamed output file's header name is six spaces), and
    # "the reading contains six spaces" is satisfied by every blank and every
    # failure. Its positive evidence is `:data` from the same decode of the same
    # recording -- if the WAV decoded to `ZQ7` then the six bytes ahead of it are
    # a real header field and not an absence.
    "cas-openoutbare:data":   (REC_TEXT,),
}

ROWS = 24
COLS = 40


def tail_after(raw, cmdline, failmsg, drop_search=True):
    """Everything `cmdline` printed: the rows between its echo and the next prompt
    or echo. Not `omsx_repl.screen_tail`, for the reason `basic_probe_runtail`
    states: that window ends at a row equal to a prompt, which is only correct
    when the subject is the last line typed -- and here it never is (every row
    ends in a `@WAIT`, and two carry a `LIST`).

    Two distinct empty sentinels: `<NO ECHO>` says the apparatus lost its anchor
    and nothing was measured, `<nothing>` says the machine printed nothing --
    which for one row here is the answer.
    """
    if raw is None:
        return "<NO CAPTURE>"
    # Row 23 is the screen-0 function-key display, which both references show and
    # zerobas does not.
    rows = [raw[r * COLS:(r + 1) * COLS].strip() for r in range(ROWS)][:-1]
    key = cmdline.strip()
    idx = None
    for i, r in enumerate(rows):
        if r == key or r.endswith(key):
            idx = i                              # keep the last occurrence
    if idx is None:
        return "<NO ECHO>"
    # Both fixture names, not just the matched one: on the one-file tape the
    # abort rows step over `RT` itself (`RUN"CAS:NOSUCH"` matches nothing), and
    # on the two-file tape the skipped file is `SK`.
    search = [s.format(n=n) for s in SEARCH_ROWS
              for n in (CAS_NAME, SKIP_NAME)]
    out = []
    for r in rows[idx + 1:]:
        if any(r == p or r.startswith(p) for p in omsx_repl.PROMPTS):
            break                                # next prompt, echo or not
        if drop_search and r in search:
            continue        # search-progress row (see SEARCH_ROWS)
        if r:
            out.append(r)
    if not out:
        return "<nothing>"
    # The one normalisation, and only when the message is the whole tail.
    return " / ".join(FAILED if r == failmsg else r for r in out)


_TAPE: dict[str, str] = {}


def _tok_file_nopad(name: str, program: bytes) -> bytes:
    """A tokenised .cas file whose data block ends exactly at the program's
    $0000 end-link, with no trailing in-block padding. No CSAVE writes this (all
    three machines write seven $00 after the end-link); it is for the cut tapes,
    which are cut on purpose. `cas_encode.build_cas_basic` appends 16 $00 pad
    bytes for single-file framing, and on a multi-file tape those unread pad bytes
    leave a skipped file mid-block so the next TAPION cannot relock
    (basic/casmatch-body.inc `csd_tok`). The same fixture shape
    `basic_probe_cas_match.tok_file_nopad` builds."""
    return (CAS_SYNC + bytes([BASIC_ID] * 10)
            + name[:6].ljust(6).encode("ascii") + CAS_SYNC + program)


def tape_path(kind: str = "one") -> str:
    """Build (and cache) a cassette fixture.

      `one`  -- the one $EA ASCII file every row of `CASES` mounts.
      `two`  -- $EA `SK` then $EA `RT`: the ASCII search has to skip one file.
      `twot` -- the tokenised ($D3) twin of `two`, for `CLOAD`.

    The tapes are separate fixtures on purpose: putting `SK` in front of `RT` on
    the shared tape would move all nine readings of `CASES` -- every subject row
    would grow a `Skip :SK` -- for a question none of them is asking.
    `run_cases`' `prologue` applies to a whole batch, so each fixture gets its own
    call.
    """
    if kind not in _TAPE:
        d = tempfile.mkdtemp(prefix=f"zb_castail_{kind}_")
        p = os.path.join(d, f"castail_{kind}.cas")
        if kind == "one":
            blob = build_ascii_cas(CAS_NAME, CAS_PROG)
        elif kind == "two":
            blob = (build_ascii_cas(SKIP_NAME, SKIP_PROG)
                    + build_ascii_cas(CAS_NAME, CAS_PROG))
        elif kind == "twot":
            # Both files are built exactly as CSAVE writes them: the end-link then
            # seven $00, on every machine measured
            # (evidence/csavetail_probe.out@a5bdd1314). A skip that leaves those seven
            # bytes unread leaves TAPION locked inside them (`load error`), so
            # the `cas2-cload` and `cas2-cload2` rows are about a real tape.
            blob = (build_cas_basic_csave(SKIP_NAME, make_multiline_program(
                        [(10, 'PRINT"ZQ8"')], TXTBASE))
                    + build_cas_basic_csave(CAS_NAME, make_multiline_program(
                        [(10, 'PRINT"ZQ9"')], TXTBASE)))
        elif kind in ("cutl", "cutb"):
            # The program image, cut. Line 10's length is its own link word minus
            # the text base.
            prog = make_multiline_program(CUT_PROG, TXTBASE)
            len1 = (prog[0] | prog[1] << 8) - TXTBASE
            keep = len1 + 1 if kind == "cutl" else 4 + 3
            blob = _tok_file_nopad(CAS_NAME, prog[:keep])
        elif kind == "cuth":
            # The header block, then eight $00 with no sync: the header's last name byte is framed by what
            # follows it (a tape that stops right after the name fails inside the header read, the search's
            # exit). The data's TAPION locks onto those bytes, so the first link read is the one that blocks.
            blob = (CAS_SYNC + bytes([BASIC_ID] * 10) + CAS_NAME[:6].ljust(6).encode("ascii")
                    + bytes(8))
        else:
            raise ValueError(kind)
        with open(p, "wb") as f:
            f.write(blob)
        _TAPE[kind] = p
    return _TAPE[kind]


def tape_readback(wav):
    """(header name, text) actually written, decoded from the recording.

    Two distinct apparatus sentinels, both starting `<NO ` / `<BAD ` so the
    scorer's own rule ("an apparatus sentinel is never agreement") catches them:
    two sides that both fail to record must not read as a reading they share.
    """
    if not os.path.exists(wav) or os.path.getsize(wav) < 1024:
        return "<NO TAPE>", "<NO TAPE>"
    try:
        data, _info = cas_decode.decode_file(wav)
    except Exception as exc:                                # pragma: no cover
        return f"<BAD WAV {exc}>", "<BAD WAV>"
    blob = bytes(data)
    run = bytes([ASCII_ID] * 10)
    i = blob.find(run)
    if i < 0:
        return "<NO $EA HEADER>", "<NO $EA HEADER>"
    j = i + len(run)
    name = blob[j:j + 6].decode("latin-1")
    body = blob[j + 6:]
    k = body.find(b"\x1a")                    # Ctrl-Z ends the ASCII text
    text = (body[:k] if k >= 0 else body).decode("latin-1")
    return name, " / ".join(t for t in text.split("\r\n") if t) or "<nothing>"


# (fixture kind, the rows that mount it) -- one `run_cases` call each.
GROUPS = (("one", CASES), ("two", CASES_T2), ("twot", CASES_T2T),
          ("cutl", CASES_CUTL), ("cutb", CASES_CUTB), ("cuth", CASES_CUTH))


def run_side(side, only):
    out = {}
    for kind, group in GROUPS:
        run_group(side, only, kind, group, out)
    for row in CASES_REC:
        run_rec_group(side, only, row, out)
    return out


def run_rec_group(side, only, row, out):
    """One recording row: its own boot, its own `cassetteplayer new` tape.

    One row per call is required: `cassetteplayer new` is a prologue, a prologue
    applies to the whole `run_cases` batch, and it truncates the file at every
    boot. Two recording rows sharing one call would leave one recording on disk
    and both rows would read it.
    """
    label, lines, subj, extra = row
    if only and not any(label.startswith(o) for o in only):
        return out
    cfg = SIDES[side]
    kw = {}
    if cfg["diska"]:
        if not os.path.exists(TEST_DSK):
            for name in [label] + [f"{label}:{n}" for _, n, _ in (extra or ())] \
                    + [f"{label}:{n}" for n in REC_READINGS]:
                out[name] = "<NO DISK FIXTURE>"
            return out
        dsk = probe_tmp.tmp(f"zb_castail_{side}_{label}.dsk")
        shutil.copy(TEST_DSK, dsk)
        kw["diska"] = dsk
    wav = os.path.join(tempfile.mkdtemp(prefix=f"zb_castail_rec_{side}_"),
                       f"{label}.wav")
    caps = omsx_repl.run_cases(
        cfg["machine"], [("direct", list(cfg["reset"]) + list(lines))],
        batch=False, reset=(),
                # Boot-per-case is load-bearing, measured:
                # `evidence/batchcheck.py@3934b4f4d` ran it both ways and the two modes
                # disagree on pass/fail (rc 2 batched vs 0 boot-per-case) -- the
                # cassette tail state does not survive being shared.
                 boot=cfg["boot"], step=cfg["step"],
        prologue=(f"cassetteplayer new {{{wav}}}",), **kw)
    raw = caps[0]
    out[label] = tail_after(raw, lines[subj], cfg["failmsg"])
    for i, name, drop in (extra or ()):
        out[f"{label}:{name}"] = tail_after(raw, lines[i], cfg["failmsg"],
                                            drop_search=drop)
    tape, text = tape_readback(wav)
    out[f"{label}:tape"] = tape
    out[f"{label}:data"] = text
    return out


def run_group(side, only, kind, group, out):
    cfg = SIDES[side]
    rows = [c for c in group if not only or any(c[0].startswith(o)
                                                for o in only)]
    if not rows:
        return out
    kw = {}
    if cfg["diska"]:
        # A /tmp copy, never the committed image: a probe that hands openMSX the
        # repo's own .dsk is one bug away from mutating a committed artifact. The
        # CF-3300 and zerobas's machine both boot into Disk BASIC with a drive
        # attached; the tape verbs under test are main-ROM verbs either way.
        if not os.path.exists(TEST_DSK):
            for label, *_ in rows:
                out[label] = "<NO DISK FIXTURE>"
            return out
        dsk = probe_tmp.tmp(f"zb_castail_{side}_{kind}.dsk")
        shutil.copy(TEST_DSK, dsk)
        kw["diska"] = dsk
    cases = [("direct", list(cfg["reset"]) + list(lines))
             for _, lines, _, _ in rows]
    caps = omsx_repl.run_cases(
        cfg["machine"], cases, batch=False, reset=(), boot=cfg["boot"], step=cfg["step"],
        prologue=(f"cassetteplayer insert {{{tape_path(kind)}}}",), **kw)
    for (label, lines, subj, extra), raw in zip(rows, caps):
        out[label] = tail_after(raw, lines[subj], cfg["failmsg"],
                                drop_search=label not in UNFILTERED_SUBJECTS)
        for i, name, drop in (extra or ()):
            out[f"{label}:{name}"] = tail_after(raw, lines[i], cfg["failmsg"],
                                                drop_search=drop)
    return out


def labels_of(row):
    label, _, _, extra = row
    names = [n for _, n, _ in (extra or ())]
    if any(row is r for r in CASES_REC):
        names += list(REC_READINGS)     # the two host-file readings
    return [label] + [f"{label}:{n}" for n in names]


# The label pad for every report row this probe prints, on every exit path.
# docs/archive/spec-probe-rowshape.md: one grammar, so a knife runner's baseline taken on
# one path can be read against another.
LABEL_W = 22


# --- control_faults: only a reference can say the apparatus is broken --------
# A control that fails on `zb` is a finding and is scored like any other row
# (`basic_probe_namspc.py main` uses the same rule); a control that fails on a
# reference means the fixture, the ROMs or the cassette are wrong and nothing
# below it can be believed. Scanning every side would leave the battery unable to
# measure a knife: a knife is supposed to break things (cutting `cas-run-hit`
# from `ZQ9` to `<load-failed>`), and reading any control failure as a broken
# instrument would print "NOT MEASURED" and exit 2. The controls exist because a
# machine that runs no program at all produces `<nothing>` and an error message
# for free -- an argument about the reference side, which defines the answer.
#
# A zb control failure is scored, so it counts in the agree/diverge tally and the
# run exits non-zero through the ordinary path. Exit 2 keeps its meaning: the
# instrument was broken, not a regression.
def control_faults(results, sides, controls):
    """(lab, side, got, missing) for reference sides only. `zb` is never a fault."""
    out = []
    for lab, want in controls.items():
        for s in sides:
            if s == "zb":
                continue                          # a zerobas miss is a result
            got = results[s].get(lab)
            if got is None:
                continue                          # excluded by --only
            miss = [w for w in want if w not in got]
            if miss:
                out.append((lab, s, got, miss))
    return out


def _selftest() -> int:
    """Plant control readings and check which side decides. No machine booted."""
    ctl = {"cas-run-hit": ["ZQ9"]}
    cases = [
        ("zb misses, reference fine -> a FINDING, scored below",
         {"cf3300": {"cas-run-hit": "ZQ9"}, "zb": {"cas-run-hit": "<load-failed>"}}, 0),
        ("reference misses -> the INSTRUMENT, exit 2",
         {"cf3300": {"cas-run-hit": "<load-failed>"}, "zb": {"cas-run-hit": "ZQ9"}}, 1),
        ("both miss -> still the instrument, only the reference listed",
         {"cf3300": {"cas-run-hit": "<x>"}, "zb": {"cas-run-hit": "<y>"}}, 1),
        ("both fine -> no fault",
         {"cf3300": {"cas-run-hit": "ZQ9"}, "zb": {"cas-run-hit": "ZQ9"}}, 0),
    ]
    rc = 0
    for name, results, want in cases:
        got = len(control_faults(results, ["cf3300", "zb"], ctl))
        good = got == want
        rc |= (not good)
        print(f"  {'ok ' if good else 'RED'} {name:56} faults={got} want={want}")
    print("castail selftest:", "PASS" if not rc else "FAIL")
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description="D-CASTAIL")
    ap.add_argument("--selftest", action="store_true",
                    help="check WHICH SIDE decides a control failure, on planted "
                         "readings -- no machine booted")
    ap.add_argument("--sides", default="cf3300,zb")
    ap.add_argument("--only", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 unless every row agrees across sides")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()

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

    present = [lab for row in ALL_CASES for lab in labels_of(row)
               if any(lab in results[s] for s in sides)]
    scored = [lab for lab in present if lab not in PINNED]
    pins = [lab for lab in present if lab in PINNED]

    print("D-CASTAIL — what a machine prints after RUN\"CAS:x\" / "
          f"LOAD\"CAS:x\",R   sides: {', '.join(sides)}")
    print("=" * 78)

    # --- the positive controls, first and gating ---------------------------
    bad = control_faults(results, sides, CONTROLS)
    if bad:
        for lab, s, got, miss in bad:
            print(probe_report.row("FAIL", lab, LABEL_W, {s: got},
                                   "   [POSITIVE CONTROL]"))
            print(f"        wanted {miss} in the reading")
        print("\n*** A POSITIVE CONTROL FAILED ON A REFERENCE, so nothing below "
              "it was measured.\n"
              "    ONE row here expects `<nothing>` and THREE expect an error "
              "message, and a\n"
              "    machine that runs no program at all produces both for free "
              "-- `make\n"
              "    fat-error-acceptance` once scored 8/8 on an all-$00 "
              "build/disk.rom. These\n"
              "    controls are the positive text that says a program REACHED "
              "the screen.\n"
              "    Check build/*.rom, `make machines` and the cassette "
              "fixture, THEN\n"
              "    re-read the rows. Exit 2 (not 1) = the instrument was "
              "broken, NOT a\n"
              "    regression.")
        for lab in present:
            vals = {s: results[s][lab] for s in sides if lab in results[s]}
            print(probe_report.row("....", lab, LABEL_W, vals, "   (not scored)"))
        print(probe_report.footer(len(bad) + len(present), 0,
                                  "NOT MEASURED (a positive control failed)"))
        return 2

    if len(sides) < 2:
        n = 0
        for lab in present:
            for s in sides:
                if lab in results[s]:
                    print(probe_report.row("--", lab, LABEL_W,
                                           {s: results[s][lab]}))
                    n += 1
        print(probe_report.footer(n, 0, "CHARACTERIZATION (one side)"))
        print("=" * 78)
        print(f"{len(scored)} row(s) measured on {sides[0]} — "
              "CHARACTERIZATION, no agreement verdict is possible from one side")
        if a.gate:
            sys.stderr.write("castail: --gate needs at least two sides\n")
            return 2
        return 0

    agree = dis = 0
    for lab in scored:
        vals = {s: results[s][lab] for s in sides if lab in results[s]}
        ok = len(set(vals.values())) == 1 and len(vals) > 1
        if any(v.startswith("<NO ") or v.startswith("<BAD ")
               for v in vals.values()):
            ok = False                # an apparatus sentinel is never agreement
        agree += ok
        dis += not ok
        note = "   [CONTROL]" if lab in CONTROLS else ""
        print(probe_report.row("ok" if ok else "DIFF", lab, LABEL_W, vals, note))
    # --- the pinned rows: each side against its own written-down reading, never
    # against another side. A pin that still reads what it was pinned at is not
    # agreement -- it is a divergence that has not moved.
    rotted = []
    for lab in pins:
        want = PINNED[lab]
        vals = {s: results[s][lab] for s in sides if lab in results[s]}
        bad = {s: v for s, v in vals.items() if want.get(s) != v}
        rotted += [(lab, s, want.get(s), v) for s, v in bad.items()]
        print(probe_report.row("PIN" if not bad else "ROT", lab, LABEL_W, vals,
                               "   [PINNED DIVERGENCE]"))
    for lab, s, want, got in rotted:
        print(f"      ROTTED [{s}] pinned {want!r}, read {got!r}")

    print(probe_report.footer(len(scored) + len(pins), len(scored),
                              f"{agree} agree, {dis} diverge, "
                              f"{len(pins)} pinned"))
    print("=" * 78)
    print(f"{agree}/{agree + dis} scored readings agree "
          f"({len(ALL_CASES)} cases, {len(CONTROLS)} positive controls, "
          f"{len(pins)} pinned divergence row(s))")
    print(f"SIDES: {','.join(SIDES)} — every MSX1 has a CASSETTE PORT, so "
          "unlike the disk battery the VG-8020 is a legitimate reference here")
    print(f"NORMALISED: a tail that is EXACTLY the side's own aborted-load "
          f"message reads {FAILED!r} "
          f"({', '.join(f'{s}={SIDES[s]['failmsg']!r}' for s in SIDES)}) — "
          "the quarantined wording divergence, not re-opened here")
    print(f"PINNED: the tape-search progress rows "
          f"({', '.join(repr(s.format(n=CAS_NAME)) for s in SEARCH_ROWS)}, and "
          f"the same pair for {SKIP_NAME!r}) are dropped from the D-CASTAIL "
          "tails, where they are not the subject, and read UNFILTERED by every "
          "cas2-* row, where they are. All three sides print them since "
          "D-CASSEARCH, so the filter now normalises an AGREEMENT rather than "
          "blessing one machine's silence")
    if a.gate and (dis or rotted):
        if dis:
            sys.stderr.write(f"castail: {dis} reading(s) diverge\n")
        if rotted:
            sys.stderr.write(
                f"castail: {len(rotted)} pinned reading(s) ROTTED -- a "
                "divergence this battery deliberately does not score has "
                "MOVED, so the filter above is no longer describing the "
                "machines. Re-measure and re-pin.\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
