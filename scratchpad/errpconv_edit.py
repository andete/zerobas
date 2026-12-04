#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-04): H.ERRP in MS-BASIC's convention only -- E stays the code, HL -> the text BASIC prints.
Since the hand-over (58b6870ac) a disk error hung the VG-8020 + our disk ROM (no Ok, direct and program mode alike):
hk_errp's E := 0 (scratchpad/AE_fberr2_bisect.out, AE_fberr2_variants.out). One mechanism: zerobas's em_offer
presets HL to its "Unprintable error" and prints whatever HL holds after the hook. Anchored; refuses on a missing or
non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


K = "disk/kernel.asm"
rep(K, """; a diskless VG-8020 answers "Unprintable error" for all twelve, the NMS 1200 prints them). in E = the code (MS-BASIC's
; convention, step 3a). A code printed here returns E := 0 and HL := $FB23 (a 0 byte: an empty string for BASIC to
; print after it); any other returns E / HL as they came. The prefix is chosen by range, the suffix is the
; (code - 60)-th 0-terminated string of dke_txt. CHPUT keeps every register (the BIOS's contract).
""", """; a diskless VG-8020 answers "Unprintable error" for all twelve, the NMS 1200 prints them). in E = the code, HL = the
; text BASIC will print (MS-BASIC's convention; zerobas's em_offer the same, sub/errmsg.asm). A code printed here
; returns HL -> a 0 byte in RAM (BASIC prints an empty string after ours; our text is in page 1, which is BASIC's
; ROM again when BASIC prints) and E UNCHANGED; any other returns E / HL as they came. 🔴 NOT E := 0 (2026-12-04):
; after the hand-over (hrunc_tail) MS-BASIC hangs on it, direct and program mode alike -- no Ok
; (scratchpad/AE_fberr2_bisect.out; E kept: scratchpad/AE_fberr2_variants.out "keepe"). The prefix is chosen by
; range, the suffix is the (code - 60)-th 0-terminated string of dke_txt. CHPUT keeps every register (the BIOS's).
""")
rep(K, """                ld      hl, DISK_FCB_NAME - 1   ; DISK_FCB_DRV, this ROM's claim: a 0 there (the default drive; every
                ld      (hl), a             ; file statement sets it again) -- BASIC prints nothing more. NOT $FB23:
                ld      e, a                ; with HL = $FB23 MS-BASIC hangs after a DIRECT-mode error even with a 0
                ret                         ; there (scratchpad/AE_errphl.out); E := 0: printed
""", """                ld      hl, DISK_FCB_NAME - 1   ; DISK_FCB_DRV, this ROM's claim: a 0 there (the default drive; every
                ld      (hl), a             ; file statement sets it again) -- BASIC prints nothing more. NOT $FB23:
                ret                         ; MS-BASIC hung on it (scratchpad/AE_errphl.out); E: the code, unchanged
""")
rep("disk/equates.inc", "H_ERRP          equ     $FEFD   ; error-print hook (D-DISKERR): this ROM prints ERR 68..70",
    "H_ERRP          equ     $FEFD   ; error-print hook (D-DISKERR): this ROM prints ERR 60..71")

E = "sub/errmsg.asm"
rep(E, """em_offer:
                ; D-FOREIGNBASIC step 3a (2026-12-03): MS-BASIC's convention -- the code in E, and a disk ROM that printed
                ; it hands back E = 0 (and HL -> an empty string, which MS-BASIC prints; we need not). A bare `ret`
                ; leaves E the code.
                ld      e,a
                call    H_ERRP
                ld      a,e
                or      a
                ret     z                   ; the disk ROM printed it
                ld      de,em_unprintable   ; not one of ours -- 26..49, 65..255, and
                                            ; anything else main routes here. It
                                            ; CANNOT decline (see the header), so it
                                            ; answers with the out-of-table text.
em_print:
""", """em_offer:
                ; D-FOREIGNBASIC (2026-12-04): MS-BASIC's convention, the one the disk ROM serves -- the code in E, the
                ; text to print in HL; a disk ROM that printed the text itself hands back HL -> a 0 byte. A bare `ret`
                ; (no disk ROM) leaves HL our default: not one of ours -- 26..49, 60..255, and anything else main
                ; routes here. It CANNOT decline (see the header), so it answers with the out-of-table text. (Was
                ; "E := 0 = printed", 2026-12-03: MS-BASIC hangs on that after the hand-over -- disk/kernel.asm hk_errp.)
                ld      e,a
                ld      hl,em_unprintable
                call    H_ERRP
                ex      de,hl               ; DE = the text (em_print swaps back)
em_print:
""")
rep("basic/sysvars.inc", "H_ERRP          equ     $FEFD   ; error-print hook (D-DISKERR): the errmsg tenant offers a code it",
    "H_ERRP          equ     $FEFD   ; error-print hook (D-DISKERR): the errmsg tenant offers a code it")  # anchor check only

rep("docs/concepts/errors.md", """[sub/errmsg.asm](../../sub/errmsg.asm), which also holds 50–65. A code it does
not hold is offered to the documented error-print hook `H.ERRP` (`&HFEFD`);
zerobas's disk ROM claims it and prints 66 and 68–70 (`hk_errp` in
[disk/kernel.asm](../../disk/kernel.asm)). Without a disk ROM the answer is
`Unprintable error`.
""", """[sub/errmsg.asm](../../sub/errmsg.asm), which also holds 50–59. A code it does
not hold is offered to the documented error-print hook `H.ERRP` (`&HFEFD`) in
MS-BASIC's convention: the code in E, the text to print in HL, preset to
`Unprintable error`. zerobas's disk ROM claims the hook and prints 60–71
itself (`hk_errp` in [disk/kernel.asm](../../disk/kernel.asm)), the same way
under zerobas BASIC and under a machine's own MSX BASIC. Without a disk ROM
the answer is `Unprintable error`.
""")
rep("docs/concepts/disk.md", """[sub/errmsg.asm](../../sub/errmsg.asm), 66 and 68–70 in the disk ROM's
`hk_errp`, reached through `H.ERRP`.""", """[sub/errmsg.asm](../../sub/errmsg.asm) has 50–59; 60–71 are in the disk
ROM's `hk_errp`, reached through `H.ERRP`.""")
rep("docs/concepts/disk.md", "Error texts 50–65 are in\n", "Of the error texts,\n")
rep("docs/concepts/rom-layout.md", "| `H.ERRP` | `&HFEFD` | the messages of disk errors 66 and 68–70 |",
    "| `H.ERRP` | `&HFEFD` | the messages of disk errors 60–71 |")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
