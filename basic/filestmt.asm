; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; --- brom_find: the slot of a cartridge with a BASIC program at $8000 ---------
; The boot scan (C-BIOS's search_roms) marks it in SLTATR, the published table: a byte for each
; page of each slot, bit 7 = a TEXT word. MS-BASIC's table is the same (measured:
; probes/basic/basic_probe_basicrom.py). The table stays valid, so BASIC can start a second time: a disk ROM
; does that when a program restarts it.
; out: Z = none; NZ, A = the slot id. Clobbers BC, DE, HL.
brom_find:
                ld      hl,SLTATR + 2       ; page 2 of slot 0
brf_lp:
                bit     7,(hl)
                jp      nz,slt_slot
                ld      de,4
                add     hl,de
                ld      a,l
                cp      low (SLTATR + 66)
                jr      nz,brf_lp
                ret                         ; Z

; fn_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
fn_fpos:
                add     a,a
                call    H_SAVD
                call    get_byte2
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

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

; --- ex_on: ON <expr> GOTO/GOSUB <line>[,<line>...] -------------------------
; Evaluates expr (1-based index N). Finds the Nth branch target in the
; comma-separated $0E list and branches (GOTO) or calls (GOSUB) to it.
; N=0 or N > count of targets falls through to the next statement.
; Source: public MSX-BASIC language reference (ON...GOTO/GOSUB semantics).
ex_on:
                cp      ERROR_TOKEN         ; ON ERROR GOTO / GOTO 0
                jp      z,ex_on_error       ; (not an <expr> ON...GOTO/GOSUB list)
                call    ms_ongotp
                jp      c,ex_on_expr
                ld      a,b                 ; B = how many lines its list may have, C = where in TRPTBL the first goes
                add     a,a
                add     a,b
                add     a,low (ZTRAP+1)
                ld      b,c
                ld      c,a
; ON KEY / STRIG / STOP / SPRITE / INTERVAL GOSUB: each line goes into its event's entry of TRPTBL, and an empty place
; in the list clears one.
; Evidence: docs/spec-traps-t3-key.md, docs/spec-traps-t2-strig.md.
                rst     $10
                rst     $08
                db      GOSUB_TOKEN
one_lp:
                dec     hl
                rst     $10
                push    bc
                ld      de,0
                call    is_lref
                jr      nz,one_put
                call    lref_bc
                push    hl
                call    goto_find
                ex      de,hl
                pop     hl
one_put:
                pop     bc
                push    hl
                ld      h,high ZTRAP
                ld      l,c
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                inc     hl
                ld      c,l
                pop     hl
                call    list_next
                ret     nz
                djnz    one_lp
                jp      err_syntax          ; one line too many

                include "basic/traps.asm"
; --- str_room: A = a length -> DE = that many bytes of string space (for length 0 the lowest one in use).
; Keeps A; clobbers BC, HL, IX. Out of string space is raised.
str_room:
                ld      c,a
                call    srm_try
                jr      nc,srm_ok
                push    bc
                call    str_gc
                pop     bc
                call    srm_try
                ld      a,ERRNO_STROOM
                jp      c,raise_now
srm_ok:
                ld      a,c
                ret
srm_try:                                    ; C = the length -> DE; CF: no room
                ld      hl,(FRETOP)
                ld      b,0
                or      a
                sbc     hl,bc
                ld      de,(STKTOP)
                rst     $20
                ret     c
                ld      (FRETOP),hl
                ex      de,hl
                inc     de                  ; (no string ends at $FFFF: CF stays clear)
                ret

; =============================================================================
; + - * / ^ and the comparisons
; =============================================================================
; --- op_int: HL = the left operand, DE = the right one, both integers; FACTYP 2. C = the operator's id (3..7 + - * / ^,
; or $10 | the relation bits asked for). Out: the result in DE under FACTYP 2, or in DAC under 4 or 8.
; Clobbers A, B, C, DE, HL.
; Evidence: evidence/loopprof_host.out, evidence/loopprof_host.py@75c35e018.
op_int:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                jr      nz,opi_sub
                adc     hl,de               ; CF = 0
                jp      pe,opi_undo
opi_ok:
                ex      de,hl
                ret
opi_undo:                                   ; past the integers: HL = the left operand again
                or      a
                sbc     hl,de
                jp      opi_dbl
opi_sub:
                dec     a
                jr      nz,opi_mul
                sbc     hl,de               ; CF = 0
                jp      po,opi_ok
                ; -32768 on the right: the reference's result wraps (`0-cint(-32768)` is -32768,
                ; `32767-cint(-32768)` is -1), and is a double. With `+` it does not wrap.
                ; Evidence: docs/fixpoint8000-msx1-sweep.md §5.4.
                ld      a,d
                xor     $80
                or      e
                ex      de,hl
                jp      z,fac_to_dbl
                ex      de,hl
                add     hl,de               ; the left operand again
                jp      opi_dbl
opi_mul:
                dec     a
                jp      z,opi_times         ; (page 0, for IMULT)
                bit     4,c
                jp      z,opi_dbl           ; `/` and `^` work on doubles
                jp      cmp16_bits

; mem_set: DE = MEMSIZ, HL = STKTOP. Keeps both, and BC. PRMDRV, where the chain of FN calls begins, never changes.
; The files' table goes with them, FILTAB = MEMSIZ + 2; file_tab fills it, once the stack is not where it comes.
mem_set:
                push    hl
                ld      hl,PRMSTK
                ld      (PRMDRV),hl
                ld      h,d
                ld      l,e
                ld      (MEMSIZ),hl
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                pop     hl
                ld      (STKTOP),hl
                ret

; stop_trap -- is there a STOP trap to take CTRL-STOP or CTRL-C? NZ: yes, HL = its entry in the table. Z: no, a break: a typed line, STOP
; not ON (bit 0; it is set in the handler and after STOP STOP too), or ON without a handler. In this KEY(n) ON is different: it takes the key
; without a handler too (docs/concepts/interrupts-and-traps.md). Clobbers A.
; Evidence: evidence/AE_trapref3.out, evidence/trapref_probe.py@75c35e018.
stop_trap:
                call    is_direct
                ret     z
                ld      hl,ZTRAP+ZTI_STOP*ZTRAP_ENTSZ
                bit     0,(hl)
                ret     z
                inc     hl
                ld      a,(hl)              ; the handler's line
                inc     hl
                or      (hl)
                dec     hl
                dec     hl
                ret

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
