; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/cartentry_probe.out (the addresses called with registers of our own, and
; the picture they leave). No disassembly.
;
; drawentry.asm -- the drawing routines that programs made from BASIC call at their addresses in the BASIC ROM. The colour is in
; ATRBYT, a point in BC (x) and DE (y), and LINE's other point in GXPOS and GYPOS. HL, BC and DE are kept.

; PSET. BC and DE come back as SCALXY leaves them.
lg_or:          or      e
                ret

; --- run_prog: execute the stored program (RUN) ------------------------------
; RUN closes the files, clears the variables and the control stacks, then runs lines from the one in HL on.
;
; Where a run is, is two cells, as in MS-BASIC (evidence/runcells_probe.out): CURLIN, the number of the line,
; $FFFF for a typed one, and the place in the text. A place is always a separator: the `:` before a
; statement, or the end byte of the line before, behind which the next line's link and number follow.
; The loop goes from line to line by the text alone, not by the links, as MS-BASIC does.
;
; There is one place where a program goes on: go_line for GOTO, GOSUB, a trap and an error handler, go_stmt
; for RETURN, NEXT, RESUME and CONT. They jump to it from whatever depth they are at: the stack is taken
; back to SAVSTK, the newest FOR or GOSUB frame, as on the references. What ends a run (END, a Break,
; an error) goes to the prompt the same way (repl, basic/repl.asm).
run_prog:
                call    ms_runc             ; HL = the end byte before the first line; (RUN <lineno> does not call H.RUNC)
                inc     hl
; go_line: HL = the line to go on with (its link field).
go_line:
                dec     hl                  ; the end byte before it
; go_stmt: HL = the place to go on at, a `:` or a line's end byte; CURLIN = the line it is in. A statement that moved
; SAVSTK ends here too (FOR, the end of a NEXT loop).
go_stmt:
                ld      sp,(SAVSTK)
; STOP, CTRL-STOP and the traps are looked at by exec_stmt, on every separator.
                jp      exec_stmt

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
for_type:                                   ; A = the loop variable's type, from its entry
                ld      hl,(TEMP)
                dec     hl
                dec     hl
                dec     hl
                ld      a,(hl)
                ret

ex_lfiles:
                ld      bc,err_illegal
                push    bc
                ld      a,1                 ; (`ld` keeps CHRGTR's flags)
                ld      (PRTFLG),a          ; the disk ROM prints through OUTDO
                jp      H_FILE
; ===========================================================================
; Sequential file channel. Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   OPEN "name" FOR APPEND AS #n       open it for writing at its end
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, v[,v...]                 read fields (to ',' or CR) into numeric or
;                                      string variables
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                         close the channel
; PRINT# reuses the screen PRINT item loop, whose bytes `pchar` (basic/print.asm)
; sends to the file PTRFIL names. Every disk channel's
; bytes live in disk.rom (its FCB, one row per channel).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once (FCH_CEIL is 15, the reference's
;     ceiling). Channel numbers are range-checked to MAXF. MAXFILES charges
;     267 B of FRE(0) a channel, the reference's figure
;     (evidence/fcbs12_chancost.out).
;   * a value longer than STRMAX is truncated (the string layer's own limit).

; A statement handler: page 1 is always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                rst     $08
                db      '('
                call    eval_byte_arg
                cp      5                   ; triggers 0..4
                jp      nc,err_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                push    af
                rst     $08
                db      ')'
                pop     af
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                jp      trap_state_done     ; set_state, then the rest of the line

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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    2
                include "basic/circle.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
    ELSE
CIRCLE_PART     defl    2
                include "basic/circle.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
    ENDIF
                ds      $58C1 - $, $00
                ld      a,2
                jr      de_line
; LINE
ev_f_paren:
                rst     $08
                db      '('
ev_f_inner:                                 ; behind the `(`
                call    ev_logic            ; DE = inner value (full expression)
                rst     $08                 ; the `)` must follow
                db      ')'
                ret

hook_jp:        jp      (hl)
; arl_getbyte -- the next byte of the file in use, whose block it is, on
; tape or on disk (or a cartridge's), as MS-BASIC finds it. A = the byte, CF clear; CF set = the end. Keeps nothing.
arl_getbyte:
                ld      hl,(PTRFIL)
arl_file:                                   ; HL = the block
; The next byte of the file whose block is at HL: A, CF clear; at the end A = $1A, CF set. A disk's: H.INDS in
; BASIC's frame, HL = the block; BASIC's HL, DE and BC pushed, which the handler takes off when it returns past our call.
                ld      a,8
                call    blk_ext
                jp      c,ext_call
                bit     2,(hl)              ; a RANDOM file: 61, and only now, behind every check of the statement's text
                jp      nz,gp_bfm           ; Evidence: probes/basic/answers/readmode.bas
                call    din_inds
                ei                          ; a hook is a CALLF
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    21
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    21
                include "basic/mcl.asm"
    ENDIF
                ds      $58FC - $, $00
                xor     a
                jr      de_line
; LINE ,,B
; --- fn_int: INT(x) -> the largest whole number not above x, of x's own type; a negative single that lost a fraction
; becomes a double, as on the references ---
fn_int:
                call    num_only
                ret     m                   ; an integer is whole already
                jp      ms_int

pch_filo:
                push    hl
                push    de
                push    bc
                push    af                  ; the byte, in the high half
                call    H_FILO
                pop     af                  ; unclaimed (no disk ROM, so no disk file is open):
                pop     bc                  ; the four words are still stacked
                pop     de
                pop     hl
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
    ELSE
                jr      de_dots
    ENDIF
de_done:
                pop     de
                pop     bc
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    15
                include "basic/mcl.asm"
    ENDIF
                ds      $593C - $, $00
                xor     a                   ; the line once more, for programs that call it here
                jr      de_line
de_dots:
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
                jr      de_done

; PAINT, the border's colour in BDRATR.
; zb_frmevl -- FRMEVL ($4C64) for code outside BASIC: HL = the text in; out: HL past the expression,
; the value in DAC typed by VALTYP ($F663 = FACTYP) in the reference's shapes. A string: DAC+2 = its
; [len][address] descriptor, VALTYP 3. An integer at DAC+2 with DAC+0..1 = 0; a float is already the whole
; DAC (FAC is DAC, BCD). Any byte that continues no expression ends it (NAME's `AS`, COPY's `TO`).
; Clobbers A, BC, DE, IX.
zb_frmevl:
                call    req_operand         ; blanks skipped; nothing there: Missing operand (`KILL` alone: 24 on the CF-3300)
                call    eval_any            ; DE / FAC / STRPTR = the value, FACTYP its type
                rst     $28
                ret     p                   ; a float is already in DAC, a string's descriptor in DAC+2
zf_int:                                     ; DAC := the integer DE; keeps A and HL
                push    hl
                ld      hl,0
                ld      (DAC),hl
                pop     hl
                ld      (DAC+2),de
                ret

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

; --- sink_col: A = the 0-based column of the sink PRINT is writing to; CF set: B = the column from which a comma starts a new line, CF clear: a file ---
; Shared by the comma zones and TAB. Clobbers A, B and F only.
; A file's column is the byte at +8 of its block. No original writes it for a disk's file or CRT:, LPT:, GRP:, so it holds what was in memory there;
; ours is 0. A cartridge's device keeps its own there.
sink_col:
                call    isflio              ; its hook first, as on the references
                ld      a,(PRTFLG)
                or      a
                ld      a,(LPTPOS)          ; already 0-based
                ld      b,238
                scf
                ret     nz
                push    hl
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jr      z,pcz_scr
                call    blk_dev
                cp      16 + 4
                ld      a,0
                jr      c,pcz_ret
                ld      a,8
                add     a,l
                ld      l,a
                jr      nc,pcz_nc
                inc     h
pcz_nc:
                ld      a,(hl)
pcz_ret:
                pop     hl
                or      a
                ret
pcz_scr:
                pop     hl
                ld      a,(CLMLST)
                ld      b,a
                scf
                ld      a,(TTYPOS)          ; BASIC's own column: CLS leaves it alone
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    51
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
MCL_PART        defl    37
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    16
                include "basic/mcl.asm"
MCL_PART        defl    20
                include "basic/mcl.asm"
    ENDIF
                ds      $59E3 - $, $00
                ld      a,(BRDATR)
                jp      paint_at

; CIRCLE, DE = the radius, the centre in GRPACX and GRPACY; HL = the text behind the radius, and it comes back behind what was read.
; --- brom_set: map the cartridge into page 2, and point at its program -------------
; Returns at once without one.
brom_set:
                call    brom_find
                ret     z
                ld      h,$80
                call    ENASLT              ; page 2 := the cartridge, for good
                ei
                ld      hl,($8008)          ; its TEXT word
                inc     hl
                ld      (TXTTAB),hl         ; the program starts at TEXT + 1
                ld      a,h
                ld      (BASROM),a          ; not 0: CTRL+STOP and STOP do nothing from here on, also after the program
                ld      hl,$C000            ; as on the references (measured)
                ld      (VARTAB),hl
                ret

; The empty program above BOTTOM, which a cartridge's INIT raises to keep RAM for itself. No H.STKE yet: it comes after the banner.
; Evidence: probes/basic/basic_probe_cartclaim.py.
boot_prog:
                ld      hl,(BOTTOM)
                ld      (hl),0              ; the 0 before the first line
                inc     hl
                ld      (TXTTAB),hl         ; new_prog_quiet keeps the base it finds
new_prog_quiet:
                xor     a
                ld      h,a                 ; A = 0
                ld      l,a
                ld      (OLDTXT),hl         ; NEW wipes the program -> no CONT resume
                ld      (TRACEFLAG),a       ; NEW is the only thing that clears TRON
                ld      (PTRFLG),a          ; no line addresses in an empty program
                ; The base is TXTTAB as it stands: a program may have moved it
                ; (`POKE &HF677,&HC0:POKE &HC000,0:NEW` puts the program at $C001).
                ; The cold start seeds $8001.
                ld      hl,(TXTTAB)
                ld      (hl),a              ; $0000 end marker at the base (A = 0)
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (VARTAB),hl
                jp      vars_reset          ; rebase the scalar and array regions

; --- ex_def: DEF USR[n] = <addr> -------------------------------------------
; HL -> the DEF token. `DEF USR` (USR is its own token, $DD) stores a machine-code
; vector; the DEF<type> verbs have their own tokens ($AB..$AE) and dispatch to
; ex_deftype. Anything after DEF that is not FN or USR is a syntax error. On success
; continues the line.
ex_def:
                cp      FN_TOKEN            ; DEF FN -> basic/deffn.asm
                jp      z,ex_deffn
                rst     $08                 ; DEF USR -> machine-code vector
                db      USR_TOKEN
                call    usr_index           ; A = vector index 0..9 (HL advanced)
                push    af
                dec     hl
                rst     $10
                rst     $08
                db      EQ_TOKEN
                call    eval_addr           ; POKE's address reader: Overflow outside
                                            ; -32768..65535, raised before the store
                pop     af                  ; A = index
                push    hl                  ; guard cursor across the store
                call    usr_setslot         ; USRTAB[index] = DE
                pop     hl
                ret                         ; continue the line

                include "basic/traps.asm"
                include "basic/onerror.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    29
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    15
                include "basic/mcl.asm"
    ENDIF
                ds      $5B19 - $, $00
                jp      gr_c_radius
