; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — printusing.asm  (PRINT USING format-scanner tenant)
; ===========================================================================
; The PRINT USING format scanner (pu_to_field) as an overflow ROM page 0 tenant
; (docs/spec-evict-printusing.md), a pure leaf
; over the PU_* RAM sysvars + pchar: it scans the format string (through
; PU_FMTD) and emits its literal characters, up to the next #/!/&/\..\
; field, which it identifies. No eval, no pu_deref_body, no div10, so it is a valid page-0 tenant run under DI.
;
; The scanner's body is basic/pu-render.inc. Here `pchar` puts a character in the window DB_WIN, and main
; (basic/printusing.asm) prints that, so one scanner serves PRINT USING on the screen and PRINT # USING into a file.
;
; pu_sign_tenant (OVF_IDX_PUSIGN) and pu_emit_tenant are also here; they
; place the `+` / `-` sign of a numeric field and pad/emit a rendered number,
; independent of the scanners above.
;
; A format has up to 255 characters, so a literal run can be longer than the window: pu_pchar stops the scanner there.
;
; CLEAN-ROOM: original code (the scanners are copied verbatim from our own
; basic/printusing.asm via basic/pu-render.inc). No disassembly.
; ===========================================================================

BACKSLASH       equ     $5C                 ; '\' field char (pu-render.inc)
; The scanner is not re-runnable from the start (it advances PU_POS) but it
; resumes: it reads PU_POS afresh on entry. pu_pchar below
; stops a scanner when the window is full, with PU_POS on the character it did
; not store; the resident stub drains the window and calls again (DB_MORE).

; --- pchar here puts A in the window that main prints afterwards: a tenant cannot call main's. Every register is kept.
pchar:
                push    hl
                ld      hl,(DB_CUR)
                ld      (hl),a
                inc     hl
                ld      (DB_CUR),hl
                pop     hl
                ret
; db_begin -- the window is empty.
db_begin:
                push    hl
                ld      hl,DB_WIN
                ld      (DB_CUR),hl
                xor     a
                ld      (DB_MORE),a
                pop     hl
                ret

; --- pu_pchar: pchar, or stop the scanner when the window is full ----------
; Every emit site in basic/pu-render.inc sits at its scanner's own stack depth
; (no push between the scanner's entry and the call), so dropping our return
; address returns from the scanner itself, NC, with DB_MORE set. The character
; was not stored and PU_POS was not advanced past it. Preserves every register
; when it emits.
pu_pchar:
                push    af
                ld      a,(DB_CUR)
                cp      low(DB_WIN + DB_WINSZ - 1)
                jr      nc,ppc_full ; window full
                pop     af
                jp      pchar
ppc_full:
                pop     af
                pop     af                  ; drop the return into the scanner
                ld      a,1
                ld      (DB_MORE),a
                or      a           ; NC: not the no-field answer
                ret                 ; out of the scanner

; --- pu_fmtc / pu_fmte: HL = the format's current body + C / + E ------------
; Read through PU_FMTD's [len][ptr] each time: the GC may have moved a heap
; body since the last read. Out: HL = body + index, DE = index (D = 0); A kept,
; flags as `add hl,de`.
pu_fmtc:
                ld      e,c
pu_fmte:
                ld      d,0
                push    af
                ld      hl,(PU_FMTD)
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                pop     af
                add     hl,de
                ret

; --- pu_tofield_tenant: the OVF_IDX_PU_TOFIELD entry --------------------
; Empty the window, run pu_to_field (emits leading literals, sets
; PU_TYPE/PU_W/PU_POS), 0-terminate the buffer, and return the answer in A
; (CALSLT-safe; the resident stub turns it back into CF): 0 = a field was
; found, or the window filled first (DB_MORE says which); 1 = no field.
pu_tofield_tenant:
                call    db_begin
                call    pu_to_field         ; NC field / window full; CF: A = 1
                ld      hl,(DB_CUR)
                ld      (hl),0      ; 0-terminate (ld: CF survives)
                ret     c                   ; A = 1 no field
                xor     a                   ; field found (or DB_MORE) -> A=0
                ret

; --- pu_sign_tenant: PRINT USING's `+` / `-` sign placement ------------------
; docs/spec-basic-pufloat.md. Reached only when PU_FLAGS bit 3 says the field
; carried a sign specifier.
;
;   in   PU_NUM = "[-]digits",0 as pu_fmt_int left it
;        PU_FLAGS bit4 = TRAILING (else leading), bit5 = the char is `+`
;   out  PU_NUM rewritten; A = its new length. Clobbers AF, BC, DE, HL.
;
; Three transformations, as the measured contract requires:
;     `+##` ·  5   ->  ` +5`   a `+` is prepended
;     `+##` · -5   ->  ` -5`   the `-` pu_fmt_int already wrote is the sign
;     `##+` ·  5   ->  ` 5+`   a `+` is appended
;     `##+` · -5   ->  ` 5-`   the `-` moves to the end, and stays `-`
;     `##-` ·  5   ->  ` 5 `   a space is appended
;     `##-` · -5   ->  ` 5-`
;
; Pure RAM work with no main-ROM call, so the page-0 closure holds.
;
; PU_NUM is 8 bytes and the widest case fits: "-32768" is 6 + terminator, and the
; trailing form only MOVES that byte, while the leading form prepends to at most
; "32767" -> 6 + terminator.
pu_sign_tenant:
                ld      a,(PU_NUM)
                cp      '%'         ; an E-form overflow is final
                jr      z,pst_len
                ld      a,(PU_FLAGS)
                bit     4,a
                jr      nz,pst_trail
                ; --- LEADING: only a positive value changes ------------------
                ld      a,(PU_NUM)
                cp      '-'
                jr      z,pst_len           ; negative: the `-` already leads
                call    pst_end             ; HL -> terminator, B = length
                ld      d,h
                ld      e,l
                inc     de                  ; DE -> one past it
                ld      c,b
                inc     bc                  ; move length+1 bytes (with the 0)
                ld      b,0
                lddr                        ; shift right, backwards
                ld      a,'+'
                ld      (PU_NUM),a
                jr      pst_len
pst_trail:
                ld      a,(PU_NUM)
                cp      '-'
                jr      z,pst_tneg
                ; positive: append `+` (bit5) or a space
                call    pst_end             ; HL -> terminator
                ld      a,(PU_FLAGS)
                bit     5,a
                ld      a,' '
                jr      z,pst_tput
                ld      a,'+'
pst_tput:
                ld      (hl),a
                inc     hl
                ld      (hl),0
                jr      pst_len
pst_tneg:
                ; negative: drop the leading `-`, then append one. Always `-`,
                ; even under `##+` (measured).
                ld      hl,PU_NUM+1
                ld      de,PU_NUM
                call    pst_end_hl          ; BC = bytes remaining incl. terminator
                ldir
                call    pst_end
                ld      (hl),'-'
                inc     hl
                ld      (hl),0
pst_len:
                call    pst_end
                ld      a,b
                ret

; pst_end -- HL -> PU_NUM's 0 terminator, B = the length before it.
pst_end:
                ld      hl,PU_NUM
                ld      b,0
pse_lp:
                ld      a,(hl)
                or      a
                ret     z
                inc     hl
                inc     b
                jr      pse_lp
; pst_end_hl -- BC = bytes from HL through the terminator inclusive.
pst_end_hl:
                push    hl
                ld      bc,1
psh_lp:
                ld      a,(hl)
                or      a
                jr      z,psh_done
                inc     hl
                inc     bc
                jr      psh_lp
psh_done:
                pop     hl
                ret

; --- pu_emit_tenant: PRINT USING's numeric pad + emit ------------------------
; docs/spec-basic-pufloat.md. Builds the finished field in DB_WIN; the
; resident stub drains it through the real print_string.
;
; It buffers rather than prints because a tenant cannot call the real `pchar`:
; `pchar` reaches CHPUT in the BIOS (PAGE 0) and lives in main PAGE 1, and
; whichever island a tenant runs on, one of those two is switched out. So
; the `pchar` above fills the window instead.
;
;   in   PU_NUM holds the rendered digits; PU_W the field width; PU_FLAGS bit2
;        the asterisk fill; PU_TYPE bit2 the floating `$`
;   out  DB_WIN = pad + digits (or `%` + digits on overflow), 0-terminated
pu_emit_tenant:
                call    db_begin
                ld      hl,PU_NUM   ; length measured here, not passed
                ld      a,(hl)
                cp      '%'         ; an E-form overflow prints as
                jr      z,pet_cp    ; it is: no pad, no fill, no `$`
                ld      b,0
pet_len:
                ld      a,(hl)
                or      a
                jr      z,pet_have
                inc     hl
                inc     b
                jr      pet_len
pet_have:
                ; The floating `$` is content, not pad: counting it into the length
                ; makes `$$###`;12345 read `%$12345` as on the VG-8020 (six
                ; characters in a five-column field), so the ordinary overflow
                ; branch serves it.
                ld      a,(PU_TYPE)
                and     $04
                jr      z,pet_nodol
                inc     b
pet_nodol:
                ld      a,(PU_W)
                sub     b                   ; pad = width - length
                jr      c,pet_over          ; longer than the field -> `%`
                jr      z,pet_body
                ld      b,a
                ld      a,(PU_FLAGS)
                bit     2,a         ; `**` pads with asterisks
                ld      a,' '
                jr      z,pet_pad
                ld      a,'*'
pet_pad:
                push    af
                call    pchar
                pop     af
                djnz    pet_pad
                jr      pet_body
pet_over:
                ld      a,'%'       ; field overflow marker
                call    pchar
pet_body:
                ld      hl,PU_NUM
                ld      a,(PU_TYPE)
                and     $04
                jr      z,pet_cp
                ; The `$` goes immediately before the digits and after any sign:
                ; `$$###` with -42 is ` -$42` on the VG-8020, not ` $-42`. So a
                ; leading sign character is emitted first. `pet_over` falls
                ; through to here, so the overflow form keeps its `$` too.
                ld      a,(hl)
                cp      '-'
                jr      z,pet_dol_sign
                cp      '+'
                jr      nz,pet_dol
pet_dol_sign:
                push    hl
                call    pchar
                pop     hl
                inc     hl
pet_dol:
                ld      a,'$'
                push    hl
                call    pchar
                pop     hl
pet_cp:
                ld      a,(hl)
                or      a
                jr      z,pet_done
                push    hl
                call    pchar
                pop     hl
                inc     hl
                jr      pet_cp
pet_done:
                ld      hl,(DB_CUR)
                ld      (hl),0      ; 0-terminate for the drain
                ret

; The scanner's body (pu_to_field/ptf_*).
                include "basic/pu-render.inc"
