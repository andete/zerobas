; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cload.asm -- RUN, and the main ROM's side of CLOAD and CSAVE.
;
; CLOAD, CSAVE and the tape's part of BSAVE and BLOAD are in overflow/loadsave.asm and overflow/tapeprog.asm. Here is what they call back
; into: the name (cas_name), the search on the tape (cas_open_match), the end of a load (load_commit_prog); and the reader of
; a text on tape (cas_get). LOAD, MERGE and RUN "name" are in basic/filestmt.asm.
;
; Cassette file format (MSX2 Technical Handbook, cassette file format): two tape
; blocks, one TAPION each, as for BSAVE. A header block (10x file-id $D3 + 6-char
; name), then a data block holding the program image without the binary's 6-byte
; address header: lines of [link:2 LE][lineno:2 LE][tokens...][00] ending in a $0000
; link word (the layout at TXTBASE, see program.asm). The tape gives no end-of-data
; signal, so the reader stops exactly at the $0000 end-link. `relink` recomputes the
; saved absolute links after the load.
;
; Clean-room: the file-type id ($D3) and the cassette block layout are from the
; MSX2 Technical Handbook (cassette file format, an allowed source); the in-RAM
; line-link program format and TXTBASE are this project's own / oracle-confirmed
; (program.asm, sysvars.inc). TAPION/TAPIN/TAPIOF are the documented BIOS
; contract (sysvars.inc). See PROVENANCE.md. No disassembly.

; --- CLOAD / LOAD statements ---------------------------------------------------
; ls_cload (overflow/loadsave.asm) and the tape reader (overflow/tapeprog.asm) call
; back into the routines below through p1cb.

; --- do_run: RUN | RUN <lineno> | RUN <name expression> ---------------------
; in: HL -> the bytes after the RUN token.
; Dispatch on the first non-space byte:
;   end / ':'      -> bare RUN
;   LINENO_TOKEN   -> RUN <lineno> ($0E + 16-bit value): dr_lineno
;   anything else  -> RUN <name>: ex_run_file (basic/filestmt.asm), LOAD <name>,R
; Bare RUN and RUN <lineno> load nothing and stay here.
;
; The name is a string expression (docs/spec-basic-fnrun.md). The stored bytes after
; the token separate it from RUN <lineno>, identical on the VG-8020 and CF-3300:
;
;       1 RUN 30   ->  8a 20 0e 1e 00 00      RUN_TOKEN ' ' $0E + word 30
;       1 RUN A$   ->  8a 20 41 24 00         RUN_TOKEN ' ' "A$"
;
; basic/tokenise.asm emits LINENO_TOKEN ($0E) only for the number form, so a test for
; $0E separates them. A non-quote argument must not fall to `jp run_prog`: it would
; eat the argument and restart the program forever, where the CF-3300 answers
; `File not found in 30`.
; --- dr_lineno: RUN <lineno> -- restart, then begin at the named line --------
; in: HL -> the line reference (docs/spec-basic-runline.md).
;
; A bare RUN that starts elsewhere. The variables, the handler and the CONT point go before
; the line is looked for, so they are gone after `RUN 15` with no line 15 too.
ex_run:
                jp      z,run_prog
                call    is_lref
                jp      nz,ex_run_file      ; RUN <name> (basic/filestmt.asm)
                push    hl
                call    run_reset
                pop     hl
                call    jump_line
                jp      go_line

; cas_name -- CLOAD's and CSAVE's name, a string expression at HL, as typed: six characters in CAS_WANT. An empty one: Illegal function call.
cas_name:
                call    str_arg
                or      a
                jp      z,gb_illegal
                ld      c,a
                ld      de,CAS_WANT
                ld      b,6
cnm_char:
                ld      a,c
                or      a
                ld      a,' '
                jr      z,cnm_put
                dec     c
                ld      a,(hl)
                inc     hl
cnm_put:
                ld      (de),a
                inc     de
                djnz    cnm_char
                ld      hl,(FN_RESUME)
                ret

; --- cas_open_match: resident marshalling shim ------------------------------
; docs/spec-eviction-g5-space.md. The name-match loop + cas_skip_data
; (basic/casmatch-body.inc) live in overflow/casmatch.asm (OVF_IDX_CASMATCH). No register
; inputs: the body touches only RAM (CAS_WANT*/CAS_HDRNAME/CAS_HDRID) and BIOS
; (TAPION/TAPIN). This stub calls the tenant and converts CM_STATUS to CF.
;   out: CF clear = matched, CAS_HDRID set; CF set = not found or tape error.
; Callers: overflow/tapeprog.asm, and OPEN (basic/fileopen.inc).
cas_open_match:
                call    sc_inl1             ; tenant call
                db      low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_CASMATCH)
                ld      a,(CM_STATUS)
                or      a
                ret     z                   ; matched -> CF clear
                scf
                ret

; --- load_commit_prog: commit a freshly loaded program -----------------------
; The tape reader's (via p1cb); a disk ROM's LOAD is adopted at NEWSTT (newstt_go).
;   in:  CLPTR = the store cursor just past the last line.
;   out: CF clear = loaded, run it. `relink`'s carry is not a result, hence the `or a`.
load_commit_prog:
                ; --- write the $0000 end-of-program marker and set VARTAB ---
                ld      hl,(CLPTR)
                ld      (hl),0
                inc     hl
                ld      (hl),0
                inc     hl
                ld      (VARTAB),hl
                ; (TXTTAB is left as it stands -- the load went there)

                ; --- relink: recompute every line's absolute link pointer ---
                ; (the saved links are addresses from the saving machine)
                call    relink
                call    hstke               ; LOAD, once
                or      a                   ; CF clear: loaded
                ret

                include "basic/arrays.asm"

; newstt_go -- NEWSTT ($4601) for code outside BASIC (basic/vars.asm). That code may have loaded a program first
; (a disk ROM's H.BINL sets VARTAB and has the lines relinked at $4253). Then the statement runs, and what follows
; it in memory, a typed line's too.
newstt_go:
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,relink            ; one that left that out: the variables still begin inside its text
                pop     hl
                jp      exec_stmt

; --- ex_motor: MOTOR | MOTOR ON | MOTOR OFF ---------------------------------
; Exactly three forms; everything else is a Syntax error (measured, spec §3.5):
; MOTOR 1, MOTOR 0, MOTOR "ON", MOTOR A, MOTOR ON,OFF, MOTOR ON, -- and, unlike
; every other ON/OFF statement, MOTOR STOP. So onoff_decode returns which
; sub-keyword it saw, and the 2-way policy is this caller's single `cp ZTS_STOP`.
;
; The body is the BIOS STMOTR ($00F3) with the MSX convention: A=0 stop, A=$FF
; toggle, otherwise start. ZTS_OFF/ZTS_ON are 0/1 (sysvars.inc), so onoff_decode's
; answer is the STMOTR argument as it stands.
ex_motor:
                ; Not ON/OFF/STOP. A bare MOTOR is the toggle form, but only at a
                ; statement boundary: `MOTOR 1` and `MOTOR A` must not toggle and
                ; swallow their argument. onoff_decode returns the original token
                ; in A on the CF=0 path, so no re-read of (HL) is needed.
                ld      a,$FF               ; STMOTR: toggle
                jr      z,mot_go            ; MOTOR alone
                ld      a,(hl)
                call    onoff_decode
                jp      nc,trap_syntax      ; MOTOR 1, MOTOR A
                cp      ZTS_STOP
                jp      z,trap_syntax       ; MOTOR STOP is a Syntax error; SPRITE, KEY and STRIG take it
                inc     hl
mot_go:
                push    hl                  ; guard the cursor across the BIOS call
                call    STMOTR
                pop     hl
                ret                         ; continue the line (a bare `ret` would swallow
                                            ; the rest of it)

; A Disk BASIC handler frees its string argument's temporary through it (MSX2
; Technical Handbook ch.2). Body: zb_frestr (basic/files.asm).
                ds      $67D0 - $, $00
frestr_ent:     jp      zb_frestr           ; $67D0

; cas_get -- the next byte of the tape's file whose block is at HL: A, CF clear; CF set = the end, a Ctrl-Z, which
; stays the next byte. As MS-BASIC keeps it: +6 = the position in the 256-byte buffer behind the header, 0 = the next
; block has to be read first; CASPRV = a byte that was read and given back, 0 = none (so a zero byte given back is
; lost). A failing read (Ctrl-STOP) is Device I/O error. Clobbers BC, DE, HL.
; Evidence: evidence/tapecells_probe.out.
cas_get:
                ex      de,hl
                ld      hl,CASPRV
                ld      a,(hl)
                ld      (hl),0
                or      a
                jr      nz,cg_got
                ld      hl,6
                add     hl,de               ; HL = the position's address
                ld      a,(hl)
                push    hl
                inc     hl
                inc     hl
                inc     hl                  ; the buffer
                or      a
                call    z,cal_refill
                pop     hl
                jr      c,dpl_dio
                ld      e,(hl)
                inc     (hl)
                inc     hl
                inc     hl
                inc     hl
                ld      d,0
                add     hl,de
                ld      a,(hl)
cg_got:
                cp      $1A
                scf
                jr      z,cas_hold
                or      a                   ; CF clear
                ret
; cas_hold -- A = the byte to read again. Flags and A kept.
cas_hold:
                ld      (CASPRV),a
                ret

                include "basic/cal-refill-body.inc"  ; cal_refill

; dpl_dio -- a tape BIOS failure (TAPION / TAPIN / the header search returning CF: I/O
; error or Ctrl-STOP) raises 19, `Device I/O error`, as the VG-8020. Under ON ERROR a
; LOAD / CLOAD / RUN "CAS:" broken mid-search reads `19 in 20`. Motor off first. Content
; faults (unrecognised file id, CLOAD? of an ASCII file, a non-numbered line) and the
; disk arms have their own errors.
; Evidence: probes/basic/basic_probe_casbrk.py.
dpl_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                jp      raise_error
; dpl_oom -- a program too big for the memory: Out of memory, and no program is left. Also the tape
; reader's out-of-memory tail (through p1cb).
dpl_oom:
                call    new_prog
                ld      a,7
                jp      raise_error

; --- autoexec_run: cold-start AUTOEXEC.BAS auto-run ---
; Called once from interp.asm's boot_run, before `jp repl`. A disk ROM's hand-over at the cold H.RUNC has written
; BUF+10 as every disk ROM does: RUN"AUTOEXEC.BAS when the file is there, RUN with the quote zeroed when not
; (docs/concepts/disk-rom-host.md, step 1); without one, boot_main zeroed the quote. Main runs the line as a typed
; line, only when the quote is there, so a cartridge's BASIC program does not run twice.
; Evidence: evidence/AE_autoexec_ref.out.
autoexec_run:
                call    ctl_reset           ; a disk ROM may have moved STKTOP since
                ld      a,(LINEBUF + 13)
                cp      '"'
                ret     nz                  ; no AUTOEXEC.BAS
                ld      hl,LINEBUF + 10
                ld      de,LINEBUF
                ld      bc,17               ; RUN"AUTOEXEC.BAS and its 0
                ldir
                jp      dispatch_line


; --- bload_sub: tenant wrapper ---------------------------------------------
; The parse and the decision on the tenant's BL_STAT run in overflow/loadsave.asm,
; which calls back through p0cb. The wrapper stays here because the tenant is
; reached through an INLINE byte that a p0cb'd caller cannot hand over (IX is
; p0cb's target). bload_cont is the continuation ls_bload returns in DE: the
; load and the status decision run here, off the overflow ROM's CALSLT; load_handoff is
; where bload_cont goes on, for the same reason, and the pinned $6CF3 lands on
; its lh_back.
;   out: BL_STAT (0 loaded / 1 load error / n ERR n)
bload_sub:
                call    sc_inl1             ; tenant call
                db      low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_BLOAD)
                ret
