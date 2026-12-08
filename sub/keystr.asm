; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; keystr.asm -- KEY n,"str" / KEY LIST / the function-key defaults, as a PAGE-0
; sub-ROM tenant (SUBROM_IDX_KEYSTR).
;
; Clean-room: own design. The ten default strings are a measurement, not a
; transcription: all 160 bytes of the function-key area ($F87F, stride 16,
; NUL-terminated) were PEEKed on the Philips VG-8020 and the National CF-3300
; after a cold boot. The two agree on every byte except F6 (`color 15,4,4` vs
; `color 15,4,7`); the VG-8020 value ships on both targets. Nothing here is
; derived from a disassembly or byte-copy of any reference ROM. Basis:
; basic/PROVENANCE.md.
;
; Three operations, selected by KEYARG (a page-3 cell, set by the caller):
;   0        cold boot: unpack the 160-byte image to $F87F (basic/interp.asm init)
;   1..10    KEY n,"str": copy STRSCR's [len][bytes] (at most 15) into slot n,
;            NUL-terminated, the rest of the slot cleared. The caller has
;            already staged the string (fname_expr) and checked 1..10.
;   255      KEY LIST: render the ten slots into DETOKBUF, each up to its NUL,
;            each on its own line, control bytes as blanks (measured); the
;            resident side drains the buffer with print_string.
; Page-0 clean: RAM in, RAM out; its only call is the sub-local pchar (the
; DETOKBUF appender). Clobbers everything (tenant convention).
; Evidence: scratchpad/keydef_probe.py.
FNKSTR          equ     $F87F               ; measured base
; --- the function-key line ---------------------------------------------------
; Layout as measured, read back as text (a count cannot give column positions):
;   "  color  auto   goto   list   run       "   KEY ON, the defaults
;   "  ZQZQZQ auto   goto   list   run       "   after KEY 1,"ZQZQZQ"
; Five fields at columns 2, 9, 16, 23, 30: stride 7, each six wide (`ZQZQZQ`
; fills 2..7 and `auto` still starts at 9, so column 8 is the gap).
; Row 23 is `NAMBAS + 920`: the SCREEN 0 name table is 40 bytes a row whatever
; `LINLEN` is (37 on the reference, 39 here), so stride-40 arithmetic finds the
; labels on both; a fixed absolute offset would not.
; A byte below 32 renders as a space: the slot is NUL-filled past the string
; and F5's default carries a trailing CR, and the reference shows neither as a
; glyph (no measured cell read below 32).
; Evidence: scratchpad/fnkline_probe.py.
FNK_ROW         equ     920                 ; row 23 within the name table
; SCREEN 1's row is 32 cells, measured on the VG-8020 (VPEEK of row 23 at
; $1800+23*32): `..color.auto..goto..list..run...`.
FNK_ROW32       equ     736                 ; row 23 of a 32-column name table
; The geometry follows `LINLEN`, not the mode: stride 7 / width 6 (SCREEN 0) and
; pitch 6 / width 5 (SCREEN 1) are two points of one rule. Swept on the VG-8020
; at 24 widths in both modes: the row starts at the text area's left border,
; (row - LINLEN + 1) / 2 -- 0 at WIDTH 40, 2 at 37, 10 at 20 -- and a field's
; pitch is (LINLEN + 1) / 5 with pitch-1 characters shown: 8 at 40 and 39, 7 at
; 38..36, 6 at 30/29, 5 at 25/24, 4 at 20 (`col aut got lis run`), 3 at 15,
; 2 at 10; at WIDTH 5 and 1 the row is blank.
; Evidence: scratchpad/keywidth_probe.py.
FNK_FIELDS      equ     5                   ; F1..F5 are displayed; F6..F10 are not
KEYSLOTS        equ     10
KEYSTRIDE       equ     16
KEYMAX          equ     15                  ; measured truncation

; ks_geom -- the key row for the current text mode.
;   out: HL = row 23's first name-table cell, C = the row's length (what
;        ks_blank clears, and what the border is measured against). Clobbers
;        A, DE.
ks_geom:
                ld      hl,(NAMBAS)
                ld      a,(SCRMOD)
                dec     a
                ld      de,FNK_ROW
                ld      c,40
                jr      nz,ksg_have
                ld      de,FNK_ROW32
                ld      c,32
ksg_have:
                add     hl,de
                ret

ks_blank:
                call    ks_geom             ; HL -> row 23, column 0; C = length
                ld      b,c
ksb_lp:
                ld      c,' '
                call    gfx_vram_wr
                inc     hl
                djnz    ksb_lp
                ret

; ks_paint / ks_blank: draw or erase the function-key line.
; VRAM is written through `gfx_vram_wr` (sub/graphics.asm, also a page-0
; tenant), a page-local `call`: HL = address, C = byte, clobbers A only. A
; page-0 tenant may not call the BIOS, so `WRTVRM`/`LDIRVM` are out.
ks_paint:
                ; Drawing the key line ends a pending graphic header (GRPHED := 0),
                ; as on the VG-8020, whose line goes through CHPUT (CNVCHR). DSPFNK
                ; clears it; INITXT / INIT32 / CHGMOD 0-1 / a text CLS clear it only
                ; with the line on (KEY OFF: all keep 1); ERAFNK never does.
                ; Evidence: scratchpad/CV_grphed_keyoff.out.
                xor     a
                ld      (GRPHED),a
                call    ks_blank            ; start from a clean row, so a macro
                                            ; that shortened leaves no tail
                call    ks_geom             ; HL -> row 23, column 0; C = row length
                ld      a,(LINLEN)
                ld      b,a                 ; B = LINLEN
                ld      a,c
                sub     b
                inc     a
                srl     a                   ; the left border, (row - LINLEN + 1) / 2
                ld      e,a
                ld      d,0
                add     hl,de               ; HL -> the first field
                ld      a,b
                inc     a                   ; LINLEN + 1 ...
                ld      c,-1
ksp_div:
                inc     c
                sub     5
                jr      nc,ksp_div          ; ... / 5 = the pitch, in C
                dec     c                   ; pitch - 1 = the characters shown
                ret     z                   ; pitch 1: nothing (WIDTH 5)
                ret     m                   ; pitch 0: nothing (WIDTH 1..3)
                ; FNKSWI 1 shows slots 1..5, 0 shows 6..10 (SHIFT held). The set
                ; follows the keyboard and FNKSWI is written: the VG-8020's DSPFNK shows
                ; keys 1-5 with no SHIFT held whatever FNKSWI held, and leaves it 1
                ; (docs/bios/DSPFNK.md R-K-FNKSWI). So FNKSWI := SHIFT's NEWKEY bit
                ; (row 6 bit 0, active low: 1 = up), as zb_chsns does; a page-0
                ; tenant may not call SNSMAT.
                ; Evidence: scratchpad/XFSW_run1.out.
                ld      a,(NEWKEY+6)
                and     1
                ld      (FNKSWI),a
                dec     a                   ; 1 -> 0, 0 -> $FF
                and     5*KEYSTRIDE
                add     a,low FNKSTR        ; FNKSTR+80 stays in its page
                ld      e,a
                ld      d,high FNKSTR       ; DE -> slot 1 or slot 6
                ld      a,c                 ; A = field width
                ld      b,FNK_FIELDS
ksp_field:
                push    bc                  ; C is the data byte below
                push    de                  ; [n][slot]
                push    af                  ; [n][slot][width]
                ld      b,a
ksp_char:
                ld      a,(de)
                cp      ' '
                jr      nc,ksp_put
                ld      a,' '               ; NUL or a control byte -> blank
ksp_put:
                ld      c,a
                call    gfx_vram_wr
                inc     hl
                inc     de
                djnz    ksp_char
                inc     hl                  ; the one-column gap
                pop     af                  ; A = width      [n][slot]
                pop     de                  ; DE = this slot [n]
                push    hl                  ; DE = the next slot: a fixed stride,
                ld      hl,KEYSTRIDE        ; so the field width never enters it
                add     hl,de
                ex      de,hl
                pop     hl
                pop     bc
                djnz    ksp_field
                ret

keystr_tenant:
                ; The KEY-bar PAINT and BLANK are dispatched first: they write VRAM only,
                ; nothing drains the window after them, and they are reachable from an
                ; expression (INKEY$, read_line -> zb_chsns). db_begin ahead of them
                ; would write the render window, which lives in BUF, over a LINE INPUT
                ; answer being typed.
                ld      a,(KEYARG)
                cp      KEYOP_FNKPAINT
                jr      z,ks_paint   ; tail-jump into the paint
                cp      KEYOP_FNKBLANK
                jr      z,ks_blank
                ; Every other op leaves DETOKBUF printable for the resident drain: LIST
                ; fills it, the others leave it empty (a lone NUL), so main's key_drain
                ; (basic/screen.asm) can drain unconditionally.
                push    af
                call    db_begin            ; the window; DB_SKIP is the
                                            ; resident loop's (KEY LIST re-runs)
                ld      (de),a              ; A = 0: an empty window until an op writes
                pop     af
                or      a
                jr      z,ks_defaults
                cp      255
                jr      z,ks_list
                ; --- KEY n,"str": slot address = FNKSTR + 16*(n-1) --------------
                dec     a
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,hl               ; HL = 16*(n-1)
                ld      de,FNKSTR
                add     hl,de               ; HL = the slot
                push    hl
                ld      b,KEYSTRIDE         ; clear the whole slot first, so a
                xor     a                   ; shorter string leaves no tail behind
ks_clr:         ld      (hl),a
                inc     hl
                djnz    ks_clr
                pop     de                  ; DE = the slot
                ld      hl,STRSCR
                ld      a,(hl)              ; A = staged length
                inc     hl                  ; HL -> the bytes
                or      a
                jr      z,ks_stored         ; empty string: the slot is already clear
                cp      KEYMAX+1
                jr      c,ks_len
                ld      a,KEYMAX            ; truncate to 15 (measured)
ks_len:         ld      c,a
                ld      b,0
                ldir
ks_stored:      ; with the line on in a text mode the references
                ; repaint it the moment a definition changes: key_repaint's own two
                ; tests, then the KEY ON paint.
                ld      a,(CNSDFG)
                or      a
                ret     z
                ld      a,(SCRMOD)
                cp      2
                ret     nc
                jp      ks_paint
ks_defaults:    ; --- cold boot: the measured image, unpacked to all 160 bytes -
                ; keystr_image holds each slot only up to its first NUL; every slot is
                ; padded to KEYSTRIDE with NULs here.
                ld      hl,keystr_image
                ld      de,FNKSTR
ksd_lp:         ld      a,(hl)
                ld      (de),a
                inc     de
                or      a
                jr      z,ksd_pad
                inc     hl                  ; a string byte: on to the next
                jr      ksd_lp
ksd_pad:        ld      a,e                 ; a NUL: HL stays ON it, so the rest of
                xor     low FNKSTR          ; the slot fills with NULs from it
                and     KEYSTRIDE-1
                jr      nz,ksd_lp
                inc     hl                  ; slot full: the next string
                ld      a,e
                cp      low (FNKSTR+KEYSLOTS*KEYSTRIDE)
                jr      nz,ksd_lp
                ret
ks_list:        ; --- KEY LIST: ten lines into DETOKBUF; the resident stub drains --
                ; `pchar` here is sub/detok.asm's sub-local re-bind that appends to
                ; DETOKBUF: the resident pchar is outside the resident ABI and the BIOS
                ; is switched out under a page-0 tenant, so a buffer is the only sink.
                ; Control bytes print as blanks (measured): the references show F10's
                ; leading $0C as a space and F5/F8/F9's CR and $1E as nothing visible,
                ; which CHPUT would not do ($0C clears the screen).
                ld      hl,FNKSTR
                ld      b,KEYSLOTS
ks_line:        push    bc
                push    hl
ks_ch:          ld      a,(hl)
                or      a
                jr      z,ks_eol
                cp      $20
                jr      nc,ks_out
                ld      a,' '
ks_out:         call    pchar               ; append to DETOKBUF (preserves regs)
                inc     hl
                jr      ks_ch
ks_eol:         ld      a,13
                call    pchar
                ld      a,10
                call    pchar
                pop     hl
                ld      de,KEYSTRIDE
                add     hl,de
                pop     bc
                djnz    ks_line
                ld      hl,(DB_CUR)
                ld      (hl),0              ; terminate for the resident drain
                ret

; --- the measured image (VG-8020) ---------------------------------------------
; Packed: each slot's bytes up to and including its first NUL (the measured
; slots are NUL-filled from there to 16); ks_defaults pads them back out. A
; string must stay <= 15 bytes so its NUL lands inside its own slot.
keystr_image:
                db      $63,$6F,$6C,$6F,$72,$20,$00                                ; F1
                db      $61,$75,$74,$6F,$20,$00                                    ; F2
                db      $67,$6F,$74,$6F,$20,$00                                    ; F3
                db      $6C,$69,$73,$74,$20,$00                                    ; F4
                db      $72,$75,$6E,$0D,$00                                        ; F5
                db      $63,$6F,$6C,$6F,$72,$20,$31,$35,$2C,$34,$2C,$34,$0D,$00    ; F6
                db      $63,$6C,$6F,$61,$64,$22,$00                                ; F7
                db      $63,$6F,$6E,$74,$0D,$00                                    ; F8
                db      $6C,$69,$73,$74,$2E,$0D,$1E,$1E,$00                        ; F9
                db      $0C,$72,$75,$6E,$0D,$00                                    ; F10
