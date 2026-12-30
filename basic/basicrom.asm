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

; The empty program above BOTTOM, which a cartridge's INIT raises to keep RAM for itself. No H.STKE yet: it comes after the banner.
; Evidence: probes/basic/basic_probe_cartclaim.py.
boot_prog:
                ld      hl,(BOTTOM)
                ld      (hl),0              ; the 0 before the first line
                inc     hl
                ld      (TXTTAB),hl         ; new_prog_quiet keeps the base it finds
new_prog_quiet:
                xor     a
                ld      h,a                 ; A = 0
                ld      l,a
                ld      (OLDTXT),hl         ; NEW wipes the program -> no CONT resume
                ld      (TRACEFLAG),a       ; NEW is the only thing that clears TRON
                ld      (PTRFLG),a          ; no line addresses in an empty program
                ld      (ONEFLG),a          ; and no error handler that runs
                ; The base is TXTTAB as it stands: a program may have moved it
                ; (`POKE &HF677,&HC0:POKE &HC000,0:NEW` puts the program at $C001).
                ; The cold start seeds $8001.
                ld      hl,(TXTTAB)
                ld      (hl),a              ; $0000 end marker at the base (A = 0)
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (VARTAB),hl
                jp      vars_reset          ; rebase the scalar and array regions

; --- ex_next: NEXT [<variable>[,<variable>]...] ----------------------------------
; A loop is found by the address of its variable, so an array element matches none, though
; its subscript is worked out: `NEXT A(99)` is Subscript out of range. A variable that does
; not exist is made, as any other target. The search goes up from SAVSTK, the newest frame,
; as long as the frames are FORs: the innermost GOSUB ends it. The loops inside the one found are closed; if none is, all stay.
; `NEXT B,A` is `NEXT B : NEXT A`; the comma is read only when B's loop has ended.
ex_next:
                jr      nz,nx_item
                call    nx_first            ; no variable: the newest loop
                jr      nx_have
nx_comma:
                dec     hl
                rst     $10
                ld      de,0                ; `NEXT B,`: matches none
                jr      z,nx_find
nx_item:
                call    ptr_named           ; DE = the variable's value
nx_find:                                    ; DE = the variable's value, HL = the cursor
                call    nx_first
nx_scan:
                push    hl
                call    pu_deref_body       ; the address of its variable's value
                rst     $20
                pop     hl
                jr      z,nx_found
                ld      bc,FOR_FRAME
                add     hl,bc
                call    nx_more
                jr      nx_scan

; nx_first: the cursor HL waits in TEMP, as on the references; HL = the newest frame, checked as nx_more does. Keeps BC, DE.
; nx_more: back if a FOR frame is at HL, else NEXT without FOR. Keeps BC, DE, HL.
nx_first:
                ld      (TEMP),hl
                ld      hl,(SAVSTK)
nx_more:
                ld      a,(hl)
                cp      FOR_TOKEN
                ret     z
                ld      a,1
                jp      raise_error

; HL = the frame. Its fields are read in their order.
nx_found:
                ld      (SAVSTK),hl
nx_have:
                ld      (hl),0              ; while the variable is counted on, the frame is no loop: after an Overflow the originals find
                inc     hl                  ; neither it nor what is under it, though it keeps its space
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the variable's value
                inc     hl
                ld      b,(hl)              ; B = what ends the loop
                inc     hl
                ld      a,(hl)              ; A = the type
                inc     hl
                push    bc                  ; [what ends it]
                cp      2
                jr      nz,nx_real
                ld      bc,FOR_INT
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the step
                inc     hl
                push    hl                  ; [the limit]
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl
                or      a
                adc     hl,bc
                jp      pe,err_overflow     ; past the integers: nothing is stored
                ex      de,hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                pop     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the limit
                inc     hl
                push    hl                  ; [the line]
                ex      de,hl
                ld      d,b
                ld      e,c
                call    cmp16_bits
                jr      nx_test
nx_real:
                push    af
                push    de
                call    ld_arg              ; ARG := the step
                pop     de
                pop     af
                push    hl                  ; [the limit]
                push    af
                push    de
                ex      de,hl
                ld      bc,DAC
                call    opd_dbl             ; DAC := the variable
                call    fp_add
                pop     de
                pop     af
                push    af
                push    de
                cp      8
                jr      z,nx_put
                ld      hl,DAC              ; a single: the digits past the sixth are cut off, not rounded, as on the originals
                call    dbl_tail
nx_put:
                pop     de
                pop     bc
                ld      c,b                 ; 4 or 8, its size too
                ld      b,0
                ld      hl,DAC
                ldir
                pop     hl
                call    ld_arg              ; ARG := the limit
                push    hl                  ; [the line]
                call    fp_cmp
nx_test:                                    ; A = 1 / 2 / 4: the variable <, =, > the limit
                pop     hl
                pop     bc
                cp      b
                jr      z,nx_end
                ex      de,hl
                ld      hl,(SAVSTK)
                ld      (hl),FOR_TOKEN
                ex      de,hl
                ld      e,(hl)              ; on with the body
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (CURLIN),de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jp      go_stmt
nx_end:
                ld      de,4                ; the loop is over: its frame goes
                add     hl,de
                ld      (SAVSTK),hl
                ld      hl,(TEMP)
                call    skip_comma
                jp      z,nx_comma
                jp      go_stmt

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
MCL_PART        defl    21
                include "basic/mcl.asm"
MCL_PART        defl    9
                include "basic/mcl.asm"
MCL_PART        defl    51
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    14
                include "basic/mcl.asm"
MCL_PART        defl    30
                include "basic/mcl.asm"
    ENDIF
