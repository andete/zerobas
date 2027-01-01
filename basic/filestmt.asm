; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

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

; boot_run -- $4173's routine, where a disk ROM's hand-over jumps after its banner (page 1 = main, the line it
; wrote at BUF+10): the stack from STKTOP, then the hand-over line, RUN or RUN"AUTOEXEC.BAS, whose RUN calls
; H.STKE (MemMan's message lands there), and the prompt.
; Evidence: docs/archive/disk/disk-basic-hooks.md "The hand-over at boot", evidence/AE_zbnms_boot.out.
boot_run:
                ld      sp,(SAVSTK)
                call    autoexec_run        ; the hand-over's RUN"AUTOEXEC.BAS (cload.asm)
                jp      repl                ; read/eval loop (never returns)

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
                call    H_LIST
                call    list_all
                xor     a
                call    fch_do_close_ch     ; the prompt's own close of file 0 would drop the last record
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
