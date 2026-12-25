; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — errtrap.asm  (scan_stmt_end: RESUME NEXT's statement-advance)
; ===========================================================================
; RESUME NEXT advances from the erroring statement's own start (captured at
; trap time into ERRTXT from SAVTXT, basic/interp.asm) to the next
; statement: the next ':'-separated one on the same line, or the following
; line if the erroring statement ran to end-of-line
; (docs/spec-basic-error-handling-s2b-packet.md §5.5).
;
; Overflow ROM tenant: the quote-aware scan (skip a $22 string literal so an
; embedded ':' is not a separator; REM/DATA/ELSE/"'" consume to EOL) did not
; fit the measured main-ROM page-1 budget. A pure-leaf tenant
; (docs/overflow-tenant-playbook.md §3A): it walks only the tokenised program
; text in program RAM (pages 2/3, visible from any overflow ROM page) and calls
; nothing in main page-0/page-1. It sits on the page-1 island (ovf_p1_table)
; and needs no resident-ABI import.
;
; ABI (docs/overflow-tenant-playbook.md §4): the result goes through RAM
; (SSE_OUT, basic/sysvars.inc, aliased over the tape-CSAVE/CALL-FORMAT
; scratch window; RESUME NEXT, tape CSAVE/BSAVE and CALL FORMAT never run
; together), not through A, which CALSLT does not reliably preserve. The
; result is a plain pointer; $0000 is the failure sentinel (a real
; statement/line pointer is never $0000). This entry also does the
; ONEFLG/CURLIN prep that RESUME's other forms get from res_ctx
; (basic/interp.asm), so the main-side stub needs no `call res_ctx`; ONEFLG
; and CURLIN are plain RAM, visible sub-side (playbook §2).
;
; in:  ERRLIN and ERRTXT, the published cells: the erroring line's number, and the separator before the
;      erroring statement (a `:`, or the end byte before the line).
; out: SSE_OUT = where to go on, the `:` behind the statement or the line's end byte; CURLIN = the line.
;      Clobbers A, HL (sub-side only; nothing survives back through
;      ovf_call/CALSLT except the RAM cell above).
;
; CLEAN-ROOM: original code; the quote-aware string-literal skip and the
; REM/DATA/ELSE consume-to-EOL statement shape are drawn from the published
; MSX-BASIC language reference's own statement grammar (allowed-source), not
; any disassembly. See overflow/PROVENANCE.md.
; ===========================================================================

; --- scan_stmt_end: OVF_IDX_SCANSTMT entry -------------------------------
scan_stmt_end:
                xor     a
                ld      (ONEFLG),a          ; leaving the handler (RESUME NEXT commits)
                ld      hl,(ERRLIN)
                ld      (CURLIN),hl
                ld      hl,(ERRTXT)         ; the separator before the statement: a `:`, or the end byte
                ld      a,(hl)              ; before the line, with the link and the number behind it
                inc     hl
                or      a
                jr      nz,sse_lp
                inc     hl
                inc     hl
                inc     hl
                inc     hl
sse_lp:
                ld      a,(hl)
                or      a
                jr      z,sse_eol
                cp      COLON
                jr      z,sse_eol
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
                ; (overflow/lineedit.asm) skips constant prefixes with their value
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
sse_eol:                                    ; HL on the `:` or on the line's own $00
                ; From the $00 the run loop goes to the next line itself (the program's end and a typed
                ; line included), as the VG-8020 does.
                ; Evidence: evidence/resnextlast_measure.out.
                ld      (SSE_OUT),hl
                ret
