; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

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
                call    req_letter          ; a name, or Syntax error
                call    vnk_paren           ; BC = the name, (FACTYP) = its type
                jr      nz,ed_next          ; no bound list: nothing is made
                ld      a,(FACTYP)
                ld      d,a
                ld      e,$EF               ; op = DIM, the value DIMFLG has on the references
                push    de                  ; a word as the references hold: FRE(0) in a bound counts the stack
                call    ary_parse_call
                pop     de
ed_next:                                    ; also behind a name with no bound list
                call    skip_comma
                jr      z,ex_dim
                ret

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

; --- relop_bit: A = token -> CF set & B = relation bit, else CF clear -------
; '<' -> 1 (less), '=' -> 2 (equal), '>' -> 4 (greater). --- relop_id: A = the token - GT_TOKEN, one of the three.
relop_bit:
                sub     GT_TOKEN
                cp      3
                ret     nc
relop_id:
                ld      b,a
                inc     b
                ld      a,8
rb_down:
                rrca
                djnz    rb_down
                ld      b,a
                scf
                ret

; --- cmp16_bits: signed compare HL(lhs) vs DE(rhs) -> A = 1/2/4 -------------
; 1 = lhs<rhs, 2 = equal, 4 = lhs>rhs. Clobbers A, HL, flags (DE preserved).
;
; Lives in basic/float-arith.asm (page-0 low region), so the page-0 float core can reach it
; while main-ROM page 1 is switched out; callers here resolve to it by label.

err_texts:      db      0
                db      NEXT_TOKEN,EW_WITHOUT,FOR_TOKEN,0       ; 1 NEXT without FOR
                db      "Syntax",EW_ERROR,0                     ; 2 Syntax error
                db      RETURN_TOKEN,EW_WITHOUT,GOSUB_TOKEN,0   ; 3 RETURN without GOSUB
                db      EW_OUTOF,DATA_TOKEN,0                   ; 4 Out of DATA
                db      EW_ILLEGAL,EW_FUNCTION," c",EW_AL,"l",0 ; 5 Illegal function call
                db      "O",EW_VERFLOW,0                        ; 6 Overflow
                db      EW_OUTOF,"memory",0                     ; 7 Out of memory
                db      EW_UNDEFINED,"l",EW_IN,"e n",EW_UMBER,0 ; 8 Undefined line number
                db      "Subscrip",EW_T,"ou",EW_T,"of range",0  ; 9 Subscript out of range
                db      "Redimensioned array",0                 ; 10 Redimensioned array
                db      "Division by z",EW_ER,"o",0             ; 11 Division by zero
                db      EW_ILLEGAL," d",EW_IRECT,0    ; 12 Illegal direct
                db      "Type mismatch",0                       ; 13 Type mismatch
                db      EW_OUTOF,"s",EW_TRING,"space",0         ; 14 Out of string space
                db      "S",EW_TRING,"too long",0               ; 15 String too long
                db      "S",EW_TRING,"formula too comp",EW_LE,"x",0 ; 16 String formula too complex
                db      "Can'",EW_T,CONT_TOKEN,"INUE",0         ; 17 Can't CONTINUE
                db      EW_UNDEFINED,"us",EW_ER,EW_FUNCTION,0   ; 18 Undefined user function
                db      "Device I/O",EW_ERROR,0                 ; 19 Device I/O error
                db      "V",EW_ER,"ify",EW_ERROR,0              ; 20 Verify error
                db      "No ",RESUME_TOKEN,0                    ; 21 No RESUME
                db      RESUME_TOKEN,EW_WITHOUT,EW_ER,"ror",0   ; 22 RESUME without error
                db      "Unpr",EW_IN,"tab",EW_LE,EW_ERROR,0     ; 23 Unprintable error
                db      "Miss",EW_IN,"g op",EW_ER,"and",0       ; 24 Missing operand
                db      "L",EW_IN,"e buff",EW_ER," o",EW_VERFLOW,0 ; 25 Line buffer overflow
                db      FIELD_TOKEN," o",EW_VERFLOW,0           ; 50 FIELD overflow
                db      "Int",EW_ER,"n",EW_AL,EW_ERROR,0        ; 51 Internal error
                db      EW_BADFILE,EW_UMBER,0                   ; 52 Bad file number
                db      EW_FILENOT,"found",0                    ; 53 File not found
                db      "F",EW_ILE,EW_AL,"ready open",0         ; 54 File already open
                db      "Inpu",EW_T,"pas",EW_T,"end",0          ; 55 Input past end
                db      EW_BADFILE,"ame",0                      ; 56 Bad file name
                db      "D",EW_IRECT," statemen",EW_T,EW_IN," fi",EW_LE,0 ; 57 Direct statement in file
                db      "Sequenti",EW_AL," I/O only",0          ; 58 Sequential I/O only
                db      EW_FILENOT,OPEN_TOKEN,0                 ; 59 File not OPEN

; tap_ins -- B bytes (0 = 256) from the tape to HL. HL is behind them.
tap_ins:
                call    tap_in
                ld      (hl),a
                inc     hl
                djnz    tap_ins
                ret

; --- fn_hex / fn_oct / fn_bin: the radix-text family -------------
; HEX$(n) / OCT$(n) / BIN$(n) -> text of n viewed as an unsigned 16-bit value,
; base 16 / 8 / 2, no leading zeros, always >=1 digit (HEX$(0)="0",
; HEX$(-1)="FFFF"). One body, three entries: the only parameter is the mask of a
; digit's bits, kept across `eval` on the stack.
fn_hex:
                ld      c,$0F
                jr      fn_radix
fn_oct:
                ld      c,$07
                jr      fn_radix
fn_bin:
                ld      c,$01
fn_radix:                                   ; C = the mask
                push    bc
                call    fac_to_int_addr     ; DE = n: the address domain
                pop     bc
                ex      de,hl
                call    radix_text
                ex      de,hl
                jp      fn_text

opn_app:        db      "APP",END_TOKEN,0

; file_num -- [#]n at HL. Out: A = E = the number, D = 0, Z when it is 0; HL behind it.
file_num:
                cp      '#'
                jr      nz,fnu_num
                inc     hl
fnu_num:
                call    eval_byte_arg
                or      a
                ret

; SAVE name [,A]. Without `,A` a disk gets the program as it is in memory; everything else gets the text.
ex_save:
                call    file_name
                call    H_SAVE
                push    de
                call    skip_comma
                jr      z,sav_text
                call    stmt_must_end
                pop     de
                ld      a,d
                cp      EXT_DRV
                jr      nc,sav_list
                call    lines_to_numbers    ; the numbers behind GOTO are numbers again, not addresses
                jp      sav_tokens
sav_text:
                ld      a,'A'
                call    opt_letter
                pop     de
sav_list:
                ld      e,2
                call    file_open0
                call    curlin_direct
                call    H_LIST
                call    list_all
                xor     a
                call    fch_do_close_ch
                jp      repl

; BSAVE: the rest is at a fixed place (basic/files.asm).
                ex_bsave        equ     bsv_name

; opt_letter -- the letter in A behind a comma, and the end of the statement; anything else is a Syntax error. DE kept.
opt_letter:
                ld      b,a
                dec     hl
                rst     $10
                cp      b
                jp      nz,err_syntax
                inc     hl
                jp      stmt_must_end

lod_name:
                call    file_name
                jp      H_MERG

fll_store:                                  ; the text up to HL: an empty line is nothing, a line without a number is an error
                ld      (hl),0
                ld      hl,LINEBUF
                call    skipsp_test
                ret     z
                cp      '0'
                jr      c,fll_direct
                cp      '9'+1
                jp      c,dl_file
fll_direct:
                call    dl_crunch
                ld      hl,TOKBUF-1
                ld      (SAVTXT),hl
                call    H_DIRD
                call    isflio
                ld      a,57                ; Direct statement in file. The prompt closes the file
                jp      raise_error
