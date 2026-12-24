; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), boot_wa (seeds work-area
; cells at cold start: the cassette tables from bw_cas, LINL40, CLIKSW), set_clmlst (CLMLST
; from LINLEN) and scr_call (calls the SCRSTMT tenant for SCREEN / COLOR / WIDTH / KEY /
; DELETE / AUTO / RENUM). Clean-room: own design, no reference code read.

; ---------------------------------------------------------------------------------------
; --- set_errflg: A = an ERR code -> call H.ERRO, then ERR := the code -------
; The VG-8020 calls the published error hook H.ERRO ($FFB1) once on every error --
; trapped or not, from ERROR or BASIC itself -- before ERR is stored, with E = the code,
; and takes the code back from E (a hook doing `ld e,5` turns ERROR 7 into Illegal
; function call). Every site that records an error calls this instead of storing
; ERRFLG directly. The editor rejects that print a fixed message (line too large,
; line-buffer overflow, CONT at the prompt) keep that message even if a hook rewrites E.
; Out: A = the (possibly rewritten) code. Clobbers DE.
; Evidence: evidence/catalias_design.md, evidence/herro_probe.py, evidence/strspace_run5.out.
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
                ; Evidence: probes/tape/bios_probe_tapdiff.py, evidence/caswbrk_hold_tap.out.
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
                ; Evidence: evidence/tapleadn_phold1.out.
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
;     LINLEN - LINLEN MOD 14 - 14: WIDTH 40 / 37 / 32 -> 14, WIDTH 20 -> 0, WIDTH 13 -> 242.
;   INITXT does not recompute it (a POKEd 99 survives on both references): BASIC does.
; boot_wa: called from interp.asm's cold start, before the cartridge scan (a cartridge's
; INIT already sees these values there, as LINL40 37). Clobbers AF, BC, DE, HL.
; Evidence: evidence/clmlst_probe1.out.
boot_wa:
                ; The cassette tables as both references hold them from power-on: CS120 ($F3FC)
                ; 53 5C 26 2D 0F, CS240 25 2D 0E 16 1F, and the active LOW / HIGH / HEADER
                ; ($F406) a copy of CS120.
                ; Evidence: evidence/cstables.out.
                ld      hl,bw_cas
                ld      de,$F3FC
                ld      bc,15
                ldir
                ld      hl,ZB_HOST_SIG      ; marks zerobas BASIC as the host, for the disk ROM
                ld      (ZB_HOST),hl        ; (before the scan runs its INIT)
                ld      a,':'
                ld      (ENDPRG),a          ; and four zeros: a line with nothing on it
                ld      a,37
                ld      (LINL40),a
                ld      a,1
                ld      (CLIKSW),a
; set_clmlst: CLMLST := 14 less than the last multiple of 14 in LINLEN; -14 below 14 columns. Clobbers A, B, F.
; Evidence: evidence/scrstmt2_probe.out; the VG-8020 too.
    IF NOT DEFINED MSX2_BASIC
set_clmlst:
                ld      a,(LINLEN)
                ld      b,a
scl_zone:
                sub     14
                jr      nc,scl_zone
                cpl
                add     a,b
                sub     27
                ld      (CLMLST),a
    ENDIF                                   ; (the MSX2's sub-ROM sets it)
                ret
bw_cas:         db      $53, $5C, $26, $2D, $0F         ; CS120: LOW, HIGH, HEADER
                db      $25, $2D, $0E, $16, $1F         ; CS240
                db      $53, $5C, $26, $2D, $0F         ; active = CS120
; scr_call: program.asm's SCREEN / COLOR / WIDTH / KEY / DELETE / AUTO / RENUM call into the
; SCRSTMT tenant, then CLMLST after SCREEN and WIDTH only (a CLMLST a program POKEd stays
; through COLOR / KEY). In: C = the token. Out: DE / HL, the tenant's.
scr_call:
                push    bc
                ld      ix,SUBROM_ENTRY_BASE_P1+3*SUBROM_IDX_SCRSTMT
    IF DEFINED MSX2_BASIC
                pop     bc
                jp      subrom_call
    ELSE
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
    ENDIF

