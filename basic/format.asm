; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; format.asm -- the CALL statement's main-ROM side: CALL FORMAT, and the offer of
; any other CALL / _ name to disk.rom.
;
;   CALL FORMAT          (or the abbreviation _FORMAT)
;
; ex_call / ex_call_us / exc_name parse the name (fmt_match_format). FORMAT must end
; the statement (a colon may follow); anything else is passed to H_SYST for a disk ROM
; to claim, and is a Syntax error when none does. do_format is only the gate and the
; crossing: with no disk ROM it reports an error, otherwise it calls the disk ROM's
; format hook (H_FORM, disk/kernel-basent.asm hk_format), which runs the drive / geometry
; dialogue and the format itself and leaves its answer in FMT_RESULT. The boot sector,
; FATs and root directory are written there, not in this file.
;
; Clean-room: original code. The CALL token ($CA) is oracle-locked to the VG-8020
; crunch. No disassembly. See basic/PROVENANCE.md §CALL FORMAT.
;
; Design (docs/spec-evict-call-format.md): this file keeps the CALL dispatch and the
; DISKSLOT_OK gate resident; the dialogue and the format run in disk.rom behind H_FORM.

; --- ex_call / _<name> -- extended-statement dispatch -----------------------
; HL -> the CALL token (ex_call) or the '_' char (ex_call_us). CALL FORMAT is
; handled here; every other name is offered to H_SYST (disk.rom's hk_system takes
; SYSTEM and raises for anything else); unclaimed (no disk ROM), that cell's RET
; keeps the Syntax error.
ex_call:
                inc     hl                  ; past the CALL token
                jr      exc_name
ex_call_us:
                inc     hl                  ; past '_'
exc_name:
                call    skip_spaces
                ld      (STRSCR+1),hl       ; the name, for hk_system: CALSLT keeps no registers
                call    fmt_match_format    ; CF set if (HL) == "FORMAT"
                call    nc,H_SYST           ; not FORMAT: disk.rom's CALL SYSTEM, if present
                jp      nc,stmt_error       ; unsupported CALL extension
                ; The name must end the statement and CALL FORMAT takes no
                ; argument (docs/spec-basic-fmttail.md). Measured on the National
                ; CF-3300: `CALL FORMATX`, `CALL FORMATFOO`, `CALL FORMAT X` and
                ; `_FORMAT("A:")` are all Syntax error, raised before the format
                ; prompt appears. Scanning to ':'/EOL instead would let a typo
                ; format the disk (the reference refuses), and would stop at a colon inside quotes.
                ; A colon must still pass: `CALL FORMAT:PRINT 1` is accepted on
                ; both references, so this tests end-of-statement, not end-of-line
                ; (hence not a bare `or a`).
                call    skipsp_test ; returns A = (HL) -- no reload
                jr      z,exc_go
                cp      COLON
                jp      nz,stmt_error
exc_go:
                push    hl                  ; save the statement-end cursor (CALSLT clobbers)
                call    do_format
                jr      gp_fin              ; pop the cursor; CF -> load_error (format
                                            ; I/O error or no disk, see do_format);
                                            ; else exec_stmt (spec §4). Tail shared with field.asm.

; fmt_match_format -- CF set iff the 6 chars at (HL) are "FORMAT" (case-insensitive);
; HL is advanced past them on a match. Clobbers A, B, DE, HL.
fmt_match_format:
                ld      de,fmt_name
                ld      b,6
fmf_lp:
                ld      a,(de)
                ld      c,a
                ld      a,(hl)
                call    upcase
                cp      c
                jr      nz,fmf_no
                inc     hl
                inc     de
                djnz    fmf_lp
                scf                         ; matched
                ret
fmf_no:
                or      a                   ; CF clear -> no match
                ret
; fmt_name (the "FORMAT" text) lives in basic/islands.asm.


; --- do_format -- gate on a disk ROM, then format through H_FORM ----
;   out: Cy = 0 ok; Cy = 1 = no disk / write error.
; Only the DISKSLOT_OK gate and the H_FORM crossing are resident. The drive /
; CHOICE dialogue and DSKFMT run in disk.rom's hk_format, which leaves its answer
; in FMT_RESULT (0 ok / 1 failed).
do_format:
                ld      a,(DISKSLOT_OK)
                or      a
                jr      nz,fmt_menu
                scf                         ; no disk -> error
                ret
fmt_menu:
                ; The dialogue and the format run in disk.rom (disk/kernel-basent.asm
                ; hk_format), behind H_FORM $FFAC: H.FORM in the MSX2 TH hook table,
                ; the cell the published BIOS FORMAT entry ($0147) goes through, and
                ; one of the 35 cells the CF-3300's disk ROM claims
                ; (docs/archive/spec-basic-nodisk.md §5.2). A diskless machine never reaches
                ; the cell (DISKSLOT_OK is 0 there).
                ; chan_gate_bare, not chan_gate: FORMAT stages no channel sector
                ; and the format rewrites the whole medium anyway. No live
                ; pointer to guard: exc_go saved HL before `call do_format`.
                ld      hl,H_FORM
                call    chan_gate_bare      ; claimed -> back here. The result
                                            ; crosses in RAM: CF is the gate's
                                            ; own claimed/unclaimed answer.
                ld      a,(FMT_RESULT)      ; 0 ok / 1 write error or no disk
                                            ; ROM (hk_format folds both into one, spec §4)
                or      a
                ret     z                   ; ok -> Cy=0
                scf                         ; error -> Cy=1 (exc_go: load_error)
                ret
