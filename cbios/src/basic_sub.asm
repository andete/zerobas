; The BASIC statements in the sub-ROM of MSX2 and up: COLOR, SCREEN, WIDTH
;
; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; CLEAN-ROOM: own code. What the statements accept and change, and how they are entered, was measured on three machines
; (evidence/scrstmt2_probe.out, evidence/subentry_probe.out); the entries' addresses and the work area are published.
;
; Included by sub.asm in a build with a BASIC (MERGED_BASIC). The BASIC in the main ROM enters a statement with EXTROM:
;   in   HL = the text, on the first character behind the statement's word; A and F as CHRGTR left them: A = that character,
;        Z = the statement ends there
;   out  HL = the text behind what was used. BASIC refuses anything but the statement's end there.
; Arguments are worked out by the main ROM's BASIC, at MS-BASIC's own addresses, so this ROM fits any BASIC that has them.
; A refusal is raised there as well and does not come back.

BAS_CHRGTR:     equ     $4666           ; HL to the next character: A, and Z at the statement's end
BAS_ERROR:      equ     $406F           ; raises error E
BAS_GETBYT:     equ     $521C           ; the expression at HL: A = E = a byte; F as CHRGTR's behind it

BAS_EQUAL:      equ     $EF             ; tokens
BAS_NEW:        equ     $94
BAS_RESTORE:    equ     $8C

; Calls IX in the main ROM with the main ROM in page 0 too, through the work area's clprim (slot.asm).
; Registers: AF' ; the rest is the routine's
bas_next:
                ld      ix,BAS_CHRGTR
                jr      bas_main
bas_byte:
                ld      ix,BAS_GETBYT
bas_main:
                ex      af,af'
                in      a,(PSL_STAT)
                push    af                      ; clprim puts this back
                and     $FC                     ; page 0: slot 0
                jp      clprim

bas_comma:                                      ; a comma has to be at HL
                ld      a,(hl)
                cp      ','
                ret     z
bas_syntax:
                ld      e,2
                db      $01                     ; LD BC,nn: skips the next LD E
bas_illegal:
                ld      e,5
                db      $01
bas_missing:
                ld      e,24
                ld      ix,BAS_ERROR
                jr      bas_main

;-------------------------------------
; $0155 COLOR
; COLOR [text][,[background][,border]]: the colours change together, when all are good; without a comma or the end behind
; one, nothing changes. COLOR alone, COLOR=NEW: the standard palette. COLOR=RESTORE: the palette from its copy in VRAM.
; COLOR=(colour[,[red][,[green][,blue]]]): what is left out stays.
bas_color:
                jp      z,iniplt
                cp      BAS_EQUAL
                jr      z,bas_palette
                ld      de,(FORCLR)
                push    de                      ; [the background, the text colour]
                cp      ','
                jr      z,bas_color_back
                call    bas_colour
                pop     bc
                ld      c,e
                push    bc
                jr      z,bas_color_set
                call    bas_comma
bas_color_back:
                call    bas_next
                jr      z,bas_missing
                cp      ','
                jr      z,bas_color_border
                call    bas_colour
                pop     bc
                ld      b,e
                push    bc
                jr      z,bas_color_set
                call    bas_comma
bas_color_border:
                call    bas_next
                jr      z,bas_missing
                call    bas_border
                ld      a,e
                ld      (BDRCLR),a
bas_color_set:
                pop     de
                ld      (FORCLR),de
                ld      a,e
                ld      (ATRBYT),a
                push    hl
                call    chgclr
                pop     hl
                ret

; A colour: E, and F as it came from bas_byte. SCREEN 8 takes 0-255. SCREEN 6 takes 0-31 and has four colours; two dots
; next to each other have a colour each, so the number is there twice. The others take 0-15.
bas_colour:
                call    bas_byte
bas_colour_value:
                push    af
                ld      a,(SCRMOD)
                cp      8
                jr      z,bas_colour_good
                cp      6
                ld      a,e
                jr      z,bas_colour_sc6
                cp      16
                jr      nc,bas_illegal
bas_colour_good:
                pop     af
                ret
bas_colour_sc6:
                cp      32
                jr      nc,bas_illegal
                and     3
                ld      e,a
                add     a,a
                add     a,a
                add     a,e
                ld      e,a
                jr      bas_colour_good

; The border: as a colour, but in SCREEN 6 16-31 are the two dots' own colours.
bas_border:
                call    bas_byte
                sub     16
                cp      16
                jr      nc,bas_colour_value
                ld      d,a
                ld      a,(SCRMOD)
                cp      6
                jr      nz,bas_colour_value
                ld      e,d
                ret

bas_palette:
                call    bas_next
                cp      '('
                jr      z,bas_palette_one
                cp      BAS_NEW
                jr      z,bas_palette_new
                cp      BAS_RESTORE
                jp      nz,bas_syntax
                call    bas_next
                jp      rstplt
bas_palette_new:
                call    bas_next
                jp      iniplt
bas_palette_one:
                call    bas_next
                call    bas_byte
                cp      16
                jp      nc,bas_illegal
                push    af                      ; [the colour]
                call    getplt                  ; B = red and blue, C = green, as they are
                push    bc
                call    bas_comma
                call    bas_next
                cp      ','
                jr      z,bas_palette_green
                call    bas_rgb
                rlca
                rlca
                rlca
                rlca
                pop     bc
                xor     b
                and     $F0
                xor     b
                ld      b,a
                push    bc
                ld      a,(hl)
                cp      ')'
                jr      z,bas_palette_set
                call    bas_comma
bas_palette_green:
                call    bas_next
                cp      ','
                jr      z,bas_palette_blue
                call    bas_rgb
                pop     bc
                ld      c,e
                push    bc
                ld      a,(hl)
                cp      ')'
                jr      z,bas_palette_set
                call    bas_comma
bas_palette_blue:
                call    bas_next
                call    bas_rgb
                pop     bc
                xor     b
                and     $0F
                xor     b
                ld      b,a
                push    bc
                ld      a,(hl)
                cp      ')'
                jp      nz,bas_syntax
bas_palette_set:
                call    bas_next
                pop     bc
                pop     de                      ; D = the colour
                ld      e,c
                ld      a,b
                jp      setplt
bas_rgb:                                        ; A = E = 0-7
                call    bas_byte
                cp      8
                ret     c
bas_illegal_far:
                jp      bas_illegal

;-------------------------------------
; $0159 SCREEN
; SCREEN [mode][,[sprite size][,[key click][,[tape speed][,[printer][,interlace]]]]]: each is done before the next is read.
bas_screen:
                jp      z,bas_missing
                cp      ','
                jr      z,bas_screen_sprite
                call    bas_byte
                cp      9
                jr      nc,bas_illegal_far
                push    hl
                call    chgmdp
                ei
                ld      a,(LINLEN)
                ld      b,a
                call    set_clmlst
                pop     hl
                call    bas_more
bas_screen_sprite:
                call    bas_argument
                jr      z,bas_screen_click
                cp      4
                jr      nc,bas_illegal_far
                ld      bc,(RG1SAV - 1)
                xor     b
                and     3
                xor     b
                ld      b,a
                ld      c,1
                call    wrtvdp
                call    bas_more
bas_screen_click:
                call    bas_argument
                jr      z,bas_screen_tape
                ld      (CLIKSW),a
                call    bas_more
bas_screen_tape:
                call    bas_argument
                jr      z,bas_screen_printer
                dec     a
                cp      2
                jr      nc,bas_illegal_far
                push    hl
                ld      hl,CS120
                or      a
                jr      z,bas_screen_speed
                ld      hl,CS240
bas_screen_speed:
                ld      de,LOW_
                ld      bc,5
                ldir
                pop     hl
                call    bas_more
bas_screen_printer:
                call    bas_argument
                jr      z,bas_screen_interlace
                ld      (NTMSXP),a
                call    bas_more
bas_screen_interlace:
                call    bas_argument
                jp      z,bas_syntax
                cp      4
                jr      nc,bas_illegal_far
                ld      b,0
                rrca
                jr      nc,bas_screen_pages
                set     3,b                     ; interlace
bas_screen_pages:
                rrca
                jr      nc,bas_screen_r9
                set     2,b                     ; the even and odd page in turn
bas_screen_r9:
                ld      a,(RG8SAV + 9 - 8)
                and     $F3
                or      b
                ld      b,a
                ld      c,9
                jp      wrtvdp

; Behind an argument: back to BASIC unless there is a comma.
bas_more:
                ld      a,(hl)
                cp      ','
                ret     z
                pop     de
                ret

; Behind the comma at HL: Z = another comma, the argument is left out. Else A = the argument, NZ.
bas_argument:
                call    bas_next
                jp      z,bas_missing
                cp      ','
                ret     z
                call    bas_byte
                inc     e
                dec     e
                ret     nz
                inc     e                       ; NZ for 0 too
                ret

;-------------------------------------
; $015D WIDTHS
; Input    : A = E - the width
; Remark   : Nothing happens when it is the width already. Up to 40 a drawing stays; above, the screen becomes SCREEN 0.
;            The palette becomes the standard one with SCREEN 0 or between 40 and 80 columns.
bas_width:
                ld      e,a
                ld      a,(SCRMOD)
                ld      d,a
                dec     a
                ld      bc,LINL40
                ld      a,80
                jr      nz,bas_width_max
                inc     bc                      ; LINL32
                ld      a,32
bas_width_max:
                cp      e
                jp      c,bas_illegal
                ld      a,e
                or      a
                jp      z,bas_illegal
                ld      a,(LINLEN)
                cp      e
                ret     z
                push    hl                      ; [the text]
                sub     41
                ld      l,a                     ; bit 7: up to 40 columns until now
                ld      a,e
                ld      (LINLEN),a
                ld      (bc),a
                sub     41
                xor     l
                ld      l,a                     ; bit 7: 40 to 80 columns or back
                xor     a
                ld      (TTYPOS),a
                ld      a,d
                cp      2
                jr      c,bas_width_text
                ld      a,e
                cp      41
                jr      c,bas_width_done
                ld      d,0
                ld      l,$80
bas_width_text:
                push    hl
                ld      a,d
                call    chgmod
                ei
                pop     hl
                bit     7,l
                call    nz,iniplt               ; the palette's copy in VRAM is at another place
bas_width_done:
                pop     hl
                ld      a,(LINLEN)
                ld      b,a
                jp      set_clmlst
