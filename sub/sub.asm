; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — sub.asm
; ===========================================================================
; The virtual zerobas machine's built-in MSX2-style sub-ROM: a standalone 32 KB
; ROM spanning BOTH pages of an internal expanded subslot (slot 3-2 on the
; merged/main machine; RAM stays 3-0, disk stays 3-1). It ships as a plain
; `.rom` like disk.rom — no C-BIOS interaction, no IPS splice, no relocation of
; stock code, so the output firewall (0 C-BIOS-leak bytes) is trivially clean.
; See docs/spec-basic-subrom.md and sub/PROVENANCE.md.
;
; The ROM is a container of "tenants": routines the main ROM
; moved out to save room, each reached through subrom_call (basic/subromcall.asm)
; by an index into an append-only table of `jp` rows (sub_p0_table at $0040 in
; page 0, sub_p1_table at $4010 in page 1). Each tenant is its own source file,
; included in the page it runs in:
;   page 0: tkfloat, basic/tokenise.inc, detok, arrays, strheap, printusing,
;           graphics, readdata, lrsetst, deffn, keystr, sub2/filestmt, plus the
;           sub-local keyword table the detokeniser reads;
;   page 1: the math functions (mathwrap and the fp_* files), deftype, lofu32,
;           errtrap, fatprim, playparse, lineedit, casmatch, title, fcbname,
;           circleparse, bload, save, errmsg, lineno, punum, readline, cursor,
;           the sub2/ files (grpprt, edctrl, frelive, loadsave, tapeprog,
;           scrstmt, pgmedit), beep, paintbios and loadwalk.
; Besides the tenants this file holds the page-0 interrupt entry (sub_isr), the
; two call-backs into the main ROM (p0cb, p1cb), a boot-gate PING in each page, an
; interrupt self-test tenant, and the pads that fill both pages to the 32 KB end.
;
; TWO OPPOSITE ISLANDS (spec §3b). CALSLT switches only the called page, so:
;   * PAGE 0 ($0000-$3FFF) — while a page-0 tenant runs, slot-0 page 1 (main
;     BASIC) stays visible but the BIOS/low-region/ISR are switched out; run
;     under DI. The "ZB" signature lives here at $0000.
;   * PAGE 1 ($4000-$7FFF) — while a page-1 tenant runs, the BIOS is visible but
;     main BASIC is switched out; may EI. Deliberately NOT an "AB" header at
;     $4000 (the cartridge/disk boot scan checks $4000 for 'A'/'B'; a passive
;     sub-ROM must not be CALSLTed as a cartridge — D-7).
; Pages 2/3 (program RAM, sysvars) stay visible from either page, so the PINGs
; can write their page tag to SUB_PING in RAM from both sides.
;
; CLEAN-ROOM: every byte here is own-design. Discovery convention (sub-ROMs
; carry `CD`, cartridges `AB`; EXBRSA $FAF8 records the sub-ROM slot) is from the
; MSX2 Technical Handbook / MSX Assembly Page (allowed). Nothing is derived from
; any stock ROM's code. See sub/PROVENANCE.md.
; ===========================================================================

                include "equates.inc"

; Shared RAM-cell addresses (TKPOS/TKDIG/TKPC/TKSRCSAVE/... used by tkfloat.asm),
; from the SAME sysvars.inc the merged main ROM uses, so a sub-ROM tenant's RAM
; scratch is byte-address-identical to the main ROM's — no marshalling translation.
; sysvars.inc is pure equates (emits no bytes), so it does not perturb this ROM's
; $0000-based layout.
;
; This file used to also define `ROM_BASE equ $2812` here, because sysvars.inc and
; the 20 other shared basic/*.inc files it pulls in carried `IF ROM_BASE` gates that
; had to be evaluated on THIS side too. Those gates are gone (RETIRE THE LEAN 16 KB
; CART S3, docs/spec-lean-retire-s3-gates.md §2.1) and nothing here reads the symbol
; any more. SUB_BUILD stays — it gates body .inc files that genuinely differ by side.
SUB_BUILD       equ     1   ; shared body .inc files that differ by side test this
DISK_BUILD      equ     0   ; D-FATENG: 1 only in disk.rom, where DSKIO is LOCAL
                include "basic/sysvars.inc"

; ===========================================================================
; PAGE 0 — $0000-$3FFF (the callable-from-main region; `CD` signature)
; ===========================================================================
                org     $0000

; --- Sub-ROM signature: zerobas's OWN marker (D-SUBSIG) ---------------------
; `ZB` at $0000. It used to be `CD`, the MSX2 SUB-ROM's published ID -- but this
; ROM is zerobas's own invention, and on an MSX2 C-BIOS scans every subslot for
; `CD` and takes the FIRST: ours in a lower subslot would capture EXBRSA and
; break EXTROM (scratchpad/subrom_arch_report.md). Joost, 2026-10-11: own ID,
; `ZB`. Not `AB` either (the BIOS would run it as a cartridge). init_ext_roms
; RDSLT-checks $0000/$0001 for 'Z'/'B' to discover and record our slot.
                db      "ZB"                    ; $0000: zerobas sub-ROM marker
                dw      0                        ; $0002: INIT entry — none (passive
                                                 ;        callee, no boot CALSLT, D-7)
                dw      0                        ; $0004: reserved
                dw      0                        ; $0006: reserved
                dw      0,0,0,0                  ; $0008-$000F: reserved (RST area,
                                                 ;   unused — tenants run under DI)

; --- the page-0 interrupt entry: $0038 -> sub_isr (here, $0010) ----------------
; While a page-0 tenant runs EI, an IRQ lands on THIS ROM's $0038. sub_isr maps main's
; page 0 back through the BIOS's own RAM inter-slot primitive CLPRIM ($F38C, via p0cb
; below -- the published mechanism every MSX keeps at $F380-$F399), runs the real ISR
; there (sub_isr_main, basic/islands.asm: `call $0038 / di / ret` -- the DI makes CLPRIM
; switch this ROM back with interrupts OFF, docs/spec-basic-subrom-trampoline.md §1.4a),
; puts slot 3's secondary register back as the interrupt found it (CLPRIM restores only
; the primary; a hook that ENASLTs without undoing it would otherwise leave the tenant in
; the wrong subslot), and RETIs. AF' is saved: p0cb / CLPRIM carry values in it, and
; p0cb's own caller can hold live AF' with interrupts on.
; D-SCANRSAVE (2026-11-20; Joost: "measure how reference does it ram-wise and match"): the reference
; keeps PAINT / CIRCLE / SCANR scratch at $F92D-$F958 (CSAVEA / CSAVEM at $F942 / $F944), so the
; 36-byte RAM stub that sat there is gone.
; Adversarially reviewed before it was written (2026-11-20): enter CLPRIM by `jp`
; (p0cb), save AF' / IX, keep the $FFFF restore. HOST ASSUMPTIONS, unchanged from the
; stub: main is primary slot 0, unexpanded; page 3 is slot 3 (so $FFFF is slot 3's).
; ⚠️ The RST addresses $10 / $18 / $20 / $28 / $30 land INSIDE this handler now (they
; landed on $FF pad before). Tenants run under DI and call no RST; a stray RST was a
; bug either way. sub_isr_main's address comes from the generated resident ABI
; (tools/gen_resident_abi.py), regenerated with every build.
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

; --- Page-0 entry table (append-only jp table; base $0040, §3c/D-5) --------
; IX = SUBROM_ENTRY_BASE_P0 + 3*index dispatches here. Index 0 = the S2a PING.
; Future page-0 tenants append below and never move an existing entry, so a
; main-ROM stub hard-codes only its index. The base is $0040, not $0010: past the
; fixed $0038 vector (see above), and a round number so `base + 3*index` is
; checkable by hand -- index 8 = $0058, index 12 = $0064. $003B..$003F is dead
; pad; $0010..$0037 holds the interrupt handler sub_isr (D-SCANRSAVE, above).
;
; TWO ASSERTS, and they guard different things.
;
;  * the BASE assert is new with D-P0BASE: it is what stops the base being set
;    back below the vector, the only remaining way to re-create the collision
;    this layout exists to remove. Nothing checked that before.
;  * the DRIFT assert is the one the table has always carried -- the header above
;    must not push the table off its published base, because every main-ROM stub
;    computes the entry address from that base and NOTHING cross-checks the two
;    `equ` mirrors (sub/equates.inc and basic/sysvars.inc).
;
; ⚠️ THE DRIFT ASSERT IS `>`, NOT `-`, AND THAT IS LOAD-BEARING. It used to read
; `IF $ - SUBROM_ENTRY_BASE_P0` because the table began immediately after the
; 16-byte header, so `$` was either exactly the base or wrong. There is a `ds`
; pad in front of it now, and a pad FORCES `$` to the base -- which would make an
; equality test true by construction and the assert vacuous
; (docs/spec-rom-region-p0base.md §5.2 K2: the knife that found this was aimed at
; something else). `>` still judges: it is what a header growing past $0040 trips,
; and it fires before the `ds` is asked for a negative count.
    IF SUBROM_ENTRY_BASE_P0 <= $003A
                db      SUB_P0_BASE_BELOW_0038_VECTOR__TABLE_WOULD_CLOBBER_IT
    ENDIF
    IF $ > SUBROM_ENTRY_BASE_P0
                db      SUB_P0_HEADER_OVERRAN_ITS_BASE__TABLE_WOULD_DRIFT
    ENDIF
                ds      SUBROM_ENTRY_BASE_P0 - $, $FF   ; $003B..$003F: dead pad
sub_p0_table:
                jp      sub_p0_ping             ; index 0 (SUBROM_IDX_PING)
                jp      tokenise_ei             ; index 1 (SUBROM_IDX_TOKENISE): the WHOLE
                                                ;   tokeniser (wave 2). The tk_float crunch
                                                ;   is no longer a dispatch entry — it is an
                                                ;   in-slot `jp tk_float` from tk_loop.
                jp      dtk_tenant              ; index 2 (SUBROM_IDX_DETOK): the LIST /
                                                ;   ASCII-SAVE detokeniser core (wave 3);
                                                ;   fills DETOKBUF, resident side drains it.
                jp      sub_int_selftest        ; index 3 (SUBROM_IDX_INTTEST): the interrupt
                                                ;   self-test — runs EI, verifies the $0038
                                                ;   trampoline serviced the timer (JIFFY++).
                jp      ary_engine              ; index 4 (SUBROM_IDX_ARY): the numeric-array
                                                ;   engine (arrays slice-1 SPLIT design,
                                                ;   docs/spec-basic-arrays.md §10) — a
                                                ;   pure-RAM leaf (descriptor walk, offset
                                                ;   arithmetic, alloc, bound checks). Main-ROM
                                                ;   stub is basic/arrays.asm `ary_engine_call`.
                jp      strheap_engine          ; index 5 (SUBROM_IDX_STRHEAP): the string
                                                ;   heap engine (arrays slice-4a, docs/spec-
                                                ;   basic-arrays-slice4a-string-heap.md §9) —
                                                ;   heap_alloc + GC compaction, a pure-RAM
                                                ;   leaf. Main-ROM stubs are basic/str-
                                                ;   engine.asm `call_strheap` + one SH_*
                                                ;   wrapper per op (op 0 ALLOC has none
                                                ;   any more -- D-SEEDPROSE).
                jp      pu_tofield_tenant       ; index 6 (SUBROM_IDX_PU_TOFIELD): PRINT USING
                                                ;   format scanner — emit leading literals +
                                                ;   identify the next field (docs/spec-evict-
                                                ;   printusing.md). Main stub basic/printusing.asm.
                jp      pu_tail_tenant          ; index 7 (SUBROM_IDX_PU_TAIL): PRINT USING
                                                ;   trailing-literal emitter. Both are pure
                                                ;   PU_*-RAM+pchar leaves; render into DETOKBUF.
                jp      graphics_tenant         ; index 8 (SUBROM_IDX_GRAPHICS): the SCREEN-2
                                                ;   geometry engine's page-0 island (graphics
                                                ;   arc). GFX_OP-selector dispatched (G2):
                                                ;   0=floor self-test (G1) 1=PSET/PRESET plot
                                                ;   2=POINT read. docs/spec-basic-graphics-g2.md.
                ret                             ; index 9: RETIRED (D-KWIDXCARVE, 2026-11-11).
                nop                             ;   It was deftype_tenant, now page-1 index
                nop                             ;   10 (SUBROM_IDX_DEFTYPE): page 0 needed
                                                ;   the room for SAVE ,A's keyword index.
                                                ;   The row keeps its 3 B so 10.. stay put.
                jp      readdata_tenant         ; index 10 (SUBROM_IDX_READVAL): the READ/DATA
                                                ;   value engine (sub/readdata.asm) -- carved
                                                ;   out to fund G7 sprites. Result rides back
                                                ;   in RDV_ST/RDV_VAL (registers cannot);
                                                ;   D-READVAR added the RDV_MODE INPUT cell
                                                ;   (numeric int16 / raw span -> STRSCR) and a
                                                ;   third RDV_ST value, 2 = not a number.
                                                ;   docs/spec-eviction-g7-space.md,
                                                ;   docs/spec-basic-readvar.md.
                ret                             ; index 11: RETIRED. It was BEEP's body
                nop                             ;   (sub/beep.asm), which moved to
                nop                             ;   zerobas-sub2 page 0 (SUB2_IDX_BEEP)
                                                ;   to fund D-TOKOVF's crunch bound. The
                                                ;   row keeps its 3 B so 12.. stay put.
                ret                             ; index 12: RETIRED (D-FLDDESC,
                nop                             ;   2026-10-17). It was the FIELDed-
                nop                             ;   variable READ hook's pure-RAM half
                                                ;   (sub/fldlook.asm, SUBROM_IDX_FLDLOOK,
                                                ;   carved out of basic/field.asm to fund
                                                ;   D-CLP). A FIELDed variable's own
                                                ;   descriptor points at its record now,
                                                ;   so a read is an ordinary variable
                                                ;   read. The row keeps its 3 B so 13..
                                                ;   stay put.
                jp      lrset_store_tenant      ; index 13 (SUBROM_IDX_LRSETST): the
                                                ;   LSET/RSET record-field STORE
                                                ;   (sub/lrsetst.asm) -- carved out of
                                                ;   basic/field.asm to fund D-FLDARY.
                                                ;   No args, no result: every input is
                                                ;   already a RAM cell (LRSET_DEST/W/
                                                ;   JUST, STRPTR).
                                                ; ⚠️ 14 rows = $0040..$0069. This is the
                                                ;   FIRST index past the old $0038
                                                ;   ceiling: the table grew up into the
                                                ;   fixed vector until D-P0BASE moved
                                                ;   the base above it, and index 12's
                                                ;   note ("INDEX 13 IS FREE and the
                                                ;   table has no cap") is now cashed.

                jp      deffn_tenant            ; index 14 (SUBROM_IDX_DEFFN): DEF FN's
                                                ;   PARSE (sub/deffn.asm) -- D-DEFFNEV.
                                                ;   A CALSLT is not resumable, so this is
                                                ;   re-entered once per bounce and recovers
                                                ;   its phase from L.

                jp      pu_sign_tenant          ; index 15 (SUBROM_IDX_PUSIGN): PRINT
                                                ;   USING's `+`/`-` sign placement
                                                ;   (D-PUSIGN, docs/spec-basic-pufloat.md).
                                                ;   Pure RAM -- NUMBUF in, NUMBUF out,
                                                ;   the new length in A -- so it meets the
                                                ;   page-0 closure rule with nothing to
                                                ;   marshal.
                jp      pu_emit_tenant          ; index 16 (SUBROM_IDX_PUEMIT): PRINT
                                                ;   USING's numeric pad+emit, built
                                                ;   into DETOKBUF for the resident
                                                ;   stub to drain (D-PUEMIT). Evicted
                                                ;   to buy back main page 1.
                ret                             ; index 17: RETIRED (D-KWIDX2CARVE, 2026-11-12).
                nop                             ;   It was lofu32_tenant, now page-1 index
                nop                             ;   13 (SUBROM_IDX_LOFU32): page 0 needed
                                                ;   the room. The row keeps its 3 B so 18..
                                                ;   stay put.
                jp      keystr_tenant           ; index 18 (SUBROM_IDX_KEYSTR): KEY
                                                ;   n,"str" / KEY LIST / the ten
                                                ;   measured defaults at cold boot
                                                ;   (D-KEYSTR). RAM in, RAM out;
                                                ;   pchar/print_crlf are page 1.
                jp      file_tenant             ; index 19 (SUBROM_IDX_FILESTMT): OPEN /
                                                ;   CLOSE / MERGE / MAXFILES by token
                                                ;   (sub2/filestmt.asm, D-P0CB slice
                                                ;   C1), main's ex_file. Calls main
                                                ;   back through p0cb (below). From
                                                ;   zerobas-sub2's page-0 index 3 with
                                                ;   D-SUB2RETIRE step 2e, 2026-11-04.


; --- Page-0 PING (S2a boot-gate tenant) -----------------------------------
; Proves a CALSLT to SUBROM_ENTRY_BASE_P0 mapped slot 3-2 into PAGE 0 and that
; page-3 RAM is reachable from there: stamp SUB_PING with the page-0 tag and
; return. The distinct tag ($C0 vs the page-1 $C1) is what proves page-correct
; mapping — the two pings live in different pages of the same subslot, so only a
; page-selective CALSLT reaches each.
;
; Its address is immaterial -- it is reached only through its own `jp` row in the
; table above. (It used to carry a note explaining why it sat AFTER the $0038
; vector; the table sits after the vector now too, so the note said nothing.)
sub_p0_ping:
                ld      a,SUB_PING_P0
                ld      (SUB_PING),a
                ret


; --- Interrupt self-test tenant (index 3; the subrom-inttest gate) ---------
; A standing self-check that this page-0 island is interrupt-live. Entered under DI
; by CALSLT (spec §2.2 opt-in = EI after entry, DI before ret): read JIFFY, EI, spin
; well past one 50/60 Hz frame (~1.7 M cycles), DI, store the JIFFY delta in
; SUB_INT_DELTA. With the trampoline installed the timer ISR runs through the
; sub-ROM $0038 -> RAM stub, so the delta is >= 1; with it absent (or if the tenant
; stayed DI) it is 0. A byte delta suffices (~24-28 ticks < 256).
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
; WAVE 2 (index 1 = tokenise): the WHOLE tokeniser body, evicted from the repack
; main ROM's basic/interp.asm and reunited here with the wave-1 tk_float literal
; crunch. It is pure buffer computation over page-2/3 RAM — no BIOS / low-region /
; ISR touch (leaf-audit, spec §3) — so it is a valid page-0 tenant run under DI.
; Its only non-RAM callees are pure leaves co-resident in this page:
;   * upcase / cmp16_bits / neg_de  — clones in tkfloat.asm (below).
;   * is_letter                     — clone right below (the tokeniser's
;                                     identifier path; not needed by the crunch).
;                                     ⚠️ is_ident_cont USED to be cloned beside
;                                     it and is gone — D-CNAME's CALL device-name
;                                     range test was its last caller sub-side
;                                     (docs/spec-basic-cname.md §3.1).
;   * tk_float                      — the wave-1 crunch, now reached by an ordinary
;                                     in-slot `jp tk_float` from tk_loop (wave 1's
;                                     per-literal CALSLT + disposition protocol were
;                                     reverted, spec §5).
;   * kwtable                       — a byte-identical DUPLICATE of the resident
;                                     repack copy (§4: the resident copy stays for
;                                     LIST/detok, which is I/O-bound and can't go
;                                     sub-side; a page-0 tenant can't see the
;                                     main-ROM low region either, so it needs its
;                                     own copy). Same kwtable.inc + same org
;                                     gating -> the two images can't drift.
                include "tkfloat.asm"
; --- tokenise_ei (D-TYPEBLIND, 2026-09-26): the tokeniser with interrupts LIVE -
; subrom_call runs every page-0 tenant under DI, and tokenising a typed line is
; long enough to matter: ~0.25 s for a 38-character line, during which no
; interrupt ran, so the keyboard was not scanned and keys pressed in that window
; were LOST (`PRINT 5` typed right after the line arrived as `NT 5`, `RUN` as
; `RRUN`; the VG-8020, which tokenises with interrupts on, lost nothing --
; scratchpad/typeblind_probe.py). The sub-ROM owns its page-0 $0038 trampoline
; (sub_isr, through CLPRIM since D-SCANRSAVE), which is what lets beep and the graphics tenants run with
; `ei`; the tokeniser uses no alternate registers and no SP tricks, and the
; real ISR saves what it touches. It RETURNS under DI, as every tenant did: the
; CALSLT slot restore that follows must stay atomic. `di` sets no flags, so the
; tokeniser's results reach the caller unchanged.
tokenise_ei:
                ei
                call    tokenise
                di
                ret
                include "basic/tokenise.inc"

; WAVE 3 (index 2 = detok): the LIST / ASCII-SAVE detokeniser core, evicted from
; the repack main ROM's basic/list.asm. Re-binds pchar/print_string/div10 to
; DETOKBUF appends and shares the co-located kwtable with the tokeniser above (so
; the resident kwtable is dropped). Its resident stub is basic/list.asm `detok`.
                include "detok.asm"

; ARRAYS SLICE-1 SPLIT (index 4 = ary_engine): the numeric-array engine
; (docs/spec-basic-arrays.md §10), moved whole into the sub-ROM because it
; overran the repack ROM by ~284 B as a monolithic main-ROM feature. Pure-RAM
; leaf: no BIOS / low-region / main-ROM-resident touch (leaf-audit, §10.1) —
; calls nothing outside this file. Its own header has the full rationale.
                include "arrays.asm"

; ARRAYS SLICE-4a (index 5 = strheap_engine): the string heap engine (docs/
; spec-basic-arrays-slice4a-string-heap.md), a sibling pure-RAM leaf sharing
; this page with the array engine above (co-resident, so aeng_copy_str/
; ary_alloc can call its heap_alloc/strheap_gc entry points directly, no
; CALSLT). Its own header has the full rationale.
                include "strheap.asm"

; PRINT USING format scanners (index 6/7 = pu_tofield_tenant / pu_tail_tenant):
; the two pure PU_*-RAM+pchar leaves evicted from basic/printusing.asm to free
; page-1 window space (docs/spec-evict-printusing.md). Reuses detok.asm's
; sub-local pchar (DETOKBUF append), included above — so this must follow it.
                include "printusing.asm"

; GRAPHICS ARC SLICE G1 (index 8 = graphics_selftest): the SCREEN-2 geometry
; engine's page-0 island — the VDP direct-port I/O floor + its interrupt-under-
; draw self-test (docs/spec-basic-graphics-g1.md). Self-contained: touches only
; the VDP ports + page-3 RAM result cells, calls nothing else in this file.
                include "graphics.asm"
; --- READ/DATA value engine (G7 eviction, docs/spec-eviction-g7-space.md) ---
; The largest of the three carves that fund G7's resident half. Its body is the
; shared basic/readdata-body.inc, and it brings page 0 its own tok_skip copy
; (basic/tokskip-body.inc).
                include "readdata.asm"
; --- (BEEP's body, sub/beep.asm, lived here until D-TOKOVF moved it to
; zerobas-sub2 page 0 -- sub2/sub2.asm. Its 71 B fund the crunch bound. It is
; this ROM's page 1 since D-SUB2RETIRE step 2d; sub2 itself is retired, 2f.)
; --- (the FIELDed-variable READ hook, sub/fldlook.asm -- the D-CLP funding
; carve -- lived here until D-FLDDESC, 2026-10-17: with no field table there is
; nothing to look up; a FIELDed variable's descriptor points into its record.)
; --- LSET/RSET record-field STORE (D-FLDARY funding carve, docs/spec-basic-
; fldary.md §6.4). The other pure RAM leaf of the same FIELD layer: the resident
; side has already resolved the destination (since D-FLDDESC always the
; target's own body -- for a FIELDed variable that IS its slice of the record),
; so this side only space-fills it and copies the value in. No shared .inc -- there is no
; resident twin of this shape any more; pu_deref_body, its one low-region
; callee, is inlined here in 5 B.
                include "lrsetst.asm"
                include "deffn.asm"
; --- KEY n,"str" / KEY LIST / function-key defaults (D-KEYSTR) ----------------
                include "keystr.asm"

; --- p0cb (D-SUB2RETIRE step 2e, 2026-11-04): the call back into MAIN from this
; page -- zerobas-sub2's p0cb (sub2/p0cb.asm, deleted with that ROM by step 2f;
; docs/spec-sub2-p0cb.md §2), the same bytes, for the first page-0 tenant of THIS ROM that calls main. While a
; page-0 tenant runs, main's page 0 (the BIOS, the low region, $0038) is switched
; out -- this ROM is there -- and only main's page 1 stays mapped. p0cb maps
; main's page 0 back for one call, through the BIOS's RAM primitive CLPRIM
; ($F38C; no new RAM, Joost 2026-10-21), so its contract is sub2's exactly:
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
; Main is slot 0, unexpanded on both repack machines, so "page 0 := main" is
; clearing bits 0-1 of the primary register. Sited HERE (after keystr, before
; the tenant that uses it) because page 0 is where its callers are; p1cb is the
; page-1 twin (below, in page 1).
p0cb:
                ex      af,af'              ; the caller's AF -> AF' (the callee gets it)
                in      a,($A8)
                push    af                  ; the live primary slots: CLPRIM restores them
                and     $FC                 ; page 0 := slot 0, main
                jp      CLPRIM              ; ...whose `ret` returns to OUR caller
; --- OPEN / CLOSE / MERGE / MAXFILES (index 19, D-SUB2RETIRE step 2e) ---------
                include "sub2/filestmt.asm"

; --- sub-local is_letter (byte-identical own-design clone) ------------------
; The resident copy stays in the main ROM (basic/interp.asm) for the rest of the
; interpreter; a page-0 tenant can't reach it, so the tokeniser's identifier path
; uses this co-located clone (no upcase call since D-TRAPCOST round 3).
;
; ⚠️ THE is_ident_cont CLONE THAT USED TO SIT HERE IS GONE, AND THE DEAD-CODE
; GATE IS WHY (D-CNAME §3.1, docs/spec-basic-cname.md). basic/vars.asm is NOT
; included by this file, so basic/tokenise.inc's tcn_name was the clone's ONLY
; caller anywhere sub-side; D-CNAME's range test replaced that call, which
; orphaned 16 bytes, and `make basic-reloc`'s hard dead-code gate (0 dead, both
; builds) fails the build rather than shipping them. The deletion was FORCED by
; measurement, not argued -- knife K6 restores the clone with no caller and the
; build is what goes red.
;
; is_letter itself keeps a caller (basic/tokenise.inc tk_notkw), which is why it
; survives the same edit. The main ROM's own is_ident_cont (basic/vars.asm) keeps
; all three of its callers and is untouched.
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

; --- sub-local keyword table (duplicate of the resident repack copy, §4) -----
; Assembled from the SAME basic/kwtable.inc as the
; resident repack copy, so the two are byte-identical by construction; the reloc
; build's byte-identity assert (tools/check_reloc.py) is the standing guard.
                include "basic/kwtable.inc"
                include "basic/kwidx.inc"   ; D-KWIDX: detok_kw's reverse index, generated (tools/gen_kwidx.py)

; --- pad page 0 to the $4000 boundary --------------------------------------
; __MEAS_SUB_P0_END is a ZERO-BYTE measurement label: page-0 free space is
; $4000 - __MEAS_SUB_P0_END, read out of build/sub.sym by
; tools/check_sub_walls.py on every `make basic-reloc` (docs/spec-subwall-
; readout.md). It is the sub-ROM twin of basic/'s __MEAS_LOW_END /
; __MEAS_PAGE1_END, and it lands here because for the sub ROM's whole life the
; two walls had no gated readout at all: every figure was hand-measured per
; slice, and two of them were wrong -- D-LPTVERB's own `kwtable` entries cost
; 17 B of THIS page while its as-built table recorded "sub sides unchanged".
;
; ⚠️ THE LABEL, NOT A TRAILING-$FF SCAN, IS THE MEASUREMENT. This page pads with
; $FF, not $00, so a byte scan cannot tell pad from content that happens to end
; in $FF and can only ever OVER-report. The checker prints both and treats
; scan < label as proof the .sym and the .rom are from different builds.
__MEAS_SUB_P0_END:
                ds      $4000 - $, $FF

; ===========================================================================
; PAGE 1 — $4000-$7FFF (the BIOS-visible island; NOT an "AB" header)
; ===========================================================================
; $4000 deliberately holds a non-"AB" marker: try_init_slot RDSLT-checks $4000
; for 'A'/'B' on every expanded secondary (including 3-2), and a passive sub-ROM
; must not be picked up as a bootable cartridge (D-7). "S1" = sub-ROM page 1.
                db      "S1"                    ; $4000: page-1 marker (NOT 'A','B')
                dw      0                        ; $4002: reserved
                dw      0                        ; $4004: reserved
                dw      0                        ; $4006: reserved
                dw      0,0,0,0                  ; $4008-$400F: reserved

; --- Page-1 entry table (append-only jp table; base $4010, §3c/D-5) --------
; Mirrors the $4010 disk-DSKIO offset so a page-1 CALSLT looks exactly like the
; disk case the codebase already runs. Index 0 = the S2a PING.
    IF $ - SUBROM_ENTRY_BASE_P1
                db      SUB_P1_TABLE_NOT_AT_4010__HEADER_SIZE_DRIFT
    ENDIF
sub_p1_table:
                jp      sub_p1_ping             ; index 0: round-trip ping
                jp      mw_sqrt                 ; index 1 (SUBROM_IDX_SQR): SQR(x)'s
                                                ;   Heron/Newton body (math-pack slice
                                                ;   1b), migrated from main-ROM page-0
                                                ;   low (docs/spec-basic-subrom-
                                                ;   mathpack.md). Main-ROM stub is
                                                ;   basic/expr.asm `evmc_sqr`.
                jp      mw_atan                 ; index 2 (SUBROM_IDX_ATN): ATN(x)'s
                                                ;   reduction + minimax-polynomial body
                                                ;   (math pack slice 2a, docs/spec-
                                                ;   basic-mathpack-slice2.md §11) -- the
                                                ;   FIRST transcendental tenant. Main-ROM
                                                ;   stub is basic/expr.asm `evmc_atn`.
                jp      mw_exp                  ; index 3 (SUBROM_IDX_EXP): EXP(x)'s
                                                ;   table-assisted range reduction +
                                                ;   minimax-polynomial body (math pack
                                                ;   slice 2b, docs/spec-basic-mathpack-
                                                ;   slice2.md §12). Main-ROM stub is
                                                ;   basic/expr.asm `evmc_exp`.
                jp      mw_log                  ; index 4 (SUBROM_IDX_LOG): LOG(x)'s
                                                ;   split + breakpoint-table reduction +
                                                ;   minimax-polynomial body (math pack
                                                ;   slice 2b, docs/spec-basic-mathpack-
                                                ;   slice2.md §12). Main-ROM stub is
                                                ;   basic/expr.asm `evmc_log`.
                jp      mw_pow                  ; index 5 (SUBROM_IDX_POW): `^`'s
                                                ;   int-path square-and-multiply /
                                                ;   frac-path EXP(y*LOG(x)) body (math
                                                ;   pack slice 2c, docs/spec-basic-
                                                ;   mathpack-slice2.md §13). Main-ROM
                                                ;   stub is basic/float-arith.asm
                                                ;   `combine_pow`.
                jp      mw_sin                  ; index 6 (SUBROM_IDX_SIN): SIN(x)'s
                                                ;   sn_kernel + quadrant-select
                                                ;   (math pack slice 2d, docs/spec-
                                                ;   basic-mathpack-slice2.md §14).
                                                ;   Main-ROM stub is basic/expr.asm
                                                ;   `evmc_sin`.
                jp      mw_cos                  ; index 7 (SUBROM_IDX_COS): COS(x),
                                                ;   same sn_kernel (math pack
                                                ;   slice 2d, §14). Main-ROM stub is
                                                ;   basic/expr.asm `evmc_cos`.
                jp      mw_tan                  ; index 8 (SUBROM_IDX_TAN): TAN(x) =
                                                ;   SIN(x)/COS(x) (math pack slice 2d,
                                                ;   §14). Main-ROM stub is basic/
                                                ;   expr.asm `evmc_tan`.
                jp      mw_rnd                  ; index 9 (SUBROM_IDX_RND): RND(x)'s
                                                ;   14-digit BCD LCG advance (math
                                                ;   pack slice 2e, docs/spec-basic-
                                                ;   mathpack-slice2.md §15). LAST
                                                ;   slice-2 tenant. Main-ROM stub is
                                                ;   basic/expr.asm `evmc_rnd`.
                jp      deftype_tenant          ; index 10 (SUBROM_IDX_DEFTYPE): DEFINT/
                                                ;   DEFSNG/DEFDBL/DEFSTR (sub/deftype.asm),
                                                ;   moved here from page-0 row 9 by
                                                ;   D-KWIDXCARVE (2026-11-11). Row 10 was
                                                ;   format_tenant, CALL FORMAT's
                                                ;   quick format (system area only, 360k /
                                                ;   720k); CALL FORMAT is now disk.rom's
                                                ;   hk_format -- the CF-3300's dialogue and
                                                ;   DSKFMT. The row keeps its 3 B so 11..
                                                ;   stay put.
                jp      scan_stmt_end           ; index 11 (SUBROM_IDX_SCANSTMT):
                                                ;   RESUME NEXT's quote-aware
                                                ;   statement-advance (sub/
                                                ;   errtrap.asm, docs/spec-basic-
                                                ;   error-handling-s2b-packet.md
                                                ;   §5.5) -- a PURE LEAF (playbook
                                                ;   §3A): walks only tokenised
                                                ;   program RAM text, calls
                                                ;   nothing in main. Main-ROM
                                                ;   stub is basic/interp.asm
                                                ;   `ex_resume`'s res_next arm.
                jp      fatprim_tenant          ; index 12 (SUBROM_IDX_FATPRIM):
                                                ;   🗑️ 2026-10-19: one live row
                                                ;   left, 23 (OPEN's FCB header
                                                ;   stamp); the primitive rows are
                                                ;   retired, and their bodies left
                                                ;   with BLOAD's disk load, the
                                                ;   last user (2026-10-19,
                                                ;   disk.rom hk_dpbload). Was:
                                                ;   the FAT12 primitive/sector
                                                ;   layer (docs/spec-evict-
                                                ;   diskfile-cluster.md §11,
                                                ;   Phase 1) -- ONE selector-
                                                ;   dispatched entry (DISKOP_OP
                                                ;   picks the routine) covering
                                                ;   all 15 marshalled
                                                ;   primitives, a pure
                                                ;   RAM+BIOS(CALSLT) leaf like
                                                ;   format_tenant/scan_stmt_end.
                                                ;   Main-ROM stubs are the
                                                ;   resident shims in
                                                ;   basic/fat.asm (repack).
                jp      lofu32_tenant           ; index 13 (SUBROM_IDX_LOFU32): LOF's
                                                ;   32-bit size -> ARGA (D-LOFU32), moved
                                                ;   here from page-0 row 17 by D-KWIDX2CARVE
                                                ;   (2026-11-12). RAM in, RAM out; no callee
                                                ;   outside its own file. (Row 13 was the
                                                ;   dirverb tenant, retired by D-DSKLOCAL.)
                jp      play_parse_tenant       ; index 14 (SUBROM_IDX_PLAY_PARSE):
                                                ;   the audio Slice-2a MML parser
                                                ;   (sub/playparse.asm) -- a pure
                                                ;   RAM leaf turning up to three MML
                                                ;   voice strings into PLAY_OP_*
                                                ;   packet queues (VOICxQ) + MUSICF.
                                                ;   Its main-ROM head is ex_play
                                                ;   (basic/play.asm).
                jp      lineedit_tenant         ; index 15 (SUBROM_IDX_LINEEDIT):
                                                ;   the numbered-line editor's
                                                ;   TXTTAB-memmove engine (docs/
                                                ;   spec-eviction-g4-space.md §4,
                                                ;   carve #2) -- LE_OP-selector
                                                ;   dispatched (0=store/delete via
                                                ;   SL_NUM/SL_TOK, 1=relink-only).
                                                ;   Calls vars_reset (resident-ABI
                                                ;   import). Main-ROM stubs are
                                                ;   basic/program.asm `store_line`/
                                                ;   `relink`.
                jp      casmatch_tenant         ; index 16 (SUBROM_IDX_CASMATCH):
                                                ;   the cassette Tier-3 name-match/
                                                ;   data-skip engine (docs/spec-
                                                ;   eviction-g5-space.md) -- a pure
                                                ;   RAM+BIOS leaf (TAPION/TAPIN +
                                                ;   CAS_WANT*/CAS_HDRNAME/CAS_HDRID/
                                                ;   CAL_BUF/CAL_CNT), no resident-ABI
                                                ;   import. Reports back via
                                                ;   CM_STATUS (subrom_call clears CF
                                                ;   on return, so it can't ride
                                                ;   back directly). Main-ROM stub is
                                                ;   basic/cload.asm `cas_open_match`.
                jp      title_tenant            ; index 17 (SUBROM_IDX_TITLE): the
                                                ;   startup header (show_title +
                                                ;   banner_text). Page-1 because it
                                                ;   calls INITXT/CHPUT. No args, no
                                                ;   result, no RAM state -- the
                                                ;   simplest tenant here. Main-ROM
                                                ;   stub is basic/title.asm
                                                ;   `show_title`, which needs no
                                                ;   absent-sub-ROM error path (no
                                                ;   header printed is a fine
                                                ;   degradation).
                jp      fcbname_tenant          ; index 18 (SUBROM_IDX_FCBNAME): the
                                                ;   disk 8.3-FCB-name builder
                                                ;   (build_83_name), evicted to fund
                                                ;   interrupt-traps T1 (docs/spec-
                                                ;   basic-interrupt-traps.md §10.4).
                                                ;   Page-1 (the page-0 table is full
                                                ;   to the $0038 vector); a pure RAM
                                                ;   leaf with an inlined upcase.
                                                ;   Marshals HL/CF via BN_PTR/BN_STAT.
                                                ;   Main-ROM stub is basic/bload.asm
                                                ;   `build_83_name` (repack branch).
                jp      circleparse_tenant      ; index 19 (SUBROM_IDX_CIRCLEPARSE):
                                                ;   CIRCLE's grammar walk + angle/aspect
                                                ;   float math, evicted as an eval-bounce
                                                ;   co-routine (docs/spec-circle-
                                                ;   coroutine-space.md) to reclaim ~542 B
                                                ;   of resident page-1 for the interrupt-
                                                ;   trap arc. Reaches the low-region float
                                                ;   pack (fp_sqrt pattern); bounces
                                                ;   eval/parse_coord to ex_circle.
                jp      bload_tenant            ; index 20 (SUBROM_IDX_BLOAD): the
                                                ;   BLOAD verb body -- device dispatch,
                                                ;   the cassette load loop and a disk
                                                ;   file's 8.3 name (docs/spec-traps-
                                                ;   t3-key.md §7.6), evicted from main
                                                ;   page 1 to fund interrupt-traps T3.
                                                ;   🏗️ 2026-10-19: the DISK load loop
                                                ;   is disk.rom's hk_dpbload (H_FOPEN,
                                                ;   FOPEN_SEL_BLOAD) -- it was this
                                                ;   tenant's, over fatprim's FAT
                                                ;   engine called sub-locally, and was
                                                ;   that engine's last user. Main-ROM
                                                ;   stub is basic/bload.asm `do_bload`;
                                                ;   the crossing and the ,R handoff
                                                ;   are resident there.
                jp      save_tenant             ; index 21 (SUBROM_IDX_SAVE): the
                                                ;   two TAPE write engines since
                                                ;   2026-10-19 (BSAVE "CAS:", and
                                                ;   SAVE"CAS:" / CSAVE's tokenised
                                                ;   writer); BSAVE / SAVE to disk are
                                                ;   disk.rom's. Was: BLOAD's
                                                ;   MIRROR -- the four SAVE-family WRITE
                                                ;   engines (BSAVE/disk, BSAVE/tape,
                                                ;   SAVE/disk, and the shared cassette
                                                ;   tokenised writer), evicted from main
                                                ;   page 1 to fund `TIME` + interrupt-
                                                ;   traps T5 from one carve (docs/
                                                ;   decision-fund-time-and-t5.md).
                                                ;   PAGE 1 beside fatprim, whose WRITE
                                                ;   primitives it calls sub-locally.
                                                ;   The PARSE stays resident (it uses
                                                ;   `eval`), so nothing rides but the
                                                ;   SV_OP selector and SV_STAT.
                jp      errmsg_tenant           ; index 22 (SUBROM_IDX_ERRMSG): the
                                                ;   fourteen ERR codes zerobas never
                                                ;   RAISES but must still be able to
                                                ;   PRINT, plus the out-of-table
                                                ;   `Unprintable error` fallback for
                                                ;   every other code main routes here
                                                ;   (D-MSGSUB, docs/spec-basic-msgsub.md).
                                                ;   PAGE 1 for title_tenant's reason --
                                                ;   CHPUT is page-0 BIOS -- and because
                                                ;   main's own printer is main PAGE 1 and
                                                ;   so unreachable from EITHER island.
                                                ;   NOTHING MARSHALS: the sole input is
                                                ;   ERRFLG, already in RAM. Main stub is
                                                ;   the MSGESC_SUB arm of print_msg_stopcr
                                                ;   (basic/program.asm `pm_sub`).
                jp      parseln_tenant          ; index 23 (SUBROM_IDX_PARSELN): the ASCII
                                                ;   line-number scanner dl_store runs once
                                                ;   per typed/loaded numbered line, evicted
                                                ;   from main page 1 to open rank 4 of the
                                                ;   ROM REGION STRUCTURE REVIEW (D-EVLNO,
                                                ;   docs/spec-rom-region-evict-lineno.md).
                                                ;   PAGE 1 for a reason unlike any row
                                                ;   above: the body calls NOTHING AT ALL,
                                                ;   so it is legal on either island -- and
                                                ;   the PAGE-0 TABLE ABOVE IS FULL, which
                                                ;   is what actually decides it. Marshals
                                                ;   BC/HL out through PLN_NUM/PLN_PTR.
                jp      pu_num_tenant           ; index 24 (SUBROM_IDX_PUNUM): PRINT
                                                ;   USING's numeric renderer (D-PUNUM,
                                                ;   sub/punum.asm). PAGE 1 because it
                                                ;   CALLS flt_fmt in the main low
                                                ;   region -- the first PRINT USING
                                                ;   tenant that is not pure RAM.

                jp      readline_tenant         ; index 25 (SUBROM_IDX_READLINE): the
                                                ;   screen editor's line reader (D-SCREDIT,
                                                ;   sub/readline.asm). PAGE 1 because it
                                                ;   blocks in CHGET and reads VRAM through
                                                ;   RDVRM -- BIOS, page 0 -- under EI, the
                                                ;   bload/save precedent.
                jp      cursor_tenant           ; index 26 (SUBROM_IDX_CURSOR): the
                                                ;   line editor's block cursor
                                                ;   (D-CURSORBLOCK, sub/cursor.asm).
                jp      casget_tenant           ; index 27 (SUBROM_IDX_CASGET): the
                                                ;   cassette ASCII byte source
                                                ;   (D-CARVECAS, sub/casmatch.asm).
                jp      seqio_tenant            ; index 28 (SUBROM_IDX_SEQIO): EOF()
                                                ;   on a TAPE channel (D-EOFCAS,
                                                ;   sub/bload.asm). Its disk text
                                                ;   reader (D-SEQEOF) is disk.rom's
                                                ;   hk_chin since S10.C.
                jp      grpprt_tenant           ; index 29 (SUBROM_IDX_GRPPRT): one
                                                ;   byte of PRINT # to OPEN "GRP:"
                                                ;   (D-OPENGRP; sub2/grpprt.asm).
                                                ;   From zerobas-sub2 (D-SUB2RETIRE).
                jp      edctrl_tenant           ; index 30 (SUBROM_IDX_EDCTRL): the
                                                ;   editor's CTRL-B/E/F/N/U (D-EDCTRL;
                                                ;   sub2/edctrl.asm). From sub2.
                jp      frelive_tenant          ; index 31 (SUBROM_IDX_FRELIVE): FRE(n)'s
                                                ;   live-stack depth (D-FREPLUS14;
                                                ;   sub2/frelive.asm). From sub2.
                jp      ls_tenant               ; index 32 (SUBROM_IDX_LOADSAVE): SAVE /
                                                ;   CSAVE / BSAVE / LOAD / CLOAD / BLOAD /
                                                ;   RUN <name> (D-P0CB slice C2;
                                                ;   sub2/loadsave.asm + tapeprog.asm),
                                                ;   C = the token. From sub2's page 0
                                                ;   (D-SUB2RETIRE, the p1cb slice).
                jp      scr_tenant              ; index 33 (SUBROM_IDX_SCRSTMT): SCREEN /
                                                ;   COLOR / WIDTH / KEY (D-P0CB slice D;
                                                ;   sub2/scrstmt.asm) and DELETE / AUTO /
                                                ;   RENUM (sub2/pgmedit.asm), C = the
                                                ;   token. From sub2's page 0
                                                ;   (D-SUB2RETIRE step 2d).
                jp      beep_tenant             ; index 34 (SUBROM_IDX_BEEP): the BEEP
                                                ;   body (sub/beep.asm). From sub2's
                                                ;   page 0 (SUB2_IDX_BEEP; step 2d).
                jp      paint_tenant            ; index 35 (SUBROM_IDX_PAINT): the BIOS's
                                                ;   PNTINI / SCANR / SCANL (sub/paintbios.asm,
                                                ;   D-BIOSRUNG), C = the op.
                jp      lw_tenant               ; index 36 (SUBROM_IDX_LOADWALK): LOAD's line
                                                ;   walk over a file disk.rom read in place
                                                ;   (sub/loadwalk.asm; D-FOREIGNBASIC step 3).


; --- Page-1 PING (S2a boot-gate tenant) -----------------------------------
; Proves a CALSLT to $4010 mapped slot 3-2 into PAGE 1 (main BASIC switched out,
; BIOS in) and that page-3 RAM is still reachable: stamp SUB_PING with the
; page-1 tag and return.
sub_p1_ping:
                ld      a,SUB_PING_P1
                ld      (SUB_PING),a
                ret

; --- Page-1 tenants ---------------------------------------------------------
; fp_sqrt (math-pack slice 1b -> subrom-mathpack migration, 2026-07-13): the
; FIRST page-1 tenant and the FIRST non-leaf tenant (calls back into main-ROM-
; resident code across the CALSLT via the imported resident ABI below). See
; docs/spec-basic-subrom-mathpack.md and this cluster's own header comment
; (moved verbatim from basic/float-arith.asm, only the FACTYP/DE finalization
; removed — now done by the caller, evmc_sqr, per §3/§4).
;
; Resident-ABI import (spec §4): the 9 addresses below are generated by
; tools/gen_resident_abi.py from build/basic-reloc.sym on every build (Makefile
; rule), so a page-0-low shift can never leave this ROM calling stale
; addresses — the build-order dependency (basic-reloc.sym -> this .inc ->
; sub.rom) forces a regen, and `make subrom-abi-check` is a standing strong
; consistency gate (re-diffs the shipped sub.rom against a fresh regen).
                include "basic-resident-abi.inc"
; D-SUB2RETIRE step 2e: sub2/filestmt.asm (page 0, index 19) CALLS these main
; routines DIRECTLY, not through p0cb, because main's page 1 is mapped under a
; page-0 tenant and each is a page-1 leaf (dev_cmp -> upcase; fch_modes_ptr).
; Here, not in that file: the p0_ names are forward references in page 0.
    IF p0_dev_cmp < $4000
                db      FILESTMT_DIRECT_DEV_CMP_LEFT_MAIN_PAGE_1__USE_P0CB
    ENDIF
    IF p0_upcase < $4000
                db      FILESTMT_DIRECT_DEV_CMP_CALLS_UPCASE_BELOW_4000__USE_P0CB
    ENDIF
    IF p0_fch_modes_ptr < $4000
                db      FILESTMT_DIRECT_FCH_MODES_PTR_LEFT_MAIN_PAGE_1__USE_P0CB
    ENDIF

                include "mathwrap.asm"          ; D-WSZERO S14e: the table's nine math
                                                ; entries save / restore their scratch
                include "fp_sqrt.asm"

; fp_atan (math pack slice 2a, docs/spec-basic-mathpack-slice2.md §11): the
; SECOND page-1 tenant and the FIRST transcendental. Reuses the identical
; resident-ABI import above (its own callee list is a SUBSET of fp_sqrt's --
; no new symbols needed) and math-coeffs.inc's generated FPNUM constant
; records (own decimal minimax, tools/gen_math_coeffs.py -- never the MSX
; ROM's own coefficients, which are binary-format anyway).
                include "math-coeffs.inc"
                include "fp_atan.asm"

; fp_exp + fp_log (math pack slice 2b, docs/spec-basic-mathpack-slice2.md
; §12): the THIRD and FOURTH page-1 tenants, delivered as a matched pair --
; both reuse fp_atan.asm's fat_copy18/fp_poly_horner directly (same
; assembly unit) and fp_exp.asm's own fexp_tbl18addr helper (fexp_cmp16 went in
; D-REREAD sub batch 2, 2026-11-03: a range test by offset arithmetic)
; (fp_log.asm calls the latter too, see each file's own header for the
; reuse rationale). Same math-coeffs.inc (already included above) supplies
; EXP_COEF/LOG_COEF/EXP_RC/EXP_C1/EXP_C2/LN10_C1/LN10_C2/POW8_TBL/EXP_TCOR/
; LNK_TBL/NEGLNK_TBL/LOG_BP.
                include "fp_exp.asm"
                include "fp_log.asm"

; fp_pow (math pack slice 2c, docs/spec-basic-mathpack-slice2.md §13): the
; FIFTH page-1 tenant, the `^` operator. Reuses fp_sqrt.asm's record copy
; and its cpy_* entries (D-CPY18; same assembly unit) and, for its fractional path, calls
; fp_exp/fp_log DIRECTLY (same assembly unit, both already included above)
; -- the first tenant-to-tenant composition, no nested subrom_call. Same
; resident-ABI surface subset as the other page-1 tenants; no new
; math-coeffs.inc constants (POW needs none of its own).
                include "fp_pow.asm"

; fp_sin (math pack slice 2d, docs/spec-basic-mathpack-slice2.md §14): the
; SIXTH/SEVENTH/EIGHTH page-1 tenants (fp_sin/fp_cos/fp_tan, one body file
; sharing sn_kernel). Reuses fp_atan.asm's fat_copy18/fp_poly_horner
; directly (same assembly unit) and math-coeffs.inc's SIN_COEF/COS_COEF/
; INV_TWO_PI/HALF_PI records (already included above). Same
; resident-ABI surface subset as the other page-1 tenants; no new
; math-coeffs.inc constants beyond what's already emitted.
                include "fp_sin.asm"

; fp_rnd (math pack slice 2e, docs/spec-basic-mathpack-slice2.md §15): the
; NINTH and LAST page-1 tenant, RND(x). Reuses fsc_pack_arga directly
; (fp_sin.asm, same assembly unit, already included above) for its own
; zero-safe FAC pack tail; needs NEITHER fat_copy18/fp_poly_horner NOR any
; math-coeffs.inc record (its own A/C constants are page-1 data local to
; fp_rnd.asm) -- RND is the only slice-2 tenant that calls no resident fp
; op at all (§15.2). Resident-ABI surface subset: dig15_iszero +
; arga_pack_fac only (no widen_fac_to/widen_uint_to, since RND never widens
; an fp record through the resident ops either).
                include "fp_rnd.asm"

; DEFtype (index 10, sub/deftype.asm): moved here from page 0 by D-KWIDXCARVE
; (2026-11-11) for SAVE ,A's keyword index; a pure parse + DEFTBL fill, its letter
; test inline (the page-0 is_letter / upcase are unmapped here).
                include "deftype.asm"
; LOF's 32-bit size -> ARGA (index 13, sub/lofu32.asm; D-LOFU32): moved here from page 0
; by D-KWIDX2CARVE (2026-11-12). Self-contained: its only callees are its own.
                include "lofu32.asm"

; (index 10, format_tenant -- sub/format.asm + basic/format-body.inc, CALL
; FORMAT's old quick format -- RETIRED 2026-11-11: disk.rom's hk_format runs the
; CF-3300's dialogue and DSKFMT instead; see the table row.)

; scan_stmt_end (index 11 = SUBROM_IDX_SCANSTMT, sub/errtrap.asm): RESUME
; NEXT's statement-advance (error-handling S2b). A pure-leaf tenant (needs no
; resident-ABI import, same shape as fp_rnd/format_tenant) -- args/result
; marshalled through RAM (SSE_IN/SSE_OUT/SSE_EOL), own header has the full
; rationale.
                include "errtrap.asm"

; FAT12 primitive/sector layer (index 12 = fatprim_tenant, sub/fatprim.asm):
; the TWELFTH page-1 tenant, Phase 1 of the disk/file cluster eviction
; (docs/spec-evict-diskfile-cluster.md §11). Needs no resident-ABI import
; (same shape as fp_rnd/format_tenant/scan_stmt_end): a pure RAM+BIOS(CALSLT)
; leaf -- own header has the full rationale.
                include "fatprim.asm"

; (dirverb.asm -- index 13's tenant -- was deleted by D-DSKLOCAL, 2026-10-15.)

; (randio.asm -- the fat_rand_* random-access record engine behind fp_table rows
; 15-17, docs/spec-eviction-g4-space.md §3 -- was deleted by S10.D, 2026-10-15:
; RANDOM files run in disk.rom, hk_frnd / hk_dget.)

; (fiawalk.asm -- fp_table row 18, fat_io_append's resume-point tail over
; basic/fiawalked-body.inc, 148 B -- was deleted on 2026-10-19: its sender, main's
; fat_io_append, went with S10.B increment 2 (APPEND is disk.rom's hk_fapp), and
; the row had no sender since.)

; play_parse_tenant (audio Slice 2a MML parser, docs/spec-basic-audio-play-
; slice2a.md). A pure RAM leaf: reads the marshalled per-voice MML (ptr,len) from
; the VCBs + AUDIO_VMASK, parses each string into its VOICxQ ring buffer, sets
; MUSICF last. No resident-ABI import (calls nothing in main); its note->period
; table + tempo->frame math are self-contained page-1 data.
                include "playparse.asm"

; lineedit_tenant (numbered-line editor TXTTAB-memmove engine, index 15,
; sub/lineedit.asm): docs/spec-eviction-g4-space.md §4, carve #2 of the
; G4-space eviction slice. Needs the resident-ABI import above (calls
; vars_reset directly, page-0 low-region resident -- own header has the
; full closure rationale for why this is not a straddle).
                include "lineedit.asm"

; casmatch_tenant (cassette Tier-3 name-match/data-skip engine, index 16,
; sub/casmatch.asm): docs/spec-eviction-g5-space.md. No resident-ABI import
; (a pure RAM+BIOS leaf, own header has the full closure rationale).
                include "casmatch.asm"
; Startup header (index 17 = title_tenant, sub/title.asm): a pure BIOS leaf
; (INITXT/CHPUT), no resident-ABI import, no marshalling.
                include "title.asm"

; 8.3-FCB-name builder (index 18 = fcbname_tenant, sub/fcbname.asm): the
; interrupt-traps T1 funding carve (docs/spec-basic-interrupt-traps.md §10.4).
; A pure RAM leaf with an inlined upcase clone, no resident-ABI import; marshals
; HL/CF through BN_PTR/BN_STAT. Its own header has the full rationale.
                include "fcbname.asm"

; CIRCLE-parse co-routine (index 19 = circleparse_tenant, sub/circleparse.asm):
; CIRCLE's whole grammar walk + angle/aspect float math, evicted as an eval-bounce
; co-routine to reclaim ~542 B of resident page-1 for the interrupt-trap arc
; (docs/spec-circle-coroutine-space.md). Needs the resident-ABI float imports
; (fp_add/sub/mul/div/cmp, dig15_iszero, widen_uint_to, flt_to_int16 -- all
; low-region, the fp_sqrt pattern). Bounces eval/parse_coord back to ex_circle.
                include "circleparse.asm"

; BLOAD verb body (index 20 = bload_tenant, sub/bload.asm): device dispatch, the
; cassette load loop and a disk file's 8.3 name -- evicted from main page 1 to
; fund interrupt-traps T3 (docs/spec-traps-t3-key.md §7.6). PAGE 1 so it could
; call fatprim's fat_mount/fat_find/fat_open/fat_read_file_sector sub-locally --
; until 2026-10-19, when the disk load moved to disk.rom (hk_dpbload) and that
; engine left this ROM; build_83_name (fcbname.asm) is still a page-1 callee.
                include "bload.asm"

; SAVE-family write engines (index 21 = save_tenant, sub/save.asm): since
; 2026-10-19 the two TAPE engines only -- BSAVE "CAS:" and the shared cassette
; tokenised writer -- evicted from main page 1 to fund `TIME` and interrupt-traps
; T5 from one carve (docs/decision-fund-time-and-t5.md, D-FUND-1). The disk
; engines (BSAVE, tokenised SAVE) are disk.rom's, and with them went this
; tenant's calls into fatprim's write primitives. Unlike BLOAD the PARSE stays
; resident (it uses `eval`), so nothing rides but SV_OP/SV_STAT.
                include "save.asm"

; Error-message host (index 22 = errmsg_tenant, sub/errmsg.asm), D-MSGSUB: the
; fourteen ERR codes zerobas never RAISES but must still be able to PRINT, plus
; the out-of-table fallback for every other code main routes here. PAGE 1 for
; title_tenant's reason -- CHPUT is page-0 BIOS -- and because main's own printer
; is unreachable from EITHER island (print_string/print_msg are main page 1). A
; pure RAM+BIOS leaf with no sub-local callees, so its position here is free.
; docs/spec-basic-msgsub.md.
                include "errmsg.asm"

; ASCII line-number scanner (index 23 = parseln_tenant, sub/lineno.asm), D-EVLNO:
; the first per-file eviction of the ROM REGION STRUCTURE REVIEW's rank-4 tier,
; costed by building it (docs/spec-rom-region-evict-lineno.md). A CLOSED leaf --
; it calls nothing at all, sub-local or otherwise -- so its position here is free
; and it would be legal on page 0 too; it is here because the page-0 table is full
; to the $0038 vector. Marshals BC/HL through PLN_NUM/PLN_PTR.
                include "lineno.asm"
                include "punum.asm"
; readline_tenant (index 25, sub/readline.asm): the screen editor's line reader,
; D-SCREDIT. Main's read_line became a stub; the keyboard loop, the cursor keys
; and the VRAM read of the logical line under the cursor live here.
                include "readline.asm"
; cursor_tenant (index 26, sub/cursor.asm): the block cursor while the line
; editor waits in CHGET (D-CURSORBLOCK).
                include "cursor.asm"
; D-SUB2RETIRE (2026-11-03): zerobas-sub2's three page-1 tenants, moved here
; whole (indexes 29-31). Their callees are main-LOW (rl_vpeek / rl_vpoke /
; rl_lastrow, basic-resident-abi.inc above), work-area RAM and BIOS -- all
; visible from this island exactly as from sub2's.
                include "sub2/grpprt.asm"
                include "sub2/edctrl.asm"
                include "sub2/frelive.asm"

; --- p1cb (D-SUB2RETIRE, 2026-11-03): the call back into MAIN from this page ----
; sub2/p0cb.asm's twin (that file went with sub2, step 2f; this ROM's page-0
; p0cb above is its copy) for a PAGE-1 tenant. While one runs, main's page 0 (the
; BIOS, the low region, $0038) is mapped and main's PAGE 1 is not -- this ROM is
; there. The p0_* targets (basic-resident-abi.inc's p0cb class) sit in BOTH main
; pages, so a call back must map main's page 1 for its duration.
; WHY NOT CALSLT (disk.rom's calbak, `ld iy,(EXPTBL-1) / call CALSLT`): C-BIOS's
; CALSLT switches only the page the TARGET address is in (src/slot.asm: the page
; from IX's top two bits). A low-region target (stmt_error, chrgtr, ... < $4000)
; would map page 0 -- already main's -- and run with THIS ROM still in page 1, so
; whatever it calls in main page 1 would execute sub-ROM bytes. p1cb maps page 1
; whatever the target, through the BIOS's own RAM primitive CLPRIM ($F38C, the one
; CALSLT jumps to and p0cb uses -- no new RAM, Joost 2026-10-21), so the contract
; is p0cb's exactly:
;   in   IX = a main address, either page; A, F, BC, DE, HL = the callee's inputs
;        (AF crosses through AF': ex af,af' here, ex af,af' in CLPRIM)
;   out  the callee's A, F, BC, DE, HL; IX = whatever the callee left; AF'
;        clobbered; IY and BC' / DE' / HL' untouched (CLPRIM never touches them;
;        CALSLT would have clobbered the alternates). A callee that RAISES never
;        returns (raise_error resets SP and runs main's error path with main's
;        page 1 -- and page 0 -- already mapped; slot 3's secondary register is
;        left with this ROM in page 1, harmless while the primary says slot 0).
;   interrupts: UNCHANGED both ways, as p0cb (CLPRIM has no di / ei; CALSLT would
;        have entered the callee DI and returned DI). An interrupt while the
;        callee runs takes main's $0038 with main in both pages; one while THIS
;        page runs takes main's $0038 too, and htimi_guard maps main's page 1 for
;        PLAY / the traps (basic/subromcall.asm).
;   stack: 6 B for the call (its call, the old $A8, clprim's call), as p0cb.
; Main is slot 0, unexpanded on both repack machines, so "page 1 := main" is
; clearing bits 2-3 of the primary register (htimi_guard's invariant too).
p1cb:
                ex      af,af'              ; the caller's AF -> AF' (the callee gets it)
                in      a,($A8)
                push    af                  ; the live primary slots: CLPRIM restores them
                and     $F3                 ; page 1 := slot 0, main (page 0 already is)
                jp      CLPRIM              ; ...whose `ret` returns to OUR caller
; ls_tenant (index 32): SAVE / CSAVE / BSAVE / LOAD / CLOAD / BLOAD / RUN <name>,
; and do_tape_prog, the tape program reader they call (D-SUB2RETIRE, the p1cb
; slice: both from zerobas-sub2's page 0, their files keep the sub2/ path). Every
; call back into main is p1cb's (above).
                include "sub2/loadsave.asm"
                include "sub2/tapeprog.asm"
; scr_tenant (index 33): SCREEN / COLOR / WIDTH / KEY, with DELETE / AUTO / RENUM
; behind it, and beep_tenant (index 34): BEEP's body (D-SUB2RETIRE step 2d, all
; three from zerobas-sub2's page 0; the files keep their paths). Calls back into
; main are p1cb's; the shared statement tails are loadsave.asm's ls_*.
                include "sub2/scrstmt.asm"
                include "sub2/pgmedit.asm"
                include "beep.asm"
                include "paintbios.asm"         ; D-BIOSRUNG: PNTINI / SCANR / SCANL
                include "loadwalk.asm"          ; D-FOREIGNBASIC step 3: LOAD's line walk

; --- pad page 1 to the 32 KB ($8000) end -----------------------------------
; __MEAS_SUB_P1_END: page-1 free space is $8000 - __MEAS_SUB_P1_END. Same
; mechanism and same reasons as __MEAS_SUB_P0_END above; both are read by
; tools/check_sub_walls.py as a step of `make basic-reloc`.
__MEAS_SUB_P1_END:
                ds      $8000 - $, $FF
