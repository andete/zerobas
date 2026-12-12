#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FULLWRITE (2026-12-02): wrblk_fits -- WRBLK (and WRRND past the end, which goes through wrblk_body) checks
the whole request against the free clusters BEFORE writing, as the CF-3300 does. Anchored on text; refuses on a
missing or non-unique anchor."""
import sys

P = "disk/kernel.asm"
EDITS = [
    ("""                call    wrblk_off24         ; WRBLK_REC := (RR * RS) & $FFFFFF
                                            ; (WRBLK_CURVALID := 0 moved above the zero-count
                                            ; branch, D-WRBLK0STALE)
wrblk_loop:
""", """                call    wrblk_off24         ; WRBLK_REC := (RR * RS) & $FFFFFF
                                            ; (WRBLK_CURVALID := 0 moved above the zero-count
                                            ; branch, D-WRBLK0STALE)
                call    wrblk_fits          ; D-FULLWRITE: the whole request checked before a byte is
                jp      c, wrblk_full       ; written -- A 1, HL 0, nothing written (the CF-3300's answer)
wrblk_loop:
"""),
    ("""wrblk_finish:                              ; shared tail: M20 dispatcher-flag rule, preserve A/HL
                jp      rrnd_finish         ; D-DISKREREAD (2026-11-26): IS rrnd_finish -- clr_f306
                                            ; touches only A / F / $F306, so the push / pop of HL
                                            ; guarded nothing, 5 B
""", """wrblk_finish:                              ; shared tail: M20 dispatcher-flag rule, preserve A/HL
                jp      rrnd_finish         ; D-DISKREREAD (2026-11-26): IS rrnd_finish -- clr_f306
                                            ; touches only A / F / $F306, so the push / pop of HL
                                            ; guarded nothing, 5 B
; wrblk_fits -- D-FULLWRITE (2026-12-02): does the WHOLE request fit, before a byte is written? The CF-3300
; checks first: a WRBLK / WRRND that cannot fit writes nothing, claims nothing, and answers A 1, HL 0 -- and
; leaves even the clusters the file already has as they were (BDOSXG's separating row, scratchpad/AE_g8_twice.out).
; zerobas wrote sector by sector, so the clusters claimed before the disk ran out stayed in the FAT with no
; entry pointing at them (lost clusters, scratchpad/AE_g8_wrblk_img.out). in: WRBLK_REC (the 24-bit offset),
; WRBLK_CNT (bytes, > 0), FAT_FIRSTCLUS, the image mounted (wrblk_fcbstate). out: CF = it does not fit.
; Clobbers AF, BC, DE, HL.
wrblk_fits:
                ld      hl, (WRBLK_REC)
                ld      de, (WRBLK_CNT)
                dec     de
                add     hl, de
                ld      a, (WRBLK_REC + 2)
                adc     a, 0                ; A:HL = the last byte's offset
                ld      l, h
                ld      h, a
                srl     h
                rr      l                   ; HL = its sector in the file
                ld      a, (FAT_SECPERCLUS)
                ld      e, a
                ld      d, 0
                ld      b, d
                ld      c, d                ; BC = the clusters the request reaches
wf_div:
                inc     bc
                or      a
                sbc     hl, de
                jr      nc, wf_div
                ld      hl, (FAT_FIRSTCLUS)
wf_walk:                                    ; less the ones the chain has
                push    hl
                dec     hl
                dec     hl
                ld      de, -$0FF6
                add     hl, de              ; CF iff HL is not a data cluster (0 / 1 / the end)
                pop     hl
                jr      c, wf_count
                dec     bc
                ld      a, b
                or      c
                ret     z                   ; all of them there: it fits
                call    fat_next_cluster    ; (BC kept)
                jr      wf_walk
wf_count:
                ld      d, b
                ld      e, c
                call    fat_count_upto      ; DE = the free clusters, counted up to BC (kept)
                ex      de, hl
                or      a
                sbc     hl, bc              ; CF iff free < needed (the count stops AT the need)
                ret
"""),
]

FAT_EDIT = ("""wrblk_full:
                ld      a, 1                ; disk-full path ([C]-only, not black-box-provoked)
                jp      wrblk_fin_req       ; HL := (WRBLK_REQ), then wrblk_finish (D-DISKREREAD's reserve, 3 B)
""", """wrblk_full:                                 ; D-FULLWRITE (2026-12-02): A 1, HL 0 -- the CF-3300's answer to a
                ld      a, 1                ; WRBLK / WRRND that does not fit (nothing written: wrblk_fits checks
                ld      hl, 0               ; first, scratchpad/AE_g8_wrblk.out); it answered HL = the request
                jp      wrblk_finish
""")
f = open("disk/fat.asm").read()
if f.count(FAT_EDIT[0]) != 1:
    sys.exit("REFUSED: the wrblk_full anchor")
open("disk/fat.asm", "w").write(f.replace(*FAT_EDIT))
s = open(P).read()
for old, new in EDITS:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor occurs {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print("applied", len(EDITS))
