; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; extdev.asm -- devices of cartridges: OPEN "NAME:" and the statements on such a file.
;
; A ROM with a DEVICE word in its header (bit 6 of its SLTATR entry) is asked whether a name is its own: the word at
; $4006 or $8006 is called in its slot with A = $FF and the name, upper case and 0-terminated, in PROCNM. CF = 1: no.
; CF = 0: A = the device's number, 0 to 3. The file's block then has at +4
;
;   the place of the ROM in SLTATR * 4 + the number          $44 .. $FB
;
; where a disk file has its drive (0 .. 8) and BASIC's own devices $FC and up. A cartridge's file goes the way of a disk file, and blk_ext tells them apart where the disk ROM's
; hook would be called. The handler is called with HL = the block, DEVICE = the number and A = what is asked:
;
;    0  OPEN: E = 1 INPUT, 2 OUTPUT, 4 neither, 8 APPEND; D = the value at +4. It sets PTRFIL and the block's mode
;    2  CLOSE                       6  write the byte in C
;    4  GET (B = 0) or PUT ($80):   8  read a byte into A; CF = 1: the end
;       DE = the text after the    10, 12, 14, 16  LOC, LOF, EOF, FPOS: the value in DAC, its type in VALTYP
;       file number; HL past it    18  take back the byte in C
;
; Clean-room: the header's word and the function numbers are the MSX2 Technical Handbook's; the registers, the order of
; the calls and the block's bytes were measured on the VG-8020 and the CF-3300 with a cartridge of our own
; (evidence/devcart_probe.py). See basic/PROVENANCE.md.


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

                include "basic/traps.asm"
; --- op_rel2: FACTYP := 2; DE := -1 when the relation A (1 <, 2 =, 4 >) is one of those asked for in C, else 0.
; Clobbers A, B. A comparison's op_int, op_dbl or str_cmp_bits returns here.
op_rel2:
                ld      b,a
                call    set_factyp2
                ld      a,b
                ld      de,0
                and     c
                ret     z
                dec     de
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
                call    str_only
                rst     $08
                db      ')'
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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    22
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
MCL_PART        defl    35
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    24
                include "basic/mcl.asm"
    ENDIF
; slt_word -- HL = an entry of SLTATR, A = 4 or 6: IX = that word of the ROM's header, IYh = its slot, for CALSLT.
slt_word:
                push    af
                call    slt_slot
                ld      b,a
                pop     af
                ld      l,a
                ld      a,b
                call    search_roms_read    ; DE = the word; A is kept
                push    de
                pop     ix
                push    af
                pop     iy
                ret

; ext_call -- the handler of the file whose block is at HL: A = the function, C, B, DE as it wants them. Out: what
; it returns; IX and IY are lost. PTRFIL is the block while a byte goes or comes or the file is closed, as in MS-BASIC, and what
; it was after that. For GRP:, CRT:, LPT: and CAS: it is H.GEND that is called, with the same registers. An extension that drops one word has
; done it; else BASIC does it: OPEN sets the mode, CLOSE has nothing to do, a byte is printed, and the rest is an error.
; Evidence: evidence/devhook_probe.out.
ext_call:
                ld      ix,(PTRFIL)
                push    ix                  ; [PTRFIL]
                push    af
                or      a
                jr      z,exc_ptr
                sub     10
                cp      8
                jr      c,exc_ptr           ; LOC .. FPOS
                ld      (PTRFIL),hl
exc_ptr:
                call    blk_dev             ; its number + 4, so the same low two bits, and the rest one more
                jr      c,exc_own
                push    bc
                push    de
                push    hl
                ld      b,a
                and     3
                ld      (DEVICE),a
                ld      a,b
                rrca
                rrca
                and     $3F
                add     a,(low SLTATR) - 1  ; slt_slot looks at L only
                ld      l,a
    IF DEFINED MSX2_BASIC
                push    hl
                call    slt_slot
                ld      hl,EXBRSA
                cp      (hl)
                pop     hl
                jr      z,exc_ramdisk
    ENDIF
                ld      a,6
                call    slt_word
                pop     hl
                pop     de
                pop     bc
                pop     af
                call    CALSLT
exc_end:
                ei
                pop     ix
                ld      (PTRFIL),ix
                ret
    IF DEFINED MSX2_BASIC
exc_ramdisk:                                ; the sub-ROM's RAM disk: no look in the header for each byte
                pop     hl
                pop     de
                pop     bc
                pop     af
                call    exr_go
                jr      exc_end
    ENDIF
exc_own:
                pop     af
                call    exc_hook
                jr      exc_end

; gp_ext -- GET / PUT on a cartridge's file: HL = the block, [the text] [the verb].
gp_ext:
                pop     de
                pop     af
                cpl                         ; GP_VERB_GET has bit 7, GP_VERB_PUT not
                and     $80
                ld      b,a
                ld      a,4
                jp      ext_call            ; HL = the text, as the handler leaves it
