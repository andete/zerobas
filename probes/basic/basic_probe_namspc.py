#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""A space inside a variable reference's name, or before its type suffix.

`NEXT A B` completing a `FOR AB` loop on the references means a space inside a
variable name is insignificant. The rule lives in `var_name_key` /
`var_str_type` (basic/vars.asm), which have 11 + 16 call sites, so it reaches
every variable reference in every expression, not only the nine lvalue targets
of basic_probe_tgtspc.py. Four questions size it:

  1. Where may the space fall? Before the second letter (`A B`), before a digit
     (`A 1`), before each of the four type suffixes (`A %` `A !` `A #` `A $`),
     more than once, and between two names run together (`AB CD`).
  2. Is it an lvalue rule or a universal one? `PRINT A B`, `A B=1` and
     `IF A B=1 THEN` never touch `tgt_parse`; if those collapse too, the fix is
     in the name scan and reaches the whole interpreter.
  3. Does the space survive the crunch? If the reference's tokeniser strips it,
     the fix belongs in the tokeniser. On screen the two hypotheses are
     indistinguishable, so the `t.*` rows read the stored line bytes back
     through TXTTAB (basic_probe_crunch.py's instrument).
  4. What does the two-character key do? `A B C` and `AB CD` say whether a
     space-separated name still collides with the contiguous one.

A name that contains a keyword prices the fix: this tree's tokeniser matches
keywords at every position mid-identifier, as MS-BASIC does -- `SCORE` crunches
as `SC` + `OR` ($F7) + `E` (docs/dev-workflow.md section "Tokeniser quirks").
`t.kw` / `t.and` ask whether the crunch also matches across a space, and `z.kw`
asks what the parser must still refuse. A space-skipping name scan cannot be
cleverer than the tokeniser that ran first.

Every spaced row carries its own contiguous positive control on the same
fixture; without it a red spaced row has several candidate causes (`AB%` typed
scalars, `DIM`, `SWAP`, `READ` and `IF` are each machinery it could be blamed
on). A control failing on a reference means the fixture is broken (exit 2,
nothing scored); a control failing on zerobas is an ordinary scored divergence.

`r.hash` discriminates on consumption, not identity: an unsuffixed name's
DEFtbl default is DOUBLE, so `AB` and `AB#` are the same cell either way. The
row separates "the `#` was eaten after the space" from "it was not" (a stray
`#` left in the expression). The `%`, `!` and `$` rows separate identities and
are the stronger three.

The reading is the `[...]` span the run printed, taken from the screen tail
after `RUN` (not the whole screen), except for the `t.*` rows, whose reading is
the stored line's token bytes. `<RUN SCROLLED OFF>` is a reading, not a
silence: `PRINT A 1`, `PRINT AB %`, `PRINT AB !`, `PRINT AB #` and
`PRINT AB $` fill the screen with ` 0 ` forever on zerobas, because the PRINT
item loop never advances past the character after the name. Recording a hang
as "no output" would understate the divergence.

Clean-room: observed screen output and observed RAM only; both reference ROMs
are black boxes.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import omsx_repl                                                 # noqa: E402
import probe_report                                              # noqa: E402
import probe_tmp                                                 # noqa: E402

ZB_MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE",
                            "zerobas_MSX1_EU_DISK")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
TEST_DSK = os.path.join(REPO, "disk", "test720.dsk")

TXTTAB = 0xF676   # sysvar: 2-byte LE pointer to the BASIC text base

SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, step=2.5,
                   reset=("NEW",), diska=False),
    "cf3300": dict(machine="National_CF-3300", boot=14.0, step=4.5,
                   reset=("", "SCREEN 0", "NEW"), diska=True),
    "zb":     dict(machine=ZB_MACHINE, boot=8.0, step=2.5,
                   reset=("NEW",), diska=True),
}

# (label, kind, [lines])
#   kind "tok" -> the STORED line's body bytes (hex); the lines are already
#                 numbered and are never RUN
#   kind "run" -> the `[...]` span the RUN printed; lines are numbered 10,20,..
CASES = [
    # === 0. Tokeniser: is the space stored at all? Decides which file the fix
    #        belongs in. =======================================================
    ("t.ctl",     "tok", ['1 AB=1']),
    ("t.name",    "tok", ['1 A B=1']),
    ("t.dctl",    "tok", ['1 AB$="X"']),
    ("t.dollar",  "tok", ['1 AB $="X"']),
    ("t.digctl",  "tok", ['1 A1=1']),
    # Does a space clear the in-name flag ($E028)? A digit is copied verbatim
    # only while that flag says we are mid-name, otherwise it begins a number
    # literal. If a space clears it, `A 1` stores `A` + a numeric constant and
    # no parser-side name scan can rejoin them.
    ("t.dig",     "tok", ['1 A 1=1']),
    # A name containing a keyword: `SCORE` crunches as `SC` + `OR` + `E` here
    # and on both references. Does the crunch also match a keyword across a
    # space?
    ("t.kwctl",   "tok", ['1 SCORE=1']),
    ("t.kw",      "tok", ['1 SC ORE=1']),
    ("t.andctl",  "tok", ['1 AND=1']),
    ("t.and",     "tok", ['1 A ND=1']),
    # ...and the same question from the other side: the contiguous form is a
    # keyword and the spaced form is not, so the match is positional and a
    # space blocks it.
    ("t.absctl",  "tok", ['1 ABS=1']),
    ("t.abs",     "tok", ['1 A BS=1']),

    # === 1. R-value: a space inside a name in an expression ==============
    #        (ev_f_var / str_eval_one -> var_str_type + var_name_key). None of
    #        these reaches tgt_parse: the group says whether the rule is
    #        universal or only an lvalue one.
    ("c.let",     "run", ['AB=7', 'PRINT"[";AB;"]"']),
    ("r.name",    "run", ['AB=7', 'PRINT"[";A B;"]"']),
    ("r.multi",   "run", ['AB=7', 'PRINT"[";A  B;"]"']),
    # 3rd+ name chars are consumed and ignored elsewhere in this tree; these
    # two say whether that still holds with a space in the middle.
    ("r.three",   "run", ['AB=7', 'PRINT"[";A B C;"]"']),
    ("r.run",     "run", ['AB=7', 'PRINT"[";AB CD;"]"']),
    # The `A=3` line separates `A1` from `A`. Without it a cut that folds a
    # digit second character into the ignored 3rd+ tail corrupts the key
    # symmetrically (the store and the read-back land in the same wrong cell)
    # and every digit row stays green.
    ("r.digctl",  "run", ['A1=7', 'A=3', 'PRINT"[";A1;"]"']),
    ("r.dig",     "run", ['A1=7', 'A=3', 'PRINT"[";A 1;"]"']),
    ("r.strctl",  "run", ['AB$="HI"', 'PRINT"[";AB$;"]"']),
    ("r.instr",   "run", ['AB$="HI"', 'PRINT"[";A B$;"]"']),
    ("r.dollar",  "run", ['AB$="HI"', 'PRINT"[";AB $;"]"']),
    ("r.pctctl",  "run", ['AB%=7', 'PRINT"[";AB%;"]"']),
    ("r.pct",     "run", ['AB%=7', 'PRINT"[";AB %;"]"']),
    ("r.bangctl", "run", ['AB!=7', 'PRINT"[";AB!;"]"']),
    ("r.bang",    "run", ['AB!=7', 'PRINT"[";AB !;"]"']),
    ("r.hashctl", "run", ['AB#=7', 'PRINT"[";AB#;"]"']),
    ("r.hash",    "run", ['AB#=7', 'PRINT"[";AB #;"]"']),

    # === 2. Assignment: the space on the store side (ex_let) =============
    #        read back through the contiguous name, so a green row is a claim
    #        about the key and not merely about the parse surviving.
    ("a.name",    "run", ['A B=7', 'PRINT"[";AB;"]"']),
    ("a.dig",     "run", ['A 1=7', 'A=3', 'PRINT"[";A1;"]"']),
    ("a.str",     "run", ['A B$="HI"', 'PRINT"[";AB$;"]"']),
    ("a.dollar",  "run", ['AB $="HI"', 'PRINT"[";AB$;"]"']),
    # the TWO-CHARACTER KEY: a fully spaced 3-char name must still key (A,B)
    ("a.sig",     "run", ['A B C=7', 'PRINT"[";AB;"]"']),

    # === 3. Other statement surfaces: each a different var_name_key /
    #        var_str_type caller, none of them tgt_parse's =================
    ("s.ifctl",   "run", ['AB=7', 'IF AB=7 THEN PRINT"[OK]"']),
    ("s.if",      "run", ['AB=7', 'IF A B=7 THEN PRINT"[OK]"']),
    ("s.forctl",  "run", ['FOR AB=1 TO 2', 'NEXT AB', 'PRINT"[OK]"']),
    ("s.for",     "run", ['FOR A B=1 TO 2', 'NEXT AB', 'PRINT"[OK]"']),
    # basic_probe_tgtspc.py's deferred `x.name` row, verbatim.
    ("s.next",    "run", ['FOR AB=1 TO 2', 'NEXT A B', 'PRINT"[OK]"']),
    ("s.dimctl",  "run", ['DIM AB(3)', 'AB(1)=7', 'PRINT"[";AB(1);"]"']),
    ("s.dim",     "run", ['DIM A B(3)', 'AB(1)=7', 'PRINT"[";AB(1);"]"']),
    ("s.ary",     "run", ['DIM AB(3)', 'A B(1)=7', 'PRINT"[";AB(1);"]"']),
    ("s.readctl", "run", ['DATA 7', 'READ AB', 'PRINT"[";AB;"]"']),
    ("s.read",    "run", ['DATA 7', 'READ A B', 'PRINT"[";AB;"]"']),
    ("s.swapctl", "run", ['AB=7', 'CD=9', 'SWAP AB,CD',
                          'PRINT"[";AB;CD;"]"']),
    ("s.swap",    "run", ['AB=7', 'CD=9', 'SWAP A B,CD',
                          'PRINT"[";AB;CD;"]"']),

    # === 4. The keyword constraint at runtime ===
    # `A ND` is not the AND token (t.and): `ND` is no keyword, so the spaced
    # form is an ordinary name while the contiguous `AND` is $F6. The reading
    # says which variable the reference formed out of it.
    # says which variable the reference formed out of it.
    ("k.and",     "run", ['AN=7', 'PRINT"[";A ND;"]"']),
    # ...and the same for a function name: `ABS` is a token, `A BS` is not.
    ("k.abs",     "run", ['AB=7', 'PRINT"[";A BS;"]"']),

    # === 5. Negative controls ===
    # A space-skipping name scan must not be cleverer than the tokeniser that
    # already ran. `SC ORE` carries the `OR` token in its middle (t.kw), so no
    # parser can read it back as the name `SCORE`; this row stops "the fix
    # works" from meaning "the fix rewrites the crunch".
    ("z.kw",      "run", ['SC ORE=7', 'PRINT"[OK]"']),
    # Converse of `s.next`: the spaced name is a different variable, not
    # tolerated junk. There is no `FOR AB` frame here, so if `A B` really is
    # the name `AB` the loop must not close.
    ("z.miss",    "run", ['FOR A=1 TO 2', 'NEXT A B', 'PRINT"[OK]"']),

    # === 6. A trailing space after the name: the "must not disturb" set ===
    # A name-scan skip advances the cursor past trailing spaces on the way to
    # looking for a suffix. These three are green on all three sides without
    # the fix, which lets them catch a widened scan that eats one delimiter too
    # many.
    ("w.let",     "run", ['AB =7', 'PRINT"[";AB;"]"']),
    ("w.print",   "run", ['AB=7', 'PRINT"[";AB ;"]"']),
    ("w.for",     "run", ['FOR AB =1 TO 2', 'NEXT', 'PRINT"[OK]"']),
    ("w.comma",   "run", ['AB=7', 'CD=9', 'SWAP AB ,CD',
                          'PRINT"[";AB;CD;"]"']),

    # === 7. What the join costs: the one construct it takes away ===
    # `AS` is not a token (it is not in `basic/kwtable.inc`): `ex_field` reads
    # it as the two literal characters 'A','S' after a full `eval` of the width
    # (basic/field.asm@f0b688d:272). A name as the width is followed by bare
    # letters, which a space-skipping name scan swallows.
    # The reference does the same, measured on the CF-3300: `FIELD#1,10 AS
    # A$(1)` is OK and `FIELD#1,N AS A$(1)` is `Type mismatch`. So this row is
    # where "the fix works" would otherwise hide a construct that stops
    # working.
    ("z.fldctl",  "dsk", ['DIM A$(3)', 'OPEN"TS.DAT"AS #1', 'N=10',
                          'FIELD#1,10 AS A$(1)', 'CLOSE#1', 'PRINT"[OK]"']),
    ("z.fldvar",  "dsk", ['DIM A$(3)', 'OPEN"TS.DAT"AS #1', 'N=10',
                          'FIELD#1,N AS A$(1)', 'CLOSE#1', 'PRINT"[OK]"']),
    # `z.fldvar` is not this slice's defect: there is no space anywhere in the
    # reference below. `B$` is spelled contiguously and is simply the wrong
    # type for a field width. The CF-3300 answers `Type mismatch`; the check
    # belongs to `ex_field`'s `call eval` of the width
    # (basic/field.asm@f0b688d:270), not to the name scan. Measured, not
    # argued.
    ("z.fldstr",  "dsk", ['DIM A$(3)', 'B$="X"', 'OPEN"TS.DAT"AS #1',
                          'FIELD#1,B$ AS A$(1)', 'CLOSE#1', 'PRINT"[OK]"']),
    # ...and the join itself with FIELD taken out: `N AS A$(1)` in an ordinary
    # numeric assignment. Both references and zerobas answer `Type mismatch`:
    # the scan folds the whole thing into the string array element `NA$(1)`,
    # the mechanism §3.3 of the spec predicts, which shows `z.fldvar` fails
    # downstream of it.
    ("z.join",    "run", ['DIM A$(3)', 'N=10', 'X=N AS A$(1)', 'PRINT"[OK]"']),
    ("z.joinnum", "run", ['NAS=4', 'N=10', 'X=N AS A', 'PRINT"[";X;"]"']),
    # --- Filename-argument rows ---
    # `OPEN A$ AS #1` is `Syntax error` here and `OK` on the CF-3300. These
    # rows cover OPEN / KILL / NAME / SAVE / LOAD / BLOAD with a literal, a
    # variable and an expression filename, plus FOR INPUT/OUTPUT/APPEND.
    # Nothing to do with spaces: the `$` suffix ends the name scan before the `
    # AS`. They are here because this probe has the fixtures.
    # The reference takes a string expression wherever it takes a filename;
    # zerobas took a literal only. Every `*lit` control is ` OK ` on the
    # CF-3300 (the working form); if any `*lit` row diverges the fixture is
    # broken and no other row here means anything.
    #
    # These rows are `dskerr`/`errface`, not `dsk`/`bracket`.
    # `parse_disk_fcb`'s reject reaches `bl_load_error`, which prints and
    # returns, so the program runs on and prints its `[OK]` underneath the
    # message, and `bracket()` looks for `[` before it looks for an error:
    #     ZBRUN
    #     load error
    #     [OK]
    # A knife destroying the terminator fname_expr appends to the staged name
    # reddened one row of fifteen, while all thirteen others scored green with
    # the machine refusing every filename. `errface()` exists for this class
    # and must cover every verb, not one instance. Healthy readings are
    # unchanged (`errface` returns the `[...]` span when there is no error), so
    # this is a coverage fix and not a rescoring.
    #
    # The three `FOR` forms are not decoration: `OPEN A$ AS #1` and `OPEN A$
    # FOR INPUT AS #1` reach the name through different parse paths in do_open
    # (the mode clause sits between them), so a fix at one is not automatically
    # a fix at the other.
    ("f.lit",     "dskerr", ['OPEN"FA1.DAT"AS #1', 'CLOSE#1', 'PRINT"[OK]"']),
    ("f.var",     "dskerr", ['A$="FA2.DAT"', 'OPEN A$ AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.expr",    "dskerr", ['A$="FA3"', 'OPEN A$+".DAT" AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.paren",   "dskerr", ['A$="FA4.DAT"', 'OPEN(A$)AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.inlit",   "dskerr", ['OPEN"FA5.DAT"AS #1', 'CLOSE#1',
                          'OPEN"FA5.DAT"FOR INPUT AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.invar",   "dskerr", ['OPEN"FA6.DAT"AS #1', 'CLOSE#1', 'A$="FA6.DAT"',
                          'OPEN A$ FOR INPUT AS #1', 'CLOSE#1', 'PRINT"[OK]"']),
    ("f.outvar",  "dskerr", ['A$="FA7.DAT"', 'OPEN A$ FOR OUTPUT AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.appvar",  "dskerr", ['A$="FA8.DAT"', 'OPEN A$ FOR APPEND AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    # `f.appvar` read `<NO OUTPUT>` on the CF-3300, a readout anomaly with two
    # candidate causes: the variable filename, or `FOR APPEND` on a file that
    # does not exist (FA8.DAT was never created, unlike f.invar's fixture).
    # These two change one variable each:
    #   f.applit    APPEND + literal  + missing file  -> isolates the mode
    #   f.appvarx   APPEND + variable + existing file -> isolates the argument
    # If the mode is the cause, f.applit also reads `<NO OUTPUT>` and f.appvarx
    # reads cf3300 ` OK ` / zb `Syntax error` like every other variable row. If
    # the argument is, the opposite.
    ("f.applit",  "dskerr", ['OPEN"FB1.DAT"FOR APPEND AS #1', 'CLOSE#1',
                          'PRINT"[OK]"']),
    ("f.appvarx", "dskerr", ['OPEN"FB2.DAT"AS #1', 'CLOSE#1', 'A$="FB2.DAT"',
                          'OPEN A$ FOR APPEND AS #1', 'CLOSE#1', 'PRINT"[OK]"']),
    ("f.killlit", "dskerr", ['OPEN"FA9.DAT"AS #1', 'CLOSE#1', 'KILL"FA9.DAT"',
                          'PRINT"[OK]"']),
    ("f.killvar", "dskerr", ['OPEN"FAA.DAT"AS #1', 'CLOSE#1', 'A$="FAA.DAT"',
                          'KILL A$', 'PRINT"[OK]"']),
    ("f.namelit", "dskerr", ['OPEN"FAB.DAT"AS #1', 'CLOSE#1',
                          'NAME"FAB.DAT"AS"FAC.DAT"', 'PRINT"[OK]"']),
    ("f.namevar", "dskerr", ['OPEN"FAD.DAT"AS #1', 'CLOSE#1', 'A$="FAD.DAT"',
                          'B$="FAE.DAT"', 'NAME A$ AS B$', 'PRINT"[OK]"']),
    # --- SAVE / LOAD / BLOAD / FILES filename arguments ---
    # The rest of the filename-parse sites: `SAVE` (x2), `LOAD`/`CLOAD` (x2),
    # `BLOAD` (x1) and `FILES`.
    # LOAD and BLOAD need no fixture: point them at a file that does not exist.
    # The reference reaches the OPEN and answers `File not found`; zerobas
    # refused at the parse with `Syntax error`. The literal control proves the
    # parse is reached and the file really is absent, so the two sentinels
    # cannot be confused, and neither row writes to the disk image.
    # `File not found` is in ERRORS for this; adding a name to a classifier can
    # change a shipped row's reading, so rerun the full gate, not just these
    # rows.
    # Most zerobas readings first read `OK` while the screen said `load error`
    # then `[OK]`: `bracket()` looks for `[` before an error. See `errface()`.
    # Contrast: FILES goes through `files.asm` and raises a real `Syntax
    # error`; SAVE/LOAD/BLOAD go through `load_error` (basic/bload.asm), which
    # prints a lowercase string and returns: no ERR code, no line number, no ON
    # ERROR trap, and the program runs on.
    # LFILES is not measured: it writes to the printer, so no screen readout
    # can see it.
    ("f.savelit",  "dskerr", ['SAVE"FC1.DAT"', 'PRINT"[OK]"']),
    ("f.savevar",  "dskerr", ['A$="FC2.DAT"', 'SAVE A$', 'PRINT"[OK]"']),
    ("f.loadlit",  "dskerr", ['LOAD"FCZ.DAT"', 'PRINT"[OK]"']),
    ("f.loadvar",  "dskerr", ['A$="FCZ.DAT"', 'LOAD A$', 'PRINT"[OK]"']),
    ("f.bloadlit", "dskerr", ['BLOAD"FCY.BIN"', 'PRINT"[OK]"']),
    ("f.bloadvar", "dskerr", ['A$="FCY.BIN"', 'BLOAD A$', 'PRINT"[OK]"']),
    # `FILES INPUT$(n,#ch)` pins `do_files`' op-selector guard. `do_files`
    # parks its dirverb op selector on the stack across the filespec parse
    # because `str_eval` can run `INPUT$(n,#ch)`, which reaches the drive
    # through `fatprim_bounce` and overwrites `DISKOP_OP`. The push/pop balance
    # is pinned by every FILES row; the clobber protection needs a row that
    # executes `FILES INPUT$(n,#ch)`.
    # The shape `OPEN"HI.TXT"FOR INPUT AS #1` / `FILES INPUT$(3,#1)` does not
    # reach the case: HI.TXT is 26 bytes, so the whole file arrives in the
    # buffer at OPEN and the 3-byte read touches no FAT primitive and never
    # writes DISKOP_OP. The read has to force a refill. TEST.BIN is 2048 bytes,
    # so two 255-byte reads leave the channel 2 bytes short of the 512-byte
    # sector boundary and the filespec's own `INPUT$(3,#1)` crosses it.
    # The read's bytes must not reach the name: `FILES INPUT$(3,#1)` on
    # TEST.BIN builds a filespec out of control bytes, which diverges (CF-3300
    # `Bad file name`, zerobas `File not found`). `LEFT$(…,0)` keeps the read
    # and discards its bytes, so the filespec is the same literal `f.fileslit`
    # uses and the row varies only whether a drive access happened during the
    # parse.
    # This row is not yet a pin. Under a faithful pre-fix knife
    # (`evidence/filesinp_knife.py@3934b4f4d`: the selector written at the head again
    # and re-read from the cell at the call, push/pop balance untouched so the
    # two properties are cut separately) it holds, as every plain FILES row
    # does, so the row is still blind to the clobber. The clobber itself is
    # real: a throw-away diagnostic row read `DISKOP_OP` ($E9FB) either side of
    # the `INPUT$` and found 7 = DISKOP_SEL_FAT_READ_FILE_SECTOR, the same 7
    # the two 255-byte reads had already left, which is why the before/after
    # pair cannot show it. (That row is deleted: `$E9FB` is zerobas's own
    # sysvar, meaningless on the CF-3300.) Open and unmeasured: why handing the
    # dirverb tenant selector 7 instead of the FILES selector changes nothing
    # observable in these rows.
    # `CLEAR 1000` goes first, before the OPEN: two 255-byte reads do not fit
    # the default 200-byte string pool (`<Out of string space>` on both sides),
    # and `CLEAR` closes channels.
    ("f.filesinp", "dskerr", ['CLEAR 1000',
                              'OPEN"TEST.BIN"FOR INPUT AS #1',
                              'A$=INPUT$(255,#1):A$=INPUT$(255,#1)',
                              'FILES "FC*.*"+LEFT$(INPUT$(3,#1),0)',
                              'PRINT"[OK]"']),
    ("f.fileslit", "dskerr", ['FILES"FC*.*"', 'PRINT"[OK]"']),
    ("f.filesvar", "dskerr", ['A$="FC*.*"', 'FILES A$', 'PRINT"[OK]"']),

    # === `listface` rows: what was printed before the error ===
    # `errface()` takes the last message, so the directory lines above it are
    # invisible to it: a machine that refuses `FILES A$` cleanly at the parse
    # reads the same `<Syntax error>` as one that lists the whole directory and
    # then derails on the unconsumed `A$` (the CF-3300 lists nothing and raises
    # `File not found`). `listface` reports the entry count beside the face.
    # The two controls make the third row evidence: without `f.filesbare` a
    # count of 0 could mean "the machine printed nothing" or "the counter is
    # blind".
    ("f.filesbare", "dsklist", ['FILES', 'PRINT"[OK]"']),
    ("f.fileslitl", "dsklist", ['FILES"FC*.*"', 'PRINT"[OK]"']),
    ("f.filesvarl", "dsklist", ['A$="FC*.*"', 'FILES A$', 'PRINT"[OK]"']),

    # === m.* A malformed filespec: does the reject stop the listing? ===
    # A reject that prints and returns (`jp bl_load_error`, from inside
    # parse_disk_fcb) lands the `ret` in the caller, so `do_files` would walk
    # the directory anyway with a half-built pattern: the nested-reject hazard
    # overflow/bload.asm names in prose. `listface` can see it because it reports
    # the entry COUNT beside the face.
    # `N entries + <face>` is the point of the readout here. "Printed an error"
    # and "listed anyway" are independent facts and either alone is satisfied
    # by the wrong machine: a reject that lists reads the same as a clean
    # reject by message alone, and as a clean listing by count alone. The
    # controls above (f.filesbare / f.fileslitl) make a count meaningful:
    # without them 0 could equally be "the counter is blind".
    #
    # === The 8.3 character domain ===
    # A filespec of control bytes reads `Bad file name` on the CF-3300. The
    # domain was swept at 45 byte values (`evidence/fspecchar_probe.py@3934b4f4d`);
    # these five are its corners.
    # The two accepted rows are load-bearing: `$80` accepted beside `$FF`
    # refused forbids rewriting the check as a high-bit test, and `>` accepted
    # forbids reading `<`/`>` as a separator pair. Without them the three
    # refusals are equally explained by a check that is too broad.
    ("m.ctlchar", "dskerr", ['FILES CHR$(4)+"BC.TXT"', 'PRINT"[OK]"']),
    ("m.sepchar", "dskerr", ['FILES CHR$(58)+"BC.TXT"', 'PRINT"[OK]"']),
    ("m.ffchar",  "dskerr", ['FILES CHR$(255)+"BC.TXT"', 'PRINT"[OK]"']),
    ("m.hi80",    "dskerr", ['FILES CHR$(128)+"BC.TXT"', 'PRINT"[OK]"']),
    ("m.gtchar",  "dskerr", ['FILES CHR$(62)+"BC.TXT"', 'PRINT"[OK]"']),
    ("m.long",    "dsklist", ['FILES"TOOLONGNAME.EXT"', 'PRINT"[OK]"']),
    ("m.longext", "dsklist", ['FILES"AB.EXTRA"', 'PRINT"[OK]"']),
    ("m.both",    "dsklist", ['FILES"TOOLONGNAME.EXTRA"', 'PRINT"[OK]"']),
    ("m.twodot",  "dsklist", ['FILES"A.B.C"', 'PRINT"[OK]"']),
    ("m.empty",   "dsklist", ['FILES""', 'PRINT"[OK]"']),
    # ...and the boundary of `Bad file name`, because two rows naming it do not
    # say what the rule is. A dot alone, a bare drive colon and a blank each
    # probe a different half of "what makes a filespec malformed".
    ("m.dot",     "dsklist", ['FILES"."', 'PRINT"[OK]"']),
    ("m.dotdot",  "dsklist", ['FILES".."', 'PRINT"[OK]"']),
    ("m.colon",   "dsklist", ['FILES"A:B"', 'PRINT"[OK]"']),
    ("m.blank",   "dsklist", ['FILES" "', 'PRINT"[OK]"']),
    # Same class as `m.blank`: a filespec that is only a drive prefix is also
    # "no filespec at all" on the reference, which lists the directory, while
    # `build_83_name`'s empty-name test refuses it. Not a regression from the
    # character check: `bn_done`'s comment names `"A:"` as a rejected case, and
    # `FILES"A:HI.TXT"` / `OPEN"A:HI.TXT"` are OK on both sides, so the drive
    # prefix is stripped before the name builder and the `:` rule never sees
    # it.
    ("m.drvbare", "dsklist", ['FILES"A:"', 'PRINT"[OK]"']),
    # ...and the three rows that say where the fix may not go. A bare drive
    # prefix is `Bad file name` on both sides for KILL, LOAD and SAVE, because
    # those verbs have no "no filespec" meaning to fall back to. So the
    # empty-name rejection in `bn_done` is correct and must stay; loosening it
    # would fix `m.drvbare` by breaking these three. The fix belongs in
    # `do_files`, the only caller with a bare form.
    ("m.drvkill", "dskerr", ['KILL"A:"', 'PRINT"[OK]"']),
    ("m.drvload", "dskerr", ['LOAD"A:"', 'PRINT"[OK]"']),
    ("m.drvsave", "dskerr", ['SAVE"A:"', 'PRINT"[OK]"']),

    # === v.* The same malformed forms on the other disk verbs ===
    # The reference answers `Bad file name` at FILES for a second dot, an empty
    # string and a bare dot. The check belongs in parse_disk_fcb, shared by
    # LOAD, SAVE, BLOAD, KILL, NAME and OPEN, so whether the rule is uniform
    # across those verbs decides whether the fix is one site or several. Each
    # verb gets the same two forms so the rows compare across the table and not
    # only against their own reference; `""` and `"A.B.C"` are the two the
    # reference refuses outright.
    ("v.kempty",  "dskerr", ['KILL""', 'PRINT"[OK]"']),
    ("v.k2dot",   "dskerr", ['KILL"A.B.C"', 'PRINT"[OK]"']),
    ("v.lempty",  "dskerr", ['LOAD""', 'PRINT"[OK]"']),
    ("v.l2dot",   "dskerr", ['LOAD"A.B.C"', 'PRINT"[OK]"']),
    ("v.sempty",  "dskerr", ['SAVE""', 'PRINT"[OK]"']),
    ("v.s2dot",   "dskerr", ['SAVE"A.B.C"', 'PRINT"[OK]"']),
    ("v.oempty",  "dskerr", ['OPEN""AS #1', 'CLOSE#1', 'PRINT"[OK]"']),
    ("v.o2dot",   "dskerr", ['OPEN"A.B.C"AS #1', 'CLOSE#1', 'PRINT"[OK]"']),

    # === w.* What an over-long name becomes ===
    # These separate two rules that agree on every error row: "reject an
    # over-long name" and "truncate it" both give `File not found` at FILES on
    # a disk with no matching file. SAVE writes, so the directory says which:
    # the entry count changes and the created name shows in the listing.
    # The answer is neither "reject" nor "truncate at the dot". The reference
    # takes 8 characters for the name and then the next three positionally as
    # the extension, ignoring the dot once the name is full:
    # `SAVE"TOOLONGNAME.BAS"` creates TOOLONGN.AME. An over-long extension is
    # simply truncated (`AB.EXTRA` -> `AB.EXT`), and neither is an error.
    ("w.savelong", "dsklist", ['A=1', 'SAVE"TOOLONGNAME.BAS"', 'FILES',
                               'PRINT"[OK]"']),
    ("w.saveext",  "dsklist", ['A=1', 'SAVE"AB.EXTRA"', 'FILES', 'PRINT"[OK]"']),
    # the control: an exact 8.3 fit must add an entry on both sides, or a
    # changed count above says nothing about truncation.
    # A full three-character extension is the instrument's rule: `DIRENT`
    # matches `8 chars + '.' + 3 chars`, so an entry whose extension is shorter
    # loses its padding when it falls at the end of a screen row and is not
    # counted (`SAVE"ABCDEFGH.IJ"` read 5 entries on both sides and looked like
    # a save that never happened).
    ("w.savefit",  "dsklist", ['A=1', 'SAVE"ABCDEFGH.IJK"', 'FILES',
                               'PRINT"[OK]"']),
    # This row pins the name, not just the count: `6 entries` is equally
    # satisfied by a save that truncated at the dot (`TOOLONGN.BAS`), so the
    # count alone cannot say the split was positional. Save under the over-long
    # name, then list the name the positional rule predicts: exactly one entry
    # iff `TOOLONGNAME.BAS` became `TOOLONGN.AME`.
    ("w.savepos",  "dsklist", ['A=1', 'SAVE"TOOLONGNAME.BAS"',
                               'FILES"TOOLONGN.AME"', 'PRINT"[OK]"']),
    # ...and its negative twin: the truncate-at-the-dot name must not exist.
    ("w.savenodot", "dsklist", ['A=1', 'SAVE"TOOLONGNAME.BAS"',
                                'FILES"TOOLONGN.BAS"', 'PRINT"[OK]"']),

    # === dev_cmp's miss arm ===
    # `dev_cmp` (basic/files.asm) tests `jr nz,dcmp_miss` before the `inc hl`,
    # so a mismatch at character 0 never advanced HL and not restoring it is a
    # no-op. Every other filename in both batteries (FA1.DAT, FB2.DAT, FC*.*,
    # cassave's CAS:PA) mismatches `LPT:` / `CRT:` / `CAS:` at character 0, so
    # a knife on the miss arm (`dcmp_miss:` `pop hl` -> `pop bc`, i.e. it stops
    # restoring HL) reddened nothing. A green knife on that set is a shadowed
    # guard, not coverage.
    #
    # A filename that shares its leading characters with a device name makes
    # the arm reachable, and is a real BASIC claim: `CRT.DAT` and `CAS.DAT` are
    # filenames (a device name needs the colon), so both must survive the
    # dispatch untouched.
    #   d.opendev  `CRT.DAT` mismatches `CRT:` at char 3 (HL advanced 3)
    #   d.savedev  `CAS.DAT` mismatches `CAS:` at char 3, at the carve site
    #              (basic/save.asm `do_save`, one of the two hand-rolled copies
    #              collapsed onto `dev_cmp`)
    #
    # The second verb makes the row a reading rather than a round trip.
    # `do_kill` (basic/files.asm@3704e24:1327) goes straight to
    # `parse_disk_fcb` with no device dispatch, so it sees the true filename
    # whatever the dispatch did to the first verb's copy. A row that both wrote
    # and read through the dispatch would corrupt the name identically on both
    # sides and agree with itself. Written through the dispatch, read around
    # it.
    # `dskerr`/`errface`, not `dsk`/`bracket`: this row's subject is a failure,
    # and `load_error`'s printed faces would sit underneath a `[OK]` that
    # `bracket()` finds first.
    # The capture window matters: `OPEN..FOR OUTPUT` + `CLOSE` + `KILL` (and
    # `SAVE` + `KILL`) do more disk work than any row here, and at the default
    # `step` the screen was still blank when scraped (`<NO OUTPUT>` on both
    # sides); at `step=12.0` both read `OK`. Shape controls `XRT.DAT` /
    # `XAS.DAT`, sharing nothing with a device name, read `<NO OUTPUT>` too, so
    # it was the shape and never the name. The pair uses shapes measured to fit
    # the default window (`f.killlit`'s `OPEN..AS #1`, and `SAVE` alone as in
    # `f.savelit`). Both sides agreeing on a sentinel is excluded from
    # agreement by construction, so such rows report "without a reference"
    # instead of green.
    #
    # `d.savedev` has no second verb, a measured trade: `SAVE` + `KILL`
    # overruns the window. It discriminates because what the knife leaves
    # `do_save` looking at was measured: `SAVE".DAT"` prints `load error` (an
    # empty 8.3 base is refused by `build_83_name`). So a green `d.savedev`
    # says the dispatch left the name alone; it could not catch a corruption
    # that landed on some other valid name. `d.opendev` keeps its second verb
    # and has no such gap.
    ("d.opendev",  "dskerr", ['OPEN"CRT.DAT"AS #1', 'CLOSE#1',
                              'KILL"CRT.DAT"', 'PRINT"[OK]"']),
    ("d.savedev",  "dskerr", ['SAVE"CAS.DAT"', 'PRINT"[OK]"']),

    # === Non-string filename argument ===
    # The non-string face was preserved and the question filed
    # (docs/archive/spec-basic-fnexpr.md §3.3): "the reference may well answer `Type
    # mismatch` -- PLAY's own string operand does -- but that is UNMEASURED".
    # These eight rows measure it and decide whether the `load error` family
    # should raise.
    # The decision is per verb; the three faces must not be assumed to
    # converge. zerobas answered a non-quote three ways: `Syntax error` raised
    # (OPEN/KILL/NAME, via stmt_error), `load error` printed-and-returned
    # (SAVE/LOAD/BLOAD, via load_error), and a whole directory listing followed
    # by a late `Syntax error` (FILES, via df_nofilespec). Each row asks its
    # own verb.
    # `dskerr` not `dsk`: every subject here is a failure, and `load error`
    # prints and returns, so a `[OK]` lands underneath it and `bracket()` would
    # find the `[` first. n.filesnum is `dsklist` as well, as for the listface
    # rows: the face alone cannot tell "refused at the parse" from "listed the
    # disk, then refused".
    ("n.opennum",  "dskerr", ['OPEN 5 AS #1', 'PRINT"[OK]"']),
    ("n.killnum",  "dskerr", ['KILL 5', 'PRINT"[OK]"']),
    ("n.savenum",  "dskerr", ['SAVE 5', 'PRINT"[OK]"']),
    ("n.loadnum",  "dskerr", ['LOAD 5', 'PRINT"[OK]"']),
    ("n.bloadnum", "dskerr", ['BLOAD 5', 'PRINT"[OK]"']),
    ("n.filesnum", "dsklist", ['FILES 5', 'PRINT"[OK]"']),
    # Is "non-string -> Type mismatch" the whole rule? The LET mirror shows it
    # is not: `A$=1/0` answers `Division by zero`, because the reference
    # evaluates first and the right-hand side's own fault wins
    # (basic/missing.asm els_typecheck, which is why that routine calls
    # check_expr_errors before type_mismatch_error); `stmt_error` carries the
    # same rule. Whether a filename operand obeys it too is a second claim and
    # gets its own row rather than an analogy.
    ("n.savediv",  "dskerr", ['SAVE 1/0', 'PRINT"[OK]"']),
    ("n.opendiv",  "dskerr", ['OPEN 1/0 AS #1', 'PRINT"[OK]"']),
    # ...and the bare forms, because the fix moves their face too: `SAVE` with
    # no argument reaches the same gate a non-string does, so converting that
    # gate changes what a bare verb answers whether or not anybody meant it to.
    # An unmeasured face change is what docs/archive/spec-basic-fnexpr.md §3.3 refused
    # to make; these rows stop it.
    ("n.savebare", "err", ['SAVE', 'PRINT"[OK]"']),
    ("n.loadbare", "err", ['LOAD', 'PRINT"[OK]"']),
    ("n.bloadbare", "err", ['BLOAD', 'PRINT"[OK]"']),

    # === Is `RUN` ambiguous? ===
    # TODO.md and docs/archive/spec-basic-fnexpr.md §2 name `RUN`'s bare-RUN
    # fallthrough (basic/cload.asm@227a1d3:185) as "genuinely ambiguous with
    # RUN <lineno>". That is a claim about the token stream, and the `t.*` rows
    # read the stored line bytes rather than the screen.
    # If `RUN 30` stores a line-number token and `RUN A$` stores name bytes,
    # the two are not ambiguous. basic/tokenise.inc arms line-number mode on
    # RUN_TOKEN and emits LINENO_TOKEN ($0E) + a 16-bit value; whether the
    # references do the same is what these two rows ask.
    ("t.runnum",  "tok", ['1 RUN 30']),
    ("t.runvar",  "tok", ['1 RUN A$']),
    # ...and the runtime half. The `[R]` marker is not decoration: if `RUN A$`
    # falls through to a bare RUN the program restarts forever, and a silent
    # infinite loop would read `<NO OUTPUT>`, indistinguishable from a machine
    # that printed nothing. Printing a marker every iteration fills the screen
    # instead, so the loop reads `<RUN SCROLLED OFF>`. Three outcomes, three
    # readings: `<File not found>` = RUN takes the expression, `<Syntax error>`
    # / `<Type mismatch>` = it refuses it, `<RUN SCROLLED OFF>` = it ate it as
    # a bare RUN.
    ("n.runvar",   "dskerr", ['PRINT"[R]"', 'A$="FCZ.DAT"', 'RUN A$',
                              'PRINT"[OK]"']),
    # The literal control for the row above: `RUN"FCZ.DAT"` on a file that is
    # not there. Without it a red `n.runvar` has two candidate causes: "RUN
    # refuses expressions" and "RUN cannot load a disk program at all".
    ("n.runlit",   "dskerr", ['RUN"FCZ.DAT"', 'PRINT"[OK]"']),

    # === n.run*: the second data point, and the control the fix must not break
    # ===
    # One data point is not a rule. `n.runvar` alone would be satisfied by
    # "also accept a bare string variable", the cheap wrong fix `f.expr` was
    # built to rule out at OPEN. Same row, one verb over.
    ("n.runexpr",  "dskerr", ['PRINT"[R]"', 'A$="FCZ"', 'RUN A$+".DAT"',
                              'PRINT"[OK]"']),
    # `RUN <lineno>` is the form the filed decline said could not be told apart
    # from `RUN <expression>`. The token rows say it can (t.runnum/t.runvar),
    # and the dispatch is on LINENO_TOKEN ($0E). `dr_lineno` resolves the
    # operand through GOTO's own `goto_resolve` and enters `run_prog_at`, so
    # execution begins at the line. The row exists so that learning to
    # recognise the form cannot be read as having fixed it (dispatching alone
    # ignored the number and restarted from the top).
    # Not `dskerr`: no disk is involved, so the VG-8020 is a legitimate second
    # reference here and the row is stronger for it.
    ("n.runline",    "run", ['GOTO 40', 'PRINT"[B]"', 'END', 'RUN 20']),
    # The design asserts ERR 8 and nothing measured it. `goto_resolve` carries
    # GOTO's undefined-line check, so `RUN 99` inherits `Undefined line number`
    # "for free", exactly the kind of claim that turns out to be wrong. One
    # line, so the error is the whole reading: a fixture that printed first
    # would mix a value and a face into one span.
    # would mix a value and a face into one span.
    ("n.runundef",   "run", ['RUN 99']),
    # The `RESTORE_LINE` claim: RUN resets the DATA cursor to the program top,
    # so starting at line 30 must still READ the DATA in line 10. run_prog
    # keeps CURLINE and RESTORE_LINE as separate stores; if RESTORE_LINE
    # followed the start line, this reads `Out of DATA` instead of 7.
    ("n.rundata",    "run", ['DATA 7', 'GOTO 40',
                             'READ A : PRINT"[";A;"]" : END', 'RUN 30']),
    # ...and the control that stops `<NO OUTPUT>` above from meaning "the
    # machine cannot print": a silent infinite loop and a program that printed
    # nothing read identically, and only this row separates them.
    ("n.runlinectl", "run", ['PRINT"[B]"', 'END']),
]

# Oracle strength is not uniform. The `z.fld*` rows are Disk BASIC; a diskless
# VG-8020 answers `Syntax error` to `FIELD`, so it is not an oracle for them
# (it cannot express the question). Same disposition as basic_probe_tgtspc.py /
# basic_probe_lvsites.py.
NO_DISK_SIDES = ("vg8020",)

# `t.*` controls have no literal oracle: their want is whatever the references
# stored, which basic_probe_crunch.py already gates zerobas against byte for
# byte. Checked below by cross-side comparison, never by a hard-coded string,
# so this probe does not restate the crunch oracle.
TOK_CONTROLS = ("t.ctl", "t.dctl", "t.digctl", "t.kwctl", "t.andctl",
                "t.absctl")
CONTROLS = TOK_CONTROLS + (
    "c.let", "r.digctl", "r.strctl", "r.pctctl", "r.bangctl", "r.hashctl",
    "s.ifctl", "s.forctl", "s.dimctl", "s.readctl", "s.swapctl", "z.fldctl",
    # literal wants, and the literal is the point (see the note in
    # CONTROL_WANT).
    "f.filesbare", "f.fileslitl",
    # `n.runline`'s control, gated rather than merely printed: an ungated
    # control can go quiet and take its row's meaning with it. `n.runline`
    # reads a zerobas restart loop, which prints nothing; without a row proving
    # this fixture prints at all, "the machine printed nothing" and "the
    # machine hung" are the same reading.
    "n.runlinectl")
CONTROL_WANT = {"c.let": " 7 ", "r.digctl": " 7 ", "r.strctl": "HI",
                "r.pctctl": " 7 ", "r.bangctl": " 7 ", "r.hashctl": " 7 ",
                "s.ifctl": "OK", "s.forctl": "OK", "s.dimctl": " 7 ",
                "s.readctl": " 7 ", "s.swapctl": " 9  7 ", "z.fldctl": "OK",
                # Pinned literally: `listface` runs on both sides, so a counter
                # that matches nothing reads `0 entries` in both columns and
                # the row agrees while measuring nothing. Cross-side agreement
                # is the wrong instrument for a readout both sides share. A
                # literal want makes that a positive control failing on a
                # reference, which this probe reports as an instrument fault
                # (exit 2, nothing scored) rather than as a regression.
                # Fixture-coupled on purpose: `6 entries` is the file count of
                # disk/test720.dsk (TEST.BIN, HI.TXT, PROG.BIN, PROG.BAS,
                # PROG2.BAS, PROG3.BAS). Changing that image turns this red on
                # a reference, the correct loud failure: there is no honest way
                # to read a directory listing without knowing what is in it.
                # PROG3.BAS is there on purpose: `RUN"<file>"` and `LOAD",R"`
                # replace the running program, so the only witness a row can
                # have is output from the loaded program, and every other
                # `.BAS` on the image only POKEs.
                "f.filesbare": "6 entries + OK",
                "f.fileslitl": "0 entries + <File not found>",
                # `10 PRINT"[B]" / 20 END`: the same fixture as n.runline with
                # the GOTO/RUN pair taken out. A literal want, so a reference
                # failing it is an instrument fault (exit 2) and not a
                # regression.
                "n.runlinectl": "B"}
NEGATIVE = ("z.kw", "z.miss")
LABEL_W = 10

# Each spaced row is evidence about the SPACE only while its own site's
# CONTIGUOUS control is green on zerobas.
SITE_CONTROL = {
    "t.name": "t.ctl", "t.dollar": "t.dctl", "t.dig": "t.digctl",
    "t.kw": "t.kwctl", "t.and": "t.andctl", "t.abs": "t.absctl",
    "r.name": "c.let", "r.multi": "c.let", "r.three": "c.let",
    "r.run": "c.let", "r.dig": "r.digctl",
    "r.instr": "r.strctl", "r.dollar": "r.strctl",
    "r.pct": "r.pctctl", "r.bang": "r.bangctl", "r.hash": "r.hashctl",
    "a.name": "c.let", "a.sig": "c.let", "a.dig": "r.digctl",
    "a.str": "r.strctl", "a.dollar": "r.strctl",
    "s.if": "s.ifctl", "s.for": "s.forctl", "s.next": "s.forctl",
    "s.dim": "s.dimctl", "s.ary": "s.dimctl",
    "s.read": "s.readctl", "s.swap": "s.swapctl",
    "z.miss": "s.forctl", "z.kw": "c.let",
    "k.and": "c.let", "k.abs": "c.let",
    "w.let": "c.let", "w.print": "c.let", "w.for": "s.forctl",
    "w.comma": "s.swapctl", "z.fldvar": "z.fldctl",
    "z.fldstr": "z.fldctl", "z.join": "c.let", "z.joinnum": "c.let",
}

# --- DEFERRED: measured, printed, never scored ---
# The two `FIELD` rows (`z.fldstr`, `z.fldvar`) are scored: `ex_field`
# type-checks and domain-checks its width (a byte argument,
# docs/archive/spec-basic-fldwidth.md), so both read `Type mismatch`, as the CF-3300
# does. `z.fldstr` has no space in it, which is what shows the error
# classification is FIELD's and not the name scan's; `z.join` / `z.joinnum` are
# the control for that claim (the same joined reference with FIELD taken out,
# agreeing on all three sides). Scoring the fld rows without that control would
# charge the name scan for FIELD's error classification and leave no row able
# to separate them. A deferred row that starts AGREEING is itself a finding.
# Filespec validation was deferred on a measured blast radius. The reference
# refuses a malformed 8.3 filespec with `Bad file name`, where zerobas built a
# pattern that matched nothing and said `File not found`; a blank filespec is
# "no filespec at all" there and lists the whole directory. The fix belongs in
# `parse_disk_fcb`, which has eleven call sites (basic/files.asm `dev_crt`
# names them: LOAD, SAVE, BLOAD, KILL, NAME, FILES...), so one change there
# changes every disk verb, and the same forms had to be measured on those verbs
# first (the v.* rows). The disk ROM has room, so the deferral rested on the
# missing measurement, not on a wall.
NEGATIVE = ("z.kw", "z.miss")
LABEL_W = 10

# Each spaced row is evidence about the SPACE only while its own site's
# CONTIGUOUS control is green on zerobas.
SITE_CONTROL = {
    "t.name": "t.ctl", "t.dollar": "t.dctl", "t.dig": "t.digctl",
    "t.kw": "t.kwctl", "t.and": "t.andctl", "t.abs": "t.absctl",
    "r.name": "c.let", "r.multi": "c.let", "r.three": "c.let",
    "r.run": "c.let", "r.dig": "r.digctl",
    "r.instr": "r.strctl", "r.dollar": "r.strctl",
    "r.pct": "r.pctctl", "r.bang": "r.bangctl", "r.hash": "r.hashctl",
    "a.name": "c.let", "a.sig": "c.let", "a.dig": "r.digctl",
    "a.str": "r.strctl", "a.dollar": "r.strctl",
    "s.if": "s.ifctl", "s.for": "s.forctl", "s.next": "s.forctl",
    "s.dim": "s.dimctl", "s.ary": "s.dimctl",
    "s.read": "s.readctl", "s.swap": "s.swapctl",
    "z.miss": "s.forctl", "z.kw": "c.let",
    "k.and": "c.let", "k.abs": "c.let",
    "w.let": "c.let", "w.print": "c.let", "w.for": "s.forctl",
    "w.comma": "s.swapctl", "z.fldvar": "z.fldctl",
    "z.fldstr": "z.fldctl", "z.join": "c.let", "z.joinnum": "c.let",
}

# Each value is a `probe_report.Deferral`, so the faces that make the deferral
# true are pinned and drift either way is RED. A deferral's reason can go stale
# without anything saying so: the three bare-verb deferrals carried "`Missing
# operand` on the CF-3300, `Syntax error` here" long after all three machines
# printed `Missing operand`. A warning is not a check.
DEFERRED: dict[str, "probe_report.Deferral"] = {
    # Empty: every row once deferred here is an ordinary scored row. The
    # filespec rows graduated once build_83_name truncated positionally instead
    # of rejecting and parse_disk_fcb raised `Bad file name` (ERR 56) instead
    # of load_error's print-and-return. m.blank and m.drvbare graduated when
    # FILES began listing the disk for a blank or drive-only pattern, in
    # disk.rom's hk_files (hk_patarg) and not in the shared builder; `KILL"A:"`,
    # `LOAD"A:"` and `SAVE"A:"` read `Bad file name` on both sides (m.drvkill /
    # m.drvload / m.drvsave, scored), so the empty-name rejection is right for
    # every verb with no bare form, and those three rows would catch the fix
    # going anywhere else.
}

# --- The filename-argument rows are scored ---
# f.savelit, f.savevar, f.loadlit, f.loadvar, f.bloadlit, f.bloadvar,
# f.fileslit, f.filesvar and the n.* rows are ordinary scored rows. A deferred
# row is only a denominator while somebody re-reads it: `f.loadlit` and
# `f.bloadlit` had both come to answer `<File not found>` on both sides as a
# side effect of other fixes while this dict still described them as the `load
# error` half. What still diverged (f.savevar, f.loadvar, f.bloadvar,
# f.filesvar) was never a face question but the argument shape: the
# filename-expression rule at four more verbs.
#
# --- The bare forms agree ---
# `SAVE` / `LOAD` / `BLOAD` with no argument were deferred with the reason
# "`Missing operand` on the CF-3300, `Syntax error` here", and that reason went
# stale without anything saying so. `evidence/missop_msg_probe.py@3934b4f4d` reads the
# printed text:
#
#     row      vg8020            cf3300            zb
#     q.save   Missing operand   Missing operand   Missing operand
#     q.load   Missing operand   Missing operand   Missing operand
#     q.bload  Missing operand   Missing operand   Missing operand
#     d.err24  Missing operand   Missing operand   Missing operand  <- the TABLE
#     d.err2   Syntax error      Syntax error      Syntax error     <- CONTROL
#
# `d.err24` separates the two explanations: overflow/errmsg.asm `em_missing_operand`
# is wired and reachable, so the old face was about which code the verb raised,
# not about a missing message. They are scored.
# They gained a second reference. They were kind `dskerr`, which is skipped on
# the diskless VG-8020 on the rule that a machine without a disk controller
# cannot express a disk question. True of `FIELD`, not true here: a bare verb
# fails in the parse, before anything chooses cassette or disk, and the VG-8020
# answers `Missing operand` too (q.save above, measured on it directly). Kind
# `err` is `errface` without that skip. A row parked on one oracle by a rule
# about its neighbours is a coverage claim nobody re-measured.
# One row remains open and is not here: `A$=+` reads `Syntax error` here
# against `Missing operand` on both references (ERR 2 vs 24), the unary-plus
# item, blocked on a main page-1 carve.
#
# --- RUN ---
# `RUN A$` is `File not found` on the CF-3300 (n.runvar) against the literal
# control `RUN"FCZ.DAT"` (n.runlit), which agrees on both sides: RUN reaches
# the file system with a literal and refuses an expression. n.runvar and
# n.runexpr are ordinary scored rows: `RUN A$` and `RUN A$+".DAT"` load and run
# the named program. Before, `do_run` read any non-quote as a BARE RUN and
# restarted the program forever; the `[R]` marker in the fixture makes that
# visible, where a silent loop would read `<NO OUTPUT>`, i.e. as a machine that
# printed nothing.
# The filed blocker (TODO.md and docs/archive/spec-basic-fnexpr.md §2: "genuinely
# ambiguous with RUN <lineno>") is refuted by measurement. `t.runnum` /
# `t.runvar` read the stored line bytes on all three machines:
#     1 RUN 30   ->  8a 20 0e 1e 00 00     RUN_TOKEN, ' ', $0E + word 30
#     1 RUN A$   ->  8a 20 41 24 00        RUN_TOKEN, ' ', "A$"
# byte-identical on vg8020, cf3300 and zb. The tokeniser already separates them
# (LINENO_TOKEN ($0E) is emitted for the line-number form and nothing else), so
# a parser that tests for $0E first is not guessing.
# `RUN <lineno>` is scored too (docs/archive/spec-basic-runline.md): `dr_lineno`
# resolves the operand through GOTO's own `goto_resolve` and enters
# `run_prog_at`, so execution begins at the line and all three sides read `B`.
# Dispatching on LINENO_TOKEN alone routed that form to `run_prog`, which
# ignored the number and restarted from the top, with a `Syntax error` that is
# nested-run corruption (swapping the arm's `jp run_prog` for `jp
# run_prog_top`, a 0-byte change, reads `<NO OUTPUT>`, an honest silent
# restart). `dr_stored` keeps `jp run_prog`, and a bare RUN inside a running
# program is not driven by any row: it clears variables and so restarts forever
# on the references too, and a row for it would have to separate "hangs
# silently" (correct) from "prints a bogus error then stops" (the defect) on a
# timeout, with a control saying the fixture would have printed (spec §4).
#
# --- Filename-argument rows that graduated ---
# `f.paren` is an ordinary scored row. `(A$)` was refused in every string
# context, not just a filename one, so the fix belonged to the string
# evaluator: `str_eval_paren` (basic/strvar.asm) closed it along with ten
# sibling contexts measured in basic_probe_strparen.py (eleven contexts, three
# controls, two references; this row has one, being Disk BASIC). Charging the
# row to the filename gate would have priced a string-evaluator hole against
# the wrong verb. This row is the filename instance of that rule and stays
# here, where its siblings are.
# `f.filesvarl` is an ordinary scored row: `do_files` tests for an argument
# instead of a quote and hands it to `fname_expr`. It is the row that proves
# the fix is a fix: the face alone reads the same whether the machine refuses
# at the parse or lists five files first, and the entry count (5 -> 0)
# separates them, which is why `listface` exists.


SENTINELS = ("<NO CAPTURE>", "<NO OUTPUT>", "<NOT STORED>",
             "<RUN SCROLLED OFF>", "<NO DISK ON THIS SIDE>")

ERRORS = ("Syntax error", "Type mismatch", "Subscript out of range",
          "Redimensioned array", "Illegal function call", "Out of memory",
          "Out of string space", "Overflow", "Out of DATA",
          "NEXT without FOR", "Undefined line number",
          # the disk-side faces the SAVE/LOAD/BLOAD rows turn on. A name
          # missing here makes a real error read as `<NO OUTPUT>`, and a
          # silence is what a diverging pair agrees on: a classifier that
          # cannot name an error reports it as a silence.
          "File not found", "Device I/O error", "Disk offline", "Bad file name",
          # `Division by zero`: `SAVE 1/0` and `OPEN 1/0 AS #1` scored `<NO
          # OUTPUT>` on the CF-3300 because the classifier could not name the
          # message.
          "Division by zero",
          # `Missing operand`: `SAVE` / `LOAD` / `BLOAD` with no argument
          # answer `Missing operand in 10` on the CF-3300 (raised, with a line
          # number), which read as `<NO OUTPUT>` until the name was here.
          # overflow/errmsg.asm `em_missing_operand` carries it, and all three
          # machines print it for these verbs, so the rows are scored.
          "Missing operand",
          # Not an MSX error name: `load error` is zerobas's own lowercase
          # string (basic/bload.asm `err_io`), printed by a routine that
          # returns instead of raising. It has to be nameable or it reads as a
          # silence.
          "load error")


def bracket(raw: str | None) -> str:
    """The `[...]` span the RUN printed, or a sentinel naming what came instead.

    Reads the tail after `RUN`, not the whole screen (see the module docstring)."""
    if raw is None:
        return "<NO CAPTURE>"
    tail = omsx_repl.screen_tail(raw, "RUN")
    if tail is None:
        # Not `<NO OUTPUT>`: `RUN` is off the top of a SCREEN 0 page because
        # the program printed more than a screenful. Five rows read this way
        # and every one is a zerobas runaway (a PRINT item loop that never
        # advances past the character after the name). Calling it "no output"
        # would record a hang as a silence, and a hang is the stronger
        # divergence.
        return ("<RUN SCROLLED OFF>" if str(raw).strip() else "<NO CAPTURE>")
    txt = " ".join(str(tail).split("\n"))
    i = txt.find("[")
    j = txt.find("]", i + 1)
    if i >= 0 and j > i:
        return txt[i + 1:j]
    for e in ERRORS:
        if e in txt:
            return f"<{e}>"
    # The screen had text and the alphabet could not name it: a fault in this
    # probe, not a missing reading. It must not wear `<NO OUTPUT>`'s clothes,
    # which routes the row to "without a reference", a sentence about the
    # machine that reads as "nothing to see". Carry the text so the next
    # omission is loud.
    if txt.replace("Ok", "").strip():
        return f"<UNREADABLE: {txt.strip()[:48]}>"
    return "<NO OUTPUT>"


# Error first. `bracket()` looks for `[` before it looks for an error, which is
# right for a row whose subject is a value and wrong for one whose subject is a
# failure: zerobas's SAVE/LOAD/BLOAD failure path prints and returns
# (`load_error`, basic/bload.asm: print_msg + ret, no raise), so the program
# runs on and prints its `[OK]` underneath the message. A readout like that is
# blind to its own subject. A separate function rather than a reordering,
# because the scored rows that use `bracket()` depend on its order and none of
# them is under test here.
def errface(raw: str | None) -> str:
    """The ERROR the RUN produced, or the `[...]` span if there was none."""
    if raw is None:
        return "<NO CAPTURE>"
    tail = omsx_repl.screen_tail(raw, "RUN")
    if tail is None:
        return ("<RUN SCROLLED OFF>" if str(raw).strip() else "<NO CAPTURE>")
    txt = " ".join(str(tail).split("\n"))
    for e in ERRORS:
        if e in txt:
            return f"<{e}>"
    i, j = txt.find("["), txt.find("]", txt.find("[") + 1)
    if i >= 0 and j > i:
        return txt[i + 1:j]
    # Unreadable fallback, as in bracket().
    if txt.replace("Ok", "").strip():
        return f"<UNREADABLE: {txt.strip()[:48]}>"
    return "<NO OUTPUT>"


# --- listface: the directory lines, then the error ---
# A third readout rather than a change to either of the two above, for the same
# reason `errface()` was a third: scored rows depend on `bracket()`'s
# value-first order and on `errface()`'s error-first order, and none of them is
# under test here.
#
# An 8.3 entry, not a word. MSX `FILES` prints `NAME    .EXT` (the name
# space-padded to 8, then `.`, then the extension padded to 3), so the pattern
# below matches a directory entry and not, say, the `A$="FC*.*"` in the program
# text (which is above the `RUN` anchor and never in this window).
DIRENT = re.compile(r"[A-Z0-9$_@!&#%~(){}\-][A-Z0-9$_@!&#%~(){}\- ]{7}"
                    r"\.[A-Z0-9$_@!&#%~(){}\- ]{3}")


def listface(raw: str | None) -> str:
    """How many directory entries the RUN printed, and what ended it.

    Both halves in one string: `0 entries` alone is satisfied by a machine
    that cannot list a directory at all, and `<Syntax error>` alone hid this
    divergence."""
    if raw is None:
        return "<NO CAPTURE>"
    tail = omsx_repl.screen_tail(raw, "RUN")
    if tail is None:
        return ("<RUN SCROLLED OFF>" if str(raw).strip() else "<NO CAPTURE>")
    txt = " ".join(str(tail).split("\n"))
    n = len(DIRENT.findall(txt))
    face = "<none>"
    # Every message on the screen, in screen order, not the first match in
    # `ERRORS`. Returning at the first hit lost a message when a row printed
    # two, and which one survived was decided by the order of the tuple, not by
    # the machine: `FILES"TOOLONGNAME.EXTRA"` prints `load error` and then
    # `File not found`, and because "File not found" sits earlier in ERRORS the
    # face read `<File not found>` alone and hid the `load error`. A readout
    # blind to its own subject fails by agreeing.
    hits = sorted(((txt.find(e), e) for e in ERRORS if e in txt))
    if hits:
        face = "<" + "+".join(e for _i, e in hits) + ">"
    if not hits:
        i, j = txt.find("["), txt.find("]", txt.find("[") + 1)
        if i >= 0 and j > i:
            face = txt[i + 1:j]
        # Text on screen that neither the alphabet nor a `[...]` span names:
        # `<none>` would say "the listing ended cleanly" about a screen
        # carrying something unmodelled. Subtract the directory lines first, or
        # every FILES row would look unreadable.
        elif DIRENT.sub("", txt).replace("Ok", "").strip():
            face = f"<UNREADABLE: {DIRENT.sub('', txt).strip()[:48]}>"
    return f"{n} entries + {face}"


def tokens(raw: str | None) -> str:
    """The stored line's body bytes: everything after link(2) + lineno(2), up to
    and including the 0x00 terminator. `<NOT STORED>` when the line never made
    it into the program area (a crunch that errored leaves link == 00 00)."""
    if not raw:
        return "<NOT STORED>"
    b = bytes.fromhex(raw)
    if len(b) < 5:
        return "<NOT STORED>"
    return b[4:].hex()


def run_side(side: str, only: list[str]) -> dict:
    cfg = SIDES[side]
    out = {}
    for label, kind, lines in CASES:
        if only and label not in only:
            continue
        if kind in ("dsk", "dskerr", "dsklist") and side in NO_DISK_SIDES:
            # Not a reading: a diskless machine cannot express the question,
            # and recording its `Syntax error` as an answer would manufacture
            # an agreement with zerobas out of an absent disk controller.
            out[label] = "<NO DISK ON THIS SIDE>"
            continue
        kw = {}
        if cfg["diska"]:
            dsk = probe_tmp.tmp(f"zb_namspc_{side}_{label}.dsk")
            shutil.copy(TEST_DSK, dsk)
            kw["diska"] = dsk
        if kind == "tok":
            caps = omsx_repl.run_cases(
                cfg["machine"], [("direct", list(cfg["reset"]) + list(lines))],
                batch=False, reset=(), boot=cfg["boot"], step=cfg["step"],
                capture=("stored_line", TXTTAB), **kw)
            out[label] = tokens(caps[0])
            continue
        body = [f"{10 * (k + 1)} {ln}" for k, ln in enumerate(lines)]
        # A disk row gets at least the CF-3300's window on every side.
        # `f.appvarx` (OPEN..AS, CLOSE, OPEN..FOR APPEND, CLOSE) runs 2.28 s on
        # ours and 3.40 s on the CF-3300 (marker to marker); at 2.5 s ours was
        # scraped still running and read UNREADABLE while being the faster
        # machine. The rows' subject is the name parse, not the time.
        step = cfg["step"]
        if kind in ("dsk", "dskerr", "dsklist"):
            step = max(step, SIDES["cf3300"]["step"])
        caps = omsx_repl.run_cases(
            cfg["machine"],
            [("direct", list(cfg["reset"]) + body + ["RUN"])],
            batch=False, reset=(), boot=cfg["boot"], step=step, **kw)
        out[label] = {"dskerr": errface, "err": errface,
                      "dsklist": listface}.get(kind, bracket)(caps[0])
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description="D-NAMSPC: a space INSIDE a variable name / before its "
                    "type suffix")
    ap.add_argument("--sides", default="vg8020,cf3300,zb")
    ap.add_argument("--only", default="")
    ap.add_argument("--gate", action="store_true",
                    help="exit 1 unless every scored row matches its reference")
    a = ap.parse_args()

    sides = [s for s in a.sides.split(",") if s]
    only = [o for o in a.only.split(",") if o]
    for s in sides:
        if s not in SIDES:
            sys.stderr.write(f"unknown side {s!r}\n")
            return 2

    results = {s: run_side(s, only) for s in sides}
    present = [lab for lab, _, _ in CASES
               if any(lab in results[s] for s in sides)]

    print("D-NAMSPC — a SPACE inside a variable reference's NAME / before its "
          f"suffix   sides: {', '.join(sides)}")
    print("=" * 78)

    def want(ctl: str):
        """A `t.*` control's want is whatever the references stored; every other
        control has a literal."""
        if ctl not in TOK_CONTROLS:
            return CONTROL_WANT[ctl]
        refs = {results[s].get(ctl) for s in ("vg8020", "cf3300")
                if s in results and results[s].get(ctl) not in
                (None,) + SENTINELS}
        return list(refs)[0] if len(refs) == 1 else None

    # Only a reference can say the apparatus is broken. A control that fails on
    # `zb` is a finding and is scored below like any other row.
    bad = []
    for ctl in CONTROLS:
        if ctl not in present:
            continue
        for s in sides:
            if s == "zb":
                continue                # a zerobas miss is a RESULT, not a break
            got = results[s].get(ctl)
            if got in (None, "<NO DISK ON THIS SIDE>"):
                continue                # not a reading, not a failure
            exp = want(ctl)
            if exp is None:
                continue                # a t.* control with a single reference
            if got != exp:
                bad.append((ctl, s, got, exp))
    if bad:
        for lab, s, got, exp in bad:
            print(probe_report.row("FAIL", lab, LABEL_W, {s: got},
                                   "   [POSITIVE CONTROL]"))
            print(f"        wanted {exp!r}")
        print("\n*** A POSITIVE CONTROL FAILED ON A REFERENCE, so nothing was "
              "measured.\n"
              "    Each control is the CONTIGUOUS form of its own row's "
              "fixture -- the same\n"
              "    program with the space taken out. A REFERENCE failing it "
              "means the fixture\n"
              "    is broken, not that the rule is wrong. (A control failing "
              "on `zb` is NOT\n"
              "    this: that is an ordinary divergence and IS scored, because "
              "only a\n"
              "    reference is supposed to be right.) Check build/*.rom, `make "
              "machines`\n"
              "    and `make latch-check`, THEN re-read the rows. Exit 2 (not "
              "1) = the\n"
              "    instrument was broken, NOT a regression.")
        for lab in present:
            vals = {s: results[s][lab] for s in sides if lab in results[s]}
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   "   (not scored)"))
        print(probe_report.footer(len(bad) + len(present), 0,
                                  "NOT MEASURED (a positive control failed)"))
        return 2

    def ctl_red_on_zb(ctl: str) -> bool:
        got = results.get("zb", {}).get(ctl)
        if got in (None, "<NO DISK ON THIS SIDE>"):
            return False
        exp = want(ctl)
        return exp is not None and got != exp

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
        print(f"{n} row(s) on {sides[0]} — no agreement verdict from one side")
        return 0

    agree = dis = noref = onlyone = refsplit = deferred = 0
    rotted: list[tuple[str, str]] = []
    for lab in present:
        vals = {s: results[s][lab] for s in sides if lab in results[s]}
        refs = {s: v for s, v in vals.items()
                if s in ("vg8020", "cf3300") and v not in SENTINELS}
        if lab in DEFERRED:
            deferred += 1
            moved = DEFERRED[lab].drift(vals)
            if moved:
                rotted.append((lab, moved))
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   f"   [{DEFERRED[lab]}]"
                                   + (f"   🔴 FACE ROTTED: {moved}" if moved else "")))
            continue
        note = "   [POSITIVE CONTROL]" if lab in CONTROLS else ""
        if lab in NEGATIVE:
            note = "   [NEGATIVE CONTROL — both references REFUSE this]"
        own = SITE_CONTROL.get(lab)
        if own and own in present and ctl_red_on_zb(own):
            note += ("   [ITS OWN CONTIGUOUS CONTROL IS RED ON zb — this row "
                     "is NOT evidence about the SPACE]")
        if not refs:
            noref += 1
            print(probe_report.row("....", lab, LABEL_W, vals,
                                   "   [NO REFERENCE ON ANY REQUESTED SIDE]"))
            continue
        if len(set(refs.values())) > 1:
            refsplit += 1
            dis += 1
            print(probe_report.row("DIFF", lab, LABEL_W, vals,
                                   note + "   [REFERENCES DISAGREE — no oracle "
                                          "for this row]"))
            continue
        if len(refs) == 1:
            onlyone += 1
            note += f"   [ONE REFERENCE ONLY ({list(refs)[0]}) — Disk BASIC]"
        oracle = list(refs.values())[0]
        zb = vals.get("zb")
        ok = zb == oracle and zb not in SENTINELS
        agree += ok
        dis += not ok
        print(probe_report.row("ok" if ok else "DIFF", lab, LABEL_W, vals, note))

    print(probe_report.footer(len(present), len(present) - noref - deferred,
                              f"{agree} agree, {dis} diverge, "
                              f"{noref} without a reference, "
                              f"{deferred} deferred (not scored)"))
    print("=" * 78)
    print(f"{agree}/{agree + dis} readings match their reference "
          f"({len(CASES)} cases, {len(CONTROLS)} positive controls, "
          f"{len(NEGATIVE)} negative controls, "
          f"{onlyone} row(s) with ONE reference only, "
          f"{noref} row(s) without a reference, "
          f"{refsplit} row(s) where the references disagree, "
          f"{len(DEFERRED)} DEFERRED row(s) measured but not scored)")
    print("🔴 ORACLE STRENGTH IS NOT UNIFORM: the `z.fld*` rows are Disk BASIC, "
          "which a diskless VG-8020 cannot express — they rest on the CF-3300 "
          "ALONE. Every other row here has two references.")
    print("DENOMINATOR: (WHERE the space falls inside a reference: before the "
          "2nd LETTER, before a DIGIT, before each of the four type suffixes "
          "`% ! # $`, MORE THAN ONCE, and between two names run together) x "
          "(the POSITION the reference stands in: r-value expression, LET "
          "target, IF condition, FOR, NEXT, DIM, an array element lvalue, READ, "
          "SWAP -- none of which except NEXT/READ reaches tgt_parse), plus "
          "whether the space SURVIVES THE CRUNCH at all (t.*, read from the "
          "stored line bytes, which is what says whether the fix belongs in the "
          "tokeniser or the parser), plus what the TWO-CHARACTER KEY does with "
          "a space in the middle (r.three / r.run / a.sig), plus the KEYWORD "
          "constraint (t.kw / t.and / t.abs / k.and / k.abs: this tokeniser matches keywords at "
          "every position mid-identifier, so a spaced name can be crunched into "
          "a TOKEN before any parser sees it, and z.kw is the RUNTIME negative "
          "control that says a name so tokenised must STAY refused), plus the "
          "converse row that says the joined name is a DIFFERENT variable and "
          "not tolerated junk (z.miss), plus the TRAILING-space set (w.*) that "
          "is green BEFORE and must stay green AFTER. Every spaced row carries "
          "the CONTIGUOUS form of its own "
          "fixture as its positive control. NOT COVERED: a TAB or other "
          "whitespace byte; DIRECT mode (TODO.md's `dir-name` residual); a space "
          "inside a DEF FN name or a line-number list; `RSET` and the FIELD "
          "family (D-TGTSPC's nine lvalue surfaces already carry the `(` "
          "position and share one parse site).")
    if rotted:
        print("\U0001f534 DEFERRED FACE(S) ROTTED — a deferral is a PIN, not a note "
              "(D-DEFERPIN). The row still may not be scored; what moved is the "
              "reading the deferral's REASON is written about, so the reason is "
              "now describing a machine that no longer exists:")
        for lab, why in rotted:
            print(f"    {lab}  {why}")
    if a.gate and (dis or rotted):
        sys.stderr.write(f"namspc: {dis} reading(s) diverge, "
                         f"{len(rotted)} deferred face(s) rotted\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
