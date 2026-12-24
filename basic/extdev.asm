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
; where a disk file has its drive (0 .. 8) and BASIC's own devices $FC and up. DISK_FCB_DRV holds the same value while
; the name is parsed. A cartridge's file goes the way of a disk file, and blk_ext tells them apart where the disk ROM's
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

BLK_DEV         equ     4                   ; in a block: the drive or the device

; In a block of a cartridge's file, +3 is a byte read and held for the next read when bit 0 of +5 is set.

; ext_name -- is the name at HL (up to the `"`) one of a cartridge's device?
; out: CF = 1: HL past its `:`, DISK_FCB_DRV = the device. CF = 0: HL kept; it is a file's name, with or without a drive.
; One letter is a drive when there is a disk ROM. Any other name with a `:` is a device's or Bad file name.
ext_name:
                push    hl
                ld      de,PROCNM
                ld      b,15                ; a longer name is cut
exm_lp:
                ld      a,(hl)
                cp      '"'
                jr      z,exm_file
                or      a
                jr      z,exm_file
                inc     hl
                cp      ':'
                jr      z,exm_colon
                inc     b
                dec     b
                jr      z,exm_lp
                call    upcase
                ld      (de),a
                inc     de
                dec     b
                jr      exm_lp
exm_colon:
                xor     a
                ld      (de),a
                ld      a,b
                cp      14
                jr      c,exm_ask
                call    diskslot_test
                jr      nz,exm_file         ; one letter, or none
exm_ask:
                push    hl
                call    ext_ask
                pop     hl
                jp      nc,pdf_badname      ; raises
                ld      (DISK_FCB_DRV),a
                pop     de
                ret
exm_file:
                pop     hl
                or      a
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

; blk_ext -- HL = a block: CF = 1 when its file is a cartridge's. All registers are kept.
; act_ext -- the same for the file FCH_ACTIVE; HL = its block, A is lost. A tape's file is never the active one: file 0
; is then, closed, and nothing has filled its block since MAXFILES= made it.
act_ext:
                ld      a,(FCH_ACTIVE)
                call    ms_blk
                ret     z                   ; not open (CF = 0)
blk_ext:
                push    bc
                push    hl
                ld      b,a
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a,(hl)
                sub     (16 + 1) * 4        ; page 1 of slot 1
                cp      $FC - (16 + 1) * 4
                ld      a,b
                pop     hl
                pop     bc
                ret

; ext_call -- the handler of the file whose block is at HL: A = the function, C, B, DE as it wants them. Out: what
; it returns, but IX. PTRFIL is the block while a byte goes or comes or the file is closed, as in MS-BASIC, and what
; it was after that (its low byte is PRDEST).
ext_call:
                push    ix
                push    iy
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
                push    bc
                push    de
                push    hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a,(hl)
                ld      b,a
                and     3
                ld      (DEVICE),a
                ld      a,b
                rrca
                rrca
                and     $3F
                add     a,low SLTATR        ; slt_slot looks at L only
                ld      l,a
                ld      a,6
                call    slt_word
                pop     hl
                pop     de
                pop     bc
                pop     af
                call    CALSLT
                ei
                pop     ix
                ld      (PTRFIL),ix
                pop     iy
                pop     ix
                ret

; ext_open -- the file opened by its cartridge. HL = the block, D = the file number, E = the mode, [the text].
ext_open:
                ld      a,(DISK_FCB_DRV)
                ld      d,a
                push    hl
                ld      bc,BLK_DEV
                add     hl,bc
                ld      (hl),a
                xor     a
                inc     hl
                ld      (hl),a              ; +5: no byte held
                inc     hl
                inc     hl
                ld      (hl),a              ; +7: not a tokenised program
                pop     hl
                call    ext_call            ; A = 0
                pop     hl
                jp      ms_xora             ; PTRFIL := 0

; ext_in -- din_call for a cartridge's file: B = its op, HL = the block, [IX]. A byte that is only looked at stays in
; the block for the next read; ext_back gives it to the cartridge when the statement is done with the item.
ext_in:
                push    bc
                push    hl
                inc     hl
                inc     hl
                inc     hl
                ld      a,(hl)              ; the byte held
                inc     hl
                inc     hl
                bit     0,(hl)
                ld      (hl),0              ; +5: no byte held
                pop     hl
                jr      nz,exi_got
                push    hl
                ld      a,8
                call    ext_call
                pop     hl
                jr      c,exi_end
exi_got:
                pop     bc
                or      a
                bit     1,b
                jr      z,exi_out
                inc     hl
                inc     hl
                inc     hl
                ld      (hl),a
                inc     hl
                inc     hl
                ld      (hl),1
exi_out:
                jp      din_out
exi_end:
                pop     bc
                ld      a,$1A
                jr      exi_out

; ext_back -- after an item of INPUT # or LINE INPUT #: a byte that was only looked at goes back. HL kept.
ext_back:
                push    hl
                call    act_ext
                jr      nc,exb_out
                push    hl
                inc     hl
                inc     hl
                inc     hl
                ld      c,(hl)
                inc     hl
                inc     hl
                bit     0,(hl)
                ld      (hl),0
                pop     hl
                ld      a,18
                call    nz,ext_call
exb_out:
                pop     hl
                ret

; ext_fn -- EOF, LOF, LOC or FPOS of file E (D = 0), C = din_call's op (4, 6, 8; 2 for FPOS). A cartridge's file: its
; answer is the function's value, and this does not return to its caller. Another one: HL = its block; AF, C, DE kept.
ext_fn:
                push    af
                ld      a,e
                call    ms_blk
                call    blk_ext
                jr      c,exf_go
                pop     af
                ret
exf_go:
                pop     af
                pop     af                  ; the caller
                ld      (DAC+2),de
                call    set_factyp2
                push    ix                  ; the evaluator's cursor, which usr_ret pops
                ld      a,18
                sub     c                   ; 14, 12, 10
                call    ext_call
                jp      usr_ret             ; the value in DAC, by VALTYP

; ev_ff_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
ev_ff_fpos:
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
                push    hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a,(hl)
                pop     hl
                cp      $FC
                jp      nc,ev_f_ifc
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

; rnd_ext -- the file FCH_ACTIVE is open for neither INPUT nor OUTPUT: Bad file mode for a disk's, but a cartridge
; reads and writes it. Out: A = 0, Z.
rnd_ext:
                call    act_ext
                jp      nc,sid_badmode
                xor     a
                ret

; gp_ext -- GET / PUT on a cartridge's file: HL = the block, [the text] [the verb].
gp_ext:
                pop     de
                pop     af
                cp      GP_VERB_PUT
                ld      b,$80
                jr      z,gpx_go
                ld      b,0
gpx_go:
                ld      a,4
                call    ext_call
                jp      exec_stmt           ; HL = the text, as the handler leaves it
