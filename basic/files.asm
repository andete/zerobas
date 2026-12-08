; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; files.asm -- the main-ROM side of the Disk BASIC file-channel verbs, plus a number of
; other main page 1 routines.
; The disk work itself is done by disk.rom and the sub-ROM tenants; what is here is
; the head of each verb and the plumbing around it:
;   * the crossings into the disk ROM: chan_gate / chan_gate_bare (the presence gate
;     the channel verbs share), fopen_cross, hook_call, disk_error;
;   * the channel table and its helpers: init_filechan, fch_select, fch_check,
;     fch_do_close_ch, fch_close_all;
;   * the statement heads ex_files / ex_lfiles, ex_kill, ex_name,
;     ex_copy, ex_new / new_prog, ex_line, ex_input / input_common,
;     ex_strig_stmt, ex_on_interval;
;   * the BASIC-service entries for code outside BASIC (zb_frmevl, zb_chrgtr,
;     zb_frestr, zb_error) and basicint_6cf3, at a fixed address;
;   * variable and array access shortcuts (ev_f_keyed, str_eval_keyed, var_load_fac,
;     ary_resolve_fast) and the ASCII-file line reader (ascii_read_lines).
;
; FILES / LFILES -- list the root-directory file names.
;
;   FILES  ["[drive:]pattern"]   list the root directory on the SCREEN
;   LFILES ["[drive:]pattern"]   list it on the PRINTER, one entry per line
;
; Output format (black-box, real National CF-3300 Disk BASIC v1.0): each entry
; renders as the 8.3 name in a fixed 12-char field -- 8-char name (space-padded) +
; '.' + 3-char extension (space-padded). Deleted ($E5) and volume/sub-dir entries
; are skipped; the listing stops at the first free ($00) directory slot. The two
; verbs differ (docs/spec-basic-lfiles.md):
;   * FILES  packs as many fields as fit the active text width, separated by a
;     single space, wrapping on the live cursor column (CSRX) against the active
;     width (LINLEN), so it gives 2 per line at WIDTH 29 and scales to any width;
;   * LFILES prints one entry per line, each field followed by a trailing space
;     and CR/LF, with no wrap arithmetic: the wrap reads the SCREEN cursor and
;     width, and a printer moves neither.
;
; Evidence: docs/lptverb-msx1-characterization.md §4, §4.2 (empty volume
; `File not found`, both references).
; A filespec argument filters with 8.3 '*'/'?' wildcards; no match prints nothing
; and raises ERR 53 `File not found`, for FILES as well. An empty, mounted, writable
; volume takes the same arm.
;
; The walk and the emit are not here: they are ops of the sub-ROM page-1
; dirverb_tenant (sub/dirverb.asm, DISKOP_SEL_FILES / DISKOP_SEL_LFILES). A page-1
; tenant keeps page 0 mapped, so CHPUT and LPTOUT are both reachable, and print_crlf
; is pchar(13)+pchar(10) over a sink that is CHPUT whenever PRDEST=0, which exec_stmt
; guarantees at the top of every statement. What stays here is the head: the
; DISKSLOT_OK test, the eval-side filespec parse, one subrom_call and the statement
; tail.
;
; Divergences (own design, documented in basic/PROVENANCE.md §FILES):
;   * the disk-name / "Ok" framing is the REPL's, not emitted here;
;   * on a missing disk slot / mount / I-O error FILES/LFILES reuse load_error,
;     not a Disk-BASIC-specific message. Only the no-match / empty disposition is
;     reference-exact.
;
; Clean-room: original code. FILES/LFILES *semantics* + the 8.3 field layout and
; the one-entry-per-line printer form from the MSX-BASIC language reference and
; black-box CF-3300 observation; the FAT12 directory walk reuses the engine's
; primitives (read_sector, now in basic/fat-prim-body.inc on the tenant side,
; + the on-disk directory-entry layout, Microsoft FAT
; spec). No disassembly. See file-channel-protocol.md and basic/PROVENANCE.md
; §FILES.

; --- chan_gate: the channel verbs' disk-ROM presence gate --------------------
; Evidence: disk/docs/disk-code-home.md §1-§2.
; A diskless MSX answers `Illegal function call` for FILES/KILL/NAME because the
; handler is not there; the gate gives the same answer.
;
;   in   HL = the verb's hook cell
;   out  returns to the CALLER with CF set when a disk ROM claimed it, A =
;        DISKOP_STATUS; otherwise raises ERR 5 and never returns.
; One helper rather than an inline gate per verb.
;
; The claimed path returns A = DISKOP_STATUS and that is load-bearing: fopen_cross
; and kill_status decode A directly and do not reload the cell. A second
; claimed-path exit must hand A back the same way.
; No caller tests Cy after `chan_gate` (each loads `FN_RESUME` next or decodes A
; with `or a`/`cp`), so the claimed path may return with Cy as the crossing left it.
; Evidence: scratchpad/aliaswcell_probe.py, scratchpad/aliaswcell_run.out, scratchpad/disjoint_mainonly.out.
chan_gate:
                ld      (FOPEN_SEL),a       ; the caller's A is fopen_cross's
                                            ; selector. Every other gate's hook
                                            ; ignores it: FILES sets its own,
                                            ; DSKI$/DSKO$ pass theirs in A again.
cg_cross:
                ld      de,cg_back          ; call THROUGH HL: the cell is
                push    de                  ; `F7 <slot> <lo> <hi> C9`, so its own
                or      a                   ; `ret` lands here; unclaimed it is a
                                            ; bare `ret` and lands here at once
                ; the hook cells chan_gate's callers load into HL: fopen_cross, DSKF, and the
                ; COPY / FILES / KILL / NAME verbs
                ; z80flow: targets H_FOPEN H_DSKF H_COPY H_FILE H_KILL H_NAME
                jp      (hl)
cg_back:
                ; C-BIOS's CALSLT (which a hook's CALLF is) returns with interrupts off
                ; (`di`, no `ei`), so re-enable here.
                ei
                ; DISKOP_STATUS is a shared channel: the verb writes it last (disk.rom
                ; hk_claim_status) and nothing may run between that and this read.
                ld      a,(DISKOP_STATUS)   ; `ld` keeps Cy: the crossing's answer
                ret     c                   ; claimed -> A = the verb's status
cg_unclaimed:
                jp      gb_illegal          ; Illegal function call, trappable
                                            ; (ld a,5 / jp raise_error: interp.asm's
                                            ; tail)

; --- fopen_cross: the `$FE5D` open-hook crossing ------------------------------
; in   A = the FOPEN_SEL selector.
; out  A = DISKOP_STATUS, Z iff it is 0 (CF clear).
; Crosses H_FOPEN through chan_gate, which stores the selector as the last thing
; before the crossing (FOPEN_SEL aliases DISKOP_OP, so nothing may marshal through
; DISKOP_OP between the store and the cross). chan_gate keeps its own return point
; (cg_back) and inspects no caller frame, so the extra call level changes nothing.
; Evidence: scratchpad/errkeep2_probe.py.
fopen_cross:
                jp      gb_illegal          ; the disk ROM answers $FE5D in MS-BASIC's convention, not driven here yet
                ld      hl,H_FOPEN
                call    chan_gate           ; A = the selector, stored by the gate;
                or      a                   ; back with A = DISKOP_STATUS
                ret

; chan_gate_bare -- the same crossing as chan_gate, without storing A as FOPEN_SEL
; and without decoding the status: A / BC pass to the hook untouched (GET / PUT's op
; and channel) and it returns what the hook returned. Unclaimed, it raises ERR 5
; like the full gate.
; A verb added here must do no sector I/O unless its handler makes its own channel
; live first: GET / PUT do sector I/O through this gate and disk.rom's hk_dget calls
; back `fch_select` on the GET's own channel. When in doubt, take the full gate.
chan_gate_bare:
                ld      de,cgb_back
                push    de
                or      a                   ; CF = 0; unclaimed the cell is a
                                            ; bare `ret` and lands below at once
                ; the hook cells chan_gate_bare's callers load: FIELD (LSET / RSET), GET / PUT,
                ; CALL FORMAT
                ; z80flow: targets H_FIELD H_LSET H_RSET H_DGET H_FORM
                jp      (hl)
cgb_back:
                ret     c                   ; claimed -> back to the caller
                jr      cg_unclaimed        ; ERR 5, same face as the full gate

; --- ex_copy: COPY "src" TO "dst" ---------------------------------------------
; Calls the hook the way MS-BASIC does: HL = the text past the token, A = its first
; byte (CHRGTR's). The disk ROM does the rest (names, errors, exit through NEWSTT),
; so the same handler serves a foreign BASIC. A claimed cell never returns here; an
; unclaimed one is a bare `ret`.
; Evidence: scratchpad/AE_fbhook1.out.
ex_copy:
                call    zb_chrgtr
                call    H_COPY
                jp      gb_illegal

; --- seq_end: INPUT # / LINE INPUT # reached "the end" (Cy from the read) ------
; The end may also be a failed read (disk ejected mid-file): a failed DSKIO leaves
; its code in DISKOP_ERR, so a pending code is raised; else nothing read is ERR 55;
; else the item's bytes stand.
; raise_error resets SP, so the callers' pushes need no unwinding.
; Evidence: scratchpad/ejectsweep_run.out.
seq_end:
                call    se_pending          ; 0 without a disk ROM
                or      a
                jp      nz,raise_error      ; a failed read: its own code
                ld      a,(STRSCR)
                or      a
                jp      z,gp_past_eof       ; the end, and not one byte read -> 55
                ret

; --- disk_error: raise the last DSKIO failure's code, else the old face --------
; Evidence: docs/spec-basic-diskerr.md.
; Every post-tenant DSKIO-failure exit of the disk verbs comes here instead of
; load_error: with a code pending (the disk tenant's dskio_calslt mapped it, e.g.
; 70 for an empty drive) it is raised, so ON ERROR traps it and ERR/ERL read it;
; with none pending (a bad BPB after a successful read, an absent sub-ROM) the
; `load error` face is unchanged. The cassette exits keep load_error itself.
disk_error:
                call    se_pending          ; 0 without a disk ROM
                or      a
                jp      nz,raise_error
                jp      load_error

; --- ex_files / ex_lfiles --------------------------------------------------------
; Both verbs share ONE hook cell (H_FILE) and one body (hk_files in disk.rom), which
; tells them apart by A (1 = LFILES). They call H.FILE the way MS-BASIC does: HL = the text past the token;
; FILES with A = CHRGTR's byte, LFILES with A = 1 and CHRGTR's flags. The disk ROM
; decodes, raises its own errors and leaves through NEWSTT. There is one entry, so
; the presence gate cannot be skipped by a second head.
; Evidence: scratchpad/AE_fbfiles_entry.out, scratchpad/nodiskgap_probe.py.
ex_lfiles:
                call    zb_chrgtr
                ld      a,1                 ; LFILES (`ld` keeps CHRGTR's flags)
                jr      ef_call
ex_files:
                call    zb_chrgtr
ef_call:
                call    H_FILE              ; claimed: never back
                jp      gb_illegal          ; no disk ROM: Illegal function call
; df_notfound -- a filespec that matches nothing prints `File not found` on the
; SCREEN, for LFILES and for FILES alike. It uses raise_error, not load_error, so
; ERR reads 53 and ON ERROR traps it. The message is hosted in sub/errmsg.asm
; (em_file_notfound); err_msgtab[53] is the one-byte err_subhosted marker.
; Also reached from KILL's no-match. Evidence: docs/spec-basic-dskmsg.md §4,
; docs/dskmsg-msx1-characterization.md (the CF-3300 answers `File not found` for KILL too).
df_notfound:
                ld      a,53
                jp      raise_error

; BLOAD never goes through df_notfound's disk error path: its tenant files
; BL_STAT = 2 and the resident stub jumps to df_notfound above.

; ===========================================================================
; Sequential file channel. Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, A$                       read one field (to ',' or CR) into A$
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                         close the channel
; PRINT# reuses the screen PRINT item loop, redirected byte-by-byte to the channel
; via the PRDEST flag + the `pchar` sink (basic/print.asm). Every disk channel's
; bytes live in disk.rom (its FCB, one row per channel).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once (FCH_CEIL is 15, the reference's
;     ceiling), the table being dynamic so unused channels cost nothing. Channel
;     numbers are range-checked to MAXF. The per-channel charge (50 B out of
;     FRE(0), vs the reference's 267) is a deliberate divergence.
;   * a value longer than STRMAX is truncated (the string layer's own limit).

; --- OPEN lives in sub/filestmt.asm --------------------------------------------
; ex_open / do_open and every arm only OPEN reaches (the disk modes, LPT: / CRT: /
; GRP:, CAS:, the AS clause, the header stamp) are fo_* in sub/filestmt.asm
; (SUBROM_IDX_FILESTMT); main's ex_open is one shared byte in front of ex_file
; (basic/program.asm). What stays here is what other verbs or disk.rom also reach:
; fname_expr, pdfcb_resume, dev_cmp and the device names, fopen_cross, the fch_*
; channel helpers -- and oo_parse_reclen, which tests/test_open_len.py drives on the
; main image.
; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; NEW and LOAD each call H.STKE once; the cold boot's early reset enters at
; new_prog_quiet, its H.STKE comes after the banner.
; Evidence: tools/pin_plan.py.
new_prog:
                call    hstke
                call    hrunc               ; NEW (and LOAD's ASCII path)
new_prog_quiet:
                xor     a
                ld      (CONTVALID),a       ; NEW wipes the program -> no CONT resume
                ld      (TRACEFLAG),a       ; NEW is the only thing that clears TRON
                ; The base is TXTTAB as it stands: a program may have moved it
                ; (`POKE &HF677,&HC0:POKE &HC000,0:NEW` puts the program at $C001).
                ; The cold start seeds $8001.
                ld      hl,(TXTTAB)
                ld      (PRGEND),hl         ; end marker sits at the base
                ld      (hl),a              ; $0000 end marker at the base (A = 0)
                inc     hl
                ld      (hl),a
                jp      vars_reset          ; rebase the scalar and array regions
; --- hstke / hrunc: call H.STKE ($FEDA) / H.RUNC ($FECB), every register kept ---
; Software hands BASIC work through these hooks (MemMan's installer points H.STKE at
; its own code and restarts BASIC; a stock disk ROM patches H.RUNC in its INIT and
; rebuilds BASIC's memory layout from there). H.STKE is called on CLEAR, NEW, LOAD,
; RUN, a typed program line and an error, and once at the start of BASIC after the
; banner; never on a direct statement, GOTO, STOP, CONT or END. H.RUNC is called on
; NEW, a typed program line and RUN, and once in the cold start after the cartridge
; scan; not on CLEAR, MAXFILES, a direct statement or a direct error.
; Every register is kept: a hook may clobber anything, and the call sites sit
; mid-routine with live registers.
; --- layout_from_himem: MS-BASIC's memory layout below HIMEM ------------------
; A stock disk ROM reads it (through H.RUNC) to rebuild the layout under the HIMEM it
; lowers. The rule, as the VG-8020 has it at HIMEM $F380 and $DF95 alike:
; MEMSIZ = HIMEM - $218, FRETOP = MEMSIZ, FILTAB = MEMSIZ + 2 and its next word
; MEMSIZ + $0F, STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2.
; This is the cold start's fallback only (MAXFILES 1, string space 200 are the boot
; values); from the first clear_vars on, sh_ctl_reset (STKTOP) and heap_cells
; (MEMSIZ / FRETOP / FILTAB / NULBUF) keep the cells by the general rule, through
; CLEAR and MAXFILES.
; Out: HL = STKTOP. Clobbers AF, DE.
; Evidence: scratchpad/AE_hrunc_when.out, scratchpad/AE_nmshost_sysdata.out, scratchpad/stke_memman.out.
layout_from_himem:
                ld      hl,(HIMEM)
                ld      de,-$218
                add     hl,de
                ld      (MEMSIZ),hl
                ld      (FRETOP),hl
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                ld      de,$0D
                add     hl,de
                ld      (FILTAB+2),hl
                ld      hl,(MEMSIZ)
                ld      de,-200
                add     hl,de
                ld      (STKTOP),hl
                dec     hl
                dec     hl
                ld      (SAVSTK),hl
                inc     hl
                inc     hl
                ret
hrunc:
                push    hl
                ld      hl,H_RUNC
                jr      hook_call
hstke:
                push    hl
                ld      hl,H_STKE
hook_call:
                push    af
                push    bc
                push    de
                push    ix
                push    iy
                call    hook_jp
                pop     iy
                pop     ix
                pop     de
                pop     bc
                pop     af
                pop     hl
                ret
hook_jp:        jp      (hl)
; --- store_line: the line STORE's resident marshalling shim (the lineedit tenant
; does the store / delete, relink and vars_reset; basic/program.asm's header) ---
store_line:
                call    hstke               ; a typed line, once
                call    hrunc               ; a typed line, once
                call    rnd_reset           ; a typed line restarts RND, as CLEAR does
                xor     a
                ld      (CONTVALID),a       ; editing the program invalidates CONT
                ld      (SL_NUM),bc
                ld      (SL_TOK),hl
                xor     a                   ; LE_OP_STORE = 0
                call    le_call_op          ; A = LE_STATUS, Z = ok
                ret     z                   ; ok (tenant already relinked +
                                            ; vars_reset)
                cp      8                   ; a bare number naming no line
                jp      z,raise_error       ; is ERR 8, trappable (as the VG-8020)
                ld      a,$CC               ; out-of-memory landmark (distinct byte)
                jp      err7_mark           ; ERRMARK := A, then ERR 7 --
                                            ; gosub_stk_over's own tail, verbatim
basicint_play:                              ; the pinned $73E5's target (header:
                call    pl_args             ; basic/missing.asm)
bp_ret:
                ret                         ; back to the game's `call $73E5`
arl_getbyte:
                ld      hl,(ARL_GETBYTE)
                ; every store to ARL_GETBYTE: the byte sources of ascii_read_lines
                ; z80flow: targets dsk_agetbyte cal_getbyte linebuf_getbyte fat_io_seqbyte cas_in_getbyte chget_getbyte
                jp      (hl)
; --- sep_eval: str_eval_paren's recursion, behind stk_room ----------------------
; in/out: as str_eval, except that a refusal returns CF clear (the paren arm's
; own decline) with ERR 7 deferred. The `jp` keeps str_eval's frame where the
; `call str_eval` it replaces put it: 6 B a level.
sep_eval:
                call    stk_room
                jp      c,str_eval
                ret                         ; CF clear: decline, HL kept
; dev_cas -- the device name the "CAS:" tests compare against (dev_cmp's 0-terminated
; prefix: BLOAD, LOAD, RUN, SAVE, BSAVE, OPEN). Read by absolute address only
; (`ld de,dev_cas`). Evidence: spec-bload-r.md §5.
dev_cas:
                db      "CAS:",0
; --- str_snapshot_ro: a READ-ONLY operand's snapshot ---------------------------
; For a function that only READS its string arguments (INSTR): a SCALAR variable is
; used in place, an owned temp is kept (op 16), anything else -- an array element, a
; literal, RVDESC -- is copied. Measured on the VG-8020. A scalar's slot cannot move while the next argument
; is evaluated: a new scalar is added AFTER the existing ones (only the arrays
; shift, which is why an element is still copied), and a GC rewrites the descriptor
; in place. Callers: low region.
;
; eval_slhs -- `eval` for an expression whose FIRST operand, a string, the caller
; has already evaluated: STRPTR = it, HL = the relop after it. Joins ev_logic exactly
; where its own string probe would: the sentinel, a [guard] for cl_str to drop, then
; the relational level and looser (`INKEY$="A" AND X` too).
; Evidence: scratchpad/catcopy_measure.out.
eval_slhs:
                push    ix
                call    set_factyp2
                call    evl_slhs
                jp      eval_tail           ; basic/expr.asm: eval's own exit
evl_slhs:
                push    hl                  ; the cursor
                ld      h,1
                ex      (sp),hl             ; [sentinel]: ev_logic's, every level joins
                push    hl                  ; [guard], dropped by cl_str
                jp      cl_str

; --- inpc_cont / inpc_redo_p1: INPUT's two re-reads ------------------------------
; inpc_cont: the variable list wants more and the typed line ran out. As the
; VG-8020, it asks for the REST with `?? ` and goes on with the NEXT variable
; (`INPUT "P4";D,E,F` typed `1`, `2`, `3` on three lines is 1 2 3).
; HL = the program text at that variable.
; Evidence: scratchpad/inputcont_measure.out.
inpc_cont:
                ld      a,'?'
                call    CHPUT
                call    inpc_print_q        ; `?? `
                push    hl
                call    inp_readline
                pop     hl
                jp      inpc_vloop
; inpc_redo_p1: ?Redo from start, then the WHOLE statement again, its prompt
; included (the VG-8020 shows `P1? ` after the ?Redo). SAVTXT is this statement's
; untouched start (exec_stmt captures it on entry), so re-executing it prints the
; prompt as the first time. A bad field on a `??` line comes here too, and starts
; over from the first variable. Stack: [varstart] over the return-free jp.
inpc_redo_p1:
                ld      hl,msg_redo
                call    print_msg           ; "?Redo from start" (CRLF emitted)
                pop     bc                  ; drop varstart
                ld      hl,(SAVTXT)
                jp      exec_stmt

;   in: STRPTR = the operand.  out: HL = STRPTR = the descriptor to use.
str_snapshot_ro:
                ld      hl,(STRPTR)
                ld      de,(VARTAB)
                or      a
                sbc     hl,de
                jp      c,str_snapshot_arg  ; below the scalars -> copy unless a temp
                ld      hl,(STRPTR)
                ld      de,(ARYTAB)
                or      a
                sbc     hl,de
                jp      nc,str_snapshot_arg ; an array element or above -> as before
                ld      hl,(STRPTR)         ; a scalar: use it where it is
                ret

; --- ary_resolve_fast: apsub_close's engine call, a ONE-subscript read of an ----
; array that EXISTS answered here in main, avoiding the round trip through the
; sub-ROM tenant (aeng_resolve -> ary_resolve), which costs far more than the walk
; and the address. Anything else -- another op, k subscripts, a negative or
; out-of-range subscript, an array not yet DIMmed (auto-DIM), a descriptor with a
; different ndim -- goes to ary_engine_call untouched, which raises or allocates.
; The walk is ary_find's (sub/arrays.asm: [name0][name1][type]
; [ndim][stride:2][bounds][data], name0 0 = the end) and the address is
; aryr_loop_done's data + subscript * elsize (string 3, numeric = its type).
; Out: as ary_engine_call's OK exit -- ARY_ADDR, ARY_ERR 0, A 0, Z, CF clear.
ary_resolve_fast:
                ld      a,(ARY_NIDX)
                dec     a
                ld      hl,ARY_OP
                or      (hl)                ; Z iff RESOLVE (op 0) of ONE subscript
                jp      nz,ary_engine_call
                ld      hl,(ARY_IDXP)
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the subscript
                bit     7,d
                jp      nz,ary_engine_call  ; negative: the tenant's Illegal function call
                ld      bc,(ARY_KEY)        ; B = name0, C = name1 (aeng_resolve's load)
                ld      hl,(ARYTAB)
arf_lp:
                ld      a,(hl)
                or      a
                jp      z,ary_engine_call   ; not found: the tenant auto-DIMs it
                cp      b
                jr      nz,arf_skip
                inc     hl
                ld      a,(hl)
                inc     hl
                cp      c
                jr      nz,arf_back2
                ld      a,(ARY_TYPE)
                cp      (hl)
                jr      z,arf_found         ; HL = descriptor + 2
arf_back2:
                dec     hl
                dec     hl
arf_skip:
                push    de
                push    hl
                ld      de,4
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the cached stride
                pop     hl
                add     hl,de               ; the next descriptor
                pop     de
                jr      arf_lp
arf_found:
                inc     hl
                ld      a,(hl)              ; ndim
                dec     a
                jp      nz,ary_engine_call  ; k dimensions: the tenant's Subscript out of range
                inc     hl
                inc     hl
                inc     hl                  ; HL -> bounds[0], past the cached stride
                ld      a,(hl)
                inc     hl
                sub     e
                ld      a,(hl)
                inc     hl                  ; HL = data start
                sbc     a,d                 ; CF iff bound < subscript
                jp      c,ary_engine_call   ; over the bound: the tenant raises it
                ex      de,hl               ; HL = subscript, DE = data start
                ld      a,(ARY_TYPE)
                cp      1
                jr      nz,arf_num
                ld      b,h
                ld      c,l
                add     hl,hl
                add     hl,bc               ; a string element: [len][ptr:2]
                jr      arf_addr
arf_num:
                add     hl,hl
                rrca
                cp      1
                jr      nz,arf_num          ; 2 / 4 / 8 bytes: 1 / 2 / 3 doublings
arf_addr:
                add     hl,de
                ld      (ARY_ADDR),hl
                xor     a
                ld      (ARY_ERR),a         ; A 0, Z, CF clear: ary_engine_call's OK exit
                ret
; --- ev_f_keyed: ev_f for a NUMERIC name cl_opnd_lo has already keyed ------------
; In: BC = key, IX = past the name, VARTYPE numeric. ev_f's own guard first (it
; leaves AS the factor on a refusal, so nothing may be pushed before it), then
; ev_f_var's tail: `(` -> an array element, else the scalar (check_vartype_num is
; moot: a string name never comes here).
ev_f_keyed:
                call    stk_guard           ; HL clobbered, BC kept
                push    ix
                pop     hl
                ld      a,(hl)
                cp      '('
                jp      z,ev_f_arr
                ld      a,(VARTYPE)
                jp      var_load_fac

; --- str_eval_keyed: str_eval for a STRING name cl_opnd_lo has already keyed -----
; In: BC = key, HL = past the name. str_eval_one's string-variable arm from just
; after its var_name_key (seo_keyed, basic/strvar.asm), then str_eval's `+` tail --
; what str_eval_ix would have done from the name.
str_eval_keyed:
                call    seo_keyed
                ret     nc
                jp      str_concat_tail

; --- var_load_fac: BC=key, A=type -> FAC set, FACTYP=type, DE=int16 fast ----
; path (same sticky-FACTYP + flt_int_result contract ev_f_float uses for
; literals). An unset variable reads back as 0 (MSX auto-init).
; Clobbers A, B, C, D, E, H, L.
var_load_fac:
                push    af                  ; stash the target type across the call
                call    var_find_typed      ; BC,A -> CF/HL
                jr      c,vlf_found
                pop     af                  ; A = target type (unset -> zero value)
                ld      (FACTYP),a
                cp      2
                jp     z,vlf_unset_int
                ; lead byte 0 -> float zero, DE = 0: shares expr.asm's ecpst_zero
                ; tail (`xor a / ld (FAC),a / jp ret_de0`).
                ; fac_zero_mantissa is deliberately not called here: `A!=B!` on an
                ; unset B! re-packs through widen_rhs_operand + round_single_and_pack,
                ; whose own zero exit is already canonical. It is needed the day a
                ; consumer reads FAC without re-packing (MKS$ / MKD$ do:
                ; docs/spec-basic-faczero.md §5).
                jp      ecpst_zero
; (vlf_unset_int = vptr_none: its equ is in basic/aliases-early.inc)
; Evidence: tools/dupspan_indep.py.
vlf_found:
                pop     af                  ; A = type (== the entry's own stored type)
                inc     hl
                inc     hl
                inc     hl                  ; HL -> value field (entry+3)
; vlf_value: A = type (2/4/8), HL = a value field -> FACTYP = A, DE = the int16
; (type 2) or FAC = the float + flt_to_int16's DE. ev_f_arr (arrays.asm) joins
; here with an array element's address.
vlf_value:
                ld      (FACTYP),a
                cp      2
                jr      z,vlf_found_int
                ld      c,a                 ; C = byte count (4 single / 8 double)
                ld      b,0
                ld      de,FAC
                ldir                        ; HL = value field (source), DE = FAC
                jp      flt_to_int16        ; DE = int16 fast path (tail call)
vlf_found_int:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ret
; A statement handler: page 1 is always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                call    inc_skip_paren      ; past the STRIG selector byte; Z iff `(`
                jp      nz,trap_syntax
                call    inc_eval            ; DE = n; HL past the expression
                call    get_byte_arg        ; A = E = n (ERR 6 > int16, ERR 5 > 255/neg)
                cp      5                   ; triggers 0..4
                jp      nc,gb_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                push    de                  ; the exec-continue cursor
                ld      b,a
                cp      ZTS_ON
                jr      nz,tt_noseed        ; not enabling
                ld      a,(hl)
                and     ZTS_STATE_MASK
                cp      ZTS_ON              ; ZF=1 iff already ON -> not a transition
                jr      tt_flag
tt_noseed:      xor     a                   ; ZF = 1 -> do not seed
tt_flag:        push    af                  ; carry the decision across set_state
                ld      a,b                 ; A = the new state
                call    set_state           ; maintains the TRAPENA "# ON" count
                pop     af
                jr      z,tt_px
                set     6,(hl)              ; seed the edge shadow (ZTS_SHADOW)
tt_px:          jp      pop_exec

; Reached only from ex_on (basic/program.asm, page 1) by `jp c`.
    IF TRAPS_T5
; --- ON INTERVAL = <expr> GOSUB [<line>] -----------------------------------------
ex_on_interval:
                call    skip_eq             ; A = the next non-blank; Z iff `=`
                jp      nz,trap_syntax      ; `ON INTERVAL GOSUB 800` -> ERR 2
                inc     hl
                call    eval_addr           ; DE = n (checked address domain)
                call    check_fperr_only    ; outside -32768..65535 -> Overflow (ERR 6)
                ld      a,d
                or      e
                jp      z,gb_illegal        ; ON INTERVAL=0 -> Illegal function call
                ld      (ZINTVAL),de        ; the period...
                ld      (ZINTCNT),de        ; ...and RELOAD the live counter
                ld      de,ZTRAP+ZTI_INTERVAL*ZTRAP_ENTSZ+1
                jp      tt_eos_gosub        ; GOSUB [<line>], as ON STOP's (low region)
    ENDIF

; rl_inl_bios / rl_pin_bios -- the BIOS line reads' LINTTB marks, as the VG-8020's (docs/bios/PINLIN.md
; R-L-ABOVE / R-L-ENTERLT), around read_line /
; read_line_col1; bil_go (basic/biosfnk.asm) calls them with page 1 = main ROM. INLIN / QINLIN first
; leave the row ABOVE the cursor's LINTTB $AF (row 1 has none), so the line read starts on the call's
; own row even when the row above ran on into it; PINLIN does not. On Enter the line's last row (the
; row above the cursor Enter left at column 1 of the next row; row 23 after the bottom row's scroll)
; gets $AF. The carry (CTRL+STOP / CTRL+C) and F ride through. BASIC's own reads (the prompt, INPUT,
; AUTO) call read_line directly.
; Evidence: scratchpad/XLIN3_run4.out.
rl_inl_bios:
                ld      a,(CSRY)
                dec     a
                call    nz,rlb_mark         ; LINTTB[row - 1] := $AF
                call    read_line
                jr      rlb_enter
rlb_enter:
                ret     c                   ; CTRL+STOP / CTRL+C: bil_stop marks its own
                push    af
                ld      a,(CSRY)
                dec     a                   ; the line's last row
                call    rlb_mark
                pop     af
                ret
rlb_mark:                                   ; A = row (1-24): LINTTB[A] := $AF
                ld      hl,LINTTB-1
                add     a,l                 ; (LINTTB + 24 stays in its page)
                ld      l,a
                ld      (hl),$AF
                ret

; Fixed address $6CF3: games drop BLOAD,R's return address and `jp $6CF3`, the reference's continuation,
; which then runs the rest of the statement as a `ret` would. Ours is load_handoff's tail (lh_back).
; --- ev_f_nonlet_far: a factor that is no letter, no literal token ---------------
; ev_f_nonlet's head: `&` goes to evnl_amp; NOT is handled here; anything else returns to
; ev_f_nonlet's digit / missing-operand tail.
; Evidence: scratchpad/basicint_probe.out.
ev_f_nonlet_far:
                cp      '&'                 ; `&B` stays TEXT in the line
                jp      z,evnl_amp
                cp      NOT_TOKEN
                jp      nz,evnl_digits
; NOT where an operand of another operator begins: `2*NOT 0`, `2+NOT 0=0`, `-NOT 0=1`. The VG-8020
; takes NOT there as at an expression's start (over a whole comparison-level expression) and its
; result is the operand: -2, 2, 1. At an expression's start basic/expr.asm's cl_opnd_lo takes NOT
; and never gets here.
; Evidence: scratchpad/KOP_run1.out.
                inc     ix                  ; past NOT
                call    evnf_rel            ; DE / FAC = the comparison-level operand
                ld      a,(FACTYP)
                cp      2
                call    nz,fac_to_int_strict_reset ; -> int16 (Overflow deferred), FACTYP 2
                ld      a,e
                cpl
                ld      e,a
                ld      a,d
                cpl
                ld      d,a                 ; DE = ~DE, NOT's own complement
                ret

; the climber's entry at the relational level (expr.asm's ev_logic / ev_e shape: the
; caller's return address, THEN the sentinel, then the loop, which returns at it)
evnf_rel:
                ld      h,CL_REL-1          ; a relational and tighter join
                push    hl                  ; [sentinel]
                jp      cl_opnd_lo          ; NOT and a string comparison may begin it

; init_ceil -- init's text-ceiling choice. Picks the diskless ceiling unless a disk ROM lowered HIMEM.
init_ceil:
                ld      hl,TXTMAX_NODISK
                ld      de,(HIMEM)
                ld      a,d
                cp      high TXTMAX
                jr      nc,bh_store         ; HIMEM not lowered: the diskless ceiling
                ld      hl,TXTMAX           ; a disk ROM lowered it: the disk ceiling
bh_store:
                ld      (TXTCEIL),hl        ; (`ld` leaves the flags: CF still says)
                jp      nc,bh_himem         ; NC: HIMEM := the ceiling
                ex      de,hl               ; C: keep the HIMEM the disk ROM lowered
                jp      bh_himem
; zb_frmevl -- FRMEVL ($4C64) for code outside BASIC: HL = the text in; out: HL past the expression,
; the value in DAC typed by VALTYP ($F663 = FACTYP) in the reference's shapes. A string: DAC+2 = its
; [len][address] descriptor, VALTYP 3 (only when the string IS the expression: anything after it but an
; end, as in `"A"="B"`, takes the numeric path from the start, as ev_usr does). A number: ev_logic's
; FACTYP, an integer at DAC+2 with DAC+0..1 = 0, a float already the whole DAC (FAC is DAC, BCD).
; IX kept. Clobbers A, BC, DE.
zb_frmevl:
                push    ix
                push    hl
                pop     ix
                call    ev_sp               ; leading blanks skipped, as MS-BASIC's FRMEVL (`AS "B"`, `TO "B"`)
                or      a
                jp      z,zf_missop         ; nothing there: Missing operand, as MS-BASIC's FRMEVL
                cp      ':'                 ; (`KILL` alone: 24 on the CF-3300)
                jp      z,zf_missop
                push    ix                  ; the expression's start
                call    str_eval_ix         ; CF = a string, HL past it
                jr      nc,zf_num
                push    hl
                pop     ix
                call    ev_sp               ; A = the byte after it
                ; An OPERATOR after the string (GT_TOKEN $EE .. IDIV_TOKEN $FC: a comparison, arithmetic,
                ; logic) goes the numeric way; ANY other byte ends the expression, as MS-BASIC's FRMEVL
                ; stops there (NAME's `AS` and COPY's `TO` follow a name).
                cp      GT_TOKEN
                jr      c,zf_str
                cp      IDIV_TOKEN + 1
                jr      c,zf_num            ; an operator: a comparison or the like -- the numeric way
zf_str:
                pop     af                  ; drop the start
                ld      de,(STRPTR)
                ld      (DAC+2),de          ; the descriptor's address
                ld      a,3
                ld      (FACTYP),a          ; VALTYP 3
                jr      zf_out
zf_num:
                pop     ix                  ; back to the start
                call    set_factyp2         ; as eval: ev_logic writes FACTYP only for a non-integer
                call    ev_logic            ; DE = the value, FACTYP its type
                call    factyp_is2          ; Z iff an integer
                jr      nz,zf_out           ; a float is already in DAC
                ld      hl,0
                ld      (DAC),hl
                ld      (DAC+2),de
zf_out:
                push    ix
                pop     hl                  ; HL past the expression
                pop     ix
                ret
; ev_dskf_body -- DSKF(d)'s evaluator side. in: DE = the drive. out: DE = the free clusters, FACTYP 2.
ev_dskf_body:
                ; The body is in disk.rom as `hk_dskf`; this is the argument hand-off and the call.
                ; H.DSKF is called as MS-BASIC calls it, so one disk ROM serves both BASICs: the drive
                ; EVALUATED in DAC+2 with VALTYP 2, the answer back in DAC, from a routine whose `call`
                ; word the handler drops (dskf_hook). A deferred argument error counts nothing and calls
                ; no hook.
                ; IX and IY are guarded around the call: the count's sector reads and the handler's
                ; CALLF clobber them, and the evaluator needs both back.
                ld      a,(FPERR)
                or      a
                jr      nz,edf_zero
                ld      (FAC+2),de          ; DAC+2 := the drive
                ld      hl,0
                ld      (FAC),hl
                call    set_factyp2         ; VALTYP 2
                push    ix
                push    iy
                call    dskf_hook           ; the handler returns past it, the count in DAC
                pop     iy
                pop     ix
                ld      de,(FAC+2)          ; DE = free cluster count
                ret
edf_zero:
                ld      de,0
                ret
dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call
                ; (The range rule -- 5 for a value that is not a byte, 62 for a byte that is no drive -- lives
                ; with the body, disk/kernel-rdblk.asm hk_dskf.)
; --- helpers for ni_numitem (basic/vars.asm) ---
; ni_isdisk -- Z = the live INPUT channel is a DISK one (its byte source fat_io_seqbyte). Clobbers DE, HL.
ni_isdisk:
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                ret
; ni_take -- A = the device's next byte, RAW (no CR-LF rule: ni_numitem applies its own); CF = the end. A disk is
; H_CHIN op 1 (disk/fat.asm hk_chin), any other device its ARL_GETBYTE source. Clobbers BC, DE, HL.
ni_take:
                call    ni_isdisk
                jp      nz,arl_getbyte
                ld      a,1
                jp      din_call
; ni_peek -- A = the next byte, NOT consumed; CF = none. A disk: H_CHIN op 2 (din_peek, EOF's test). The tape's:
; take it, then hold it in cal_getbyte's own put-back (CAL_SAVE + CAL_NEEDFILL bit 7); the next
; arl_getbyte returns it. Clobbers BC, DE, HL.
ni_peek:
                call    ni_isdisk
                ld      a,2
                jp      z,din_call
                call    arl_getbyte
                ret     c
                ld      (CAL_SAVE),a
                ld      hl,CAL_NEEDFILL
                set     7,(hl)              ; (ld / set leave CF clear)
                ret
; ni_put -- A = a data byte -> STRSCR (a full one is dropped, reading goes on).
ni_put:
                ld      c,a
                ld      hl,STRSCR
                ld      a,(hl)
                cp      STRMAX
                ret     nc
                inc     (hl)
                ld      e,(hl)
                ld      d,0
                add     hl,de
                ld      (hl),c
                ret
; zb_chrgtr -- CHRGTR ($4666) for code outside BASIC: HL advanced past blanks to the next byte, A = it;
; Z = the statement's end (':' or 0), C = a digit '0'..'9' (the TH's contract). Clobbers nothing else.
zb_chrgtr:
                inc     hl
zc_lp:
                ld      a,(hl)
                cp      ' '
                jr      nz,zc_got
                inc     hl
                jr      zc_lp
zc_got:
                cp      ':'                 ; Z on ':'; NC from ':' up
                ret     nc
                or      a                   ; Z (and P/V, NC) on the end byte -- the VG-8020's F $44
                ret     z
                cp      '0'
                ccf                         ; C on '0'..'9' (F $23, the VG-8020's)
                ret
; zb_frestr -- FRESTR ($67D0) for code outside BASIC: VALTYP ($F663) must be 3 (else Type mismatch,
; as the reference); DAC+2 = a string descriptor; if it is the top temporary (TEMPPT - 3, the published
; TEMPST stack) it is popped. out: HL = the descriptor. Clobbers A, DE.
zb_frestr:
                ld      a,(FACTYP)
                cp      3
                jp      nz,type_mismatch_error
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the top temporary's slot
                ld      de,(DAC+2)          ; DE = the descriptor
                or      a
                sbc     hl,de
                ex      de,hl               ; HL = the descriptor
                ret     nz                  ; not the top temporary: nothing to free
                ld      (TEMPPT),hl         ; popped: TEMPPT := its slot
                ret
; zb_error -- ERROR ($406F) for code outside BASIC: the code comes in E (MS-BASIC's), raise_error
; takes A. Never returns.
zf_missop:
                ld      e,24                ; Missing operand (falls into zb_error)
zb_error:
                ld      a,e
                jp      raise_error

    IF BASICINT_PINS
                ds      $6CF3 - $, $00
basicint_6cf3:
                jp      lh_back
    ENDIF

; dev_cmp -- case-insensitive compare of the string at (HL) against the
; 0-terminated device name at (DE). Match: Z, HL advanced past the prefix.
; Mismatch: NZ, HL unchanged. Clobbers A, C, DE.
dev_cmp:
                push    hl                  ; save the start for the mismatch restore
dcmp_lp:
                ld      a,(de)
                or      a
                jr      z,dcmp_hit          ; hit the 0 term -> full prefix matched
                ld      c,a                 ; expected (uppercase) char
                ld      a,(hl)
                call    upcase
                cp      c
                jr      nz,dcmp_miss
                inc     hl
                inc     de
                jr      dcmp_lp
dcmp_hit:
                pop     bc                  ; discard the saved start (keep advanced HL)
                xor     a                   ; Z set
                ret
dcmp_miss:
                pop     hl                  ; restore HL to the string start
                ld      a,1
                or      a                   ; NZ
                ret

; dev_lpt / dev_crt / dev_grp stay in main page 1: sub2's fs_open hands their addresses to
; dev_cmp through p0cb, and dev_cmp reads (DE) with main's page 0 mapped.

dev_lpt:        db      "LPT:",0
dev_crt:        db      "CRT:",0
dev_grp:        db      "GRP:",0

; --- fname_expr: a filename ARGUMENT is a string EXPRESSION ------------------
; Evidence: docs/spec-basic-fnexpr.md; the non-string face docs/spec-basic-fnexpr2.md §3.
; Wherever a filename is accepted, any string expression is (`OPEN A$ AS #1`, `OPEN A$+".DAT"`,
; `OPEN(A$)`), and a string literal is itself a string expression, so `str_eval` serves both.
; `parse_disk_fcb` walks (HL) to a '"' and is source-agnostic; it is shared byte-identically with
; the sub-ROM tenant, so it stays unchanged and takes the staged copy built here.
;
;   in:  HL -> the filename argument (leading spaces are skipped here)
;   out: HL -> a staged, '"'-terminated copy of the name at STRSCR+1;
;        (FN_RESUME) = the text cursor just past the expression.
;        Does NOT return if the operand is not a string -> els_tc_common.
;   Clobbers A, BC, DE.
;
; A non-string operand answers Type mismatch (OPEN 5 AS #1 / KILL 5 / SAVE 5 / LOAD 5 / BLOAD 5 /
; FILES 5, on the CF-3300), but the operand is EVALUATED first and its own fault wins: `SAVE 1/0` and
; `OPEN 1/0 AS #1` answer Division by zero. So the exit is `els_tc_common`: eval the operand as
; numeric -> check_expr_errors (its own fault aborts) -> ERRMARK $DD means nothing parsed ->
; stmt_error -> else type_mismatch_error. `els_typecheck` and `elas_typecheck` each pop their own
; saved word and fall into it; this caller has none to pop, so it enters at the common label. The
; dead return address left on the stack is discarded by raise_error's `ld sp,(SAVSTK)` unwind, which
; every exit from there takes.
;
; A bare `SAVE` / `LOAD` / `BLOAD` with no argument answers `Missing operand in 10` on the CF-3300;
; here it is a raised `Syntax error`, since `Missing operand` is not a message this path has.
;
; STRSCR is a single shared scratch. Its other tenant is `read_into_strscr` (INPUT# / LINE INPUT#,
; below): a filename parse happens at a statement head and `read_into_strscr` runs inside an already
; open INPUT#, so the two never nest. Every caller consumes the staged copy with `parse_disk_fcb`
; (a pure walk into DISK_FCB_NAME) before it touches the drive; `do_name`'s second operand is the
; exception and carries its own argument at the site.
; The self-overlap is benign: `OPEN INPUT$(2,#1) AS #1` has str_eval fill STRSCR itself, so
; RVDESC.ptr IS STRSCR+1 and the `ldir` below runs with HL == DE, copying each byte onto itself;
; the terminator is appended past the end as usual.
; Skipping leading spaces is this routine's job (`SAVE A$` hands str_eval a space otherwise, which
; is not a string operand). do_files keeps its own skip: it READS the skipped byte to decide
; whether there is an argument at all.
; --- pdfcb_resume: parse_disk_fcb, then HL := FN_RESUME -------------------------
; Resumes past the whole EXPRESSION rather than past a quote in the staging buffer.
; Same contract as parse_disk_fcb (raises on a bad name; clobbers A,B,C,DE,HL).
pdfcb_resume:
                call    parse_disk_fcb
                ld      hl,(FN_RESUME)
                ret

; --- pdf_baddrive: a drive past B: -> ERR 62 `Bad drive name` -----
; The body lives in the low region beside pdf_badname (basic/str-engine.asm). A drive past B: raises
; 62 (C: .. H: and Q: on the CF-3300) on OPEN, KILL, SAVE, FILES and RUN; A:, a: and B: (its phantom
; drive, which waits for a disk) are not errors. Bound per build as pdf_badname is: sub/bload.asm
; keeps bl_load_error for BLOAD.

; Evidence: scratchpad/drvname_run.out.
fname_expr:
                call    skip_spaces         ; leading spaces are this routine's job
                call    str_eval            ; STRPTR -> [len][ptr]; HL past the expr
                jp      nc,els_tc_common    ; not a string: the operand's OWN fault wins,
                                            ; else ERR 13 `Type mismatch`
                ld      (FN_RESUME),hl      ; where the statement resumes
                ld      hl,(STRPTR)
                ld      a,(hl)              ; A = length
                call    pu_deref_body       ; HL = body address (A preserved)
                ld      de,STRSCR+1
                ld      c,a
                ld      b,0
                or      a
                jr      z,fnx_term          ; empty name: BC=0 would ldir 65536
                ldir
fnx_term:
                ld      a,'"'
                ld      (de),a              ; parse_disk_fcb terminates on '"'
                ld      hl,STRSCR+1
                ret

; oo_parse_reclen -- parse an optional "LEN = expr" record-size clause at (HL).
; LEN is the $FF $92 function token; '=' is EQ_TOKEN. Absent -> DE = 256 (the
; default record length), Cy = 0. Present -> DE = the evaluated record
; length, valid for any value in 1..256 (the put/get engine spans two sectors); an out-of-range
; value returns Cy = 1, which the caller raises as ILLEGAL FUNCTION CALL (ERR 5 on the CF-3300
; for LEN=0/257/512).
; Clobbers A,BC,DE,HL.
oo_parse_reclen:
                call    skip_spaces
                cp      PEEK_PREFIX         ; $FF function-token prefix?
                jr      nz,opr_default
                inc     hl
                ld      a,(hl)
                cp      LEN_TOKEN           ; $92 = LEN
                jr      z,opr_have
                dec     hl                  ; not LEN -> restore cursor to the $FF
opr_default:
                ld      de,256              ; no LEN= -> default record length
                or      a                   ; Cy = 0
                ret
opr_have:
                rst    $10                ; past $92
                ; A bare `LEN` answers Syntax error (2) and `LEN="A"` Type mismatch (13) on the
                ; CF-3300; only the RANGE is 5.
                ; Evidence: scratchpad/t6enum_b8_zb_1006.out.
                cp      EQ_TOKEN            ; '='
                jp      nz,stmt_error        ; no `=`: 2
                inc     hl
                call    eval_int16_checked  ; DE = record length; a string is 13
                ld      a,d
                or      a
                jr      z,opr_lowbyte       ; D=0 -> reclen 1..255
                ; D != 0: the only legal value is exactly 256 (D=1, E=0).
                dec     a
                jr      nz,opr_bad          ; D>=2 -> > 512
                ld      a,e
                or      a
                jr      nz,opr_bad          ; D=1,E!=0 -> > 256
                ld      de,256              ; reclen = 256 (2 records / sector)
                or      a                   ; Cy = 0
                ret
opr_lowbyte:
                ld      a,e
                or      a                   ; also clears Cy for the accept below
                jr      z,opr_bad           ; reclen 0 invalid
                ; The domain is 1..256, not powers of two: fat_rand_put / fat_rand_get span two
                ; sectors, and mul_reclen is a true multiply.
                ; Evidence: tests/test_rand_straddle.py.
                ret                         ; Cy = 0 from the `or a` above
opr_bad:
                scf
                ret

; --- LINE: disambiguate LINE INPUT (file/console) from graphics LINE ------
; Evidence: docs/spec-basic-graphics-g3.md §7, measured §11.1.
; After the LINE token, an INPUT token ($85) means LINE INPUT; anything else (the graphics
; forms all begin with '(' ($28), '-' ($F2) or STEP ($DC)) is a graphics LINE.
ex_line:
                rst    $10                ; HL -> bytes after the LINE token
                cp      INPUT_TOKEN         ; LINE must be followed by INPUT ...
                jp      nz,ex_line_gfx      ; else it's a graphics LINE (graphics.asm)
                inc     hl                  ; HL -> after INPUT
                ld      a,1                 ; read mode = LINE (stop at CR only)
                jr      input_common

; --- INPUT #n, A$  (file form only) ----------------------------------------
ex_input:
                inc     hl                  ; HL -> bytes after the INPUT token
                xor     a                   ; read mode = field (stop at ',' or CR)
input_common:
                ld      (FCH_RDMODE),a
                call    skip_spaces
                cp      '#'                 ; file form (#n) vs the console form
                jp      nz,input_console    ; console INPUT / LINE INPUT (basic/input.asm)
                inc     hl
                ; A mid-statement FP error in the channel-number expression must abort here, before
                ; the field is read, as the reference does. eval_chan (float-arith.asm) = eval +
                ; numeric-channel int coercion (out-of-range -> Overflow) + check_fperr_only
                ; (deferred Division-by-zero). A type-mismatch channel (INPUT#A$) still derails
                ; through fch_valid to "load error" (coercion is skipped on a hard-zeroed type
                ; mismatch).
                call    eval_chan
                call    fch_check           ; D!=0 -> ERR 5, 0 -> ERR 59, > MAXF -> ERR 52
                ; Classify the channel by FCH_MODES[ch] WITHOUT fch_select (a cassette channel owns
                ; no fat.asm ctx; selecting it would LDIR garbage over the globals). CAS_IN reads
                ; via cas_in_getbyte; a disk channel keeps the fch_select + mode==1 path.
                ; read_into_strscr sources bytes through the ARL_GETBYTE vector, set here per
                ; channel type. This arm serves INPUT# and LINE INPUT#. fch_mode_class raises ERR 59
                ; (trappable; docs/spec-basic-chan-notopen-err59.md) for a channel that is not open.
                ; E is preserved (needed by the
                ; fch_select below); A/HL are clobbered under the push/pop; D is not read before
                ; `ld de,fat_io_getbyte`.
                push    hl                  ; guard text cursor
                call    fch_mode_class      ; A = FCH_MODES[ch]; ERR 59 if not open
                cp      CAS_IN_MODE         ; (text cursor still pushed)
                jr      z,inp_setsrc        ; cassette: A = CAS_IN_MODE already, and
                                            ; NO fch_select (see above)
                call    fch_select_e        ; make channel e live; A = its mode
                ; As PRINT#'s: 61 on a RANDOM channel, 52 on one open FOR OUTPUT / APPEND, both
                ; trappable. The cursor STAYS PUSHED across both raises: raise_error resets SP from
                ; SAVSTK and reads no HL.
                ; Evidence: scratchpad/chdir_run.out.
                cp      4
                jp      z,sid_badmode
                dec     a                   ; a channel must be open for INPUT (1);
                jp      nz,err_badfnum_raise ; A = 0 still means "disk" to arl_set_src
inp_setsrc:                                 ; (both arms arrive with the cursor pushed)
                call    arl_set_src         ; A = the mode (1 disk / CAS_IN_MODE tape)
                pop     hl
inp_readvar:
                call    req_comma
                call    rl_vst              ; a variable name must follow, then var_str_type
                ; A NUMERIC target goes to input.asm's inp_numitem; LINE INPUT # comes straight
                ; back to inp_str from there.
                ; (rl_vst above: CF = the name is a string ('$'/DEFSTR))
                ; Evidence: scratchpad/inpnum_run.out.
                jp      nc,inp_numitem
inp_str:
                call    str_target_parse    ; string-var target: type-check, parse,
                                            ; raise
                ; The target is any string variable reference, array element included
                ; (docs/spec-basic-lvsites.md §4.2; docs/lvsites-msx1-characterization.md, f.ary).
                ; read_into_strscr calls only arl_getbyte, which allocates no variable, so no
                ; ARYTAB-delta correction is needed.
                push    hl                  ; guard the BASIC text cursor
                push    bc                  ; guard the variable key across the read
                call    inp_strread         ; fill STRSCR [len][bytes] from the file
                call    c,seq_end           ; the end: a failed read raises its code,
                                            ; nothing read raises 55
inp_got:
                pop     bc
                call    tgt_store_str       ; scalar key OR element address
                pop     hl
inp_tail:                                   ; the numeric item rejoins here
                ; A scalar-chain OOM here sets FPERR but does not itself abort, as in console/LINE
                ; INPUT (basic/input.asm). SP is at statement level (the guard words above are both
                ; popped), so check_expr_errors (interp.asm) can run here. The channel-number
                ; expression's own FPERR is caught earlier, right after `call eval_chan`; this call
                ; only catches a post-read scalar-chain OOM from str_set_key plus a TMISMATCH from
                ; that same store (always 0 here in practice).
                call    check_expr_errors
                ; `INPUT #n` takes a LIST of targets (`INPUT#1,A$,B$`).
                ; Evidence: docs/spec-basic-lvsites.md, row f.mixctl. inp_readvar opens by
                ; requiring the separator, so the tail tests for a comma and re-enters at the top,
                ; which consumes it and parses the next reference through the same path. No state
                ; to carry: the channel was selected before this routine was entered and each pass
                ; reads the next field. SP is at statement level here, the same depth inp_readvar
                ; was first entered at, so every callee's abort contract holds on later passes.
                ; check_expr_errors returns with HL untouched on the OK path, so the cursor this
                ; test reads is the one tgt_store_str left.
                call    skip_comma
                jr      z,inp_readvar       ; another target -> round again
                jp      exec_stmt

; read_into_strscr -- read bytes from the open channel into the STRSCR descriptor
; ([len][bytes]) until the mode's delimiter or EOF. FCH_RDMODE: 0 = field (stop at
; ',' or CR), 1 = line (stop at CR). LF bytes are ignored; CR ends the read. A byte
; past STRMAX is dropped (input keeps consuming to the delimiter). All loop state
; is in RAM -- the byte source is a CALLF / CALSLT, which clobbers every register.
read_into_strscr:
                xor     a
                ld      (IN_RDLEN),a
                ; STRSCR's length byte is the QUOTE STATE while the field is read -- 0 none, `"`
                ; inside a quoted field, `,` past its closing quote -- because every exit
                ; (ris_done = sidr_done) rewrites it with the length. FCH_RDMODE cannot carry it:
                ; the statement sets that once and reads it again per variable.
                ld      (STRSCR),a
ris_lp:
                call    arl_getbyte         ; byte source vector: fat_io_seqbyte (disk, H_CHIN
                                            ; into disk.rom) or cas_in_getbyte (CAS: input),
                                            ; set by arl_set_src per channel type
                jp     c,ris_done          ; EOF -> stop
                ; (A file's field, tape or disk, is ni_stritem's below; this reader serves the
                ; console's fields and every LINE INPUT.)
                cp      $0A                 ; an LF -- ignored in a FIELD, but
                jr      z,ris_lf            ; see ris_lf for LINE INPUT # from disk
ris_notlf:
                cp      $0D                 ; CR ends the line / field
                jp     z,ris_done
                ld      c,a                 ; C = candidate data byte
                ld      a,(STRSCR)
                or      a
                jr      nz,ris_quoted       ; inside or past the quotes
                ld      a,(FCH_RDMODE)
                or      a
                jr      nz,ris_keep         ; line mode keeps everything (but CR/LF)
                ld      a,c
                cp      ','                 ; field mode stops at a comma
                jp     z,ris_done
                ; A field's LEADING blanks are not data: `INPUT #1,A$` of " 5 " (what PRINT #1,5
                ; writes) is "5 " on the CF-3300 and `INPUT A$` typed "  AB" is "AB" on the VG-8020;
                ; trailing and embedded blanks stay. Console and file share this field reader.
                ; Evidence: scratchpad/inpstr_run.out.
                cp      ' '
                jr      nz,ris_nb
                ld      a,(IN_RDLEN)
                or      a
                jr      z,ris_lp            ; a blank before the field's first byte
ris_nb:
                ; A `"` as the field's FIRST byte (leading blanks already shed) opens a quoted
                ; field, on file and console alike: `"A,B"` is A,B and `"  AB  "` keeps its
                ; blanks. Anywhere else a quote is data.
                ld      a,c
                cp      '"'
                jr      nz,ris_keep
                ld      a,(IN_RDLEN)
                or      a
                ld      a,c                 ; the state IS the awaited byte: `"`
                jr      z,ris_setq
ris_keep:
                ld      a,(IN_RDLEN)
                cp      STRMAX
                jr      nc,ris_lp           ; full -> drop, keep consuming to delim
                ld      e,a
                ld      d,0
                ld      hl,STRSCR+1
                add     hl,de               ; HL -> STRSCR+1+len
                ld      (hl),c              ; store the byte
                ld      hl,IN_RDLEN
                inc     (hl)
                jr      ris_lp
; ris_quoted -- A = the quote state (the byte awaited), C = the byte read. Inside
; the quotes every byte but `"` is data, commas included; the closing quote
; switches to `,`, and past it a blank is skipped and anything else is ?Redo
; (the console's rule -- the only field this reader still reads). CR and EOF already ended the read.
ris_quoted:
                cp      c
                jr      z,ris_qhit
                cp      '"'
                jr      z,ris_keep          ; inside: data
                ; Past the closing quote, and not the comma: typed at the console, anything but a
                ; blank is `?Redo from start` on the VG-8020 (`"AB"CD`, `"AB" CD`, `"AB""`), while
                ; `"AB"  ` and `"AB" ,CD` read AB.
                ; Evidence: scratchpad/inpquote_console.out.
                ld      a,c
                cp      ' '
                jr      z,ris_lp
                ; Only the console reaches here.
                pop     af                  ; our return: both console callers hold
                jp      inpc_redo3          ; [varstart][textcur][key] -> ?Redo
ris_qhit:
                cp      ','
                jp      z,ris_done          ; past it, the comma ends the field
                ld      a,','               ; the closing quote: now await the comma
ris_setq:
                ld      (STRSCR),a
                jp      ris_lp
; LINE INPUT # from a DISK channel KEEPS a lone LF in the line, as the CF-3300 does (`A<LF>B` ->
; 3 characters; `<LF>AB` -> 3; the LF of a CR LF pair is still swallowed by disk.rom's reader). A
; FIELD drops it on both. Tape ignores it: its byte source has no CR LF pairing, and keeping the
; LF there would start every line with one.
; Sited after an unconditional jump: the quote arm's `jr z,ris_setq` must not fall into it.
; Evidence: scratchpad/inplf_grid2.out.
ris_lf:
                ld      c,a                 ; C = $0A
                ld      a,(FCH_RDMODE)
                or      a
                jp      z,ris_lp            ; a field: ignored
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                jp      nz,ris_lp           ; not the disk reader: ignored
                jr      ris_keep            ; C = $0A, kept

; An alias of sidr_done, not a second copy.
ris_done        equ     sidr_done
; --- ni_stritem: one string INPUT # field into STRSCR = [len][bytes] -- every device's rules ----------------------
; Leading blanks and LFs are shed. An unquoted field ends at a comma (taken) or a CR (taken with its LF); an LF
; inside it is dropped. A `"` as the first byte opens a quoted field, inside which every byte is data, CR and LF
; too, until the closing `"`; after it the blanks are eaten and ONE comma, or ONE CR with its LF. Any other byte
; (`"AB"CD`) belongs to the NEXT read and stays (ni_numitem's tail, basic/vars.asm).
; out: CF set when the file ended (seq_end makes that error 55 only when nothing was read).
; Byte source: ni_take / ni_peek.
; Evidence: scratchpad/inpquote_cas_run.out, scratchpad/inpquote_run.out.
ni_stritem:
                xor     a
                ld      (STRSCR),a
nst_lead:
                call    ni_peek
                ret     c                   ; the end before any byte
                cp      ' '
                jr      z,nst_skip
                cp      $0A
                jr      z,nst_skip
                cp      '"'
                jr      nz,nst_body
                call    ni_take             ; the opening quote
nst_quoted:
                call    ni_take
                ret     c                   ; an unclosed quote: to the end, line ends included
                cp      '"'
                jp      z,nnm_tail          ; closed: what may follow it
                call    ni_put
                jr      nst_quoted
nst_skip:
                call    ni_take
                jr      nst_lead
nst_body:
                call    ni_take
                ret     c
                cp      ','
                ret     z                   ; the comma ends the field (Z: CF clear)
                cp      $0D
                jp      z,nnm_crlf          ; a CR ends it, with an LF after it
                cp      $0A
                call    nz,ni_put           ; an LF is dropped
                jr      nst_body

; --- CLOSE [#n] ---
; ex_close is fs_close in sub/filestmt.asm. fch_check_d / fch_check_nz / fch_do_close_ch /
; fch_close_all stay here.

; init_filechan -- cold-start the file-channel state: no channel open, PRINT to
; screen, the multi-channel table empty, and MAXFILES = 1 (OPEN #1 works with no
; MAXFILES on the real CF-3300). Called from `init` before the banner is printed.
init_filechan:
                xor     a
                ld      (PRDEST),a
                ld      (PRDEV),a           ; default PRINT# sink = disk file
                ; LPTPOS is plain RAM and holds garbage at power-on; `repl` flushes the
                ; printer line whenever it is non-zero, so it must be cleared here or the
                ; first prompt sends a spurious CR/LF to the printer.
                ld      (LPTPOS),a          ; printer head at column 0
                ld      (FCH_ACTIVE),a      ; no channel live in the engine globals
                ; ARL_GETBYTE is not defaulted: every reader sets the vector before its first byte.
                ; clear the per-channel mode array [0..FCH_CEIL].
                ld      hl,FCH_MODES
                ld      b,FCH_CEIL+1
ifc_zero:
                ld      (hl),a
                inc     hl
                djnz    ifc_zero
                ld      a,1
                ld      (MAXF),a            ; default ceiling = 1 (#1 always usable)
                ret

; ===========================================================================
; Channel manager (MAXFILES)
;
; Every disk channel is an MSX-DOS FCB in its own DSK_ENGTAB row, owned by disk.rom
; from OPEN, its record the block's +9; LOF / LOC read that FCB through H_CHIN ops
; 6 / 8. So "making a channel live" is just FCH_ACTIVE := ch (the cell disk.rom's
; hooks find the row by) -- fch_select below, which hands back the mode in A --
; and nothing is saved or loaded.
;
; Register discipline: fch_select is a store and a table read -- A and HL
; clobbered, BC / DE / IX / IY kept, no CALSLT. Statement callers still guard
; their HL text cursor.
; ===========================================================================

; fch_ctx_addr -- HL = base of channel A's context block (A = 1..FCH_CEIL).
;
; The table is MS-BASIC's file area, above the string pool: FILTAB = MEMSIZ + 2,
; MEMSIZ = min(HIMEM,TXTCEIL) - (MAXF+1)*FCH_CTXSZ - 2, and FCB #A =
;   FILTAB + 2*(MAXF+1) + A*FCH_BLKSZ
; The address is asked of the string-heap tenant (op 18, sh_chan_addr), whose
; callee chain is sub-ROM anyway, so a resident copy would save nothing.
; IX: call_strheap is a CALSLT, so every caller guards IX itself if it needs it
; (ev_ff_varptrch does).
; Clobbers A, BC, DE, IX.
fch_ctx_addr:
                ld      l,a                 ; blk+0 = the channel number (1-based)
                ld      a,18
                jp      sh_go               ; op 18: HL = the channel block address

; --- le_call / le_call_op: the lineedit tenant's call sequence ----
; Sequence: ld ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT / call subrom_call /
; jp c,subrom_absent_error / ld a,(LE_STATUS) / or a. Used by LIST (list.asm) and the
; line STORE here; DELETE / RENUM / AUTO call it from sub/pgmedit.asm as p0_le_call_op.
; Four of the callers set the op immediately before, so `le_call_op` is a second ENTRY
; that takes it in A.
;   in:  A = the LE_OP_* code (passed on to the tenant in C).
;   out: A = LE_STATUS, Z set when it is 0 (ok). Every caller branches on exactly
;        that, and `ret` preserves both. Does NOT return when the sub-ROM is
;        absent: subrom_absent_error owns that exit.
; `relink` below has the same prefix but is deliberately not routed through here: it
; returns WITHOUT reading LE_STATUS, so this would change the A and flags its callers
; see (cload.asm has two plain `call relink` sites).
le_call_op:
                ld      c,a                 ; the op rides in C (sc_inl1, subrom_call
                                            ; and CALSLT pass BC)
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT)
                ld      a,(LE_STATUS)
                or      a
                ret

; fch_select -- make channel A the live one: FCH_ACTIVE := A (disk.rom's hooks
; find the channel's FCB row through it). A = channel (range-validated, or 0
; from fch_park: "nothing live"). out A = FCH_MODES[A], the mode -- what
; input_common, PRINT# and CLOSE test next. FCH_MODE is OPEN's provisional cell
; only and is not written here. Clobbers A, HL; keeps BC, DE, IX (no CALSLT).
; fch_select_e = A := E, then fall in (five callers hold the channel in E;
; fch_park enters at fch_select with A = 0).
; Evidence: tools/gen_resident_abi.py.
fch_select_e:
                ld      a,e
fch_select:
                ld      (FCH_ACTIVE),a
                call    fch_modes_ptr
                ld      a,(hl)              ; A = the mode
                ret

; ret_frame: pop the top GOSUB frame. out: DE = its saved CURLINE, BC = its resume
; pointer, GSP -= GOSUB_FRAME, HL = the new GSP, and FSP is truncated back to the
; frame's recorded depth. The caller has ALREADY established that the stack is
; non-empty. (Reached from basic/program.asm, ex_return's two arms.)
ret_frame:
                ld      de,(GSP)            ; DE = the read cursor
                call    ctl_get
                push    hl                  ; [saved CURLINE]
                call    ctl_get
                push    hl                  ; [resume ptr]
                call    ctl_get             ; HL = prevFSP
                ld      (FSP),hl            ; prevFSP: discards the FOR frames opened
                                            ; since this GOSUB
                ld      a,(de)              ; [6] gdelta
                inc     de
                ld      (CSP),de            ; one store frees the whole subtree
                add     a,l                 ; prevGSP = prevFSP + gdelta (7-B frame)
                ld      l,a
                adc     a,h
                sub     l
                ld      h,a
                ld      (GSP),hl
                pop     bc                  ; BC = resume ptr
                pop     de                  ; DE = saved CURLINE
                ret
; read_one_value: the READ/DATA value engine's resident stub (basic/program.asm):
; CALSLT the PAGE-0 tenant, then rebuild the (A, DE) contract from RDV_ST/RDV_VAL.
; out: A = 0 out of data / 1 item read / 2 not a number; DE = the value.
read_one_value:
                call    sr_inl0             ; CF=1 iff the sub-ROM is absent
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_READVAL)
                ld      de,(RDV_VAL)
                ld      a,0                 ; NOT `xor a` -- subrom_call's CF is the
                ret     c                   ; test below and xor would clear it.
                ld      a,(RDV_ST)
                ret
; dl_bare: is the RUN at (HL) BARE -- nothing but ':' or the end after the 3-letter
; keyword? CF set iff so; HL preserved (basic/program.asm, the REPL's fast path).
dl_bare:
                push    hl
                inc     hl
                inc     hl
                rst    $10                ; past the 3-letter keyword
                pop     hl
                or      a
                scf
                ret     z                   ; end of line -> bare
                cp      COLON
                scf
                ret     z                   ; `RUN : ...` -> bare
                or      a                   ; anything else -> an ARGUMENT: crunch it
                ret

; --- onoff_decode: the shared ON | OFF | STOP sub-keyword decode -------------
; STOP, INTERVAL, STRIG(n), KEY(n), SPRITE and MOTOR all decode the same three
; sub-keywords into the same three ZTRAP states.
;
;   IN:  A  = the token byte under the cursor (callers have already skipped
;             spaces; HL is left pointing AT the token, not past it -- every
;             caller consumes it itself).
;   OUT: CF=1 -> matched; A = ZTS_OFF(0) / ZTS_ON(1) / ZTS_STOP(2), which is the
;                set_state argument directly (the ZTS_ values ARE 0/1/2).
;        CF=0 -> not one of the three; A = the original token, so a caller can
;                still test it (ex_stop's bare-`STOP` path needs exactly that).
;   Clobbers A, B, F. Preserves HL and DE: HL is the token cursor at every site,
;   and the shared middle of STRIG(n) / KEY(n) (tt_entry_paren, sub/trapstmt.asm,
;   through p0cb) holds the ZTRAP entry pointer in DE across this call.
;
; It returns "which one", NOT "is this allowed": acceptance stays with the
; caller (`MOTOR STOP` is a Syntax error, MOTOR's own `cp ZTS_STOP`). `scf`
; preserves Z on the Z80, which is what lets each arm be cp/scf/ld/ret-z with no
; branch.
onoff_decode:
                ld      b,a                 ; keep the token: A is about to be the answer
                cp      OFF_TOKEN
                ld      a,ZTS_OFF
                scf
                ret     z
                ld      a,b
                cp      ON_TOKEN
                ld      a,ZTS_ON
                scf
                ret     z
                ld      a,b
                cp      STOP_TOKEN
                ld      a,ZTS_STOP
                scf
                ret     z
                ld      a,b                 ; no match: hand the token back...
                or      a                   ; ...with CF=0
                ret

; --- fch_check -- a rejected channel number, dispositioned as the reference does ---
; (docs/spec-basic-badfnum-channel-class.md §2a.)
; DE = channel. Returns A = E (1..MAXF) or does not return at all. Clobbers A, B.
; DE and HL are untouched (three callers read E afterwards).
;
;   D != 0 (> 255 or negative)  ERR 5   illegal function call  -- all 12 verbs
;   channel 0                   ERR 59  file not open          -- except CLOSE (no-op)
;                                                               and OPEN (52)
;   1 .. MAXF                   proceed to the mode checks
;   channel > MAXF              ERR 52  bad file number        -- all 12 verbs
;
; The `> MAXF` boundary is MAXFILES, not the constant 2: `MAXFILES=2 : PRINT
; #2,"X"` answers 59, not 52.
;
; Raising from here is safe at every site: raise_error resets SP from SAVSTK on
; both the trap and the abort arm, so a caller's pushed cursor needs no pop.

; fch_check_d -- the high-byte test alone: D != 0 -> ERR 5. Otherwise A = E and
; Z <=> "channel 0", which is the one cell CLOSE and OPEN each answer their own
; way.
fch_check_d:
                ; A STRING channel expression is `Type mismatch` on the reference,
                ; uniformly across all 12 verbs. It must be tested HERE, ahead of
                ; everything else, because a type mismatch hard-zeroes the
                ; expression to 0 -- the channel would then read as 0 and the rule
                ; above would answer ERR 59 to `PRINT LOF(A$)`.
                ; The same goes for any other pending fault (div0 / overflow) that
                ; zeroed the expression: check_fperr_only surfaces it here.
                ; Only four of the twelve verbs reach eval_chan, whose
                ; check_expr_errors tail raises this one step earlier; the other
                ; eight call plain `eval`, so this is the site that covers all 12.
                call    check_fperr_only
                ld      a,d
                or      a
                jp      nz,fchk_ifc
                ld      a,e
                or      a                   ; Z <=> channel 0
                ret
; (fchk_ifc = gb_illegal: its equ is in basic/aliases-early.inc)
; fch_check -- the whole rule, for the seven verbs with no channel-0 exception.
fch_check:
                call    fch_check_d
                jp      z,err_notopen_raise ; channel 0 -> ERR 59. A LEGAL channel
                                            ; number that is merely not open, which
                                            ; is why this is not simply "-> 52"
; fch_check_nz -- entered directly by CLOSE and OPEN, which have already disposed
; of channel 0 themselves. Falls in from fch_check above.
fch_check_nz:
                ld      b,a
                ld      a,(MAXF)
                cp      b                   ; CF set iff ch > MAXF
                jp      c,oo_fail_bfn       ; -> ERR 52
                ld      a,b
                ret

; fch_do_close_ch -- close channel A: if open FOR OUTPUT, append the Ctrl-Z text-EOF
; marker, flush, and stamp the directory; then mark the channel closed and release
; the engine globals. A = channel (1..FCH_CEIL, assumed open). CALSLT inside
; fat_io_* clobbers everything incl. IX/IY -- the caller must guard its HL cursor.
fch_do_close_ch:
                ; A device channel (LPT:/CRT:, FCH_MODES[ch] >= LPT_MODE) owns no
                ; engine context: skip fch_select and the OUTPUT flush; just clear
                ; its mode entry.
                ld      e,a                 ; keep the channel in E for fdcc_disk
                call    fch_modes_ptr
                ld      a,(hl)
                cp      LPT_MODE
                jr      c,fdcc_disk         ; mode < 5 -> disk channel (INPUT/OUTPUT)
                cp      CAS_OUT_MODE
                jr      z,fdcc_cas_out      ; 7 -> flush the final tape block + motor off
                cp      CAS_IN_MODE
                jr      z,fdcc_cas_in       ; 8 -> just stop the motor
                jr      fdcc_closed         ; LPT/CRT device channel: clear entry, done
fdcc_cas_out:
                push    hl                  ; guard FCH_MODES[ch] ptr across the flush
                call    cas_ascii_finish    ; Ctrl-Z EOF + pad the final block; the pad
                                            ; loop's 256th byte flushes it (TAPOON+256+
                                            ; TAPOOF), so the block is closed on return
fdcc_motor_off:                             ; fdcc_cas_in joins here, HL on the stack
                call    TAPIOF              ; motor off
                pop     hl
fdcc_closed:                                ; and the LPT/CRT arm here
                ld      (hl),0              ; FCH_MODES[ch] = 0 (closed)
                ret
fdcc_cas_in:
                push    hl
                jr      fdcc_motor_off      ; motor off (input channel: nothing to flush)
fdcc_disk:
                call    fch_select_e        ; make the channel live; A = its mode
                ; Every disk mode crosses H_CHCLOSE, INPUT too (as the CF-3300 does).
                ; The channel's row is disk.rom's FCB since OPEN. A = the mode at the
                ; call, and disk.rom reads it: hk_chclose_e keeps it in B, and mode 4
                ; (RANDOM) takes only the directory stamp (first cluster, size, date)
                ; from the channel's FCB row. OUTPUT does Ctrl-Z, the last record and
                ; the re-date. A failure raises from in there (66) and leaves the
                ; channel open, marked so that the next CLOSE frees it silently.
                call    H_CHCLOSE
                ei                          ; a CALLF returns DI
fdcc_clear:
                ; CLOSE leaves the FIELD definitions alone, as the reference does: the
                ; variable's descriptor is the channel block's own bytes, so after
                ; CLOSE `LEN(A$)` still reads the record, but a later OPEN + FIELD on
                ; a channel that reuses the block silently rebinds it.
                ; Evidence: scratchpad/flddesc_run.out.
                ld      a,(FCH_ACTIVE)      ; = the channel (fch_select made it active)
                call    fch_modes_ptr
                xor     a
                ld      (hl),a              ; FCH_MODES[ch] = 0 (closed)
                ld      (FCH_ACTIVE),a      ; globals no longer hold a valid channel
                ret
; fch_close_all -- close every open channel (flushing OUTPUT ones). Used by bare
; CLOSE and by MAXFILES (which reinitialises the channel table). Guard HL caller-
; side (CALSLT). Clobbers everything.
fch_close_all:
                ld      b,1                 ; channel index 1..FCH_CEIL
fcla_lp:
                ld      a,b
                cp      FCH_CEIL+1
                ret     nc
                push    bc
                ld      a,b
                call    fch_modes_ptr
                ld      a,(hl)
                or      a
                jr      z,fcla_next         ; not open -> skip
                ld      a,b
                call    fch_do_close_ch
fcla_next:
                pop     bc
                inc     b
                jr      fcla_lp

; --- KILL "name" -- delete a file -------------------------------------------
; The body is `hk_kill` in disk.rom, reached through H_KILL. The hook is called the
; way MS-BASIC does: HL = the text past the token, A = its first byte (CHRGTR's).
; The disk ROM does the rest: the names (FRMEVL / FRESTR), the errors (ERROR), the
; exit (NEWSTT). A claimed cell never returns here; an unclaimed one is a bare `ret`,
; so with no disk ROM the verb answers ERR 5 before any filename is evaluated.
; See basic/PROVENANCE.md §KILL.
ex_kill:
                call    zb_chrgtr           ; HL -> the argument, A = its first byte
                call    H_KILL              ; claimed: the disk ROM runs KILL and leaves through NEWSTT
                jp      gb_illegal          ; no disk ROM: Illegal function call

; --- NAME "old" AS "new" -- rename a file -----------------------------------
; The body is `hk_name` in disk/kernel.asm, reached through H_NAME, with the same
; hook protocol as KILL. The disk ROM looks the OLD file up first, then evaluates
; the NEW name (`NAME"X.DAT"AS 5` is ERR 53 with the old file absent, ERR 13 with it
; present; docs/spec-basic-dkname.md). See basic/PROVENANCE.md §NAME.
; Evidence: scratchpad/nameexist_probe.py, scratchpad/sweep_tranche65.py.
ex_name:
                call    zb_chrgtr
                call    H_NAME
                jp      gb_illegal

; --- MAXFILES = n ---
; ex_maxfiles is fs_maxfiles in sub/filestmt.asm; it hands clr_wipe back to main's
; ex_file as its continuation. See basic/PROVENANCE.md §MAXFILES.

; --- MERGE "name" / MERGE "CAS:name" ---
; ex_merge and its helpers are fm_* in sub/filestmt.asm, which reaches dsk_aopen /
; dsk_ascii_drive / cas_ascii_drive here through p0cb. The shared reader below
; (ascii_read_lines, the disk and tape drives) stays: LOAD uses it too.

; --- ascii_read_lines -- read a line-numbered ASCII (SAVE",A") program from the
; ALREADY-OPEN byte stream, tokenising + storing each line via mrg_storeline ->
; dispatch_line (the same path as a typed line). Shared by MERGE (which keeps the
; current program) and ASCII LOAD (whose caller cleared it via new_prog first).
; Lines end at CR ($0D); LF ($0A) is ignored; Ctrl-Z ($1A) or EOF ends the file.
; dispatch_line uses LINEBUF/TOKBUF/SL_* + the program text area, NOT the file read
; state, so the stream survives across it.
; Sources: MSX-BASIC language reference (ASCII program = line text + CR/LF, Ctrl-Z
; terminator); clean-room, no reference ROM read. See PROVENANCE §MERGE and
; basic/docs/spec-ascii-saveload.md §4; the cassette re-point basic/docs/spec-cas-ascii-saveload.md §6 D2.
;   out: CF clear = whole file stored OK; CF set = a non-blank, non-numbered line.
;
; Bytes come through arl_getbyte, which jumps through the ARL_GETBYTE RAM vector
; (sysvars.inc); each caller sets the vector before calling (dsk_ascii_drive here,
; cas_ascii_drive in cload.asm).
ascii_read_lines:
arl_newline:
                ld      hl,LINEBUF          ; start a fresh line
                ld      (MRG_PTR),hl
arl_charloop:
                call    arl_getbyte
                jr      c,arl_eofline       ; EOF -> flush any partial line, then finish
                cp      $1A
                jr      z,arl_eofline       ; Ctrl-Z soft-EOF -> finish
                cp      $0A
                jr      z,arl_charloop      ; ignore LF
                cp      $0D
                jr      z,arl_endline       ; CR -> end of this line
                ld      c,a                 ; C = the data char (survives the bounds math)
                ld      hl,(MRG_PTR)
                ld      a,l                 ; bounds: keep the last LINEBUF byte for the 0
                cp      (LINEBUF+LINEMAX-1) & $FF  ; the cap's LOW byte: unique in LINEBUF's
                jr      z,arl_charloop      ;  255 B, so EQUALITY is exact; line full ->
                                            ;  drop extra chars. (An order test would need
                                            ;  a page-aligned LINEBUF.)
                ld      (hl),c
                inc     hl
                ld      (MRG_PTR),hl
                jr      arl_charloop
arl_endline:
                call    mrg_storeline       ; tokenise + store this line
                ret     c                   ; non-numbered line -> CF set (caller errors)
                jr      arl_newline
arl_eofline:
                ld      hl,(MRG_PTR)        ; flush a final line with no trailing CR
                ld      a,l
                cp      LINEBUF & $FF
                jr      z,arl_ok            ; nothing accumulated -> done
                call    mrg_storeline
                ret     c
arl_ok:
                or      a                   ; CF clear = success
                ret

; --- dsk_aopen: open an ASCII program file through the crossing ----
; The disk side mounts, searches the directory and primes the stream; main keeps
; the line loop and the tokeniser. MERGE and ASCII LOAD share it.
;   in : DISK_FCB_NAME staged by the caller (pdfcb_resume / parse_disk_fcb)
;   out: CF clear = open and primed; CF set = DISKOP_STATUS says why (1 not
;        found, 3 mount / I-O). Clobbers A/HL, as every chan_gate caller does.
; diskslot_test is the CALLER's job: a diskless machine must not reach
; chan_gate's ERR 5 by this road.
dsk_aopen:
                ld      a,FOPEN_SEL_AOPEN
                call    fopen_cross         ; A = DISKOP_STATUS, Z iff 0                   ; 0 -> Z, and CF is CLEAR here
                ret     z
                scf
                ret

; --- dsk_agetbyte: an ARL_GETBYTE source that crosses once per byte ----------
; The selector is re-asserted on every call: FOPEN_SEL aliases DISKOP_OP, and
; between two byte reads main runs `mrg_storeline`, whose sub-ROM tokeniser
; marshals through that same cell. (The reference also enters its ASCII-input
; hook once per byte.)
;   out: A = byte, CF clear; or CF set = end of file. The contract ARL_GETBYTE's
;        other sources (cal_getbyte, chget_getbyte) honour.
; Preserves nothing, which that contract allows.
dsk_agetbyte:
                ld      a,FOPEN_SEL_GETB
                call    fopen_cross         ; A = DISKOP_STATUS, Z iff 0
                jr      nz,dag_eof          ; nonzero = EOF
                ld      a,c                 ; the byte -- BC crosses intact
                or      a                   ; CF clear = a byte follows
                ret
dag_eof:
                scf
                ret

; --- dsk_ascii_drive: ascii_read_lines off the crossing byte source ----------
; The disk twin of cas_ascii_drive (cload.asm): point ARL_GETBYTE at dsk_agetbyte
; and run the reader. The vector is not restored afterwards (a tail call):
; every reader sets it before its own first byte.
;   out: CF from ascii_read_lines (set = a non-blank, non-numbered line).
dsk_ascii_drive:
                ld      hl,dsk_agetbyte
                ld      (ARL_GETBYTE),hl
                jr      ascii_read_lines

    IF BASICINT_PINS
; ex_new with the end_line_end it falls into, and diskslot_test. The copies in
; basic/program.asm are the ELSE arms.
ex_new:
                ; NEW takes no argument: `20 NEW 1` is `Syntax error in 20` and the
                ; program survives. The check comes FIRST, before anything is cleared.
                ; Evidence: scratchpad/newarg_before.out.
                call    stmt_bare_end       ; Z iff the statement ends here
                jp      nz,stmt_error       ; anything else: ERR 2, nothing erased
                call    clear_vars          ; NEW clears variables too
                call    new_prog            ; then the stored program itself
                                            ; falls into end_line_end: ENDFLAG := 1,
                                            ; so the run loop returns to the REPL
                                            ; instead of walking erased text
end_line_end:
                ld      a,1
                ld      (ENDFLAG),a
                ret                         ; -> stage A turns THIS into `jp rp_after`
diskslot_test:
                ld      a,(DISKSLOT_OK)
                or      a
                ret
    ENDIF

; --- chget_getbyte: ARL_GETBYTE source for the CONSOLE ---------
; `INPUT$(n)` with no `,#f` reads n characters from the KEYBOARD: the same loop the
; file form runs (sid_read's loop consumes n bytes through this vector), with the
; keyboard as the source.
; Source: CHGET $009F, the BIOS "wait for a character" entry (MSX2 Technical Handbook BIOS list); page 0,
; mapped throughout.
; It never reports EOF: the keyboard has no end, so this always returns CF clear
; and the loop runs exactly n times (INPUT$(n) waits for n keys).
; It does not echo (CHGET does not), measured on both references.
; out: A = the key, CF clear. HL preserved (the other sources promise it).
chget_getbyte:
                push    hl
                call    zb_chget
                pop     hl
                or      a                   ; CF=0: never EOF
                ret

; mrg_storeline -- 0-terminate LINEBUF at MRG_PTR and, if it is a numbered (or blank)
; line, hand it to dispatch_line (same tokenise + store_line path as a typed line).
;   out: CF set = a non-blank, non-numbered line (error); CF clear = stored/skipped.
mrg_storeline:
                ld      hl,(MRG_PTR)
                ld      (hl),0              ; terminate the accumulated line
                ld      hl,LINEBUF
                call    skipsp_test
                jr      z,msl_ok            ; blank line -> skip
                cp      '0'
                jr      c,msl_err
                cp      '9'+1
                jr      nc,msl_err          ; not a digit -> not a numbered line
                call    dispatch_line       ; numbered -> crunch + store (insert/replace)
msl_ok:
                or      a                   ; CF clear = ok
                ret
msl_err:
                scf                         ; CF set = direct/garbage line
                ret
