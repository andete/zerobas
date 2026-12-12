#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-FULLWRITE (2026-12-02): slice D rows 4-7 of scratchpad/AE_rr2_candidates.md, each re-read
against the source first (flags / registers after every changed exit checked by hand)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

F = "basic/fat-prim-body.inc"
carve_apply.run([
    ("D4 fwe FAT_PARITY on the stack", F,
     """                sbc     a, a                ; A = $FF odd / 0 even (Z = even)
                ld      (FAT_PARITY), a
                jr      nz, fwe_odd0
""", """                sbc     a, a                ; A = $FF odd / 0 even (Z = even)
                push    af                  ; D-DISKCARVE (2026-12-02): the parity on the stack, not
                jr      nz, fwe_odd0        ; FAT_PARITY -- `pop af` below brings A and Z back, 5 B
"""),
    ("D4b", F,
     """                inc     hl                  ; the entry's second byte -- contiguous in the image
                ld      a, (FAT_PARITY)
                or      a
                jr      nz, fwe_same_odd
""", """                inc     hl                  ; the entry's second byte -- contiguous in the image
                pop     af                  ; A / Z = the parity (pushed above; nothing between touches SP)
                jr      nz, fwe_same_odd
"""),
    ("D5 slot_rec's FAT_MBUF inside", F,
     """slot_rec:
                push    hl
                or      a
                sbc     hl, de              ; HL = the offset within the sector
""", """slot_rec:
                push    hl
                ld      de, -FAT_MBUF       ; D-DISKCARVE (2026-12-02): both callers' buffer is FAT_MBUF,
                add     hl, de              ; so it lives here; HL = the offset within the sector
"""),
    ("D5b", F,
     """                ld      de, FAT_MBUF        ; D-WPFILE (a) S1
                call    slot_rec            ; D-DISKREREAD (2026-11-26): shared with fdcr_useslot, 9 B net
""", """                call    slot_rec            ; D-DISKREREAD (2026-11-26): shared with fdcr_useslot, 9 B net
"""),
    ("D5c", F,
     """                ld      de, FAT_MBUF
                call    slot_rec            ; D-DISKREREAD (2026-11-26): ff_found's too (above), 9 B net
""", """                call    slot_rec            ; D-DISKREREAD (2026-11-26): ff_found's too (above), 9 B net
"""),
    ("D6 dir_stamp_date ends at +26", F,
     """                inc     hl
                ld      (hl), d             ; +24..25 date
                pop     hl
                ret
""", """                inc     hl
                ld      (hl), d             ; +24..25 date
                inc     hl                  ; D-DISKCARVE (2026-12-02): out HL = the entry + 26 (both callers:
                ret                         ; fat_dir_patch goes on there, fdcr's fws_mbuf loads HL), 5 B
"""),
    ("D6b", F,
     """dir_stamp_date:
                push    hl
                call    date_fat_word       ; DE = the DOS date (trashes AF, BC, HL)
                pop     hl
                push    hl
                ld      bc, 22
""", """dir_stamp_date:
                push    hl
                call    date_fat_word       ; DE = the DOS date (trashes AF, BC, HL)
                pop     hl
                ld      bc, 22
"""),
    ("D6c", F,
     """                call    dir_stamp_date      ; a written file is dated as the CF-3300's
                ; +26 first cluster (LE) = FWR_FIRST
                ld      de, DIRENT_FIRSTCLUS
                add     hl, de
                ld      de, (FWR_FIRST)
""", """                call    dir_stamp_date      ; a written file is dated as the CF-3300's; HL = +26 (D-DISKCARVE)
                ; +26 first cluster (LE) = FWR_FIRST
                ld      de, (FWR_FIRST)
"""),
    ("D7 the pad loop counts up", F,
     """                ld      hl, 512
                ld      de, (FWR_BUFLEN)
                or      a
                sbc     hl, de              ; HL = 512 - WRBUFLEN (pad count, 0..512)
                jr      z, ffds_nopad       ; buffer already full -> no pad
                jr      c, ffds_nopad       ; (defensive: WRBUFLEN > 512 never happens)
                ld      b, h
                ld      c, l                ; BC = pad count
                ld      hl, FAT_DBUF
                add     hl, de              ; HL = FAT_DBUF + WRBUFLEN = first pad byte
ffds_padloop:                               ; D-DISKREREAD (2026-11-26): a do-while (the
                ld      (hl), 0             ; count is >= 1 here: both 0 and "negative"
                inc     hl                  ; left above), 2 B
                dec     bc
                ld      a, b
                or      c
                jr      nz, ffds_padloop
""", """                ld      hl, (FWR_BUFLEN)
                ld      de, FAT_DBUF
                add     hl, de              ; HL = FAT_DBUF + WRBUFLEN = the first pad byte
ffds_padloop:                               ; D-DISKCARVE (2026-12-02): counts UP to the buffer's end, a
                push    hl                  ; carry test -- none when WRBUFLEN >= 512 (as the old `z` / `c`
                ld      de, -(FAT_DBUF + 512)   ; exits), all 512 when it is 0 -- 8 B
                add     hl, de
                pop     hl
                jr      c, ffds_nopad
                ld      (hl), 0
                inc     hl
                jr      ffds_padloop
"""),
])
