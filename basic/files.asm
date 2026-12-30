; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; files.asm -- the main-ROM side of the Disk BASIC file-channel verbs, plus a number of
; other main page 1 routines.
; The disk work itself is done by disk.rom; what is here is
; the head of each verb and the plumbing around it:
;   * the crossings into the disk ROM: chan_gate / chan_gate_bare (the presence gate
;     the channel verbs share), hook_call;
;   * the channel table and its helpers: fch_use, fch_check,
;     fch_do_close_ch, fch_close_all;
;   * the statement heads ex_files / ex_lfiles, ex_kill, ex_name,
;     ex_copy, ex_new / new_prog, ex_line, ex_input / input_common,
;     ex_strig_stmt;
;   * the BASIC-service entries for code outside BASIC (zb_frmevl, zb_chrgtr,
;     zb_frestr, zb_error) and basicint_6cf3, at a fixed address;
;   * variable and array access shortcuts (ev_f_keyed, var_load_fac,
;     ary_resolve_fast).
;
; FILES / LFILES -- list the root-directory file names.
;
;   FILES  ["[drive:]pattern"]   list the root directory on the SCREEN
;   LFILES ["[drive:]pattern"]   list it on the PRINTER, one entry per line
;
; Output format (black-box, real National CF-3300 Disk BASIC v1.0): each entry
; renders as the 8.3 name in a fixed 12-char field -- 8-char name (space-padded) +
; '.' + 3-char extension (space-padded). Deleted ($E5) and volume/sub-dir entries
; are skipped; the listing stops at the first free ($00) directory slot. The two
; verbs differ (docs/spec-basic-lfiles.md):
;   * FILES  packs as many fields as fit the active text width, separated by a
;     single space, wrapping on the live cursor column (CSRX) against the active
;     width (LINLEN), so it gives 2 per line at WIDTH 29 and scales to any width;
;   * LFILES prints one entry per line, each field followed by a trailing space
;     and CR/LF, with no wrap arithmetic: the wrap reads the SCREEN cursor and
;     width, and a printer moves neither.
;
; Evidence: docs/lptverb-msx1-characterization.md §4, §4.2 (empty volume
; `File not found`, both references).
; A filespec argument filters with 8.3 '*'/'?' wildcards; no match prints nothing
; and raises ERR 53 `File not found`, for FILES as well. An empty, mounted, writable
; volume takes the same arm.
;
; The walk, the names on the screen and the errors are the disk ROM's (hk_files): here is only the call of its hook.
;
; Without a disk ROM FILES is Illegal function call.
;
; Clean-room: original code. FILES/LFILES *semantics* + the 8.3 field layout and
; the one-entry-per-line printer form from the MSX-BASIC language reference and
; black-box CF-3300 observation; the FAT12 directory walk reuses the engine's
; primitives (read_sector, in basic/fat-prim-body.inc,
; + the on-disk directory-entry layout, Microsoft FAT
; spec). No disassembly. See file-channel-protocol.md and basic/PROVENANCE.md
; §FILES.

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

; --- str_room: A = a length -> DE = that many bytes of string space (for length 0 the lowest one in use).
; Keeps A; clobbers BC, HL, IX. Out of string space is raised.
str_room:
                ld      c,a
                call    srm_try
                jr      nc,srm_ok
                push    bc
                call    str_gc
                pop     bc
                call    srm_try
                ld      a,ERRNO_STROOM
                jp      c,raise_now
srm_ok:
                ld      a,c
                ret
srm_try:                                    ; C = the length -> DE; CF: no room
                ld      hl,(FRETOP)
                ld      b,0
                or      a
                sbc     hl,bc
                ld      de,(STKTOP)
                rst     $20
                ret     c
                ld      (FRETOP),hl
                ex      de,hl
                inc     de                  ; (no string ends at $FFFF: CF stays clear)
                ret

; INSTR([p,]a$,b$) -> the 1-based place of b$ in a$, from place p (1) on; 0 if it is not there. The first argument's
; type tells the forms apart. a$ is held as one word (str_hold) while b$ is evaluated. Entered with HL on the token.
ev_f_instr:
                rst     $10
                rst     $08
                db      '('
                call    ev_logic
                rst     $28
                jr      nz,efi_place
                ld      de,1
                push    de                  ; [p]
                jr      efi_have_a
efi_place:
                call    get_byte_arg
                or      a
                jp      z,err_illegal
                push    de                  ; [p]
                rst     $08
                db      ','
                call    ev_arg
                call    str_only
efi_have_a:
                push    hl
                call    str_hold            ; HL = the word that keeps a$
                ex      (sp),hl             ; [p][a$]
                rst     $08
                db      ','
                call    ev_arg
                rst     $08
                db      ')'                 ; before the look at the type
                call    str_only
                ; Nothing is evaluated after b$, so its descriptor is used where it is.
                ex      (sp),hl
                pop     de                  ; the text
                pop     bc                  ; C = p
                push    de
                call    str_two             ; HL = a$'s descriptor, DE = b$'s
                call    instr_search        ; HL = the 1-based match, or 0
                ex      de,hl
                pop     hl
                jp      set_factyp2

; ===========================================================================
; String compare: the six relational operators on two string
; operands (spec-basic-string-compare.md). ev_rel (expr.asm) factors a comparison
; into "requested bits" (relop_bit + the compound-form merge) AND'd against an
; "actual bit" (1=less/2=equal/4=greater) from the two operands, as cmp16_bits
; does. This substitutes one thing: an unsigned-byte string comparator
; (str_cmp_bits) producing that same 1/2/4 encoding, plus a type-mismatch signal
; when a string meets a non-string.
;
; Clean-room: original code. Comparison semantics (unsigned byte-by-byte,
; shorter-is-less, case-sensitive, §2) are the standard MSX-BASIC string-ordering
; contract (public language reference), checked black-box on the Philips VG-8020
; (probes/basic/basic_probe_str_cmp.py). The relation-bit encoding is zerobas's own
; (matches cmp16_bits, expr.asm). No disassembly.
; ===========================================================================

; --- DSKO$ d,s: write the sector buffer to sector s --------------------------
; (docs/spec-basic-dskio.md.)
; H.DSKO is called as MS-BASIC calls it (HL past DSKO$, A = its byte): the disk ROM
; parses, writes and leaves through NEWSTT, as KILL (ex_kill). Unclaimed (no disk
; ROM): Illegal function call, before any argument is read.
                ; Evidence: evidence/AE_sliceB_hooks.out.

; --- hstke / hrunc: call H.STKE ($FEDA) / H.RUNC ($FECB), every register kept ---
; Software hands BASIC work through these hooks (MemMan's installer points H.STKE at
; its own code and restarts BASIC; a stock disk ROM patches H.RUNC in its INIT and
; rebuilds BASIC's memory layout from there). H.STKE is called on CLEAR, NEW, LOAD,
; RUN, a typed program line and an error, and once at the start of BASIC after the
; banner; never on a direct statement, GOTO, STOP, CONT or END. H.RUNC is called on
; NEW, a typed program line and RUN, and once in the cold start after the cartridge
; scan; not on CLEAR, MAXFILES, a direct statement or a direct error.
; Every register is kept: a hook may clobber anything, and the call sites sit
; mid-routine with live registers.
hrunc:
                push    hl
                ld      hl,H_RUNC
                jr      hook_call
; err_clean -- an error: the pool of temporary strings is empty, for the message or the handler, as on the references; then fn_none.
err_clean:
                ld      hl,TEMPPOOL
                ld      (TEMPPT),hl
                jp      fn_none
hstke:
                push    hl
                ld      hl,H_STKE
hook_call:
                push    af
                push    bc
                push    de
                call    hook_jp
                pop     de
                pop     bc
                pop     af
                pop     hl
                ret
; --- str_release_top: release a consumed temporary ---------------------------
; If STRPTR is the newest temp-stack entry, pop it, as the reference frees a
; temporary its consumer has used up. The descriptor's bytes are untouched (its GC-
; root status ends, and a body at the heap's edge moves FRETOP past it, but no byte
; is written), so a caller that reads STRPTR right after (LEN's length, ASC's first
; byte) still reads the right value as long as nothing allocates in between.
; Preserves HL, DE, BC, IX. Clobbers A, F.
; Evidence: evidence/tempst_probe.py.
str_release_top:
                push    hl
                push    de
                ld      hl,(STRPTR)
                call    str_drop
                jr      nz,srt_keep         ; not the newest: it stays
                ; A body at the heap's edge is given back at once, as the reference's FRETOP does. A temporary's body is its own.
                ; Evidence: evidence/strtemp_probe.py.
                ld      a,(hl)              ; A = len
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                dec     de                  ; DE = the byte below the body
                ld      hl,(FRETOP)
                sbc     hl,de               ; CF is clear: RST $20 found them equal
                jr      nz,srt_keep         ; not the edge: waits for a collection
                add     a,e
                ld      l,a
                adc     a,d
                sub     l
                ld      h,a                 ; HL = the body's last byte
                ld      (FRETOP),hl
srt_keep:
                pop     de
                pop     hl
                ret

; --- pnum_fit: wrap a number item that does not fit the screen line ------------
; A PRINT number item that does not fit the rest of the screen line goes to the
; next one whole (measured on the VG-8020 and CF-3300). Only the space behind it may
; wrap alone. The test: the text past
; LINLEN from BASIC's column (TTYPOS, which CLS leaves alone) -> CR LF first, at column 1 too, for a number wider than
; the line. The screen only (no printer, no file). Evidence: probes/basic/answers/wide_numbers.out.
; in: HL = the number's text, 0 at its end. Kept.
pnum_fit:
                call    isflio
                ret     nz                  ; a file: not here
                ld      a,(PRTFLG)
                or      a
                ret     nz                  ; the printer: nor there
                call    text_len
                ld      b,a
                ld      a,(TTYPOS)          ; columns already used
                add     a,b
                ld      c,a
                ld      a,(LINLEN)
                cp      c
                ret     nc                  ; it fits
                jp      print_crlf

; MS-BASIC's file-name parse ($6A0E), which a disk ROM's FILES calls (CALBAS): the name is a string
; expression at HL; out as ms_fname (FILNAM, HL past the expression, A = D = the drive).
; Measured: evidence/AE_nmscalbas_ref.out.
                include "basic/strjoin.asm"
exc_write:                                  ; exc_hook's byte: E = the device
                ld      a,c
                dec     e
                jp      m,pch_grp           ; the graphics screen, the byte in C
                jp      z,CHPUT
                jp      bios_outdlp         ; the printer: a TAB as spaces, LPTPOS counted, a failure raised
                ds      $6A0E - $, $00
ms_namfil:                                  ; $6A0E
                jp      file_name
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

clear_1:                                    ; what goes before the layout can change: the files are closed where they are
                call    H_CLEA
                call    clear_2
; what clears the variables closes the files too, and then NLONLY is 0 again, unless a load is going on
fch_clear:
                call    fch_close_all
                ld      hl,NLONLY
                ld      a,(hl)
                and     1
                ret     nz
                ld      (hl),a
                ret

; --- req_operand: a value is required at the cursor -------------------------
; PLAY's strings, PRINT USING's format and values, and SCREEN's arguments ask with it.
;   in:  HL = cursor.
;   out: A = the token, HL on it, so every caller's following `cp ','` reads the
;        same byte and re-sets its own flags. Does not return when the slot is
;        empty: err_missop owns that exit (ERR 24).
; Evidence: tools/ngram_sweep.py.
req_operand:
                dec     hl
                rst     $10
                ret     nz
                jp      err_missop

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    51
                include "basic/mcl.asm"
MCL_PART        defl    6
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    9
                include "basic/mcl.asm"
    ENDIF
vlf_found_int:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ret
; --- var_load_fac: BC = the name, FACTYP = the type -> DE = an integer or FAC = a float,
; as ev_f_float leaves a literal. An unset variable reads back as 0 (MSX auto-init).
; Clobbers A, B, C, D, E, H, L.
var_load_fac:
                call    var_find_typed
                ld      a,(FACTYP)
                jr      c,vlf_value
                xor     a                   ; never set: 0 in every type. A real's zero is its lead byte
                ld      (FAC),a             ; (docs/spec-basic-faczero.md §5)
                ld      de,0
                ret
; Evidence: tools/dupspan_indep.py.
; MS-BASIC's "the block of file A" location ($6A6D): in A = the file number; out HL = its block, A = the
; mode byte at it, flags `and a`'s (Z: not open), BC kept. A disk ROM's LOF / LOC (the NMS 1200's) calls it
; (CALBAS). Measured on the reference: evidence/AE_nmscalbas_ref.out. H.GETP is called.
; Body: ms_get (basic/nisrc.inc). The blocks around it are ordered to put a boundary here.
                ds      $6A6D - $, $00
ms_filidx:                                  ; $6A6D
                jp      ms_get
; vlf_value: A = type (2/4/8), HL = a value field -> FACTYP = A, DE = the int16
; (type 2) or FAC = the float. ev_f_arr (arrays.asm) joins
; here with an array element's address.
vlf_value:
                ld      (FACTYP),a
                cp      2
                jr      z,vlf_found_int
                ld      c,a                 ; C = byte count (4 single / 8 double)
                ld      b,0
                ld      de,FAC
                ldir                        ; HL = value field (source), DE = FAC
                ret

; --- the arrays (docs/concepts/variables.md) ---------------------------------
; An array between ARYTAB and STREND is
;   type, name (2), length of the rest (2), number of dimensions, one size (2) per dimension, elements
; A size is the highest subscript + 1, the LAST dimension's first; the first subscript varies fastest.

; ary_apply: ary_parse_call's second half, reached by a jump once the closing parenthesis is read.
; B = the number of subscripts, DE = the text cursor, the last subscript on top of the stack, under them the name and the type:op word,
; then the return address. Finds the array; DIM makes it (Redimensioned array if it exists) and any other use
; makes one of 11 elements a dimension; then the subscripts give the element.
; out: HL = the text cursor, DE = the element's address, (FACTYP) = its type. Clobbers AF', BC, IX.
; Meanwhile A' = the number of subscripts, and the cursor waits in the name's place.
ary_apply:
                ld      l,b
                ld      h,0
                ld      a,l
                ex      af,af'
                add     hl,hl
                add     hl,sp
                ld      c,(hl)
                ld      (hl),e
                inc     hl
                ld      b,(hl)              ; BC = the name
                ld      (hl),d              ; [the cursor]
                inc     hl
                ld      a,(hl)
                ld      (DIMFLG),a
                inc     hl
                ld      a,(hl)
                ld      (FACTYP),a
                call    ary_find
                jp      nc,ary_new          ; (basic/input.asm)
                ld      a,(DIMFLG)
                or      a
                jr      z,ary_elem
                ld      a,10                ; Redimensioned array
                jr      ary_raise
ary_oor:
                ld      a,9                 ; Subscript out of range
ary_raise:
                jp      raise_now

; HL = the array. Every subscript must be under its size: place = place * size + subscript.
ary_elem:
                ld      de,5
                add     hl,de
                ex      af,af'
                cp      (hl)
                jr      nz,ary_oor
                inc     hl                  ; HL = the last dimension's size
                ld      de,0                ; DE = the place so far
arye_lp:
                ex      af,af'
                pop     bc                  ; the subscript
                push    de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,c
                sub     e
                ld      a,b
                sbc     a,d
                jr      nc,ary_oor
                ex      (sp),hl             ; [the next size]
                ld      a,h
                or      l
                jr      z,arye_add
                push    bc
                call    mul16x16_32
                pop     bc
arye_add:
                add     hl,bc
                pop     de
                ex      de,hl
                ex      af,af'
                dec     a
                jr      z,arye_size
                jr      arye_lp
; --- str_temp_alloc: A = a length -> HL = a new temporary, DE = its bytes, to fill.
; --- str_push: A = a length, DE = its bytes -> HL = a new temporary for them.
; It is the value in hand (STRPTR). Both keep A and DE; clobber BC. No free one is String formula too complex.
str_temp_alloc:
                call    str_room
str_push:
                ld      hl,(TEMPPT)
                ld      bc,-(TEMPBASE-2)
                add     hl,bc
                ld      hl,(TEMPPT)
                jp      c,err_formula
                push    hl
                call    sst_put
                ld      (TEMPPT),hl
                pop     hl
                ld      (STRPTR),hl
                ret

dr_line:                                    ; DRAW's
                call    H_DOGR
                jp      gr_c_line
                ds      $6AFA - $, $00
                jp      ms_open0            ; $6AFA: file 0 opened for a disk ROM (basic/program.asm)
arye_size:
                ld      a,(FACTYP)         ; the element's size
                ld      b,a                 ; HL is behind the last bound: element 0
arye_mul:
                add     hl,de
                djnz    arye_mul
                ex      de,hl               ; DE = the element
ary_done:
                pop     hl                  ; the cursor
                pop     bc                  ; the type and the op
                ret

; MS-BASIC's "close file A" location: a disk ROM's BINS calls it (CALBAS) once the program is written, the
; NMS 1200's among them. Body: ms_close_a (basic/pubent-getbyt.inc).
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

fn_len:
                call    fn_str
                ld      a,(hl)
                jp      ev_ret_e
                ds      $6B24 - $, $00
                jp      ms_close_a          ; $6B24
; --- gfx_mode_gate: a drawing statement needs SCREEN 2 or 3 -----------------
; (docs/spec-basic-lineerr.md.) The ordering rule:
;
;   a graphics statement moves the work area to the point its mandatory
;   arguments resolve to, and refuses a wrong SCREEN mode immediately after
;   that -- after every fault the mandatory arguments can raise, and before the
;   first optional argument is looked at.
;
; Measured on the VG-8020 and the CF-3300 at all five verbs that have a precheck:
; in SCREEN 0 `PSET((Q$<5),21)` is ERR 13 and `PSET(20,21),0*(1/0)` is ERR 5, so
; the gate lies strictly between the coordinate and the colour; the second also
; leaves GRPACX/GRPACY and GXPOS/GYPOS on (20,21), so the work-area write lies
; before the gate. The same holds for LINE, for CIRCLE across its two mandatory
; arguments (a bad radius is ERR 13, a bad colour ERR 5) and for PAINT.
;
; parse_coord and coord_first (basic/pubent-coord.inc) move the work area; the gate is called behind them, and for
; CIRCLE behind the radius. That site gates on every int request, not just the first: gating twice is the same as
; gating once (the second test can only pass).
;
; BC, DE and HL are all preserved --
; every caller still holds the cursor in HL, and PSET's caller still needs the
; point in BC/DE for its own range test. Clobbers A only.
gfx_mode_gate:
                call    text_mode               ; carry: SCREEN 0/1
                ret     nc
                jp      err_illegal            ; SCREEN 0/1 -> Illegal function call

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    27
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    2
                include "basic/mcl.asm"
    ENDIF
; Fixed address $6CF3: games drop BLOAD,R's return address and `jp $6CF3`, the reference's continuation,
; which then runs the rest of the statement as a `ret` would. Ours is load_handoff's tail (lh_back).
; --- ev_f_nonlet_far: a factor that is no letter, no literal token ---------------
; `&` goes to evnl_fin, the operand tokens to their arms, and anything else to evnl_digits, for a digit or a
; missing operand.
; Evidence: evidence/basicint_probe.out.
ev_f_nonlet_far:
                cp      '&'                 ; `&B101` stays text in the line
                jp      z,evnl_fin
; The operand tokens that are not in ev_optab: HL on the token.
                cp      TIME_TOKEN          ; $CB -> TIME (JIFFY as an UNSIGNED word)
                jp      z,ev_f_time
                cp      INPUT_TOKEN         ; INPUT$: a `$` follows the token
                jp      z,str_eval_maybe_inputd
                cp      VDP_TOKEN           ; $C8 -> VDP(n) (graphics G8, graphics.asm)
                jp      z,ev_f_vdp
                cp      BASE_TOKEN          ; $C9 -> BASE(n) function
                jp      z,ev_f_base
                cp      PLAY_TOKEN          ; $C1 -> PLAY(n) background-queue status
                jp      z,ev_f_play
                cp      SPRITE_TOKEN        ; SPRITE$: a `$` follows the token
                jp      z,ev_f_sprite
                jp      evnl_digits
; mem_boot: the start-up's layout under HIMEM, 200 bytes of string space. As the VG-8020 has it at HIMEM $F380 and $DF95
; alike: MEMSIZ = HIMEM - $218, STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2, FILTAB = MEMSIZ + 2. A disk ROM reads these at
; H.RUNC to lay out the memory under the HIMEM it lowers. Out: HL = STKTOP. It writes no zero word there (ctl_reset): a disk
; ROM asks for the version line with its stack at STKTOP.
; Evidence: evidence/AE_hrunc_when.out, evidence/AE_nmshost_sysdata.out, evidence/stke_memman.out.
mem_boot:
                ld      a,(MAXF)
                ld      bc,200
                ld      de,(HIMEM)
                call    mem_layout
                call    mem_set
                push    hl
                dec     hl
                dec     hl
                ld      (SAVSTK),hl
                call    heap_reset          ; the string space
                call    file_tab
                pop     hl
                ret
; $6B9C: an extension's loader comes here when it has put a program in tokens in memory: file 0 is in use again, and the prompt
; reads the rest of it, usually nothing.
                ds      $6B9C - $, $00
                xor     a
                call    ms_blk
                ld      (PTRFIL),hl
                jp      repl_quiet
; --- brom_find: the slot of a cartridge with a BASIC program at $8000 ---------
; The boot scan (C-BIOS's search_roms) marks it in SLTATR, the published table: a byte for each
; page of each slot, bit 7 = a TEXT word. MS-BASIC's table is the same (measured:
; probes/basic/basic_probe_basicrom.py). The table stays valid, so BASIC can start a second time: a disk ROM
; does that when a program restarts it.
; out: Z = none; NZ, A = the slot id. Clobbers BC, DE, HL.
brom_find:
                ld      hl,SLTATR + 2       ; page 2 of slot 0
brf_lp:
                bit     7,(hl)
                jp      nz,slt_slot
                ld      de,4
                add     hl,de
                ld      a,l
                cp      low (SLTATR + 66)
                jr      nz,brf_lp
                ret                         ; Z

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
                call    list_next
                ret     nz
                djnz    one_lp
                jp      err_syntax          ; one line too many

; fn_dskf -- DSKF(d)'s evaluator side. in: DE = the drive. out: DE = the free clusters, FACTYP 2.
fn_dskf:
                call    get_byte_arg
                ; The body is in disk.rom as `hk_dskf`; this is the argument hand-off and the call.
                ; H.DSKF is called as MS-BASIC calls it, so one disk ROM serves both BASICs: the drive
                ; EVALUATED in DAC+2 with VALTYP 2, the answer back in DAC, from a routine whose `call`
                ; word the handler drops (dskf_hook). An argument error is raised before this point.
                call    zf_int
                call    set_factyp2         ; VALTYP 2
                call    dskf_hook           ; the handler returns past it, the count in DAC
                ld      de,(FAC+2)          ; DE = free cluster count
                ret
; MS-BASIC's close-all location; the body is ms_clsall (basic/pubent-ptrget.inc, where there is room).
; --- usr_setslot: USRTAB[A] = DE -------------------------------------------
; Clobbers A, HL. (Caller guards the token cursor.)
;
; The index add is 8-bit: the index is 0..9 (usr_index clamps it to the
; digit tokens), so the offset is 0..18, and USRTAB's low byte $9A + 18 = $AC stays
; inside the page. H is left as USRTAB's own (ev_usr has the same sequence). The
; assert below fails the build if USRTAB moves to a low byte above $ED.
    IF (low USRTAB) + 18 > 255
                db      USRTAB_TOO_CLOSE_TO_A_PAGE_END__8BIT_SLOT_INDEX_WOULD_CARRY
    ENDIF
usr_setslot:
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB
                add     a,l                 ; low byte only -- cannot carry (assert)
                ld      l,a                 ; HL = slot address
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
                ds      $6C1C - $, $00
ms_ptrfil0:                                 ; $6C1C
                jp      ms_clsall

; fch_mode_class -- file E, for EOF, LOF and LOC: HL = its block, A = its mode. Not open: ERR 59, trappable. Keeps DE and IX. The
; caller has refused file 0 (fch_check).
; Evidence: docs/spec-basic-chan-notopen-err59.md; measured on the CF-3300
; (a never-opened channel raises 59 and traps).
fch_mode_class:
                ld      a,e
                push    de
                call    ms_get              ; HL = the block
                pop     de
                jp      z,err_notopen_raise ; ERR 59, trappable
                ret
                include "basic/nisrc.inc"
                include "basic/strstore.asm"
rp_break:
                ; CTRL-STOP. In: HL = where CONT goes on, 0 for nowhere (CKCNTC). The press is used up: INTFLG 0, and the keyboard buffer empty,
                ; the press's own ^C and what was typed before it. With a STOP trap the program goes on: the trap's event is noted, for
                ; the next look at the traps, HL is kept and Z is reset. Otherwise the break, which does not return.
                ; A press under STOP STOP, or in the trap's handler, cannot fire then; the next STOP ON, or RETURN, counts it in TRAPPEND.
                ; Evidence: evidence/intflg_left_run.out, evidence/breakbuf_probe.out, evidence/ctrlstop_probe.py, evidence/brkcont_probe.out.
                push    hl
                xor     a
                ld      (INTFLG),a
                call    KILBUF
                call    stop_trap
                jr      z,rp_real_break
                call    trap_event          ; the event waits, and counts for the run loop
                pop     hl
                inc     a                   ; 1 or 5: NZ
                ret
rp_real_break:
                pop     hl

; --- do_break: record a CONT resume point and report "Break in <line>" -------
; in: HL = where CONT goes on, a `:` or a line's end byte; CURLIN = the line.
; Prints the break message and ends the run, from any depth.
do_break:
                ld      sp,(SAVSTK)
                call    cont_record         ; the shared record (below); a DIRECT-mode
                                            ; break records and invalidates nothing
                call    scr_plain
                call    ms_crdonz
                ld      hl,brk_msg
                ld      de,(CURLIN)
                jp      say_in_line

; --- cont_record: record a CONT resume point ---------------------------------
; in: HL = where CONT goes on, a `:` or a line's end byte; CURLIN = the line. Clobbers A, DE.
; OLDTXT and OLDLIN are the published cells for it, used as MS-BASIC uses them: OLDTXT = 0 is "Can't
; CONTINUE" (evidence/runcells_probe.out). Every run stop records: STOP and CTRL-STOP, END, an error (the
; failing statement), the program's end. A typed line records nothing and leaves an older point alone; CONT
; does not use it up. RUN, NEW, CLEAR, MAXFILES and a program edit clear it.
                                            ; (cont_record lives in basic/fat.asm in
                                            ; the shipping build)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
SCREEN_PART     defl    2
                include "basic/screenmsx1.asm"
    ELSE
CIRCLE_PART     defl    4
                include "basic/circle.asm"
    ENDIF
                ds      $6CF3 - $, $00
basicint_6cf3:
                jp      lh_back

                include "basic/fileopen.inc"

; --- LINE: disambiguate LINE INPUT (file/console) from graphics LINE ------
; Evidence: docs/spec-basic-graphics-g3.md §7, measured §11.1.
; After the LINE token, an INPUT token ($85) means LINE INPUT; anything else (the graphics
; forms all begin with '(' ($28), '-' ($F2) or STEP ($DC)) is a graphics LINE.
; --- INPUT #n, A$  (file form only) ----------------------------------------
                ; eval_byte_arg raises a fault in the channel-number expression here, before
                ; the field is read, as the reference does: a string, an out-of-range value, a
                ; Division by zero.
ex_line:
                cp      INPUT_TOKEN         ; LINE must be followed by INPUT ...
                jp      nz,ex_line_gfx      ; else it's a graphics LINE (graphics.asm)
                rst     $10
                cp      '#'
                jp      nz,lin_console      ; from the keyboard (basic/input.asm)
                call    inp_chan
                call    str_target_parse
                push    hl
                push    de                  ; [the cursor][the target]
                ld      c,0
                call    file_item
                pop     de
                call    buf_string
                pop     hl
                jr      inp_done
ex_input:
                cp      '#'
                jp      nz,inp_console
                call    inp_chan
inf_lp:                                     ; `INPUT #n` takes a list of variables
                call    ptr_named
                push    hl
                push    de                  ; [the cursor][the target]
                ld      c,','
                cp      DEFTBL_STR
                jr      z,inf_go
                ld      c,' '
inf_go:
                push    af
                call    isflio              ; its hook for each, and once more behind the last, as on the references
                call    file_item
                pop     af
                jr      z,inf_str
                push    af                  ; [the target's type]
                ld      hl,BUF
                call    val_read            ; `12X` in a file is 12, `1E99` Overflow
                jp      c,raise_error
                pop     af
                pop     hl
                call    var_store_val
                jr      inf_got
inf_str:
                pop     de
                call    buf_string
inf_got:
                pop     hl
                dec     hl
                rst     $10
                jr      z,inf_end
                rst     $08                 ; anything but a comma is an error of this statement
                db      ','
                jr      inf_lp
inf_end:
                call    isflio
inp_done:
                jp      exp_done            ; no file in use any more; the next statement

; inp_chan -- `#n,`: the file to read from, in PTRFIL. 52 on one open FOR OUTPUT or APPEND; a RANDOM file is refused when it is read.
; Evidence: evidence/chdir_run.out.
inp_chan:
                call    chan_use
                dec     a                   ; it must be open for INPUT (1)
                ret     z
                cp      4-1
                ret     z
                jp      err_badfnum_raise
; fn_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
fn_fpos:
                add     a,a
                call    H_SAVD
                call    get_byte2
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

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

; --- ex_return: RETURN [<line>] -----------------------------------------------
; The newest GOSUB frame, with every FOR opened since, goes, and the program goes on where it says. With no GOSUB the
; FORs go all the same and it is RETURN without GOSUB, whatever follows the word. `RETURN <line>` reads its line after
; that, as GOTO does, so an error in it is in RETURN's own line and finds the frame gone (as both references).
ex_return:
                call    H_RETU
                ld      (TEMP),hl           ; RETURN's own text, as on the references
                ld      hl,(SAVSTK)
                ld      de,FOR_FRAME
ret_walk:
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,ret_found
                add     hl,de
                jr      ret_walk
ret_found:
                ld      (SAVSTK),hl
                sub     GOSUB_TOKEN
                ld      a,3                 ; RETURN without GOSUB: the end of the stack, a zero
                jp      nz,raise_error
                ld      sp,hl               ; the frame is on this stack, and it goes: nothing below it is needed any more
                inc     sp
                pop     hl                  ; the trap's entry, or 0
                ld      a,h
                or      l
                call    nz,trap_return_check
                pop     de                  ; DE = the line
                pop     hl                  ; where to go on
                ld      (SAVSTK),sp
                push    hl
                ld      hl,(TEMP)
                dec     hl
                rst     $10                 ; Z iff the statement ends here
                jp      nz,ex_goto
                ld      (CURLIN),de
                pop     hl
                jp      go_stmt

    IF DEFINED TURBOR_BASIC
                slot0_page1_code            ; C-BIOS's, which has to be in page 1
    ENDIF
; exc_open -- OPEN on GRP:, CRT:, LPT: or CAS:, the end of exc_hook (basic/main.asm); here for room
exc_open:
                ld      a,d
                inc     a
    IF DEFINED TURBOR_BASIC
                jp      z,pdf_badname       ; no cassette
    ELSE
                jp      z,fop_cas
    ENDIF
                ld      a,e
                and     2+4                 ; the screens and the printer: out, or no mode at all
                jp      z,pdf_badname
                ld      (hl),e
                ret
                ds      $6E41 - $, $00
ms_bakuback:                                ; $6E41: past MS-BASIC's H.BAKU call (basic/fileitem.asm)
                jp      din_bk

; --- sid_byte: INPUT$'s next byte: a file's, or without a file the next key ---------
; Source: CHGET $009F, the BIOS "wait for a character" entry (MSX2 Technical Handbook BIOS list); page 0,
; mapped throughout. The keyboard has no end (CF clear), and CHGET does not echo, as on both references.
sid_byte:
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jp      nz,arl_file
                call    CHGET
                push    af
                call    ckcntc              ; CTRL-STOP: the break; CTRL-C is a key
                pop     af
                or      a                   ; CF=0: never the end
                ret

; BSAVE and BLOAD. MS-BASIC has the return of their name parse at $6E95 and $6EC9: a disk ROM knows the statement by that word (H.PARD's
; stack word 3) and puts its own there. What comes back here is for the tape. Below it, where the disk ROM's `ret` goes: the rest of the line.
; Measured on MSX BASIC 1.0 and 2.x (evidence/AE_pardret_ref.out).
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

; math_const: HL := the address of number A; 0..2 are the passing doubles. Clobbers DE.
math_const:
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ld      de,MATH_T
                cp      M_X+1
                jr      c,mc_add
                ld      de,MATH_K - 8*(M_X+1)
mc_add:
                add     hl,de
                ret

                ds      $6E92 - $, $00
bsv_name:                                   ; (from ex_bsave, basic/filestmt.asm)
                call    file_name
                inc     d                   ; $6E95
                jp      tap_bsave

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

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

; --- ptr_get: the variable or array element named at HL, made if it does not exist ---
; in:  HL = the name's first letter.
; out: DE = its value (a string: its descriptor), A = its type, HL past the reference and the blanks behind it.
; Clobbers BC, IX.
ptr_get:
                call    vnk_paren           ; BC = the name, (FACTYP) = its type; Z: `(` follows
                jr      z,ptg_ary
ptg_scalar:                                 ; FOR's, which takes no element: BC, (FACTYP) as var_name_key leaves them
                push    hl
                call    var_alloc_or_find
                ex      de,hl
                pop     hl
                jr      ptg_type
ptg_ary:
                call    ary_op0_vt          ; makes the array on its first use
ptg_type:
                ld      a,(FACTYP)
                ret

                ds      $6EC6 - $, $00
ex_bload:
                call    file_name
                inc     d                   ; $6EC9
                jp      tap_bload
fn_eof:                                     ; EOF(n): -1 at end of the input file n
                ; The disk ROM says whether the file's next byte is the end (fat_io_eof, H.EOF), asked with its
                ; block: PTRFIL stays what it is, as on the references (a PRINT#1,EOF(2) goes on in file 1).
                call    fn_chan             ; 5 / 59 / 52
                call    fch_mode_class      ; device/cassette channels have no length
                ; An open device channel is a function-domain error, not a syntax one:
                ; `OPEN"CRT:"FOR OUTPUT AS#1:A=EOF(1)` is ERR 5. A tape opened FOR
                ; INPUT answers EOF on the CF-3300 (0, 0, then -1 after the last line).
                ; Evidence: evidence/eofcas_run.out.
                ld      c,4
                call    ext_fn              ; a cartridge's file answers itself, and so do the screens, the printer and the tape
                ; A disk channel answers EOF only when it is open FOR INPUT:
                ; OUTPUT, APPEND and RANDOM are Bad file mode (61), trappable (CF-3300).
                ; A = the mode, INPUT = 1. INPUT$'s own 61
                ; raise is the tail.
                ; Evidence: evidence/eofmode_run.out.
                dec     a
                jp      nz,gp_bfm
                call    fat_io_eof          ; H.EOF: DAC+2 = -1 at the end (a Ctrl-Z next
                                            ; counts), else 0. Only mode 1 gets here
                ld      a,(FAC+3)
                add     a,a                 ; CF = at the end
                sbc     a,a
                inc     a                   ; Z iff at the end
                ld      de,0
                ret     nz                  ; bytes remain -> not EOF -> 0
                dec     de                  ; all delivered -> EOF -> -1 ($FFFF)
                ret

fpw_half:                                   ; y := y / 2, CF = its lowest bit
                ld      hl,MATH_N+1
                srl     (hl)
                dec     hl
                rr      (hl)
                ret

                ds      $6EF4 - $, $00
                jp      ms_bload_end        ; $6EF4: a disk ROM goes on here after a BLOAD (basic/program.asm)

; OPEN, CLOSE, MAXFILES, SAVE, LOAD and MERGE are in basic/filestmt.asm.

; ===========================================================================
; Channel manager (MAXFILES)
;
; A file is its block (FILTAB, ms_blk): +0 the mode, 0 closed, 1 INPUT, 2 OUTPUT or APPEND, 4 random; +4 the
; device, the drive or $FC GRP:, $FD CRT:, $FE LPT:, $FF CAS:, or a cartridge's. PTRFIL names the block of the file a
; statement works with, 0 = none, as in MS-BASIC. A disk's file has an MSX-DOS FCB in the disk ROM besides.
; ===========================================================================

; ms_posint -- MS-BASIC's $4756, the number at HL as 0..32767: DE = it, HL past it. A disk ROM's OPEN ,LEN= calls it.
; Negative: Illegal function call.
ms_posint:
                call    eval_int16_checked
de_posint:                                  ; DE negative: Illegal function call
                bit     7,d
                ret     z
                jp      err_illegal
; comma_byte: a comma first. A call of it takes no more of the stack than one of eval_byte_arg: FRE(0) in the argument counts it.
comma_byte:
                rst     $08
                db      ','
                jp      eval_byte_arg

; tk_end -- the end of tokenise (basic/tokenise.asm): three zeros at DE, which stays on the last. A = 0.
tk_end:
                ld      (de),a
                inc     de
                ld      (de),a
                inc     de
                ld      (de),a
                ret
                ds      $6F0B - $, $00
                jp      zb_frmqnt           ; $6F0B: an address of BLOAD or BSAVE, for a disk ROM: HL the text, DE = it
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

                ds      $6F1D - $, $00
basicint_6f1d:
                jp      fdv_name            ; $6F1D: where MS-BASIC's name parse goes on after H.POSD (the

; --- fch_check -- a rejected channel number, dispositioned as the reference does ---
; (docs/spec-basic-badfnum-channel-class.md §2a.)
; DE = channel. Returns A = E (1..MAXF) or does not return at all. Clobbers A, B.
; DE and HL are untouched (three callers read E afterwards).
;
;   D != 0 (> 255 or negative)  ERR 5   illegal function call  -- all 12 verbs
;   channel 0                   ERR 59  file not open          -- except CLOSE (no-op)
;                                                               and OPEN (52)
;   1 .. MAXF                   proceed to the mode checks
;   channel > MAXF              ERR 52  bad file number        -- all 12 verbs
;
; The `> MAXF` boundary is MAXFILES, not the constant 2: `MAXFILES=2 : PRINT
; #2,"X"` answers 59, not 52.
;
; Raising from here is safe at every site: raise_error resets SP from SAVSTK on
; both the trap and the abort arm, so a caller's pushed cursor needs no pop.

; fch_do_close_ch -- close file A, if it is open: a tape's or a disk's output is written out. PTRFIL is the block meanwhile
; and what it was after that: LOAD and MERGE close the others while they read file 0. A hook or a
; tape call clobbers everything incl. IX / IY -- the caller must guard its HL cursor.
fch_do_close_ch:
                ld      hl,(PTRFIL)
                push    hl
                call    ms_blkptr           ; PTRFIL = HL = the block, A = the mode
                jr      z,fdcc_done         ; it is not open
                ; Every disk file is closed through H.NTFL, INPUT too, as MS-BASIC does:
                ; HL = PTRFIL = the block. The handler (an output file's Ctrl-Z, last
                ; record and directory entry; a random file's entry) drops its return
                ; word and the two words pushed before it, so it comes back at
                ; fdcc_clear; a failure raises with the file still open.
                push    hl
                ld      bc,fdcc_clear
                push    bc
                call    blk_ext
                ld      a,2
                jp      c,ext_call          ; a cartridge or BASIC itself closes it
                push    hl
                push    hl
                call    H_NTFL
fdcc_clear:
                ei                          ; a CALLF returns DI
                ; CLOSE leaves the FIELD definitions alone, as the reference does: the
                ; variable's descriptor is the channel block's own bytes, so after
                ; CLOSE `LEN(A$)` still reads the record, but a later OPEN + FIELD on
                ; a channel that reuses the block silently rebinds it.
                ; Evidence: evidence/flddesc_run.out.
                pop     hl                  ; the block
                ld      (hl),0              ; closed
fdcc_done:
                pop     hl
                ld      (PTRFIL),hl
                ret
; ex_new. The copy in basic/program.asm is the ELSE arm.
ex_new:
                ; NEW takes no argument: `20 NEW 1` is `Syntax error in 20` and the
                ; program survives. The check comes FIRST, before anything is cleared.
                ; Evidence: evidence/newarg_before.out.
                jp      nz,err_syntax
                call    new_prog
                ld      hl,(TXTTAB)         ; the run goes on at the end of the empty program, as on the references: CONT answers Ok;
                jp      go_line             ; with the stack anew, as the frames are gone: exec_stmt sets SAVSTK by SP

