#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3a (2026-12-03): H.ERRP MS-BASIC's way, on both BASICs (measured on the VG-8020,
scratchpad/AE_fberrp.out): the code comes in E; MS-BASIC, after the hook, prints the E-th 0-terminated string from HL.
disk ROM hk_errp: the code from E; a code it hosts (66, 68..70) is printed through CHPUT as before, then E := 0 and
HL := $FB23 (DRVTBL's second interface's drive count: 0 with one interface -- scratchpad/AE_fbdrvtbl.out), an empty
string for BASIC to print; any other code returns with E / HL untouched (BASIC prints its own text).
zerobas (sub/errmsg.asm em_offer): E := the code before the call, "E came back 0" = printed (was CF).
Room (the $75A5 region): hk_dskf no longer zeroes DAC+0..1 -- an integer (VALTYP 2) is DAC+2 only, which is all
BASIC and zerobas read; the not-ours exits become `ret nc` / `ret z` and hke_no goes. Anchored."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


K = "disk/kernel.asm"
edit(K, """                ld      (FAC + 2), de       ; the answer: an integer in DAC, as BASIC reads it
                ld      hl, 0
                ld      (FAC), hl
                ld      a, 2""", """                ld      (FAC + 2), de       ; the answer: an integer in DAC+2 -- all BASIC reads for VALTYP 2
                ld      a, 2""")
edit(K, """hk_errp:
                sub     66
                cp      70 - 66 + 1
                jr      nc, hke_no          ; not 66..70
                cp      67 - 66
                jr      z, hke_no           ; 67: not ours
                ld      b, a
                inc     b
                ld      hl, dk_disk
                call    hke_pr              ; "Disk "; HL = the first suffix
hke_skip:
                dec     b
                jr      z, hke_pr
hke_skp1:
                ld      a, (hl)
                inc     hl
                or      a
                jr      nz, hke_skp1
                jr      hke_skip
hke_pr:
                ld      a, (hl)
                inc     hl
                or      a
                scf                         ; printed: CF=1 (SCF leaves Z alone)
                ret     z
                call    CHPUT
                jr      hke_pr
hke_no:
                xor     a                   ; CF=0: not ours
                ret""", """; 🏗️ D-FOREIGNBASIC step 3a (2026-12-03): MS-BASIC's convention on any BASIC -- the code in E; after the hook BASIC
; prints the E-th 0-terminated string from HL (measured: scratchpad/AE_fberrp.out). A code printed here returns
; E := 0, HL := $FB23 (the second interface's drive count: 0 with one -- scratchpad/AE_fbdrvtbl.out), an empty
; string; any other code returns with E / HL as they came (BASIC prints its own). zerobas (sub/errmsg.asm) reads E.
hk_errp:
                ld      a, e
                sub     66
                cp      70 - 66 + 1
                ret     nc                  ; not 66..70: E / HL untouched
                cp      67 - 66
                ret     z                   ; 67: not ours
                ld      b, a
                inc     b
                ld      hl, dk_disk
                call    hke_pr              ; "Disk "; HL = the first suffix
hke_skip:
                dec     b
                jr      z, hke_last
hke_skp1:
                ld      a, (hl)
                inc     hl
                or      a
                jr      nz, hke_skp1
                jr      hke_skip
hke_last:
                call    hke_pr              ; the suffix; A = 0
                ld      e, a                ; E := 0
                ld      hl, $FB23           ; -> a 0 byte: BASIC prints nothing more
                ret
hke_pr:
                ld      a, (hl)
                inc     hl
                or      a
                ret     z
                call    CHPUT
                jr      hke_pr""")
edit("sub/errmsg.asm", """em_offer:
                or      a                   ; CF clear = not handled
                call    H_ERRP
                ret     c                   ; the disk ROM printed it""", """em_offer:
                ; D-FOREIGNBASIC step 3a (2026-12-03): MS-BASIC's convention -- the code in E, and a disk ROM that printed
                ; it hands back E = 0 (and HL -> an empty string, which MS-BASIC prints; we need not). A bare `ret`
                ; leaves E the code.
                ld      e,a
                call    H_ERRP
                ld      a,e
                or      a
                ret     z                   ; the disk ROM printed it""")
print("edited")
