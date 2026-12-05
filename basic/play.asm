; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; play.asm -- the PLAY statement's resident head (ex_play) and the PLAY(n) function
; (ev_f_play, true while the asked-about voices are sounding).
;
;   PLAY "mml"[,"mml"[,"mml"]]     parse up to three MML voice strings
;
; PLAY splits (spec docs/spec-basic-audio-play-slice2a.md §3/§4): the heavy MML
; PARSER is a page-1 sub-ROM tenant (play_parse_tenant, SUBROM_IDX_PLAY_PARSE);
; this resident stub only evaluates the up-to-three string arguments and marshals
; each voice's (body pointer, length) into that voice's VCB, then hands off with a
; single subrom_call. The tenant parses each string into its VOICxQ ring buffer and
; sets MUSICF last. PLAY returns immediately after the parse; the queued music is
; played by the repacked C-BIOS's own player from the timer interrupt.
;
; Marshalling is faithful (Q2): each voice's MML (ptr,len) go into the standard MSX
; VCB fields VCXPTR/VCXLEN (basic/sysvars.inc), and AUDIO_VMASK (reusing DISKOP_OP
; -- audio and disk are never in flight together) carries the voices-present mask.
; DE runs along the three VCBs' [len][ptr] slots (VCBA/VCBB/VCBC, VCB_STRIDE
; apart, all in page $FB): the slot has a descriptor's layout, so one 3-byte ldir
; fills it; AUDIO_VMASK takes 1/3/7 as voices fill in order; the 3-voice cap is
; E passing VCBC's slot.
;
; Clean-room: original code. PLAY *syntax* (comma-separated per-voice MML strings)
; is the public MSX-BASIC language reference; the work-area layout is the MSX2
; Technical Handbook (also reserved by our target C-BIOS). No disassembly.
;
; Entry: ex_play, HL on the PLAY token. Repack-only (the tenant it drives is page-1,
; which only the repack build reaches); PLAY is dispatched, not resident.
ex_play:
                inc     hl                  ; past the PLAY token
; pl_args -- PLAY's body, HL at the first argument. ALSO ENTERED from the pinned
; $73E5 (basicint_play, basic/missing.asm): games call the reference's $73E5 -- its
; PLAY body -- with HL at their own "..." arguments and expect it to RETURN (A View
; to a Kill; scratchpad/basicint_73e5_probe.py). D-AVTAK, 2026-10-15.
pl_args:
                xor     a
                ld      (AUDIO_VMASK),a     ; no voices present yet
                ld      de,VCBA+VCX_VCXLEN  ; DE = this voice's [len][ptr] slot
    IF (VCBA+VCX_VCXLEN)/256 != (VCBC+VCB_STRIDE+VCX_VCXLEN)/256
                db      PL_VOICE_STEPS_E_ALONE_VCB_SLOTS_MUST_SHARE_A_PAGE
    ENDIF
    IF VCX_VCXPTR != VCX_VCXLEN+1
                db      PL_VOICE_COPIES_LEN_PTR_WHOLE_VCXPTR_MUST_FOLLOW_VCXLEN
    ENDIF
                ; Each voice is a REQUIRED string expression (empty "" is allowed),
                ; commas separate voices. A numeric operand is a Type mismatch
                ; (PLAY 5), and PLAY"","E" is fine -- both still as the old header
                ; said and as basic_probe_play.py confirmed.
                ; 🔴 BUT ITS OTHER HALF WAS WRONG, AND D-PLAYOP MEASURED IT
                ; (docs/spec-basic-playop.md, 11 rows x 3 machines). The header
                ; used to say "a bare comma / MISSING OPERAND is a Syntax error
                ; -- matching the VG-8020". The bare comma is; the missing
                ; operand is NOT. `PLAY` and `PLAY:PRINT1` are ERR 24 `Missing
                ; operand` on BOTH references and were ERR 2 here. One citation
                ; was carrying two claims and only one of them had been run.
                ; 🎯 AND THE SPLIT IS THE ORDINARY ONE: a required slot that ENDS
                ; where a value was needed is 24; an EMPTY operand terminated by
                ; ',' is 2 (D-MISSOP's rule, docs/spec-basic-missop.md §5).
                ; ⚠️ pl_voice IS A LOOP -- `jr pl_voice` below re-enters it after
                ; every comma -- so each test here has TWO entry conditions, the
                ; first voice and a subsequent one. Both were measured and both
                ; answer the same way: `PLAY"A",` and `PLAY"A",:PRINT1` are 24,
                ; `PLAY"A",,"C"` is 2. Reading the sites as four INSTRUCTIONS
                ; would have missed that they are seven ROWS.
pl_voice:
                ; 🔴 THE TRAMPOLINE ARITHMETIC BELOW IS NOW MOOT AT THIS SITE,
                ; and it is inverted rather than deleted because its REASONING is
                ; still right elsewhere. It read: two open-coded `jp z,loc_missing`
                ; cost +2 B against a 3 B `ep_missing: jp loc_missing` trampoline,
                ; so inline wins below four sites (D-PAINTMISS reasoned the
                ; opposite way at FOUR `jr` sites and was right for its case).
                ; D-NGRAM2 changes the question: the choice is no longer
                ; inline-vs-trampoline for the JUMP, it is whether the whole
                ; five-instruction TEST is shared -- and at six sites it is.
                ; loc_missing is still `equ g8_missing` in the shipping build and a
                ; real body in the !G8_RESIDENT arm, so both switch arms assemble.
                call    req_operand         ; A = (HL); `PLAY` / `PLAY:` -> ERR 24
                cp      ','
                jr      z,pl_syntax         ; bare comma (PLAY ,"E") -> Syntax error,
                                            ; measured 2 on both references at BOTH
                                            ; entry conditions -- this one does NOT move
                push    de                  ; str_eval clobbers DE (the VCB slot)
                call    str_eval            ; STRPTR -> [len][ptr]; VALTYP=1; CF=1 ok;
                pop     de                  ;   HL advanced past the operand
                jp      nc,pl_typeerr       ; not a string form (numeric) -> Type mismatch
                push    hl                  ; save the line cursor
                ld      hl,(STRPTR)         ; HL = descriptor [len][ptr]
                ld      bc,3                ; VCXLEN/VCXPTR have the SAME layout:
                ldir                        ;   copy it whole; DE -> slot + 3
                ld      hl,AUDIO_VMASK
                scf                         ; voices fill in order: mask 0->1->3->7
                rl      (hl)
                pop     hl                  ; restore the line cursor
                ; after a string, an optional ',' introduces the next voice
                call    skip_comma
                jr      nz,pl_dispatch      ; no separator -> argument list done
                inc     hl                  ; consume the ',' separator
                ld      a,e                 ; all three VCBs sit in page $FB:
                add     a,VCB_STRIDE-3      ;   step E alone to the next voice's slot
                ld      e,a
                cp      low (VCBC+VCB_STRIDE+VCX_VCXLEN)
                jr      c,pl_voice          ; a 4th voice string falls into Syntax error
pl_syntax:
                ld      a,2                 ; Syntax error. D-PLAYOP: NOT "missing/bad
                                            ; voice operand" any more -- a MISSING one is
                                            ; ERR 24 at loc_missing above. What is left
                                            ; here is the EMPTY operand before a ','
                                            ; (`PLAY,"E"`, `PLAY"A",,"C"`) and the 4th
                                            ; voice string, both measured 2 on both
                                            ; references. The 4th-voice site is the one
                                            ; TODO.md marked UNMEASURED and told nobody
                                            ; to assume: it is 2, and it stays.
                jp      raise_error         ; via raise_error so ON ERROR can trap it (the
                                            ; VG-8020 traps this; stmt_error would not)
pl_dispatch:
                call    check_expr_errors   ; surface a deferred string error (FPERR/TMISMATCH)
                xor     a
                ld      (AUDIO_STATUS),a    ; a NEW PLAY (PLAY_MORE would continue one)
pld_go:
                ld      a,(JIFFY)
                push    af                  ; [the frame this window is tried in]
                push    hl                  ; save the statement cursor -- CALSLT clobbers HL
                call    sr_inl1             ; D-STUBINL: CF=1 iff the sub-ROM is absent (no call made)
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PLAY_PARSE)
                pop     hl                  ; restore cursor so exec_stmt chains the next stmt
                pop     bc                  ; B = that frame (`pop` keeps CF)
                jp      c,pl_absent
                ld      a,(AUDIO_STATUS)    ; tenant result (RAM; subrom_call's CF is absence)
                or      a
                jr      z,pld_done
                cp      PLAY_MORE
                jp      nz,pl_parse_err     ; nonzero = the ERR code the tenant chose
                ; 🎯 D-PLAYQUEUE: a voice's ring is FULL. The VG-8020's PLAY waits
                ; here until the music has played enough to take the rest -- twelve
                ; bars in a loop: the first three return at once, each later one
                ; about a bar later (scratchpad/playqueue_measure.out). Main waits,
                ; not the tenant (a page-1 tenant must not wait): one frame, then
                ; the next window. Ctrl-STOP leaves PLAY; the run loop's own check
                ; at the next statement sees the key still down and breaks.
                ; 🔴 D-PLAYPHASE (2026-11-05): NOT a bare `halt`. The tick that frees
                ; room can run DURING the window call, after its room test; a `halt`
                ; then waited a whole frame more, and the PLAY returned a jiffy late
                ; -- or not, by where in the frame the interpreter happened to call
                ; it. playqueue_gate's block points read 98 98 98 on the VG-8020 and,
                ; after a pure interpreter speed-up, 99 97 98 here
                ; (scratchpad/trapcost3_playqueue.out). A frame that passed during the
                ; window means: try again now.
                ld      a,(JIFFY)
                cp      b
                jr      nz,pld_brk
                ei
                halt
pld_brk:
                push    hl
                call    BREAKX
                pop     hl
                jr      nc,pld_go
pld_done:
                jp      pl_exit             ; PLAY returns immediately: chain the next
                                            ; stmt -- or back to a $73E5 caller. NOT a
                                            ; `ret` + a pushed exec_stmt: this file sits
                                            ; ahead of D-BASICINT's pins, and 2 B here
                                            ; drove their `ds` negative (pasmo then
                                            ; writes an EMPTY binary, rc 0)
; D-DUPSPAN2: an ALIAS, not a second copy -- byte-identical to tm_raise,
; and POSITION-INDEPENDENT by tools/dupspan_indep.py (terminates, no
; escaping relative jump, not entered by fallthrough, same ROM region).
; The NAME and every call site survive; un-alias here for a distinct face.
pl_parse_err    equ     tm_raise
pl_typeerr      equ     type_mismatch_error ; ERR 13 (interp.asm: `ld a,13 / jr raise_error`;
                                            ; D-REREAD batch 8, was a 5 B copy)
; D-DUPSPAN: an ALIAS, not a second copy -- the two instructions were
; byte-identical to interp.asm's gb_illegal, on gfx_absent's own precedent.
; The NAME and every call site survive; un-alias here to give this site a
; distinct face and nothing else moves.
; (pl_absent = gb_illegal: its equ is in basic/aliases-early.inc -- pasmo 0.5.3, D-PASMO053)

; --- ev_f_play: the PLAY(n) FUNCTION (D-PLAYFN) -----------------------------
; `PLAY(n)` reports the BACKGROUND-QUEUE state, and is a different surface from
; the PLAY STATEMENT above -- same token, expression position. Measured on both
; references (docs/spec-basic-playfn.md), not inherited:
;
;   PLAY(0)   -1 iff ANY of the three voices is still sounding, else 0
;   PLAY(1..3)  -1 iff THAT voice is, else 0
;   PLAY(4), PLAY(-1)               ERR 5
;   the argument TRUNCATES toward zero: PLAY(2.7) reads voice 2, PLAY(3.7)
;   reads voice 3 (rounding would have made the first read voice 3 and the
;   second ERR 5 -- the two rows that separate the rules)
;
; 🎯 THE STATE IS ALREADY MAINTAINED, which is what makes this a function and not
; a feature: playsvc.asm's H.TIMI servicer clears each voice's MUSICF bit at
; OP_END, so MUSICF's bits 0/1/2 (voices A/B/C) ARE the answer. ⚠️ play.asm's own
; header still said "Slice 2a has NO live drain (the interrupt servicer is Slice
; 3), so PLAY returns immediately after the parse" -- true of the sentence about
; returning, stale about the drain: basic/playsvc.asm ships.
;
; The mask is a TABLE rather than a shift loop because n=0 is not voice 0 -- it is
; all three -- so the "any" case is a table entry instead of a special case.
ev_f_play:
                inc     ix                  ; past the PLAY token
                push    ix
                pop     hl
                call    g8_open_paren       ; DE = n, HL past ')'; ERR 13 on a string
                push    hl
                pop     ix
                ld      a,$FC               ; 0..3: only the low two bits may be set
                call    gfx_chk_dom         ; A = E; ERR 5 (gfx_err5 = gb_illegal) if not
                                            ; (D-REREAD batch 8, was an 11 B open check)
                ld      hl,pl_fn_mask
                add     hl,de               ; D is 0, checked above
                ld      a,(hl)
                ld      hl,MUSICF
                and     (hl)                ; the voices asked about that are sounding
                add     a,255               ; CF iff any of them is
                sbc     a,a                 ; $FF (playing) / $00 (idle)
                ld      e,a
                ld      d,a                 ; DE = -1 / 0, evsgn_settype's convention
                jp      evsgn_settype
pl_fn_mask:
                db      7                   ; n=0 -> ANY voice
                db      1,2,4               ; n=1..3 -> voice A/B/C
