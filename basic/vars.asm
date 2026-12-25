; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; vars.asm -- variable names, typed variable access, and variable reset.
;
; What is here: the variable-name scan (var_name_key reads a name and its type
; suffix into a two-character key plus a type; is_ident_cont); a statement's target and
; its stores (ptr_get, tgt_parse, str_target_parse, inp_store); deftbl_lookup; the
; numeric-item reader of INPUT # (ni_numitem); parse_lineno; and the resets (rnd_reset,
; clear_vars).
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
; Plain range compares rather than skip_spaces + is_letter + a digit test;
; skip_spaces is called only on a space or below.
is_ident_cont:
                ld      a,(hl)
                cp      ' '+1
                call    c,skip_spaces       ; A = the first other byte, HL on it
                cp      '0'
                jr      c,iic_no
                cp      '9'+1
                ret     c                   ; digit -> CF set
                cp      'A'
                jr      c,iic_no
                cp      'Z'+1
                ret     c                   ; upper-case letter -> CF set
                cp      'a'
                jr      c,iic_no
                cp      'z'+1               ; lower-case letter -> CF set
                ret
iic_no:
                or      a                    ; CF clear
                ret

; --- lineno_read: the line number at HL -> BC; HL behind its last digit, blanks between them passed over. It takes no digit
; that would make it more than 65529 (LINENO_CEIL). DE is kept, A changes.
lineno_read:
                ld      bc,0
lnr_next:
                push    hl
                ld      hl,-LINENO_ACC_STOP
                add     hl,bc
                pop     hl
                ret     c
                push    hl                  ; its end, if no digit follows
                call    skip_spaces
                sub     '0'
                cp      10
                jr      nc,lnr_end
                inc     hl
                ex      (sp),hl
                ld      h,b
                ld      l,c
                add     hl,hl
                add     hl,hl
                add     hl,bc
                add     hl,hl
                ld      c,a
                ld      b,0
                add     hl,bc
                ld      b,h
                ld      c,l
                pop     hl
                jr      lnr_next
lnr_end:
                pop     hl
                ret

; --- parse_lineno: a stored line's own number -> BC, HL at the line's text. One blank behind the number belongs to it, not behind
; line 0; with nothing but blanks behind it the line has no text. AUTO's `*` is not part of the line either.
parse_lineno:
                call    lineno_read
                push    hl
                call    skipsp_test
                pop     de
                ret     z                   ; HL on the line's 0
                ex      de,hl
                ld      a,(AUTFLG)
                cp      '*'
                jr      nz,pl_blank
                cp      (hl)
                jr      nz,pl_blank
                inc     hl
pl_blank:
                ld      a,(hl)
                cp      ' '
                ret     nz
                ld      a,b
                or      c
                ret     z
                inc     hl
                ret

                include "basic/linerefs.asm"

                include "basic/read.asm"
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
                ds      $4601 - $, $00
newstt:
                jp      newstt_go

; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------
; in:  HL = cursor at the first name char (guaranteed a letter).
; out: B = name0 (upcased), C = name1 (upcased letter / digit, or 0). HL is
;      advanced past the whole name + any type-suffix char. Clobbers A.
; The name may contain spaces at any position; on the no-suffix path HL comes back
; past the name's trailing spaces too (the skip in is_ident_cont runs before
; vnk_more decides the name has ended). The suffix path (vnk_eat) does not skip, so
; tgt_parse's own skip_spaces is still needed for `A$ (1)`.
; In the crunched stream a name's letters are already upcased and its digits are
; kept verbatim (see the tokeniser's identifier path), so this walks plain ASCII.
var_name_key:
                ld      a,(hl)
                call    upcase
                ld      b,a                 ; name0
                inc     hl
                ld      c,0                 ; name1 default (single-char name)
                call    is_ident_cont       ; skips spaces first
                jr      nc,vnk_suffix       ; so `A B` gives name1 = 'B'
                call    is_letter
                ; is_letter preserves A and is_ident_cont only compares, so a digit
                ; second char is still in A: no reload.
                jr      nc,vnk_set2         ; digit second char -> verbatim, no upcase
                call    upcase
vnk_set2:
                ld      c,a                 ; name1
                inc     hl
vnk_more:
                call    is_ident_cont       ; skip any 3rd+ name chars
                jr      nc,vnk_suffix       ; and spaces between them
                inc     hl
                jr      vnk_more
; vnk_suffix: resolve the type into (VARTYPE) (sysvars.inc). `%` `!` `#` `$` are eaten;
; with no suffix HL stays on the following char.
vnk_suffix:
                ld      a,(hl)              ; optional type suffix
                cp      '%'
                jr      z,vnk_pct
                cp      '!'
                jr      z,vnk_bang
                cp      '#'
                jr      z,vnk_hash
                cp      '$'
                jr      z,vnk_dollar
                ; No suffix: the type is the DEFtbl default for name0 (B, kept through
                ; the name walk). deftbl_lookup preserves BC/DE/HL.
                call    deftbl_lookup       ; A = DEFtbl default for name0 (B)
                ld      (VARTYPE),a         ; a DEFSTR letter gives 3, a string
                ret                         ; HL not advanced
vnk_pct:
                ld      a,2
                jr      vnk_type_eat
vnk_bang:
                ld      a,4
                jr      vnk_type_eat
vnk_hash:
                ld      a,8
                jr      vnk_type_eat
vnk_dollar:
                ; `$` stores DEFTBL_STR, the code a DEFSTR'd unsuffixed name already
                ; carries, so every reader handles it the same way: `NEXT A$` matches no
                ; FOR frame, `FOR A$=` shares the DEFSTR guard, and a `$` name in a
                ; numeric factor gives Type mismatch (both references;
                ; docs/spec-basic-forvar.md §4.2).
                ld      a,DEFTBL_STR
vnk_type_eat:                               ; shared tail: A = the type
                ld      (VARTYPE),a
vnk_eat:
                inc     hl
                ret

                ; CHRGTR ($4666), MS-BASIC's published text walker (MSX2 Technical Handbook, ch.2),
                ; for code outside BASIC. Body: basic/files.asm.
                ds      $4666 - $, $00
chrgtr_ent:     jp      zb_chrgtr           ; $4666

; ===========================================================================
; The target of a statement: a variable or an array element, found or made once, before the value is worked out,
; as the references do (evidence/progflow_probe.out: PTRGET comes first in LET, FOR, READ, SWAP, MID$). Its address stays
; good until the store: working out a value makes no variable, and an array it makes goes behind the others.

; --- ptr_get: the variable or array element named at HL, made if it does not exist ---
; in:  HL = the name's first letter.
; out: DE = its value (a string: its descriptor), A = its type, HL past the reference and the blanks behind it.
; Clobbers BC, IX.
ptr_get:
                call    vnk_paren           ; BC = the name, (VARTYPE) = its type; Z: `(` follows
                jr      z,ptg_ary
ptg_scalar:                                 ; FOR's, which takes no element: BC, (VARTYPE) as var_name_key leaves them
                push    hl
                ld      a,(VARTYPE)
                call    var_alloc_or_find
                inc     hl
                inc     hl
                inc     hl
                ex      de,hl
                pop     hl
                jr      ptg_type
ptg_ary:
                call    ary_op0_vt          ; makes the array on its first use
ptg_type:
                ld      a,(ARY_TYPE)
                ret

; --- tgt_parse: ptr_get for a target that is filled later: (TGT_ADDR) = its value, (VARTYPE) = its type.
tgt_parse:
                call    ptr_get
                ld      (TGT_ADDR),de
                ld      (VARTYPE),a         ; a subscript has left its own there
                ret

; --- str_target_parse: tgt_parse for a string target; any other is Type mismatch.
str_target_parse:
                call    tgt_parse
                cp      DEFTBL_STR
                ret     z
                jp      type_mismatch_error

; --- inp_store: the number val_read gave (FACTYP; DE or DAC) into (TGT_ADDR), a target of type (VARTYPE).
inp_store:
                ld      hl,(TGT_ADDR)
                ld      a,(VARTYPE)
                jp      var_store_val

; --- ni_numitem: one numeric INPUT # item into STRSCR = [len][bytes], any device ---
; Same rules as disk/fat.asm din_num (measured on the CF-3300); the VG-8020
; contradicts the tape's old field rule.
; Rules: leading blanks, CRs and LFs are skipped, but an LF turns blank-skipping off (a
; blank after it ends an empty item and stays, a comma ends one and is taken); the item
; ends at a blank, a comma or a CR; an LF inside it is skipped; then the blanks after it
; are eaten and one comma, or one CR with its LF; any other byte stays for the next
; read (put back).
; out: CF set only when the end came before any byte (STRSCR empty).
;      Byte source: ni_take / ni_peek (basic/files.asm).
; Evidence: evidence/AE_casnum.out.
ni_numitem:
                xor     a
                ld      (STRSCR),a
                call    ni_peek
                ret     c                   ; already at the end: no item (Input past end)
nnm_lead:
                call    ni_peek
                jr      c,nnm_empty         ; the end after skipping: an empty item
                cp      ' '
                jr      z,nnm_skip
                cp      $0D
                jr      z,nnm_skip
                cp      $0A
                jr      nz,nnm_body
                call    ni_take             ; an LF: from here on no blank is skipped
nnm_lf:
                call    ni_peek
                jr      c,nnm_empty
                cp      ' '
                jr      z,nnm_empty         ; a blank: an empty item, the blank left unread
                cp      ','
                jr      z,nnm_lftake        ; a comma: an empty item, the comma taken
                cp      $0D
                jr      z,nnm_lfskip
                cp      $0A
                jr      nz,nnm_body
nnm_lfskip:
                call    ni_take    
                jr      nnm_lf
nnm_lftake:
                call    ni_take    
nnm_empty:
                xor     a                   ; CF clear, STRSCR empty: 0
                ret
nnm_skip:
                call    ni_take    
                jr      nnm_lead
; MS-BASIC's "unsigned HL to single precision" location ($46FF): DAC := HL (0..65535) as a single,
; VALTYP 4. A disk ROM's LOF / LOC (the NMS 1200's) builds a file's size through it (CALBAS).
; Measured on the reference: evidence/AE_nmscalbas_ref.out. IX and ARG are kept, as there: the NMS 1200 calls it
; twice with one IX (CALBAS's address), and its LOF keeps a product in ARG between the two.
    IF BASICINT_PINS
                ds      $46FF - $, $00
ms_uhl_ent:                                 ; $46FF
                jp      uhl_sng             ; (basic/float-arith.asm)
    ENDIF
nnm_body:
                call    ni_peek
                jr      c,nnm_ok            ; the end closes the item
                cp      ' '
                jr      z,nnm_tail
                cp      ','
                jr      z,nnm_tail
                cp      $0D
                jr      z,nnm_tail
                call    ni_take             ; A = the byte
                cp      $0A                 ; an LF inside a number is skipped
                call    nz,ni_put
                jr      nnm_body
nnm_tail_take:
                call    ni_take             ; a blank after the number
nnm_tail:
                call    ni_peek
                jr      c,nnm_ok
                cp      ' '
                jr      z,nnm_tail_take
                cp      ','
                jr      z,nnm_eat
                cp      $0D
                jr      nz,nnm_ok           ; the NEXT item's byte: leave it
                call    ni_take             ; the CR ...
nnm_crlf:                                   ; (ni_stritem enters here, CR taken)
                call    ni_peek
                jr      c,nnm_ok
                cp      $0A
                jr      nz,nnm_ok
nnm_eat:
                call    ni_take             ; ... and its LF, or the comma
nnm_ok:
                or      a
                ret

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

    IF BASICINT_PINS
; $4756, MS-BASIC's "a number 0..32767" (a disk ROM's OPEN ,LEN=)
                ds      $4756 - $, $00
                jp      ms_posint
    ENDIF
; --- usr_fcerr: $475A, the published "Illegal function call" entry ----------------
; Every USRTAB vector holds this address at power-on
; (read with PEEK on the VG-8020), so an un-DEF'd USR raises error 5;
; machine code may also call it. Pinned at $475A.
                ds      $475A - $, $00
usr_fcerr:
                ld      a,5                 ; Illegal function call
                jp      raise_error

; ti_fill -- BC+1 bytes from HL := 0 (trap_init's). Clobbers BC, DE, HL.
ti_fill:
                ld      (hl),0
                ld      d,h
                ld      e,l
                inc     de
                ldir
                ret

; ary_erase: BC = the name, A = the type. The array goes and the ones after it move down; none by that name
; is Illegal function call. Clobbers A, BC, DE, HL.
ary_erase:
                call    ary_find
                jp      nc,ev_f_ifc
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

; =============================================================================
; Array-element address correction (docs/spec-basic-arrays-slice4b-scalar-
; reloc.md §13a). basic/arrays.asm's ex_let_arr / ex_let_arr_str call these;
; the low region and page 1 are the main ROM's co-mapped slot-0 pages, so it is
; an ordinary same-bank `call`.
;
; A scalar insertion shifts everything at/above ARYTAB up by the amount ARYTAB
; itself moves. ary_snapshot_offset (called after ary_op0_resolve, before the
; RHS is evaluated) captures OFFSET = ARYTAB_before - elem_addr and pushes it as
; one word. ary_apply_offset / ary_apply_offset_hl_sub (called after the RHS)
; re-read ARYTAB and return ARYTAB_now - OFFSET, the corrected element address.
; Two apply variants because the call sites differ in live registers:
; ex_let_arr has the cursor in IX and the RHS int value in DE (DE survives), so
; the plain variant clobbers HL and returns the address in HL; ex_let_arr_str
; has the cursor in HL, so the _hl_sub variant preserves HL and returns the
; address in DE.
; =============================================================================

; --- string-variable store (own-design; see PROVENANCE.md) -----------------
; String scalars are entries in the same chain as numeric scalars and arrays
; (docs/spec-basic-arrays-slice4c-string-scalar-unification.md §3c).
; The type is part of the name, so `A` and `A$` are independent.

; --- str_get_key: BC = key -> HL = descriptor [len][ptr] ---------------------
; Read-only: op=4 (SCALAR_FIND) never inserts, so a read never creates an unset
; variable. Returns HL -> STR_EMPTY (a len-0 descriptor) on a miss, so the
; caller always has a printable/copyable value. Clobbers A, B, C, D, E, H, L.
str_get_key:
                ld      a,DEFTBL_STR
                call    var_find_typed      ; CF + HL = the entry / CF clear: unset
                jr      nc,sgk_empty        ; unset -> STR_EMPTY
                ld      de,3
                add     hl,de               ; HL -> descriptor (entry+3, past
                                            ; [name0][name1][type])
                ret
sgk_empty:
                ld      hl,STR_EMPTY        ; len-0 descriptor (uninitialised = "")
                ret
STR_EMPTY:      db      0                   ; a shared empty-string descriptor

; --- rnd_reset: RND's 14-digit state := S0 -----------------------------------
; The VG-8020 resets it on power-on, NEW, CLEAR, RUN and a typed program line
; (docs/keywords/RND.md). clear_vars covers the first four; store_line calls
; this for the fifth. Clobbers BC, DE, HL.
rnd_reset:
                ld      hl,RND_S0_PACKED
                ld      de,RND_SEED
                ld      bc,7
                ldir
                ret

; --- clear_vars: empty the numeric AND string tables (called at INIT / RUN) --
; Resets the control-flow frames, event traps, DEFtbl, RND state and string heap.
; Variables themselves are cleared by vars_reset (see the end of clear_vars).
; Clobbers A, BC, HL.
clear_vars:
                ; Evidence: docs/spec-basic-direct-ctrl.md §4.
                ; Empty the FOR and GOSUB frame stacks. There are exactly four
                ; call sites (cold boot in interp.asm init, RUN, NEW, CLEAR) and
                ; the VG-8020 resets on all four: a live direct-mode FOR frame
                ; does not survive NEW or CLEAR but does survive the end of the
                ; typed line. One call empties the whole pool from STKTOP
                ; down, which CLEAR has moved before it comes here
                ; (docs/control-stack.md §1).
                call    ctl_reset
                ; Disarm the event traps too: an armed ON INTERVAL trap does not
                ; fire after CLEAR on the VG-8020. trap_init already runs on cold boot and RUN, so this adds NEW
                ; and CLEAR and is idempotent on the others.
                ; Evidence: evidence/clrarm_probe.py.
                call    trap_init
                ; CLEAR in direct mode, then CONT, is `Can't CONTINUE` on the
                ; VG-8020 and the CF-3300. Every caller ends the CONT resume
                ; point, so it is dropped here once (NEW keeps its own store
                ; because LOAD reaches new_prog without passing through here).
                ld      hl,0
                ld      (OLDTXT),hl
                ld      hl,DEFTBL           ; reset every letter's default type
                ld      b,26                ; to DOUBLE (8) -- DEFINT/SNG/DBL/STR are
                ld      a,8                 ; re-established by re-running their statements
cv_deftbl:                                  ; (RUN clears here first, then the program's
                ld      (hl),a              ;  DEF lines run); consulted by var_name_key
                inc     hl                  ;  at every variable reference
                djnz    cv_deftbl
                call    rnd_reset           ; RND state to S0 on NEW/CLEAR/RUN and cold boot
                ; Reset the string heap and temp-descriptor stack (heap_reset, in
                ; the low region, basic/str-engine.asm; reached by an in-slot
                ; call). vars_reset in basic/arrays.asm also calls heap_reset, so a
                ; bare relink (store_line edit / CLOAD, which does not run
                ; clear_vars) gets its own heap reset: string scalars are
                ; chain-resident and relink's vars_reset wipes their descriptors.
                call    heap_reset
                ; ERRFLG/ERRLIN are not reset here: the reference preserves
                ; ERR/ERL across NEW/CLEAR/RUN until the next error, zeroing them
                ; only at cold boot, so the zero lives in `init` (interp.asm)
                ; (docs/spec-basic-error-handling-s2a-packet.md §4 correction).
                ; vars_reset is not called here: it starts the variables at VARTAB,
                ; and at cold INIT clear_vars runs before new_prog sets VARTAB, so
                ; VARTAB is still power-on RAM garbage. INVARIANT: every clear_vars
                ; caller resets the scalar and array regions itself after
                ; establishing VARTAB -- init -> new_prog (jp vars_reset),
                ; NEW -> jp new_prog, run_prog / ex_clear -> explicit vars_reset.
                ret

; --- RND_S0_PACKED: the RND power-on/reset seed -------------------------------
; (recovered black-box from the VG-8020, §15.1.)
; S0=40649651372358 as 7 bytes of packed BCD (2 digits/byte, MSD-first, the
; nibble convention of arga_pack_fac's FAC-mantissa packing). Pure data, used
; only by rnd_reset; clear_vars ends in `ret`, so nothing falls through to it.
RND_S0_PACKED:  db      $40,$64,$96,$51,$37,$23,$58
