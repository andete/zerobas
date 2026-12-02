#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-FULLWRITE (2026-12-02), part 2: slice B row 8 and slice C rows 4, 5, 7 of
scratchpad/AE_rr2_candidates.md, each re-read against the source (fallthroughs, flags, BC / DE after)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"
carve_apply.run([
    ("B8 freeloop joins atlast's tail", K,
     """                call    fwfe_zero ; mark it free ($000)
                ret     c                   ; I/O error, CF = 1
                ld      hl, (WRBLK_NEXTCLUS)
                jr      wshrink_freeloop
""", """                call    fwfe_zero ; mark it free ($000)
                jr      ws_next             ; D-DISKCARVE (2026-12-02): atlast's tail (`jr` keeps CF), 4 B
"""),
    ("B8b", K,
     """                call    fat_write_fat_entry ; keep-cluster := EOC in every FAT copy
                ret     c                   ; I/O error, CF = 1 (D-DISKREREAD: was wshrink_ioerr)
""", """                call    fat_write_fat_entry ; keep-cluster := EOC in every FAT copy
ws_next:                                    ; (the freeloop's tail too)
                ret     c                   ; I/O error, CF = 1 (D-DISKREREAD: was wshrink_ioerr)
"""),
    ("C4 hdl answers by db $01 skips", K,
     """hdl_ok:
                xor     a                   ; 0: loaded
                jr      hdl_answer
hdl_nf:
                ld      a,1                 ; 1: file not found
                jr      hdl_answer
hdl_ascii:
                ld      a,2                 ; 2: not tokenised
                jr      hdl_answer
hdl_io:
""", """hdl_ok:                                     ; D-DISKCARVE (2026-12-02): each answer skips the next
                xor     a                   ; 0: loaded              `ld a,n` with `db $01` (ld bc,nn:
                db      $01                 ;                        BC is dead here), 3 B
hdl_nf:
                ld      a,1                 ; 1: file not found
                db      $01
hdl_ascii:
                ld      a,2                 ; 2: not tokenised
                db      $01
hdl_io:
"""),
    ("C5 cinl_echo's jr", K,
     """cinl_echo:
                ld      a, e
                cp      $20
                jp      nc, conout_body
                cp      $09
                jp      z, conout_body
""", """cinl_echo:
                ld      a, e
                cp      $20
                jr      nc, ce_out          ; D-DISKCARVE (2026-12-02): to the `jp` below, 2 B
                cp      $09
                jr      z, ce_out
"""),
    ("C5b", K,
     """                ld      a, e
                add     a, $40
                ld      e, a
                jp      conout_body
dskio_verify:
""", """                ld      a, e
                add     a, $40
                ld      e, a
ce_out:
                jp      conout_body
dskio_verify:
"""),
    ("C7 hkn_io after hkn_err", K,
     """hkn_err:
                ld      (DISKOP_ERR),a      ; disk_error from status 2 (hkn_io) --
                jr      hkn_io              ; NOT a fall into hkn_nf's status 0
hkn_nf:
                xor     a                   ; 0 = old file not found -> ERR 53
                jr      hkn_done
hkn_io:
                ld      a,2                 ; mount / I-O -> the mapped disk code
                jr      hkn_done
""", """hkn_err:
                ld      (DISKOP_ERR),a      ; disk_error from status 2 (hkn_io) -- falls into it
hkn_io:                                     ; (D-DISKCARVE 2026-12-02: moved up, the `jr` gone, 2 B)
                ld      a,2                 ; mount / I-O -> the mapped disk code
                jr      hkn_done
hkn_nf:
                xor     a                   ; 0 = old file not found -> ERR 53
                jr      hkn_done
"""),
])
