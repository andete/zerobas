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
; var_name_key's first instructions, for the room behind the pin
var_name_key:
                call    H_PTRG
                ld      a,(hl)
                and     $DF                 ; a letter: upper case
                jp      vnk_rest
                ds      $4601 - $, $00
newstt:
                jp      newstt_go

; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------
; in:  HL = cursor at the first name char (guaranteed a letter).
; out: B = name0 (upcased), C = name1 (upcased letter / digit, or 0). HL is
;      advanced past the whole name + any type-suffix char. A = (FACTYP) = the type.
; The name may contain spaces at any position; on the no-suffix path HL comes back
; past the name's trailing spaces too (the skip in is_ident_cont runs before
; vnk_more decides the name has ended), and so does the path with a suffix.
; Evidence: probes/basic/answers/namespace.bas.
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
                or      a
                jr      z,vnk_default       ; a `"` is no suffix
                push    af
                rst     $10                 ; past it and the spaces behind it: `A$ (1)` is an element
                pop     af
                jr      vnk_type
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
                ; for code outside BASIC. Body: cxt, below.
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    34
                include "basic/mcl.asm"
MCL_PART        defl    7
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    28
                include "basic/mcl.asm"
    ENDIF
                ds      $4666 - $, $00
chrgtr_ent:     jp      cxt                 ; $4666

; ===========================================================================
; The target of a statement: a variable or an array element, found or made once, before the value is worked out,
; as the references do (evidence/progflow_probe.out: PTRGET comes first in LET, FOR, READ, SWAP, MID$). Its address stays
; good until the store: working out a value makes no variable, and an array it makes goes behind the others.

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

; isc_slow -- ISCNTC and CKCNTC, and the run loop between two statements, with INTFLG not 0 (iscntc, basic/biosfnk.asm, is the
; front). 3 is CTRL-STOP: the break below. Anything else is STOP: the pause, which another STOP ends, and then A = 4 and INTFLG 0, or
; CTRL-STOP, and then the break. BC, DE, HL kept; interrupts on.
; Evidence: evidence/stopinput_a.out, evidence/brkcont_probe.out.
isc_slow:
                cp      3
                call    nz,stop_pause       ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz
                jp      rp_break

; --- str_target_parse: ptr_named for a string target; any other is Type mismatch.
str_target_parse:
                call    ptr_named
                jp      str_only

                include "basic/math-consts.inc"

; MS-BASIC's "unsigned HL to single precision" location ($46FF): DAC := HL (0..65535) as a single,
; VALTYP 4. A disk ROM's LOF / LOC (the NMS 1200's) builds a file's size through it (CALBAS).
; Measured on the reference: evidence/AE_nmscalbas_ref.out. IX and ARG are kept, as there: the NMS 1200 calls it
; twice with one IX (CALBAS's address), and its LOF keeps a product in ARG between the two.
                ds      $46E6 - $, $00
con_marks:                                  ; $46E6: cxt
                db      CON_TOKEN,CONX_TOKEN
sl_full:                                    ; a line does not fit (basic/linestore.asm; the links are right again before the error)
                call    relink
                jp      out_of_memory
; sav_tokens -- SAVE to a disk: file 0 opened with mode $80, then H.BINS writes and closes it (it drops its return word and returns to
; the one under it). D = the device, HL = the text, which H.BINS gets as well.
sav_tokens:
                ld      e,$80
                call    file_open0
                push    hl
                ld      bc,stk_back
                push    bc
                call    H_BINS
                pop     bc                  ; unclaimed: the continuation is still stacked
stk_back:
                ei
                pop     hl
                ret
; (sav_tokens belongs with basic/filestmt.asm; it sits here for room.)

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
; --- eval_any: eval for a caller that takes either type ---------------------
; out: as eval; FACTYP = 3 for a string, and then STRPTR -> its descriptor.
eval_any:
                call    ev_arg              ; (a call: the stack is as deep as on the references, FRE(0) shows it)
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

; --- ev_f_con: the number CHRGTR ($4666) has read, for an evaluator that starts at $46E6; the text goes on at CONTXT.
ev_f_con:
                ld      hl,CONTYP
                ld      a,(hl)
                inc     hl
                call    vlf_value
                ld      hl,(CONTXT)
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
                call    lpt_flush           ; an unfinished line on the printer ends here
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
                jp      move_7              ; ERR and ERL stay, as on the references

; --- RND_S0_PACKED: the RND power-on/reset seed -------------------------------
; (recovered black-box from the VG-8020, §15.1.)
; S0=40649651372358 as 7 bytes of packed BCD (2 digits/byte, MSD-first, the
; nibble convention of arga_pack_fac's FAC-mantissa packing). Pure data, used
; only by clear_vars.
RND_S0_PACKED:  db      $40,$64,$96,$51,$37,$23,$58
