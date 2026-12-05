; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; missing.asm -- the statements LOCATE, SWAP, TRON, TROFF and MOTOR (ex_locate,
; ex_swap, ex_tron, ex_troff, ex_motor), and some unrelated routines that share
; this region of main page 1: the two string-assignment type-check exits
; (els_typecheck, elas_typecheck), err_msgtab (the table from ERR code to message
; text), lh_runr / lh_adopt (the VARTAB hand-over around BLOAD ,R), and sub_first
; (the early sub-ROM scan and the setting of a few work-area cells before the
; cartridge INITs run).
; ===========================================================================
; Clean-room: own design. Every one of the five words' behaviours -- including
; the MOTOR STOP oddity and the LOCATE row/column edges -- is a BLACK-BOX
; VG-8020 measurement recorded in the two documents cited below, taken by typing
; at the machine and reading the screen. Nothing here is derived from a
; disassembly or byte-copy of any reference ROM. Basis: basic/PROVENANCE.md.
;
; The five MSX1 reserved words that this BASIC did not have at all: the
; tokeniser did not crunch them and exec_stmt had nowhere to send them, so each
; one was a Syntax error on a line the reference runs. They are collected here
; rather than scattered into screen.asm / vars.asm / program.asm because they
; land as ONE slice against ONE gate, and because a slice you can delete in one
; piece is a slice you can falsify.
;
; Normative surface, all VG-8020-measured, none assumed:
;   docs/spec-basic-missing-class.md          (signed off S-MC-1..6)
;   docs/missing-vg8020-characterization.md   (175 cases + the locrow battery)
;
; ⚠️ HISTORICAL, AND THIS PARAGRAPH WAS LEFT MID-SENTENCE FOR 59 COMMITS. This
; file was once REPACK-ONLY (S-MC-5): all of it sat behind one
; `IF ROM_BASE < $4000`, so the retired lean 16 KB cart assembled NOTHING from it
; and its five words did not exist there at all -- knowingly, because that build
; was byte-full and carried its kwtable inline in page 1, where this build's
; kwtable is a sub.rom tenant with ~8 KB free. The lean cart was retired on
; 2026-07-30 (`19e8bfd`) and the guard went with it. There is ONE build now and
; this file is included unconditionally (basic/main.asm); the only conditional
; left inside it is SWAP_RESIDENT (basic/sysvars.inc), which is 1. Two sentences
; of the original note were truncated by that same edit and are restored here --
; found by D-CITEJUDGE, docs/spec-audit-citations-gate.md §2.4.
; ===========================================================================


; --- ex_motor: MOTOR | MOTOR ON | MOTOR OFF ---------------------------------
; Exactly three forms, and everything else is a Syntax error (measured, spec
; §3.5): MOTOR 1, MOTOR 0, MOTOR "ON", MOTOR A, MOTOR ON,OFF, MOTOR ON, -- and,
; unlike every other ON/OFF statement in this tree, **MOTOR STOP**. That last
; one is why onoff_decode returns "which sub-keyword" instead of "is this
; allowed": the 2-way policy is the caller's single `cp ZTS_STOP`, not a second
; flavour of the shared decoder (see its header in program.asm).
;
; The body is a BIOS call. tape/tape.asm implements STMOTR ($00F3) with the MSX
; convention -- A=0 stop, A=$FF toggle, otherwise start -- and tape/tape.asm is
; a dependency of the merged repack ROM, so the entry is present on the target
; machine. ZTS_OFF/ZTS_ON are literally 0/1 (sysvars.inc), so onoff_decode's
; answer IS the STMOTR argument with no mapping step.
ex_motor:
                rst    $10                ; past the MOTOR token
                call    onoff_decode
                jr      c,mot_onoff
                ; Not ON/OFF/STOP. A bare MOTOR is the TOGGLE form, but only at a
                ; statement boundary -- `MOTOR 1` and `MOTOR A` must NOT silently
                ; toggle and swallow their argument. onoff_decode hands the
                ; original token back in A on the CF=0 path precisely so this
                ; test can be made without re-reading (HL).
                or      a
                jr      z,mot_toggle        ; end of line
                cp      COLON
                jp      nz,trap_syntax      ; MOTOR <anything else> -> ERR 2
mot_toggle:
                ld      a,$FF               ; STMOTR: toggle
                jr      mot_go
mot_onoff:
                cp      ZTS_STOP
                jp      z,trap_syntax       ; MOTOR STOP -> ERR 2 (MEASURED -- do not
                                            ; "harmonise" this with SPRITE/KEY/STRIG,
                                            ; which all accept STOP)
                inc     hl                  ; consume the ON/OFF sub-keyword
mot_go:
                push    hl                  ; guard the cursor across the BIOS call
                call    STMOTR
                jp      pop_exec            ; continue the line (a bare `ret` would
                                            ; swallow the rest of it -- the T1 lesson)

; --- err_missing_operand / err_linebuf_overflow: both MIGRATED --------------
; D-MSGMIGRATE. `Missing operand` (ERR 24) is em_missing_operand in
; sub/errmsg.asm; `Line buffer overflow` (ERR 25), which this file's old note
; explained could not fit here, is em_linebuf_overflow. Both are keyed on ERRFLG.
;
; ⚠️ THE CONSTRAINT THAT PUT ERR 24's STRING IN THIS FILE IS STILL LIVE, even
; though the string is gone: bytes inserted next to err_msgtab in basic/interp.asm
; push page 1's dense forward `jr`s out of range and pasmo rejects the build
; outright. That is why the marker err_subhosted is ONE byte and why get_int16_
; checked sits at the end of its own file. Do not read this deletion as the
; constraint being relieved -- it is not, and a 289 B carve does not change it.
;
; ⚠️ AND ERR 25's WORDING IS STILL THE REFERENCE'S, not house-style lowercase.
; `Line buffer overflow` was read VERBATIM off the reference's screen by D-LINEMAX's
; `tokx` battery, and the gate compares the two machines' screens row for row, so
; the measured string IS the spec. It now lives in sub/errmsg.asm, where every
; string is a measured reading for the same reason.
;
; The three sites that RAISE ERR 24 are unchanged (graphics.asm g8_missing,
; time.asm tm_err24, and ex_locate below); all three go through raise_error, so
; ERRFLG is set for them and the migration is one err_msgtab operand.

; --- ex_locate: LOCATE [col][,[row][,cursor]] -------------------------------
; Modelled on ex_color (basic/screen.asm then; zerobas-sub2's scr_color,
; sub2/scrstmt.asm, since D-P0CB slice D), the tree's other three-optional-
; comma-separated-argument statement, with four differences that are all
; measured (spec §3.2, characterization §3.2/§3.3):
;
;   * an OMITTED argument KEEPS the current value, so there is nothing to write
;     for one -- ex_color's bare form re-applies, LOCATE's simply does not move
;     that axis. `LOCATE 0` is a VALUE, not an omission.
;   * a bare `LOCATE` is **`Missing operand` (ERR 24)**, not a no-op and not a
;     Syntax error. So are `LOCATE ,`, `LOCATE ,,` and the trailing-comma form
;     `LOCATE 5,3,`. That is a distinct error and has to be raised as one.
;   * each argument goes through eval + get_byte_arg, which is ALREADY the
;     measured two-stage domain rule -- `Overflow` beyond int16, `Illegal
;     function call` outside 0..255 within it -- on all three arguments.
;   * ⚠️ PARSE ALL THREE, THEN APPLY -- which is the OPPOSITE of what the spec
;     directed, and the spec was wrong. §4 said "apply as you parse, do not
;     batch", inferring it from the one measured row `LOCATE 1,1,1,1`: that
;     moves the cursor to (1,1) and prints `Syntax error` THERE, so a rejected
;     argument plainly does not undo the accepted ones.
;
;     But that row only constrains a FOURTH argument, found after three valid
;     ones. It says nothing about a DOMAIN error inside the first three, and the
;     apply-as-you-parse build got that half wrong. Measured on the reference,
;     screen-dumped, after the gate flagged it:
;
;       CLS:LOCATE -1,0   message at row 0  (cursor never moved)
;       CLS:LOCATE 5,-1   message at row 0  <-- col 5 was NOT applied
;       CLS:LOCATE 0,-1   message at row 0  <-- col 0 was NOT applied
;
;     Apply-as-you-parse put the cursor at column 5 first, so the abort printed
;     from there and the gate read `ZB`-overwritten fragments. Both measurements
;     fit one model and only one: parse and domain-check up to three arguments,
;     APPLY them, and only then reject a fourth. Batching is the faithful one,
;     and it is also what makes an omitted axis free (see the seeding below).
;
; 🔴 O-3 IS WITHDRAWN (D-LOCCSR, 2026-09-16). It read: "the third argument is
; accepted, domain-checked (0..255 -- it is NOT restricted to 0/1, measured) and
; then IGNORED. Nothing in this tree reads CSRSW or any equivalent, so there is no
; mechanism for it to drive and storing it would be a write nobody reads."
; THE LAST SENTENCE IS A CLAIM ABOUT THIS TREE, NOT ABOUT THE MACHINE, and the
; question a form has to answer is whether the REFERENCE leaves something a row
; can read. It does. Measured on both references against a POKEd sentinel of 99
; (scratchpad/csrsw_probe.py):
;     LOCATE ,,0 -> CSRSW 0     LOCATE ,,1 -> 1     LOCATE ,,2 -> 1
; and zerobas left the sentinel standing on all three. "Nobody reads it" described
; a gap on OUR side; it was never a reason not to write what the reference writes.
; 🎯 THE VALUE IS NORMALISED, and that is why `,,2` was asked BEFORE the code was
; written: SCREEN's neighbouring switch stores its byte RAW (D-SCRCLICK, `,,2` ->
; 2). Two adjacent work-area switches, two different rules -- an implementation
; that generalised from either would have been wrong for the other.
; ⚠️ The 0..255 domain check is unchanged: the argument is still ACCEPTED over the
; whole byte range, it is only the STORED value that folds to 0/1.
ex_locate:
                inc     hl                  ; past the LOCATE token
                ; SEED FROM THE CURRENT POSITION. An omitted axis KEEPS its value
                ; (measured), and seeding makes that fall out with no present-flag
                ; per argument: an omitted axis is simply re-applied unchanged.
                ld      a,(CSRX)
                dec     a                   ; CSRX/CSRY are 1-BASED
                ld      (LOC_COL),a
                ld      a,(CSRY)
                dec     a
                ld      (LOC_ROW),a
                call    loc_next
                jr      c,loc_row           ; `LOCATE ,row` -- column omitted
                ld      (LOC_COL),a
                call    skip_comma          ; another argument? (Z: yes)
                jr      nz,loc_apply
                inc     hl                  ; consume its comma
loc_row:
                call    loc_next
                jr      c,loc_cur           ; `LOCATE col,,cursor` -- row omitted
                ld      (LOC_ROW),a
                call    skip_comma
                jr      nz,loc_apply
                inc     hl
loc_cur:
                call    loc_next            ; the cursor argument
                jr      c,loc_apply         ; OMITTED (`LOCATE 1,1,`) -> leave the
                                            ; switch alone; only a supplied value
                                            ; writes it
                cp      1                   ; 0 = off; anything else = on, FOLDED
                sbc     a,a                 ; to 1, measured (`,,2` -> 1):
                inc     a                   ; 0 -> $FF -> 0, n -> 0 -> 1
                ld      (CSRSW),a
; loc_apply: write the parsed position, each axis clamped to the screen, THEN
; look for a fourth argument (D-REREAD batch 10). Clamping is SEPARATE from the
; domain check: 0..255 is accepted (loc_next), and only then squeezed onto the
; console. The apply touches only RAM (and A/B) and the test only HL, so applying
; first is the same as testing first -- and a 1- or 2-argument form re-runs
; skip_comma on a byte it already found not to be a comma.
loc_apply:
                ; column -> clamp to the CURRENT WIDTH, not a fixed 40. Measured:
                ; WIDTH 40 -> 40/41/255 all land at col 39; WIDTH 32 -> 32/39 both
                ; land at col 31. LINLEN is the live width.
                ld      a,(LINLEN)
                dec     a                   ; A = the last usable column
                ld      b,a
                ld      a,(LOC_COL)
                cp      b
                jr      c,loc_col_set       ; wanted < last -> keep it
                ld      a,b                 ; else clamp (wanted == last is a
                                            ; no-op through this same arm)
loc_col_set:
                ld      (TTYPOS),a          ; D-ADDR29: the reference's LOCATE moves
                                            ; its 0-based print column too (5,5 -> 5)
                inc     a                   ; CSRX is 1-BASED
                ld      (CSRX),a
                ; row -> clamp to the console's bottom row, which is
                ; `CRTCNT - 1` and MOVES WITH `KEY` (D-SCROLLBOUND): KEY ON
                ; (sub2/scrstmt.asm's sck_on since D-P0CB slice D) reserves a row by decrementing `CRTCNT`, so the clamp, the
                ; scroll and the screen editor all read ONE bound instead of
                ; three copies of the rule.
                ; 🔴 THE OLD COMMENT HERE SAID "NOT CRTCNT, which measures 24 on
                ; both machines" -- true of the CELL and wrong about the
                ; MECHANISM: POKEing it moves the scroll bound on BOTH machines
                ; (sysvars.inc's table). The reference keeps 24 and subtracts
                ; inside its BIOS; we have no BIOS to change, so we move the cell.
                call    crt_rows            ; CRTCNT + CNSDFG, as the VG-8020 clamps
                dec     a                   ; A = the last usable row
                ld      b,a
                ld      a,(LOC_ROW)
                cp      b
                jr      c,loc_row_set       ; wanted < bound -> keep it
                ld      a,b                 ; else clamp (wanted == bound is a
                                            ; no-op through this same arm)
loc_row_set:
                inc     a                   ; CSRY is 1-BASED
                ld      (CSRY),a
                call    skip_comma
                jp      nz,exec_stmt
                ; A FOURTH argument. The first three are applied FIRST, then
                ; rejected -- measured: `LOCATE 1,1,1,1` moves the cursor to (1,1)
                ; and prints `Syntax error` THERE.
                inc     hl                  ; past its comma (where the old loc_more left it)
                jp      stmt_error

; loc_next: parse ONE argument position.
;   out: CF=1 -> A = the argument's byte value
;        CF=0 -> the argument was OMITTED and its comma has been consumed
;   Aborts directly on `Missing operand`, `Type mismatch` and either domain
;   error. HL advances.
;
; 🔴 IT USED TO PARK ITS OWN RETURN ADDRESS IN `LOC_RET`, AND THE ANALYSIS
; THAT PUT IT THERE IS STILL TRUE -- ONLY ITS CONCLUSION HAS FLIPPED (D-LOCPARK,
; 2026-08-21, docs/spec-basic-locarg.md §3.1). What the gate printed before the
; park existed was real:
;
;   LOCATE          zb: missing operand / missing operand
;   LOCATE "5",3    zb: type mismatch / missing operand
;   LOCATE 0,-1     zb: Illegal function call, then overwritten by the prompt
;
; ...and the diagnosis was right too: the abort chain PRINTED AND RETURNED, so an
; abort one frame deeper consumed the helper's frame and landed back INSIDE
; LOCATE, which carried on parsing and errored a second time. The park bought
; handler depth and the symptom went away.
;
; 🎯 WHAT CHANGED IS THE PREMISE, NOT THE ARGUMENT. `4d35b6d` (D-CUR-D,
; docs/spec-basic-abort-depth.md §4) made the abort DEPTH-INDEPENDENT: both arms
; of raise_error_hl reset SP -- the trap arm does `ld sp,(SAVSTK)` before
; `jp rp_lp`, and ra_abort's `jp fre_abort_low` lands on a routine whose own
; first act is `ld sp,(SAVSTK)`. type_mismatch_error is `jp raise_error` and so
; inherits both. So the park is buying a property that is now free, and it costs
; 11 bytes of page 1 to buy it. It is deleted; `loc_next` is an ordinary
; `call`/`ret`.
;
; ⚠️ ONLY TWO THINGS MOVE, AND NEITHER IS `loc_more`. The park never governed
; `loc_more`, the apply-then-reject ordering or `loc_apply_pos`: all three run in
; ex_locate AFTER loc_next has returned, at the handler's own depth either way --
; the old header over-claimed there, and reading the call sites is what says so.
; What moves is `loc_missing` and `eval_byte_checked`, each now two bytes deeper,
; and depth-independence is exactly what that costs nothing.
;
; ⚠️ THE APPARATUS STAYS MEASURED, because a refuted claim is not an unmeasured
; one: `make locarg-acceptance`'s eleven `u.*` rows run every abort class
; UNTRAPPED and read the whole screen tail, so the two-messages-for-one-statement
; failure above is a RED row and not a silent one.
loc_next:
                call    req_operand         ; A = (HL); ERR 24 if the argument
                                            ; position is empty (`LOCATE :`,
                                            ; `LOCATE 5,3,:`) -- interp.asm
                cp      ','
                jr      z,loc_omit
                ; --- ONE CHECKED COERCION, and it used to be 29 bytes of inline --
                ; (D-LOCARG, docs/spec-basic-locarg.md §4.) An argument position is
                ; a BYTE ARGUMENT: `eval`, then the DEFERRED-error test, then the
                ; int16 stage (ERR 6 past int16), then the byte stage (ERR 5
                ; outside 0..255) -- which is exactly `eval_byte_checked`
                ; (basic/interp.asm), the leaf D-EVALCHK built for WIDTH and FIELD.
                ; A = E = the accepted byte on return; HL has advanced; both domain
                ; rejects and the TYPE reject abort from inside it.
                ;
                ; 🔴 THE REASON THIS WAS 29 BYTES OF INLINE WAS A COMMENT THAT HAD
                ; BEEN FALSE FOR TWO MONTHS. It said get_byte_arg CANNOT be called
                ; here, because its reject `jp raise_error`s into an abort chain
                ; that PRINTS AND RETURNS -- consuming the caller's own frame and
                ; landing back inside the caller with A = the error code, which is
                ; how `WIDTH 300` once printed nothing and corrupted the display.
                ; `4d35b6d` (D-CUR-D, spec-basic-abort-depth.md §4) retired that:
                ; fre_abort_low does `ld sp,(SAVSTK)` before it prints, and
                ; raise_error_hl's trap arm always did. The abort is
                ; DEPTH-INDEPENDENT, so a helper `call`ed from here is safe.
                ; ⚠️ THE APPARATUS THE COMMENT DESCRIBED IS STILL TESTED, because a
                ; refuted claim is not the same as an unmeasured one: `make
                ; locarg-acceptance`'s ENTIRE `u.*` battery runs every abort class
                ; UNTRAPPED and reads the whole screen tail, so the exact failure it
                ; warned about -- `LOCATE "5",3` printing `Type mismatch` and THEN
                ; `Missing operand`, the handler carrying on parsing after the abort
                ; -- is a red row and not a silent one. It is green on all three
                ; sides through this call.
                ; ✅ LOC_RET IS GONE (D-LOCPARK). This call now runs two bytes
                ; deeper than it used to, and the abort it may raise resets SP
                ; from SAVSTK either way -- see the header.
                jp      eval_byte_checked   ; A = E = 0..255 and CF = 0 (gba_byte's
                                            ; `or a`), or aborts:
                                            ;   ERR 13 string, ERR 6 past int16,
                                            ;   ERR 5 outside 0..255, and a DEFERRED
                                            ;   expression error IN PREFERENCE to the
                                            ;   coercion's own overflow (the rule)
loc_omit:
                inc     hl                  ; consume the comma
                scf                         ; CF = 1: omitted (D-REREAD batch 10)
                ret
; D-DUPSPAN2: an ALIAS, not a second copy -- byte-identical to g8_missing,
; and POSITION-INDEPENDENT by tools/dupspan_indep.py (terminates, no
; escaping relative jump, not entered by fallthrough, same ROM region).
; The NAME and every call site survive; un-alias here for a distinct face.
; 🔴 AND THE GATE IS NOT DECORATION: `g8_missing` is assembled ONLY under
; `IF G8_RESIDENT` (basic/graphics.asm), while THIS site is always assembled.
; A bare `equ` therefore made G8_RESIDENT UNFLIPPABLE -- `G8_RESIDENT equ 0`
; stopped the build with "Symbol 'g8_missing' is undefined", three files away
; from the alias that caused it. Nothing catches that: no gate in this tree runs
; with a switch flipped, tools/dupspan_indep.py decides POSITION-independence
; and REGION and has no notion of conditional assembly, and the eleven emulator
; batteries all measure the enabled build. It was found by a scaffold
; (scratchpad/deffn_scaffold.py) needing the switch it had silently broken, and
; scratchpad/alias_gate_sweep.py says it is the ONLY one of the 107 label
; aliases in basic/ that crosses a build gate. The ELSE arm costs the SHIPPING
; build zero bytes -- it is not assembled there.
    IF G8_RESIDENT
loc_missing     equ     g8_missing
    ELSE
loc_missing:
                ld      a,24                ; Missing operand (measured, spec §3)
                jp      raise_error
    ENDIF


    IF SWAP_RESIDENT
; --- ex_swap: SWAP a,b -----------------------------------------------------
; The only statement in the language that writes TWO lvalues, and the measured
; surface is almost entirely about the ASYMMETRY between them (spec §3.3):
;
;   B=1:SWAP A,B   creates A            -- the FIRST operand may be created
;   A=1:SWAP A,B   Illegal function call -- the SECOND must already exist
;   SWAP A,Q(0)    accepted on an UNDIMENSIONED Q -- so the rule is specifically
;                  about SCALAR creation order, not about creation as such
;
; That falls out of choosing the right routine per side -- var_alloc_or_find for
; the first, var_find_typed (which never allocates) for the second -- rather
; than being coded as a rule. It is bug-for-bug behaviour to reproduce, not to
; fix: the reference's own cause is almost certainly that allocating the second
; can shift the variable table and invalidate the pointer already taken for the
; first. We reproduce the BEHAVIOUR, not the mechanism.
;
; TYPE RULE: EXACT EQUALITY, not numeric-vs-string. `%` != `!` != `#` all raise
; Type mismatch, as does `A%` against a bare (`!`) name. DEFINT participates by
; changing what a bare name MEANS, and then the same rule applies.
;
; ⚠️ STRINGS MOVE DESCRIPTORS, NOT BODIES -- measured: LEN follows the value
; across the swap and survives a later allocation, and an aliased body (B$=A$)
; is undisturbed. So the exchange is a fixed-width byte swap of the value field
; and THE STRING HEAP IS NEVER TOUCHED. The width is the type for 2/4/8 and 3
; for a string descriptor, which is the whole of the type-to-width mapping.
; ⚠️ BOTH OPERANDS MUST START WITH A LETTER, and the check lives HERE rather than
; in sw_operand, for two independent reasons (both measured 2026-07-28, when the
; first full `swaperr` run came back 211/214):
;
;   ref                     zb before this check
;   SWAP A,1    Syntax error   Illegal function call, PLUS trailing output
;   SWAP 1,A    Syntax error   type mismatch
;   SWAP A,LEN("x")  Syntax error   Illegal function call, PLUS trailing output
;
; (1) sw_operand fed a literal or a function token straight into var_name_key,
;     which happily manufactured a key from it -- so the operand "existed" or did
;     not by accident, and the error came out of whichever later test tripped
;     first instead of out of "that is not a variable".
; (2) THE DEPTH WAS THE OTHER HALF, AND IT NO LONGER IS -- THE ROWS STAND, THE
;     MECHANISM BEHIND THEM DOES NOT (re-read 2026-08-21, D-LOCPARK). When these
;     three rows were taken, sw_operand was `call`ed and the abort chain printed
;     and RETURNED without resetting SP, so an abort raised inside it consumed
;     sw_operand's own frame and landed back HERE, in ex_swap, which swapped on
;     and printed more -- the trailing output in rows 1 and 3. `4d35b6d` (D-CUR-D,
;     docs/spec-basic-abort-depth.md §4) made the abort depth-independent, which
;     is what let D-LOCPARK delete loc_next's LOC_RET park entirely. The guard
;     below is still right, and now for the FIRST reason only: `SWAP A,1` must be
;     `Syntax error` because 1 is not a variable, not because of where the stack
;     was. `jp stmt_error` unwinds correctly from here in either world.
; skip_spaces leaves A = the current character, so the guard is two instructions.
ex_swap:
                inc     hl                  ; past the SWAP token
                call    req_letter          ; D-NGRAM: operand 1 is not a name -> Syntax error
                xor     a
                ld      (SW_MODE),a         ; operand 1: MAY be created
                call    sw_operand
                ld      de,(SW_ADDR)        ; park operand 1 -- operand 2's parse runs a
                ld      (SW_ADDR1),de       ; nested eval() and keeps nothing in registers
                ld      a,(SW_TYPE)
                ld      (SW_TYPE1),a
                call    req_comma           ; D-NGRAM17
                call    req_letter          ; D-NGRAM: operand 2 is not a name -> Syntax error
                                            ; (see the header: this must be tested at
                                            ; THIS depth, not inside sw_operand)
                ld      a,1
                ld      (SW_MODE),a         ; operand 2: must already EXIST
                call    sw_operand
                ; NO third-operand check here, DELIBERATELY -- and deleting it was
                ; a 23 B MAIN page-1 carve (wall 68 -> 91 B, D-SWAP3). SWAP now
                ; consumes exactly `A,B`, falls into sw_types,
                ; EXCHANGES them and `jp exec_stmt`s; any trailing token (`,C`, a
                ; bare `,`, ...) is then rejected by exec_stmt's own statement-
                ; boundary guard (interp.asm es_noentry) as Syntax error -- ERR 2,
                ; trappable, first-error-wins. That is the reference's architecture,
                ; and it is what makes `SWAP A,B,C` on DEFINED operands EXCHANGE
                ; A<->B and THEN raise: measured on the VG-8020 AND the CF-3300
                ; (D-SWAP3, docs/spec-basic-swap3.md -- s.ok3 `2 2` / s.ok3b `2 1`,
                ; the swap done before the ERR 2). The old bespoke check raised ERR 5
                ; BEFORE the exchange: wrong code AND wrong side effect.
                ; sw_absent (below) still owns the SECOND-operand rule -- `SWAP A,B`
                ; on an undefined B is Illegal function call (ERR 5) -- which is why
                ; §4.5 recorded ERR 5 for `SWAP A,B,C`: it ran with B undefined and
                ; sw_absent fired before the parse ever reached the third operand.
sw_types:
                ld      a,(SW_TYPE)
                ld      b,a
                ld      a,(SW_TYPE1)
                cp      b
                jp      nz,type_mismatch_error  ; EXACT type equality
                ; width: for 2/4/8 the width IS the type; only a string differs
                cp      1
                jr      nz,sw_width
                ld      a,3                 ; string: [len][ptr] descriptor
sw_width:
                ld      b,a
                push    hl                  ; guard the cursor across the exchange
                ld      hl,(SW_ADDR1)
                ld      de,(SW_ADDR)
sw_xloop:
                ld      a,(de)
                ld      c,(hl)
                ld      (hl),a
                ld      a,c
                ld      (de),a
                inc     hl
                inc     de
                djnz    sw_xloop
                jp      pop_exec            ; D-POPEXEC: pop hl + exec_stmt

; sw_operand: resolve ONE operand at HL -> SW_ADDR (its VALUE address) and
; SW_TYPE. SW_MODE picks the scalar routine: 0 = var_alloc_or_find (may create),
; 1 = var_find_typed (never allocates -> Illegal function call when absent).
; An ARRAY element goes through ary_op0_resolve either way -- it auto-dims, which
; is exactly the measured `SWAP A,Q(0)` acceptance on an undimensioned Q, and it
; already maps subscript-out-of-range / illegal-function-call / syntax onto FPERR
; (measured: `SWAP A,Q(9)` on `DIM Q(2)` is Subscript out of range).
sw_operand:
                call    var_name_key        ; BC = key, HL past the name; (VARTYPE) =
                                            ; 2/4/8, or DEFTBL_STR for a `$` name OR a
                                            ; DEFSTR'd bare one -- var_str_type's exact set
                                            ; (req_letter already ran; D-REREAD batch 10)
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      nz,sw_typed
                ld      a,1                 ; string: type 1 (the engines' code)
sw_typed:
                ld      (SW_TYPE),a
                ld      e,a                 ; E = type across the '(' peek
                ld      a,(hl)
                cp      '('
                jr      z,sw_array
                ; --- scalar: the entry's value field is entry+3 --------------
                push    hl
                pop     ix                  ; IX = the cursor; BOTH routines below
                                            ; GUARD IX across ary_engine_call
                ld      a,(SW_MODE)
                or      a
                ld      a,e                 ; A = type (both routines want it there)
                jr      nz,sw_must_exist
                call    vaof_oom            ; OOM raised inside -- FPERR set by the engine
                jr      sw_value
sw_must_exist:
                call    var_find_typed
                jr      nc,sw_absent
sw_value:
                inc     hl
                inc     hl
                inc     hl                  ; HL = the value field (entry+3)
                ld      (SW_ADDR),hl
                push    ix
                pop     hl                  ; HL = the cursor again
                ret
sw_array:
                ld      a,e                 ; ary_op0_resolve wants the type in A,
                call    ary_op0_resolve     ; BC = key, HL = cursor at '('
                jp      nz,fp_runtime_error ; NZ: FPERR already mapped+set
                ld      (SW_ADDR),de        ; Z: DE = element addr, HL past ')'
                ret
sw_absent:
                ; the SECOND operand names a scalar that does not exist. Measured:
                ; `A=1:SWAP A,B` is Illegal function call (ERR 5), NOT an auto-created
                ; B. It fires while RESOLVING operand 2, before the exchange, so
                ; `SWAP A,B,C` on an UNDEFINED B reads ERR 5 -- never reaching the
                ; exec_stmt boundary that gives a DEFINED B's `,C` the ERR 2
                ; (D-SWAP3, docs/spec-basic-swap3.md). The old `sw_illegal equ
                ; gb_illegal` alias and this file's bespoke third-operand raiser are
                ; both gone; gb_illegal is now reached only from here.
                ; 🔴 D-SWAPTYPE (2026-09-16): THE TYPE CHECK COMES FIRST.
                ; `SWAP A,B$` with BOTH variables undefined answered `Illegal
                ; function call` where both references say `Type mismatch`
                ; (D-KWT3 batch 3, scratchpad/kwt3_swapchk.py). The fault was
                ; never in the comparison -- with the variables DEFINED the types
                ; are compared correctly -- it was the ORDER: the missing-operand
                ; raise fired before anything asked whether the two types agree.
                ; 🎯 BOTH TYPES ARE ALREADY KNOWN HERE, which is what makes this
                ; ten bytes and not a redesign: sw_operand resolves a type from
                ; the NAME (the `$` suffix, else VARTYPE) BEFORE it looks the
                ; variable up, so SW_TYPE holds this operand's and SW_TYPE1 holds
                ; the first one's whether or not either exists.
                ; ⚠️ ONLY OPERAND 2 REACHES HERE -- operand 1 goes through
                ; var_alloc_or_find and is CREATED -- so SW_TYPE1 is always set by
                ; the time this runs, in either argument order.
                ; ⚠️ AND A MATCHING PAIR STILL RAISES ERR 5: `A=1:SWAP A,B` on an
                ; undefined B is Illegal function call on the reference too, so
                ; this inserts a check rather than replacing the raise.
                ld      hl,SW_TYPE1
                ld      a,(SW_TYPE)
                cp      (hl)
                jp      nz,type_mismatch_error
                push    ix
                pop     hl                  ; restore the cursor for the abort
                jp      gb_illegal          ; ERR 5 (Illegal function call)
    ENDIF

; --- els_typecheck: D-MISS-1, the string-lvalue RHS type check --------------
; `A$=A` said `syntax error` where the reference says `Type mismatch`. The cause
; was localised and unglamorous: ex_let_str's only question was "is the RHS a
; string operand?", and everything else fell out of the parser. The numeric
; mirror (`A=A$`) was already right, because ex_let evaluates and then checks.
;
; ⚠️ THE FIX IS NOT "str_eval FAILED -> Type mismatch", AND THE MEASUREMENT SAYS
; SO. Four rows, taken before writing this (VG-8020 / zerobas-before):
;
;   A$=)     Syntax error      / syntax error
;   A$=      Missing operand   / syntax error
;   A$=+     Missing operand   / syntax error
;   A$=1/0   Division by zero  / syntax error      <-- the decisive one
;
; `A$=1/0` reports DIVISION BY ZERO, not Type mismatch. So the reference
; EVALUATES the right-hand side first and type-checks only a value it actually
; got -- the RHS's own error wins. Blanket Type-mismatch-on-failure would have
; matched the six d1 rows and been wrong on all four of these.
;
; So: evaluate as a numeric expression, let check_expr_errors abort on the RHS's
; own deferred error (FPERR div0/overflow/illegal/syntax, TMISMATCH), and only
; then call it a type mismatch.
;
; The last discriminator is "did the RHS parse as anything WELL-FORMED": `A$=`
; and `A$=+` have no operand at all, and must keep today's syntax error rather
; than acquire an invented Type mismatch. (The reference's `Missing operand` for
; those is a THIRD wording zerobas does not produce here -- not this slice's
; business, and unchanged by it.)
;
; ⚠️ "DID eval CONSUME ANY BYTES" IS THE WRONG TEST, and it was the first one
; written. `A$=+` reports Type mismatch under it: ev_f rejects the leading `+`
; without moving (a bare ERRMARK landmark, no FPERR), and then the BINARY-
; operator loop happily eats the `+` and asks for another factor -- so the
; cursor HAS advanced while nothing was parsed. Measured, not reasoned about
; after the fact: the row went from `syntax error` to `type mismatch`.
;
; What ev_f_err actually leaves is the $DD landmark in ERRMARK. That byte is
; normally set-only -- never cleared per statement -- so it cannot just be
; read. It CAN be cleared right here first: every path out of this routine
; raises an error, so no reader can observe the cleared value before the error
; that follows stamps its own landmark.
;
; ⚠️ Stack order is why check_expr_errors_popbc is NOT used: it pops the caller's
; saved word from UNDER its own return address. The saved word is dropped up
; front instead -- every path out of here errors, so it is dead either way --
; leaving the plain check_expr_errors with an ordinary frame.
;
; TWO ENTRIES, because the two string-lvalue forms carry DIFFERENT stack frames:
; the scalar path holds its saved dest key, the array-element path holds
; ary_snapshot_offset's [OFFSET] (which is why it uses its own elas_err /
; elas_abort_fp rather than the shared cepb_* routines -- vars.asm `elas_err`). Each
; entry discards its own one word and falls into the common tail.
elas_typecheck:                             ; Q$(0) = <non-string>
                pop     de                  ; discard [OFFSET], exactly as elas_err does
                jr      els_tc_common
els_typecheck:                              ; A$ = <non-string>
                pop     bc                  ; drop the dest key: every exit here errors
els_tc_common:
                xor     a
                ld      (ERRMARK),a         ; clear the landmark so it can be READ below
                call    eval                ; parse it as a NUMERIC expression
                call    check_expr_errors   ; the RHS's OWN error wins, and aborts
                ld      a,(ERRMARK)         ; ev_f_err's $DD -> no operand was parsed
                or      a
                jp      nz,stmt_error       ; -> syntax error, exactly as before
                jp      type_mismatch_error ; a real numeric RHS -> ERR 13

; --- ex_tron / ex_troff: TRON | TROFF ---------------------------------------
; A one-byte flag and one hook. Neither statement takes an argument -- `TRON 1`
; and `TROFF 1` are Syntax errors (measured), which falls out for free: the
; cursor is left ON the argument and exec_stmt's no-entry path rejects it.
ex_tron:
                ld      a,175               ; TRCFLG's TRON value, measured on the VG-8020
                jr      tr_set
ex_troff:
                xor     a
tr_set:
                ld      (TRACEFLAG),a
                jp      ex_sep              ; past the TRON/TROFF token, then exec_stmt
                                            ; (B4: ex_sep is `inc hl / jp exec_stmt`)

; --- trace_line: emit `[<lineno>]` for the line about to run ----------------
; Called from run_program's FRESH-LINE-ENTRY point only (program.asm rp_lp); see
; the comment there for why a mid-line resume and a direct line never reach it.
;
; Format is measured (spec §3.4): '[' + the line number in DECIMAL, no padding,
; + ']', and **no newline of its own** -- so it appears inline at the cursor,
; which is what makes `PRINT "A";` followed by a traced line read as `A[30]`
; rather than putting the decoration on a line of its own.
;
; CURLINE is the line's LINK-field address, so the number is the 2-byte field at
; CURLINE+2 -- the same read print_in_lineno does for "break in <N>".
; ln_div_entry (list.asm) prints HL as a bare unsigned decimal; it clobbers
; A/BC/DE/HL and uses NUMBUF, which is safe here because NUMBUF is PRINT's
; format scratch and this runs BETWEEN statements, before any PRINT is live.
; pchar preserves every register, so only HL needs guarding.
; 📌 (trace_line's BODY is a PIN REFILL at the end of basic/strvar.asm since
; D-FLDDESC, 2026-10-17, in front of $6CF3; the header above is its contract.)


; --- rerr_sparse2 and its three messages: DELETED (D-MSGMIGRATE) ------------
; This tail used to hold the second sparse arm (ERR 55/58/61 -> `Input past end`
; / `Sequential I/O only` / `Bad file mode`) plus the three strings, 72 B in all,
; sited here because page 1 was the roomy wall when D-NOTOPEN2 landed and the
; low region had 23 B.
;
; All three messages are now sub-ROM-hosted (em_input_pastend, em_seq_only,
; em_bad_filemode, keyed on ERRFLG), which left every arm of this routine
; identical to `rerr_unprintable`, so the routine went with them. raise_error's
; out-of-dense test jumps straight to rerr_unprintable now (basic/interp.asm);
; basic/main.asm's deleted rerr_sparse header carries the rest of the reasoning.
;
; ⚠️ THE MEASUREMENTS THIS BLOCK RECORDED ARE NOT DELETED WITH IT -- they are what
; the tenant's rows now have to honour, and docs/spec-basic-gpfi-notopen-err59.md
; §2a remains their home. All three were measured on the CF-3300:
;   55  INPUT$ on any open channel that is not FOR INPUT, except RANDOM
;   58  GET/PUT on a DEVICE channel (LPT:/CRT:)
;   61  GET/PUT/FIELD on a disk channel open but not RANDOM, and INPUT$ on RANDOM
; and FIELD on a device channel is ERR 5, not 58 -- a dense code that never came
; through here at all.

; err_msgtab -- BACK IN MAIN PAGE 1 (2026-10-15). D-ISLDATA had moved it into
; C-BIOS's gap-1 padding (island 4, $0CC9..$0D00) to make room; D-TAPLEAD's
; residual needed that padding for the tape bodies (TAPION's cycle verify), and
; page 1 had the room S10.D freed. Placed LAST in page 1 because D-BASICINT's
; pins ($6CF3 / $73AC) sit earlier and code added ahead of a pin drives its `ds`
; negative. Reached only by raise_error's absolute `ld hl,err_msgtab`
; (basic/interp.asm); `cp ERR_MSGTAB_N` there is its bound.
; err_msgtab: MSX ERR code (1..N) -> message string (docs/spec-basic- --
; error-handling-s2a-packet.md §2/(a)). Every code's message is stored ONCE
; (this table replaces the old FPERR-indexed fre_msgtab AND every direct
; site's own `ld hl,msg`); holes (12/14/15/18/19/20/21/22 -- not yet raised by
; any S2a site) point at the code-23 "unprintable error" string, same as an
; out-of-table `ERROR n` argument (raise_error, above). The capitalised
; arrays-arc strings (err_subscript/err_redim/err_mem_arr/err_illegal_fn_arr)
; stay separate from the lowercase shared strings, unmerged (spec-basic-
; arrays §9.5) -- their codes (9/10/7/5) just index this table at their own
; entries, same string, no new copy.
err_msgtab:
                dw      err_subhosted       ; 1: next without for
                dw      err_syntax          ; 2: syntax error
                dw      err_subhosted       ; 3: return without gosub
                dw      err_subhosted       ; 4: out of data
                dw      err_illegal_fn_arr  ; 5: illegal function call (arrays' own
                                            ; capitalised string; §9.5 keep)
                dw      err_subhosted       ; 6: Overflow. D-MSGMIGRATE: sub-hosted
                                            ; (em_overflow) -- and it only became
                                            ; migratable when dl_overflow's float arm
                                            ; was FIXED to store ERRFLG at all. Until
                                            ; then this code had one ERRFLG-keyed reader
                                            ; and one that was not keyed on anything.
                dw      err_mem             ; 7: out of memory (program.asm err_mem;
                                            ; err_stack aliases it -- program.asm)
                dw      err_subhosted       ; 8: undefined line number (zerobas's own
                                            ; "undefined line" wording, spec-basic-error-
                                            ; handling.md §4)
                dw      err_subhosted       ; 9: Subscript out of range (C5-LOW:
                                            ; sub-hosted, em_subscript)
                dw      err_subhosted       ; 10: Redimensioned array (C5-LOW:
                                            ; sub-hosted, em_redim)
                dw      err_subhosted       ; 11: division by zero
                dw      err_subhosted       ; 12: Illegal direct. D-MSGSUB: the text
                                            ; lives in the sub-ROM tenant, keyed on
                                            ; ERRFLG. Still not RAISED by any zerobas
                                            ; site -- `ERROR 12` is the only way here --
                                            ; but it no longer prints the wrong thing.
                dw      err_subhosted       ; 13: type mismatch
                dw      err_subhosted       ; 14: Out of string space (C5-LOW:
                                            ; sub-hosted, em_out_of_str, on both
                                            ; CLEARPOOL settings)
                dw      err_subhosted       ; 15: String too long (D-MSGSUB, sub-hosted;
                                            ; not raised by any zerobas site)
                dw      err_subhosted       ; 16: String formula too complex (C5-LOW:
                                            ; sub-hosted, em_too_complex)
                dw      err_subhosted       ; 17: can't continue
                dw      err_subhosted       ; 18: Undefined user function (D-MSGSUB,
                                            ; sub-hosted; not raised -- DEF FN's own
                                            ; slice would be the raiser)
                dw      err_subhosted       ; 19: Device I/O error (D-MSGSUB, sub-hosted).
                                            ; The load_error family unification that would
                                            ; RAISE it is still its own later item
                                            ; (S1 §9.1) -- this fixes the TEXT only.
                dw      err_verify          ; 20: Verify error. 🎯 D-MSGEXACT: this was a
                                            ; HOLE pointing at "unprintable error" while
                                            ; cload.asm's own err_verify -- already the
                                            ; reference's exact `Verify error`, measured
                                            ; 2026-08-02 on a real CLOAD? mismatch -- sat
                                            ; right there on a separate path. Repointing
                                            ; costs 0 B and is the whole fix: `ERROR 20`
                                            ; now says what the tape path has always said.
                dw      err_no_resume       ; 21: no resume (D-ERR21, docs/spec-basic-
                                            ; err21-no-resume.md -- was a hole until the
                                            ; run loop could raise it: falling off the
                                            ; END of the program while still owing a
                                            ; RESUME. The string and e21_no_resume both
                                            ; live in basic/arrays.asm's low region;
                                            ; this entry also gives `ERROR 21` the right
                                            ; message, which it did not have)
                dw      err_subhosted       ; 22: RESUME without error (raised by
                                            ; raise_error_forced, below)
                dw      err_unprintable     ; 23: unprintable error (self; ERROR n with
                                            ; an out-of-table code, or any hole above)
                ; 24 (missing operand) and 25 (line buffer overflow) LEFT THE TABLE
                ; 2026-10-15 (D-TAPLEAD's residual needed 4 B of this island for the
                ; tape bodies below it): both were `err_subhosted`, which is exactly
                ; what every code past the bound already takes (interp.asm
                ; rerr_unprintable), so their messages and trap behaviour are
                ; unchanged. The bound is DERIVED from the table now -- it once
                ; drifted from it and left ERR 25 dead for a whole arc.
ERR_MSGTAB_N    equ     ($ - err_msgtab) / 2    ; codes 1..N are in the table

; --- D-AVTAK (2026-10-15): $73E5, the reference's PLAY body, CALLED by games ---
; basicint_play is the pinned $73E5's target (basic/field.asm). It CALLs PLAY's
; body (pl_args, basic/play.asm), whose success exit is pl_exit: when the word
; under the line cursor is bp_ret -- this call's return point -- PLAY was entered
; from here and goes BACK to the game; otherwise it chains the next statement as
; it always did. No flag in RAM: an error raised mid-PLAY unwinds the stack and
; leaves nothing behind. Placed here, past every pin, so PLAY's 0-byte change
; ahead of them moves nothing (the first cut grew play.asm 2 B and broke them).
; 📌 Its 4 B body (with bp_ret) is a PIN REFILL in basic/files.asm since D-FCHNUM
; (2026-10-17), ahead of oo_fail_syn: still a fixed size, and still entered only
; by the pinned `jp` and left by `ret`, so where it sits changes nothing it does.
; (pl_exit lives in basic/strvar.asm since D-WSZERO S14d: it refills the bytes
; the INPUT$ rewrite freed ahead of $6CF3.)

; --- D-VARTABADOPT (2026-10-15): a ,R program that loads a BASIC program ------
; Harry Fox's first file is machine code that loads its BASIC program itself and
; sets the PUBLISHED VARTAB ($F6C2) to the program's end, as the reference keeps
; it (VARTAB IS the reference's program end). zerobas keeps the end in PRGEND and
; DERIVES VARTAB = PRGEND + 2 (vars_reset), so the next variable reset put VARTAB
; back at an EMPTY program's end ($8003, measured: VARTAB - TXTTAB = 2), and the
; program's own variables were then stored over its text. (This block said line
; 50's file NAME was among them; it was not -- that name has a '.', which the
; reference cuts and zerobas did not: D-CASDOT, 2026-10-17.) The fix adopts a
; VARTAB the ,R code MOVED: lh_runr syncs VARTAB := PRGEND + 2 before the code
; runs, lh_adopt sets PRGEND := VARTAB - 2 after it -- a no-op unless the code
; changed VARTAB, so a VARTAB stale from any other path cannot leak in. Placed
; past every pin; bload.asm's two sites changed byte for byte (D-BASICINT's pins
; are rigid). The $6CF3 pin reaches lh_adopt too (it jumps to lh_back).
lh_runr:                                    ; HL = the exec address; the caller pushed
                push    hl                  ; the cursor and `call`ed us: lh_back is our
                ld      hl,(PRGEND)         ; return address, as for lh_jphl
                inc     hl
                inc     hl
                ld      (VARTAB),hl         ; in sync before the code runs
                pop     hl
                jp      lh_jphl             ; bload.asm's `jp (hl)`: run it; its `ret` lands
                                            ; on lh_back (kept there, not deleted: a byte
                                            ; removed ahead of the pins would shift them)
; 🔴 D-HFOXOOM (2026-10-17): adopting the program end was not enough. Harry Fox's
; second loader moves VARTAB $8517 -> $8848 and then types `RUN30`; ARYTAB (and
; the array chain's $0000 terminator) stayed at the OLD end, now INSIDE the new
; program's text, and RUN's first ctl_reset (clear_vars) walked the array chain
; from there -- strides read out of program bytes -- to a stray zero at $BACD:
; STREND $BACD, CTLLIM $BACF, `Out of memory in 30` (session harness: the writes
; to VARTAB / ARYTAB / STREND / PRGEND / CTLLIM with their PC, pointer values
; only). On the VG-8020 the variables are unusable after such a move too (its
; ARYTAB is then below VARTAB) until the RUN resets them. So when the code MOVED
; VARTAB, the variable chain starts EMPTY there; a ,R that leaves VARTAB alone
; keeps its variables exactly as before. DE is free here (exec_stmt takes HL).
lh_adopt:                                   ; HL = the statement cursor
                push    hl
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = the VARTAB lh_runr synced
                ld      de,(VARTAB)
                or      a
                sbc     hl,de
                jr      z,lha_kept          ; the code left VARTAB where it was
                ld      (ARYTAB),de         ; it moved: no variables, no arrays,
                call    ary_reset           ;  the $0000 terminator at the new ARYTAB
lha_kept:
                ld      hl,(VARTAB)
                dec     hl
                dec     hl
                ld      (PRGEND),hl         ; the $0000 end marker the VARTAB implies
                pop     hl
                jp      exec_stmt

; --- sub_first (moved here from subrom-boot.asm: page 1's free tail) ----------
; sub_first -- the key scan on (SCNCNT := 1, D-BOOTSCAN, moved here by D-BIOSLADDER B1),
; then D-BIOSLADDER B5 (2026-11-10): record the sub-ROM in 3-2 and install its
; page-0 trampoline BEFORE the boot scan runs the cartridges' INITs (interp.asm calls
; it just before init_ext_roms): a cartridge sits in slot 1 or 2, ahead of 3-2, and its
; INIT -- which a game never returns from -- found SUBSLOT_OK 0, so BEEP and the key
; line of ERAFNK / DSPFNK did nothing (probes/bios/biosl/b5sound.asm). All our machines
; have the sub-ROM in the EXPANDED slot 3 (the 2026-07-11 slot map); the scan itself
; still records one found anywhere else. (No trampoline install since D-SCANRSAVE: the sub
; ROM's $0038 goes through the BIOS's own CLPRIM.)
sub_first:
                ld      a,1                 ; D-BOOTSCAN / B1: the key scan from here on
                ld      (SCNCNT),a          ; (interp.asm's note, before init_ext_roms)
                ld      a,$F1               ; D-TRGFLGISR (2026-11-20): TRGFLG idle -- triggers and
                ld      ($F3E8),a           ; space released -- as the VG-8020's has it when a
                                            ; cartridge starts (its boot has scanned by then; ours
                                            ; scans from here; docs/bios/INITIO.md case XI 1)
                ld      a,11                ; D-PSGINIT (2026-11-10): R11 = $0B, as the
                out     ($A0),a             ; VG-8020 has it when a cartridge starts (B5);
                out     ($A1),a             ; its GICINI does NOT write R11 (a program's
                                            ; R11 survives it there), so: once, at boot.
                                            ; Register and value are both 11. No PSG
                                            ; writer runs from the interrupt yet.
                ld      a,$8B               ; slot 3-2
                ld      (SCAN_SLOT),a
                jp      try_sub_slot
