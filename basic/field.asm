; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; field.asm -- the main-ROM heads of the random-access record statements (FIELD,
; LSET, RSET, GET, PUT), and some code that shares this stretch of main page 1:
;   * ex_field, ex_lset / ex_rset, and the GET / PUT heads ex_get / ex_put (gp_common); each
;     calls its MS-BASIC hook, and the disk ROM's handler does the work;
;   * stmt_table, the statement dispatch table: one handler word per statement token,
;     in token order, indexed by exec_stmt;
;   * the code at the pinned addresses $72D4, $72E9 and $73AC
;     (tap_in, tap_read, basicint_run), with `ds` pads in front of each.
;
; MSX random-access files partition a channel's fixed record buffer into named
; string "fields"; GET reads a record into that buffer and PUT writes it back.
; FIELD declares the partitioning; LSET/RSET store a value into a field
; left/right-justified and space-padded; reading a fielded variable yields its
; current slice of the buffer.
;
; A string variable is a [len:1][ptr:2] descriptor in the unified variable chain
; (an array element slot has the identical 3-byte shape). FIELD writes each
; variable's own descriptor, [w][block+9+offset]: the channel's record lives at its
; block's +9 (FCH_HDRSZ), where disk.rom's record engine addresses it. The string GC
; leaves a descriptor whose pointer is outside the heap alone (basic/strspace.asm
; sg_inrange). The CF-3300 does the same (measured): after
; `FIELD #1,2 AS A$,3 AS B$`, A$ is [2][VARPTR(#1)+9] and B$ [3][VARPTR(#1)+11],
; 0 B of FRE spent. So:
;   * a READ of a fielded variable is an ordinary variable read;
;   * LSET / RSET are the non-FIELDed in-place store (docs/spec-basic-lrvar.md):
;     the target's own body at its own length, which is the record slice;
;   * MID$ writes the record, SWAP exchanges descriptors, `C$=A$` copies into the
;     heap and a plain `A$="Z"` moves A$ there.
;
; Clean-room: original code. Verb semantics (FIELD partitions a buffer; LSET left-
; justifies + space-pads, RSET right-justifies; a too-long value truncates from the
; right) follow the public MSX-BASIC language reference. Tokens are oracle-locked
; to the VG-8020 crunch (FIELD $B1, LSET $B8, RSET $B9). No disassembly. See
; basic/PROVENANCE.md §random-access records.
;
; The record I/O runs in the disk ROM (H.DGET's handler); what is here is GET / PUT's head. The record length
; is per file -- 256 by default (oracle: a CF-3300 PUT of one record makes a 256-byte file), or OPEN's
; `AS #n LEN=r`, which the disk ROM's H.NOFO parses. r is any length in 1..256; a record split across two sectors is
; read / written in two passes. Record N (1-based) occupies file bytes
; [(N-1)*reclen, N*reclen).
;
; Scope / documented divergences (PROVENANCE.md):
;   * LSET/RSET do not require a FIELDed target: a non-fielded one is overwritten
;     IN PLACE at its current length, space-padded and left/right-justified, a
;     longer source keeping its first len(target) bytes -- measured on the CF-3300,
;     docs/spec-basic-lrvar.md §1.
;   * assigning a fielded name with plain LET repoints its descriptor into the heap,
;     as the CF-3300 does (`A$="Z"` moves it to string space).
;   * field widths are 0..255: the CF-3300 accepts `FIELD#1,0 AS A$` and reports
;     LEN(A$) = 0 (docs/spec-basic-fldwidth.md §1). The domain is the disk ROM's
;     (GETBYT: ERR 5 outside 0..255).
;   * FIELD overflow past the RECORD LENGTH raises ERR 50. The bound is
;     the file's LEN and not a constant 256: the CF-3300 refuses a width of 200
;     FIELDed into a LEN=64 record (docs/spec-basic-fldwidth.md §6.5).
;   * record numbers: the disk ROM's (disk/fat.asm rnd_parse); a bare GET/PUT (no record number)
;     takes the NEXT record -- the channel's last one (LOC, the FCB row's +33) + 1.
;   * sparse / out-of-order PUT (writing record M before some earlier record exists)
;     leaves the skipped records' bytes undefined; in-order writes are well-defined.

; ===========================================================================
; An ARRAY ELEMENT as a FIELD / LSET / RSET target
; (docs/spec-basic-fldary.md §4.1/§4.2)
; ===========================================================================
; Both go through PTRGET (zb_ptrget below), which gives the address of the variable's or the element's value. FIELD writes the
; element's own descriptor, so an element needs no identity beyond its slot: an ARYTAB move carries the slot (and the pointer in
; it) along, an ERASE of a sibling slides it down with the rest (ary_erase), and a string GC leaves its out-of-heap pointer
; alone. A failed array resolve does not return (spec §5.3).

; ===========================================================================
; FIELD #f, w1 AS v1$, w2 AS v2$, ...
; ===========================================================================
; The body is the disk ROM's H.FIEL handler, which finds the statement from SAVTXT and leaves through NEWSTT,
; as KILL's does. Unclaimed, the cell's `ret` comes back here: Illegal function call, which the diskless
; VG-8020 answers to `FIELD` and to `FIELD#1,2 AS A$` alike (measured), before any parse.
; Evidence: evidence/fieldram_run.out.

; The code from here to the $73AC pin is laid out by tools/pin_plan.py with no pad.

; Code in front of a pin is placed to fill the gap to the pinned address exactly.

; ===========================================================================
; GET [#]f [, recno]   /   PUT [#]f [, recno]
; ===========================================================================
; The record I/O, `, recno` parse included, runs in the disk ROM's H.DGET handler, the reference's split as measured on the CF-3300: its main ROM raises
; "File not OPEN" with no hook entered, then enters $FE80 (H.DGET) with the record
; number not yet evaluated -- record 0 (5), 300 and -1 (55) all enter the hook
; first, so the disk side raises them. So main keeps what comes before that cell
; (the PUT SPRITE split, `#n`, the channel number's 5 / 59 / 52 and the mode class's
; 59 / 58 / 61) and crosses. `GET #1,0` on a CLOSED channel is therefore 59, the
; reference's order (its check is main's and comes first).
; The diskless answer is structural: no hook is reached without an OPEN disk channel
; of mode 4, which a machine without disk.rom cannot create, so the VG-8020-shaped
; 59 comes from fch_mode_class, before the cell.
;   H.DGET, as BASIC calls it: HL = PTRFIL = the block, the text at `,r` pushed twice over the address it
;   comes back to, with HL past the record number; BC = $0091 GET, $0006 PUT, the values the VG-8020 enters
;   it with (evidence/AE_dget_verb.out).
GP_VERB_GET     equ     $91
GP_VERB_PUT     equ     $06
                ; `PUT SPRITE ...` is a graphics statement, not a record write: PUT
                ; and SPRITE are told apart at run time on the token that follows
                ; (basic/graphics.asm ex_put_sprite).
ex_put:
                cp      SPRITE_TOKEN
                jp      z,ex_put_sprite
                ld      a,GP_VERB_PUT
                jr      gp_common
    IF DEFINED MSX2_BASIC
gp_done:
                pop     af
                ret
    ENDIF
ex_get:
                ld      a,GP_VERB_GET
gp_common:
                push    af
    IF DEFINED MSX2_BASIC
                ld      ix,$01B1            ; the sub-ROM's GET DATE, GET TIME and PUT KANJI: A tells which verb
                call    $015F               ; EXTROM
                jr      nc,gp_done
    ENDIF
                ld      a,(hl)
                call    file_num
                call    fch_check
                ; the file must be open RANDOM: not open is 59, open but not RANDOM 61, a built-in device's 58.
                push    hl                  ; the text at `,r` or the statement's end
                call    fch_use             ; PTRFIL = HL = the block, A = the mode
                ld      c,a
                call    blk_ext
                jp      c,gp_ext
                ld      a,c
                cp      4
                jr      nz,gp_bfm           ; a disk channel must be RANDOM -> ERR 61
                pop     de
                pop     af
                ld      bc,gp_back
                push    bc                  ; H.DGET comes back here, HL past the record number
                ld      c,a
                ld      b,0                 ; BC = the verb, as MSX1 BASIC enters the hook
                cpl
                and     $80
                push    af                  ; A = $80 for PUT, 0 for GET: the disk ROM of an MSX2 or later goes by this word
                push    de                  ; the text, which it reads. Evidence: evidence/dgetverb_probe.out
                call    H_DGET
gp_back:
                ei                          ; a CALLF returns DI
                jp      exp_done
; Each code's load is followed by an `ld bc,nn` opcode that steps over the next code's 2-byte load
; (BC is dead: raise_error resets the stack).
; Bad file number: OPEN's, and a file used the wrong way by PRINT # or INPUT #.
oo_fail_bfn:
err_badfnum_raise:
                ld      a,52
                db      $01
; Bad file name: a structurally malformed 8.3 name (KILL, LOAD, SAVE, OPEN, FILES).
pdf_badname:
                ld      a,56
                db      $01
; File not OPEN.
err_notopen_raise:
                ld      a,59
                db      $01
gp_dev:
                ld      a,58                ; sequential i/o only (LPT:/CRT:)
                db      $01
; gp_past_eof -- `Input past end` (55), RAISED. Used by INPUT$ (strvar.asm
; sid_read) and the sequential reader's end (files.asm).
gp_past_eof:
                ld      a,55
                db      $01
gp_bfm:
                ld      a,61                ; bad file mode (disk, not RANDOM)
gp_raise:
                jp      raise_error         ; no `pop` -- raise_error resets SP
                include "basic/math-log.asm"

                include "basic/filename.asm"
                include "basic/swap.asm"
; tap_in ($72D4), tap_read ($72E9), tap_out, tap_write -- a byte from the tape in A, the start of a block to read; the byte in A to the tape,
; the start of a block to write (A = 0 the short tone, else the long one). BC, DE and HL are kept; a failure and Ctrl-STOP are Device
; I/O error. The first two stand where the references have them: Demonia calls both, with its own pointer in HL.
; Evidence: evidence/basicint_tape_probe.py and .out.
                ds      $72D4 - $, $00
tap_in:
                push    bc
                push    de
                push    hl
                call    TAPIN
tap_end:
                pop     hl
                pop     de
                pop     bc
                jp      c,dpl_dio           ; basic/tape.asm
                ret
; what RND adds (basic/math-rnd.asm), MSD first
RND_C:          db      $14,$38,$98,$20,$42,$08,$21
                ds      $72E9 - $, $00
tap_read:
                push    bc
                push    de
                push    hl
                call    TAPION
                jr      tap_end
tap_out:
                push    bc
                push    de
                push    hl
                call    TAPOUT
                jr      tap_end
tap_write:
                push    bc
                push    de
                push    hl
                call    TAPOON
                jr      tap_end
; FIELD's channel handling (`#`, the channel, its mode class) is the disk ROM's H.FIEL handler: a disk
; channel not RANDOM is 61.
; ===========================================================================
; LSET / RSET v$ = s$
; ===========================================================================
; Each verb calls its own hook cell with HL past the token; the handler leaves through NEWSTT. Unclaimed:
; Illegal function call. Measured diskless: the VG-8020 answers ERR 5 to `LSET A$="X"` and `RSET A$="X"`.

; MS-BASIC's two newline locations, which a disk ROM's FILES calls (CALBAS) to end its rows: $7323 a new line
; unless output is at the line's start (TTYPOS 0; the cursor does not count), $7328 always one (CR LF). The prompt, an error
; and a break start with it here too. Evidence: evidence/freshline_probe.out.
; --- ex_dim: DIM statement. HL enters on the DIM token. ---------------------
; For each comma-separated NAME[(b0[,b1...])]: parse the name (a `$` string name
; is live: docs/spec-basic-arrays-slice3-strings.md §5.2), then the bound
; list via ary_parse_call (a DIM bound list has the same shape as a subscript
; list), which also makes the array. Loops on ','.
; An item with no `(` is accepted and ignored: it creates nothing, so
; `DIM A:DIM A(2)` reports no Redimensioned array (as both references;
; docs/spec-basic-dimbare.md). Only
; the missing bound list is tolerated: `DIM A,`, a bare `DIM`, `DIM 1` and
; `DIM $` still raise a syntax error and `DIM A(` still raises ERR 24.
;
ex_dim:
                call    req_name_p           ; BC = the name, (FACTYP) = its type
                jr      nz,ed_next          ; no bound list: nothing is made
                ld      a,(FACTYP)
                ld      d,a
                ld      e,$EF               ; op = DIM, the value DIMFLG has on the references
                push    de                  ; a word as the references hold: FRE(0) in a bound counts the stack
                call    ary_parse_call
                pop     de
ed_next:                                    ; also behind a name with no bound list
                call    list_next
                jr      z,ex_dim
                ret

; dl_crunch -- the line in LINEBUF becomes the direct one, crunched in TOKBUF.
dl_crunch:
                call    curlin_direct
                ld      hl,LINEBUF
                ld      de,0                ; H.CRUN's line number
                jp      tokenise

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = VARTAB) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

                ds      $7323 - $, $00
ms_crdonz:                                  ; $7323
                ld      a,(TTYPOS)
                or      a
                ret     z
ms_crdo:                                    ; $7328
                jp      print_crlf
; Pin $73AC: the reference's RUN-without-argument, which tape games (Loopy
; Laundry, Punch & Judy) jump to after loading a BASIC program and setting VARTAB
; ($F6C2) to its end themselves. Black-box on the VG-8020: variables cleared, DATA
; restored, the variables start AT VARTAB AS GIVEN, HL ignored, the rest of the
; calling statement dropped -- a bare RUN in every way but where the program ends.
; RUN starts at the top level (run_prog resets SP, dropping BLOAD,R's
; frames). The program is RELINKED first, like every
; load: the VG-8020 runs a program whose first line
; link was garbled.
; Evidence: evidence/basicint_pins.out, evidence/basicint_probe.out.

; zb_ptrget -- PTRGET ($5EA4) for code outside BASIC: HL = a variable's name (an array element with its
; subscripts); out: DE = the address of its value (a string's [len][address] descriptor), VALTYP ($F663) its
; type (2, 3, 4, 8), HL past the reference. A variable not yet set is made, as BASIC's own assignment makes it.
; Not a name: Syntax error. A disk ROM's FIELD and LSET / RSET write a descriptor through DE.
; Placed in the pad in front of the $73AC pin, behind ex_rset's `jp`.
zb_ptrget:
                ld      a,(SUBFLG)
                dec     a
                jp      z,ptrget_array
; ptr_named -- ptr_get for a statement: a name must stand at HL, or Syntax error.
ptr_named:
                call    req_letter
                jp      ptr_get
                include "basic/mschan-in.inc"
                include "basic/tapewbyte.asm"
ex_on_expr:                                 ; ON <expr> GOTO/GOSUB -- the ordinary form
                call    eval_byte_arg       ; ON's selector is a byte 0..255 (>int16: ERR 6,
                                            ; 256..: ERR 5); E = N.
                                            ; ON 0 is a valid no-branch (falls through).
                ld      a,(hl)
                ld      d,a
                cp      GOTO_TOKEN
                jr      z,eon_list
                cp      GOSUB_TOKEN
                jp      nz,err_syntax
; The Nth line of the list is GOTO's or GOSUB's own operand, and that is a statement of its own, for H.GONE too, as on the references. A
; list that is too short, or N = 0 (which counts on from 255), goes on with the next statement; so does one that breaks off before the Nth.
eon_list:                                   ; HL on GOTO or GOSUB, and then on each comma
                dec     e
                jr      z,eon_jump
                rst     $10
                call    is_lref
                call    z,lref_bc           ; an empty place counts too
                call    skip_comma
                ret     nz
                dec     hl
                jr      eon_list
eon_jump:
                ld      a,d
                jp      es_word

; The tokeniser (basic/tokenise.asm) at a character up to the blank: TAB and LF stay and end a name, the others become a
; blank, which does not.
; Evidence: evidence/tokraw_probe.out.
tk_control:
                dec     a
                jp      z,tk_pair           ; basic/island-0b18.asm
                sub     9-1
                cp      10-9+1
                jp      c,tk_plain
                jp      tk_blank
                ds      $739A - $, $00
; Pin $739A: a real disk ROM returns here from H.BINL when the loaded program is to run (`,R`, RUN "name"),
; with VARTAB at the program's end.
binl_run:
                xor     a                   ; file 0, the loaded program's, is closed first
                call    ms_close_a
                jr      basicint_run
; --- ev_f_con: the number CHRGTR ($4666) has read, for an evaluator that starts at $46E6; the text goes on at CONTXT.
ev_f_con:
                ld      hl,CONTYP
                ld      a,(hl)
                inc     hl
                call    vlf_value
                ld      hl,(CONTXT)
                ret

                ds      $73AC - $, $00
basicint_run:
                call    ms_linker           ; the links of the game's program rebuilt (basic/interp.asm)
                jp      run_prog

                include "basic/mschan-len.inc"
; Pin $73E5: the reference's PLAY body, which A View to a Kill CALLs with HL at
; its own "..." arguments.
; Evidence: evidence/basicint_73e5_probe.py@75c35e018.
; inp_question -- `? ` and the typed line. Out: HL = the comma in front of it, Z: nothing but blanks. Does not come back
; from Ctrl-C and Ctrl-STOP.
inp_question:
                call    inp_qinlin          ; basic/basicrom.asm
                push    hl
                rst     $10
                or      a
                pop     hl
                ret

; --- ex_wait: WAIT port,mask[,xor] -------------------------------------------
; Spin until `(INP(port) XOR xor) AND mask` is non-zero.
; `mask = 0` never terminates, on the reference too: that is the documented
; behaviour (WAIT blocks on a hardware line), not a bug to guard.
; Registers in the loop: D = mask, E = xor, C = port.
;   in:  HL -> the WAIT token (the stmt_table contract, as for ex_out)
ex_wait:
                call    eval_addr           ; DE = port (checked, as OUT's is)
                call    vdp_comma_byte      ; BC = the port, DE = the mask
                push    bc
                push    de                  ; the mask is not optional; both bytes 0..255: `WAIT 1,256` is
                                            ; error 5, `WAIT 256*256,1` error 6
                                            ; Evidence: evidence/t6enum_b9.out.
                ld      e,d                 ; E = the xor: 0 when it is left out
                dec     hl
                rst     $10
                jr      z,wt_go             ; two-argument form
                call    comma_byte       ; DE = xor, 0..255 (`WAIT 1,1,256` is 5)
wt_go:
                pop     bc
                ld      d,c                 ; D = the mask
                pop     bc                  ; C = the port number
wt_lp:
                in      a,(c)
                xor     e
                and     d
                ret     nz                  ; HL = the text behind, untouched since
                call    ckcntc              ; CTRL+STOP ends a wait that never comes true
                jr      wt_lp

dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      err_illegal          ; no disk ROM -> Illegal function call
                ; (The range rule -- 5 for a value that is not a byte, 62 for a byte that is no drive -- lives
                ; with the body, disk/kernel-rdblk.asm hk_dskf.)

; ms_clsall: MS-BASIC's close-all ($6C1C jumps here): every open file written and closed, then PTRFIL := 0,
; HL kept. A disk ROM calls it through CALBAS: the NMS 1200's BINL, our CALL SYSTEM before MSX-DOS takes over.
; Evidence: evidence/AE_clsall.out (both references: the file closed, its data on the disk).
ms_clsall:
                call    cls_all
                jp      out_nofile          ; PTRFIL := 0, without H.FINP, as on the references

                ds      $73E5 - $, $00
basicint_73e5:
                jp      ex_play             ; basic/mcl.asm
                jp      ex_play             ; $73E8, past the hook's call: some tapes and cartridges
                                            ; Evidence: evidence/cartentry_probe.out.


; cl_leaf -- the evaluator's leaf for each operator on integers alone, by id (token - GT_TOKEN, 8..14), read only by
; basic/expr.asm's climber (`ld hl,cl_leaf-16`). Pure data: nothing falls into it, no `jr` reaches it.
cl_leaf:
                dw      lg_and              ; AND (lg_apply's byte cores)
                dw      lg_or
                dw      lg_xor
                dw      lg_eqv
                dw      lg_imp
                dw      signed_mod          ; MOD (DE = dividend, HL = divisor)
                dw      signed_div          ; \ (integer division)
    IF (PLUS_TOKEN-GT_TOKEN != 3) || (AND_TOKEN-GT_TOKEN != 8) || (MOD_TOKEN-GT_TOKEN != 13) || (IDIV_TOKEN-GT_TOKEN != 14) || (EQ_TOKEN != GT_TOKEN+1) || (LT_TOKEN != GT_TOKEN+2) || (POW_TOKEN != PLUS_TOKEN+4) || (IMP_TOKEN != AND_TOKEN+4)
                db      CL_TOKEN_ORDER_CHANGED  ; cl_lvtab / cl_leaf / the id tests assume it
    ENDIF



