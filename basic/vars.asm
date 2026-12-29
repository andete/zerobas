; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; vars.asm -- variable names, typed variable access, and variable reset.
;
; What is here: the variable-name scan (var_name_key reads a name and its type
; suffix into a two-character key plus a type; is_ident_cont); a statement's target and
; its stores (ptr_get, str_target_parse); deftbl_lookup;
; parse_lineno; and the reset (clear_vars).
;
; The variable table's layout and its search are in basic/varfind.asm and basic/varwalk.inc.
;
; Names are significant to two characters (public MSX-BASIC language reference):
; `name0` is the first letter, `name1` the second name char (letter or digit) or 0 for
; a single-char name. Any 3rd+ name characters and a trailing type suffix
; (`% ! # $`) are consumed but do not enter the key, so e.g. `SCORE`, `SC` and `SCX`
; all map to key (`S`,`C`); the type comes from the suffix, else from the per-letter
; DEFtbl.
;
; Clean-room: original code. Variable *semantics* (2
; significant characters, default 0) follow the public MSX-BASIC language
; reference; the table layout is our own choice (see PROVENANCE.md). No
; disassembly.
;
; Numeric variables are typed: a variable's identity is (name0, name1, resolved
; type), the type coming from the suffix (`%` 2 int, `!` 4 single, `#` 8 double)
; or else the per-letter DEFtbl default. `A`, `A%`, `A!`, `A#` are up to 4 distinct
; entries, stored as variable-width entries [name0:1][name1:1][type:1][value: 2/4/8].
; The chain is program text -> scalars -> arrays -> free -> string heap;
; var_find_typed and var_alloc_or_find search and extend it (basic/varfind.asm).

; --- is_ident_cont: skip spaces at (HL), then CF set iff an ident-cont char --
; A cursor scan, not a predicate on A.
;   in:  HL = cursor.
;   out: HL on the first non-space byte, A = that byte, CF set iff it is a
;        letter 'A'..'Z'/'a'..'z' or a digit '0'..'9'.
; A space inside a variable name is insignificant (as on the VG-8020 and CF-3300):
; `AB=7 : PRINT A B` reads the variable AB, `NEXT A B` closes a `FOR AB` loop, and
; `A B$` keys as `AB$`. The skip lives in this one routine so every variable
; reference shares it. The space stays in the stored line; only the parser ignores it
; (docs/spec-basic-namspc.md).
; The character set is unchanged: `.` is not accepted here (the tokeniser and
; executor charsets differ, see PROVENANCE.md), so `B .5` stays a Syntax error.
; skip_spaces is called only on a space or below.
is_ident_cont:
                ld      a,(hl)
                cp      ' '+1
                call    c,skip_spaces       ; A = the first other byte, HL on it
                cp      '0'
                jr      c,iic_letter
                cp      '9'+1
                ret     c
iic_letter:
                jp      is_letter

; --- lineno_read: the line number at HL -> DE; HL behind its last digit, blanks between them passed over. It takes no digit
; that would make it more than 65529 (LINENO_CEIL). BC is kept, A changes.
lineno_read:
                ld      de,0
lnr_next:
                push    hl
                ld      hl,-LINENO_ACC_STOP
                add     hl,de
                pop     hl
                ret     c
                push    hl                  ; its end, if no digit follows
                dec     hl
                rst     $10
                sub     '0'
                cp      10
                jr      nc,lnr_end
                inc     hl
                ex      (sp),hl
                call    de_x10
                pop     hl
                jr      lnr_next
lnr_end:
                pop     hl
                ret

; --- parse_lineno: a stored line's own number -> DE, HL at the line's text. One blank behind the number belongs to it, not behind
; line 0; with nothing but blanks behind it the line has no text. AUTO's `*` is not part of the line either.
parse_lineno:
                call    lineno_read
                push    hl
                call    skipsp_test
                pop     bc
                ret     z                   ; HL on the line's 0
                ld      h,b
                ld      l,c
                ld      a,(AUTFLG)
                cp      '*'
                jp      nz,pl_blank
                cp      (hl)
                jp      nz,pl_blank
                inc     hl
                jp      pl_blank

                include "basic/linerefs.asm"

                include "basic/read.asm"
; --- PDL(n) / PAD(n): analog input devices ------------------------------
; Evidence: docs/spec-basic-input-devices.md §9.
; Thin wrappers over C-BIOS's GTPDL ($00DE) / GTPAD ($00DB), which keep no register.
fn_pdl:                                     ; PDL(n): 0..255 paddle dial position
                ld      b,13                ; 1..12
                call    fn_max
                or      a
                jp      z,err_illegal
                call    GTPDL
                jp      ev_ret_e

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

; --- for_push: the value in hand onto the stack in the loop's type, 2 or 8 bytes. Out: A = its sign in bit 7, Z = it is 0,
; HL = the text behind it. Clobbers BC, DE.
for_push:
                call    for_type
                cp      2
                jr      z,fpu_int
                call    vsf_float_coerce    ; a single variable's loop: the limit and the step are rounded to a single too
                call    dac_dbl
                pop     bc
                ld      hl,DAC+7
                ld      a,4
fpu_lp:
                ld      d,(hl)
                dec     hl
                ld      e,(hl)
                dec     hl
                push    de
                dec     a
                jr      nz,fpu_lp
                or      e                   ; the lead byte: 0, or the sign in bit 7
                jr      fpu_end
fpu_int:
                call    fac_to_int_strict
                pop     bc
                push    de
                ld      a,d
                or      e
                ld      a,d
fpu_end:
                push    bc
                ld      hl,(TEMP2)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    15
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    5
                include "basic/circle.asm"
    ENDIF
; var_name_key's first instructions, for the room behind the pin
var_name_key:
                call    H_PTRG
                ld      a,(hl)
                and     $DF                 ; a letter: upper case
                jr      vnk_rest
                ds      $4601 - $, $00
newstt:
                jp      newstt_go

; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------
; in:  HL = cursor at the first name char (guaranteed a letter).
; out: B = name0 (upcased), C = name1 (upcased letter / digit, or 0). HL is
;      advanced past the whole name + any type-suffix char. A = (FACTYP) = the type.
; The name may contain spaces at any position; on the no-suffix path HL comes back
; past the name's trailing spaces too (the skip in is_ident_cont runs before
; vnk_more decides the name has ended). Behind a type suffix nothing is skipped, so
; vnk_paren's skip_spaces is still needed for `A$ (1)`.
; In the crunched stream a name's letters are already upcased and its digits are
; kept verbatim (see the tokeniser's identifier path), so this walks plain ASCII.
vnk_rest:
                ld      b,a                 ; name0
                inc     hl
                xor     a
                ld      (DIMFLG),a          ; a name outside DIM; the published flag, as on the references
                ld      c,a                 ; name1 default (single-char name)
                call    is_ident_cont       ; skips spaces first
                jr      nc,vnk_suffix       ; so `A B` gives name1 = 'B'
                call    upcase              ; a digit stays as it is
                ld      c,a                 ; name1
                inc     hl
vnk_more:
                call    is_ident_cont       ; skip any 3rd+ name chars
                jr      nc,vnk_suffix       ; and spaces between them
                inc     hl
                jr      vnk_more
; vnk_suffix: resolve the type into (FACTYP), the published VALTYP, and A. So reading a name overwrites the type of a value in hand. `%` `!` `#` `$` are eaten;
; with no suffix HL stays on the following char.
vnk_suffix:
                ld      a,(hl)
                sub     '!'
                cp      5
                jr      nc,vnk_default
                push    hl
                add     a,low vnk_types
                ld      l,a
                ld      h,high vnk_types
                ld      a,(hl)
                pop     hl
                inc     hl
                or      a
                jr      nz,vnk_type
                dec     hl                  ; a `"` is no suffix
vnk_default:
                call    deftbl_lookup       ; the DEFtbl default for name0 (B); BC, DE and HL kept
vnk_type:
                ld      (FACTYP),a
                ret
; The types of `!`, `"`, `#`, `$`, `%`. `$` gives what a DEFSTR letter has, so every reader handles both the same way.
    IF (low $) > 251
                ds      256 - (low $), $00
    ENDIF
vnk_types:      db      4,0,8,DEFTBL_STR,2
    IF (high vnk_types) != (high (vnk_types+4))
                db      VNK_TYPES_CROSS_A_PAGE
    ENDIF

                ; CHRGTR ($4666), MS-BASIC's published text walker (MSX2 Technical Handbook, ch.2),
                ; for code outside BASIC. Body: basic/files.asm.
; --- eval_any: eval for a caller that takes either type ---------------------
; out: as eval; FACTYP = 3 for a string, and then STRPTR -> its descriptor.
eval_any:
                call    ev_arg              ; (a call: the stack is as deep as on the references, FRE(0) shows it)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    31
                include "basic/mcl.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
MCL_PART        defl    39
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    28
                include "basic/mcl.asm"
    ENDIF
                ds      $4666 - $, $00
chrgtr_ent:     jp      chrgtr              ; $4666

; ===========================================================================
; The target of a statement: a variable or an array element, found or made once, before the value is worked out,
; as the references do (evidence/progflow_probe.out: PTRGET comes first in LET, FOR, READ, SWAP, MID$). Its address stays
; good until the store: working out a value makes no variable, and an array it makes goes behind the others.

; inp_question -- `? ` and the typed line. Out: HL = the comma in front of it, Z: nothing but blanks. Does not come back
; from Ctrl-C and Ctrl-STOP.
inp_question:
                call    inp_qinlin          ; basic/basicrom.asm
                push    hl
                rst     $10
                or      a
                pop     hl
                ret

; --- isc_brk: Ctrl-C or Ctrl-STOP while INPUT waits ------------------------
; Answers `Break in <line>` as the VG-8020 does, and CONT asks the question again.
; The break is taken at the INPUT statement's own start (SAVTXT), and from any depth
; the way the error funnel leaves: SP back to the run loop's anchor (SAVSTK, set in
; program and direct mode), do_break's record and message, then the anchor's `ret`.
; isc_slow -- ISCNTC / CKCNTC with INTFLG != 0 (the page-0 front is iscntc,
; basic/biosfnk.asm). 3 -> the break, through isc_brk below (`Break in <line>` with
; SAVTXT, as the VG-8020 does at the USR line). 4 -> STOP's pause: first wait for the
; key UP (NEWKEY row 7, STOP = bit 4; INTFLG re-latches every frame it is down, and
; the VG-8020 does not return from one long press), then INTFLG is cleared and
; waited on: STOP again -> return A = 4 with INTFLG 0, CTRL-STOP -> the break. Any
; other value is returned as read. Interrupts are left ENABLED: the wait needs the
; keyboard interrupt.
; Evidence: evidence/stopinput_a.out.
isc_slow:
                cp      3
                jr      z,isc_brk
                cp      4
                ret     nz
                call    stop_pause          ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz                  ; A = 4
isc_brk:
                xor     a
                ld      (INTFLG),a          ; consumed, as the VG-8020's interpreter does
                call    KILBUF
                ld      hl,(SAVTXT)         ; CONT re-runs this INPUT
                jp      do_break            ; record, `Break in <line>`, the run over

; tap_ins -- B bytes (0 = 256) from the tape to HL. HL is behind them.
tap_ins:
                call    tap_in
                ld      (hl),a
                inc     hl
                djnz    tap_ins
                ret

; --- str_target_parse: ptr_named for a string target; any other is Type mismatch.
str_target_parse:
                call    ptr_named
                jp      str_only

                include "basic/math-consts.inc"

; MS-BASIC's "unsigned HL to single precision" location ($46FF): DAC := HL (0..65535) as a single,
; VALTYP 4. A disk ROM's LOF / LOC (the NMS 1200's) builds a file's size through it (CALBAS).
; Measured on the reference: evidence/AE_nmscalbas_ref.out. IX and ARG are kept, as there: the NMS 1200 calls it
; twice with one IX (CALBAS's address), and its LOF keeps a product in ARG between the two.
sl_full:                                    ; a line does not fit (basic/linestore.asm; the links are right again before the error)
                call    relink
                jp      out_of_memory
                ds      $46FF - $, $00
ms_uhl_ent:                                 ; $46FF
                jp      uhl_sng             ; (basic/float-arith.asm)
; trap_init: reset the whole ZTRAP table + all bookkeeping to zero -- every trap
; OFF, no handler, no pending, counters/gates clear. Called at cold boot (before
; any statement runs) and at RUN, so garbage RAM can never look like a phantom
; armed trap. The first fill clears
; FNKFLG..ONGSBF (TRAPPEND is ONGSBF, $FBD8, just past FNKFLG, 10 B): every KEY(n)
; is OFF after RUN, so FNKFLG must not divert a key. Clobbers A, BC, DE, HL.
trap_init:
                ld      hl,FNKFLG
                ld      bc,TRAPPEND-FNKFLG  ; FNKFLG..ONGSBF (= TRAPPEND), 11 B
                call    ti_fill
                ld      hl,ZTRAP
                ld      bc,ZTRAP_NENT*ZTRAP_ENTSZ-1
                jr      ti_fill
    IF TRAPPEND != FNKFLG+10
                db      TRAP_INIT_ASSUMES_ONGSBF_RIGHT_AFTER_FNKFLG
    ENDIF

; $4756, MS-BASIC's "a number 0..32767" (a disk ROM's OPEN ,LEN=)
KEY_PART        defl    1
                include "basic/key.asm"
evabs_float:
                ld      a,(FAC)
                and     $7F
                ld      (FAC),a
                ret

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

                ds      $4756 - $, $00
                jp      ms_posint
; --- usr_fcerr: $475A, the published "Illegal function call" entry ----------------
; Every USRTAB vector holds this address at power-on
; (read with PEEK on the VG-8020), so an un-DEF'd USR raises error 5;
; machine code may also call it. Pinned at $475A.
                ds      $475A - $, $00
usr_fcerr:
                jp      err_illegal

; ti_fill -- BC+1 bytes from HL := 0 (trap_init's). Clobbers BC, DE, HL.
ti_fill:
                ld      (hl),0
                ld      d,h
                ld      e,l
                inc     de
                ldir
                ret

; ary_erase: BC = the name, (FACTYP) = the type. The array goes and the ones after it move down; none by that name
; is Illegal function call. Clobbers A, BC, DE, HL.
ary_erase:
                call    ary_find
                jp      nc,err_illegal
                push    hl
                inc     hl
                inc     hl
                inc     hl
                call    ary_after
                ex      de,hl               ; DE = what follows
                ld      hl,(STREND)
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l                 ; BC = its length
                ex      de,hl
                pop     de
                ld      a,b
                or      c
                jr      z,arye_end
                ldir
arye_end:
                ld      (STREND),de
                ret

; --- deftbl_lookup: resolve a name's DEFtbl default type ---------------------
; in:  B = upcased name0 letter ('A'..'Z'). out: A = DEFTBL[B-'A'] (2 int / 4
; single / 8 double / DEFTBL_STR string). Preserves BC, DE, HL. The one home of
; the unsuffixed-name -> default-type rule, for var_name_key's no-suffix
; path. B must be a letter.
; DEFTBL's 26 bytes sit in one page (guard below), so only L is computed.
deftbl_lookup:
                push    hl
                ld      h,high DEFTBL
                ld      a,b
                add     a,low DEFTBL - 'A'
                ld      l,a
                ld      a,(hl)
                pop     hl
                ret
                include "basic/linestore.asm"
    IF (high DEFTBL) != (high (DEFTBL+25))
                db      DEFTBL_LOOKUP_ASSUMES_DEFTBL_IN_ONE_PAGE
    ENDIF

; --- string-variable store (own-design; see PROVENANCE.md) -----------------
; String scalars are entries in the same chain as numeric scalars and arrays
; (docs/spec-basic-arrays-slice4c-string-scalar-unification.md §3c).
; The type is part of the name, so `A` and `A$` are independent.

; --- clear_vars: empty the numeric AND string tables (called at INIT / RUN) --
; Resets the control-flow frames, event traps, DEFtbl, RND state and string heap.
; The variables go too: it ends in vars_reset.
; Clobbers A, BC, HL.
clear_vars:
                call    clear_1
clear_end:                                  ; no FOR and no GOSUB, no variables
                call    ctl_reset
                call    vars_reset
                call    hstke
                jp      H_FINP
clear_2:                                    ; MAXFILES has closed the files by then, and does not call H.CLEA
                ; An armed ON INTERVAL trap does not fire after CLEAR.
                ; Evidence: evidence/clrarm_probe.py@75c35e018.
                call    trap_init
                ; CLEAR in direct mode, then CONT, is `Can't CONTINUE`.
                ld      hl,0
                ld      (OLDTXT),hl
                ld      hl,DEFTBL           ; every letter's type is double (8) again; the program's DEFINT and
                ld      b,26                ; the others run after this
                call    H_LOPD
                ld      a,8
cv_deftbl:
                ld      (hl),a
                inc     hl
                djnz    cv_deftbl
                ld      hl,RND_S0_PACKED    ; RND begins again
                ld      de,RND_SEED
                ld      bc,7
                ldir
                ret                         ; ERR and ERL stay, as on the references

; --- RND_S0_PACKED: the RND power-on/reset seed -------------------------------
; (recovered black-box from the VG-8020, §15.1.)
; S0=40649651372358 as 7 bytes of packed BCD (2 digits/byte, MSD-first, the
; nibble convention of arga_pack_fac's FAC-mantissa packing). Pure data, used
; only by clear_vars.
RND_S0_PACKED:  db      $40,$64,$96,$51,$37,$23,$58
