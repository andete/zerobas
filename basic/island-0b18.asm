; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-0b18.asm -- island 3: BASIC code in C-BIOS's padding before its ISR tail pin at $0D01.
; CLEAN-ROOM: original code, placed in C-BIOS's padding (see basic/islands.asm).

    IF $ > $0B18
                db      CBIOS_CODE_RUNS_PAST_THE_ISLAND_START_0B18
    ENDIF
                ds      $0B18 - $          ; the island's start: the addresses the layout was measured on

; C-BIOS src/main.asm pads `ds $0D01 - $` from the end of debug.asm up to its
; pinned compat ISR-exit tail at $0D01 ("Hacker" jumps to $0D02, Star Force calls
; $0D0E). The island starts at $0B18, where the layout was measured; C-BIOS's code
; ends below it.
; The tenants are CODE: bios_setc (SETC, $0120) and the entries below, reached
; only through their page-0 vectors; they call sc_cell / sc_wpat in the low
; region and WRTVRM. Page 0 is C-BIOS's slot, as the low region is, so nothing
; pages between them.
; The pad is C-BIOS's deliberate "wrong jumper" slide (src/main.asm, "put RET
; instruction there"): with the island filled, only a stray jump into the bytes
; after the table still slides to the RET at $0D01. No published contract names those addresses.

bios_setc:
                push    hl
                push    bc
                push    de
                call    sc_cell
                ld      a,(ATRBYT)
                ld      e,a
                ld      a,(CMASK)
                ld      d,a
                ld      a,(SCRMOD)
                cp      2                   ; blocks in every mode but SCREEN 2 -- SCREEN 0 / 1
                ; Evidence: evidence/AE_gcsc01_b.out.
                jr      nz,bsc_s3           ; as SCREEN 3 on the VG-8020
                ld      a,c
                and     $0F
                cp      e
                ld      a,d
                jr      nz,bsc_nbg
                cpl                         ; ATRBYT is the background: the bit cleared
                and     b
                jr      bsc_pat
bsc_nbg:
                or      b                   ; A: the bit set
                push    af
                ld      a,e
                rlca
                rlca
                rlca
                rlca
                xor     c
                and     $F0                 ; Z: ATRBYT's low nibble is the foreground
                jr      z,bsc_fg
                pop     af
                inc     a
                jr      nz,bsc_set          ; another bit of the byte is clear
                ld      a,d                 ; the byte's last clear bit: it stays clear and
                cpl                         ; ATRBYT goes into the background
                and     b
                call    sc_wpat
                ld      a,c
                and     $F0
                or      e                   ; ATRBYT ORed in whole ($1A over $E_ gives $FA)
                jr      bsc_col
bsc_set:
                dec     a
                call    sc_wpat
                ld      a,c
                and     $0F
                ld      c,a
                ld      a,e
                rlca
                rlca
                rlca
                rlca
                and     $F0
                or      c                   ; ATRBYT the foreground
bsc_col:
                call    WRTVRM              ; the colour byte, at CLOC XOR $2000; AF kept
                jr      bsc_out
bsc_fg:
                pop     af
bsc_pat:
                call    sc_wpat             ; the pattern byte alone: A = it, F its S / Z / P/V
                or      a
                push    af
                pop     de
                ld      a,e
                and     $C4
                ld      e,a
                push    de
                pop     af
                jr      bsc_out
bsc_s3:
                bit     7,d
                jr      z,bsc_lo
                ld      a,e                 ; the high nibble: (ATRBYT x 16) AND $F0
                rlca
                rlca
                rlca
                rlca
                and     $F0
                ld      e,a
                ld      a,b
                and     $0F
                or      e
                jr      bsc_s3w
bsc_lo:
                ld      a,b                 ; the low nibble: ATRBYT ORed in whole
                and     $F0
                or      e
bsc_s3w:
                call    sc_wpat             ; F: the OR flags (AF kept)
bsc_out:
                pop     de
                pop     bc
                pop     hl
                ret

; GRPPRT ($008D) as the VG-8020 (docs/bios/GRPPRT.md), built on the BIOS's own
; graphics cursor calls (MAPXYC to the position, TDOWNC to move down).
BGP_RIGHTC      equ     $00FC
BGP_TDOWNC      equ     $010B
BGP_MAPXYC      equ     $0111

; sub_isr_main -- the sub ROM's page-0 interrupt target (sub_isr in sub/sub.asm),
; reached through CLPRIM with main's page 0 mapped: the real ISR, then DI, so
; CLPRIM's switch back to the sub ROM runs with interrupts off (the ISR ends
; EI / RET).
sub_isr_main:
                call    $0038
                di
                ret


; Two self-contained page-0 files, each entered by `call` only and ending in a
; transfer, so nothing falls into or out of them.
                include "basic/edscreen.asm"
                include "basic/varfind.asm"
    IF $ > $0D01
                db      ISLAND3_OVERRAN_0D01__IT_WOULD_OVERWRITE_CBIOS
    ENDIF
