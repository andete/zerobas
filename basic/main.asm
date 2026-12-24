; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas — main.asm
; ===========================================================================
; A clean-room MSX1 BASIC, assembled as one contiguous slot-0 image that starts at
; BASIC_ORG in the reclaimed page-0 low region and runs through page 1 (to $7FFF).
; `pasmo basic/main.asm` is the whole interpreter build, and the merged main ROM
; (dist/zerobas-main-eu.ips/.bps) is this image spliced into C-BIOS. This file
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
; C-BIOS's code ends below BASIC_ORG in page 0, so BASIC is one image from BASIC_ORG
; up to $7FFF. The interpreter is label-based, so this org is the only base-dependent
; site in the source. It is a constant, not a variant selector.
;
; Defined before sysvars.inc, which sites the string-engine RAM layout (STRMAX /
; STRSCR / the temp ring; see docs/spec-basic-string-engine.md §5).
; Each generation has its own: BASIC follows the end of its C-BIOS. The fixed addresses
; further on (the pins) are the same on all.
    IF VDP = TMS99X8
BASIC_ORG:      equ     $2B5C
    ELSE
BASIC_ORG:      equ     $2BD8
    ENDIF

; SUB_BUILD distinguishes this main-ROM assembly from sub/sub.asm, which shares
; several body .inc files with it (bload-body.inc's ,R handoff differs by side).
SUB_BUILD       equ     0
                include "basic/sysvars.inc"
                include "basic/aliases-early.inc"   ; before any use

    IF $ > BASIC_ORG
                db      CBIOS_CODE_RUNS_PAST_BASIC_ORG__MOVE_BASIC_ORG_UP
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
                include "basic/dacmath.asm"
                include "basic/strmake.asm"
; zerobas-sub discovery recorder + dispatch helper.
                include "basic/subromcall.asm"
; The screen editor's cell helpers: low, because the sub-ROM readline tenant calls
; them from page 1 and main's own editing keys call them too.
; The KEY trap's BASIC half (es_latch); its event source is C-BIOS's keyboard scan.
; See basic/keytrap.asm.
                include "basic/keytrap.asm"
; Arrays, main-ROM glue half (basic/arrays.asm; docs/keywords/DIM.md): DIM/subscript parsing
; (needs `eval`) and the FAC<->element copy/coercion.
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
; rn_undefined -- RENUM's report text; read through p0cb from sub/pgmedit.asm.
rn_undefined:   db      "Undefined line ",0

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

; --- stk_room: raise Out of memory unless there is room to recurse ------------
; Returns CF set iff (the call site's SP - 2) > STREND + STK_EVAL_RESERVE, the
; threshold stk_guard (basic/expr.asm) tests, so a recursion arm and a factor refuse
; at the same byte; otherwise it raises. Preserves A, BC, DE, HL, IX, IY.
; The -2 in the constant: stk_guard's `sbc` sees the site's SP-2, here it sees SP-4
; (the return plus our pushed HL), so loading R-2 makes both tests mean
; "site SP - 2 > STREND + R".
; Evidence: evidence/deepexpr_probe.py.
stk_room:
                push    hl
                push    bc
                ld      bc,STK_EVAL_RESERVE-2   ; -2: our own pushed HL
                ld      hl,(STREND)
                add     hl,bc               ; CF = 0: STREND is far below $FF80
                pop     bc                  ; (POP touches no flag)
                sbc     hl,sp               ; CF iff SP is above it: room to recurse
                pop     hl
                ret     c
; out_of_memory: every Out of memory a statement or an expression runs into, as on the
; VG-8020: the stack of FOR, GOSUB and trap records is emptied, so a trapped one leaves the
; handler room to work in, and a RETURN there is `RETURN without GOSUB`. A typed ERROR 7 and
; Out of string space empty nothing. Evidence: probes/basic/basic_probe_memedge.py.
out_of_memory:
                in      a,($A8)             ; a math tenant may be in page 1: main (slot 0) back,
                and     $F3                 ; as raise_now does
                out     ($A8),a
                jp      oom_main            ; basic/program.asm

; --- sh_go_g: sh_go behind stk_room ---------------------------------------------
; The guarded entry of the string-heap gateway, for every op reached from an
; expression. In and out as sh_go; with no room for the call Out of memory is raised
; and the tenant is not entered.
sh_go_g:
                call    stk_room            ; keeps A (the op); no room: Out of memory is raised
                jp      sh_go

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
                jr      z,ndd_dev
                cp      '"'                 ; the staged copy's terminator
                jr      z,ndd_tape
                or      a
                jr      nz,ndd_lp
ndd_tape:
                pop     hl
                jp      tape_name           ; Z: the cassette, or 56 (basic/files.asm)
ndd_dev:                                    ; NZ: the disk arm, whose parse asks the cartridges
                or      a
                pop     hl
                ret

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

; --- the memory layout ---------------------------------------------------------
; Downward from the ceiling, as on the VG-8020: the file blocks with FILTAB's table, two
; bytes, MEMSIZ (the last byte of the string space), the string space, STKTOP (the stack
; below it), the variables. MEMSIZ and STKTOP are worked out here, when CLEAR, MAXFILES or
; the start-up changes something; everything else reads the two cells.

; mem_layout: A = MAXFILES, BC = the string space, DE = HIMEM -> DE = MEMSIZ, HL = STKTOP;
; CF: below 0. A disk machine's ceiling is lower than a HIMEM that CLEAR raised: a disk
; ROM is there when H.PHYD is no longer a RET.
mem_layout:
                push    af
                ld      hl,TXTMAX_NODISK
                ld      a,(H_PHYD)
                cp      $C9
                jr      z,mly_ceil
                ld      hl,TXTMAX
mly_ceil:
                pop     af
                or      a
                sbc     hl,de
                add     hl,de               ; CF iff HL < DE, and A kept
                jr      c,mly_top
                ex      de,hl
mly_top:
                ld      de,-FCH_CTXSZ
                inc     a                   ; file 0 has a block too
mly_lp:
                add     hl,de
                dec     a
                jr      nz,mly_lp
                dec     hl
                dec     hl
                ld      d,h
                ld      e,l
                or      a
                sbc     hl,bc
                ret

; mem_fit: is there room for BC bytes from the program's end to STKTOP = HL (CF as from
; mem_layout)? Keeps DE and HL. If not, Out of memory, with the GOSUB and FOR stack
; emptied and everything else as it was, as on the VG-8020.
; Evidence: probes/basic/basic_probe_memedge.py.
mem_fit:
                jr      c,mft_no
                push    de
                push    hl
                ld      de,(VARTAB)
                sbc     hl,de               ; (CF is clear)
                jr      c,mft_no
                sbc     hl,bc
                pop     hl
                pop     de
                ret     nc
mft_no:
                jp      out_of_memory

; mem_set: DE = MEMSIZ, HL = STKTOP. Keeps both.
mem_set:
                ld      (STKTOP),hl
                ld      (MEMSIZ),de
                ret

; maxf_set: MAXFILES = A, the string space as it is. Keeps HL.
maxf_set:
                push    hl
                push    af
                ld      hl,(MEMSIZ)
                ld      de,(STKTOP)
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l
                ld      de,(HIMEM)
                pop     af
                push    af
                call    mem_layout
                ld      bc,MAXF_ROOM
                call    mem_fit
                call    mem_set
                pop     af
                ld      (MAXF),a
                pop     hl
                ret

; fch_ctx_addr -- A = a channel, 0..MAXFILES -> HL = its block, from FILTAB's table.
; Clobbers A.
fch_ctx_addr:
                ld      hl,(FILTAB)
                add     a,a
                add     a,l
                ld      l,a
                jr      nc,fca_nc
                inc     h
fca_nc:
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ret

; heap_cells: the cells that follow from MEMSIZ: FRETOP = MEMSIZ (nothing in the string
; space), FILTAB = MEMSIZ + 2 with its table, and the next word (NULBUF) = FCB #0 + 9 =
; FILTAB + 2*(MAXF+1) + 9. Clobbers A, B, C, H, L.
heap_cells:
                ld      hl,(MEMSIZ)
                ld      (FRETOP),hl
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

; filtab_fill: entry (heap_cells' tail jump); the rest is float.asm ftf_a.
filtab_fill:
                push    de
                ld      hl,(FILTAB)
                ld      a,(MAXF)
                inc     a
                jp      ftf_a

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
; main-resident in page 1.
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
                include "basic/extdev.asm"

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
; Both ops go through the guarded gateway, which raises Out of memory when the stack
; has no room for the tenant.
; Evidence: evidence/freshape_run3.out.
fre_go:
                cp      SHOP_FREVAR
                jr      nz,frg_pool         ; FRE(s$)
                push    ix                  ; the mark (sh_go clobbers IX)
                call    sh_go_g             ; HL = the free variable space
                pop     de                  ; DE = the mark (pop keeps the flags)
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
                ld      hl,0                ; (a near-full machine: never negative)
                ret
frg_pool:
                jp      sh_go_g             ; FRE(s$): the string pool, no stack in it

; ===========================================================================
; Page-1 half of the per-site stack tests (docs/spec-basic-deepexpr-guard.md; the low
; half -- stk_room, sh_go_g, the str_eval_plus loop -- is above __MEAS_LOW_END). Each
; site below is reached by a call that replaces a call of the same size, so the
; bodies live here, past the last pin, beside fre_go.
; ===========================================================================


; --- DSKI$(d,s): read sector s into the buffer; the VALUE is "" ------------------
; Reached from ev_optab; dsk_core is in the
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
; The rest of page 1 is $00.
                ds      $8000 - $, $00


