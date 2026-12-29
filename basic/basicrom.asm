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

; file_line -- a line of the text in file 0 into LINEBUF, and into the program. A line that is too long goes on as another one. At the end
; the file is closed, and FILNAM's first byte says whether the program runs.
file_line:
                call    H_DSKC
                ld      hl,LINEBUF
fll_byte:
                push    hl
                call    arl_getbyte
                pop     hl
                jr      c,fll_end
                cp      $0A
                jr      z,fll_byte
                cp      $0D
                jr      z,fll_line
                ld      c,a
                ld      a,l
                cp      low (LINEBUF+LINEMAX)
                jr      nz,fll_put
                push    bc
                call    fll_store
                pop     bc
                ld      hl,LINEBUF
fll_put:
                ld      (hl),c
                inc     hl
                jr      fll_byte
fll_line:
                call    fll_store
                jp      repl_quiet
fll_end:
                ld      a,l
                cp      low LINEBUF
                jr      z,fll_close
                call    fll_store           ; the last line has no Return
                call    H_MAIN
fll_close:
                xor     a
                call    fch_do_close_ch
                call    scr_plain           ; no file is in use any more
                ld      hl,NLONLY           ; ,R: the clearing before the run leaves the other files open
                res     0,(hl)
                ld      a,(FILNAM)
                or      a
                jp      nz,run_prog
                jp      repl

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

; boot_lay -- the start-up from H.RUNC on. The memory is laid out again, for a disk ROM or a cartridge may have lowered HIMEM, and the
; rest runs on a stack below what it now owns. The stack of before is where file buffers may come now, and clearing those would
; change a return address, so the stack is in the line buffer meanwhile (probes/basic/basic_probe_cartclaim.py).
; HIMEM stays as the start-up left it: $F380 from C-BIOS, or lower. mem_layout (basic/main.asm) keeps BASIC below the disk ROM's cells
; when CLEAR raises HIMEM. Evidence: evidence/himem_probe.py@75c35e018.
boot_lay:
                call    boot_prog           ; once more, as an INIT may have raised BOTTOM
                ; The cold start's H.RUNC, after the scan. A cartridge's program is in place by then, and running it does not call the
                ; hook again, as on the references: a cartridge may put VARTAB elsewhere there. Evidence: evidence/cartrunc_probe.out.
                call    brom_set
                call    hrunc
                ld      sp,BUF + 258
                call    mem_boot
                ld      sp,(SAVSTK)         ; 2 under STKTOP, for the zero word is there that ends the search for a frame
                call    ctl_reset
                jp      boot_main
