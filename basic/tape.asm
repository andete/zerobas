; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; tape.asm -- the tape: a file's header, written and looked for, CSAVE and CLOAD. BSAVE, BLOAD and text files: basic/tapefile.asm.
;
; Every byte goes through tap_in, tap_out, tap_read and tap_write (basic/field.asm), which keep BC, DE and HL and raise Device I/O
; error themselves, so nothing here looks at a carry. A file is a header block, ten times its type and its name, and its data:
; a program's text and at least seven zeros (CSAVE), first and last address, entry and the bytes (BSAVE), or blocks of 256
; characters (SAVE, OPEN).
;
; CLEAN-ROOM: own code. The formats are the MSX2 Technical Handbook's; the calls, the cells and the messages were measured on the
; VG-8020 and the NMS 8250 (evidence/tapeskip_probe.out, tapecells2_probe.out, tapeload_probe.out, fileflow_probe.out).

cfd_skip:
                ld      hl,cas_s_skip
                push    bc
                call    cas_say
                pop     bc
                pop     de
; cas_find -- the next file of the type in C with the name in FILNAM, a blank for any. The first ten bytes behind a tone must be the
; type; at the first that is not, the search goes on at the next tone, so a file's data needs no look. Out: the tape is behind the
; header, its name in FILNM2. Keeps DE.
cas_find:
                call    tap_read
                ld      b,10
cfd_type:
                call    tap_in
                cp      c
                jr      nz,cas_find
                djnz    cfd_type
                push    de
                ld      hl,FILNM2
                ld      b,6
                call    tap_ins
                ld      (hl),0              ; for print_string
                ld      hl,FILNAM
                ld      de,FILNM2
                ld      a,(hl)
                cp      ' '
                jr      z,cfd_found
                ld      b,6
cfd_name:
                ld      a,(de)
                cp      (hl)
                jr      nz,cfd_skip
                inc     hl
                inc     de
                djnz    cfd_name
cfd_found:
                ld      hl,cas_s_found
                call    cas_say             ; basic/print.asm
                pop     de
                ret
cas_s_found:    db      "Found:",0
cas_s_skip:     db      "Skip :",0
; --- fn_int: INT(x) -> the largest whole number not above x, of x's own type; a negative single that lost a fraction
; becomes a double, as on the references ---
fn_int:
                call    num_only
                ret     m                   ; an integer is whole already
                jp      ms_int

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

                ds      $668E - $, $00
                jp      str_room            ; $668E: room for A bytes, DE = their place: a disk ROM's LSET and RSET (evidence/getspa_probe.out)

; ex_cload -- CLOAD[?] [name]. What stands behind the name is not looked at, and the run is over in any case. The program in
; memory goes when the file is found, not before. The file's end is ten zeros in a row; the program's end is then found by its lines.
; CLOAD? compares instead: Verify error at the first byte that differs.
; Evidence: evidence/tapeload_probe.out, evidence/tapecells2_probe.out, evidence/statesweep_ref.out.
ex_cload:
                sub     PRINT_TOKEN         ; the ?
                sub     1
                sbc     a,a                 ; $FF with CF for CLOAD?, 0 for CLOAD, as on the references
                ld      (FRCNEW),a
                push    af
                jr      c,cld_verb
                dec     hl
cld_verb:
                rst     $10
                jr      nz,cld_named
                ld      c,0                 ; no name: the next one on the tape
                call    cnm_fill
                jr      cld_find
cld_named:
                call    cas_name
cld_find:
                ld      c,BASIC_ID
                call    cas_find
                pop     af
                jr      c,cld_verify
                call    new_prog
                call    tap_read
cld_store:                                  ; (tests/test_loadbase.py enters here)
                ld      hl,(STKTOP)
                ld      de,2-STK_STORE_RESERVE ; the room a typed line has too (basic/linestore.asm)
                add     hl,de
                ex      de,hl               ; DE = where the memory ends for it
                ld      hl,(TXTTAB)
cld_text:
                ld      b,10
cld_byte:
                rst     $20
                jr      nc,cld_full
                call    tap_in
                ld      (hl),a
                inc     hl
                or      a
                jr      nz,cld_text
                djnz    cld_byte
                ld      (hl),a              ; a number's own zeros may have ended it one early
                ld      hl,(TXTTAB)
                call    relink_from
                inc     hl
                ld      (VARTAB),hl
cld_end:
                call    TAPIOF
                call    runc_reset
                jp      repl_tape
cld_full:
                call    new_prog
                ld      a,7                 ; Out of memory, and no program is left
                jr      cld_raise
cld_verify:
                call    lines_to_numbers
                call    tap_read
                ld      de,(VARTAB)
                dec     de
                ld      hl,(TXTTAB)
cvf_byte:
                call    tap_in
                cp      (hl)
                jr      nz,cvf_bad
                rst     $20
                inc     hl
                jr      nz,cvf_byte
                jr      cld_end
cvf_bad:
                ld      a,20                ; Verify error
cld_raise:
                call    TAPIOF              ; it keeps A
                jp      raise_error
