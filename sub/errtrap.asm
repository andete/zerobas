; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — errtrap.asm  (scan_stmt_end: RESUME NEXT's statement-advance)
; ===========================================================================
; RESUME NEXT advances from the erroring statement's own start (captured at
; trap time into ERRRESUME via SAVTXT, basic/interp.asm) to the next
; statement: the next ':'-separated one on the same line, or the following
; line if the erroring statement ran to end-of-line
; (docs/spec-basic-error-handling-s2b-packet.md §5.5).
;
; Sub-ROM tenant: the quote-aware scan (skip a $22 string literal so an
; embedded ':' is not a separator; REM/DATA/ELSE/"'" consume to EOL) did not
; fit the measured main-ROM page-1 budget. A pure-leaf tenant
; (docs/subrom-tenant-playbook.md §3A): it walks only the tokenised program
; text in program RAM (pages 2/3, visible from any sub-ROM page) and calls
; nothing in main page-0/page-1. It sits on the page-1 island (sub_p1_table)
; and needs no resident-ABI import.
;
; ABI (docs/subrom-tenant-playbook.md §4): the result goes through RAM
; (SSE_OUT, basic/sysvars.inc, aliased over the tape-CSAVE/CALL-FORMAT
; scratch window; RESUME NEXT, tape CSAVE/BSAVE and CALL FORMAT never run
; together), not through A, which CALSLT does not reliably preserve. The
; result is a plain pointer; $0000 is the failure sentinel (a real
; statement/line pointer is never $0000). This entry also does the
; ONEFLG/CURLINE prep that RESUME's other forms get from res_ctx
; (basic/interp.asm), so the main-side stub needs no `call res_ctx`; ONEFLG
; and CURLINE are plain RAM, visible sub-side (playbook §2).
;
; in:  ERRRESUME (RAM, set at basic/interp.asm raise_error): [0..1] = the
;      erroring line's CURLINE value, [2..3] = the erroring statement's start
;      pointer (a SAVTXT value in tokenised program-text RAM).
; out: SSE_OUT = the resume pointer, CURLINE = the erroring line's. The
;      pointer is the statement just past a COLON on the same line, or, if
;      the statement ran to end-of-line, that line's own $00: an empty
;      statement, after which the run loop steps to the next line by its own
;      link walk (end of program and direct mode included). The main stub
;      just does `ld hl,(SSE_OUT)`.
;      Clobbers A, HL (sub-side only; nothing survives back through
;      subrom_call/CALSLT except the RAM cell above).
;
; CLEAN-ROOM: original code; the quote-aware string-literal skip and the
; REM/DATA/ELSE consume-to-EOL statement shape are drawn from the published
; MSX-BASIC language reference's own statement grammar (allowed-source), not
; any disassembly. See sub/PROVENANCE.md.
; ===========================================================================

; --- scan_stmt_end: SUBROM_IDX_SCANSTMT entry -------------------------------
scan_stmt_end:
                xor     a
                ld      (ONEFLG),a          ; leaving the handler (RESUME NEXT commits)
                ld      hl,(ERRRESUME)
                ld      (CURLINE),hl        ; restore the erroring line (the run loop
                                            ; steps on from it after an end-of-line)
                ld      hl,(ERRRESUME_TXT)    ; the erroring statement's own start
sse_lp:
                ld      a,(hl)
                or      a
                jr      z,sse_eol
                cp      COLON
                jr      z,sse_colon
                cp      REM_TOKEN
                jr      z,sse_toeol
                cp      DATA_TOKEN
                jr      z,sse_toeol
                cp      ELSE_TOKEN
                jr      z,sse_toeol
                ; Step one token at a time, value bytes included: a numeric
                ; constant's value bytes must not be read as text (the $00 or
                ; $3A inside `1E62` or `58` would end the line or fake a
                ; separator; RESUME NEXT after `PRINT 1E62*9:PRINT "A"` prints
                ; E 6 | A | B on the VG-8020). le_tok_skip
                ; (sub/lineedit.asm) skips constant prefixes with their value
                ; bytes, $FF function tokens and string literals (to the closing
                ; quote or the EOL $00, which the loop then reads).
                ; Evidence: probes/basic/basic_probe_resnext.py.
                call    le_tok_skip
                jr      sse_lp
sse_toeol:                                  ; REM/DATA/ELSE -- consume verbatim to EOL
                ld      a,(hl)
                or      a
                jr      z,sse_eol
                inc     hl
                jr      sse_toeol
sse_colon:
                inc     hl                  ; HL -> the next statement (same line)
sse_eol:                                    ; (or HL on the line's own $00)
                ; At end of line, resume on the line's own $00 and let the run
                ; loop step to the next line: an empty statement returns from exec
                ; at once, the run loop follows CURLINE's link, and the end marker
                ; (also in direct mode) ends the run and says Ok, as the VG-8020
                ; does. Advancing past the
                ; terminator would run the bytes after the last line as statements.
                ; CURLINE is already the erroring line's.
                ; Evidence: scratchpad/resnextlast_measure.out.
                ld      (SSE_OUT),hl
                ret
