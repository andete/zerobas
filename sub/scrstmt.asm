; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, moved out of basic/graphics.asm; the provenance stated there applies.
; No disassembly.
; scrstmt.asm -- zerobas-sub PAGE 1: the screen-setup statements SCREEN, COLOR,
; WIDTH and KEY (docs/spec-sub2-p0cb.md §5). This file, with sub/pgmedit.asm as
; its tail, is zerobas-sub's page-1 tenant SUBROM_IDX_SCRSTMT (sub/sub.asm); it
; calls main back through p1cb (docs/spec-sub2-p0cb.md §6) as loadsave does.
; KEY(n) ON|OFF|STOP, the trap form, is main's ex_key_stmt (basic/trapstmt.asm),
; returned as a continuation.
;
; Reached from main through p1cb:
;   key_repaint      repaints the key line; SCREEN and WIDTH call it.
;   key_op           key_repaint's tail given a name (A = the KEYOP_* op); the
;                    keystr tenant takes an inline-byte call, which a p1cb'd
;                    caller cannot hand over (IX is p1cb's target).
;   spr_tenant       shared with the sprite statements (basic/graphics.asm).
;   CHGMOD / CHGCLR / ERAFNK / DSPFNK   BIOS jump-table entries, called through
;                    p1cb so they run with main's page 1 mapped (a hook the BIOS
;                    calls may point there).
;   chrgtr           main's low-region CHRGTR, called directly (`call p0_chrgtr`):
;                    `rst $10` is refused in the sub build (check_tenant_closure.py).
; Returned as a continuation in DE, never p1cb'd:
;   key_drain        KEY LIST / KEY n,"str": the keystr tenant's render, drained
;                    in main through detok_emit's windowed print loop, off this
;                    tenant's CALSLT frame (nothing long runs nested under this
;                    ROM's frame). KEYARG is set here and HL = the cursor.
;
; Entered as page-1 index SUBROM_IDX_SCRSTMT from main's ex_scr (basic/program.asm);
; main's seven entry labels (these four and DELETE / AUTO / RENUM) share one byte,
; `ld c,a` in front of it, so exec_stmt's A = the token reaches here in C. A token
; that is none of these four goes on to pe_tenant (sub/pgmedit.asm).
;   in   HL = the cursor ON the statement token (exec_stmt's contract)
;        C = the token (A = the slot id, subrom_call's)
;   out  DE = the main address to continue at, HL = what it expects:
;          exec_stmt    HL = the cursor (main's `jp exec_stmt` / `jp pop_exec`)
;          key_drain    HL = the cursor, KEYARG = the op
;          ex_key_stmt  HL on KEY(n)'s `(` (main's trap arm, basic/trapstmt.asm)
; ex_scr then does `push de / ret` with the stack as the statement was entered.
;
; Every other main routine is reached through p1cb with its `p0_` alias from
; basic-resident-abi.inc. A raise reached through p1cb never returns: raise_error
; resets SP and runs main's error path with main's pages mapped, discarding any
; frame this code pushed. The shared tails ls_illegal (ERR 5), ls_exec,
; ls_pop_exec and ls_trsyntax (a trappable ERR 2) are sub/loadsave.asm's.
; Each arm keeps main's order of checks and side effects (CHGMOD before the
; trailing SCREEN arguments are evaluated; COLOR's shadow published only after
; every way the statement can fail), so errors come in the same order.
;
; STACK: this tenant runs 14 B below the statement's SP (ex_scr's `call
; subrom_call` 2, sr_slot's `push iy` 2, C-BIOS's CALSLT frame 10: its call, the
; saved slot pair, calslt_restore, the old $A8, clprim's call) and a p1cb adds 6
; (its call, the old $A8, clprim's call). So CHGMOD / CHGCLR / ERAFNK / DSPFNK,
; entered with the cursor parked, run 22 B below the statement's SP where main's
; ran 4 B below it: 18 B deeper, for the length of one BIOS call. Nothing long
; runs here.

; --- the dispatch -------------------------------------------------------------
; Evidence: tests/test_stmt_dispatch.py.
scr_tenant:                                 ; index 33: C = the token (main's ex_scr)
                ld      a,c                 ; A = C
                cp      SCREEN_TOKEN
                jp      z,scr_screen
                cp      COLOR_TOKEN
                jp      z,scr_color
                cp      WIDTH_TOKEN
                jp      z,scr_width
                cp      KEY_TOKEN
                jp      nz,pe_tenant        ; any other token is DELETE / AUTO / RENUM
                                            ; (sub/pgmedit.asm)
                ; FALL THROUGH: KEY_TOKEN

; ===========================================================================
; KEY OFF | KEY ON | KEY LIST | KEY n,"text"   (main's ex_key)
; ===========================================================================
; KEY(n) ON|OFF|STOP is the trap form: main's ex_key_stmt (basic/trapstmt.asm).
scr_key:
                ; A bare `KEY` (or `KEY:`) is `Missing operand`, ERR 24 on both references.
                ; stmt_bare_end does the `inc hl` past the KEY token itself, then
                ; skips spaces: Z iff the statement ends.
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past KEY; Z iff it ends; A = the byte
                jp      z,scr_missing
    IF TRAPS_T3
                cp      '('                 ; KEY(n) ON|OFF|STOP, tested ahead of
                jr      nz,sck_nparen       ; ON/OFF
                ld      de,p0_ex_key_stmt   ; a continuation: main's trap arm,
                ret                         ; HL on the `(`
sck_nparen:
    ENDIF
                cp      OFF_TOKEN
                jr      z,sck_off
                cp      ON_TOKEN
                jr      z,sck_on
                ; KEY LIST and KEY n,"str". The body is the SUBROM_IDX_KEYSTR
                ; tenant; the parse is here: LIST, or n (1..10, else ERR 5, measured) `,`
                ; string, staged into STRSCR by fname_expr ([len][bytes], the
                ; contract NAME and OPEN use).
                cp      LIST_TOKEN
                jr      nz,sck_store
                inc     hl                  ; past LIST
                ld      a,255               ; KEY LIST
                jr      sck_drain
sck_store:
                ld      ix,p0_eval_byte_arg
                call    p1cb                ; A = n, 0..255 (ERR 6 / ERR 5 outside)
                dec     a                   ; 1..10 -> 0..9; KEY 0, wraps to 255
                cp      10
                jp      nc,ls_illegal       ; KEY 0, / KEY 11, -> ERR 5 (measured)
                inc     a                   ; A = n again (the flags are not read)
                push    af                  ; [n] across the string's evaluation
                ld      ix,p0_req_comma
                call    p1cb                ; KEY n without `,`: ERR 2; CONSUMES it
                ld      ix,p0_fname_expr
                call    p1cb                ; STRSCR+1 := the bytes, `"`-terminated;
                                            ; FN_RESUME set. It does not write the
                                            ; length byte (parse_disk_fcb stops on
                                            ; the quote), so stage the true length
                ld      hl,(STRPTR)         ; the descriptor is [len][ptr], in RAM or
                ld      a,(hl)              ; main page 1 (STR_EMPTY): both mapped
                ld      (STRSCR),a          ; here (a CHR$(34) inside stays exact)
                ld      hl,(FN_RESUME)
                pop     af                  ; A = n
sck_drain:                                  ; A = the op, HL = the cursor
                ld      (KEYARG),a
                ld      de,p0_key_drain     ; a continuation: main drains the render,
                ret                         ; off this CALSLT

; KEY OFF / KEY ON: the BIOS call does the whole job. ERAFNK / DSPFNK
; (basic/biosfnk.asm) set CNSDFG and CRTCNT and have the keystr tenant erase /
; paint row 23, as the VG-8020's do; setting them here too would paint twice.
; Evidence: scratchpad/biossweep_fnk.out.
sck_off:
                ld      ix,ERAFNK
                jr      sck_fnk
sck_on:
                ld      ix,DSPFNK
sck_fnk:                                    ; IX = the BIOS call
                inc     hl                  ; past OFF / ON
                push    hl
                call    p1cb                ; ERAFNK / DSPFNK
                jp      ls_pop_exec         ; main's `jp pop_exec`

; --- the shared tail: Missing operand (ERR 24) ---------------------------------
scr_missing:                                ; loc_missing: ERR 24
                ld      ix,p0_loc_missing
                jp      p1cb                ; raises; never returns

; scr_skip_comma -- a local copy of main's skip_comma: Z iff `,` is next, HL past
; blanks, A = (HL); BC, DE, IX kept. The blank skip is lineedit's ldr_skipsp
; (sub/lineedit.asm).
scr_skip_comma:
                call    ldr_skipsp
                cp      ','
                ret

; ===========================================================================
; SCREEN <mode>[,<sprite>][,<click>][,<baud>][,<printer>]   (main's ex_screen)
; ===========================================================================
scr_screen:
    IF G7_RESIDENT
                xor     a                   ; the first trailing argument is the
                ld      (GFX_SARGN),a       ; sprite size: count the slots from 0
    ENDIF
                inc     hl                  ; past the SCREEN token
                ld      ix,p0_req_operand
                call    p1cb                ; bare `SCREEN` / `SCREEN :` -> ERR 24 (an
                                            ; argument list that ends where a value
                                            ; was required)
                cp      ','                 ; "SCREEN ,x" -> mode omitted
                jr      z,scs_extra
                ; The mode is a checked byte, checked before CHGMOD: the deferred
                ; expression error first (`SCREEN 0*(1/0)` never applies the
                ; mode on either reference), then ERR 6 past int16, then ERR 5 outside 0..255; it
                ; truncates (`SCREEN 1.6` -> 1). See spec-basic-screenerr.md §8
                ; for why the checked leaf and not eval_byte_arg.
                ld      ix,p0_eval_byte_checked
                call    p1cb                ; A = E = the mode, 0..255, or aborts
                cp      4
                jp      nc,ls_illegal       ; an MSX1 has modes 0..3 -> ERR 5 (`4` is
                                            ; a valid BYTE: its own test)
                push    hl                  ; A = mode -> switch the VDP mode
    IF G7_RESIDENT
                push    af
                call    scs_mode_save       ; keep the sprite size + the attribute x
                pop     af                  ; bytes across CHGMOD
                ld      ix,CHGMOD
                call    p1cb
                call    scs_mode_restore
    ELSE
                ld      ix,CHGMOD
                call    p1cb
    ENDIF
                ld      ix,p0_key_repaint
                call    p1cb                ; a text mode gets its key line
                pop     hl
scs_extra:                                  ; the trailing arguments
                call    scr_skip_comma
                jp      nz,ls_exec          ; no comma -> done (the only legal way
                                            ; out of this loop)
                inc     hl                  ; past the comma
    IF G7_RESIDENT
                ; Count the slot at the comma, not at the value: the ",," arm
                ; below loops back without evaluating, so a count kept at the
                ; value misses an omitted argument (`SCREEN 1,,99` must not apply
                ; 99 as the sprite size). Commas and argument slots are 1:1.
                ld      a,(GFX_SARGN)
                inc     a
                ld      (GFX_SARGN),a
                ; The list stops at five, bounded on the comma count: `SCREEN
                ; 1,,,,,` (an empty 6th slot) is ERR 2 on both references, where the
                ; req_operand rule below would say ERR 24, so it fires here first.
                ; GFX_SARGN counts trailing slots (1 = sprite size .. 4 = printer):
                ; 5 is a 6th argument.
                cp      5
                jp      nc,ls_trsyntax      ; ERR 2 (pl_syntax)
    ENDIF
                ld      ix,p0_req_operand
                call    p1cb                ; a comma promised an argument: ERR 24 at
                                            ; `SCREEN 2,` / `SCREEN 2,:` / `SCREEN ,`
                cp      ','                 ; an omitted argument (",,")
                jr      z,scs_extra
                ; The trailing arguments are checked bytes as well: `SCREEN
                ; 1,,70000` is ERR 6 and `SCREEN 1,,300` ERR 5, on both references.
                ld      ix,p0_eval_byte_checked
                call    p1cb                ; DE = the argument (D=0, E=byte)
    IF G7_RESIDENT
                push    hl
                call    scs_extra_arg       ; slot 1 the sprite size, 2 the key
                pop     hl                  ; click, 3 the baud; the rest ignored
    ENDIF
                jr      scs_extra

    IF G7_RESIDENT
; --- SCREEN's sprite-size argument (main's spr_mode_save / _restore) ----------
; `SCREEN <mode>,<size>` selects 8x8 vs 16x16 (bit 1) and magnification (bit 0),
; and the setting persists across later SCREEN statements that omit it (both
; measured on the VG-8020). RG1SAV bits 1..0 are that state, so persistence is
; "re-apply them after CHGMOD"; the attribute-x snapshot goes there too. The ops
; are main's spr_tenant's, through p1cb.
scs_mode_save:
                ld      a,(RG1SAV)
                and     $03                 ; remember the size across CHGMOD, which
                ld      (GFX_SSIZE),a       ; re-writes VDP register 1 from its own table
                ld      a,10                ; tenant: snapshot the 32 attribute x bytes
                jr      scs_spr
scs_mode_restore:
                ld      a,11                ; tenant: put the x bytes back (CHGMOD zeroes
                                            ; them; the reference leaves them alone) and
                                            ; re-apply the size bits to VDP register 1
scs_spr:                                    ; A = the op
                ld      ix,p0_spr_tenant
                jp      p1cb                ; raises the tenant's ERR code, else returns

; scs_extra_arg: one evaluated trailing SCREEN argument (DE = its value; main's
; spr_extra_arg). GFX_SARGN = the slot, maintained at each comma above.
;   slot 1  the sprite size, 0..3 (`SCREEN 1,99` is ERR 5 on both references)
;   slot 2  the key click, stored raw into CLIKSW (`,,2` -> 2 on both references)
;   slot 3  the cassette baud rate, 1..2: validated, then its 5-byte set made active
;   slot 4  the printer: ignored
; C carries the bound so slots 1 and 3 share one test, then says which slot.
scs_extra_arg:
                ld      a,(GFX_SARGN)
                dec     a                   ; Z = slot 1 (size); slots 2 / 3 below
                ld      c,4                 ; sprite size: 0..3
                jr      z,scs_bound
                dec     a                   ; slot 2 = the key click
                jr      z,scs_click
                dec     a                   ; slot 3?
                ret     nz                  ; slots 4 and 5 stay ignored
                dec     e                   ; baud 1..2 -> 0..1, so one bound test
                ld      c,2                 ; serves both domains
                ; FALLS THROUGH into scs_bound -- keep nothing between the two
scs_bound:
                ld      a,e
                cp      c
                jp      nc,ls_illegal       ; ERR 5 -- out of this slot's domain
                dec     c
                dec     c                   ; 4 -> 2 (size), 2 -> 0 (baud)
                jp      z,cas_sel           ; baud 0 / 1 -> the cassette set
                ld      (GFX_SSIZE),a       ; A = E, checked against C above
                ld      a,12                ; tenant: apply the size bits to register 1
                jr      scs_spr
scs_click:                                  ; E = the argument, stored raw (no `and 1`)
                ld      a,e
                ld      (CLIKSW),a
                ret
    ENDIF   ; G7_RESIDENT

; ===========================================================================
; COLOR [<fg>][,<bg>][,<border>]   (main's ex_color)
; ===========================================================================
; Each colour is optional; an omitted one keeps its current value. fg and bg are
; parsed into the CLR_SAVE shadow and published only at scc_apply, past every way
; the statement can fail, so a refusal (`COLOR 7,99`) leaves the colours
; unchanged as on both references, even on the exits that reset SP.
scr_color:
                push    hl                  ; (main's clr_prep) snapshot FORCLR+BAKCLR
                ld      hl,(FORCLR)         ; into the shadow: an omitted fg/bg is
                ld      (CLR_SAVE),hl       ; published back unchanged
                pop     hl
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past COLOR; Z iff the statement ends
                ; A bare `COLOR` is `Missing operand` (ERR 24 on both references), not a re-apply.
                jp      z,scr_missing
                cp      ','                 ; "COLOR ,bg" -> fg omitted
                jr      z,scc_bg
                call    scc_eval            ; DE = foreground, validated 0..15
                ld      a,e
                ld      (CLR_SAVE),a        ; the shadow, not the sysvar
                call    scr_skip_comma
                jr      nz,scc_apply
scc_bg:
                call    p0_chrgtr           ; past the comma; Z at the statement's
                jr      z,scc_apply         ; end (00 or ':', CHRGTR's contract)
                cp      ','                 ; "COLOR fg,,border" -> bg omitted
                jr      z,scc_bd
                call    scc_eval            ; DE = background, validated 0..15
                ld      a,e
                ld      (CLR_SAVE+1),a      ; the shadow, not the sysvar
                call    scr_skip_comma
                jr      nz,scc_apply
scc_bd:
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past the comma; Z iff the statement ends
                ; A trailing comma is `Missing operand`: `COLOR 15,4,` and
                ; `COLOR ,,` are ERR 24 on both references.
                jp      z,scr_missing
                call    scc_eval            ; DE = border, validated 0..15
                ld      a,e
                ld      (BDRCLR),a          ; not shadowed: stored last, and nothing
                                            ; between here and the commit can fail
scc_apply:
                ; Surface a deferred type mismatch before committing: `COLOR 7,"A"`
                ; evals to 0 with TMISMATCH pending, which passes the 0..15 test.
                ld      ix,p0_check_expr_errors
                call    p1cb                ; TMISMATCH -> ERR 13, before any store
                push    hl
                ld      hl,(CLR_SAVE)       ; (main's clr_commit) publish the shadow:
                ld      (FORCLR),hl         ; FORCLR+BAKCLR are adjacent
                ; COLOR also sets ATRBYT to the foreground (COLOR 5 -> 5; COLOR ,1
                ; leaves it at the fg), as the reference does.
                ld      a,l                 ; L = the fg just published as FORCLR
                ld      (ATRBYT),a
                ld      a,(SCRMOD)          ; CHGCLR wants the current screen mode
                ld      ix,CHGCLR
                call    p1cb
                jp      ls_pop_exec         ; main's `jp pop_exec`

; scc_eval (main's clr_eval): evaluate a COLOR component and require 0..15.
; out: E = the value, D = 0. Anything else raises and does not return.
; 16 is the first illegal value and `COLOR 256` is ERR 5 too, so the high byte is
; tested first (256's low byte is 0). A pending error comes first: `COLOR=NEW` /
; `COLOR=` / `COLOR=,1` are Syntax error on both references, where eval leaves the error pending
; with a junk -1.
scc_eval:
                ld      ix,p0_eval
                call    p1cb
                ld      ix,p0_check_expr_errors
                call    p1cb
                ld      a,e                 ; 16..255 has a bit in $F0, and the
                and     $F0                 ; high byte joins the test (256 has a
                or      d                   ; low byte of 0 and must not pass)
                ret     z                   ; 0..15 -> good (E = it, D = 0)
                jp      ls_illegal          ; ERR 5 Illegal function call

; ===========================================================================
; WIDTH <columns>   (main's ex_width)
; ===========================================================================
; Records the line length in LINLEN and in the active mode's per-mode default
; (LINL40 for SCREEN 0 and every graphics mode, LINL32 for SCREEN 1), then
; re-inits the screen so the new width is programmed into the VDP.
scr_width:
                ld      ix,p0_stmt_bare_end
                call    p1cb                ; past WIDTH; Z iff the statement ends
                jp      z,scr_missing       ; bare WIDTH -> ERR 24
                ; eval, the deferred-error check and the byte coercion, in that
                ; order: `WIDTH 70000+0*(1/0)` is Division by zero (the
                ; expression's error wins; on both references), `WIDTH "40"` Type mismatch, then ERR 6
                ; past int16, ERR 5 at 256..
                ld      ix,p0_eval_byte_checked
                call    p1cb                ; A = the width
                ld      b,a
                dec     a                   ; C = width - 1: `WIDTH 0` wraps to 255,
                ld      c,a                 ; so one test refuses it and too-wide
                ; The bound and its slot depend on the mode (measured on the
                ; VG-8020): 1..32 in SCREEN 1 (LINL32), 1..40 in every other mode
                ; (LINL40). LINL40/LINL32 are adjacent: one `ld de` plus an `inc de`.
                ld      de,LINL40
                ld      a,(SCRMOD)
                dec     a                   ; SCRMOD 1 = text-2
                ld      a,40-1              ; (no flags -- the `dec a` Z survives)
                jr      nz,scw_bound
                inc     de                  ; -> LINL32
                ld      a,32-1
scw_bound:
                cp      c
                jp      c,ls_illegal        ; width-1 > max-1, or `WIDTH 0` -> ERR 5
                ; A WIDTH to the width already in force is a no-op on the VG-8020
                ; (the screen and the cursor are kept). Tested against LINLEN, not
                ; the per-mode cell; nothing at all is written.
                ld      a,(LINLEN)
                cp      b
                jp      z,ls_exec           ; HL = the cursor
                ld      a,b
                ld      (LINLEN),a
                ld      (de),a              ; the mode's per-mode default
                ld      a,(SCRMOD)
                push    hl
                ld      ix,CHGMOD
                call    p1cb                ; re-init the screen at the new width
                xor     a                   ; and BASIC's print column with it
                ld      (TTYPOS),a          ; (POS(0) is 0 after WIDTH on the VG-8020,
                                            ; where CLS and SCREEN leave it alone)
                                            ; Evidence: scratchpad/screencsr_measure.out.
                ld      ix,p0_key_repaint
                call    p1cb                ; the re-init cleared row 23
                jp      ls_pop_exec         ; main's `jp pop_exec`
