#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-F37DDTA (2026-12-02): the DTA cells start at $0000 and DSKRST (both bodies) sets $0080, as the CF-3300 -- with
its room from the third read-only reviewer pass, each row re-read here: R3-1 (dsl_bcheck's raise through hdg_raise),
R4-1 (bdos_create_body's failures through bsw_err, the fat.asm tail gone), R4-2 (rnd_parse's DE := 0 by sbc).
Anchored; refuses on a missing / non-unique anchor; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))


F, K, D = "disk/fat.asm", "disk/kernel.asm", "disk/driver.asm"
edit(F, """                ld      a, 62               ; Bad drive name
                ld      ix, raise_error
                jp      calbak              ; raises; never returns
""", """                ld      a, 62               ; Bad drive name
                jp      hdg_raise           ; raises; never returns (D-DISKCARVE 2026-12-02: its own two lines, 4 B)
""")
edit(K, """                call    fat_mount
                jp      c, bdos_create_failpop      ; jr->jp: relocated
                pop     hl              ; HL = FCB
""", """                call    fat_mount
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err      ; A = $FF (D-DISKCARVE 2026-12-02: the shared `ld a,$FF / ret`)
""")
edit(K, "                jp      c, bdos_create_err          ; jr->jp: relocated\n",
     "                jp      c, bsw_err                  ; A = $FF\n")
edit(F, """                ds      $46E6 - $, $00      ; pad to bdos_create_failpop (net-zero)
bdos_create_failpop:
                pop     hl
bdos_create_err:
                ld      a, $FF              ; (it cleared BDOS_WRMODE until D-COPYSLOW S4)
                ret
""", """                ds      $46E6 - $, $00      ; (bdos_create_failpop / _err went to bsw_err, D-DISKCARVE 2026-12-02)
""")
edit(F, """                jr      z, rnp_ovf          ; -32768 falls into Overflow
                ex      de, hl
                ld      de, 0
""", """                jr      z, rnp_ovf          ; -32768 falls into Overflow
                sbc     hl, hl              ; HL = 0 (Cy = 0: the `or e`; D-DISKCARVE 2026-12-02, 1 B)
                ex      de, hl              ; HL = the value, DE = 0
""")
edit(D, """dta_init:
                ld      hl, DTA_DEFAULT
                ld      (BDOS_DTA), hl
                ld      (DOS_DTAPTR), hl
                ret
""", """; 🔨 D-F37DDTA (2026-12-02): the cells START at $0000 -- both references' $F23D before any SETDTA -- and DSKRST sets
; $0080 (dta_80: the CF-3300's, through $F37D and $0005, scratchpad/AE_dskrst_dta.out). Only BDOS bodies read them.
dta_init:
                xor     a                   ; $0000
                db      $01                 ; (ld bc,nn: skips dta_80's `ld a,$80` -- BC is free at boot)
dta_80:                                     ; DSKRST: $0080. Clobbers A, HL.
                ld      a, low DTA_DEFAULT
                ld      l, a
                ld      h, high DTA_DEFAULT
                ld      (BDOS_DTA), hl
                ld      (DOS_DTAPTR), hl
                ret
    IF low DTA_DEFAULT - $80 or high DTA_DEFAULT
                db      DTA_80_ASSUMES_DTA_DEFAULT_IS_0080
    ENDIF
""")
edit(F, """bb_dskrst:
                call    img_flush
                xor     a
""", """bb_dskrst:
                call    img_flush
                call    dta_80              ; D-F37DDTA: the DTA cells := $0080, as the CF-3300's DSKRST
                xor     a
""")
edit(F, """dskrst_fl:
                push    bc
                call    img_flush
                pop     bc
""", """dskrst_fl:
                push    bc
                call    img_flush
                pop     bc
                push    hl
                call    dta_80              ; D-F37DDTA: the DTA cells := $0080 (HL kept: DSKRST's answer)
                pop     hl
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x456F, 0x46BA, 0x4720, 0x46E6)})
