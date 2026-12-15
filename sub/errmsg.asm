; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — errmsg.asm  (sub-hosted error-message tenant)
; ===========================================================================
; The message bodies for the MSX ERR codes that main does not keep itself
; (em_table, EM_ROWS rows): the ordinary error texts, plus codes zerobas never
; raises but must still print (reachable through `ERROR n`).
; docs/spec-basic-msgsub.md ("spec" below).
;
; Page 1: the only outward edge is CHPUT, which is page-0 BIOS. A page-1 tenant
; keeps page 0 mapped and can call it; a page-0 tenant would have the BIOS
; switched out from under it. Main's own printers (print_string, print_msg) are
; main page 1, which a page-1 CALSLT switches out, so the emitter is duplicated
; here (tools/check_tenant_closure.py --page1 enforces that).
;
; No marshalling. The one input is ERRFLG ($F414), already written by
; raise_error before any message resolves; it is page-3 RAM, visible from either
; island. `A` is not preserved across CALSLT and subrom_call's CF means
; "sub-ROM absent", so nothing rides in a register. The tenant has no way to say
; "not my code", so it prints something for every input: an unlisted code gets
; em_unprintable.
;
; Plain strings, not phrase-encoded (spec §3.3). A second phrase table here could
; silently drift from main's and corrupt message text; plain text costs a few
; bytes of emitter and cannot drift.
;
; The text is measured, not transcribed: every string is the verbatim reading in
; docs/msgexact-msx1-characterization.md §1/§2 ("characterization"), taken off the two reference
; machines with `ERROR n`, not copied from a published MSX-BASIC reference (which
; is wrong here: it gives ERR 17 as `Can't continue`; the machines print
; `Can't CONTINUE`).
;
; CLEAN-ROOM: original code. The strings are black-box readings of a running
; machine's screen, the same instrument every characterization in this tree
; uses; no reference ROM is disassembled or byte-copied. CHPUT is a published
; BIOS entry. See sub/PROVENANCE.md.
; ===========================================================================

; --- errmsg_tenant: the SUBROM_IDX_ERRMSG entry ----------------------------
; in:  ERRFLG = the MSX ERR code (1..255). No register arguments.
; out: the message body emitted through CHPUT. No CRLF and no " in <line>":
;      main keeps both (print_in_lineno appends the suffix).
; Clobbers everything.
errmsg_tenant:
                ld      a,(ERRFLG)
                ; 60..71 are the disk ROM's (measured): they miss the table and reach H_ERRP below.
                ; Evidence: evidence/AE_errtexts_vg.out.
em_scan0:
                ld      hl,em_table
                ld      b,EM_ROWS
em_scan:
                cp      (hl)                ; row code -- sets Z on a hit
                inc     hl                  ; INC rr and LD r,(HL) leave Z alone, so the
                ld      e,(hl)              ;    `jr z` below still reads the CP; advancing
                inc     hl                  ;    first lets one walk both find and step.
                ld      d,(hl)
                inc     hl
                jr      z,em_print
                djnz    em_scan
                ; Not one of ours: offer it to H_ERRP first. The disk ROM claims that hook and
                ; prints the codes it hosts (60..71); a diskless machine leaves the cell a bare
                ; `ret` and the code prints as `Unprintable error`, as the diskless VG-8020
                ; does for `ERROR 70`.
                ; A is still ERRFLG (the walk never writes it); it goes to E, which hk_errp reads.
em_offer:
                ; MS-BASIC convention: code in E, text in HL; a disk ROM that printed the text
                ; itself hands back HL -> a 0 byte. A bare `ret` leaves HL at our default. This
                ; tenant cannot decline, so the default is the out-of-table text.
                ld      e,a
                ld      hl,em_unprintable
                call    H_ERRP
                ex      de,hl               ; DE = the text (em_print swaps back)
em_print:
                ex      de,hl
em_lp:
                ld      a,(hl)
                inc     hl
                or      a
                ret     z
                push    hl                  ; guard the walk across the BIOS call
                call    CHPUT
                pop     hl
                jr      em_lp

; --- em_table: ERR code -> message. Walked linearly, EM_ROWS rows of 3 B -----
; Row order carries no meaning (the scan is linear).
; EM_ROWS and this table are one fact in two places: tests/test_msgsub.py
; re-derives the count from the ROM and fails if the two disagree.
em_table:
                db      1
                dw      em_nofor
                db      3
                dw      em_noret
                db      4
                dw      em_data
                db      6
                dw      em_overflow
                db      8
                dw      em_line
                db      9                   ; 9, 10, 14, 16 moved here from main's low region
                dw      em_subscript
                db      10
                dw      em_redim
                db      11
                dw      em_fp_divzero
                db      12
                dw      em_ill_direct
                db      13
                dw      em_type_mismatch
                db      14
                dw      em_out_of_str
                db      15
                dw      em_str_too_long
                db      16
                dw      em_too_complex
                db      17
                dw      em_cont
                db      18
                dw      em_undef_fn
                db      19
                dw      em_device_io
                db      20
                dw      em_verify
                db      22
                dw      em_resume_noerr
                db      24
                dw      em_missing_operand
                db      25
                dw      em_linebuf_overflow
                db      50
                dw      em_field_ovf
                db      51
                dw      em_internal
                db      52
                dw      em_bad_filenum
                db      53
                dw      em_file_notfound
                db      54
                dw      em_file_open
                db      55
                dw      em_input_pastend
                db      56
                dw      em_bad_filename
                db      57
                dw      em_direct_stmt
                db      58
                dw      em_seq_only
                db      59
                dw      em_file_notopen
                ; (60..65 -- Bad FAT .. File already exists -- are the disk ROM's hk_errp's.)
EM_ROWS         equ     30

; The dense-range four (main's err_msgtab entries 12/15/18/19 point at
; err_subhosted for these). Both references agree on all four.
em_ill_direct:      db  "Illegal direct",0              ; ERR 12
em_str_too_long:    db  "String too long",0             ; ERR 15
em_undef_fn:        db  "Undefined user function",0     ; ERR 18
em_device_io:       db  "Device I/O error",0            ; ERR 19

; The sparse range. 50..59 are main-BASIC messages on a real MSX1: the diskless
; VG-8020 answers them too, measured (characterization §2), so 50/51/53/54/56/57 are
; two-reference values.
em_field_ovf:       db  "FIELD overflow",0              ; ERR 50
em_internal:        db  "Internal error",0              ; ERR 51
em_file_notfound:   db  "File not found",0              ; ERR 53
em_file_open:       db  "File already open",0           ; ERR 54
em_bad_filename:    db  "Bad file name",0               ; ERR 56
em_direct_stmt:     db  "Direct statement in file",0    ; ERR 57

; 60..64 are the disk ROM's own, so the CF-3300 is the sole oracle (the VG-8020
; prints `Unprintable error` for all five, measured). zerobas is a disk machine, so it
; answers as the disk reference does (spec §9 Q3): the one deliberate difference
; from a reference. 61 `Bad file mode` is stored below with the sparse five.

; --- the messages migrated here from main page 1 ----------------------------
; docs/spec-basic-msgmigrate.md §2.1. These are ordinary, raised error texts.
; The key is ERRFLG, not err_msgtab: every print site stores ERRFLG before
; resolving its message, so each err_msgtab entry (or site `ld hl`) points at
; err_subhosted.
;
; Text is stored plain here (no phrase escapes sub-side, spec §3.3), so
; `RETURN`+MSGESC_WITHOUT+` GOSUB` is the literal below.
em_nofor:           db  "NEXT without FOR",0            ; ERR 1
em_noret:           db  "RETURN without GOSUB",0        ; ERR 3
em_data:            db  "Out of DATA",0                 ; ERR 4
em_overflow:        db  "Overflow",0                    ; ERR 6 -- capital O; em_linebuf_overflow's
                                                        ; tail is lowercase, so they cannot share storage
em_line:            db  "Undefined line number",0       ; ERR 8
em_subscript:       db  "Subscript out of range",0      ; ERR 9 
em_redim:           db  "Redimensioned array",0         ; ERR 10
em_out_of_str:      db  "Out of string space",0         ; ERR 14
em_too_complex:     db  "String formula too complex",0  ; ERR 16
em_fp_divzero:      db  "Division by zero",0            ; ERR 11
em_type_mismatch:   db  "Type mismatch",0               ; ERR 13
em_cont:            db  "Can't CONTINUE",0              ; ERR 17 -- capital CONTINUE
                                                        ; as measured (published table differs)
em_verify:          db  "Verify error",0                ; ERR 20 (a CLOAD? mismatch)
em_resume_noerr:    db  "RESUME without error",0        ; ERR 22
em_missing_operand: db  "Missing operand",0             ; ERR 24
em_linebuf_overflow: db "Line buffer overflow",0        ; ERR 25 -- see em_overflow
; The five sparse codes; 52/55/58/59/61 still trap into an armed ON ERROR handler.
em_bad_filenum:     db  "Bad file number",0             ; ERR 52
em_input_pastend:   db  "Input past end",0              ; ERR 55
em_seq_only:        db  "Sequential I/O only",0         ; ERR 58
em_file_notopen:    db  "File not OPEN",0               ; ERR 59

; The fallback for every code main routes here that is not in the table:
; 5, 7, 20, 21, 23, 26..49 and 65..255. Main has its own copy (err_unprintable, which ERR 23's dense
; entry points at directly), so the whole out-of-dense range needs one main-side
; mechanism (rerr_unprintable just loads a different pointer). ERR 26 is the
; standing gate control that rides it.
; Codes below 25 that have dense err_msgtab entries pointing at main-resident
; strings never reach here; if one is repointed here without a row above, it gets
; this string (basic_probe_msgexact.py --gate catches that).
em_unprintable:     db  "Unprintable error",0
