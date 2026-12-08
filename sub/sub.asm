; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — sub.asm
; ===========================================================================
; The built-in MSX2-style sub-ROM: a standalone 32 KB ROM spanning BOTH pages of
; an internal expanded subslot (slot 3-2 on the merged machine; RAM stays 3-0,
; disk stays 3-1). It ships as a plain `.rom` like disk.rom, with no C-BIOS
; interaction, no IPS splice and no relocation of stock code.
; See docs/spec-basic-subrom.md and sub/PROVENANCE.md.
;
; The ROM is a container of "tenants": routines moved out of the main ROM, each
; reached through subrom_call (basic/subromcall.asm) by an index into an
; append-only table of `jp` rows (sub_p0_table at $0040 in page 0, sub_p1_table
; at $4010 in page 1). Each tenant is its own source file, included in the page
; it runs in:
;   page 0: tkfloat, basic/tokenise.inc, detok, arrays, strheap, printusing,
;           graphics, readdata, lrsetst, deffn, keystr, filestmt, plus the
;           sub-local keyword table the detokeniser reads;
;   page 1: the math functions (mathwrap and the fp_* files), deftype, lofu32,
;           errtrap, fatprim, playparse, lineedit, casmatch, title, fcbname,
;           circleparse, bload, save, errmsg, lineno, punum, readline, cursor,
;           grpprt, edctrl, frelive, loadsave, tapeprog, scrstmt, pgmedit, beep, paintbios and loadwalk.
; Besides the tenants this file holds the page-0 interrupt entry (sub_isr), the
; two call-backs into the main ROM (p0cb, p1cb), a boot-gate PING in each page, an
; interrupt self-test tenant, and the pads that fill both pages to the 32 KB end.
;
; Two opposite islands (spec §3b). CALSLT switches only the called page, so:
;   * PAGE 0 ($0000-$3FFF): while a page-0 tenant runs, slot-0 page 1 (main
;     BASIC) stays visible but the BIOS/low-region/ISR are switched out; run
;     under DI. The "ZB" signature lives here at $0000.
;   * PAGE 1 ($4000-$7FFF): while a page-1 tenant runs, the BIOS is visible but
;     main BASIC is switched out; may EI. Deliberately NOT an "AB" header at
;     $4000: the cartridge/disk boot scan checks $4000 for 'A'/'B', and a passive
;     sub-ROM must not be CALSLTed as a cartridge.
; Pages 2/3 (program RAM, sysvars) stay visible from either page, so the PINGs
; can write their page tag to SUB_PING in RAM from both sides.
;
; CLEAN-ROOM: every byte here is own-design. The slot conventions it relies on
; (cartridges carry `AB`, CALSLT) are from the MSX2 Technical Handbook / MSX
; Assembly Page (allowed). Nothing is derived from
; any stock ROM's code. See sub/PROVENANCE.md.
; ===========================================================================

                include "equates.inc"

; Shared RAM-cell addresses (TKPOS/TKDIG/TKPC/TKSRCSAVE/... used by tkfloat.asm)
; come from the same sysvars.inc as the main ROM, so a tenant's RAM scratch has
; the same addresses as the main ROM's and needs no marshalling. sysvars.inc is
; pure equates (emits no bytes). SUB_BUILD gates shared body .inc files that
; differ by side.
SUB_BUILD       equ     1   ; shared body .inc files that differ by side test this
DISK_BUILD      equ     0   ; 1 only in disk.rom, where DSKIO is LOCAL
                include "basic/sysvars.inc"

; ===========================================================================
; PAGE 0 — $0000-$3FFF (the callable-from-main region; `ZB` signature)
; ===========================================================================
                org     $0000

; --- Sub-ROM signature ---------------------------------------------------------
; `ZB` at $0000: zerobas's own marker. Not the MSX2 sub-ROM's `CD`, which a
; C-BIOS finds by scanning every subslot and takes first, so ours in a lower
; subslot would capture EXBRSA and break EXTROM. Not `AB` either (the BIOS would
; run it as a cartridge). init_ext_roms RDSLT-checks $0000/$0001 for 'Z'/'B' to
; discover and record our slot.
; Evidence: scratchpad/subrom_arch_report.md.
                db      "ZB"                    ; $0000: zerobas sub-ROM marker
                dw      0                        ; $0002: INIT entry — none (passive
                                                 ;        callee, no boot CALSLT)
                dw      0                        ; $0004: reserved
                dw      0                        ; $0006: reserved
                dw      0,0,0,0                  ; $0008-$000F: reserved (RST area,
                                                 ;   unused — tenants run under DI)

; --- the page-0 interrupt entry: $0038 -> sub_isr ----------------------------------
; While a page-0 tenant runs EI, an IRQ lands on THIS ROM's $0038. sub_isr maps main's
; page 0 back through the BIOS's RAM inter-slot primitive CLPRIM ($F38C, via p0cb
; below), runs the real ISR there (sub_isr_main, basic/islands.asm: `call $0038 / di /
; ret`; the DI makes CLPRIM switch this ROM back with interrupts OFF;
; docs/spec-basic-subrom-trampoline.md §1.4a), puts slot 3's
; secondary register back as the interrupt found it (CLPRIM restores only the primary;
; a hook that ENASLTs without undoing it would leave the tenant in the wrong subslot),
; and RETIs. AF' is saved: p0cb / CLPRIM carry values in it, and p0cb's own caller can
; hold live AF' with interrupts on.
; Enters CLPRIM by `jp` (p0cb) and keeps the $FFFF restore. Host assumptions: main is
; primary slot 0, unexpanded; page 3 is slot 3 (so $FFFF is slot 3's).
; The RST addresses $10 / $18 / $20 / $28 / $30 land inside this handler. Tenants run
; under DI and call no RST. sub_isr_main's address comes from the generated resident ABI
; (tools/gen_resident_abi.py).
sub_isr:                                ; entered from $0038, interrupts off (the CPU's)
                push    af
                push    bc
                ld      a,($FFFF)           ; slot 3's secondary register (reads inverted)
                cpl
                ld      b,a                 ; B: put back below (the ISR keeps BC)
                ex      af,af'
                push    af                  ; the interrupted code's AF'
                push    ix
                ld      ix,sub_isr_main     ; main page 0: the real ISR, then DI
                call    p0cb                ; CLPRIM: page 0 := main, back to the live $A8 after
                pop     ix
                pop     af
                ex      af,af'
                ld      a,b
                ld      ($FFFF),a           ; slot 3's page-0 subslot, as the interrupt found it
                pop     bc
                pop     af
                ei
                reti
    IF $ > $0038
                db      SUB_P0_ISR_OVERRAN_0038__SHRINK_SUB_ISR
    ENDIF
                ds      $0038 - $, $FF
                jp      sub_isr                 ; $0038

; --- Page-0 entry table (append-only jp table; base $0040) -----------------------
; IX = SUBROM_ENTRY_BASE_P0 + 3*index dispatches here. Future page-0 tenants append
; below and never move an existing entry, so a main-ROM stub hard-codes only its
; index. $003B..$003F is dead pad; $0010..$0037 holds sub_isr.
;
; Two asserts guard different things:
;  * the BASE assert stops the base being set back below the $0038 vector, which
;    would let the table collide with it.
;  * the DRIFT assert stops the header above pushing the table off its published
;    base: every main-ROM stub computes the entry address from that base and
;    nothing cross-checks the two `equ` mirrors (sub/equates.inc and
;    basic/sysvars.inc).
; The DRIFT assert must stay `>`, not `-`: the `ds` pad in front forces `$` to the
; base, so an equality test would be true by construction and vacuous. `>` still
; trips when the header grows past $0040, before the `ds` gets a negative count
; (docs/spec-rom-region-p0base.md §5.2 K2).
    IF SUBROM_ENTRY_BASE_P0 <= $003A
                db      SUB_P0_BASE_BELOW_0038_VECTOR__TABLE_WOULD_CLOBBER_IT
    ENDIF
    IF $ > SUBROM_ENTRY_BASE_P0
                db      SUB_P0_HEADER_OVERRAN_ITS_BASE__TABLE_WOULD_DRIFT
    ENDIF
                ds      SUBROM_ENTRY_BASE_P0 - $, $FF   ; $003B..$003F: dead pad
sub_p0_table:
                jp      sub_p0_ping             ; index 0 (SUBROM_IDX_PING)
                jp      tokenise_ei             ; index 1 (SUBROM_IDX_TOKENISE): the whole
                                                ;   tokeniser
                jp      dtk_tenant              ; index 2 (SUBROM_IDX_DETOK): the LIST /
                                                ;   ASCII-SAVE detokeniser core; fills
                                                ;   DETOKBUF, resident side drains it.
                jp      sub_int_selftest        ; index 3 (SUBROM_IDX_INTTEST): the interrupt
                                                ;   self-test (runs EI, checks JIFFY++).
                jp      ary_engine              ; index 4 (SUBROM_IDX_ARY): the numeric-array
                                                ;   engine (docs/spec-basic-arrays.md §10),
                                                ;   a pure-RAM leaf. Main stub:
                                                ;   basic/arrays.asm `ary_engine_call`.
                jp      strheap_engine          ; index 5 (SUBROM_IDX_STRHEAP): the string
                                                ;   heap engine (docs/spec-basic-arrays-slice4a-
                                                ;   string-heap.md §9; heap_alloc + GC compaction),
                                                ;   a pure-RAM leaf. Main stubs: basic/str-
                                                ;   engine.asm `call_strheap` + one SH_*
                                                ;   wrapper per op.
                jp      pu_tofield_tenant       ; index 6 (SUBROM_IDX_PU_TOFIELD): PRINT USING
                                                ;   format scanner: emit leading literals +
                                                ;   identify the next field (docs/spec-evict-
                                                ;   printusing.md). Main stub basic/printusing.asm.
                jp      pu_tail_tenant          ; index 7 (SUBROM_IDX_PU_TAIL): PRINT USING
                                                ;   trailing-literal emitter. Both are pure
                                                ;   PU_*-RAM+pchar leaves; render into DETOKBUF.
                jp      graphics_tenant         ; index 8 (SUBROM_IDX_GRAPHICS): the SCREEN-2
                                                ;   geometry engine's page-0 island,
                                                ;   GFX_OP-selector dispatched:
                                                ;   0=floor self-test 1=PSET/PRESET plot
                                                ;   2=POINT read (docs/spec-basic-graphics-g2.md).
                ret                             ; index 9: retired (was deftype_tenant, now
                nop                             ;   page-1 index 10, SUBROM_IDX_DEFTYPE).
                nop                             ;   The row keeps its 3 B so 10.. stay put.
                jp      readdata_tenant         ; index 10 (SUBROM_IDX_READVAL): the READ/DATA
                                                ;   value engine (sub/readdata.asm). Result
                                                ;   rides back in RDV_ST/RDV_VAL (registers
                                                ;   cannot); RDV_MODE is the INPUT cell
                                                ;   (numeric int16 / raw span -> STRSCR);
                                                ;   RDV_ST 2 = not a number
                                                ;   (docs/spec-eviction-g7-space.md,
                                                ;   docs/spec-basic-readvar.md).
                ret                             ; index 11: retired (was BEEP's body, now in
                nop                             ;   the sub-ROM's page 1). The row keeps
                nop                             ;   its 3 B so 12.. stay put.
                ret                             ; index 12: retired (was the FIELDed-
                nop                             ;   variable READ hook; a FIELDed variable's
                nop                             ;   descriptor points at its record, so a
                                                ;   read is an ordinary variable read).
                                                ;   The row keeps its 3 B so 13.. stay put.
                jp      lrset_store_tenant      ; index 13 (SUBROM_IDX_LRSETST): the
                                                ;   LSET/RSET record-field STORE
                                                ;   (sub/lrsetst.asm). No args, no result:
                                                ;   every input is already a RAM cell
                                                ;   (LRSET_DEST/W/JUST, STRPTR).
                                                ;   The table spans $0040..$0069 here, past
                                                ;   the $0038 vector.

                jp      deffn_tenant            ; index 14 (SUBROM_IDX_DEFFN): DEF FN's
                                                ;   PARSE (sub/deffn.asm). A CALSLT is not
                                                ;   resumable, so it is re-entered once per
                                                ;   bounce and recovers its phase from L.

                jp      pu_sign_tenant          ; index 15 (SUBROM_IDX_PUSIGN): PRINT
                                                ;   USING's `+`/`-` sign placement
                                                ;   (docs/spec-basic-pufloat.md). Pure
                                                ;   RAM: NUMBUF in, NUMBUF out, the new
                                                ;   length in A.
                jp      pu_emit_tenant          ; index 16 (SUBROM_IDX_PUEMIT): PRINT
                                                ;   USING's numeric pad+emit, built
                                                ;   into DETOKBUF for the resident
                                                ;   stub to drain.
                ret                             ; index 17: retired (was lofu32_tenant, now
                nop                             ;   page-1 index 13, SUBROM_IDX_LOFU32).
                nop                             ;   The row keeps its 3 B so 18.. stay put.
                jp      keystr_tenant           ; index 18 (SUBROM_IDX_KEYSTR): KEY
                                                ;   n,"str" / KEY LIST / the ten
                                                ;   function-key defaults at cold boot.
                                                ;   RAM in, RAM out;
                                                ;   pchar/print_crlf are page 1.
                jp      file_tenant             ; index 19 (SUBROM_IDX_FILESTMT): OPEN /
                                                ;   CLOSE / MERGE / MAXFILES by token
                                                ;   (sub/filestmt.asm), main's ex_file.
                                                ;   Calls main back through p0cb (below).


; --- Page-0 PING (boot-gate tenant) -----------------------------------------------
; Proves a CALSLT to SUBROM_ENTRY_BASE_P0 mapped slot 3-2 into PAGE 0 and that
; page-3 RAM is reachable from there: stamp SUB_PING with the page-0 tag and
; return. The distinct tag ($C0 vs the page-1 $C1) proves page-correct mapping,
; since the two pings live in different pages of the same subslot. It is reached
; only through its `jp` row above.
sub_p0_ping:
                ld      a,SUB_PING_P0
                ld      (SUB_PING),a
                ret


; --- Interrupt self-test tenant (index 3) ------------------------------------------
; Checks that this page-0 island is interrupt-live. Entered under DI by CALSLT
; (opt-in = EI after entry, DI before ret): read JIFFY, EI, spin well past one
; 50/60 Hz frame, DI, store the JIFFY delta in SUB_INT_DELTA. With the trampoline
; installed the timer ISR runs through the sub-ROM $0038, so the delta is >= 1; with
; it absent (or if the tenant stayed DI) it is 0. A byte delta suffices.
sub_int_selftest:
                ld      a,(JIFFY)               ; JIFFY low byte before
                ld      b,a
                ei
                ld      hl,0
sis_spin:
                dec     hl                      ; 0 -> 65536 iters (~1.7 M cycles) >> one frame
                ld      a,h
                or      l
                jr      nz,sis_spin
                di
                ld      a,(JIFFY)               ; JIFFY low byte after
                sub     b                       ; delta (mod 256; >= 1 if the timer ticked)
                ld      (SUB_INT_DELTA),a
                ret

; --- Page-0 tenants -------------------------------------------------------
; Index 1 (tokenise): the whole tokeniser body plus the tk_float literal crunch.
; It is pure buffer computation over page-2/3 RAM (no BIOS / low-region / ISR
; touch), so it is a valid page-0 tenant run under DI. Its only non-RAM callees are
; pure leaves co-resident in this page:
;   * upcase / cmp16_bits / neg_de  — clones in tkfloat.asm (below).
;   * is_letter                     — clone right below (the identifier path).
;   * tk_float                      — the literal crunch, reached by an in-slot
;                                     `jp tk_float` from tk_loop.
;   * kwtable                       — a byte-identical duplicate of the resident
;                                     copy (which stays for LIST/detok, being
;                                     I/O-bound); a page-0 tenant cannot see the
;                                     main-ROM low region, so it needs its own.
;                                     Same kwtable.inc, so the images can't drift.
                include "tkfloat.asm"
; --- tokenise_ei: the tokeniser with interrupts live -------------------------------
; subrom_call runs every page-0 tenant under DI, and tokenising a typed line is long
; enough (~0.25 s for 38 characters) that keys pressed meanwhile were lost because the
; keyboard was not scanned. The sub-ROM owns its page-0 $0038 trampoline (sub_isr,
; through CLPRIM), so the tokeniser can run with `ei`: it uses no alternate registers
; and no SP tricks, and the real ISR saves what it touches. It RETURNS under DI, as
; every tenant does: the CALSLT slot restore that follows must stay atomic. (As the VG-8020,
; which tokenises with interrupts on, loses no keys.) `di` sets
; no flags, so the tokeniser's results reach the caller unchanged.
; Evidence: scratchpad/typeblind_probe.py.
tokenise_ei:
                ei
                call    tokenise
                di
                ret
                include "basic/tokenise.inc"

; Index 2 (detok): the LIST / ASCII-SAVE detokeniser core. Re-binds
; pchar/print_string/div10 to DETOKBUF appends and shares the co-located kwtable
; with the tokeniser above. Its resident stub is basic/list.asm `detok`.
                include "detok.asm"

; Index 4 (ary_engine): the numeric-array engine (docs/spec-basic-arrays.md §10).
; Pure-RAM leaf: no BIOS / low-region / main-ROM-resident touch, calls nothing
; outside this file.
                include "arrays.asm"

; Index 5 (strheap_engine): the string heap engine, a sibling pure-RAM leaf sharing
; this page with the array engine above (docs/spec-basic-arrays-slice4a-string-heap.md;
; co-resident, so aeng_copy_str/ary_alloc
; call its heap_alloc/strheap_gc directly, no CALSLT).
                include "strheap.asm"

; PRINT USING format scanners (index 6/7 = pu_tofield_tenant / pu_tail_tenant):
; pure PU_*-RAM+pchar leaves (docs/spec-evict-printusing.md). They reuse detok.asm's sub-local pchar (DETOKBUF
; append), so this must follow it.
                include "printusing.asm"

; Index 8 (graphics_tenant): the SCREEN-2 geometry engine's page-0 island, the VDP
; direct-port I/O floor + its interrupt-under-draw self-test. Self-contained: touches
; only the VDP ports + page-3 RAM result cells (docs/spec-basic-graphics-g1.md).
                include "graphics.asm"
; --- READ/DATA value engine (index 10; docs/spec-eviction-g7-space.md) ---
; Its body is the shared basic/readdata-body.inc, and it brings page 0 its own
; tok_skip copy (basic/tokskip-body.inc).
                include "readdata.asm"
; --- LSET/RSET record-field STORE (index 13; docs/spec-basic-fldary.md §6.4) ---
; The resident side has already resolved the destination (always the target's own
; body; for a FIELDed variable that is its slice of the record), so this side only
; space-fills it and copies the value in. pu_deref_body is inlined here.
                include "lrsetst.asm"
                include "deffn.asm"
; --- KEY n,"str" / KEY LIST / function-key defaults ----------------------------------
                include "keystr.asm"

; --- p0cb: the call back into MAIN from this page ---------------------------------
; Evidence: docs/spec-sub2-p0cb.md §2.
; While a page-0 tenant runs, main's page 0 (the BIOS, the low region, $0038) is
; switched out and only main's page 1 stays mapped. p0cb maps main's page 0 back for
; one call, through the BIOS's RAM primitive CLPRIM ($F38C):
;   in   IX = a main address (either page); A, F, BC, DE, HL = the callee's inputs
;   out  the callee's A, F, BC, DE, HL; IX = whatever the callee left; AF'
;        clobbered; IY and the alternates untouched. A callee that RAISES never
;        returns (raise_error resets SP and runs main's error path with main's
;        page 0 already mapped; slot 3's page-0 secondary field is left on this
;        ROM, harmless while the primary register says slot 0).
;   interrupts: unchanged both ways (CLPRIM has no di / ei). One while the callee
;        runs takes main's $0038; one back in THIS page takes this ROM's $0038
;        -> sub_isr, which restores the interrupted tenant's live slot.
;   stack: 6 B (its call, the old $A8, CLPRIM's call).
; Main is slot 0, unexpanded, so "page 0 := main" is clearing bits 0-1 of the
; primary register. p1cb is the page-1 twin (below, in page 1).
p0cb:
                ex      af,af'              ; the caller's AF -> AF' (the callee gets it)
                in      a,($A8)
                push    af                  ; the live primary slots: CLPRIM restores them
                and     $FC                 ; page 0 := slot 0, main
                jp      CLPRIM              ; ...whose `ret` returns to OUR caller
; --- OPEN / CLOSE / MERGE / MAXFILES (index 19) -------------------------------------
                include "sub/filestmt.asm"

; --- sub-local is_letter (byte-identical own-design clone) ------------------
; The resident copy stays in the main ROM (basic/interp.asm); a page-0 tenant can't
; reach it, so the tokeniser's identifier path uses this co-located clone. It has a
; caller in basic/tokenise.inc (tk_notkw). A clone with no sub-side caller would be
; dead code, which the reloc build's dead-code gate rejects (docs/spec-basic-cname.md §3.1).
is_letter:
                push    af
                and     $DF                 ; upcase's verdict (main's is_letter)
                sub     'A'
                cp      26
                jr      nc,sil_no
                pop     af
                scf
                ret
sil_no:
                pop     af
                or      a                   ; CF clear
                ret

; --- sub-local keyword table (duplicate of the resident repack copy) ---------
; Assembled from the same basic/kwtable.inc as the resident copy, so the two are
; byte-identical by construction; tools/check_reloc.py asserts it.
                include "basic/kwtable.inc"
                include "basic/kwidx.inc"   ; detok_kw's reverse index, generated (tools/gen_kwidx.py)

; --- pad page 0 to the $4000 boundary --------------------------------------
; __MEAS_SUB_P0_END is a zero-byte measurement label: page-0 free space is
; $4000 - __MEAS_SUB_P0_END, read out of build/sub.sym by tools/check_sub_walls.py
; (docs/spec-subwall-readout.md).
; The label, not a trailing-$FF scan, is the measurement: this page pads with $FF,
; so a byte scan cannot tell pad from content that ends in $FF and can only
; over-report.
__MEAS_SUB_P0_END:
                ds      $4000 - $, $FF
; ===========================================================================
; PAGE 1 — $4000-$7FFF
; ===========================================================================
; $4000 deliberately holds a non-"AB" marker: try_init_slot RDSLT-checks $4000
; for 'A'/'B' on every expanded secondary (including 3-2), and a passive sub-ROM
; must not be picked up as a bootable cartridge. "S1" = sub-ROM page 1.
                db      "S1"                    ; $4000: page-1 marker (NOT 'A','B')
                dw      0                        ; $4002: reserved
                dw      0                        ; $4004: reserved
                dw      0                        ; $4006: reserved
                dw      0,0,0,0                  ; $4008-$400F: reserved

; --- Page-1 entry table ---------------------------------------------------
; Append-only jp table at $4010, the same offset as the disk-DSKIO entry, so a
; page-1 CALSLT looks like the disk case. Each row's index is its SUBROM_IDX_*.
    IF $ - SUBROM_ENTRY_BASE_P1
                db      SUB_P1_TABLE_NOT_AT_4010__HEADER_SIZE_DRIFT
    ENDIF
sub_p1_table:
                jp      sub_p1_ping             ; 0: round-trip ping
                jp      mw_sqrt                 ; 1 (SUBROM_IDX_SQR) SQR: Heron/Newton body
                jp      mw_atan                 ; 2 (SUBROM_IDX_ATN) ATN: reduction + minimax polynomial
                jp      mw_exp                  ; 3 (SUBROM_IDX_EXP) EXP: table-assisted reduction + polynomial
                jp      mw_log                  ; 4 (SUBROM_IDX_LOG) LOG: split + breakpoint-table reduction + polynomial
                jp      mw_pow                  ; 5 (SUBROM_IDX_POW) `^`: integer square-and-multiply / EXP(y*LOG(x))
                jp      mw_sin                  ; 6 (SUBROM_IDX_SIN) SIN: sn_kernel + quadrant select
                jp      mw_cos                  ; 7 (SUBROM_IDX_COS) COS: same kernel
                jp      mw_tan                  ; 8 (SUBROM_IDX_TAN) TAN = SIN/COS
                jp      mw_rnd                  ; 9 (SUBROM_IDX_RND) RND: 14-digit BCD LCG advance
                jp      deftype_tenant          ; 10 (SUBROM_IDX_DEFTYPE) DEFINT / DEFSNG / DEFDBL / DEFSTR (sub/deftype.asm)
                jp      scan_stmt_end           ; 11 (SUBROM_IDX_SCANSTMT) RESUME NEXT's quote-aware statement advance; a pure leaf
                                                ;   that walks only tokenised program RAM text
                jp      fatprim_tenant          ; 12 (SUBROM_IDX_FATPRIM) only OPEN's FCB header stamp (row 23 of the op selector) is still live
                jp      lofu32_tenant           ; 13 (SUBROM_IDX_LOFU32) LOF's 32-bit size -> ARGA; RAM in, RAM out
                jp      play_parse_tenant       ; 14 (SUBROM_IDX_PLAY_PARSE) PLAY's MML parser (sub/playparse.asm): up to three voice
                                                ;   strings -> PLAY_OP_* packet queues (VOICxQ) + MUSICF
                jp      lineedit_tenant         ; 15 (SUBROM_IDX_LINEEDIT) numbered-line editor's TXTTAB-memmove engine (sub/lineedit.asm);
                                                ;   LE_OP selects 0 = store/delete via SL_NUM/SL_TOK, 1 = relink only
                jp      casmatch_tenant         ; 16 (SUBROM_IDX_CASMATCH) cassette name-match / data-skip engine (sub/casmatch.asm);
                                                ;   reports through CM_STATUS because subrom_call clears CF on return
                jp      title_tenant            ; 17 (SUBROM_IDX_TITLE) startup header; page 1 because it calls INITXT/CHPUT;
                                                ;   no arguments, no result, no RAM state
                jp      fcbname_tenant          ; 18 (SUBROM_IDX_FCBNAME) disk 8.3 FCB-name builder (build_83_name); pure RAM leaf,
                                                ;   marshals HL/CF through BN_PTR/BN_STAT
                jp      circleparse_tenant      ; 19 (SUBROM_IDX_CIRCLEPARSE) CIRCLE's grammar walk + angle/aspect float math; reaches the
                                                ;   low-region float pack and bounces eval/parse_coord to ex_circle
                jp      bload_tenant            ; 20 (SUBROM_IDX_BLOAD) BLOAD body (sub/bload.asm): device dispatch, cassette load loop,
                                                ;   a disk file's 8.3 name; the disk load itself is disk.rom's
                jp      save_tenant             ; 21 (SUBROM_IDX_SAVE) the two tape write engines (BSAVE "CAS:", SAVE"CAS:" /
                                                ;   CSAVE's tokenised writer); only SV_OP and SV_STAT ride
                jp      errmsg_tenant           ; 22 (SUBROM_IDX_ERRMSG) prints the ERR codes that are never raised, plus the
                                                ;   `Unprintable error` fallback; sole input is ERRFLG
                jp      parseln_tenant          ; 23 (SUBROM_IDX_PARSELN) ASCII line-number scanner; calls nothing; BC/HL come back
                                                ;   through PLN_NUM/PLN_PTR
                jp      pu_num_tenant           ; 24 (SUBROM_IDX_PUNUM) PRINT USING's numeric renderer (sub/punum.asm);
                                                ;   page 1 because it calls flt_fmt in the main low region

                jp      readline_tenant         ; 25 (SUBROM_IDX_READLINE) screen editor's line reader (sub/readline.asm); page 1
                                                ;   because it blocks in CHGET and reads VRAM via RDVRM under EI
                jp      cursor_tenant           ; 26 (SUBROM_IDX_CURSOR) line editor's block cursor (sub/cursor.asm)
                jp      casget_tenant           ; 27 (SUBROM_IDX_CASGET) cassette ASCII byte source (sub/casmatch.asm)
                jp      seqio_tenant            ; 28 (SUBROM_IDX_SEQIO) EOF() on a TAPE channel (sub/bload.asm)
                jp      grpprt_tenant           ; 29 (SUBROM_IDX_GRPPRT) one byte of PRINT # to OPEN "GRP:" (sub/grpprt.asm)
                jp      edctrl_tenant           ; 30 (SUBROM_IDX_EDCTRL) editor's CTRL-B/E/F/N/U (sub/edctrl.asm)
                jp      frelive_tenant          ; 31 (SUBROM_IDX_FRELIVE) FRE(n)'s live-stack depth (sub/frelive.asm)
                jp      ls_tenant               ; 32 (SUBROM_IDX_LOADSAVE) SAVE / CSAVE / BSAVE / LOAD / CLOAD / BLOAD / RUN <name>
                                                ;   (sub/loadsave.asm + tapeprog.asm); C = the token
                jp      scr_tenant              ; 33 (SUBROM_IDX_SCRSTMT) SCREEN / COLOR / WIDTH / KEY (sub/scrstmt.asm) and
                                                ;   DELETE / AUTO / RENUM (sub/pgmedit.asm); C = the token
                jp      beep_tenant             ; 34 (SUBROM_IDX_BEEP) BEEP body (sub/beep.asm)
                jp      paint_tenant            ; 35 (SUBROM_IDX_PAINT) PNTINI / SCANR / SCANL (sub/paintbios.asm); C = the op
                jp      lw_tenant               ; 36 (SUBROM_IDX_LOADWALK) LOAD's line walk over a file disk.rom read in place
                                                ;   (sub/loadwalk.asm)


; --- Page-1 PING -----------------------------------------------------------
; Proves a CALSLT to $4010 mapped slot 3-2 into PAGE 1 (main BASIC switched out,
; BIOS in) and that page-3 RAM is still reachable: stamp SUB_PING with the
; page-1 tag and return.
sub_p1_ping:
                ld      a,SUB_PING_P1
                ld      (SUB_PING),a
                ret

; --- Page-1 tenants ---------------------------------------------------------
; fp_sqrt is the first non-leaf tenant: it calls back into main-ROM-resident
; code across the CALSLT through the resident ABI imported below. The caller,
; evmc_sqr, does the FACTYP/DE finalization. See docs/spec-basic-subrom-mathpack.md.
;
; Resident-ABI import: the addresses below are generated by
; tools/gen_resident_abi.py from build/basic-reloc.sym on every build, so a
; page-0-low shift cannot leave this ROM calling stale addresses;
; `make subrom-abi-check` re-diffs the shipped sub.rom against a fresh regen.
                include "basic-resident-abi.inc"
; sub/filestmt.asm (page 0, index 19) calls these main routines directly, not
; through p0cb: main's page 1 is mapped under a page-0 tenant and each is a
; page-1 leaf (dev_cmp -> upcase; fch_modes_ptr). They are checked here because
; the p0_ names are forward references in page 0.
    IF p0_dev_cmp < $4000
                db      FILESTMT_DIRECT_DEV_CMP_LEFT_MAIN_PAGE_1__USE_P0CB
    ENDIF
    IF p0_upcase < $4000
                db      FILESTMT_DIRECT_DEV_CMP_CALLS_UPCASE_BELOW_4000__USE_P0CB
    ENDIF
    IF p0_fch_modes_ptr < $4000
                db      FILESTMT_DIRECT_FCH_MODES_PTR_LEFT_MAIN_PAGE_1__USE_P0CB
    ENDIF

                include "mathwrap.asm"          ; the nine math entries save / restore their scratch
                include "fp_sqrt.asm"

; fp_atan (docs/spec-basic-mathpack-slice2.md §11): reuses the resident-ABI
; import above (its callees are a subset of fp_sqrt's) and math-coeffs.inc's
; generated FPNUM constant records.
; Evidence: tools/gen_math_coeffs.py.
                include "math-coeffs.inc"
                include "fp_atan.asm"

; fp_exp + fp_log (docs/spec-basic-mathpack-slice2.md §12): both reuse
; fp_atan.asm's fat_copy18/fp_poly_horner and fp_exp.asm's fexp_tbl18addr
; directly (same assembly unit). math-coeffs.inc supplies EXP_COEF/LOG_COEF/
; EXP_RC/EXP_C1/EXP_C2/LN10_C1/LN10_C2/POW8_TBL/EXP_TCOR/LNK_TBL/NEGLNK_TBL/LOG_BP.
                include "fp_exp.asm"
                include "fp_log.asm"

; fp_pow (docs/spec-basic-mathpack-slice2.md §13): reuses fp_sqrt.asm's record
; copy and cpy_* entries and, for its fractional path, calls fp_exp/fp_log
; directly (same assembly unit), with no nested subrom_call. Needs no
; math-coeffs.inc constants of its own.
                include "fp_pow.asm"

; fp_sin / fp_cos / fp_tan (docs/spec-basic-mathpack-slice2.md §14): one body
; file sharing sn_kernel. Reuses fp_atan.asm's fat_copy18/fp_poly_horner and
; math-coeffs.inc's SIN_COEF/COS_COEF/INV_TWO_PI/HALF_PI records.
                include "fp_sin.asm"

; fp_rnd (docs/spec-basic-mathpack-slice2.md §15): reuses fsc_pack_arga from
; fp_sin.asm for its zero-safe FAC pack tail. Needs no fat_copy18/fp_poly_horner
; and no math-coeffs.inc record (its A/C constants are local data), and calls no
; resident fp op. Imports only dig15_iszero and arga_pack_fac from the ABI.
                include "fp_rnd.asm"

; DEFtype (index 10, sub/deftype.asm): a pure parse + DEFTBL fill, its letter
; test inline (the page-0 is_letter / upcase are unmapped here).
                include "deftype.asm"
; LOF's 32-bit size -> ARGA (index 13, sub/lofu32.asm). Self-contained: its only
; callees are its own.
                include "lofu32.asm"

; scan_stmt_end (index 11, sub/errtrap.asm; docs/spec-basic-error-handling-s2b-packet.md §5.5):
; RESUME NEXT's statement advance. A
; pure leaf (no resident-ABI import); arguments and result go through RAM
; (SSE_IN/SSE_OUT/SSE_EOL).
                include "errtrap.asm"

; FAT12 primitive/sector layer (index 12, sub/fatprim.asm; docs/spec-evict-diskfile-cluster.md
; §11): a pure RAM+BIOS
; (CALSLT) leaf, no resident-ABI import.
                include "fatprim.asm"

; play_parse_tenant (docs/spec-basic-audio-play-slice2a.md). A pure RAM leaf: reads
; the marshalled per-voice MML (ptr,len) from the VCBs + AUDIO_VMASK, parses each
; string into its VOICxQ ring buffer, sets MUSICF last. No resident-ABI import;
; its note->period table + tempo->frame math are self-contained page-1 data.
                include "playparse.asm"

; lineedit_tenant (numbered-line editor TXTTAB-memmove engine, index 15,
; sub/lineedit.asm; docs/spec-eviction-g4-space.md §4). Needs the resident-ABI
; import: it calls vars_reset directly (page-0 low region, resident).
                include "lineedit.asm"

; casmatch_tenant (cassette name-match/data-skip engine, index 16,
; sub/casmatch.asm; docs/spec-eviction-g5-space.md). A pure RAM+BIOS leaf, no
; resident-ABI import.
                include "casmatch.asm"
; Startup header (index 17, sub/title.asm): a pure BIOS leaf (INITXT/CHPUT), no
; resident-ABI import, no marshalling.
                include "title.asm"

; 8.3-FCB-name builder (index 18, sub/fcbname.asm; docs/spec-basic-interrupt-
; traps.md §10.4). A pure RAM leaf with an inlined upcase clone, no resident-ABI
; import; marshals HL/CF through BN_PTR/BN_STAT.
                include "fcbname.asm"

; CIRCLE-parse co-routine (index 19, sub/circleparse.asm;
; docs/spec-circle-coroutine-space.md). Needs the resident-ABI float imports
; (fp_add/sub/mul/div/cmp, dig15_iszero, widen_uint_to, flt_to_int16, all
; low-region, as for fp_sqrt). Bounces eval/parse_coord back to ex_circle.
                include "circleparse.asm"

; BLOAD verb body (index 20, sub/bload.asm; docs/spec-traps-t3-key.md §7.6):
; device dispatch, the cassette load loop and a disk file's 8.3 name. The disk
; load is disk.rom's (hk_dpbload); build_83_name (fcbname.asm) is still a
; page-1 callee.
                include "bload.asm"

; SAVE-family tape write engines (index 21, sub/save.asm): BSAVE "CAS:" and the
; shared cassette tokenised writer (docs/decision-fund-time-and-t5.md). The
; disk engines are disk.rom's. The PARSE stays resident (it uses `eval`), so only
; SV_OP/SV_STAT ride.
                include "save.asm"

; Error-message host (index 22, sub/errmsg.asm; docs/spec-basic-msgsub.md): the
; ERR codes that are never raised but must still print, plus the out-of-table
; fallback for every other code main routes here. Page 1 because CHPUT is
; page-0 BIOS and main's own printer (print_string/print_msg, main page 1) is
; unreachable from either island. A pure RAM+BIOS leaf with no sub-local
; callees, so its position here is free.
                include "errmsg.asm"

; ASCII line-number scanner (index 23, sub/lineno.asm;
; docs/spec-rom-region-evict-lineno.md). Calls nothing at all, so it would be
; legal on page 0 too. Marshals BC/HL through PLN_NUM/PLN_PTR.
                include "lineno.asm"
                include "punum.asm"
; readline_tenant (index 25, sub/readline.asm): the screen editor's line reader.
; The keyboard loop, the cursor keys and the VRAM read of the logical line under
; the cursor live here.
                include "readline.asm"
; cursor_tenant (index 26, sub/cursor.asm): the block cursor while the line
; editor waits in CHGET.
                include "cursor.asm"
; Indexes 29-31 (grpprt, edctrl, frelive). Their callees are main-LOW (rl_vpeek /
; rl_vpoke / rl_lastrow, basic-resident-abi.inc above), work-area RAM and BIOS,
; all visible from this island.
                include "sub/grpprt.asm"
                include "sub/edctrl.asm"
                include "sub/frelive.asm"

; --- p1cb: the call back into MAIN from this page ---------------------------
; Twin of page 0's p0cb, for a PAGE-1 tenant. While one runs, main's page 0 (the
; BIOS, the low region, $0038) is mapped and main's PAGE 1 is not -- this ROM is
; there. The p0_* targets (basic-resident-abi.inc's p0cb class) sit in BOTH main
; pages, so a call back must map main's page 1 for its duration.
; Not CALSLT (as disk.rom's calbak uses): C-BIOS's CALSLT switches only the page
; the TARGET address is in. A low-region target (stmt_error, chrgtr, ... < $4000)
; would map page 0 -- already main's -- and run with THIS ROM still in page 1, so
; whatever it calls in main page 1 would execute sub-ROM bytes. p1cb maps page 1
; whatever the target, through the BIOS's RAM primitive CLPRIM ($F38C, the one
; CALSLT jumps to and p0cb uses), so the contract is p0cb's:
;   in   IX = a main address, either page; A, F, BC, DE, HL = the callee's inputs
;        (AF crosses through AF': ex af,af' here, ex af,af' in CLPRIM)
;   out  the callee's A, F, BC, DE, HL; IX = whatever the callee left; AF'
;        clobbered; IY and BC' / DE' / HL' untouched. A callee that RAISES never
;        returns (raise_error resets SP and runs main's error path with main's
;        page 1 -- and page 0 -- already mapped; slot 3's secondary register is
;        left with this ROM in page 1, harmless while the primary says slot 0).
;   interrupts: unchanged both ways (CLPRIM has no di / ei). An interrupt while
;        the callee runs takes main's $0038 with main in both pages; one while
;        THIS page runs takes main's $0038 too, and htimi_guard maps main's page 1
;        for PLAY / the traps.
;   stack: 6 B for the call (its call, the old $A8, clprim's call).
; Main is slot 0, unexpanded on both repack machines, so "page 1 := main" is
; clearing bits 2-3 of the primary register (htimi_guard's invariant too).
p1cb:
                ex      af,af'              ; the caller's AF -> AF' (the callee gets it)
                in      a,($A8)
                push    af                  ; the live primary slots: CLPRIM restores them
                and     $F3                 ; page 1 := slot 0, main (page 0 already is)
                jp      CLPRIM              ; ...whose `ret` returns to OUR caller
; ls_tenant (index 32): SAVE / CSAVE / BSAVE / LOAD / CLOAD / BLOAD / RUN <name>,
; and do_tape_prog, the tape program reader they call. Every call back into main
; is p1cb's (above).
                include "sub/loadsave.asm"
                include "sub/tapeprog.asm"
; scr_tenant (index 33): SCREEN / COLOR / WIDTH / KEY, with DELETE / AUTO / RENUM
; behind it, and beep_tenant (index 34): BEEP's body. Calls back into main are
; p1cb's; the shared statement tails are loadsave.asm's ls_*.
                include "sub/scrstmt.asm"
                include "sub/pgmedit.asm"
                include "beep.asm"
                include "paintbios.asm"         ; PNTINI / SCANR / SCANL
                include "loadwalk.asm"          ; LOAD's line walk

; --- pad page 1 to the 32 KB ($8000) end -----------------------------------
; Page-1 free space is $8000 - __MEAS_SUB_P1_END, read by tools/check_sub_walls.py
; as a step of `make basic-reloc`.
__MEAS_SUB_P1_END:
                ds      $8000 - $, $FF
