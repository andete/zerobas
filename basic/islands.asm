; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; islands.asm -- BASIC code placed in C-BIOS's own alignment padding.
; ===========================================================================
; C-BIOS pads to pinned addresses with `ds`; those runs are zero in our merged
; image, in the same slot as main, and always mapped with it. Each island below
; is one such run, found in the C-BIOS source:
;   $1AF5..$1BBE  src/main.asm `ds $1bbf - $` -- pad up to the font
;   $0160..$01FF  src/main.asm `ds $0200 - $` -- pad up to jump_table
; tools/split_islands.py cuts these bytes out of pasmo's image and
; tools/build_mainrom.py overlays them, refusing any byte outside those ranges or
; onto a non-zero C-BIOS byte.
; CLEAN-ROOM: original code. The two ranges come from the C-BIOS SOURCE -- a
; BSD-2 peer implementation this project already patches (cbios-repack/,
; docs/allowed-sources.md grade B) -- never from a reference ROM. No disassembly.
; What may live here: main code/data entered only by call/jp (no fallthrough in
; or out, no `jr` across the gap -- pasmo refuses those), not imported by the
; sub-ROM or disk.rom ABIs, and not needed while page 0 is switched away from
; the main slot (a sub-ROM PAGE-0 tenant cannot reach it).
; ===========================================================================
; --- island 1: before the font ($19D2..$1BBE) ---
; Code BASIC reaches only with its own page 0 mapped, then the tenants from $1AF5.
                org     $19D2
; --- ems_print: PRINT's string-item tail (basic/print.asm) ----------------------
; exps_print lands here. It prints the string str_eval just read (the operand start
; is still pushed).
ems_print:
                pop     de                  ; drop the saved operand-start (balances
                                            ; exps_print's push; str_eval already clobbers DE)
                call    check_fperr_only    ; e.g. print hex$(65536.) -- the
                                            ; overflow happens inside str_eval's HEX$
                                            ; argument conversion (fac_to_int_addr)
                push    hl                  ; print_strval clobbers HL (token cursor)
                call    print_strval_rel    ; print, then pop the item's temp
                pop     hl
                jp      exp_loop
; --- str_arg_open: the prologue LEFT$ / RIGHT$ / MID$ share ---
; The `(` test, both empty-argument tests, str_arg_snap, the `,` test and the temp
; address capture. What follows differs: LEFT$/RIGHT$ evaluate a 0-based count
; (eval_byte_arg), MID$ a 1-based position (eval_pos_arg).
;   in:  HL = cursor ON the function's selector byte.
;   out: CF set: BC = the owned temp's descriptor address, STRPTR -> it, HL =
;        cursor just past the ','. CF clear: malformed call.
; A malformed call does not bail from here: str_arg_empty ends in a decline out of
; the verb, which behind a `call` would run one frame deeper and land back inside
; this helper. So this returns CF clear and each caller does its own
; `jp/jp nc,str_arg_empty` at the verb's frame depth. (A `pop af` bail would be
; unobservable: its only outcome is a deferred error, whose report resets SP.)
; Each level first asks stk_room (basic/main.asm; stk_guard's threshold,
; non-dropping): a source nest such as LEFT$(LEFT$(... (Out of memory on the VG-8020) recurses through here
; (str_arg_snap -> str_eval -> str_eval_one -> str_func_ff), 8 B per level, and the
; count argument's guarded `eval` runs only after the inner level returns. A
; refusal is the malformed-call exit: CF clear -> FPERR 4, which loses to the
; deferred 6 from stk_room (first-error-wins).
str_arg_open:
                call    stk_room            ; room for one more level?
                ret     nc                  ; no -> ERR 7 deferred, CF clear: malformed
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,sao_empty
                rst     $10                 ; past '(' and any spaces (both references); A = the byte.
                                            ; Empty first arg -> deferred syntax error
                                            ; Evidence: scratchpad/argspace_run.out.
                cp      ')'
                ret     z                   ; Z from an equal cp => CF clear: malformed
                cp      ','
                ret     z                   ; (same: CF clear)
                call    str_arg_snap        ; STRPTR -> an OWNED temp; HL = cursor
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      nz,sao_empty
                inc     hl
                ld      bc,(STRPTR)         ; BC = temp addr (ld rr,(nn) leaves flags)
                scf                         ; CF set = a well-formed call
                ret
sao_empty:
                or      a                   ; CF clear -> the caller raises, in ITS frame
                ret

; LEFT$(a$,n): the first min(n,len) bytes. Snapshot the source into an owned
; temp, then truncate in place.
str_fn_left:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; save it across the numeric eval
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc                  ; BC = temp addr
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = cursor past ')'
                push    hl                  ; save cursor
                call    str_lr_count        ; BC = temp (kept), E = count; D = 0 still
                                            ; (eval_byte_arg's high byte) = the start
                ; The slice-into-a-temp-and-publish tail shared by LEFT$, RIGHT$
                ; and MID$. Contract: BC = the source temp, D = start, E = count,
                ; one saved cursor on the stack.
str_slice_done:
                call    str_temp_slice
                jp      sfi_done            ; pop hl (restore cursor), then str_eval_ok

; RIGHT$(a$,n): the last min(n,len) bytes. Snapshot, then slice from (len-count).
str_fn_right:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl
                push    hl
                call    str_lr_count        ; BC = temp (kept), E = count, A = templen
                sub     e                   ; A = start = templen - count
                ld      d,a                 ; D = start
                jr      str_slice_done      ; slice and publish

; str_lr_count: the clamp LEFT$ and RIGHT$ share.
;   in : BC = the temp copy [len][bytes], E = n (the requested count; D = 0,
;        eval_byte_arg's, is not read)
;   out: (STRPTR) = temp, E = min(templen, n), A = templen. BC, D, HL kept.
; Only this middle span is shared: the prefix before it is identical, but its
; `jr nc/nz,str_arg_empty` exits reach str_eval_no, a deferred error that returns
; to the evaluator, so a helper's return address (or a selector flag parked on the
; stack) would be left under it. This span starts after both sites' own `push hl`
; and has no exit, so a call is exact.
; Evidence: scratchpad/ngram_sweep.py.
; (str_lr_count itself is in basic/str-engine.asm, in the main low region.)

; MID$(a$,p[,n]): count bytes from 1-based position p (or to end if n omitted).
; p is 1..255 (eval_pos_arg raises on 0); p>len yields "". Snapshot, then slice.
str_fn_mid:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; [temp]
                call    eval_pos_arg        ; DE = p, 1..255 (or aborts). p is the
                                            ; family's one 1-based argument:
                                            ; MID$("abc",0) raises where 255 does not.
                push    de                  ; [temp][p]
                call    skip_comma          ; Z iff ','; skips spaces first
                ld      e,$FF               ; n omitted -> 255 >= any avail (<= 255);
                jr      nz,sfm_close        ; (ld keeps skip_comma's Z) -- only a REAL
                                            ; n goes through eval_byte_arg's check
                inc     hl
                call    eval_byte_arg       ; E = n, 0..255 (or aborts)
sfm_close:
                ld      a,(hl)
                cp      ')'
                jp      nz,sfm_reject2      ; unbalance-safe: pop [temp][p] first
                inc     hl                  ; HL = cursor past ')'
                ld      c,e                 ; C = n (or 255)
                pop     de                  ; E = p, 1..255 (eval_pos_arg)  stack: [temp]
                ex      (sp),hl             ; HL = temp addr; stack top := cursor
                ld      (STRPTR),hl         ; STRPTR = temp (eval may have moved it)
                ld      a,(hl)              ; A = templen
                dec     e                   ; E = p-1, the 0-based start
                sub     e                   ; A = avail = templen - start
                jr      nc,sfm_start        ; start <= templen
                add     a,e                 ; start past the end: A = templen,
                ld      e,a                 ; start := templen,
                xor     a                   ; avail := 0 ("")
sfm_start:
                ld      d,e                 ; D = start
                cp      c
                jr      c,sfm_count         ; avail < n -> count = avail
                ld      a,c                 ; else count = n
sfm_count:
                ld      e,a                 ; E = count
                ld      b,h
                ld      c,l                 ; BC = temp addr      stack: [cursor]
                jr      str_slice_done      ; slice and publish
    IF $ > $1AF5
                db      ISLAND1_OVERRAN_1AF5
    ENDIF
                org     $1AF5

; try_init_slot -- boot-time: does the slot in A carry an "AB" ROM, and if so
; CALSLT its INIT. In page 0 because the CALSLT into the cartridge's page-1 INIT
; runs from page 0, which the page-1 switch never touches.
try_init_slot:
                call    try_text_slot       ; a page-2 TEXT cartridge? (keeps A)
                ld      (SCAN_SLOT),a
                ld      hl,$4000
                call    rdslt_scan
                cp      'A'
                ret     nz
                ld      hl,$4001
                call    rdslt_scan
                cp      'B'
                ret     nz
                ld      hl,$4002
                call    rdslt_scan
                ld      (SCAN_INIT),a       ; INIT entry, low byte
                ld      hl,$4003
                call    rdslt_scan
                ld      (SCAN_INIT+1),a     ; INIT entry, high byte
                ld      hl,(SCAN_INIT)
                ld      a,h
                or      l
                ret     z                   ; INIT vector $0000 -> nothing to call
; inter-slot call to the extension ROM's INIT (it installs its hooks / SYSTEM
; vector and returns).
                ld      a,(SCAN_SLOT)
                ld      (SCAN_IY+1),a       ; CALSLT reads the slot from IYh
                ld      iy,(SCAN_IY)
                ld      ix,(SCAN_INIT)
; DRVTBL's first entry ($FB21 drive count, $FB22 interface slot) is the disk
; ROM's to write, so nothing is recorded here: a diskless machine with a
; cartridge must report 0 / 0, as the VG-8020 does.
; Evidence: probes/bios/spec/xdrvtbl.asm.
                jp      CALSLT


; init_ext_roms -- the boot-time extension-ROM scan: every primary/secondary
; slot after ours, CALSLT each "AB" ROM's INIT via try_init_slot above. Runs
; once, with interrupts off, at power-on.
init_ext_roms:
                xor     a
                ld      (DISKSLOT_OK),a     ; no disk-ROM slot recorded yet
                ; (SUBSLOT_OK is not cleared here: the cold start clears it and the
                ; caller records the sub-ROM just before this scan.)
                di                          ; slot switching must be uninterrupted
                in      a,(PSLTREG)         ; primary slot select register
                rrca
                rrca
                and     $03                 ; A = our page-1 primary slot
                inc     a                   ; begin one past ourselves (scan order)
                ld      (SCAN_PRIM),a
ier_ploop:
                ld      a,(SCAN_PRIM)
                cp      4
                jr      nc,ier_done         ; primaries (mine+1)..3 all scanned
                ; expanded primary?  EXPTBL[prim] bit 7
                ld      hl,EXPTBL
                ld      e,a
                ld      d,0
                add     hl,de
                bit     7,(hl)
                jr      z,ier_single
                ; expanded: scan secondaries 0..3
                ld      b,0                 ; B = secondary slot
ier_sloop:
                ld      a,(SCAN_PRIM)
                ld      c,a                 ; C = primary
                ld      a,b
                add     a,a
                add     a,a                 ; secondary << 2  (into bits 3-2)
                or      c                   ; | primary
                or      $80                 ; expanded-slot flag
                push    bc                  ; try_init_slot / CALSLT clobber BC
                call    try_init_slot
                call    try_sub_slot        ; also record a CD sub-ROM here (3-2)
                pop     bc
                inc     b
                ld      a,b
                cp      4
                jr      c,ier_sloop
                jr      ier_pnext
ier_single:
                ld      a,(SCAN_PRIM)       ; slot id = primary (no expanded flag)
                call    try_init_slot
ier_pnext:
                ld      hl,SCAN_PRIM
                inc     (hl)                ; next primary slot
                jr      ier_ploop
ier_done:
                call    play_install        ; install the PLAY servicer H.TIMI seam
                call    trap_init           ; zero the ZTRAP table: boot RAM garbage must not look like an armed trap
                                            ; (the H.TIMI poll fast-outs until TRAPENA is set)
                ei
                ret


; rdslt_scan: A = RDSLT(slot=(SCAN_SLOT), addr=HL). RDSLT preserves HL, so the
; caller sets HL; the slot id is reloaded from RAM each call (RDSLT clobbers it).
rdslt_scan:
                ld      a,(SCAN_SLOT)
                jp      RDSLT               ; tail call: RDSLT's RET returns to caller

; --- pure-data blocks in the font island ---------------
; Read only by absolute `ld` sites. `rn_in` is an equ alias of in_msg in
; basic/program.asm (sub/pgmedit.asm imports it as p0_rn_in).
tkf_ref32767:
                db      3,2,7,6,7           ; signed 16-bit ceiling
tkf_ref65535:
                db      6,5,5,3,5           ; unsigned 16-bit ceiling
tkf_ref32768:
                db      3,2,7,6,8           ; negative magnitude ceiling (-32768)
in_msg:         db      " in ",0
brk_msg:        db      "Break",0

    IF $ > $1BBF
                db      ISLAND_BEFORE_FONT_OVERRAN_1BBF__IT_WOULD_OVERWRITE_THE_FONT
    ENDIF

; --- island 2: before C-BIOS's internal jump table ($0160..$01FF) ---
                org     $0160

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
; Evidence: scratchpad/synchr_probe.py.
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
; Evidence: scratchpad/keyidle_probe.out.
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

; --- island 3: C-BIOS gap 1 around the tape bodies ------
; C-BIOS src/main.asm pads `ds $0D01 - $` from the end of debug.asm up to its
; pinned compat ISR-exit tail at $0D01 ("Hacker" jumps to $0D02, Star Force calls
; $0D0E). zerobas's tape bodies take $09EE..tape_end of that run, and
; tools/build_mainrom.py refuses a tape image ending past the island's start
; (the non-zero-overlap check alone would let a growing tape replace data).
; The tenants are CODE: bios_setc (SETC, $0120) and the entries below, reached
; only through their page-0 vectors; they call sc_cell / sc_wpat in the low
; region and WRTVRM. Page 0 is C-BIOS's slot, as the low region is, so nothing
; pages between them.
; The pad is C-BIOS's deliberate "wrong jumper" slide (src/main.asm, "put RET
; instruction there"): with the island filled, only a stray jump into the bytes
; after the table still slides to the RET at $0D01. No published contract names those addresses.
; Declared in tools/build_mainrom.py ISLAND_RANGES.

                org     $0B18               ; the gap before the $0D01 pin
bios_setc:
                push    hl
                push    bc
                push    de
                call    sc_cell
                ld      a,(ATRBYT)
                ld      e,a
                ld      a,(CMASK)
                ld      d,a
                ld      a,(SCRMOD)
                cp      2                   ; blocks in every mode but SCREEN 2 -- SCREEN 0 / 1
                ; Evidence: scratchpad/AE_gcsc01_b.out.
                jr      nz,bsc_s3           ; as SCREEN 3 on the VG-8020
                ld      a,c
                and     $0F
                cp      e
                ld      a,d
                jr      nz,bsc_nbg
                cpl                         ; ATRBYT is the background: the bit cleared
                and     b
                jr      bsc_pat
bsc_nbg:
                or      b                   ; A: the bit set
                push    af
                ld      a,e
                rlca
                rlca
                rlca
                rlca
                xor     c
                and     $F0                 ; Z: ATRBYT's low nibble is the foreground
                jr      z,bsc_fg
                pop     af
                inc     a
                jr      nz,bsc_set          ; another bit of the byte is clear
                ld      a,d                 ; the byte's last clear bit: it stays clear and
                cpl                         ; ATRBYT goes into the background
                and     b
                call    sc_wpat
                ld      a,c
                and     $F0
                or      e                   ; ATRBYT ORed in whole ($1A over $E_ gives $FA)
                jr      bsc_col
bsc_set:
                dec     a
                call    sc_wpat
                ld      a,c
                and     $0F
                ld      c,a
                ld      a,e
                rlca
                rlca
                rlca
                rlca
                and     $F0
                or      c                   ; ATRBYT the foreground
bsc_col:
                call    WRTVRM              ; the colour byte, at CLOC XOR $2000; AF kept
                jr      bsc_out
bsc_fg:
                pop     af
bsc_pat:
                call    sc_wpat             ; the pattern byte alone: A = it, F its S / Z / P/V
                or      a
                push    af
                pop     de
                ld      a,e
                and     $C4
                ld      e,a
                push    de
                pop     af
                jr      bsc_out
bsc_s3:
                bit     7,d
                jr      z,bsc_lo
                ld      a,e                 ; the high nibble: (ATRBYT x 16) AND $F0
                rlca
                rlca
                rlca
                rlca
                and     $F0
                ld      e,a
                ld      a,b
                and     $0F
                or      e
                jr      bsc_s3w
bsc_lo:
                ld      a,b                 ; the low nibble: ATRBYT ORed in whole
                and     $F0
                or      e
bsc_s3w:
                call    sc_wpat             ; F: the OR flags (AF kept)
bsc_out:
                pop     de
                pop     bc
                pop     hl
                ret

; GRPPRT ($008D) as the VG-8020 (docs/bios/GRPPRT.md), built on the BIOS's own
; graphics cursor calls (MAPXYC to the position, TDOWNC to move down).
BGP_RIGHTC      equ     $00FC
BGP_TDOWNC      equ     $010B
BGP_MAPXYC      equ     $0111

; sub_isr_main -- the sub ROM's page-0 interrupt target (sub_isr in sub/sub.asm),
; reached through CLPRIM with main's page 0 mapped: the real ISR, then DI, so
; CLPRIM's switch back to the sub ROM runs with interrupts off (the ISR ends
; EI / RET).
sub_isr_main:
                call    $0038
                di
                ret


; Two self-contained page-0 files, each entered by `call` only and ending in a
; transfer, so nothing falls into or out of them.
                include "basic/edscreen.asm"
                include "basic/varfind.asm"
    IF $ > $0D01
                db      ISLAND3_OVERRAN_0D01__IT_WOULD_OVERWRITE_CBIOS
    ENDIF

; --- the BIOS vectors zerobas still owns ---------
; The RSTs are BASIC's own text contracts; ISCNTC / CKCNTC, ISFLIO and CALBAS need
; BASIC; SETC keeps the VG-8020's F. C-BIOS's bodies for all but SETC are cut
; (cbios-repack/dead-bodies-main.patch, the slot a `ret`); PATCH_RANGES refuses
; unless the base still holds exactly that. Every other entry is C-BIOS's own.
; Evidence: scratchpad/AE_cbiosd23_vs_zerobas.out.
                org     $0008
                jp      synchr

                org     $0010
                jp      chrgtr

                org     $0018
                jp      outdo

                org     $0028
                jp      getypr

                org     $00BA
                jp      bios_iscntc         ; ISCNTC: BASROM / INTFLG, `Break in`
                jp      bios_iscntc         ; CKCNTC: the same entry on the VG-8020
                org     $0120
                jp      bios_setc           ; SETC: as the VG-8020
                org     $014A
                jp      bios_isflio         ; ISFLIO: both bytes of PTRFIL
                jp      bios_outdlp         ; OUTDLP ($014D): BASIC's own (a failed print is Device I/O error)
                org     $0159
                jp      bios_calbas         ; CALBAS: into zerobas's BASIC

; --- MS-BASIC's DADD ($269A), which a disk ROM calls directly --------------
; C-BIOS keeps a 3-byte `ret` stub there (cbios-repack/dadd-slot.patch); PATCH_RANGES
; refuses unless it reads C9 00 00. The body is basic/pubent-math.inc's.
    IF BASICINT_PINS
                org     $269A
                jp      ms_dadd
    ENDIF

; --- C-BIOS's CHPUT stores CSRX-1 into TTYPOS, not CSRX -----------------------
; chput+27 is C-BIOS's `ld a,(CSRX)` just before `ld (TTYPOS),a` (src/chput.asm);
; the address comes from C-BIOS's own symbol table (basic/cbios-abi.inc).
; PATCH_RANGES refuses unless it reads 3A DD F3.
                org     CBIOS_CHPUT+27
cbios_chput_ttypos:                         ; a root: C-BIOS enters it (PATCH_ROOTS)
                call    ttypos_col
