; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; catalias.asm -- a set of main page 1 routines included from basic/main.asm in front
; of the $6CF3 pin. Two groups:
;   * The string-concatenation alias slot (sct_op, se2_fin, sas_var / sas_have,
;     sct_resolve, sct_zero): `V$=V$+<computed>` reaches the VG-8020's string-space
;     capacity.
;   * Small routines reached by `call` only: set_errflg (calls the error hook H.ERRO, then
;     stores ERR), brk_release (waits for Ctrl-STOP to be released), boot_wa (seeds
;     work-area cells at cold start: the cassette tables from bw_cas, LINL40, CLIKSW),
;     set_clmlst (CLMLST from LINLEN), scr_call (calls the SCRSTMT tenant for SCREEN /
;     COLOR / WIDTH / KEY / DELETE / AUTO / RENUM), and fperr_to_err (the FPERR -> ERR
;     byte map).
;
; The reference's peak for `V$=V$+X` is old V$ + the new result (2N+2, measured on the
; VG-8020). Snapshotting a variable left operand before evaluating the right one would
; cost about 3N+5, so the variable is instead referenced through an indirect, bodiless
; slot, never a second root on V$'s body (the GC moves each body once and needs distinct
; root pointers: a second root is double-move corruption).
;
; The slot is a 3-byte temp [len][word]: the word is the scalar's DESCRIPTOR ADDRESS
; (>= $8000, in [VARTAB, ARYTAB)), or an array element's OFFSET from ARYTAB (< $8000,
; bit 15 clear -- op 21's convention). Neither is a heap pointer, so the GC never roots
; it (sg_inrange: OLD_FRETOP <= ptr < CEIL); the real root is the variable itself, which
; the GC fixes up as usual. The slot is resolved at op time (sct_resolve), after operand
; 2, whose evaluation may move V$'s body (a GC) or the arrays (a new scalar inserts at
; ARYTAB; a scalar's own descriptor never moves). The op is then op 22 (sh_append's
; realloc arm, never the extend-in-place one: that would alias V$), reading the variable
; through blk+4 and writing the new body into the slot through blk+6 (sub/strheap.asm
; she_out), which thereby becomes an owned temp: the expression's value.
;
; Under CLEARPOOL only (op 22 is a CLEARPOOL row; without it op 2 would extend V$'s own
; body in place). Clean-room: own design, no reference code read.

; ---------------------------------------------------------------------------------------
; --- set_errflg: A = an ERR code -> call H.ERRO, then ERR := the code -------
; The VG-8020 calls the published error hook H.ERRO ($FFB1) once on every error --
; trapped or not, from ERROR or BASIC itself -- before ERR is stored, with E = the code,
; and takes the code back from E (a hook doing `ld e,5` turns ERROR 7 into Illegal
; function call). Every site that records an error calls this instead of storing
; ERRFLG directly. The editor rejects that print a fixed message (line too large,
; line-buffer overflow, CONT at the prompt) keep that message even if a hook rewrites E.
; Out: A = the (possibly rewritten) code. Clobbers DE.
; Evidence: scratchpad/catalias_design.md, scratchpad/herro_probe.py, scratchpad/strspace_run5.out.
set_errflg:
                ld      e,a
                call    H_ERRO              ; RET unless something hooked it
                ld      a,e
                ; A Device I/O error (19) waits for Ctrl-STOP to be released: the tape BIOS
                ; returns at the press with the key down, and the run loop polls the key's
                ; level, so an ON ERROR handler entered with it down would break at its first
                ; statement, where the VG-8020 runs it. Done here, not in raise_error: deferred
                ; raises (a sub-ROM tenant's 19 at the statement boundary) record through this
                ; routine without passing raise_error's entry. F is preserved.
                ; Evidence: probes/tape/bios_probe_tapdiff.py, scratchpad/caswbrk_hold_tap.out.
                push    af
                cp      19
                call    z,brk_release
                pop     af
                ld      (ERRFLG),a
                ret
; brk_release -- return once Ctrl-STOP is up, the whole hold consumed: BREAKX marks the
; press seen, and a key auto-repeat that latched INTFLG while the key was held is
; dropped (the VG-8020 runs a handler entered under a long hold to its end). Changes AF.
brk_release:
                call    BREAKX
                jr      c,brk_release
                ; BREAKX goes false as soon as CTRL is up, so also wait until STOP itself is up:
                ; a STOP still held would latch a repeat after the INTFLG drop below.
                ; Evidence: scratchpad/tapleadn_phold1.out.
                ld      a,7
                call    SNSMAT              ; row 7: bit 4 = STOP, 0 = down
                and     $10
                jr      z,brk_release
                xor     a
                ld      (INTFLG),a
                ret
; ---------------------------------------------------------------------------------------
; Two published work-area cells BASIC keeps on the VG-8020 and the CF-3300 (measured as a
; black box):
;   CLIKSW ($F3DB) = 1 at power-on -- the key click switch (`SCREEN ,,n` moves it after);
;   CLMLST ($F3B2) = 14 at power-on, and recomputed by SCREEN / WIDTH from LINLEN:
;     WIDTH 40 / 37 / 32 -> 14, WIDTH 20 -> 0 (LINLEN - LINLEN MOD 14 - 14, floored at 0).
;   INITXT does not recompute it (a POKEd 99 survives on both references): BASIC does.
; For MSX1 widths (1..40) that is 14 from 28 up, else 0.
; boot_wa: called from interp.asm's cold start, before the cartridge scan (a cartridge's
; INIT already sees these values there, as LINL40 37). Clobbers AF, BC, DE, HL.
; Evidence: scratchpad/clmlst_probe1.out.
boot_wa:
                ; The cassette tables as both references hold them from power-on: CS120 ($F3FC)
                ; 53 5C 26 2D 0F, CS240 25 2D 0E 16 1F, and the active LOW / HIGH / HEADER
                ; ($F406) a copy of CS120.
                ; Evidence: scratchpad/cstables.out.
                ld      hl,bw_cas
                ld      de,$F3FC
                ld      bc,15
                ldir
                ld      hl,ZB_HOST_SIG      ; marks zerobas BASIC as the host, for the disk ROM
                ld      (ZB_HOST),hl        ; (before the scan runs its INIT)
                ld      a,37
                ld      (LINL40),a
                ld      a,1
                ld      (CLIKSW),a
; set_clmlst: CLMLST := 14 if LINLEN >= 28, else 0. Clobbers A, F.
set_clmlst:
                ld      a,(LINLEN)
                cp      28
                sbc     a,a                 ; $FF below 28, 0 from 28
                cpl
                and     14
                ld      (CLMLST),a
                ret
bw_cas:         db      $53, $5C, $26, $2D, $0F         ; CS120: LOW, HIGH, HEADER
                db      $25, $2D, $0E, $16, $1F         ; CS240
                db      $53, $5C, $26, $2D, $0F         ; active = CS120
; scr_call: program.asm's SCREEN / COLOR / WIDTH / KEY / DELETE / AUTO / RENUM call into the
; SCRSTMT tenant, then CLMLST after SCREEN and WIDTH only (a CLMLST a program POKEd stays
; through COLOR / KEY). In: C = the token. Out: as subrom_call (Cy = absent, DE / HL).
scr_call:
                push    bc
                ld      ix,SUBROM_ENTRY_BASE_P1+3*SUBROM_IDX_SCRSTMT
                call    subrom_call         ; HL / C in; DE / HL out
                pop     bc
                push    af
                ld      a,c
                cp      SCREEN_TOKEN
                jr      z,scc_clm
                cp      WIDTH_TOKEN
                jr      nz,scc_out
scc_clm:
                call    set_clmlst
scc_out:
                pop     af
                ret

; ---------------------------------------------------------------------------------------
; fperr_to_err -- the dense FPERR -> ERR byte map, read only by fp_runtime_error's
; absolute `ld hl,fperr_to_err` (basic/interp.asm).
fperr_to_err:
                db      6                   ; FPERR 1: overflow
                db      11                  ; FPERR 2: division by zero
                db      5                   ; FPERR 3: illegal function call (SQR(x<0), LOG, the
                                            ; deferred ASC domain check)
                db      2                   ; FPERR 4: syntax error (empty parenthesised or
                                            ; argument expression)
                db      9                   ; FPERR 5: subscript out of range (index out of
                                            ; range, or wrong dimension count)
                db      7                   ; FPERR 6: out of memory (DIM / auto-dim)
                db      10                  ; FPERR 7: redimensioned array
                db      5                   ; FPERR 8: illegal function call (negative
                                            ; subscript); arrays keep their own capitalised
                                            ; "Illegal function call" string, which ERR 5's
                                            ; table entry points at
                db      16                  ; FPERR 9: string formula too complex
                                            ; (temp-descriptor stack overflow,
                                            ; docs/spec-basic-arrays-slice4a-string-heap.md §6/§11)
                db      13                  ; FPERR 10: type mismatch (a string function given
                                            ; a non-string argument); the same ERR-13 entry
                                            ; type_mismatch_error uses
    IF CLEARPOOL
                db      14                  ; FPERR 11 (= FPERR_STROOM): out of string space --
                                            ; the pool `CLEAR n` sized ran out. Not FPERR 6 /
                                            ; ERR 7: an array that will not fit is out of memory
    ENDIF
                db      24                  ; FPERR_MISSOP: missing operand (a factor was
                                            ; required and the statement ended). This `db` must
                                            ; follow the CLEARPOOL block, not sit inside it: the
                                            ; table is dense and FPERR_MISSOP's value moves with
                                            ; the switch (12 with CLEARPOOL, 11 without)
                db      15                  ; FPERR_STRLONG (= FPERR_MISSOP+1): string too long
                                            ; (a `+` fold exceeding STRMAX). Must stay last, for
                                            ; the same reason

; --- sct_op: str_concat_tail's APPEND call. In: A = [op] (2, 22, or 23: the chain's
; first `+` after a variable left operand), DE = R. BC := R -- the result's slot, blk+6
; (sub/strheap.asm she_out) -- then op 23 resolves the variable (sct_resolve), and
; sh_go_g runs with HL = the operand. Out: as sh_go_g (A = ERR, Z iff 0).
sct_op:
                ld      b,d
                ld      c,e
    IF CLEARPOOL
                cp      23
                call    z,sct_resolve
    ENDIF
                ld      hl,(STRPTR)
                jp      sh_go_g

; --- se2_fin: sct_err2's tail. DE = R, C = [op]. An unresolved variable slot (op 23:
; no op ran) becomes "" -- never [len][a variable's address] as a value a consumer
; could slice; then STRPTR := R, CF set (success-shaped, no re-drive).
se2_fin:
    IF CLEARPOOL
                ld      a,c
                cp      23
                call    z,sct_zero
    ENDIF
                ld      (STRPTR),de
                scf
                ret

    IF CLEARPOOL
; --- sas_var: str_alias_or_snap's variable arm, reached by `jp` (no frame of its own).
; STRPTR -> operand 1's descriptor, not program text. A scalar ([VARTAB, ARYTAB)) or an
; array element ([ARYTAB, STREND)) -> push the slot, STRPTR / HL := it, and set
; str_concat_tail's [op] cell to 23: sct_go pushed [op][cursor] and called
; str_alias_or_snap, so with this routine's own push the cell is at SP+6. Anything else
; (a temp, a work cell) -> the snapshot, as before. Clobbers A, BC, DE.
sas_var:
                ld      de,(STRPTR)
                ld      hl,(STREND)
                scf
                sbc     hl,de               ; CF iff STRPTR >= STREND
                jp      c,str_snapshot_arg  ; above the arrays: a temp or a work cell
                ex      de,hl               ; HL = STRPTR
                ld      de,(VARTAB)
                or      a
                sbc     hl,de               ; CF iff STRPTR < VARTAB
                jp      c,str_snapshot_arg  ; below the variables
                add     hl,de               ; HL = STRPTR
                ld      de,(ARYTAB)
                or      a
                sbc     hl,de               ; HL = STRPTR - ARYTAB, CF iff a scalar
                jr      nc,sas_have         ; an element: the word is its offset (< $8000)
                add     hl,de               ; a scalar: the word is its descriptor's address
sas_have:
                ex      de,hl               ; DE = the word
                ld      hl,(TEMPPT)
                push    de                  ; [word]
                ld      de,TEMPBASE-3
                ex      de,hl               ; HL = TEMPBASE-3, DE = the slot
                or      a
                sbc     hl,de               ; CF iff the slot would pass TEMPBASE
                pop     bc                  ; BC = the word
                jp      c,str_snapshot_arg  ; full: the snapshot raises it
                ld      hl,(STRPTR)
                ld      a,(hl)              ; the variable's length (the slot's [len])
                ex      de,hl               ; HL = the slot
                ld      (hl),a
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (TEMPPT),hl
                dec     hl
                dec     hl
                dec     hl                  ; HL = the slot
                ld      (STRPTR),hl
                push    hl
                ld      hl,6
                add     hl,sp               ; [slot][ret][cursor][op]
                ld      (hl),23             ; str_concat_tail resolves it at op time
                pop     hl
                ret

; --- sct_resolve: the first `+` of a chain whose left operand is a variable ([op] 23).
; In: DE = the slot. Out: DE = the variable's descriptor NOW, A = SH_OP_APPEND2, the
; slot zeroed ("" until the op writes the result into it -- so an op that fails, or an
; error arm, leaves an ordinary empty temp, never a [len][var address] a consumer could
; read as a body). BC kept (the result slot, blk+6).
sct_resolve:
                ex      de,hl               ; HL = the slot
                xor     a
                ld      (hl),a
                inc     hl
                ld      e,(hl)
                ld      (hl),a
                inc     hl
                ld      d,(hl)
                ld      (hl),a
                bit     7,d
                jr      nz,scr_have         ; >= $8000: a scalar's descriptor address
                ld      hl,(ARYTAB)
                add     hl,de
                ex      de,hl               ; an element: ARYTAB + its offset
scr_have:
                ld      a,SH_OP_APPEND2
                ret

; --- sct_zero: an UNRESOLVED slot met an error arm (a malformed operand 2, before any
; op ran): make it the empty string. In: DE = the slot. Clobbers A, HL.
sct_zero:
                ld      h,d
                ld      l,e
                xor     a
                ld      (hl),a
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (hl),a
                ret
    ENDIF
