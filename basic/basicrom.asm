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

; dl_crunch -- the line in LINEBUF becomes the direct one, crunched in TOKBUF.
dl_crunch:
                call    curlin_direct
                ld      hl,LINEBUF
                ld      de,0                ; H.CRUN's line number
                jp      tokenise

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = VARTAB) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    1
                include "basic/circle.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    10
                include "basic/circle.asm"
MCL_PART        defl    3
                include "basic/mcl.asm"
    ENDIF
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
