; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; usr.asm -- DEF USR[n]=addr (statement) and USR[n](arg) (expression function), and
; the DEFINT / DEFSNG / DEFDBL / DEFSTR type statements (ex_deftype, which have their
; own tokens). ex_def hands DEF FN to basic/deffn.asm. The start (basic/interp.asm) sets the
; ten USR vectors.
;
;   DEFUSR[n] = <addr>      ; store a machine-code entry address (USR0..USR9)
;   x = USR[n](<arg>)       ; call that routine; the non-,R way a loader stub
;                           ; jumps into freshly BLOAD'ed code
;
; The vectors live in the documented USRTAB sysvar ($F39A, 10x2 bytes; see
; sysvars.inc).
;
; Tokens (MSX2 Technical Handbook Table 2.20): DEF = $97, USR = $DD. `DEFUSR` is two
; tokens ($97 $DD); an optional USR number 0..9 follows as a digit token ($11+n).
;
; Calling convention (measured black-box on the Philips VG-8020; observed outputs
; only, no disassembly): an integer argument goes to DAC+2..3 (16-bit LE at offset 2
; of the 8-byte DAC $F7F6, DAC+0..1 = 0) with VALTYP ($F663) = 2; a float argument is
; the whole DAC with VALTYP 4/8 (FAC already holds the same BCD bytes); the routine
; is entered with HL = DAC and A = VALTYP. The RESULT is DAC again, typed by VALTYP,
; which the routine may change -- HL on return means nothing. A routine that never
; RETs is fine.
;
; Clean-room: original code; DEF USR / USR *semantics* from the public MSX-BASIC
; language reference; tokens from Table 2.20; USRTAB from C-BIOS sysvars. No
; disassembly.

; lh_jphl -- the loaded code of a BLOAD ,R (basic/tapefile.asm), with the registers it gets on every generation.
; Evidence: evidence/tapestart_probe.out.
lh_jphl:
                ld      bc,0
                ld      de,7
                ld      a,b
                add     a,b                 ; F = $40
                jp      (hl)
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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    41
                include "basic/mcl.asm"
MCL_PART        defl    25
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    51
                include "basic/mcl.asm"
MCL_PART        defl    16
                include "basic/mcl.asm"
MCL_PART        defl    12
                include "basic/mcl.asm"
    ENDIF
; --- usr_index: read an optional USR number 0..9 from (HL) ------------------
; out: A = index (0 if none present); HL advanced past a digit token if taken.
; The number crunches to a digit token ($11..$1A).
usr_index:
                dec     hl
                rst     $10
                cp      INT_DIGIT_BASE      ; $11
                jr      c,usi_dflt
                cp      $1A+1               ; $11..$1A -> digits 0..9
                jr      nc,usi_dflt
                sub     INT_DIGIT_BASE      ; A = 0..9
                inc     hl
                ret
usi_dflt:
                xor     a                   ; default USR0
                ret

; usr_value: the operand in hand := the value in DAC, of the type VALTYP. Clobbers A, DE.
usr_value:
                rst     $28
                ret     p                   ; a float or a string is where it belongs already
                ld      de,(DAC+2)          ; an integer
                ret

                include "basic/data.asm"
                include "basic/math-atn.asm"
; FRMQNT ($542F), MS-BASIC's "evaluate an address" (MSX2 Technical Handbook, App. 2), for code outside BASIC:
; HL = the text; out: DE = the value as an address, -32768..65535 (65535 and -1 alike), HL past the expression.
; A string is Type mismatch, a value outside the range Overflow, both raised at once.
                ds      $542F - $, $00
zb_frmqnt:
                jp      eval_addr
; $5432, FRMQNT behind its FRMEVL: DE = the value in DAC, of type VALTYP, as an address. HL is kept. A disk ROM calls it for the
; record's number of GET and PUT. Evidence: evidence/dbldiv_probe.py.
                push    hl
                call    $5439
                ex      de,hl
                pop     hl
                ret
; $5439: the value in DAC, of type VALTYP; out: HL = it as an address. Errors as FRMQNT's. The MSX2's sub-ROM calls it.
; Evidence: evidence/mainentry_probe.out (the same on MSX1).
                ds      $5439 - $, $00
                ld      de,(DAC+2)          ; where an integer is
                call    fac_to_int_addr
                ex      de,hl
                ret

; --- ev_usr: USR[n](arg) factor (called from expr.asm ev_f) ----
; in:  HL -> the USR token. out: DE = result, HL past ')'.
ev_usr:
                inc     hl                  ; past USR token
                call    usr_index           ; A = index 0..9
                push    af                  ; save index
                dec     hl
                rst     $10
                call    ev_f_paren          ; the argument, of either type; `USR` or `USR1` alone: Syntax error
                ; The argument's type travels to the routine; usr_ret decides the result's
                ; type from VALTYP. A string has the address of its descriptor in DAC+2 (for a
                ; variable its own one), as on the VG-8020.
                ; Evidence: evidence/usrstr_measure.out.
                pop     af                  ; A = index

; --- call USRTAB[A] with the argument in DAC; the result is DAC ---
; in:  A = index, DE = argument. out: DE = result. HL (the text) preserved.
; A vector of 0 is jumped to: `DEFUSR=0:A=USR(0)` is the MSX reset, as on the CF-3300
; (loaders re-boot that way). An unset slot is &H475A, the error entry.
; Evidence: evidence/roboirq_fix15.out.
                push    hl                  ; the text must survive the routine
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB           ; 8-bit index add -- see usr_setslot's
                add     a,l                 ; assert for why no carry is possible
                ld      l,a                 ; HL = slot
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = routine address (0 too: a reset)
                ; The published convention, as measured on the VG-8020: the argument in
                ; DAC with its type in VALTYP, HL = DAC, A = VALTYP, a string's descriptor in DE.
    IF VALTYP_PUB != FACTYP
                db      VALTYP_PUB_IS_NOT_FACTYP__USR_CALL_MUST_STORE_IT
    ENDIF
                ; A constant or a worked-out string is let go of before the call, so the next string can take its place.
                ; Evidence: evidence/KVA_run1.out.
                rst     $28
                ld      hl,(DAC+2)
                call    z,str_drop
                ld      a,(FACTYP)
                cp      2
                call    z,zf_int            ; an integer: into DAC; A = VALTYP ($F663) for the routine
                ld      hl,DAC              ; HL = DAC on entry
                ld      de,usr_ret          ; continuation after the routine RETs
                push    de
                push    bc                  ; routine entry
                ld      de,(DAC+2)          ; a string's descriptor. Evidence: evidence/usrcall_probe.out
                ; USR: user machine code in RAM; gets HL = DAC, A = VALTYP, DE = a string's descriptor
                ret                         ; -> routine; its RET -> usr_ret
; --- ex_deftype: DEFSTR, DEFINT, DEFSNG, DEFDBL <letter>[-<letter>][,...] ---------
; In: C = the token. Each letter's type goes into DEFTBL as its range is read, so an error further on leaves the ranges
; in front of it done, as on the references.
    IF (DEFINT_TOKEN != DEFSTR_TOKEN+1) || (DEFSNG_TOKEN != DEFSTR_TOKEN+2) || (DEFDBL_TOKEN != DEFSTR_TOKEN+3)
                db      EX_DEFTYPE_COUNTS_FROM_DEFSTR
    ENDIF
ex_deftype:
                ld      a,c
                sub     DEFSTR_TOKEN
                ld      b,a
                ld      a,DEFTBL_STR
                jr      z,edt_type
                ld      a,1
edt_double:                                 ; 2, 4, 8
                add     a,a
                djnz    edt_double
edt_type:
                ld      c,a
edt_item:
                call    req_letter
                ld      e,a                 ; the first
                ld      d,a                 ; and the last
                rst     $10
                cp      MINUS_TOKEN
                jr      nz,edt_fill
                rst     $10
                call    req_letter
                ld      d,a
                rst     $10
edt_fill:
                ld      a,d
                sub     e
                jp      c,err_syntax
                inc     a
                ld      b,a
                push    hl
                ld      d,0
                ld      hl,DEFTBL-'A'
                add     hl,de
edt_letter:
                ld      (hl),c
                inc     hl
                djnz    edt_letter
                pop     hl
                call    skip_comma
                jr      z,edt_item
                ret
