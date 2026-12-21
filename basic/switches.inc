; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; switches.inc -- BASIC's build switches: literal flags that leave a feature out (or
; pick its scaffold), and the pin switch they imply. tools/check_switch_builds.py flips
; each one and assembles. Pure literals, so any file may test them: the merged build
; includes this before C-BIOS, whose padding holds BASIC code that tests them.
; CLEAN-ROOM: original definitions, no reference bytes.

; G6_RESIDENT gates DRAW's resident half (ex_draw + the pre-pass, with the kwtable row
; and the interp dispatch arm). The tenant half (sub/graphics.asm GFX_OP=6) is
; unconditional. See docs/spec-basic-graphics-g6.md §8.
G6_RESIDENT     equ     1

; SPRITE is a single-byte reserved word ($C7) shared by the whole sprite surface:
; `SPRITE$(n)` (the `$` is plain ASCII after the token), `PUT SPRITE` (PUT $B3 +
; SPRITE) and the trap-arming `SPRITE ON|OFF|STOP`. G7_RESIDENT gates the resident
; half the way G6_RESIDENT gates DRAW's (docs/spec-basic-graphics-g7.md). (black-box crunch-pinned)
; Evidence: evidence/g7_sprite_notes.md.
G7_RESIDENT     equ     1

; --- D-CLP: the CLEAR string-pool partition (docs/spec-basic-clearpool.md) ---
; What the flag gates, main-ROM side:
;     basic/clear.asm   the CLEAR <n> domain check + the POOLSIZE store
;     basic/interp.asm  the cold-boot default of 200, and err_msgtab entry 14
;     basic/str-engine.asm  the ERR 14 message string + str_heap_oom_error's code
; The pool floor is derived sub-side as min(HIMEM,TXTMAX) - POOLSIZE, so the low
; region spends nothing on it and `CLEAR ,himem` keeps its size for free.
CLEARPOOL       equ     1

; VDP(n) and BASE(n) are single-byte FUNCTION tokens (docs/spec-basic-graphics-g8.md),
; and their assignment form has no statement token of its own: a statement whose
; first token is $C8/$C9 IS the assignment. G8_RESIDENT gates the resident half; the
; reads are resident either way (plain work-area fetches). `IF !G8_RESIDENT` selects
; the descoped ev_f_base stub instead.
; Evidence: evidence/g8_vdp_notes.md.
G8_RESIDENT     equ     1

; --- TRAPS_T3: the KEY-trap build gate --------------------------------------
; A gate rather than a bare `equ`: with the switch off (tools/check_switch_builds.py) the parse
; surface (ex_on_key/ex_key_stmt, in basic/trapstmt.asm) is left out, while its two call sites
; (ex_on's peek in program.asm, ex_key's peek in sub/scrstmt.asm scr_key) are always-assembled
; page-1 code, so a bare `IF TRAPS_T3` there would reference symbols the switched-off
; build never assembles. The flag gates that peek and main's ex_on_key stub
; (program.asm).
TRAPS_T3        equ     1

; --- TRAPS_T4: the SPRITE-trap build gate (docs/spec-traps-t4-sprite.md §7) --
; Gated for TRAPS_T3's reason: the poll stanza is switchable while its call sites
; (ex_on's sibling peek, ex_sprite in graphics.asm) are always-assembled page-1 code.
TRAPS_T4        equ     1

; --- TRAPS_T5: the INTERVAL-trap build gate (docs/spec-traps-t5-interval.md) --
; INTERVAL is a reserved-word compound (INT + "ER" + VAL), so it needs no keyword-table
; entry of its own. Gated for TRAPS_T3's reason: the call sites (ex_on's peek,
; ex_ff_stmt's) are always-assembled page-1 code.
TRAPS_T5        equ     1

; Input devices (docs/spec-basic-input-devices.md §3): STICK/STRIG are $FF-prefixed
; FUNCTION tokens (selector byte after PEEK_PREFIX), dispatched through expr.asm's
; ev_f_ff, so they need no statement token. I1_RESIDENT gates them. PDL ($A4) and PAD
; ($A5) ride the I2_RESIDENT gate: thin wrappers over the
; C-BIOS's GTPDL/GTPAD.
I1_RESIDENT     equ     1
I2_RESIDENT     equ     1

; BASICINT_PINS: the fixed-address entries games call ($3297, $6CF3, $73AC, $73E5)
; exist only in the SHIPPING configuration: every switch `make switch-build-check`
; flips must be at its shipped value. A switch turned off removes code ahead of a pin,
; its `ds` pad grows by exactly that much, and a `jr` spanning the pin overflows. A
; switch-off build is a scaffold with no game addresses to keep, so it assembles the
; code without the pins.
BASICINT_PINS   equ     G6_RESIDENT & G7_RESIDENT & G8_RESIDENT & I1_RESIDENT & TRAPS_T3 & TRAPS_T4 & CLEARPOOL

; --- SWAP_RESIDENT: the SWAP build gate -------------------------------------
; 1 = SWAP is built. The flag guards three places that must move together: basic/sysvars.inc's SW_* cells, the
; `kwtable.inc` crunch row, and the code in `basic/missing.asm`.
SWAP_RESIDENT   equ     1
