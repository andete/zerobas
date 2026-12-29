; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/cartentry_probe.out (the addresses called with registers of our own, and
; the picture they leave). No disassembly.
;
; drawentry.asm -- the drawing routines that programs made from BASIC call at their addresses in the BASIC ROM. The colour is in
; ATRBYT, a point in BC (x) and DE (y), and LINE's other point in GXPOS and GYPOS. HL, BC and DE are kept.

; PSET. BC and DE come back as SCALXY leaves them.
; exec_stmt's: a STOP or CTRL-STOP was pressed
es_bl:
                call    es_latch            ; basic/keytrap.asm
                jp      es_next             ; no trap test at this boundary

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
; file_line -- a line of the text in file 0 into LINEBUF, and into the program. A line that is too long goes on as another one. At the end
; the file is closed, and FILNAM's first byte says whether the program runs.
file_line:
                call    H_DSKC
                ld      hl,LINEBUF
fll_byte:
                push    hl
                call    arl_getbyte
                pop     hl
                jr      c,fll_end
                cp      $0A
                jr      z,fll_byte
                cp      $0D
                jr      z,fll_line
                ld      c,a
                ld      a,l
                cp      low (LINEBUF+LINEMAX)
                jr      nz,fll_put
                push    bc
                call    fll_store
                pop     bc
                ld      hl,LINEBUF
fll_put:
                ld      (hl),c
                inc     hl
                jr      fll_byte
fll_line:
                call    fll_store
                jp      repl_quiet
fll_end:
                ld      a,l
                cp      low LINEBUF
                jr      z,fll_close
                call    fll_store           ; the last line has no Return
                call    H_MAIN
fll_close:
                xor     a
                call    fch_do_close_ch
                call    scr_plain           ; no file is in use any more
                ld      a,(FILNAM)
                or      a
                jp      nz,run_prog
                jp      repl

; --- ev_f_point: POINT(x,y) function -> the pixel's colour ------------------
; Reached from expr.asm's function dispatch (HL on the word). No SCREEN-mode precheck
; (works in any mode). Off-screen -> -1. POINT is read-only: it resolves STEP
; against the last point but does not move it. Returns DE = value with FACTYP int.
ev_f_point:
                inc     hl                  ; past the POINT token
                push    af                  ; five words as the references hold: FRE(0) in a coordinate counts the stack
                push    af
                push    af
                push    af
                push    af
                call    coord_read          ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                pop     af
                pop     af
                pop     af
                pop     af
                pop     af
                push    hl                  ; save the advanced cursor across the call
                call    $010E               ; SCALXY: C-flag set iff it is on the screen. The BIOS's pixel calls
                jr      nc,pt_offscreen     ; leave GXPOS / GYPOS and GRPAC alone, as both references do
                call    $0111               ; MAPXYC
                call    $011D               ; READC
                ld      e,a
                ld      d,0
                jr      pt_return
pt_offscreen:
                ld      de,$FFFF            ; off-screen POINT -> -1 (signed int16)
pt_return:
                ld      a,2
                ld      (FACTYP),a          ; result is an int16
                pop     hl                  ; HL = advanced cursor
                ret

; --- str_copy: HL = a string, DE = where -> its bytes copied, DE behind them.
; str_copy_n: only its first C bytes, C not 0.
str_copy:
                ld      a,(hl)
                or      a
                ret     z
                ld      c,a
str_copy_n:
                ld      b,0
                call    pu_deref_body
                ldir
                ret

ex_out:
                call    eval_addr
                call    vdp_comma_byte      ; BC = the port, DE = the byte value. No HL
                                            ; guard around `out (c),a` (out preserves HL).
                ld      a,e                 ; A = low byte of value
                out     (c),a               ; raw Z80 port write
                ret                         ; HL still the cursor (out preserves it)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    8
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    42
                include "basic/mcl.asm"
    ENDIF
                ds      $58C1 - $, $00
                ld      a,2
                jr      de_line
; LINE
; --- fn_int: INT(x) -> floor toward -infinity, same FACTYP as x ---
; fp_trunc truncates toward 0; if a fraction was dropped and x was negative, one
; more subtraction of 1 makes it a floor.
fn_int:
                call    num_only
                ret     m                   ; already int: INT(x)=x
                ld      a,(DAC)
                push    af                  ; [the sign]
                call    fix_real            ; CF set iff a fraction was dropped
                pop     bc
                ret     nc
                bit     7,b
                ret     z                   ; positive: truncate == floor already
                ld      a,(FACTYP)          ; negative and a fraction dropped: one less
                push    af
                call    math_steps
                db      M_SUB+K_ONE,0
                pop     af
                ld      (FACTYP),a          ; six digits hold a single's floor: nothing to round
                ret

for_type:                                   ; A = the loop variable's type, from its entry
                ld      hl,(TEMP)
                dec     hl
                dec     hl
                dec     hl
                ld      a,(hl)
                ret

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

                ds      $58FC - $, $00
                xor     a
                jr      de_line
; LINE ,,B
; blk_ext -- HL = a block: CF = 1 when ext_call has to do with its file: a cartridge's, or one on GRP:, CRT:, LPT: or CAS:. All
; registers are kept.
blk_ext:
                push    bc
                ld      b,a
                call    blk_dev
                jr      c,bex_yes
                cp      (16 + 1) * 4 + 4    ; page 1 of slot 1
                ccf
bex_yes:
                ld      a,b
                pop     bc
                ret

; the climber's entry at the relational level (expr.asm's ev_logic / ev_e shape: the
; caller's return address, THEN the sentinel, then the loop, which returns at it)
evnf_rel:
                ld      b,CL_REL-1          ; a relational and tighter join
                push    bc                  ; [sentinel]
                jp      cl_opnd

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
; ---------------------------------------------------------------------------------------
; --- set_errflg: A = an ERR code -> call H.ERRO, then ERR := the code -------
; The VG-8020 calls the published error hook H.ERRO ($FFB1) once on every error --
; trapped or not, from ERROR or BASIC itself -- before ERR is stored, with E = the code,
; and takes the code back from E (a hook doing `ld e,5` turns ERROR 7 into Illegal
; function call). Every site that records an error calls this instead of storing
; ERRFLG directly. The editor rejects that print a fixed message (line too large,
; line-buffer overflow, CONT at the prompt) keep that message even if a hook rewrites E.
; Out: A = the (possibly rewritten) code. Clobbers DE.
; Evidence: evidence/catalias_design.md, evidence/herro_probe.py@75c35e018, evidence/strspace_run5.out.
set_errflg:
                ld      e,a
                call    H_ERRO              ; RET unless something hooked it
                ld      a,e
                ; A Device I/O error (19) waits for Ctrl-STOP to be released: the tape BIOS
                ; returns at the press with the key down, and the run loop polls the key's
                ; level, so an ON ERROR handler entered with it down would break at its first
                ; statement, where the VG-8020 runs it. Done here, which every raise
                ; passes. F is preserved.
                ; Evidence: probes/tape/bios_probe_tapdiff.py, evidence/caswbrk_hold_tap.out.
                push    af
                cp      19
                call    z,brk_release
                pop     af
                ld      (ERRFLG),a
                ret

; RUN name, LOAD name [,R] and MERGE name.
ex_run_file:                                ; HL = the name
                or      1
                push    af
                call    lod_name
                dec     e                   ; $FF: run it
                jr      lod_opt
ex_merge:
                xor     a                   ; Z = MERGE, NZ = LOAD and RUN
ex_load:
                or      a
                push    af                  ; a disk ROM's loader looks at this word
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                call    stmt_must_end
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
lod_open:
                push    de
                ld      e,1
                call    file_open0
                pop     de
                ld      a,e
                ld      (FILNAM),a          ; the mark the end of the file looks at
                ld      hl,(PTRFIL)
                ld      de,7
                add     hl,de
                bit     7,(hl)
                jr      z,lod_lines
                pop     af                  ; a program in tokens: the disk ROM's, which doesn't come back for LOAD and RUN
                jr      z,lod_badmode
                push    af
                call    H_BINL              ; without a disk ROM it is read like any other: a cartridge's device that sets the bit counts on it
                jr      lod_lines
lod_badmode:
                xor     a
                call    fch_do_close_ch
                jp      gp_bfm              ; Bad file mode
lod_lines:
                pop     af
                call    nz,new_prog
                ld      e,0
                call    fch_use
                call    curlin_direct
repl_file:
                jp      repl_quiet          ; the prompt reads the lines

din_len:
                ld      bc,din_out
                push    bc                  ; where the handler returns
                cp      6
                jr      z,din_lof
                jr      nc,din_loc
                call    H_EOF
                ret                         ; unclaimed: to din_out
din_lof:
                call    H_LOF
                ret
din_loc:
                call    H_LOC
                ret

tap_wordout:                                ; the two bytes of HL
                ld      a,l
                call    tap_out
                ld      a,h
                jp      tap_out

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    29
                include "basic/mcl.asm"
MCL_PART        defl    37
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    17
                include "basic/mcl.asm"
    ENDIF
                ds      $59E3 - $, $00
                ld      a,(BRDATR)
                jp      paint_at

; CIRCLE, DE = the radius, the centre in GRPACX and GRPACY; HL = the text behind the radius, and it comes back behind what was read.
; lh_jphl -- the loaded code of a BLOAD ,R (basic/tapefile.asm), with the registers it gets on every generation.
; Evidence: evidence/tapestart_probe.out.
lh_jphl:
                ld      bc,0
                ld      de,7
                ld      a,b
                add     a,b                 ; F = $40
                jp      (hl)
; --- newstt ($4601): the next statement, for code outside BASIC -------------------
; A Disk BASIC handler leaves a statement by SP := (SAVSTK), HL := past the statement (its ':' or the line's end), `jp $4601`
; (measured on the VG-8020). The address and contract are the MSX2 Technical Handbook's (ch.2); the code is our own.
; Such code may have loaded a program first (a disk ROM's H.BINL sets VARTAB and has the lines relinked at $4253). Then the statement
; runs, and what follows it in memory, a typed line's too.
; Evidence: evidence/AE_fbsavstk_vg.out.
newstt_go:
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,relink            ; one that left that out: the variables still begin inside its text
                pop     hl
                jp      exec_stmt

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
MCL_PART        defl    30
                include "basic/mcl.asm"
MCL_PART        defl    49
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    8
                include "basic/circle.asm"
MCL_PART        defl    19
                include "basic/mcl.asm"
MCL_PART        defl    48
                include "basic/mcl.asm"
    ENDIF
                ds      $5B19 - $, $00
                jp      gr_c_radius
