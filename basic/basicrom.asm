; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; basicrom.asm -- a BASIC program cartridge runs at boot.
; The published MSX cartridge header is `AB` at the ROM's start, then the INIT,
; STATEMENT, DEVICE and TEXT words; a non-zero TEXT is a tokenised BASIC program
; that BASIC runs at boot. Measured on the VG-8020 with our own
; synthetic cartridge (evidence/basicrom_synth.out) and with Vampier's report,
; 3D Golf Simulation (evidence/basicrom_golf.out, run, never decoded):
;   * the cartridge stays mapped in PAGE 2 for good;
;   * TXTTAB = TEXT + 1 (the program's first line; TEXT holds its 0 byte);
;   * the variables start at $C000 (VARTAB), the first byte past the ROM;
;   * BASROM = the high byte of TXTTAB, and stays that after the program has ended (probes/basic/basic_probe_startprogs.py);
;   * it runs in the screen it finds, without the title and the function-key line: SCREEN 1 at WIDTH 29 as the BIOS
;     leaves it, or the start-up screen when there is a disk ROM; at END the prompt follows, the program still
;     LIST-able from the ROM.
; Clean-room: the header layout is the published cartridge format; the rest is
; black-box measurement. No reference ROM byte read. See basic/PROVENANCE.md.

; fn_chan: A = E = the argument, a file's number; D = 0, FACTYP 2. The hook comes before the argument is looked at.
; Evidence: evidence/hooksweep.out.
fn_chan:
                add     a,a                 ; an extension finds twice the function's row, as on the references
                call    H_SAVD
                call    get_byte2
                jp      fch_check           ; 5 / 59 / 52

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

; inp_end -- every variable has its item (basic/read.asm). DE = the last one's end: a comma, or the line's end.
inp_end:
                call    isflio              ; its hook once more, as on the references
                push    hl
                ld      a,(de)
                or      a
                ld      hl,msg_extra        ; `?Extra ignored`
                call    nz,print_string
                pop     hl
                jp      H_FINP

ms_blkptr:                                  ; PTRFIL := HL = file A's block; A = its mode, Z = closed
                call    ms_get
                ld      (PTRFIL),hl
                ret

; tap_ins -- B bytes (0 = 256) from the tape to HL. HL is behind them.
tap_ins:
                call    tap_in
                ld      (hl),a
                inc     hl
                djnz    tap_ins
                ret

                include "basic/screen.asm"
; boot_lay -- the start-up from H.RUNC on. The memory is laid out again, for a disk ROM or a cartridge may have lowered HIMEM, and the
; rest runs on a stack below what it now owns. The stack of before is where file buffers may come now, and clearing those would
; change a return address, so the stack is in the line buffer meanwhile (probes/basic/basic_probe_cartclaim.py).
; HIMEM stays as the start-up left it: $F380 from C-BIOS, or lower. mem_layout (basic/main.asm) keeps BASIC below the disk ROM's cells
; when CLEAR raises HIMEM. Evidence: evidence/himem_probe.py@75c35e018.
boot_lay:
                ; The cold start's H.RUNC, after the scan. A cartridge's program is in place by then, and running it does not call the
                ; hook again, as on the references: a cartridge may put VARTAB elsewhere there. Evidence: evidence/cartrunc_probe.out.
                call    brom_set
                call    hrunc
                ld      sp,BUF + 258
                call    mem_boot
                ld      sp,(SAVSTK)         ; 2 under STKTOP, for the zero word is there that ends the search for a frame
                call    ctl_reset
                jp      boot_main
