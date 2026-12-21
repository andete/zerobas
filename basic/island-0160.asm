; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-0160.asm -- island 2: BASIC code in C-BIOS's padding before its jump table ($0160..$01FF).
; CLEAN-ROOM: original code, placed in C-BIOS's padding (see basic/islands.asm).

    IF $ > $0160
                db      CBIOS_CODE_RUNS_PAST_THE_ISLAND_START_0160
    ENDIF
                ds      $0160 - $          ; the island's start: the addresses the layout was measured on


; chrgtr -- RST 10h, the published MSX BIOS CHRGTR (MSX2 Technical Handbook,
; BIOS table). Calls H.CHRG, then INC HL and skips spaces; A = the character at
; HL; Z set at end of statement (00 or ':'); CF set on a digit '0'..'9'; else
; NZ/NC.
; C-BIOS's own routine behind $0010 is not this contract: it reads (HL) and then
; increments, returning HL past the character. This one is zerobas's `inc_skip`
; plus the flags, so internal `call inc_skip` sites are 1-byte `rst $10` and USR
; machine code gets a real CHRGTR.
; synchr -- RST 08h, the published MSX BIOS SYNCHR: (HL) must equal the byte
; after the RST, else Syntax error; on a match the return address steps past that
; byte and it continues as CHRGTR (spaces skipped after the compare, not before).
; Measured on the VG-8020 and the CF-3300, both alike: ",5" -> HL+1, A = '5',
; F = $23; ";" expected -> ERR 2; " ," -> ERR 2; ", 5" -> HL+2. Falls into chrgtr.
; Evidence: evidence/synchr_probe.py.
synchr:
                ld      a,(hl)
                ex      (sp),hl             ; HL = the RST's return address
                cp      (hl)                ; = the expected byte?
                inc     hl                  ; return PAST it
                ex      (sp),hl
                jp      nz,stmt_error       ; no: Syntax error
chrgtr:
                call    H_CHRG              ; the published hook (a RET by default)
                ; Classic order, so the flags match the reference to the bit (a digit
                ; '5' leaves F = $23: `inc a / dec a`'s S/Z/H/P/N over the carry
                ; `ccf` made).
cgt_lp:
                inc     hl
                ld      a,(hl)
                cp      ':'                 ; ':' and above: NC (Z only on ':')
                ret     nc
                cp      ' '
                jr      z,cgt_lp
                cp      '0'                 ; below '0': CF -> ccf -> NC; a digit: NC -> CF
                ccf
                inc     a
                dec     a                   ; Z on end of line (0), flags as the reference
                ret

; outdo -- RST 18h, the published MSX BIOS OUTDO. Calls H.OUTD, then outputs A
; to the current output channel; every register preserved. zerobas's `pchar` is
; that (screen, file, LPT:, CRT: or CAS: by PRDEST/PRDEV, all four pairs and the
; flags kept), so `call pchar` sites are 1-byte `rst $18`.
; C-BIOS's own $0018 only calls H.OUTD, and its boot points H.OUTD at `chput`.
; Calling the hook and pchar would print every character twice, so the merge also
; patches C-BIOS's boot to leave H.OUTD a RET (`ld a,$c3` -> `ld a,$c9` at $1037).
; A is saved around the hook as C-BIOS saves it: a hook may clobber it.
; The destination test is outdo_dest (basic/biosfnk.asm).
outdo:
                push    af
                call    H_OUTD              ; the published hook (a RET by default)
                pop     af
                jp      outdo_dest

; ttypos_col -- TTYPOS as the reference keeps it: BASIC's 0-based print column.
; C-BIOS's CHPUT ends `ld a,(CSRX) / ld (TTYPOS),a`, a 1-based cursor mirror
; (PRINT"ABC"; leaves 3 on the VG-8020, 4 on C-BIOS). The merge replaces only the
; `ld a,(CSRX)` at $1162 with a call to this, and C-BIOS's own store that follows
; it writes the corrected A. chput_exit pops AF, so flags are free.
ttypos_col:
                ld      a,(CSRX)
                dec     a
                ret

; --- pure-data blocks, to the brim --
; Each is read by absolute `ld hl/de,<label>` sites only; none is a `jr` target
; or fallen into. The `IF $ > $0200` guard below refuses an overrun.
; cl_lvtab: the evaluator's precedence code of each binary operator, indexed by
; token - GT_TOKEN ($EE..$FC), read once per operand with an absolute
; `ld hl,cl_lvtab`. The CL_* codes are defined at the climber in basic/expr.asm.
cl_lvtab:
                db      CL_REL              ; $EE >
                db      CL_REL              ; $EF =
                db      CL_REL              ; $F0 <
                db      CL_ADD              ; $F1 +
                db      CL_ADD              ; $F2 -
                db      CL_MUL              ; $F3 *
                db      CL_MUL              ; $F4 /
                db      CL_POW              ; $F5 ^
                db      CL_AND              ; $F6 AND
                db      CL_OR               ; $F7 OR
                db      CL_XOR              ; $F8 XOR
                db      CL_EQV              ; $F9 EQV
                db      CL_IMP              ; $FA IMP
                db      CL_MOD              ; $FB MOD
                db      CL_IDIV             ; $FC integer division
; The single-numeric-argument $FF selectors, for the cpir set test above. Order
; is free.
ev_ff_argtab:
                db      PEEK_TOKEN          ; $97
                db      VPEEK_TOKEN         ; $98
                db      INP_TOKEN           ; $90
                db      EOF_TOKEN           ; $AB
                db      LOF_TOKEN           ; $AD
                db      LOC_TOKEN           ; $AC
                db      DSKF_TOKEN          ; $A6
                db      POS_TOKEN           ; $91  (arg discarded)
                db      LPOS_TOKEN          ; $9C  (arg discarded)
    IF I1_RESIDENT
                db      STICK_TOKEN         ; $A2
                db      STRIG_TOKEN         ; $A3
    ENDIF
    IF I2_RESIDENT
                db      PDL_TOKEN           ; $A4
                db      PAD_TOKEN           ; $A5
    ENDIF
ev_ff_argtab_len equ    $ - ev_ff_argtab
; --- evmc_total_tab: <selector token>, <low byte of the sub-ROM entry> ------
; All five are compute-only tenants (they leave FAC correct but touch neither
; FACTYP nor DE), so evmc_dispatch does the shared FACTYP:=8 + flt_to_int16
; refresh for all of them.
evmc_total_tab:
                db      ATN_TOKEN, (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_ATN) & $FF
                db      SIN_TOKEN, (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SIN) & $FF
                db      COS_TOKEN, (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_COS) & $FF
                db      TAN_TOKEN, (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_TAN) & $FF
                ; RND's argument value is read by fp_rnd itself (ignored when positive,
                ; consumed as mant14 when negative), so RND shares the row format.
                db      RND_TOKEN, (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_RND) & $FF
prompt_text:
                db      "ZB",13,10,0
; rn_undefined -- RENUM's report text; read through p0cb from sub/pgmedit.asm.
rn_undefined:   db      "Undefined line ",0

; --- the key line follows SHIFT ---------------
; Measured on the VG-8020: while SHIFT is held the bottom row shows F6..F10 and
; FNKSWI reads 0, back on release -- at the prompt and in INPUT, LINE INPUT,
; INPUT$ and an INKEY$ loop, but not in a loop that never asks the keyboard; with
; KEY OFF nothing is drawn and FNKSWI stays 1. So it rides the BIOS key calls:
; zerobas's own call sites reach CHSNS / CHGET through these two wrappers
; (C-BIOS's own chget waits on a HALT and is left untouched). The paint is the
; keystr tenant's, which picks the set from FNKSWI; its register saves run in
; zks_paint (here) and zks_p2 (basic/subromcall.asm) -- CALSLT clobbers all but
; IY, which sr_slot keeps.
; Evidence: evidence/keyidle_probe.out.
zb_chget:
                call    zb_chsns
                jp      nz,CHGET            ; a key is waiting: CHGET takes it
                halt                        ; (CHSNS enabled interrupts)
                jr      zb_chget
zb_chsns:
                ld      a,(CNSDFG)
                inc     a                   ; $FF (shown) -> 0
                jr      nz,zks_go
                ld      a,(SCRMOD)
                cp      2
                jr      nc,zks_go           ; no key line in a graphics mode
                ld      a,(NEWKEY+6)
                and     1                   ; SHIFT, active low: 0 = held
                ld      hl,FNKSWI           ; A = the FNKSWI value for it. HL is
                cp      (hl)                ; not preserved: all four call sites
                ld      (hl),a              ; guard it (read_line has none live)
                call    nz,zks_paint        ; it changed: repaint
zks_go:
                jp      CHSNS
zks_paint:
                push    bc
                push    de
                push    hl
                push    ix
                jp      zks_p2

; st_go -- PLAY's start, entered by the parser tenant through the resident ABI
; (the address is pinned): st_play (basic/biosfnk.asm) starts the music when it
; is idle and a ring holds something.
st_go:
                jp      st_play

    IF $ > $0200
                db      ISLAND_BEFORE_JUMPTABLE_OVERRAN_0200__IT_WOULD_OVERWRITE_CBIOS
    ENDIF
