; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; interp.asm -- the interpreter spine: cold-boot entry, the statement execution
; loop, and error handling.
;
; The main pieces are: `init` (the cartridge's INIT entry); `tokenise` (a stub that
; calls the tokeniser in the sub-ROM); exec / exec_stmt (walk a line statement by
; statement, separated by ':', dispatching each through the statement table in
; basic/field.asm on its leading token); the error path (raise_error, error_ent,
; fp_runtime_error, ex_error, ex_resume and the ON ERROR bookkeeping); and the
; statements that belong to the spine itself: REM, DATA, LET (ex_let, ex_letkw),
; GOTO and IF. The small argument helpers the other statements share (skip_comma,
; skip_eq, get_int16_checked, get_byte_arg and the like) are here too.
;
; Derived only from this project's own black-box oracle observations
; (basic-spec/docs/spec-tokenise.md, spec-tokens-statements.md) and the public
; MSX-BASIC language reference. No disassembly.

; --- INIT entry (cartridge header points here) -----------------------------
init:
                ei                          ; keyboard ISR must run for CHGET
    IF CLEARPOOL
                ; The string pool's default size, set before the first heap_reset
                ; (which clear_vars below reaches) so the floor is never derived
                ; from power-on RAM garbage. Cold boot only: NEW, RUN and a bare
                ; CLEAR keep the current size, so this must not move into
                ; clear_vars.
                ld      hl,200
                ld      (POOLSIZE),hl
    ENDIF
                ; A RESET keeps RAM, and with it SUBSLOT_OK = 1 from the previous
                ; session. ctl_reset (reached through clear_vars below) takes 1 to
                ; mean "the sub ROM is set up" and calls it before init_ext_roms
                ; has scanned for it. Clear it: cold-start semantics, as the
                ; VG-8020 has on reset.
                xor     a
                ld      (SUBSLOT_OK),a
                ; clear_vars -> heap_reset reads TXTCEIL, which the boot only
                ; chooses after init_ext_roms (the HIMEM store below). Seed it with
                ; the disk build's constant so this early reset never reads
                ; power-on RAM.
                ld      hl,TXTMAX
                ld      (TXTCEIL),hl
                call    clear_vars          ; deterministic variable table
                ; ERR/ERL are zeroed at cold boot only: clear_vars also runs on
                ; NEW/CLEAR/RUN, which the reference does not clear. Power-on RAM
                ; above $D000 reads $FF; ERRFLG ($F414) happens to sit inside the
                ; standard system-variable area that C-BIOS clears, but the store
                ; stays explicit. (docs/valtyp-coldram-notes.md §1)
                xor     a
                ld      (ERRFLG),a
                ; The pending-error cell needs the same cold-only zero: exec_stmt
                ; reads it first, so power-on garbage would raise a bogus error out
                ; of the very first statement. FPERR ($F069) lies below the area
                ; C-BIOS clears and reads $FF unless stored here; without this
                ; store `10 PRINT"[OK]"` answers `Unprintable error in 10`.
                ; Evidence: docs/valtyp-coldram-notes.md §2, §3, §6.
                ; ERRFLG and DOT are inside the cleared area, so no emulator row
                ; can see those two stores.
                ; Evidence: probes/basic/basic_probe_stmtpend.py.
                ld      (FPERR),a
                ld      hl,0
                ld      (ERRLIN),hl
                ; A handler cannot survive power-on RAM garbage: cold-only clear.
                ld      (ONELIN),hl         ; hl still 0 from just above
                ; `.` reads 0 on a cold machine. NEW does not reset it, so this
                ; must not move into new_prog. (DOT is inside the cleared area, so
                ; the store is not observable.)
                ; Evidence: docs/valtyp-coldram-notes.md §2.
                ld      (DOT),hl            ; hl still 0
                ld      (ONEFLG),a          ; A still 0 from the xor a above (the ld hl/
                                            ; ld (nn),hl between don't touch A)
    IF G6_RESIDENT
                ; G6 DRAW's persistent state: S and A survive RUN, NEW, CLEAR, CLS,
                ; COLOR and SCREEN; only a power-on resets them, so this cold-only
                ; hook is the one place to initialise them. ATRBYT is the shared
                ; graphics attribute a colourless DRAW reads, so it starts at FORCLR.
                ; Evidence: docs/spec-basic-graphics-g6.md §4.
                ld      (GFX_DANGLE),a      ; A still 0: angle 0, the same state an
                                            ; explicit `A0` leaves behind
                ; Evidence: docs/spec-basic-lineerr.md §12.
                ld      (GFX_DSCALE),a      ; A still 0: the never-set scale state,
                                            ; which is not `S4`: from boot both
                                            ; references move the full count, `S4`
                                            ; wraps. 0 is a sentinel `gdo_s` cannot
                                            ; write (it maps S0 to 4)
                ld      a,(FORCLR)
                ld      (ATRBYT),a
    ENDIF
                call    clear_usrtab        ; zero the DEF USR vectors
                call    init_filechan       ; no open channel; PRINT dest = screen
                ld      hl,TXTBASE          ; new_prog keeps the base it finds; the cold
                ld      (TXTTAB),hl         ; start is where $8001 is chosen
                call    new_prog_quiet      ; empty stored program; no H.STKE yet -- it
                                            ; comes after the banner
                xor     a
                ld      (BROM_TEXT+1),a     ; no TEXT cartridge yet (the scan sets it; RAM
                                            ; survives a reset)
                ; The keyboard answers from here on: C-BIOS leaves the key-scan
                ; countdown SCNCNT so that the interrupt wraps it before it scans,
                ; and no key would be read for the first ~5 s. sub_first (below)
                ; stores SCNCNT := 1. This is before the cartridge scan, so a
                ; cartridge waiting for a key in its INIT (CHGET) gets one at once,
                ; as on the VG-8020; not earlier, since the VG-8020 drops keys typed
                ; during the first second of boot.
                ; Boot at width 37, the VG-8020's (the CF-3300 boots at 39): the VG
                ; value ships on both targets. show_title's INITXT takes LINLEN from
                ; LINL40. Set before the cartridge scan, so a cartridge's own
                ; INITXT also sees 37 columns.
                ; Evidence: probes/bios/biosl/b1text.asm, evidence/autorun_tokdiag_h2.out,
                ;   evidence/bootkey_run.out.
                call    boot_wa             ; LINL40 := 37, CLIKSW := 1, CLMLST := 14
                ; The sub-ROM first: it can sit after a cartridge in slot 1 or 2, so
                ; a cartridge's INIT (which a game never returns from) would
                ; otherwise find SUBSLOT_OK 0, and BEEP and the key line of ERAFNK /
                ; DSPFNK would do nothing. The scan still records a sub-ROM found
                ; in any other slot.
                ; Evidence: probes/bios/biosl/b5sound.asm.
                call    sub_first           ; SCNCNT := 1, then the sub-ROM (subrom-boot.asm)
                ; The ten function-key defaults, cold boot only (the references keep
                ; a KEY n,"str" across NEW/RUN/CLEAR). This runs after SUBSLOT_OK is
                ; decided (sub_first, just above): earlier, subrom_call would take
                ; power-on garbage for "present" and CALSLT a garbage slot id. It
                ; runs before the cartridge scan, as the VG-8020 holds the defaults
                ; in FNKSTR by then.
                ; Evidence: probes/bios/spec/xfnk.asm.
                xor     a
                ld      (KEYARG),a
                call    sr_inl0             ; absent sub-ROM: the slots stay clear
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_KEYSTR)
                ; MS-BASIC's layout below HIMEM is in place when a cartridge's INIT
                ; runs, and the scan runs on a stack at STKTOP, below the RAM a disk
                ; ROM claims. `init` never returns, so dropping the boot stack loses
                ; nothing live.
                ; Stack position as on the VG-8020 (measured there).
                call    layout_from_himem
                ld      sp,hl
                jr      ie_go               ; (over ERROR's pinned entry)
                ; ERROR, MS-BASIC's published error entry: E = the code, page 1 =
                ; BASIC. A Disk BASIC handler raises its errors through it.
                ; Evidence: MSX2 Technical Handbook ch. 2; measured on the VG-8020.
                ; zerobas's raise_error takes A: zb_error (basic/files.asm) moves it.
                ; Evidence: evidence/AE_fbkill_err.out.
                ds      $406F - $, $00
error_ent:      jp      zb_error            ; $406F
ie_go:
                call    init_ext_roms       ; run the boot-scan INITs C-BIOS skips
                call    hrunc               ; the cold start's H.RUNC, after the scan (as the VG-8020)
                ; A disk ROM that lowered HIMEM rebuilt the layout through H.RUNC,
                ; or did not: STKTOP not below HIMEM any more -> rebuild it here.
                ; Either way the rest of the start-up runs on a stack below what the
                ; disk ROM now owns (repl re-bases SP into the pool after that).
                ld      hl,(STKTOP)
                ld      de,(HIMEM)
                or      a
                sbc     hl,de
                call    nc,layout_from_himem
                ld      sp,(STKTOP)
                ; Only now can the control pool be sized: clear_vars' earlier
                ; ctl_reset did not know the sub-ROM slot yet, so it parked the
                ; CSP=0 "not live" sentinel, and the pool top comes from
                ; `strheap_varceil()` in the tenant. Later resets (NEW / RUN /
                ; CLEAR) go through clear_vars with the scan long done.
                ; The published HIMEM is zerobas's own ceiling (everything from
                ; TXTMAX up is zerobas's: the LIST buffer and the $E000 workspace),
                ; so a program siting machine code under PEEK(&HFC4A) cannot
                ; overwrite the interpreter. Readers take min(HIMEM, TXTMAX), so
                ; this changes no answer. Cold boot only: NEW/RUN keep it, as the
                ; reference does. A HIMEM a disk ROM has already lowered (its INIT
                ; runs in the slot scan, before this) is kept: storing TXTMAX
                ; unconditionally would hand that RAM back to BASIC. C-BIOS leaves
                ; $F380, above TXTMAX, so a diskless boot reads TXTMAX; the high
                ; bytes decide ($DC.. vs $E0..). The same test picks the text
                ; ceiling TXTCEIL: the disk build's TXTMAX if a disk ROM lowered
                ; HIMEM, otherwise the diskless one.
                ; Evidence: evidence/himem_probe.py.
                jp      boot_main           ; no disk ROM took the hand-over: main's own start
                include "basic/pubent-readyr.inc"
                ; READYR, MS-BASIC's published warm start: back to the prompt from
                ; anywhere, the stack rebuilt. A disk ROM's ^C under Disk BASIC
                ; leaves a program through it, and so does ours (disk/kernel.asm).
                ; Evidence: MSX2 Technical Handbook ch. 2; a disk ROM's ^C, measured on the CF-3300.
                ; Evidence: evidence/AE_f37dbufin_fix1.out.
                ds      $409B - $, $00
readyr:         jp      repl                ; $409B
; bh_himem -- init_ceil's tail (basic/files.asm): HL = the HIMEM chosen. Returns to init_ceil's caller.
bh_himem:
                ld      (HIMEM),hl
                ; Reset the heap against the chosen ceiling: clear_vars' heap_reset
                ; ran against the seed, and a heap whose top (FRETOP) sat 256 B
                ; below its ceiling would count those bytes as strings, and the
                ; collector would walk them.
                call    ctl_reset           ; first: it publishes STKTOP,
                call    heap_reset          ; which heap_reset derives MEMSIZ from
                call    brom_screen         ; a TEXT cartridge boots in SCREEN 1 /
                                            ; WIDTH 29 with no header (NZ)
                call    z,show_title        ; startup header lines
                ; Boot with the function-key line shown, as the VG-8020 does
                ; (`color  auto   goto   list   run` on row 23, CNSDFG 255, the
                ; scroll bound at row 22). This is KEY ON's work minus its
                ; statement frame: after show_title, whose INITXT clears the
                ; screen, and through subrom_call rather than sc_call -- an absent
                ; sub-ROM must not raise during init.
                xor     a                   ; power-on RAM reads $FF, which the cursor
                ld      (CSR_ON),a          ; tenant would take for "shown": no cursor
                                            ; at the boot prompt, and its first removal
                                            ; would write $FF to VRAM $FFFF
                ld      a,CON_ROWS          ; 24, as the VG-8020: the key row is kept
                ld      (CRTCNT),a          ; out by CNSDFG (crt_rows), not by CRTCNT
                ld      a,$FF
                ld      (CNSDFG),a          ; the documented "shown" flag
                ld      a,1                 ; FNKSWI, the set shown: the reference's
                ld      (FNKSWI),a          ; steady 1 (F1..F5); its interrupt flips it
                                            ; while SHIFT is held, which zerobas does not
                ld      a,KEYOP_FNKPAINT
                ld      (KEYARG),a
                call    sr_inl0             ; paint row 23 (absent: stays blank)
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_KEYSTR)
                ret
; boot_main -- the start-up when H.RUNC returned (no disk ROM, or one that leaves the hand-over to BASIC):
; the title through init_ceil, no hand-over line at BUF+10, then boot_run.
boot_main:
                call    init_ceil
                xor     a
                ld      (LINEBUF + 13),a    ; no RUN"AUTOEXEC.BAS line
; boot_run -- $4173's routine, where a disk ROM's hand-over jumps after its banner (page 1 = main, the line it
; wrote at BUF+10): the stack from STKTOP, H.STKE (MemMan's message lands there), a cartridge's BASIC program,
; then the hand-over line (AUTOEXEC.BAS) and the prompt.
; Evidence: docs/archive/disk/disk-basic-hooks.md "The hand-over at boot", evidence/AE_zbnms_boot.out.
boot_run:
                ld      sp,(STKTOP)
                call    hstke
                call    brom_run            ; RUN a cartridge's BASIC program
                call    autoexec_run        ; the hand-over's RUN"AUTOEXEC.BAS (cload.asm)
                jp      repl                ; read/eval loop (never returns)

; --- tokenise: ASCII line -> token stream ----------------------------------
; A two-line dispatch stub that CALSLTs the tokeniser body in sub-ROM page 0 once
; per line. It is a cold path (line entry and program LOAD only), so a whole-line
; DI span is cosmetic (drifts JIFFY/TIME only). Both program.asm call sites and
; the ASCII LOAD/MERGE/CLOAD funnel reach it through this one label.
;   in:  HL = source line, DE = destination (page-3 RAM); the body 0-terminates.
;   out: CF = 1 if the sub-ROM is absent -> subrom_absent_error (reduced build
;        only); otherwise back to program.asm.
; Evidence: docs/spec-basic-subrom-wave2-tokeniser.md.
tokenise:
                call    sc_inl0
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_TOKENISE)
                ret

; The keyword -> token table is assembled in the reclaimed low region
; (basic/main.asm), from basic/kwtable.inc. `kwtable:` is reached only via
; `ld ix,kwtable` (match_kw, detok_kw2), so where it sits changes nothing.

; --- is_letter: CF set if A is 'A'..'Z' or 'a'..'z' (A preserved) ----------
; `and $DF` folds the case in place of a `call upcase`: it maps exactly $61-$7A
; onto $41-$5A and nothing else into that range (bit 7 is kept), so the verdict is
; upcase's.
is_letter:
                push    af
                and     $DF
                sub     'A'
                cp      26                  ; CF iff 'A'..'Z' / 'a'..'z'
                jr      nc,il_no
                pop     af
                scf
                ret
il_no:
                pop     af
                or      a                   ; CF clear
                ret

; --- req_letter: skip spaces, then demand an identifier-start letter --------
; Shared by DIM, ERASE, DEF FN, FIELD, the disk string-variable parse, INPUT,
; SWAP's two operands, FOR and READ.
;   in:  HL = cursor.  out: A = the letter, HL on it, CF set. Does not return
;        when the byte is not a letter: stmt_error owns that exit.
; `ret c / jp stmt_error` keeps the caller's flags exactly as an open-coded
; `jp nc,stmt_error / ret` would: CF set, A the letter, HL the cursor. The extra
; return address costs nothing on the failing path: stmt_error never returns, and
; both its arms reset SP (the trap arm in raise_error_hl, the abort arm through
; fre_abort_low).
; Evidence: docs/spec-ngram.md.
req_letter:
                call    skip_spaces
                call    is_letter
                ret     c                   ; a letter: hand it back untouched
                jp      stmt_error          ; not a letter: the statement aborts

; --- req_comma: see basic/str-engine.asm ---

; --- req_gosub: the GOSUB keyword a TRAP statement requires ------------------
; Shared by ON STOP (eos_common), ON INTERVAL= (ex_on_interval), ON STRIG
; (ex_on_strig) and ON KEY (ex_on_key). `ON x GOTO|GOSUB` has its own `cp
; gosub_token` because it branches to two different labels (`eon_goto` /
; `eon_gosub`). The extra return address costs nothing on the failing path:
; `trap_syntax` is `pl_syntax`, which is `ld a,2 / jp raise_error` and never
; returns.
req_gosub:
                call    skip_spaces
                cp      GOSUB_TOKEN
                jp      nz,trap_syntax      ; no GOSUB: malformed trap statement
                inc     hl                  ; consume it
                ret

; --- str_eval_next: step past the delimiter and evaluate the string ---------
; Used by LET A$(i)= (arrays.asm), LSET/RSET (field.asm), LET A$= (interp.asm),
; the MID$ statement (str-engine.asm) and INSTR's two string arguments
; (str-engine.asm).
;   in:  HL = ON the delimiter ('=' or ',') the caller has just matched.
;   out: exactly str_eval's own contract -- STRPTR -> the descriptor, HL past the
;        expression, CF set on success and CLEAR on a decline. Every caller keeps
;        its own `jp/jr nc,<target>`, which is why this is a call and not a
;        shared tail.
; The tail is a `jp`, not a `call` + `ret`, so the stack depth at str_eval is
; identical to the open-coded form (the caller's return address on top). That
; matters for the sites that carry guard words ([p] and [p][aT] for INSTR): an
; extra frame would land the decline one frame too shallow.
str_eval_next:
                rst    $10                ; past the delimiter
                jp      str_eval            ; tail jump -- see the note above

; --- req_lineno: a line number is required at the cursor --------------------
; Shared by RESUME <line> (ex_resume, below), GOTO (ex_goto_at), GOSUB (ex_gosub,
; program.asm) and ON ERROR GOTO (ex_on_error, program.asm).
;   in:  A = the token at HL. Every caller already has it -- three from their own
;        `call skip_spaces`, and RESUME from the `cp NEXT_TOKEN` above its site.
;   out: BC = the line number (LE), HL past the whole $0E operand.
; The bail never returns: stmt_error falls into raise_error, which resets SP from
; SAVSTK, so no `ret` depth can change behind the `call`.
req_lineno:
                call    is_lref             ; $0E or $0D (below)
                jp      nz,stmt_error
                ; falls into lref_bc
; --- lref_bc: the line number a line reference names ------------------------
; in: HL -> a $0E or $0D token (is_lref said so). out: BC = the line number, HL
; past the 3-byte reference, A = the token.
; $0D is the reference's own post-run form: the VG-8020 rewrites `$0E <number>`
; into `$0D <pointer>` in place the first time a jump runs (GOTO 10's operand
; reads 14 / 10 before RUN, 13 / $8000 after; the pointer is the byte before the
; target line). A program stored after it ran -- a BASIC ROM cartridge, a file
; SAVEd from a real MSX -- carries them, so both forms are read. zerobas never
; writes the $0D form (it re-resolves each time). The line number sits at
; pointer + 3 (the target's link is pointer + 1, its number + 3).
lref_bc:
                ld      a,(hl)
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                cp      LINEADDR_TOKEN
                ret     nz                  ; $0E: BC is the number
                push    hl
                ld      h,b
                ld      l,c
                inc     hl
                inc     hl
                inc     hl                  ; HL = pointer + 3: the target's number
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                pop     hl
                ret
; --- is_lref: Z iff A is a line reference token, $0E (a number) or $0D (a
; pointer); A preserved.
is_lref:
                cp      LINENO_TOKEN
                ret     z
                cp      LINEADDR_TOKEN
                ret

; --- str_target_parse: a string variable target, type-checked and parsed ----
; Used by INPUT#'s variable list (files.asm), LINE INPUT (input.asm) and the MID$
; statement (str-engine.asm): require the `$` suffix, raise ERR 13 without it,
; parse the reference (array element included), and raise a deferred numeric
; fault if the subscript evaluation left one.
;   in:  HL = cursor on the variable name.
;   out: BC = key, HL past the whole reference, (TGT_ADDR) = element address or
;        0.
; Both bails never return (stmt_error and fp_runtime_error each reset SP from
; SAVSTK), so no `ret` depth can change behind the `call`.
str_target_parse:
                call    var_str_type        ; A = 1 iff the name has a `$` suffix
                or      a
                jp      z,type_mismatch_error   ; both references answer ERR 13 here
                                            ; (`MID$(A,1,1)="X"`, `LINE INPUT A`
                                            ; with a numeric A). A direct raise is
                                            ; safe: this test is the first thing the
                                            ; statement does, so no fault can be
                                            ; pending for it to override.
                call    tgt_parse_req       ; BC = key, HL past the reference,
                                            ; (TGT_ADDR) = element addr
                ; Evidence: docs/spec-basic-ngram9.md §4.
                ; The bail below is load-bearing: it is reached and taken (retarget
                ; the jump and `s.mid.sub` moves ERR 11 -> ERR 13). MID$'s very next
                ; act, eval_pos_arg -> get_int16_checked, would re-raise a pending
                ; FPERR anyway, but that cover is MID$'s alone: inpc_line (input.asm)
                ; and inp_readvar (files.asm) reach check_expr_errors only after
                ; read_line / read_into_strscr and tgt_store_str. Without this bail
                ; `LINE INPUT A$(0*(1/0))` waits on the keyboard where both
                ; references raise at once, and both sites store through a TGT_ADDR
                ; that tgt_parse's own `ret nz` never wrote (it returns from tp_ary,
                ; ahead of tp_set's `ld (TGT_ADDR),de`): a stale address.
                                           ; a deferred fault from the subscript
                ret

; --- req_operand: a value is required at the cursor -------------------------
; Shared by LOCATE's argument positions (missing.asm), PLAY's voice slot
; (play.asm), PRINT USING's format and value list (printusing.asm x2) and SCREEN's
; mode and trailing arguments (sub/scrstmt.asm, reached through p0cb as
; p0_req_operand).
;   in:  HL = cursor.
;   out: A = the token, HL on it, so every caller's following `cp ','` reads the
;        same byte and re-sets its own flags. Does not return when the slot is
;        empty: loc_missing owns that exit (ERR 24).
; Evidence: tools/ngram_sweep.py.
req_operand:
                call    skipsp_test
                jp      z,loc_missing       ; the slot ENDS here -> ERR 24
                cp      COLON
                jp      z,loc_missing       ; `... :` likewise -> ERR 24
                ret

STMT_TABLE_ROWS equ     LOCATE_TOKEN - END_TOKEN + 1   ; the dense keyword-token range $81..$D8, one dw row each

; --- skip_comma: skip_spaces, then "is it a comma?" ------------------------
; Flags are the whole contract, and `ret` does not touch them: callers branch on Z
; from the `cp`. A is the byte, HL is advanced past the spaces. skip_spaces
; touches nothing but A/HL and its own return address.
; Files that sub/ or disk/ also include must not use it: a `call skip_comma`
; inside a sub-ROM tenant would be a main-ROM escape.
; The body must not itself be written as `call skip_spaces` / `cp ','` through
; this helper's own label, or it recurses forever.
skip_comma:
                call    skip_spaces
                cp      ','
                ret
; --- upcase: fold A to uppercase if it is 'a'..'z' -------------------------
; Preserves BC/DE/HL. Entered only by `call`, leaves only by `ret`, emits no data
; and no `jr` or `djnz` crosses its boundary, so it is position-independent.
; Evidence: evidence/promote_scout.py.
upcase:
                cp      'a'
                ret     c                   ; below 'a'
                cp      'z'+1
                ret     nc                  ; above 'z'
                sub     $20
                ret
; --- record_errline: ERRLIN := run mode? CURLINE+2 : 65535 (direct) -------
; DIRECTF is always valid here: it is derived at rp_exec from CURLINE, which every
; line entry and mid-line resume passes through. The run-mode read mirrors
; print_in_lineno's CURLINE+2 fetch. 65535 is the ERL-in-direct-mode sentinel.
; Clobbers A, DE, HL.
; seterr_rec = set_errflg (A = the code), then falls in: the three abort arms that
; record ERR and ERL back to back (raise_error_forced, arrays.asm's e21_last,
; program.asm's oe_badop).
; Evidence: docs/spec-basic-error-handling-s2a-packet.md §3/(e); docs/spec-basic-direct-ctrl.md §5;
; docs/spec-basic-error-handling-s2.md §9 Q2 (the ERL sentinel, black-box pinned).
seterr_rec:
                call    set_errflg
record_errline:
                ; Consume the pending-error code: every raise passes through here
                ; exactly once (raise_error, and arrays.asm's e21_last abort).
                ; rerr_msg, the ON ERROR GOTO 0 re-raise entry, skips this routine
                ; because its code was already consumed. Left set, exec_stmt's
                ; statement-boundary reader would raise the same code again at the
                ; handler's first statement with ONEFLG set (forced abort), and the
                ; handler would never run.
                xor     a
                ld      (FPERR),a
                ld      a,(DIRECTF)
                or      a
                jr      nz,rel_direct
                call    cur_lineno          ; HL = the erroring line number
                ld      (ERRLIN),hl
                ; Evidence: docs/spec-basic-dotline.md §2 R-DOT3c.
                ; An error in a stored line also records `.`, so `LIST .` after a
                ; failure shows the line that failed. A trapped error writes it
                ; too, so this sits before the trap decision, not on the abort arm.
                ld      (DOT),hl
                ret
rel_direct:
                ld      hl,65535
                ld      (ERRLIN),hl
                ; A direct-mode error does not write `.` (it keeps its value, as on
                ; both references), so these two stores must not be merged into a
                ; shared tail: ERRLIN and DOT follow different rules here.
                ret
; MS-BASIC's run-the-hand-over-line location, a disk ROM's H.RUNC handler's last jump (interp.asm boot_run).
                ds      $4173 - $, $00
                jp      boot_run            ; $4173
; --- pop_exec: `pop hl` then exec_stmt, as one jump ------------------------
; A handler releasing its guarded cursor and returning to the statement driver
; `jp`s here. Entered by `jp`, never `call`: exec_stmt does not return to its
; caller. It must sit above both `exec:` and `exec_stmt:`, which share an address:
; between them, every `call exec` would pop a word nobody pushed. Nothing falls
; into it from above (the instruction before is an unconditional `ret`).
pop_exec:
                pop     hl

; --- exec: walk the line, dispatching each statement -----------------------
; in: HL = token buffer (0x00-terminated). Statements are separated by ':'.
; Returns to the REPL at end of line (or hands off via BLOAD,R, never to return).
exec:
exec_stmt:
                xor     a                   ; each statement starts on the screen;
                ld      (PRDEST),a          ; only PRINT#'s own item loop sets dest=file
                ; SAVTXT is not written here: a handler comes back with HL at the `:` (es_sep
                ; records it) or at the line's end, and a THEN / ELSE clause keeps the IF's, as
                ; MS-BASIC's NEWSTT does. rp_exec records a line's or a resumed statement's.
                ; Evidence: docs/spec-basic-stmtpend.md.
                ; The statement boundary reads FPERR rather than clearing it. A
                ; pending code here means the statement that just finished faulted
                ; and nobody looked (`SCREEN 0*(1/0)`, `DEFUSR=0*(1/0)` and `FOR
                ; I=0*(1/0) TO 3` raise Division by zero on both references), so
                ; report it. The clear is then free: A is 0 on the fall-through
                ; exactly when the cell already is, so the cell is zero at every
                ; statement start. record_errline (which every raise passes
                ; through) consumes the code, so a trapped error's handler cannot
                ; re-raise the code that entered it. Cold boot must still zero the
                ; cell (see the cold-only hook above). Only a pending code takes
                ; the call, the same `call` as ever, so check_fperr_only's abort
                ; discards the same return word.
                ld      a,(FPERR)
                or      a
                call    nz,check_fperr_only ; the FIRST fault outranks the rest
                                            ; of the statement, including its end
                ld      de,TEMPPOOL         ; the temp-descriptor stack is emptied at
                ld      (TEMPPT),de        ; every statement boundary -- temps never
                                            ; survive past the statement that created
                                            ; them. Must use DE, not HL: HL is the
                                            ; live statement cursor (in: HL = token
                                            ; buffer). DE is dead on entry.
                ; A trap is dispatched between statements, not only between lines
                ; (an ON INTERVAL=1 handler lands at every statement boundary of a
                ; long line, as on the VG-8020). The STOP / CTRL-STOP latch is
                ; checked at every statement boundary, then the trap test: one RAM
                ; load in the no-trap case, before skipsp_test so A needs no saving.
                ; Evidence: docs/decision-missing-class-slicing.md §4.
                ; Each handler is reached by a `call` from exec_stmt, so it sees
                ; that stack depth (es_latch's break path drops that one frame;
                ; es_trap gets the stack exec_stmt called it with), and a latch
                ; skips the trap test at that boundary (es_bl). A press es_latch
                ; hands to a STOP trap fires at the next boundary.
                ; Evidence: evidence/trapstmt_run.out.
                ld      a,(INTFLG)
                or      a
                jr      nz,es_bl
                ld      a,(TRAPPEND)
                or      a
                call    nz,es_trap          ; basic/traps.asm; may not return
es_disp:
                call    skip_spaces         ; leading spaces are skipped (spec §5) --
                or      a                   ; skipsp_test inline
                ret     z                   ; end of line -> back to the prompt
                ; The dispatch is a table search, 3 B per statement token. A handler
                ; is entered with A = the statement token, HL = the cursor, Z set;
                ; B and C are untouched. The token is compared against `(hl)` in
                ; place, so no register is spent and A is never clobbered with the
                ; handler's address byte. tests/test_stmt_dispatch.py asserts all
                ; three.
                ; Evidence: docs/spec-basic-speedprof.md.
                ; An assignment is the commonest statement and never sits in the
                ; table. A = the statement byte here (skip_spaces / or a / ret z
                ; above), and tokenised text carries its identifiers upper-cased,
                ; so a range test is the whole letter test.
                sub     'A'
                cp      26
                jp      c,ex_let            ; a letter: assignment, no table walk
                ; Indexed dispatch. The keyword statement tokens are dense: $81
                ; (END) .. $D8 (LOCATE), 88 of them with no hole, so the handler's
                ; row is the token itself, biased. A is already token-'A' from the
                ; letter test, so one more `sub` biases it to token-$81; the three
                ; non-keyword statement bytes (':', '_' and the $FF function prefix)
                ; land outside 0..87. They are tested on the token itself, re-read
                ; from the cursor (1 B), because a handler's `in:` contract is
                ; A = the token (a biased compare handed ex_sep A=$B9).
                sub     END_TOKEN-'A'       ; A = token - $81 (mod 256)
                cp      STMT_TABLE_ROWS     ; 0..87 -> a keyword statement row
                jr      c,es_idx
                ld      a,(hl)              ; A = the token again
                cp      COLON
                jr      z,es_sep            ; ':' separator / empty statement
                cp      '_'
                jp      z,ex_call_us        ; _<name> -- the CALL abbreviation
                cp      PEEK_PREFIX
                jp      z,ex_ff_stmt        ; $FF -> MID$ / STRIG starting a statement
es_noentry:                                 ; a letter never reaches here
                jp      stmt_error
; A `:` is one boundary, not two. The boundary work above (PRDEST, the FPERR
; reader, TEMPPT, the STOP latch and trap test) ran with HL on the `:`, so
; re-running it for the statement after it would find FPERR / TEMPPT / PRDEST
; unmoved. Past the `:` only SAVTXT (RESUME's statement start) is new; the
; dispatch goes on from there. es_trap fires at the `:` (its handler resumes
; there, and the `:` then dispatches the same statement), so no boundary loses its
; trap test. ex_sep stays for the handlers that end on one.
es_sep:
                ld      (SAVTXT),hl         ; the `:` before the statement, where MS-BASIC keeps it
                inc     hl
                jr      es_disp
es_bl:
                call    es_latch            ; basic/keytrap.asm (A = INTFLG)
                jr      es_disp             ; no trap test at this boundary
; The rows of stmt_table (basic/field.asm) never cross a 256-byte page (asserted
; there), so the row's address is H = the table's page, L = its low byte + 2 x row:
; no 16-bit add, no push / pop of the cursor. Out: HL = cursor, A = the token, Z
; set, DE = the handler, B / C untouched.
es_idx:
                add     a,a                 ; 2 x row: 0..174
                add     a,low stmt_table    ; no carry (field.asm's assert)
                ex      de,hl               ; DE = the live cursor
                ld      l,a
                ld      h,high stmt_table   ; HL = the row
                ld      a,(hl)
                inc     l
                ld      h,(hl)
                ld      l,a                 ; HL = the handler's address
                ex      de,hl               ; HL = cursor, DE = the handler -- every
                ld      a,(hl)              ; handler's `in:` contract is HL = cursor,
                cp      (hl)                ; A = the token, Z set -- and B/C untouched.
                push    de                  ; The address goes via the stack, since HL
                                            ; is spoken for.
                ; DE = a stmt_table row: one dw per statement token $81..$D8 (STMT_TABLE_ROWS)
                ; z80flow: table stmt_table 88
                ret
; (stmt_table is in basic/field.asm.)

ex_sep:
                inc     hl
                jp      exec_stmt
ex_end:
                ; END is a run stop, so it records a CONT resume point like every
                ; other one. The position is the token right after END, i.e.
                ; mid-line: `10 END:PRINT"[9]"` + RUN + CONT prints [9] and then
                ; falls through to the next line (docs/spec-basic-cont-record.md
                ; §2.1, §3.2). HL is on the END token here, so the `inc hl` below
                ; is that position; HL is dead afterwards and A is reloaded, so
                ; cont_record's clobbers are free.
                ; Evidence: `END 1` is ERR 2 on the VG-8020.
                ; `END 1` is a syntax error, so the statement must end here; HL
                ; then sits on the ':' / end, the same resume position.
                call    stmt_bare_end       ; past the END token; Z iff 0 or ':'
                jp      nz,stmt_error
                call    cont_record         ; (basic/program.asm; run mode only)
                ; END terminates the run, so the handler context dies with it: after
                ; a handler ENDs the run, the next error traps afresh and a direct
                ; RESUME answers "RESUME without error" (docs/spec-basic-oneflg-
                ; reset-scope.md §2, §4). STOP does not come through here (it
                ; dispatches to ex_stop) and keeps the flag, so CONT can resume
                ; inside the handler after a Break.
                xor     a
                ld      (ONEFLG),a
                jp      end_line_end        ; ENDFLAG := 1; the run stops
ex_rem:
                ret                         ; rest of line is a comment -> done
ex_data:                                    ; DATA is a no-op at run time: skip its
                inc     hl                  ; verbatim body up to ':' or EOL, then
                ld      c,0                 ; continue with the next statement.
                                            ; C = in-quote flag: a quoted ':' is
                                            ; item content, not a separator
exd_lp:
                ld      a,(hl)
                or      a
                ret     z                   ; end of line
                cp      '"'
                jr      nz,exd_nq
                ld      a,c
                xor     1                   ; toggle quote mode
                ld      c,a
                jr      exd_step
exd_nq:
                cp      COLON
                jr      nz,exd_step
                bit     0,c
                jp      z,exec_stmt         ; unquoted ':' -> next statement runs
exd_step:
                inc     hl
                jr      exd_lp
; (ex_bload / ex_cload / ex_load / ex_bsave / ex_save / ex_csave and ex_screen /
; ex_color / ex_width / ex_key are in sub/loadsave.asm and sub/scrstmt.asm.)
; --- ex_let: variable assignment  <var> = <expr> --------------------------
; The name may be multi-character (significant to 2 chars; see vars.asm). A
; `$`-suffixed name (A$) is a string variable: the RHS is a string operand (a
; "literal" or another string variable) -- see ex_let_str. Numeric vars keep the
; integer path.
; The target is created before the right side is evaluated, as on the VG-8020
; (`X=FRE(0)` with X new sees the entry already allocated). The one lookup,
; var_alloc_or_find (find-or-create), runs here before eval, and its entry
; pointer rides the stack across the right side, so the store is var_store_at's
; direct write and never looks again.
; The pointer stays valid across the right side: a scalar entry's address moves
; only if something is inserted below it or the region's base moves.
; scv_alloc (sub/arrays.asm) inserts only at ARYTAB, the scalar region's end;
; entries are never deleted; the base is PRGEND + 2, which no expression moves.
; Nothing in an expression creates a scalar (VARPTR and variable reads find, an
; FN call's formals live in FN_PAREA); only statements do (LET, FOR, READ/INPUT
; targets, SWAP, DEF FN). An auto-DIM grows the array region above ARYTAB, and
; the string GC moves bodies, never entries. (ex_let_arr's element sits above
; ARYTAB and keeps its own offset correction.)
; Nothing undoes the early create: an error raised by the right side leaves the
; target standing with its zero value, as on the reference.
; Evidence: evidence/letnew_probe.py, evidence/letnew_run.out.
ex_let:
                call    var_str_type        ; A=1 if the name carries a `$` suffix
                or      a
                jr      nz,ex_let_str       ; string variable -> string assignment
                call    var_name_key        ; BC = key, HL past the name; (VARTYPE) =
                                            ; the resolved type (F3, repack only)
                ld      a,(hl)
                cp      '('
                ; Evidence: docs/archive/spec-basic-arrays.md §9.4, §10.
                jp      z,ex_let_arr        ; array-element lvalue (basic/arrays.asm)
                ld      a,(VARTYPE)         ; the LHS's resolved type, read before eval
                push    hl                  ; [cursor]
                call    vaof_oom            ; HL = the target's entry, created
                                            ; zero-valued if new (the one lookup);
                                            ; its type byte is what the store reads
                                            ; back. Out of memory raised inside.
                ex      (sp),hl             ; HL = cursor, [entry] across '=' + eval
                call    skip_eq             ; '=' crunches to $EF
                jr      nz,ex_let_err
                call    inc_eval            ; DE = value, HL = cursor (BC clobbered)
                call    check_expr_errors_popbc  ; discards the saved [entry] on an
                                            ; abort
                ex      (sp),hl             ; HL = entry, [cursor] across the store
                call    var_store_at        ; coerce DE/FAC into the ENTRY's own type and
                                            ; write it (basic/program.asm); may set
                                            ; FPERR on a coercion-time Overflow
                ; Canonical "statement done, unless FPERR is sticky" tail; both
                ; callers just arrive.
fp_stmt_done:
                pop     hl
                ld      a,(FPERR)           ; store-coercion Overflow aborts the
                or      a                   ; statement exactly like an eval()-time one
                jr      nz,fp_runtime_error ; (no stack cleanup needed, unlike
                                            ; check_expr_errors_popbc)
                jp      exec_stmt           ; continue the line
ex_let_err:
                pop     bc
                jr      stmt_error

; --- ex_let_str: string-variable assignment  A$ = <string operand> -----------
; HL is on the name's first letter (var_str_type did not advance it). Parse the
; name + `$`, create-or-find the target before the right side (as ex_let), the
; '=' token, then evaluate the RHS string operand into STRPTR and store it through
; the entry the lookup returned. A fresh entry's descriptor is zero-filled by
; scv_alloc (length 0, the empty string), so a GC inside the right side always
; sees a whole, valid descriptor.
ex_let_str:
                call    var_name_key        ; BC = dest key, HL past name + `$`
                ld      a,(hl)
                cp      '('
                ; Evidence: docs/spec-basic-arrays-slice3-strings.md §5.2.
                jp      z,ex_let_arr_str    ; string array-element lvalue
                                            ; (basic/arrays.asm)
                push    hl                  ; [cursor]
                ld      a,1                 ; type 1 -- the `$` unifier
                call    vaof_oom            ; HL = the entry (created empty if new),
                                            ; the one lookup; Out of memory raised
                                            ; inside
                ex      (sp),hl             ; HL = cursor, [entry] across '=' + str_eval
                call    skip_eq             ; '=' -> $EF
                jr      nz,ex_let_err
                call    str_eval_next       ; past '=', STRPTR -> RHS
                                            ; descriptor, HL advanced, CF=ok
    IF BASICINT_PINS
                jr      els_pin             ; (flags kept)
; MS-BASIC's relink location: a disk ROM's BINL calls it (CALBAS) once the program is loaded and VARTAB (the
; end of the program + 2) set; main's end marker (PRGEND) follows VARTAB, then every line's link is rebuilt.
                ds      $4253 - $, $00
ms_linker:                                  ; $4253
                ld      hl,(VARTAB)
                dec     hl
                dec     hl
                ld      (PRGEND),hl
                jp      relink
els_pin:
    ENDIF
                jp      nc,els_typecheck    ; not a string operand -> Type mismatch if
                                            ; it is a valid numeric one, else syntax
                                            ; error (basic/missing.asm)
                call    cepb_fp             ; e.g. A$=HEX$(65536.) aborts (the overflow
                                            ; happens inside str_eval's HEX$ argument
                                            ; conversion); enters
                                            ; check_expr_errors_popbc's FPERR-only half
                                            ; directly (str_eval owns the other)
                ex      (sp),hl             ; HL = entry, [cursor] across the store
                call    let_ref             ; a RHS in the program text is stored by
                                            ; reference, as on the VG-8020; anything
                                            ; else is copied (str_set_at)
                jp      fp_stmt_done

; --- sc_call: in basic/subromcall.asm -----------------------------------------

; --- inc_skip_paren: in basic/field.asm (for room) -------------------------
; --- skip_eq: skip_spaces, then "is it `=`?" -- Z iff EQ_TOKEN is next -----------
; Same flags contract as skip_comma; every caller branches on NZ.
skip_eq:
                call    skip_spaces
                cp      EQ_TOKEN
                ret

; --- skip_spaces: advance HL past 0x20 bytes -------------------------------
; Evidence: evidence/rst_scout.py.
skip_spaces:
                ld      a,(hl)
                cp      ' '
                ret     nz
                inc     hl
                jr      skip_spaces

; --- stmt_bare_end: "did this statement end right here?" --------------------
; in:  HL on the statement's own token.  out: Z iff the statement ends (end of
;      line or ':'), HL past the token and past any spaces, A = the byte there.
; The caller keeps its own branch on Z.
stmt_bare_end:
                rst    $10                ; past the statement's token
                or      a
                ret     z                   ; end of line
                cp      COLON
                ret                         ; Z iff ':'

; --- cur_lineno: HL = the line number of the line being run (CURLINE's +2/+3) --
; A leaf: no stack, no exit. Out: HL = line number, DE = CURLINE+3.
cur_lineno:
                ld      hl,(CURLINE)
                inc     hl
                inc     hl
                ld      e,(hl)              ; lineno LE -> DE
                inc     hl
                ld      d,(hl)
                ex      de,hl               ; HL = the line number
                ret

; Evidence: docs/spec-basic-error-handling.md §S1.
; --- fre_abort_low -------------------------------------------------------------
; The abort funnel (basic/arrays.asm) sets ENDFLAG + emits the fresh-line and
; prints; the shared error sites in interp.asm/program.asm jump to it.

; --- stmt_error: unknown statement -- report and return to the prompt -------
; A statement-level syntax error is trappable: every malformed statement raises
; ERR 2 into an armed `ON ERROR GOTO` handler rather than aborting the RUN.
; err_msgtab[2] is the syntax error string, so the untrapped output is the plain
; abort; ERRMARK/PRDEST keep their meaning.
; Evidence: measured on the VG-8020; docs/spec-basic-graphics-g8.md §7.
stmt_error:
                xor     a                   ; an error mid-PRINT# must reach the
                ld      (PRDEST),a          ; screen, not the half-written file
                call    errmark_expr; distinct from BLOAD's $EE tape error
                ; A syntax error must not outrank a fault that already happened:
                ; `FOR I=0*(1/0) STEP 2` reaches here with the division-by-zero
                ; code live and must report `Division by zero`. This is the
                ; first-error-wins rule at the one reader that raises a code of its
                ; own. With nothing pending the call returns and ERR 2 is raised.
                call    check_expr_errors
                ld      a,2                 ; -> trap if armed, else the identical
                jr      raise_error         ; message + abort (fre_abort_low tail)
    ; err_syntax lives in the low region (basic/arrays.asm). (docs/spec-basic-arrays-slice3-strings.md §5.3)

; --- type_mismatch_error: the statement-level abort for a string/number compare --
; The comparator has already set TMISMATCH (+ ERRMARK) and yielded 0 when a string
; met a non-string; the driver that owns the condition (ex_if / ex_let / exp_num)
; jumps here right after its eval()/ev_rel call. ev_rel has no mid-expression
; unwind, so this is the line abort, realized at the statement boundary.
; Evidence: docs/spec-basic-string-compare.md §3c.
type_mismatch_error:
                ld      a,13                ; ERR 13: type mismatch
                jr      raise_error
; The message text is hosted in the sub-ROM tenant (sub/errmsg.asm, keyed on
; ERRFLG=13); err_msgtab entry 13 is err_subhosted.

; --- fp_runtime_error: statement-level abort for runtime numeric errors --------
; (overflow / division by zero). The float ops (float-arith.asm) have no
; mid-expression unwind: they only set FPERR and yield a defined value (0), and
; the driver that checks FPERR right after its eval()/ev_rel call jumps here, so
; the abort is realized at the statement boundary (same pattern as TMISMATCH /
; type_mismatch_error).
; FPERR (1..10, an internal deferred-error numbering) maps to the MSX ERR code
; via the byte map `fperr_to_err`, then funnels into `raise_error` (below), which
; records ERRFLG/ERRLIN and prints the message (indexed from `err_msgtab` by ERR
; code). Every caller has already confirmed FPERR is nonzero, so 1..10 is the only
; domain this sees.
; Trapping goes through raise_error's own check, so SQR(-1)/LOG and array
; out-of-memory errors trap under ON ERROR.
; Evidence: docs/spec-basic-error-handling-s2a-packet.md §2/(c); docs/spec-basic-msgexact.md §3.1.
fp_runtime_error:
                ld      a,(FPERR)
                dec     a                   ; 0-based index (1..10 -> 0..9)
                ld      e,a
                ld      d,0
                ld      hl,fperr_to_err
                add     hl,de
                ld      a,(hl)              ; A = MSX ERR code
                jr      raise_error
; fperr_to_err is in basic/catalias.asm, reached only by the absolute
; `ld hl,fperr_to_err` above.
; The text of err_fp_divzero is sub-ROM-hosted (ERRFLG = 11): fperr_to_err ->
; raise_error -> err_msgtab entry 11 (err_subhosted).
; err_illegal_fn is an alias of the low-region err_illegal_fn_arr (its equ is in
; basic/aliases-early.inc). basic/subromcall.asm's err_subrom_absent aliases it
; too: the "sub-ROM is missing" message must stay main-resident.
; Evidence: docs/spec-basic-msgenc-carve.md §4.4 Q4.
; The text of err_resume_noerr is sub-ROM-hosted (ERRFLG = 22). It has two
; readers, err_msgtab entry 22 and raise_error_forced's own `ld hl` below, both
; keyed on 22 because raise_error_forced stores ERRFLG before it loads the message
; (docs/spec-basic-error-handling-s2b-packet.md §5.4: a bare RESUME with ONEFLG=0,
; i.e. no active trap).
; em_subscript/em_redim live in sub/errmsg.asm; only the err_msgtab pointer
; is here.

; --- raise_error: the dispatcher (docs/spec-basic-error-handling-s2b-packet.md §5.1) ---
; in: A = MSX ERR code (1..23). Never returns to its caller.
; Records ERR/ERL (ERRFLG/ERRLIN, sysvars.inc), then decides trap vs abort:
; ONELIN==0 (no handler) or ONEFLG!=0 (already inside a handler with no RESUME
; yet -> forced abort with the inner message) fall to ra_abort, the abort body
; (err_msgtab lookup -> fre_abort_low, basic/arrays.asm: zero PRDEST, fresh-line
; if mid-line, print the message, and in run mode " in <line>"). Otherwise the
; trap is taken: reset SP to the run-loop-clean SAVSTK anchor (the trap fires from
; arbitrary call depth; this must precede jp rp_lp), capture the erroring
; statement's resume context (CURLINE + SAVTXT) into ERRRESUME for a later
; RESUME, then reuse GOTO's branch mechanism (jp rp_lp) to jump to ONELIN's line.
; ONELIN stores the handler line's LINK address (find_line_bc's return convention,
; a CURLINE-shaped value).
; Clobbers A, DE, HL (and SP, on the trap path only).
raise_error:
                call    set_errflg          ; the hook, then ERR
                ; Evidence: `LPRINT "A[";1/0` measured on the VG-8020.
                ; An error ends a partial printer line, trapped or not:
                ; `LPRINT "A[";1/0` puts CR/LF on the printer before the handler's
                ; own output. A is reloaded below.
                ; Evidence: evidence/lpterrnl_run.out.
                call    lpt_flush
                ; A fault inside an FN body must not leave the shadow frame
                ; standing. Nothing unwinds fn_leave here (the trap path resets SP
                ; outright), so a stale FN_FEND would leave later references to a
                ; formal's name reading a dead slot. This store only matters for
                ; faults raised from inside a live frame: a deferred error such as
                ; `X/0` returns normally and fn_leave restores the frame the
                ; ordinary way. Free of register cost: record_errline clobbers A
                ; anyway and rerr_msg below reloads it from (ERRFLG).
                ; Evidence: evidence/deffn_knives.py.
                ld      a,low FN_PAREA
                ld      (FN_FEND),a
                ld      (USRC_KEY+1),a      ; drop the USR cache: a probe whose
                                            ; decline an error cut off must not
                                            ; answer a later RESUME
    IF (FN_PAREA & $FF) >= $80
                db      USRC_KEY_CLEAR_NEEDS_A_HIGH_BYTE_BELOW_80
    ENDIF
                ; The FN frames live in the pool and nothing unwinds `fn_leave` on
                ; this path, so they would stand until the next RUN/CLEAR and
                ; FRE(0) would shrink after a trapped error. The tenant walks the
                ; chain and restores the frontier; it returns at once when no FN
                ; call is live.
                ; The call is guarded because the error path must not cross a slot
                ; when it has nothing to do: some errors reach raise_error with the
                ; stack already wrecked by runaway recursion, and a slot crossing
                ; needs stack that machine no longer has. FNSP's high byte is zero
                ; exactly when no FN call is live (a live frame is a pool address).
                ld      a,(FNSP+1)
                or      a
                jr      z,rerr_nofn
                ld      l,FNF_UNWIND
                call    deffn_subcall       ; absent sub-ROM: nothing to unwind
rerr_nofn:
                call    record_errline
                ; Resolve the abort-fallback message first (into HL), then decide
                ; trap vs abort in raise_error_hl, so every error gets the trap
                ; check.
rerr_msg:                                  ; a label, zero bytes: `ON ERROR GOTO 0`
                                           ; inside a handler re-raises the error
                                           ; that entered it and enters HERE, past
                                           ; the ERRFLG store (the code is already
                                           ; the one being re-raised) and past
                                           ; record_errline, which would rewrite
                                           ; ERRLIN/DOT from the re-raise's line.
                                           ; ERR/ERL after the re-raise stay the
                                           ; original ones.
                ld      a,(ERRFLG)
                dec     a                  ; 1-based code -> 0-based index; code 0 wraps
                                           ; to $FF (>= N, so it too falls to unprintable)
                cp      ERR_MSGTAB_N       ; index >= N  <=>  code 0 (via $FF) or code > N
                                           ; (N derived from the table in
                                           ; basic/missing.asm)
                jr      nc,rerr_unprintable
                add     a,a                ; *2 (word table)
                ld      e,a
                ld      d,0
                ld      hl,err_msgtab
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl              ; HL = the message string
; --- raise_error_hl: the shared trap decision. in: HL = abort-fallback -----
; message, ERRFLG/ERRLIN already set. ONELIN is read via DE so HL (the message)
; survives to the abort path. Take the trap iff a handler is armed (ONELIN!=0) and
; we are not already inside one (ONEFLG==0); otherwise fall to ra_abort with HL.
raise_error_hl:
                ei                           ; a raise through p0cb (a statement in
                                             ; the sub ROM, OPEN / SAVE) abandons its
                                             ; CALSLT, so sr_slot's `ei` never ran;
                                             ; BASIC runs with interrupts enabled
                ld      de,(ONELIN)          ; DE = handler line LINK addr (kept to the end)
                ld      a,d
                or      e
                jr      z,ra_abort           ; no handler armed -> abort with HL's message
                ld      a,(ONEFLG)           ; tested SECOND: the trap arm leaves with
                or      a                    ; A = 0, which its RESUMEFLAG store reuses
                jr      nz,ra_abort          ; inside a handler, no RESUME -> forced abort
                ; take the trap (HL message discarded -- a trap prints nothing):
                ; The SP reset below is to the anchor, not the frontier, and that
                ; is deliberate: SAVSTK = CSP - 2 at the fault, i.e. where the run
                ; loop's `call exec` return lives, which the later `ret` needs.
                ; Using (CSP) breaks a row that otherwise passes with the pool/stack
                ; merge off.
                ld      sp,(SAVSTK)          ; unwind to the run-loop-clean depth
                ld      hl,(CURLINE)         ; capture the resume context via HL, so DE
                ld      (ERRRESUME),hl       ; keeps ONELIN for the CURLINE store below
                call    stmt_start          ; HL = the erroring statement's start
                ld      (ERRRESUME_TXT),hl
                xor     a                   ; A = 0 again for the RESUMEFLAG store
                ld      (CURLINE),de         ; CURLINE := ONELIN: point the run loop AT the
                                             ; handler line. rp_lp runs CURLINE's own body, so
                                             ; setting CURLINE IS the branch (GOTOFLAG is only
                                             ; consumed by rp_goto's POST-exec arm, never by
                                             ; rp_lp; a plain jp rp_lp would re-run the ERRORING
                                             ; line and, ONEFLG now 1, force-abort)
                ld      (RESUMEFLAG),a       ; A = 0 (the ONEFLG test): rp_lp runs
                                             ; CURLINE (the handler) fresh
                dec     a                    ; $FF, as the references store here; both
                                             ; readers test it with `or a`
                ld      (ONEFLG),a           ; inside a handler now
                jp      rp_lp
ra_abort:                                    ; the abort body (HL = message)
                ; An untrapped abort is a run stop too, and its resume point is the
                ; failing statement's own start, not the line start:
                ; `10 PRINT"[7]":B=ASC("")` + RUN + CONT re-raises `Illegal
                ; function call in 10` and does not reprint [7]
                ; (docs/spec-basic-cont-record.md §2.1, §3.4). SAVTXT is exactly
                ; that pointer, maintained by exec_stmt at every statement entry;
                ; the only clean source, since raise_error fires from arbitrary
                ; call depth.
                ; The push/pop pair is balanced before the `jp`, so the abort
                ; chain's depth-independence is untouched; fre_abort_low resets SP
                ; from SAVSTK as its own first act.
                push    hl                   ; guard the message across the record
                ; Back to text mode before the message: an untrapped error in
                ; SCREEN 2 would otherwise print into the bitmap, and only the
                ; prompt would return to text. txt_mode is the prompt's own rule
                ; (nothing in SCREEN 0/1); a trapped error never reaches this
                ; label, so a handler keeps its graphics mode. TOTEXT clobbers
                ; everything: the message rides the push above.
                ; Evidence: the VG-8020 shows the message on the text screen.
                call    txt_mode
                call    stmt_start
                call    cont_record          ; (basic/program.asm; run mode only)
                pop     hl
                call    hstke                ; an untrapped error, once
                jp      fre_abort_low
rerr_unprintable:
                ; err_subhosted rather than the err_unprintable marker: every code
                ; past the dense table (the sparse holes and 26..49 / 65..255) goes
                ; to the tenant with no main-side membership test. The tenant
                ; answers codes it does not know with its own `Unprintable error`.
                ld      hl,err_subhosted
                jr      raise_error_hl       ; through the trap check (ERROR n with a
                                             ; wild code still traps if a handler is armed)
; --- raise_error_forced: like raise_error but always aborts, never traps ---
; Used where there is no error context to resume from, so re-entering ONELIN's
; handler would be wrong even if one is armed: "RESUME without error" (ERR 22).
; raise_error's ONEFLG==0 trap decision would re-trap here (ONELIN can be
; non-zero, a handler armed but not active, while ONEFLG is 0).
; in: A = MSX ERR code. Clobbers A, DE, HL.
; Evidence: docs/spec-basic-error-handling-s2b-packet.md §5.4.
ex_resume_noerr:                    ; ERR 22 entry, falls through into raise_error_forced
                ld      a,22
raise_error_forced:                          ; reached only via ex_resume_noerr, A=22
                call    seterr_rec          ; set ERR and record ERL
                ld      hl,err_subhosted     ; ERR 22's message text, sub-ROM hosted
                jr      ra_abort             ; always abort, never trap; via ra_abort (not
                                             ; fre_abort_low) so the forced abort records a
                                             ; resume point too: `10 RESUME`, RUN, CONT
                                             ; re-raises `RESUME without error in 10`


; err_subhosted / err_unprintable must stay adjacent (see below).
; --- err_subhosted: one-byte message body for sub-ROM hosted error texts ------
; A body of just MSGESC_SUB tells print_msg_stopcr's pm_sub arm (basic/program.asm)
; to dispatch to the sub-ROM page-1 tenant, which reads ERRFLG and emits the text.
; err_msgtab's dense holes (12/15/18/19) and rerr_unprintable (the fall-through for
; every out-of-dense code) point here.
;
; Its position is load-bearing: err_unprintable must be the very next byte. When the
; sub-ROM is absent, subrom_call returns CF=1 without calling and pm_sub resumes the
; decode loop right here, printing `Unprintable error`. Do not insert anything
; between these two labels or reorder them (tests/test_msgenc.py asserts it).
err_subhosted:  db      MSGESC_SUB          ; falls through, deliberately
err_unprintable:
                db      "Unprintable error",0

; --- ex_error: ERROR n statement ----------------------------------------------
; The argument's domain is 1..255 (as the VG-8020): 0, >255 and negative values all
; raise ERR 5, so the full evaluated value is tested, not just its low byte:
; D<>0 (>= 256 or negative) OR E==0 -> A=5. In range -> A=E. A code outside
; err_msgtab goes to the sub-ROM message tenant (sub/errmsg.asm): it prints the
; code's text, offers 60..71 to the disk ROM, and answers any other code with
; `Unprintable error`.
; HL enters on the ERROR token. Clobbers A, DE, HL.
; The order is three shared helpers, as the VG-8020: the expression's own fault
; first (`ERROR "A"` 13, bare `ERROR` 24, `ERROR 70000` 6), then the byte range
; (`ERROR 300,1` / `ERROR -1,1` 5), then the statement end (`ERROR 1,1` 2), and only
; then value 0 -> 5. eval_byte_checked + mxf_require_end are the first three stages.
; Evidence: docs/spec-basic-error-handling-s2a-packet.md §3/(g).
; Evidence: evidence/errorarg_run.out.
ex_error:
                inc     hl                  ; past the ERROR token
                call    eval_byte_checked   ; E = 0..255: 13 / 24 / 6 / 5 raised here
                call    mxf_require_end     ; anything after it -> ERR 2 (DE survives)
                ld      a,e
                or      a                   ; Z <=> value 0
                jr      nz,ee_raise         ; 1..255 -> raise E verbatim
                ld      a,5                 ; 0 -> ERR 5 illegal fn
ee_raise:
                jp      raise_error

; --- ex_resume: RESUME / RESUME 0 / RESUME NEXT / RESUME <line> ------------
; HL enters on the RESUME token. ONEFLG=0 (no active trap) -> "RESUME without error"
; (ERR 22) via raise_error_forced, not raise_error (see its header).
; Otherwise clears ONEFLG. RESUME and RESUME NEXT are statements executed inside the
; handler, so this routine returns into the run loop rather than jumping: res_same /
; res_next set RESUMEFLAG+RESUMEPTR (+CURLINE) and `ret`, exec's normal return
; unwinds to rp_exec, which sees RESUMEFLAG and jumps to (RESUMEPTR). No SAVSTK
; reset is needed (the handler runs at the depth the trap established).
; RESUME <line> is a real branch, so it goes via GOTOTGT/GOTOFLAG like GOTO.
; RESUME NEXT's statement advance (scan_stmt_end) is a sub-ROM tenant
; (SUBROM_IDX_SCANSTMT, sub/errtrap.asm); see res_next. RESUME <line> shares
; GOTO's tail through goto_resolve (basic/program.asm).
; Clobbers A, BC, DE, HL.
; Evidence: docs/subrom-tenant-playbook.md §3A.
ex_resume:
                ld      a,(ONEFLG)
                or      a
                jr      z,ex_resume_noerr   ; if pasmo says "Relative jump out of
                                            ; range" here, use `jp`
                xor     a                   ; RESUME resets ERR to 0 (ERL is kept, as
                ld      (ERRFLG),a         ; the VG-8020, all four forms). Only on the
                                            ; trap-active path, so ex_resume_noerr is
                                            ; untouched; a malformed RESUME still aborts
                                            ; with ONEFLG intact (raise_error re-sets its
                                            ; own code)
                ; RESUME does not write `.` (DOT): an ordinary RESUME leaves `.` on
                ; the erroring line.
                ; Evidence: `.` after RESUME measured on both references.
                call    stmt_bare_end       ; Z iff the statement ends here
                jr      z,res_same
                cp      NEXT_TOKEN          ; RESUME NEXT
                jr      z,res_next
                call    req_lineno          ; RESUME <line> / RESUME 0 --
                                            ; BC = the line, HL past the operand
                ld      a,b
                or      c
                jr      z,res_same          ; RESUME 0 == RESUME
                ; Look the line up first, then leave the handler: a missing line must
                ; raise ERR 8 from inside the active handler, untrapped (as the
                ; VG-8020), otherwise the still-armed trap would catch it and loop
                ; for ever. goto_resolve shares find_line_bc, the undef check and
                ; GOTOTGT/GOTOFLAG with GOTO's tail (BC already holds the target) and
                ; returns only when the line exists; res_ctx then clears ONEFLG and
                ; `ret`s. Its CURLINE / HL writes are dead here: rp_goto sets CURLINE
                ; from GOTOTGT when the branch executes.
                call    goto_resolve
                jr      res_ctx
                nop                         ; layout pad, never executed
; res_next: RESUME NEXT -> the statement after the erroring one. Unlike res_same this
; does not call res_ctx: the tenant does that prep itself (ONEFLG:=0,
; CURLINE:=erroring CURLINE, reading ERRRESUME directly). It reports via SSE_OUT
; alone, since CALSLT clobbers all registers: a 2-byte pointer, always the resume
; point, with CURLINE the erroring line's. After an end of line it is that line's own
; $00 and the run loop steps to the next line itself, so RESUME NEXT on a program's
; last line, or in a direct line, ends the run.
; subrom_call returns CF=1 only if the sub-ROM is absent (never on the merged machine).
; Evidence: docs/subrom-tenant-playbook.md §2.
res_next:
                call    sc_inl1             ; reduced build w/o sub-ROM (never on
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SCANSTMT)
                                            ; the merged machine, which always ships it)
                ld      hl,(SSE_OUT)        ; the resume point -- CURLINE already correct
                jr      res_setptr
; --- res_ctx: leave the handler and restore the erroring statement's context -
; ONEFLG:=0, CURLINE:=the erroring statement's CURLINE, HL:=its text pointer
; (SAVTXT, as captured into ERRRESUME at trap time). Clobbers A, HL.
; Shared with `ON ERROR GOTO 0` inside an active handler, which needs the identical
; restore before it re-raises: the erroring line is reported, not the handler's, and
; a later CONT resumes at the erroring statement.
; The RESUME <line> arm above does not use it: it needs only ONEFLG:=0 (rp_goto sets
; CURLINE from GOTOTGT).
; Evidence: docs/spec-basic-onerr0.md §4.2; docs/onerr0-msx1-characterization.md (rows r.line, k.cont).
res_ctx:
                xor     a
                ld      (ONEFLG),a
                ld      hl,(ERRRESUME)
                ld      (CURLINE),hl
                ld      hl,(ERRRESUME_TXT)
                ret
res_same:                                   ; RESUME / RESUME 0 -> re-run the erroring
                call    res_ctx             ; statement; falls through to res_setptr
res_setptr:
                ld      (RESUMEPTR),hl
                jp      set_resumeflag_ret  ; shares RESUMEFLAG:=1 + ret with RETURN's
                                            ; tail (program.asm); the run loop's
                                            ; rp_resume jumps to (RESUMEPTR)

; --- check_expr_errors: shared post-eval() pending-error check -------------
; For drivers that need no extra stack cleanup before erroring (ex_if, exp_num via
; print.asm). Returns if no code is pending. On error it discards its own return
; address and jumps into the abort chain: fp_runtime_error prints the message and
; its final `ret` must return to our caller's caller, as a full statement abort.
; Otherwise it would land in the driver's code after the message was printed
; (`IF A$<5 THEN` would print "type mismatch" and then also "syntax error").
; Clobbers A.
;
; check_fperr_only is the same routine under a second name: there is one pending-error
; cell, so nothing is left to skip. The names stay because a caller entering at
; check_fperr_only asserts that a type fault cannot be pending there and that aborting
; on one would be a behaviour change (see the READ site in program.asm and the one in
; input.asm).
; Evidence: docs/spec-basic-penderr.md §5.1.
check_expr_errors:
check_fperr_only:
                ld      a,(FPERR)
                or      a
                jr      nz,cee_abort_fp
                ret

; --- check_expr_errors_popbc: the same check for drivers that must POP a --
; saved word off the stack before erroring (ex_let: the target's entry, created
; before the RHS; ex_let_str enters at cepb_fp directly). Returns, BC untouched, if
; clear. On error both the caller's saved word and our own return address are
; discarded (ours first, it is on top) before the abort chain fires.
; Evidence: docs/spec-basic-tmfp.md §3.
check_expr_errors_popbc:
cepb_fp:
                ld      a,(FPERR)
                or      a
                jr      nz,cepb_abort_fp
                ret
; --- cepb_abort_fp / cee_abort_fp: the discard-then-abort chain -------------
; Throw away k words of stack (k = 2 or 1), then jp fp_runtime_error. The 2-word
; entry falls through into the 1-word one (as ems_err_pop2 -> ems_err_pop1 in
; str-engine.asm); vars.asm's elas_abort_fp is an `equ` onto these labels.
;
; `pop de` is a safe choice of register: the popped word is discarded, and
; fp_runtime_error writes A, DE and HL before reading any register (raise_error
; documents the same clobber set), so DE is dead on every path out of here.
; Deleting the pops themselves is not observable, because raise_error resets SP
; outright; the four entries are witnessed by retargeting the abort and watching
; the ERR code move.
; fp_runtime_error and stmt_error are not interchangeable here: stmt_error opens with
; `call check_expr_errors` (first error wins) and also stores ERRMARK $DD, which
; basic/missing.asm's els_tc_common reads.
; Evidence: docs/spec-popraise.md.
; Evidence: evidence/popmerge_knives.py, evidence/popmerge_probe.py.
cepb_abort_fp:
                pop     de                  ; discard the caller's saved key
cee_abort_fp:
                pop     de                  ; discard our own dead resume addr
                jp      fp_runtime_error    ; a type fault arrives here too, as
                                            ; FPERR_TYPEMM -> fperr_to_err 10 -> ERR 13,
                                            ; the same code and err_msgtab entry as
                                            ; type_mismatch_error

; --- ex_letkw: optional LET keyword before an assignment -------------------
ex_letkw:
                rst    $10                ; past the LET token
    IF G8_RESIDENT
                ; `LET VDP(0)=2` / `LET BASE(0)=...` are ERR 2 on the reference.
                ; Without this they fall into ex_let, which takes the token for a
                ; variable name and silently assigns to nothing.
                ; Evidence: docs/spec-basic-graphics-g8.md §3.
                ld      a,(hl)
                cp      VDP_TOKEN
                jp      z,gfx_syntax
                cp      BASE_TOKEN
                jp      z,gfx_syntax
    ENDIF
                ; Any target that is not a letter is a Syntax error, TIME included
                ; (`LET TIME=5` is ERR 2 on the reference). ex_let's name parse
                ; requires a letter, and only the implicit-LET path guaranteed it:
                ; `LET 5=1` handed it a digit token, the DEF type lookup indexed
                ; below the table and the store wrote a garbage-typed value. It must
                ; raise directly: routing TIME to ex_time_assign would perform the
                ; assignment, since HL sits on the TIME token as in the legal bare
                ; form. stmt_error is a trappable ERR 2.
                ; Evidence: evidence/t6enum_b5.out.
                ld      a,(hl)
                ; Evidence: docs/spec-basic-time.md §1.4.
                call    is_letter           ; CF set = letter, A preserved
                jp      nc,stmt_error
                jp      ex_let              ; reuse <letter> = <expr>

; --- ex_goto: GOTO <line> --------------------------------------------------
; The target is the line-number reference $0E,<lineno LE> (the tokeniser emits
; this for a number after GOTO/THEN). Resolves it to the line's address, parks it
; in GOTOTGT and raises GOTOFLAG; the RUN loop performs the branch. `ex_goto_at`
; is the same with HL already on the $0E token (used by IF...THEN <line>).
ex_goto:
                inc     hl                  ; past the GOTO token
ex_goto_at:
                call    skip_spaces
                call    req_lineno          ; $0E expected -- BC = the
                                            ; line, HL past the operand
; goto_resolve: shared tail. RESUME <line> (ex_resume) jumps in here with BC already
; holding its target line number.
goto_resolve:
                call    find_line_bc        ; CF set + HL = line addr if found
                jr      nc,ex_goto_undef
                ld      (GOTOTGT),hl
                ld      a,1
                ld      (GOTOFLAG),a
                ret
ex_goto_undef:
                ld      a,$DB               ; "undefined line" landmark
                ld      (ERRMARK),a
                ld      a,8                 ; ERR 8: undefined line number
                jp      raise_error

; --- errmark_expr: the expression-error landmark ---------------------------
; `ld a,$DD` + `ld (ERRMARK),a` (the ev_f_err convention), shared by cold error
; paths. Leaves A = $DD and writes no flag.
;
; It must be sited after an unconditional `jp`: placed immediately above
; `raise_error_hl`, which `rerr_msg` falls through into, every untrapped error ran
; this block instead of the abort and returned silently. A helper may only be
; spliced where the instruction above it cannot reach it.
; errmark_ret0: DE := 0 and fall into the marker. End state A = $DD, DE = 0, F
; untouched.
errmark_ret0:
                ld      de,0
errmark_expr:
                ld      a,$DD
                ld      (ERRMARK),a
                ret
; err_line's text is sub-ROM hosted (ERRFLG = 8); ex_goto_undef reaches it through
; raise_error, which sets ERRFLG.

; --- ex_if: IF <expr> THEN <clause> [ELSE <clause>] ------------------------
; A clause is either a line number (implicit GOTO) or statements. The condition is
; true when the expression is non-zero.
ex_if:
                rst    $10                ; past the IF token
                call    eval                ; DE = condition, HL after expr
                call    check_expr_errors   ; `IF A$<5 THEN...` / a runtime
                                            ; numeric error both abort before either clause
                ; Float truthiness: any nonzero float is true (`IF .5 THEN` takes the
                ; true branch), so a float condition must not be judged by the
                ; truncated DE (.5 -> 0). FACTYP<>2 -> substitute DE := 0/1 from FAC's
                ; lead byte (0 <=> value 0), so the D/E tests below stay the only
                ; truthiness judges.
                call    factyp_is2
                jr      z,exif_truth_ok
                ld      de,0
                ld      a,(FAC)
                or      a
                jr      z,exif_truth_ok
                inc     e                   ; nonzero float -> DE=1 (true)
exif_truth_ok:
                call    skip_spaces
                cp      THEN_TOKEN
                jr      z,if_then
                cp      GOTO_TOKEN          ; `IF <expr> GOTO ...` is `IF <expr> THEN ...`:
                jr      z,if_then           ; a line number after GOTO jumps, anything
                                            ; else runs as THEN's statements (`IF 1 GOTO
                                            ; PRINT"X"` prints X; `IF 1 GOTO` alone is
                                            ; fine); a bare GOTO statement is still ERR 2
                                            ; Evidence: `IF <expr> GOTO` measured on the VG-8020.
                                            ; Evidence: evidence/ifgoto_run.out.
                jp      stmt_error
if_then:
                rst    $10                ; past THEN
                ld      a,d                 ; condition true?
                or      e
                jr      z,if_false
                ld      a,(hl)              ; true: line number -> GOTO, else run
if_lineno:                                  ; shared tail: the ELSE arm
                call    is_lref             ; jumps here with A = (HL)
                jr      z,ex_goto_at        ; HL on $0E / $0D -> conditional GOTO
                jp      exec_stmt
if_false:
                call    if_skip_to_else     ; scan to ELSE token or end of line
                or      a
                ret     z                   ; no ELSE -> line done
                rst    $10                ; past the ELSE ($A1) token
                jr      if_lineno           ; ELSE <line> -> GOTO, else <statements>

; --- if_skip_to_else: token-aware scan to the ELSE token or EOL -------------
; out: HL on the $A1 ELSE token (A = $A1) or on the 0 terminator (A = 0).
; Steps over operand bytes so a value that happens to equal $A1/$00 is not
; mistaken for a delimiter.
; The scan counts nested `IF`s: each nested IF consumes one ELSE, so a false outer IF
; is not caught by a nested IF's ELSE, while an ELSE at its own level still catches it.
;
;   B=9 : IF 0 THEN IF 1 THEN B=1 ELSE B=2                gives 9
;   B=9 : IF 0 THEN IF 1 THEN B=1 ELSE B=2 ELSE B=3       gives 3
;
; ("a false IF ends the line" fits the first row but not the second.)
; C is dead at both call sites and tok_skip preserves it. tok_skip_to, a flat scan
; with the terminator in C, is the other caller's entry (DEF FN, C=COLON).
; Evidence: nested-IF rows measured on both references.
if_skip_to_else:
                ld      b,0                 ; nested-IF depth
ifs_lp:
                ld      a,(hl)
                or      a
                ret     z                   ; end of line -> no ELSE for us
                cp      ELSE_TOKEN
                jr      z,ifs_else
                cp      IF_TOKEN
                jr      nz,ifs_step
                inc     b                   ; a nested IF claims the next ELSE
ifs_step:
                call    tok_skip            ; token-aware: quotes/REM/DATA/floats
                jr      ifs_lp
ifs_else:
                ld      a,b
                or      a
                jr      nz,ifs_nested
                ld      a,ELSE_TOKEN        ; the caller tests A -- restore it
                ret
ifs_nested:
                dec     b                   ; this ELSE belongs to a nested IF
                jr      ifs_step

; --- skip_stmt_tail: advance HL to this statement's ':' or EOL --------------
; `GOSUB <line> ZZ` is accepted and the tail is never executed; the resume point is
; after the statement (not after the line): `GOSUB 100 ZZ:A=A+10` still runs the
; `:` statement.
; It preserves BC because BC is the branch target (req_lineno and eon_seek_nth return
; the target line there), and tok_skip_to takes its terminator in C.
;   in:  HL -> the rest of the statement.   out: HL on ':' or the 0 terminator.
;   clobbers A (tok_skip's own; HL is the point).
; Evidence: `GOSUB <line> ZZ` is accepted on both references.
skip_stmt_tail:
                push    bc
                ld      c,COLON
                call    tok_skip_to
                pop     bc
                ret

tok_skip_to:                                ; C = the terminator token
                ld      a,(hl)
                or      a
                ret     z                   ; end of line
                cp      c
                ret     z                   ; terminator found
                call    tok_skip
                jr      tok_skip_to

                include "basic/tokskip-body.inc"

; skip_to_eol / ste_done are not defined in this build; sub/lineedit.asm has its own.

; --- the shared Group-B checked-coercion leaves ------------------------------
; The int-argument statements/functions (STRING$/SPACE$/ON/WIDTH byte 0..255;
; VPOKE/VPEEK VRAM 0..16383) must raise the reference's Overflow (ERR 6, arg > int16)
; or Illegal function call (ERR 5, in int16 but out of the per-site range), not
; silently take a wrong low byte. Each re-coerces the argument checked from FAC
; (fac_to_int_strict re-derives it: an out-of-int16 value is still a float in FAC even
; though eval's silent flt_to_int16 zeroed DE). They sit at the end of the file so
; they do not land between page 1's dense forward `jr`s and their targets
; (goto_resolve/ex_if).
;
; get_int16_checked: FAC -> DE = int16 (-32768..32767), aborting ERR 6 if the
; magnitude exceeds int16. HL (the caller's token cursor) is guarded across the
; conversion (fac_to_int_addr/_strict clobber HL). The check_fperr_only tail, on
; FPERR, pops this frame's return addr and jumps into the abort chain (SAVSTK resets
; SP), else returns clean with DE preserved. Clobbers A.
get_int16_checked:
                push    hl
                call    fac_to_int_strict   ; DE = int16; FPERR=1 if |x|>32767
                pop     hl
                jp      check_fperr_only    ; ERR 6 (aborts) or ret with DE intact
; get_vram_arg: FAC -> DE = a VRAM address 0..16383, else abort (ERR 6 if >int16,
; ERR 5 if in-int16 but outside 0..16383 -- top two address bits set, incl. any
; negative). Serves VPOKE (statement) and VPEEK (function; see expr.asm). A/HL kept.
get_vram_arg:
                call    get_int16_checked
                ld      a,d
                and     $C0                 ; 0..16383 iff $0000..$3FFF (top 2 bits clear)
                ret     z
                jr      gb_illegal
; --- the string engine's argument-domain leaves -----------------------------
; Evidence: docs/spec-basic-str-domain.md §4.
; CHR$/LEFT$/RIGHT$/MID$/INSTR call these instead of `eval`: out-of-range arguments
; raise instead of computing a wrong answer. They fold `eval` into the check, so each
; site's `call eval` becomes `call eval_byte_arg` at no cost and the check is paid
; once, here.
;
; No register guards are needed at any site: get_int16_checked guards HL (the token
; cursor) across the conversion, and get_byte_arg returns D=0/E=byte with only A
; clobbered.
;
; Evidence: docs/spec-basic-abort-depth.md.
; Both leaves abort via raise_error from deep inside the expression evaluator, which
; is correct only because fre_abort_low resets SP from SAVSTK. Host unit tests cannot
; cover them (tests/msxtest.py calls `eval` directly, so SAVSTK is never set); the
; openMSX differential `make str-domain-acceptance` is the instrument.
;
; --- the checked leaves: eval + the deferred-error test + coerce --------------
; Evidence: docs/spec-basic-evalchk.md §1, §3.2 (characterization §2); docs/spec-basic-abort-depth.md §4.
; These two differ from eval_byte_arg / eval_pos_arg by one call: a statement handler
; must surface an error the argument expression already raised before it coerces.
; fac_to_int_strict does not clear FPERR, but it writes FPERR=1 on an out-of-int16
; magnitude over a pending FPERR=2, so a value that both faulted and overflows would
; report whichever was written last:
;
;   WIDTH 70000+0*(1/0)      VG-8020 / CF-3300: ERR 11
;   WIDTH 70000+0*SQR(-1)    VG-8020 / CF-3300: ERR  5
;   CLEAR 70000+0*(1/0)      VG-8020 / CF-3300: ERR 11
;
; Two entry points for two coercions (WIDTH/FIELD want a byte, CLEAR an int16 with a
; sign test); they nest, since get_byte_arg is get_int16_checked plus a byte stage.
;
; The extra frame is safe: each call site tests one frame deeper than the handler, but
; both abort arms reset SP from SAVSTK before printing (raise_error_hl's
; `ld sp,(SAVSTK)` on the trap path, fre_abort_low's on the untrapped one);
; type_mismatch_error and fp_runtime_error both funnel through raise_error.
;
; Clobbers A. HL (cursor) and DE (the value) survive.
; Evidence: tests/test_str_fn.py.
eval_int16_checked:
                call    eval
                call    check_expr_errors   ; TMISMATCH -> ERR 13; a deferred
                                            ; FPERR -> its own code, before the
                                            ; coercion can overwrite it
                jr      get_int16_checked
; eval_byte_checked: the same, narrowed to 0..255. `jr gba_byte` rather than a
; second `call get_byte_arg`, so the int16 stage is not run twice.
eval_byte_checked:
                call    eval_int16_checked  ; DE = int16 (or aborts)
                jr      gba_byte

; eval_pos_arg: eval + a 1..255 POSITION. MID$'s p and INSTR's p are 1-based, so 0 is
; rejected on top of get_byte_arg's rule (MID$("abc",0) raises).
eval_pos_arg:
                call    eval_byte_arg       ; A = E = 0..255 (or aborts)
                or      a
                ret     nz
                jr      gb_illegal          ; p = 0 -> Illegal function call
; eval_byte_arg: eval + get_byte_arg's plain 0..255. CHR$'s code, LEFT$/RIGHT$'s
; n, MID$'s count (function and statement).
eval_byte_arg:
                call    eval
                jr      get_byte_arg
; conint_body -- CONINT ($521F) for code outside BASIC: the integer sits at DAC+2 (MS-BASIC's shape),
; where get_byte_arg reads DE; a float is converted by get_byte_arg and DE is overwritten.
conint_body:
                ld      de,(DAC+2)
; get_byte_arg: FAC -> A = E = a byte 0..255, else abort (ERR 6 if >int16, ERR 5
; if in-int16 but >255 or negative -- high byte non-zero). Serves STRING$ (count
; and char code), SPACE$, ON n, WIDTH n, and the string engine via the leaves above.
; DE preserved (D=0, E=byte) for ON's eon_seek_nth. Clobbers A.
;
; Its int16 stage accepts -32768..32767, not the |x| <= 32767 that
; fac_to_int_strict's header suggests: CHR$(-32768) raises Illegal function call and
; CHR$(-32769) raises Overflow on the VG-8020.
get_byte_arg:
                call    get_int16_checked
; gba_byte: the byte stage alone, for a caller that has already run the int16 one
; (eval_byte_checked). A label, not a routine.
gba_byte:
                ld      a,d
                or      a                   ; high byte set -> >255 or negative
                jr      nz,gb_illegal
                ld      a,e
                ret
; ex_donothing: the statement handler for SET / IPL / CMD, an `equ` alias of
; gb_illegal (defined in basic/aliases-early.inc). Those words are tokenised and then
; refused, which is the reference's whole behaviour for them. The alias keeps
; `stmt_table`'s targets `ex_*` labels (tests/test_stmt_dispatch.py asserts that).
; It is a label, not a decision: anything sited on `ex_donothing` serves every one of
; `gb_illegal`'s callers too; a SET/IPL/CMD-specific behaviour needs its own body.
; ev_f_attr: the function face of the same alias, for `ATTR$` (reached from `ev_f`).
gb_illegal:                                 ; shared tail: the disk verbs'
                ld      a,5                 ; unclaimed hooks and str-engine's MID$ bound
                jp      raise_error         ; ERR 5 illegal function call  -- jump here
