; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XNVMAIN -- docs/msx2/main/NRDVRM.md, NWRVRM.md: where the main ROM's NRDVRM ($0174) and NWRVRM ($0177) go in VRAM:
; xnvram.asm's cases, that is every mode, SCREEN 0 with 40 and 80 columns, six ACPAGEs, four addresses.
; The loops: entries (read, write), modes, ACPAGE $00 $01 $02 $03 $05 $FF, HL $0000 $1234 $C123 $FFFF. Each call has
; A $5C, F $D7, interrupts off, R#14 at $05 before it, its copy $00.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case an 8-byte record from +3:
;   +0 R#14, +1 the VDP's VRAM address (14 bits, word), both by the debugger, +3 A for the writes (0 for the reads),
;   +4 F for the writes, +5 changed: bit 0 BC, 1 DE, 2 HL, bit 7 IFF2 (read twice), +6 R#14's copy, +7 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xnvmain.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen F20
; @vdpfull E8F0 E900
; @timeout 180

CHGMOD  equ     $005F
EXTROM  equ     $015F
LINL40  equ     $F3AE
ACPAGE  equ     $FAF6
RG14SAV equ     $FFED
DONE    equ     $C000
CAP     equ     $C001
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
entp    equ     $E906
modep   equ     $E908
pagep   equ     $E90A
addrp   equ     $E90C
rAF     equ     $E90E
rKEEP   equ     $E910
SNAPB   equ     $E940

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $28E0
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, entries
                ld      (entp), hl
l_entry:
                ld      hl, modes
                ld      (modep), hl
l_mode:
                ld      hl, (modep)
                ld      a, (hl)
                inc     hl
                ld      (LINL40), a
                ld      a, (hl)
                call    CHGMOD
                ld      hl, pages
                ld      (pagep), hl
l_page:
                ld      hl, addrs
                ld      (addrp), hl
l_addr:
                di
                ld      a, 5
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                xor     a
                ld      (RG14SAV), a
                ld      hl, (pagep)
                ld      a, (hl)
                ld      (ACPAGE), a
                ld      hl, c_back
                push    hl
                ld      hl, (entp)
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                push    de
                inc     hl
                ld      a, (hl)                 ; 1: through EXTROM
                or      a
                jr      z, c_main
                pop     ix
                ld      hl, EXTROM
                push    hl
c_main:
                ld      hl, $5CD7
                push    hl
                pop     af
                ex      af, af'
                ld      hl, (addrp)
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a
                ld      bc, $B1C2
                ld      de, $D1E2
                ex      af, af'
                ret                             ; the call; it returns to c_back
c_back:
                push    af
                push    hl
                push    de
                push    bc
                ld      a, i
                jp      pe, c_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, c_on
                xor     a
                jr      c_iff
c_on:
                ld      a, $80
c_iff:
                di
                ld      (rKEEP), a
                ld      hl, SNAPB               ; before anything else touches the VDP
                ld      (SNAPP), hl
                call    SNAPFN
                pop     de
                ld      hl, $B1C2
                ld      a, 1
                call    keep
                pop     de
                ld      hl, $D1E2
                ld      a, 2
                call    keep
                pop     de
                ld      hl, (addrp)
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a
                ld      a, 4
                call    keep
                pop     hl
                ld      (rAF), hl
                ld      de, (ptr)
                ld      a, (SNAPB+14)
                ld      (de), a
                inc     de
                ld      hl, SNAPB+80
                ldi
                ldi
                ld      hl, (entp)
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)                 ; $FF for a write, 0 for a read
                ld      b, a
                ld      a, (rAF+1)
                and     b
                ld      (de), a
                inc     de
                ld      a, (rAF)
                and     b
                ld      (de), a
                inc     de
                ld      a, (rKEEP)
                ld      (de), a
                inc     de
                ld      a, (RG14SAV)
                ld      (de), a
                inc     de
                ld      a, $5E
                ld      (de), a
                inc     de
                ld      (ptr), de
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
                ld      hl, (addrp)
                inc     hl
                inc     hl
                ld      (addrp), hl
                ld      de, addrs_end
                or      a
                sbc     hl, de
                jp      nz, l_addr
                ld      hl, (pagep)
                inc     hl
                ld      (pagep), hl
                ld      de, pages_end
                or      a
                sbc     hl, de
                jp      nz, l_page
                xor     a
                ld      (ACPAGE), a
                ld      hl, (modep)
                inc     hl
                inc     hl
                ld      (modep), hl
                ld      de, modes_end
                or      a
                sbc     hl, de
                jp      nz, l_mode
                ld      hl, (entp)
                ld      de, 4
                add     hl, de
                ld      (entp), hl
                ld      de, entries_end
                or      a
                sbc     hl, de
                jp      nz, l_entry
                ld      a, 40
                ld      (LINL40), a
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                xor     a
                call    CHGMOD
                ei
fin:
                jr      fin

; sets the bits A in rKEEP if DE is not HL
keep:
                or      a
                sbc     hl, de
                ret     z
                ld      hl, rKEEP
                or      (hl)
                ld      (hl), a
                ret

entries:                                        ; entry, 1: the sub-ROM's, the mask of A and F
                dw      $0174
                db      0, 0
                dw      $0177
                db      0, $FF
entries_end:
modes:                                          ; LINL40, the mode
                db      40, 0, 80, 0
                db      40, 1
                db      40, 2
                db      40, 3
                db      40, 4
                db      40, 5
                db      40, 6
                db      40, 7
                db      40, 8
modes_end:
pages:          db      0, 1, 2, 3, 5, $FF
pages_end:
addrs:          dw      $0000, $1234, $C123, $FFFF
addrs_end:

                ds      $8000 - $, $FF
