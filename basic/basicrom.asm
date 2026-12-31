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

; dac_below: CF := |DAC| < .nn, A = nn packed
dac_below:
                ld      hl,(DAC)            ; L = the lead byte, H = two digits
                ld      b,a
                ld      a,l
                and     $7F
                cp      64
                ret     nz                  ; another scale tells
                ld      a,h
                cp      b
                ret

; --- ex_return: RETURN [<line>] -----------------------------------------------
; The newest GOSUB frame, with every FOR opened since, goes, and the program goes on where it says. With no GOSUB the
; FORs go all the same and it is RETURN without GOSUB, whatever follows the word. `RETURN <line>` reads its line after
; that, as GOTO does, so an error in it is in RETURN's own line and finds the frame gone (as both references).
ex_return:
                call    H_RETU
                ld      (TEMP),hl           ; RETURN's own text, as on the references
                ld      hl,(SAVSTK)
                ld      de,FOR_FRAME
ret_walk:
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,ret_found
                add     hl,de
                jr      ret_walk
ret_found:
                ld      (SAVSTK),hl
                sub     GOSUB_TOKEN
                ld      a,3                 ; RETURN without GOSUB: the end of the stack, a zero
                jp      nz,raise_error
                ld      sp,hl               ; the frame is on this stack, and it goes: nothing below it is needed any more
                inc     sp
                pop     hl                  ; the trap's entry, or 0
                ld      a,h
                or      l
                call    nz,trap_return_check
                pop     de                  ; DE = the line
                pop     hl                  ; where to go on
                ld      (SAVSTK),sp
                push    hl
                ld      hl,(TEMP)
                dec     hl
                rst     $10                 ; Z iff the statement ends here
                jp      nz,ex_goto
                ld      (CURLIN),de
                pop     hl
                jp      go_stmt

; --- zb_frestr: FRESTR ($67D0), for code outside BASIC: VALTYP must be 3, or Type mismatch; DAC+2 = a string's descriptor,
; which goes if it is the newest temporary. Out: HL = the descriptor. Clobbers A, DE.
zb_frestr:
                rst     $28
                jp      nz,err_type
                ld      hl,(DAC+2)
; --- str_drop: HL = a string: if it is the newest temporary, it goes (Z). Keeps HL; clobbers A, DE.
; H.FRET finds the string in DE, as on the references (evidence/hooksweep.py).
str_drop:
                ex      de,hl
                call    H_FRET
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl
                rst     $20
                ex      de,hl
                ret     nz
                ld      (TEMPPT),hl
                ret

; ev_hook: H.EVAL, for an operand that is neither a number nor a variable: A = its first byte, HL on it. An extension that takes it drops
; the word under the hook and returns as one for H.ATTR does.
ev_hook:
                ld      bc,evh_done
                push    bc
                call    H_EVAL
                pop     bc
                ret

; --- sink_col: A = the 0-based column of the sink PRINT is writing to; CF set: B = the column from which a comma starts a new line, CF clear: a file ---
; Shared by the comma zones and TAB. Clobbers A, B and F only.
; A file's column is the byte at +8 of its block. No original writes it for a disk's file or CRT:, LPT:, GRP:, so it holds what was in memory there;
; ours is 0. A cartridge's device keeps its own there.
sink_col:
                call    isflio              ; its hook first, as on the references
                ld      a,(PRTFLG)
                or      a
                ld      a,(LPTPOS)          ; already 0-based
                ld      b,238
                scf
                ret     nz
                push    hl
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jr      z,pcz_scr
                call    blk_dev
                cp      16 + 4
                ld      a,0
                jr      c,pcz_ret
                ld      a,8
                add     a,l
                ld      l,a
                jr      nc,pcz_nc
                inc     h
pcz_nc:
                ld      a,(hl)
pcz_ret:
                pop     hl
                or      a
                ret
pcz_scr:
                pop     hl
                ld      a,(CLMLST)
                ld      b,a
                scf
                ld      a,(TTYPOS)          ; BASIC's own column: CLS leaves it alone
                ret

; --- sgc_vars: the strings of the variables from HL up to (ARYTA2). --- sgc_run: of the descriptors from HL up to there.
sgcv_other:
                add     a,l
                ld      l,a
                jr      nc,sgc_vars
                inc     h
sgc_vars:
                ld      a,(ARYTA2)
                cp      l
                jr      nz,sgcv_one
                ld      a,(ARYTA2+1)
                cp      h
                ret     z
sgcv_one:
                ld      a,(hl)              ; the type, which is the value's size
                inc     hl
                inc     hl
                inc     hl
                cp      3
                jr      nz,sgcv_other
                call    sgc_see
                jr      sgc_vars
sgc_run:
                ld      a,(ARYTA2)
                cp      l
                jr      nz,sgcr_one
                ld      a,(ARYTA2+1)
                cp      h
                ret     z
sgcr_one:
                call    sgc_see
                jr      sgc_run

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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    2
                include "basic/mcl.asm"
MCL_PART        defl    17
                include "basic/mcl.asm"
    ENDIF
