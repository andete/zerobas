; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas — main.asm
; ===========================================================================
; A clean-room MSX1 BASIC, assembled as one contiguous slot-0 image that starts at
; BASIC_ORG in the reclaimed page-0 low region and runs through page 1 (to $7FFF).
; `pasmo basic/main.asm` is the whole interpreter build, and the merged main ROM
; (dist/zerobas-main-eu.ips/.bps) is this image spliced into a repacked C-BIOS. This file
; holds BASIC_ORG, the SUB_BUILD switch, a few small routines in the
; low region, and the include list that fixes the order of every other file in
; basic/. See README.md and PROVENANCE.md.
;
; Clean-room discipline: every constant, address, and algorithm in this repo
; is traceable to an allowed source (MSX2 Technical Handbook, MSX Assembly
; Page, hardware datasheets, C-BIOS sources, or this project's own black-box
; oracle observations). Nothing is derived from an MSX-BASIC / GW-BASIC
; disassembly or a reference ROM disassembly. See PROVENANCE.md.
;
; Runtime model: the "AB" header stays pinned at $4000. The BIOS finds it during
; boot and calls INIT. INIT never returns: it scans the other slots for extension
; ROMs, then enters the prompt loop (basic/repl.asm), which tokenises each line and
; has the executor dispatch it.
; ===========================================================================

; --- image base --------------------------------------------------------------
; The C-BIOS repack (docs/spec-cbios-repack-tooling.md) reclaims the end of page 0
; contiguous below page 1 (from BASIC_ORG up), so BASIC is one image that ends at
; $7FFF. The interpreter is label-based (docs/cbios-repack-ws2-audit.md), so this
; org is the only base-dependent site in the source. It is a constant, not a
; variant selector.
;
; Defined before sysvars.inc, which sites the string-engine RAM layout (STRMAX /
; STRSCR / the temp ring; see docs/spec-basic-string-engine.md §5).
BASIC_ORG:      equ     $2B5C   ; the end of C-BIOS's page-0 code: past vdp_bios, its 12-byte VDP table

; SUB_BUILD distinguishes this main-ROM assembly from sub/sub.asm, which shares
; several body .inc files with it (bload-body.inc's ,R handoff differs by side).
SUB_BUILD       equ     0
                include "basic/sysvars.inc"
                include "basic/aliases-early.inc"   ; before any use

    IF DEFINED MERGED_BASIC
    IF $ > BASIC_ORG
                db      CBIOS_CODE_RUNS_PAST_BASIC_ORG__MOVE_BASIC_ORG_UP
    ENDIF
    ENDIF
                org     BASIC_ORG

; --- reclaimed low region (BASIC_ORG-$3FFF) ------------------------------------
; Tenants here are reached from page 1 by ordinary in-slot calls/jumps. Space left
; below the header is padded $00. The keyword table is not resident: its only
; readers (match_kw, detok_kw/detok_kw2) are sub-side, so the sole copy is in
; sub/sub.asm.
                include "basic/pubent-math.inc"
                include "basic/str-engine.asm"
; basic/input.asm is in main page 1, not here: the low region is needed for BIOS
; bodies, which must be page 0.
                include "basic/float.asm"
                include "basic/float-arith.asm"
; zerobas-sub discovery recorder + dispatch helper.
                include "basic/subromcall.asm"
; The screen editor's cell helpers: low, because the sub-ROM readline tenant calls
; them from page 1 and main's own editing keys call them too.
; The KEY trap's BASIC half (es_latch); its event source is C-BIOS's keyboard scan.
; See basic/keytrap.asm.
                include "basic/keytrap.asm"
; Arrays, main-ROM glue half (basic/arrays.asm; docs/keywords/DIM.md): DIM/subscript parsing
; (needs `eval`) and the FAC<->element copy/coercion. The engine itself (descriptor
; walk, offsets, alloc, bound checks) is a sub-ROM page-0 tenant (sub/arrays.asm).
; Forward references to labels defined later are fine for pasmo; an `equ` alias of
; a later label used above its own line assembles as $0000 (basic/aliases-early.inc).
                include "basic/arrays.asm"

; --- two page-1 leaves promoted into the low region ---------------------------
; Page 1 and the low region are co-mapped slot-0 pages, so a leaf can move between
; them. sound.asm and poke.asm need neither the resident ABI nor the $0038 ISR.
; Promoting down cannot break reachability: low-region code is visible whenever
; page 0 is mapped, which is always except inside a page-0 CALSLT (where no main
; code runs). The opposite direction (leaving something in page 1 that a page-1
; tenant needs) is the hazard.
; Evidence: evidence/deffn_measure_over.py.
                include "basic/sound.asm"
; `show_title` is a two-instruction stub (`ld ix,<tenant slot>` + `jp subrom_call`)
; whose only callee is already in the low region and whose only caller is `init`.
                include "basic/title.asm"



; mxf_require_end: MAXFILES's operand must be the last thing in the statement.
; Callers: files.asm (MAXFILES) and basic/save.asm bsv_open (BSAVE's disk arm, which
; must refuse trailing junk before disk.rom opens the file, in the CF-3300's order).
; `stmt_bare_end` (interp.asm) does its own `inc hl`, so the `dec hl` cancels it and
; leaves HL where eval_byte_arg left it. On the Z path HL has been walked past any
; spaces onto the ':' or the $00, which is what exec_stmt wants.
; Evidence: evidence/bsave_hook_run.out.
mxf_require_end:
                dec     hl
                call    stmt_bare_end       ; Z iff the statement ends here
                ret     z
                jp      stmt_error          ; anything else -> ERR 2, raised before
                                            ; the CLEAR that would eat the variables

; msg_redo: data, read by `ld hl,msg_redo` only (basic/input.asm).
; Evidence: tools/pin_plan.py.
msg_redo:       db      "?Redo from start",0

; --- flt_neg: flip FAC's sign bit (a value-0 lead byte is exempt) ----------------
flt_neg:
                ld      a,(FAC)
                or      a
                ret     z
                xor     $80
                ld      (FAC),a
                ret

; A '.' ends a `dev:name` tape name (basic/cascut-body.inc).
                include "basic/cascut-body.inc"     ; cas_capture_cut, cas_name_cut
; (tape_parse_cut -- SAVE"CAS:" / BSAVE"CAS:"'s tape_parse_name + the cut: MOVED

; ===========================================================================
; Stack room inside an expression, per site (docs/spec-basic-deepexpr-guard.md).
; A deep expression near the memory edge must refuse with Out of memory (as the VG-8020) instead of
; overwriting the arrays or crashing. These three routines are the low-region half
; (the page-1 half is beside fre_go, at the end of this file). They sit last in the
; region so no earlier label moves. Low region, not page 1: str_temp_alloc and
; friends are low-region code a sub page-1 tenant may reach, and sh_go_g must be
; mapped wherever they are.
; ===========================================================================

; --- stk_room: stk_guard's test, non-dropping --------------------------------
; out: CF set iff (the call site's SP - 2) > CTLLIM + STK_EVAL_RESERVE, the threshold
;      stk_guard (basic/expr.asm) tests, so a recursion arm and a factor refuse at
;      the same byte. On a refusal FPERR_OOM is deferred (first error wins,
;      penderr_set) and it returns CF clear, A = FPERR_OOM (Z is not defined).
;      Preserves BC, DE, HL, IX, IY; A on success.
; Not stk_guard itself: that drops its caller's frame and leaves as a failed factor
; (DE = 0, ev_f_defer), whereas a string arm must decline (CF clear, cursor
; restored) through its own exit. The -2 in the constant: stk_guard's `sbc` sees the
; site's SP-2, here it sees SP-4 (the return plus our pushed HL), so loading R-2
; makes both tests mean "site SP - 2 > CTLLIM + R".
; Evidence: evidence/deepexpr_probe.py.
stk_room:
                push    hl
                push    bc
                ld      bc,STK_EVAL_RESERVE-2   ; -2: our own pushed HL
                ld      hl,(CTLLIM)
                add     hl,bc               ; CF = 0: CTLLIM is far below $FF80
                pop     bc                  ; (POP touches no flag)
                sbc     hl,sp               ; CF iff SP is above it: room to recurse
                pop     hl
                ret     c
                ld      a,FPERR_OOM         ; -> ERR 7 at the statement boundary
                jp      penderr_set         ; returns our flags (CF clear), A = 6

; --- sh_go_g: sh_go behind stk_room, with a safe skip --------------------------
; The guarded entry of the string-heap gateway, for every op reached from an
; expression (str_temp_alloc, sst_op, sct_go's APPEND, str_temp_slice, ev_ff_val,
; shx_tail, INSTR, str_cmp_bits, ssk_store through ssk_go, and both of fre_go's
; ops). In and out as sh_go, plus the skip:
;   skip: A = 6 (FPERR_OOM, already deferred), NZ, CF clear, HL = STR_EMPTY,
;         DE = 0, BC and a caller-pushed 4th word untouched; the tenant is not
;         entered.
; A skip publishes only STR_EMPTY and DE = 0, never the caller's own registers
; (else sst_op would publish the source descriptor as STRPTR and a later slice or
; append would write through it). STR_EMPTY is main page-1 ROM, mapped while a
; page-0 tenant runs, so a write through it is ignored. The error is 7, not 14: each
; caller's own OOM arm defers FPERR_STROOM (ERR 14 under CLEARPOOL), and that loses
; to the FPERR_OOM stk_room deferred first.
sh_go_g:
                call    stk_room            ; A (the op) is kept on success
                jp      c,sh_go
                ld      hl,STR_EMPTY        ; the only descriptor a skip publishes
                ld      de,0                ; "no body to fill" / a numeric 0
                or      a                   ; A = 6: NZ, CF clear -- a failed op
                ret

; --- str_eval_plus ------------------------------------------------------------
; A leading `+` on a string operand is the identity on both references (`B$=+A$`
; reads `X`). str_eval_one (basic/strvar.asm) jumps here on PLUS_TOKEN.
;   in:  HL on the PLUS_TOKEN.
;   out: as str_eval_one: CF set and HL past `+...+ operand` on success; CF clear
;        and HL back ON THE FIRST `+` when the operand is not a string form.
;        Clobbers DE (the saved cursor), as every other str_eval_one arm may.
; A loop, not recursion: stack depth is constant in the number of `+`. The first
; `+` is kept and restored on a decline, so `+++5` still hands its callers
; (PAINT's colour arm, time.asm, str_concat_tail) the cursor they had. No stack
; test is needed: the operand's own arm is guarded where it can recurse.
str_eval_plus:
                push    hl                  ; the first '+', restored on a decline
seu_lp:
                inc     hl                  ; past a '+'
                ld      a,(hl)
                cp      PLUS_TOKEN
                jr      z,seu_lp            ; `+++A$`: every '+' is the identity
                call    str_eval_one        ; the operand itself
                pop     de                  ; DE = the first '+' (pop keeps CF)
                ret     c                   ; a string operand -> HL is already past it
                ex      de,hl               ; declined: the cursor goes back ON it
                ret                         ; CF clear, exactly as str_eval_one left it
; nodisk_dev's tail (basic/str-engine.asm).
                ; A `:` anywhere in the name is ERR 56, not just a drive's second-character
                ; one, as the VG-8020 with no disk (a known device such as CAS:, LPT:, CRT:,
                ; GRP: is matched before this). Only a colon-free name is the tape.
                ; Evidence: evidence/nodev_measure.out.
ndd_scan:
                push    hl
ndd_lp:
                ld      a,(hl)
                inc     hl
                cp      ':'
                jp      z,pdf_badname       ; raises: the pushed HL is discarded with it
                cp      '"'                 ; the staged copy's terminator
                jr      z,ndd_tape
                or      a
                jr      nz,ndd_lp
ndd_tape:
                pop     hl                  ; Z already (the cassette): both arrivals set
                ret                         ; it, and pop keeps F

; (The event-trap statements, basic/trapstmt.asm, are included in main page 1; the
; no-FN-call walk of var_find_typed and basic/varfind.asm are not low-region
; tenants.)
; scan_isbd: the paint tenant's border test (sub/paintbios.asm). Z iff the pixel at
; the cursor is the border colour (GFX_B); HL / DE / BC kept. In the low region
; because it must be mapped while a page-1 tenant runs.
; Evidence: evidence/CL_run3.out, evidence/GI_run1.out, evidence/GI_run2.out, evidence/OD_run1.out,
;   evidence/initio_run4.out.
scan_isbd:
                call    $011D               ; READC
                push    hl
                ld      hl,GFX_B
                cp      (hl)
                pop     hl
                ret

; outdo_dest: OUTDO's ($0018) destination, after its hook. With PRTFLG non-zero
; OUTDO prints through the printer arm (bios_outdlp, basic/biosfnk.asm), as the
; VG-8020 (TAB columns tracked in LPTPOS). PRTFLG 0 keeps pchar (the screen, or the
; channel BASIC's PRDEST / PRDEV name; LPRINT never sets PRTFLG). AF is restored
; before either arm.
; Evidence: evidence/XSCANK_run2.out.
outdo_dest:
                push    af
                ld      a,(PRTFLG)
                or      a
                jr      z,odd_scr
                pop     af
                jp      bios_outdlp
odd_scr:
                ; PRDEST 0 (the screen) goes to CHPUT itself, in page 0, as the VG-8020's
                ; OUTDO does, with every register and F kept. pchar is main page 1,
                ; which a cartridge calling RST 18h from its init does not have mapped.
                ; A BASIC channel (PRDEST not 0) is only set with BASIC's page 1 in place.
                ld      a,(PRDEST)
                or      a
                jr      nz,odd_chan
                pop     af
                jp      CHPUT
odd_chan:
                pop     af
                jp      pchar

; sc_cell: B := the byte at CLOC, C := the byte at CLOC XOR $2000, HL := CLOC XOR $2000.
; Evidence: evidence/XLIN3_run3.out.
sc_cell:
                ld      hl,(CLOC)
sc_cellhl:                                  ; HL = the pattern byte's address
                call    RDVRM
                ld      b,a
                call    sc_flip
                call    RDVRM
                ld      c,a
                ret
; sc_wpat: A written at HL XOR $2000 (the byte at CLOC); AF / HL kept.
sc_wpat:
                push    hl
                call    sc_flip
                call    WRTVRM
                pop     hl
                ret
; sc_flip: HL := HL XOR $2000; AF kept.
sc_flip:
                push    af
                ld      a,h
                xor     $20
                ld      h,a
                pop     af
                ret

    IF CLEARPOOL
; heap_cells: FRETOP := MEMSIZ, and the published layout cells. Order (measured on the
; VG-8020): the file
; area [MEMSIZ+2, C) above the string pool [STKTOP, MEMSIZ), the variables below.
; STKTOP is what sh_ctl_reset published (ctl_reset runs first at every clear_vars),
; so MEMSIZ = STKTOP + POOLSIZE, FILTAB = MEMSIZ + 2, and its next word (NULBUF) =
; FCB #0 + 9 = FILTAB + 2*(MAXF+1) + 9. Clobbers A,B,C,H,L.
heap_cells:
                ld      hl,(STKTOP)
                ld      bc,(POOLSIZE)
                add     hl,bc
                ld      (MEMSIZ),hl
                ld      (FRETOP),hl         ; the empty pool's top
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                ld      a,(MAXF)
                inc     a
                add     a,a
                add     a,9
                ld      c,a
                ld      b,0
                add     hl,bc
                ld      (FILTAB+2),hl       ; NULBUF
                jp      filtab_fill         ; ... and FILTAB's table (float.asm)
    ENDIF

; filtab_fill: entry (heap_cells' tail jump); the rest is float.asm ftf_a.
filtab_fill:
                push    de
                ld      hl,(FILTAB)
                ld      a,(MAXF)
                inc     a
                jp      ftf_a

; --- str_heap_oom_error: raise "Out of memory" (FPERR=6, the code arrays' own OOM uses) --
; (basic/str-engine.asm's; it sits here for room.)
str_heap_oom_error:
                ld      a,FPERR_STROOM
                jp      raise_now

; --- ms_todbl (basic/pubent-math.inc's; it sits here for room) -------------------
    IF BASICINT_PINS
; $3042: DAC becomes a double by zeroing its last four bytes; VALTYP 8, A = 8. Measured: a single,
; a double and an integer in DAC alike keep DAC+0..3 and lose DAC+4..7.
ms_todbl:
                ld      hl,0
                ld      (DAC+4),hl
                ld      (DAC+6),hl
                ld      a,8
                ld      (VALTYP_PUB),a
                ret
    ENDIF

; Low-region overflow guard: the tenants must not reach the $4000 header. An
; overrun would make the `ds` below negative (pasmo warns and emits nothing), so
; assert first: the undefined symbol gives a clean ERROR whose name is the diagnostic.
    IF $ > $4000
                db      STRING_ENGINE_OVERRAN_4000_HEADER__LOW_REGION_FULL__TRIM_OR_SPLIT
    ENDIF
; Measurement label: low-region free = $4000 - __MEAS_LOW_END. Emits no bytes.
__MEAS_LOW_END:
                ds      $4000 - $, $00

; --- MSX cartridge header (MSX2 Technical Handbook, cartridge ROM format) ---
; 16 bytes: ID, INIT, STATEMENT, DEVICE, TEXT, then 6 reserved bytes. INIT therefore
; begins at $4010. C-BIOS's cartridge boot scan looks for the "AB" header in page 1
; ($4000), never page 0, so the header stays pinned there.
                db      "AB"            ; ROM signature
                dw      init            ; INIT entry point
                dw      0               ; STATEMENT expansion handler (none)
                dw      0               ; DEVICE expansion handler (none)
                dw      0               ; TEXT (BASIC program pointer) (none)
                dw      0,0,0           ; reserved (pads header to 16 bytes)

; Interpreter front-end: defines `init` (the cartridge header points at it),
; the tokeniser, and the executor.
                include "basic/interp.asm"

; Extension-ROM boot-scan helper (defines `init_ext_roms`): scans the remaining
; slots for "AB" ROMs (e.g. zerobas-disk) and CALSLTs their INIT before the REPL.
                include "basic/initext.asm"

; Boot-time half of the zerobas-sub plumbing (defines `try_sub_slot`).
                include "basic/subrom-boot.asm"

; Keyboard line editor + read/eval loop (defines `repl`, `print_string`).
                include "basic/repl.asm"

; Integer variable store (defines `var_get`, `var_set`, `clear_vars`) + the
; minimal string-variable store (defines `str_find`, `str_get_key`,
; `str_set_key`, `var_str_type`).
                include "basic/vars.asm"

; Minimal string-VALUE layer for PRINT/LET (defines `str_eval`, `print_strval`).
                include "basic/strvar.asm"

; 16-bit integer expression evaluator (defines `eval`).
                include "basic/expr.asm"


; The TIME pseudo-variable's write half (defines `ex_time_assign`); the read half is
; a factor in expr.asm. docs/spec-basic-time.md.
                include "basic/time.asm"

; The VPOKE / OUT statement handlers (defines `do_vpoke`, `do_out`).
                include "basic/vdpio.asm"

; The CLEAR statement handler (defines `ex_clear`).
                include "basic/clear.asm"

; DEF USR statement + USR() function (defines `ex_def`, `ev_usr`, `clear_usrtab`).
                include "basic/usr.asm"
; DEF FN / FN. Needs `eval`, `str_eval` and the typed variable store, so it is
; main-resident in page 1; the shadow lookup is the sub-ROM half (sub/arrays.asm scv_find).
                include "basic/deffn.asm"

; The PRINT statement (defines `ex_print`, `pn_fmt`, `pnum_fit`, `print_crlf`).
                include "basic/print.asm"

; PRINT USING formatted output (defines `ex_print_using`; reuses print.asm's div10
; + pchar + the string layer), so it follows print.asm in the include order.
                include "basic/printusing.asm"

; CLS and the function-key-line helpers (ex_cls, key_repaint, key_op, key_drain).
; SCREEN / COLOR / WIDTH / KEY are sub-ROM statements (sub/scrstmt.asm).
                include "basic/screen.asm"


; PLAY statement's resident stub (defines `ex_play`): evaluates up to three MML
; string arguments, marshals each into its VCB, then hands off to the page-1
; MML-parser tenant (sub/playparse.asm) with one subrom_call
; (docs/spec-basic-audio-play-slice2a.md).
                include "basic/play.asm"

; The music player's model and psv_flush; the per-frame player is C-BIOS's own,
; in its timer interrupt.
                include "basic/playsvc.asm"

; Interrupt traps (docs/spec-basic-interrupt-traps.md): the BASIC side. The events
; come from C-BIOS's timer interrupt and keyboard scan (and STOP from rp_break);
; `call trap_init` runs in ier_done + run_prog.
                include "basic/traps.asm"

; Resident PSET/PRESET/POINT stubs (defines `ex_pset`, `ex_preset`, `ev_f_point`,
; `parse_coord`, `gfx_in_range`; docs/spec-basic-graphics-g2.md). They evaluate the
; coordinate/colour expressions + STEP/clip/SCREEN policy, marshal a small param
; block, and hand off the pixel RMW to the page-0 tenant (sub/graphics.asm) via one
; subrom_call.
                include "basic/graphics.asm"

; The LIST statement + the detokeniser (defines `ex_list`, `detok`).
                include "basic/list.asm"

; Loader-side FAT12 engine over the standard DSKIO ($4010) sector interface (defines
; `fat_io_open`/`fat_io_getbyte`/`fat_io_create`/`fat_io_putbyte`/`fat_io_close` + the
; FAT12 substrate). The disk verbs in bload.asm / cload.asm / save.asm call this, so
; it is assembled before them.
                include "basic/fat.asm"

; Evidence: tools/promote_scout.py.
                include "basic/poke.asm"
                include "basic/soundstmt.asm"  ; SOUND / BEEP (basic/sound.asm keeps psg_silence)
                include "basic/catalias.asm"    ; V$=V$+X's variable slot

; BLOAD's main half: the ,R handoff (load_handoff) and the sub-ROM call
; (bload_sub); the statement's parse is sub/loadsave.asm's.
; INPUT.
                include "basic/input.asm"
                include "basic/bload.asm"

; The program loaders (do_tape_prog, disk_prog_load) and RUN's bare / <line> arms
; (do_run); the CLOAD / LOAD statements are sub/loadsave.asm's. Reuses bload.asm's
; `load_error` / `dev_cas` and program.asm's `relink` / `new_prog`, so it follows
; bload.asm.
; `relink` / `new_prog`, so it follows bload.asm in the include order.
                include "basic/cload.asm"

; The tape writers SAVE / BSAVE / CSAVE / OPEN "CAS:" share (cas_write_ea_header,
; cas_wbyte, ...) and sv_tenant; the statements are sub/loadsave.asm's. Reuses
; bload.asm's `load_error` / `dev_cas` / `parse_disk_fcb`, the fat.asm engine and
; expr.asm's `eval`, so it follows them.
; `parse_disk_fcb` and the fat.asm engine and expr.asm's `eval`, so it follows them.
                include "basic/save.asm"

; Disk BASIC file-channel verbs: FILES (defines `do_files`). Reuses the fat.asm
; engine (`fat_mount` / `fat_find`) + bload.asm's `load_error`, so it follows them.
                include "basic/files.asm"
                include "basic/grpdev.asm"   ; OPEN "GRP:" + its pchar sink
                include "basic/basicrom.asm" ; a BASIC-program cartridge at boot

; Random-access record verbs: FIELD / LSET / RSET. Builds on the file-channel manager
; (fch_select/fch_check) in files.asm and the string layer, so it follows files.asm +
; strvar.asm.
; The event-trap statements: ex_on / ex_ff_stmt reach them by `jp`; nothing falls
; into or out of them.
                include "basic/trapstmt.asm"
                include "basic/field.asm"

; CALL FORMAT (defines `ex_call`/`ex_call_us`; the menu is resident, the sector
; build/write bulk is a sub-ROM tenant with its own write path, see basic/format.asm).
; It reuses fat.asm's resident layer, so it follows fat.asm + files.asm.
                include "basic/format.asm"

; Stored numbered-line program: storage, NEW, RUN (defines `dispatch_line`).
                include "basic/program.asm"

; LOCATE / SWAP / TRON / TROFF / MOTOR. Calls onoff_decode, trap_syntax and
; ln_div_entry (program.asm), so it follows program.asm.
                include "basic/missing.asm"

; Message data and raisers
; ===========================================================================
; The ERR 6 / ERR 25 message strings are in sub/errmsg.asm (em_overflow,
; em_linebuf_overflow), keyed on ERRFLG, and err_bad_filenum / err_file_notopen are
; em_bad_filenum / em_file_notopen there too. The out-of-table error codes
; (52/55/58/59/61) all go through `rerr_unprintable` (basic/interp.asm), which
; raises `err_subhosted`, so they still trap into an armed ON ERROR handler (as measured
; on the CF-3300).
; ERR 6 is `Overflow` and ERR 25 is `Line buffer overflow` (lowercase tail), so the
; two strings cannot share storage.
; oo_fail_bfn / err_badfnum_raise are in basic/save.asm, err_notopen_raise in
; basic/list.asm.

; --- fre_go: FRE's free-space op, with the reference's live depth --------------
; The VG-8020 counts FRE(0) down to the live Z80 stack, so whatever its evaluator
; holds open when FRE runs (a `(`, a pending operator with its left operand, a
; function, a subscript) is missing from it. FRE(n) therefore asks the sub-ROM's
; page-1 frelive_tenant (sub/frelive.asm) what the reference holds here: it
; re-scans the current statement (SAVTXT) up to this FRE's own `)` and sums the
; measured costs (docs/spec-basic-frelive.md), plus the statement's base: 18 B
; below the fixed value in a LET, 14 in a PRINT or an IF condition, 20 in a FOR.
;   in:  A = the op (15 = FRE(s$), the string pool; 17 = FRE(n), the variable
;        space), IX = one past FRE's `)` -- the mark the tenant stops at.
;   out: HL = the free bytes (never below 0). Clobbers as sh_go.
; FRE(s$) is sh_go untouched: the string pool has no stack in it. Without the
; sub-ROM the result word stays 0 and FRE(n) reads the fixed value.
; Both ops go through the guarded gateway, and a skipped op reads 0 (not
; STR_EMPTY's address, a plausible FRE, with ERR 7 pending behind it); FRE(n) then
; skips the tenant CALSLT too, which would otherwise run with less than the
; reserve free.
; Evidence: evidence/freshape_run3.out.
    IF CLEARPOOL
fre_go:
                cp      17
                jr      nz,frg_pool         ; FRE(s$)
                push    ix                  ; the mark (sh_go clobbers IX)
                call    sh_go_g             ; HL = the free variable space
                pop     de                  ; DE = the mark (pop keeps the flags)
                jr      nz,fre_zero         ; skipped -> 0, and no tenant call
                push    hl
                ld      hl,0
                push    hl                  ; the tenant's result word, 0 = none
                add     hl,sp               ; HL = its address (CALSLT passes HL, DE)
                ld      ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FRELIVE
                call    subrom_call         ; writes the bytes the reference holds
                pop     de                  ; DE = them
                pop     hl                  ; HL = the free space
                or      a
                sbc     hl,de
                ret     nc
fre_zero:
                ld      hl,0                ; (a near-full machine: never negative)
                ret
frg_pool:
                call    sh_go_g             ; FRE(s$): the string pool, no stack in it
                ret     z
                jr      fre_zero            ; a skipped op reads 0
    ENDIF

; ===========================================================================
; Page-1 half of the per-site stack tests (docs/spec-basic-deepexpr-guard.md; the low
; half -- stk_room, sh_go_g, the str_eval_plus loop -- is above __MEAS_LOW_END). Each
; site below is reached by a call that replaces a call of the same size, so the
; bodies live here, past the last pin, beside fre_go.
; ===========================================================================


; --- sef_fn: str_ev_fn's fn_call, behind stk_room ----------------------------
; A string FN level costs a pool frame and ~10 B of stack; fnf_save's own
; CTL_FRAME_MARGIN (256, below SP) normally refuses long before this does, so this
; test is the second line. A refusal discards str_ev_fn's return (its
; `jp str_eval_ok`) and declines to its caller, HL on the FN token: the numeric
; re-drive then defers Type mismatch, which loses to the 7.
sef_fn:
                call    stk_room
                jp      c,fn_call
                pop     af                  ; drop str_ev_fn's return address
                jp      str_eval_no         ; CF clear, HL = the FN token

; --- fch_ctx_g: VARPTR(#n)'s fch_ctx_addr, behind stk_room --------------------
; fch_ctx_addr serves statement callers too (FIELD, file I/O, CLOAD, boot,
; disk.rom), so the test is at the one expression caller instead of in it. A
; refusal reads 0 with ERR 7 deferred; A (the channel) is kept on success.
fch_ctx_g:
                call    stk_room
                jp      c,fch_ctx_addr
                ld      hl,0                ; a skipped address reads 0
                ret

; --- ssk_go: ssk_store's op 12, with nothing stored while a fault is pending ---
; in: A = 12, HL = the source, DE = the destination descriptor (op 12 reads no
; blk+6, so B is free to hold the op). out: as sh_go_g; NZ without entering it when
; FPERR is already set -- ssk_store's tail (`ret z` / `jp str_heap_oom_error`) then
; raises the pending code eagerly (penderr_set keeps it over STROOM), and the
; variable keeps its old value, as on the reference, whose error is eager.
; Needed because str_set_at's / str_set_key's snapshot runs 2-4 B deeper than this
; store: a skipped snapshot (STR_EMPTY) could otherwise be followed by a store that
; passes its own test and writes "" into the variable before ERR 7 is raised. It
; also covers a heap OOM in LET's own snapshot.
ssk_go:
                ld      b,a                 ; the op, across the test
                ld      a,(FPERR)
                or      a
                ld      a,b                 ; (ld keeps the flags)
                jp      z,sh_go_g
                ret                         ; NZ: pending -- the caller raises it


; --- DSKI$(d,s): read sector s into the buffer; the VALUE is "" ------------------
; Reached from str_eval_one on the single-byte DSKI_TOKEN; dsk_core is in the
; low region (basic/str-engine.asm). The reference returns the empty string (its
; descriptor points at a ROM constant) and leaves the data in the buffer named by
; DSKBUF_PTR; this does the same with STRSCR at length 0.
; H.DSKI is called as MS-BASIC calls it: at the token, HL on it, A = it. The disk
; ROM reads `(d,s)`, the sector, and returns past this routine's `call` with HL
; past `)` (hk_dski). IX / IY are guarded: the evaluator needs both, the CALLF
; clobbers them.
; Evidence: evidence/AE_sliceB_hooks2.out.
str_dski:
                push    ix
                push    iy
                call    dski_hook           ; HL = the text past `)`
                ei                          ; a CALLF returns with interrupts OFF
                pop     iy
                pop     ix
                push    hl                  ; the cursor past the operand, for str_pub_ok
                xor     a
                ld      (STRSCR),a          ; length 0: the empty string
                call    strscr_desc         ; RVDESC -> [len][ptr] wrapping STRSCR
                jp      str_pub_ok
dski_hook:
                ld      a,DSKI_TOKEN        ; A = the token, as MS-BASIC's
                call    H_DSKI              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call


; --- overflow guard: the image must not overrun the $8000 ceiling ----------
; $8000 is the top of slot-0 page 1. Past it the pad below would be a negative `ds`,
; which pasmo assembles as a warning with exit 0 (a truncated ROM). So assert
; first: on overflow this references an undefined symbol, forcing a clean ERROR
; whose name is the diagnostic. The remedies are to trim the code or evict it to a
; sub-ROM tenant (docs/subrom-tenant-playbook.md). Two checks: a moderate overrun
; leaves $ in $8001-$FFFF (first); a catastrophic one wraps $ past 64 KB back below
; the org (second).
    IF $ > $8000
                db      BASIC_IMAGE_OVERRAN_8000_CEILING__TRIM_IT_OR_EVICT_TO_SUBROM
    ENDIF
    IF $ < BASIC_ORG
                db      BASIC_IMAGE_WRAPPED_PAST_64K__FEATURE_FAR_TOO_LARGE__SPLIT_IT
    ENDIF

; Measurement label: page-1 free = $8000 - __MEAS_PAGE1_END. Emits no bytes; read
; from the sym by check_reloc.py.
__MEAS_PAGE1_END:

; --- pad to the $8000 page ceiling -----------------------------------------
; Fill with $00 (not $FF): empty C-BIOS page 1 is $00, so when this image is shipped
; as a slot-0 page-1 patch (build-patches.sh) the diff carries only real code.
                ds      $8000 - $, $00


; BASIC code in C-BIOS's own padding (page 0, same slot). In the merged build C-BIOS's
; source places each island at its padding site (cbios/src/main_msx1_eu_basic.asm);
; assembled on its own, BASIC puts them at the same addresses here. Must come last:
; it moves `org` below BASIC_ORG; tools/split_islands.py cuts it out.
        IF NOT DEFINED MERGED_BASIC
                include "basic/islands.asm"
        ENDIF
