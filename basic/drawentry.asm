; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/cartentry_probe.out (the addresses called with registers of our own, and
; the picture they leave). No disassembly.
;
; drawentry.asm -- the drawing routines that programs made from BASIC call at their addresses in the BASIC ROM. The colour is in
; ATRBYT, a point in BC (x) and DE (y), and LINE's other point in GXPOS and GYPOS. HL, BC and DE are kept.

; PSET. BC and DE come back as SCALXY leaves them.
; ms_clsall: MS-BASIC's close-all ($6C1C jumps here): every open file written and closed, then PTRFIL := 0,
; HL kept. A disk ROM calls it through CALBAS: the NMS 1200's BINL, our CALL SYSTEM before MSX-DOS takes over.
; Evidence: evidence/AE_clsall.out (both references: the file closed, its data on the disk).
ms_clsall:
                call    cls_all
                jp      out_nofile          ; PTRFIL := 0, without H.FINP, as on the references

                ds      $57F5 - $, $00
gr_dot:
                push    hl
                call    GR_SCALXY           ; C-flag set iff it is on the screen
                jr      nc,gr_dot_off
                call    GR_MAPXYC
                call    GR_SETC
gr_dot_off:
                pop     hl
                ret

; LINE ,,BF
; The colour's byte at HL: the bits in C stay, those in B are set. Then the text's cursor comes from below the return address
; and the place goes there. Out: Z iff a comma follows, HL on it.
psp_merge:
                call    RDVRM
                and     c
                or      b
                call    WRTVRM
                ex      de,hl
                pop     bc
                pop     hl
                push    de
                push    bc
                ld      a,(hl)
                cp      ','
                ret

; --- ex_on: ON <expr> GOTO/GOSUB <line>[,<line>...] -------------------------
; Evaluates expr (1-based index N). Finds the Nth branch target in the
; comma-separated $0E list and branches (GOTO) or calls (GOSUB) to it.
; N=0 or N > count of targets falls through to the next statement.
; Source: public MSX-BASIC language reference (ON...GOTO/GOSUB semantics).
ex_on:
                cp      ERROR_TOKEN         ; ON ERROR GOTO / GOTO 0
                jp      z,ex_on_error       ; (not an <expr> ON...GOTO/GOSUB list)
                call    ms_ongotp
                jp      c,ex_on_expr
                ld      a,b                 ; B = how many lines its list may have, C = where in TRPTBL the first goes
                add     a,a
                add     a,b
                add     a,low (ZTRAP+1)
                ld      b,c
                ld      c,a
; ON KEY / STRIG / STOP / SPRITE / INTERVAL GOSUB: each line goes into its event's entry of TRPTBL, and an empty place
; in the list clears one.
; Evidence: docs/spec-traps-t3-key.md, docs/spec-traps-t2-strig.md.
                rst     $10
                rst     $08
                db      GOSUB_TOKEN
one_lp:
                dec     hl
                rst     $10
                push    bc
                ld      de,0
                call    is_lref
                jr      nz,one_put
                call    lref_bc
                push    hl
                call    goto_find
                ex      de,hl
                pop     hl
one_put:
                pop     bc
                push    hl
                ld      h,high ZTRAP
                ld      l,c
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                inc     hl
                ld      c,l
                pop     hl
                call    skip_comma
                ret     nz
                djnz    one_lp
                jp      err_syntax          ; one line too many

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
SCREEN_PART     defl    1
                include "basic/screenmsx1.asm"
CIRCLE_PART     defl    6
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    30
                include "basic/mcl.asm"
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ENDIF
                ds      $58C1 - $, $00
                ld      a,2
                jr      de_line
; LINE
; ext_ask -- each ROM with a DEVICE word, in slot order: is the name in PROCNM yours? CF = 1: A = the block's value.
ext_ask:
                ld      hl,SLTATR
exk_lp:
                bit     6,(hl)
                jr      z,exk_next
                push    hl
                ld      a,6
                call    slt_word
                ld      a,$FF
                call    CALSLT
                ei
                pop     hl
                jr      c,exk_next
                and     3
                ld      (DEVICE),a
                ld      e,a
                ld      a,l
                sub     low SLTATR
                add     a,a
                add     a,a
                add     a,e
                scf
                ret
exk_next:
                inc     hl
                ld      a,l
                cp      low (SLTATR + 64)
                jr      nz,exk_lp
                ret                         ; CF = 0

evnf_not:
; NOT where an operand of another operator begins: `2*NOT 0`, `2+NOT 0=0`, `-NOT 0=1`. The VG-8020
; takes NOT there as at an expression's start (over a whole comparison-level expression) and its
; result is the operand: -2, 2, 1.
; Evidence: evidence/KOP_run1.out.
                inc     hl                  ; past NOT
                call    evnf_rel            ; DE / FAC = the comparison-level operand
                call    get_int16_checked   ; -> int16 (else Overflow), FACTYP 2
                call    neg_de              ; NOT x = -x - 1
                dec     de
                ret

                ds      $58FC - $, $00
                xor     a
                jr      de_line
; LINE ,,B
lg_and:         and     e
                ret

; --- sub_first ---------------------------------------------------------------
; The key scan on (SCNCNT := 1). interp.asm calls it just before the boot scan runs the cartridges' INITs.
; Evidence: probes/bios/biosl/b5sound.asm.
sub_first:
                ld      a,1                 ; key scan on from here
                ld      (SCNCNT),a
                ld      a,$F1               ; TRGFLG idle (triggers and space released), as
                ld      ($F3E8),a           ; the VG-8020 has it when a cartridge starts (its
                                            ; boot has scanned by then; ours scans from
                                            ; here; docs/bios/INITIO.md case XI 1)
                ld      a,11                ; PSG R11 = $0B, as the VG-8020 has it when a
                out     ($A0),a             ; cartridge starts; its GICINI does not write
                out     ($A1),a             ; R11, so it is set once, at boot. Register
                                            ; and value are both 11. No PSG writer runs
                                            ; from the interrupt yet.
                ret

                ds      $5912 - $, $00
                ld      a,1
de_line:
                push    hl
                push    bc
                push    de
    IF DEFINED MSX2_BASIC
                ld      l,a
                ld      a,(SCRMOD)
                cp      5
                ld      a,l
                jr      c,de_dots
                ld      ix,$0085            ; the sub-ROM's DOGRPH
                or      a
                jr      z,de_sub
                ld      ix,$00C9            ; NVBXLN
                dec     a
                jr      z,de_sub
                ld      ix,$00CD            ; NVBXFL
de_sub:
                call    $015F               ; EXTROM
                jr      de_done
de_dots:
    ENDIF
                push    af
                call    gr_screen
                push    de
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    gr_screen
                pop     hl
                ex      de,hl
                pop     af
                call    gr_draw
de_done:
                pop     de
                pop     bc
                pop     hl
                ret

; PAINT, the border's colour in BDRATR.
; Evidence: evidence/uplus_probe.py@75c35e018.
ev_f_neg:
                inc     hl
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                push    hl
                ld      bc,fn_back
                push    bc                  ; HL comes back there
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                rst     $28
                jp      z,err_type
                jp      p,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)

; MAXFILES = n
ex_maxfiles:
                rst     $08
                db      FILES_TOKEN
                rst     $08
                db      EQ_TOKEN
                call    eval_byte_arg
                cp      FCH_CEIL+1
                jp      nc,err_illegal
                call    stmt_must_end
                push    de
                ld      (TEMP),hl           ; the stack goes
                call    fch_clear
                pop     de
                ld      a,e
                call    ms_maxf
                call    clear_2
                ld      hl,(TEMP)
                jp      clr_restart

; --- ex_ff_stmt: the `$FF <selector>` statement fork ---
; A statement that starts with a two-byte function token: STRIG arms the STRIG trap, MID$ is the
; string-assignment form, INTERVAL is a compound of two. Anything else is a Syntax error, and so is a
; token that starts no statement (`THEN`, `=`). In: HL on the token, C = it. All go on with HL right
; behind the selector: the `(` of STRIG and MID$ must stand there, with no blank between.
ex_ff_stmt:
                inc     c
                jp      nz,err_syntax
                inc     hl                  ; -> the selector byte
                ld      a,(hl)
                inc     hl
                cp      STRIG_TOKEN         ; STRIG(n) ON|OFF|STOP
                jp      z,ex_strig_stmt
                cp      MIDD_TOKEN          ; MID$(v$,n[,m]) = x$
                jp      z,ex_mid_stmt
                call    iv_match            ; INTERVAL ON|OFF|STOP
                jp      z,ex_interval
                jp      ff_ext              ; basic/expr.asm

                include "basic/screen.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    47
                include "basic/mcl.asm"
    ENDIF
                ds      $59E3 - $, $00
                ld      a,(BRDATR)
                jp      paint_at

; CIRCLE, DE = the radius, the centre in GRPACX and GRPACY; HL = the text behind the radius, and it comes back behind what was read.
; file_close0 -- the prompt closes file 0 when it is still open, as the references do after the error's text. A file that was
; being written is closed as a random one (mode 4): what is in its record goes to the disk, no Ctrl-Z behind it. When that is an
; error too (a full disk), the second time only marks it closed.
; Evidence: evidence/saveerr_probe.out.
file_close0:
                xor     a
                call    ms_blk
                ret     z
                sub     4
                jr      z,fc0_mark
                cp      $FE                 ; 2, less the 4
                jr      nz,fc0_close        ; one that is read
                ld      (hl),4
fc0_close:
                xor     a
                jp      fch_do_close_ch
fc0_mark:
                ld      (hl),a
                ret

; --- ex_next: NEXT [<variable>[,<variable>]...] ----------------------------------
; A loop is found by the address of its variable, so an array element matches none, though
; its subscript is worked out: `NEXT A(99)` is Subscript out of range. A variable that does
; not exist is made, as any other target. The search goes up from SAVSTK, the newest frame,
; as long as the frames are FORs: the innermost GOSUB ends it. The loops inside the one found are closed; if none is, all stay.
; `NEXT B,A` is `NEXT B : NEXT A`; the comma is read only when B's loop has ended.
ex_next:
                jr      nz,nx_item
                call    nx_first            ; no variable: the newest loop
                jr      nx_have
nx_comma:
                dec     hl
                rst     $10
                ld      de,0                ; `NEXT B,`: matches none
                jr      z,nx_find
nx_item:
                call    ptr_named           ; DE = the variable's value
nx_find:                                    ; DE = the variable's value, HL = the cursor
                call    nx_first
nx_scan:
                push    hl
                call    pu_deref_body       ; the address of its variable's value
                rst     $20
                pop     hl
                jr      z,nx_found
                ld      bc,FOR_FRAME
                add     hl,bc
                call    nx_more
                jr      nx_scan

; nx_first: the cursor HL waits in TEMP, as on the references; HL = the newest frame, checked as nx_more does. Keeps BC, DE.
; nx_more: back if a FOR frame is at HL, else NEXT without FOR. Keeps BC, DE, HL.
nx_first:
                ld      (TEMP),hl
                ld      hl,(SAVSTK)
nx_more:
                ld      a,(hl)
                cp      FOR_TOKEN
                ret     z
                ld      a,1
                jp      raise_error

; HL = the frame. Its fields are read in their order.
nx_found:
                ld      (SAVSTK),hl
nx_have:
                ld      (hl),0              ; while the variable is counted on, the frame is no loop: after an Overflow the originals find
                inc     hl                  ; neither it nor what is under it, though it keeps its space
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the variable's value
                inc     hl
                ld      b,(hl)              ; B = what ends the loop
                inc     hl
                ld      a,(hl)              ; A = the type
                inc     hl
                push    bc                  ; [what ends it]
                cp      2
                jr      nz,nx_real
                ld      bc,FOR_INT
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the step
                inc     hl
                push    hl                  ; [the limit]
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl
                or      a
                adc     hl,bc
                jp      pe,err_overflow     ; past the integers: nothing is stored
                ex      de,hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                pop     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the limit
                inc     hl
                push    hl                  ; [the line]
                ex      de,hl
                ld      d,b
                ld      e,c
                call    cmp16_bits
                jr      nx_test
nx_real:
                push    af
                push    de
                call    ld_arg              ; ARG := the step
                pop     de
                pop     af
                push    hl                  ; [the limit]
                push    af
                push    de
                ex      de,hl
                ld      bc,DAC
                call    opd_dbl             ; DAC := the variable
                call    fp_add
                pop     de
                pop     af
                push    af
                push    de
                cp      8
                jr      z,nx_put
                ld      hl,DAC              ; a single: the digits past the sixth are cut off, not rounded, as on the originals
                call    dbl_tail
nx_put:
                pop     de
                pop     bc
                ld      c,b                 ; 4 or 8, its size too
                ld      b,0
                ld      hl,DAC
                ldir
                pop     hl
                call    ld_arg              ; ARG := the limit
                push    hl                  ; [the line]
                call    fp_cmp
nx_test:                                    ; A = 1 / 2 / 4: the variable <, =, > the limit
                pop     hl
                pop     bc
                cp      b
                jr      z,nx_end
                ex      de,hl
                ld      hl,(SAVSTK)
                ld      (hl),FOR_TOKEN
                ex      de,hl
                ld      e,(hl)              ; on with the body
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (CURLIN),de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jp      go_stmt
nx_end:
                ld      de,4                ; the loop is over: its frame goes
                add     hl,de
                ld      (SAVSTK),hl
                ld      hl,(TEMP)
                call    skip_comma
                jp      z,nx_comma
                jp      go_stmt

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ELSE
CIRCLE_PART     defl    10
                include "basic/circle.asm"
MCL_PART        defl    35
                include "basic/mcl.asm"
    ENDIF
                ds      $5B19 - $, $00
                jp      gr_c_radius
