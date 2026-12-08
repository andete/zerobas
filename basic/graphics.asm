; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; graphics.asm -- the resident (main ROM) heads of the graphics statements and
; functions: PSET, PRESET, POINT, LINE (and boxes), CIRCLE, PAINT, DRAW, SPRITE
; (statement and function forms), PUT SPRITE, and the VDP(n) and BASE(n) function
; and assignment forms. Each head parses and evaluates its arguments here and hands
; the drawing to the sub-ROM graphics tenant (gfx_call, gfx_tenant, spr_tenant).
; The pixel statements are the first group in the file
; (docs/spec-basic-graphics-g2.md):
;
;   PSET (x,y)[,c]      plot one pixel (colour-clash read-modify-write)
;   PRESET (x,y)[,c]    = PSET whose default colour is BAKCLR (not FORCLR)
;   POINT(x,y)          function -> the pixel's colour (off-screen -> -1)
;
; The pixel read-modify-write itself is a page-0 sub-ROM tenant (sub/graphics.asm,
; GFX_OP=1/2) because it needs direct VDP port I/O with the BIOS paged out. These
; resident stubs evaluate the coordinate/colour expressions, do the SCREEN-2 mode
; precheck, the STEP/clip policy and the work-area updates, then marshal a small
; param block and hand off with one subrom_call.
;
; Coordinates are int16. An off-screen coordinate (300, -1) is a silent no-op, not
; clipped; only a coordinate outside int16 raises (Overflow, ERR 6, inside
; get_int16_checked). SCREEN 0/1 -> Illegal function call (ERR 5). The
; last-referenced point (GRPACX/GRPACY) and the pending-target cells (GXPOS/GYPOS)
; move to the resolved (unclipped) coordinate on every PSET/PRESET, drawn or not, as
; on the VG-8020: PSET(10,20):PSET(300,100) leaves GRPAC = (300,100). Only the
; pixel plot is gated by the on-screen range test.
;
; Clean-room: own-design. PSET/PRESET/POINT + STEP semantics are the public
; MSX-BASIC language reference; the colour-clash rule, the clip/last-point behaviour
; and the tokens are black-box VG-8020 pins (spec §11.3/§11.4/§11.8/§11.9); the
; parser + marshalling are zerobas's own. No disassembly. See basic/PROVENANCE.md.

; --- gfx_call: drive the page-0 graphics tenant -----------------------------
; Shared by PSET/PRESET (GFX_OP=1), LINE/box (3) and PAINT (5): store the op,
; guard the token cursor across CALSLT, point IX at the tenant, call, restore HL,
; and bail if the sub-ROM is absent.
;   in:  A = the GFX_OP code, HL = the token cursor.
;   out: HL restored, CF clear. Does not return when the tenant is missing --
;        gfx_absent owns that exit (defensive: the merged ROM always ships it).
; A change here serves all three verbs. PAINT alone reads GFX_POVF afterwards, and
; that stays at its own site.
; --- gfx_tenant: IX := the graphics tenant, then cross into it --------------
; `jp` (not `call`) into subrom_call, so its own `ret` returns to our caller and
; every site keeps its `call`/CF contract: CF=1 iff the sub-ROM is absent.
gfx_tenant:
                call    sr_inl0             ; CF=1 iff the sub-ROM is absent (no call made)
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_GRAPHICS)
                ret

gfx_call:
                ld      (GFX_OP),a
                push    hl                  ; guard the token cursor -- CALSLT clobbers HL
                call    gfx_tenant          ; CF=1 iff the sub-ROM is absent (no call made)
                pop     hl
                jp      c,gfx_absent        ; defensive: merged ROM always ships the tenant
                ret

; --- ex_pset / ex_preset: the pixel-plot statements -------------------------
; Entry: HL on the PSET/PRESET token. The two differ only in the default colour
; used when `,c` is omitted (FORCLR vs BAKCLR); both marshal GFX_OP=1.
    IF (BAKCLR - FORCLR) != (PRESET_TOKEN - PSET_TOKEN) || (high FORCLR) != (high BAKCLR)
                db      PSET_DEFAULT_COLOUR_LOOKUP_NEEDS_BAKCLR_AT_FORCLR_PLUS_TOKEN_DELTA
    ENDIF
ex_pset:
ex_preset:
                ; A = the statement token (exec_stmt's dispatch contract, asserted
                ; per token by tests/test_stmt_dispatch.py): PSET -> FORCLR, PRESET
                ; -> BAKCLR, the default colour
                add     a,low (FORCLR - PSET_TOKEN)
                ld      e,a
                ld      d,high FORCLR       ; DE = FORCLR / BAKCLR (DE is dead here)
                ld      a,(de)
                inc     hl                  ; past the PSET/PRESET token
                and     $0F                 ; colour is a 4-bit nibble
                ld      (GFX_C),a           ; provisional default (overridden by ,c below)
                call    parse_coord         ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                ; Work area := the point, THEN the SCREEN-2 gate: a bad coordinate
                ; expression must raise its own error before ERR 5, and a later
                ; colour fault must leave GRPAC on the point, as both references do
                ; (spec-basic-lineerr.md §2).
                call    gfx_point_gate      ; BC/DE/HL preserved
                ; --- optional ",c" colour override ---
                call    skip_comma
                jr      nz,gfx_plot_go      ; no ",c" -> keep the default colour
                inc     hl                  ; consume the ','
                push    bc                  ; save x across the colour eval (eval clobbers all)
                push    de                  ; save y
                call    gfx_eval_colour     ; DE = colour; ERR 6 > int16, ERR 5 outside
                                            ; 0..15; GFX_C = value
                ; A range check (ERR 5 outside 0..15), not a mask: `PSET(20,21),16` is
                ; Illegal function call, the same rule CIRCLE and PAINT use
                ; (spec-basic-graphics-g2.md §3.5, spec-basic-lineerr.md §5.1).
                pop     de                  ; restore y
                pop     bc                  ; restore x
gfx_plot_go:
                ; --- range test decides plot vs silent no-op ---
                ; INVARIANT: this `jp nc` is what makes GFX_OP=1's aliased marshalling
                ; safe. The tenant's op-1 arm reads the low byte of GXPOS/GYPOS and
                ; assumes 0..255 / in range; gfx_work_area stores BC/DE verbatim
                ; (16-bit), and gfx_in_range returns CF=1 only when B==0 and E<192, so
                ; on the only path that reaches the tenant the work-area cells are the
                ; plot target. Do not move the tenant call above this test, and do not
                ; add a second op-1 entry that skips it: the tenant would get an
                ; out-of-range GXPOS while the work area legitimately keeps the raw
                ; value (as ex_put_sprite does on purpose, passing its coordinates raw).
                call    gfx_in_range        ; CF = 1 iff 0<=x<=255 and 0<=y<=191
                jp      nc,exec_stmt        ; off-screen -> no plot (work area already moved)
                ld      a,1                 ; GFX_OP = 1 -> tenant plot (PSET/PRESET)
gfx_call_exec:                              ; LINE shares `call gfx_call / jp exec_stmt`
                call    gfx_call            ; op in A; HL restored, gfx_absent owns the bail
                jp      exec_stmt           ; chain the next ':'-separated statement

; --- ev_f_point: POINT(x,y) function -> the pixel's colour ------------------
; Reached from expr.asm's function dispatch (IX = cursor). No SCREEN-mode precheck
; (works in any mode). Off-screen -> -1. POINT is read-only: it resolves STEP
; against the last point but does not move it. Returns DE = value with FACTYP int.
ev_f_point:
                inc     ix                  ; past the POINT token
                push    ix
                pop     hl                  ; HL = cursor (parse_coord's HL convention)
                call    parse_coord         ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                push    hl                  ; save the advanced cursor across the call
                call    gfx_in_range        ; CF = 1 iff on-screen
                jr      nc,pt_offscreen
                ; POINT leaves GXPOS/GYPOS (BASIC-visible) and GRPAC untouched on both references, so x / y
                ; go to the tenant in E / D rather than through the work area. DE rides
                ; through gfx_tenant / sr_inl0 / subrom_call / CALSLT and is reloaded
                ; with the result below.
                ld      d,e                 ; D = y, 0..191 (gfx_in_range passed)
                ld      e,c                 ; E = x, 0..255
                ld      a,2                 ; GFX_OP = 2 -> tenant point read
                ld      (GFX_OP),a
                call    gfx_tenant          ; CF=1 iff absent
                jr      c,pt_offscreen      ; defensive: treat an absent tenant as off-screen
                ld      a,(GFX_RES)         ; tenant result: pixel colour 0..15
                ld      e,a
                ld      d,0                 ; DE = colour (positive)
                jr      pt_return
pt_offscreen:
                ld      de,$FFFF            ; off-screen POINT -> -1 (signed int16)
pt_return:
                ld      a,2
                ld      (FACTYP),a          ; result is an int16
                pop     hl                  ; HL = advanced cursor
                push    hl
                pop     ix                  ; restore IX = cursor for the expr evaluator
                ret
; iv_seq is INTERVAL's keyword spelling, read only through `ld de,iv_seq`
; (basic/program.asm, ex_interval's matcher), so it works at any address.
; Evidence: tools/pin_plan.py.
iv_seq:
                db      INT_TOKEN,"ER",PEEK_PREFIX,VAL_TOKEN

; --- ex_line_gfx: graphics LINE (+ ,B / ,BF box) ----------------------------
; Entry (from ex_line, files.asm): HL at the first non-space char after the LINE
; token -- one of '(' / STEP / '-'. docs/spec-basic-graphics-g3.md.
;   LINE [[STEP](x1,y1)] - [STEP](x2,y2) [, [c] [, B|BF]]
; The first coordinate is optional ('-' -> continue from the last point GRPAC); the
; '-' and second coordinate are mandatory. STEP chains: the 2nd coordinate's STEP is
; relative to the first resolved endpoint, so GRPACX/GRPACY = p1 is staged before p2
; is parsed (parse_coord resolves STEP against GRPAC). Off-screen endpoints are legal
; (the tenant clips per pixel); only |coord| > int16 (in parse_coord) or SCREEN 0/1
; raises.
ex_line_gfx:
                ld      a,(FORCLR)
                and     $0F
                ld      (GFX_C),a           ; default colour = foreground (overridden by ,c)
                ld      a,(hl)
                cp      MINUS_TOKEN         ; '-' -> continuation (p1 = last point)
                jr      z,elg_from_grpac
                ; --- explicit first endpoint ---
                call    parse_coord         ; BC = x1, DE = y1 (STEP rel current GRPAC)
                ; Stage p1 into all four work-area cells (GRPAC and GXPOS/GYPOS), so a
                ; fault in p2 leaves the same state as the reference.
                call    gfx_work_area
                call    skip_spaces
                cp      MINUS_TOKEN         ; '-' between the two coordinates is mandatory
                jp      nz,elg_syntax
                ; falls into elg_from_grpac: gfx_work_area just staged p1 into GRPAC,
                ; so reading it back gives p1
elg_from_grpac:
                inc     hl                  ; consume '-'
                ld      bc,(GRPACX)         ; p1 = last-referenced point (or the explicit
                ld      de,(GRPACY)         ; one, just staged there)
                ld      (GFX_X1),bc
                ld      (GFX_Y1),de         ; GRPAC = p1 -> p2's STEP resolves vs it
elg_second:
                call    parse_coord         ; BC = x2, DE = y2 (STEP rel GRPAC = p1)
                ld      (GFX_X2),bc
                ld      (GFX_Y2),de
                ; Work area := p2, THEN the SCREEN-2 gate, so every fault the two
                ; endpoints can raise is reported before ERR 5 and before the
                ; colour/box fields are touched.
                ; The tenant also writes the work area from GFX_X2/GFX_Y2
                ; (sub/graphics.asm gfx_line_op). On this path the gfx_point_gate
                ; below has already written p2, and the CIRCLE spokes' own write is
                ; superseded by gco_done, so the duplicate is unobservable; it is
                ; kept because removing it buys nothing and risks a path no row
                ; watches.
                call    gfx_point_gate      ; BC/DE/HL preserved
                ; --- optional ",[c][,B|BF]" ---
                xor     a
                ld      (GFX_MODE),a        ; default: segment
                call    skip_comma
                jr      nz,elg_draw         ; no options
                rst    $10                ; consume the 1st comma; Z = 0 or ':'
                ; A list that ends where the colour was required is Missing operand
                ; (ERR 24), not Syntax error: `LINE (0,0)-(9,9),` and
                ; `LINE (0,0)-(9,9),:V=1`. This does not extend to the box slot one
                ; field along, which is ERR 2 for the same two shapes.
                ; (CHRGTR's own Z is that test.)
                jp      z,loc_missing       ; end of line / next statement -> ERR 24
                cp      ','                 ; ",," -> colour omitted, straight to box field
                jr      z,elg_box_comma
                call    is_box_kw           ; single-comma box (",B"/",BF") ?
                jr      z,elg_box_read
                ; --- colour expression ---
                call    gfx_eval_colour     ; ERR 6 if > int16, ERR 5 outside 0..15 (both references)
                call    skip_comma
                jr      nz,elg_draw         ; ",c" only
elg_box_comma:
                rst    $10                ; consume the box-introducing comma
elg_box_read:
                ld      a,(hl)
                cp      'B'                 ; box keyword
                jp      nz,elg_syntax
                inc     hl
                ld      a,(hl)
                cp      'F'
                ld      a,1                 ; ,B -> outline (ld keeps the flags)
                jr      nz,elg_box_set
                inc     hl
                inc     a                   ; ,BF -> 2 = fill
elg_box_set:
                ld      (GFX_MODE),a
elg_draw:
                ; The work-area writes (GXPOS/GYPOS + GRPACX/GRPACY = p2) happen in
                ; the tenant, which already has GFX_X2/GFX_Y2 in RAM (docs/spec-basic-graphics-g8.md §6).
                ld      a,3                 ; GFX_OP = 3 -> tenant LINE/box
                jp      gfx_call_exec       ; `call gfx_call / jp exec_stmt`, PSET's tail
; (elg_syntax = pl_syntax: its equ is in basic/aliases-early.inc)

; --- is_box_kw: is HL at a "B"/"BF" box suffix? (does NOT advance HL) ----------
; ZF=1 iff HL points at 'B' or 'BF' terminating the statement (next char after it is
; the line/statement terminator 0 or ':'), i.e. a genuine box flag rather than a
; colour expression that merely starts with the variable B (e.g. "B*2"). Clobbers A.
is_box_kw:
                ld      a,(hl)
                cp      'B'
                ret     nz                  ; not 'B' -> NZ (not a box suffix)
                push    hl
                inc     hl
                ld      a,(hl)              ; char after 'B'
                cp      'F'
                jr      nz,ibk_term
                inc     hl
                ld      a,(hl)              ; "BF" -> char after 'F'
ibk_term:
                pop     hl                  ; restore HL (non-destructive peek)
                or      a
                ret     z                   ; 0 (end of line) -> box (ZF=1)
                cp      ':'                 ; ':' (next statement) -> box; else NZ
                ret

; --- parse_coord: parse "[STEP] (x,y)" at HL -------------------------------
; in:  HL = cursor at the coordinate (after the verb/function token).
; out: BC = x, DE = y (int16; STEP already added to GRPACX/GRPACY); HL past ')'.
; A coordinate > int16 aborts ERR 6 (get_int16_checked); a missing '(' / ',' / ')'
; or operand aborts Syntax error (ERR 2) via raise_error, which resets SP to SAVSTK
; -- so the pushed x need not be balanced on the error path.
parse_coord:
                call    skip_spaces
                sub     STEP_TOKEN          ; $DC -> relative: A = 0, ZF = 1
                jr      nz,pc_flag
                inc     hl                  ; consume STEP
pc_flag:
                push    af                  ; ZF = STEP, kept across both evals (a
                                            ; raise resets SP, as for the x below)
                call    skip_spaces
                cp      '('
                jp      nz,pc_syntax
                inc     hl
                call    gfx_eval_int16      ; DE = x, ERR 6 if > int16 (HL guarded)
                push    de                  ; save x across the y eval
                call    skip_comma
                jp      nz,pc_syntax
                inc     hl
                call    gfx_eval_int16      ; DE = value; ERR 6 if > int16
                call    close_paren         ; skip, `)` or ERR 2, past it
                pop     bc                  ; BC = x ; DE = y
                pop     af                  ; ZF = STEP (pushed at pc_flag)
                ret     nz                  ; absolute -> done
                ; --- STEP: add the last-referenced point (HL is the cursor, kept) ---
                push    hl
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l                 ; BC = x + GRPACX
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl               ; DE = y + GRPACY
                pop     hl
                ret
; (the raise aborts with SP reset, so the pushed x is still discarded.)
pc_syntax       equ     pl_syntax   ; ERR 2 (bad coordinate form)

; --- gfx_in_range: is (x,y) on the SCREEN-2 surface? -----------------------
; in: BC = x (int16), DE = y (int16). out: CF = 1 iff 0<=x<=255 and 0<=y<=191,
; else CF = 0 (off-screen -- silent no-op / POINT -1). A negative or >255 coord has
; a non-zero high byte; a y in 0..255 must additionally be < 192. Pure leaf,
; host-unit-tested (tests/test_graphics.py). Clobbers A.
gfx_in_range:
                ld      a,b
                or      a                   ; x high byte -> x < 0 or x > 255
                jr      nz,gir_off
                ld      a,d
                or      a                   ; y high byte -> y < 0 or y > 255
                jr      nz,gir_off
                ld      a,e
                cp      192                 ; y <= 191 ?
                jr      nc,gir_off          ; y >= 192 -> off-screen
                scf                         ; on-screen
                ret
gir_off:
                or      a                   ; CF = 0
                ret

; --- shared error tails -----------------------------------------------------
; gfx_err5 is an alias of interp.asm's gb_illegal, and gfx_absent (the defensive
; "tenant missing" tail, which cannot fire on the merged build) is an alias of
; gfx_err5; the names stay so a distinct face can be given to either later.
; (gfx_err5 = gb_illegal, gfx_absent = gfx_err5: their equs are in
; basic/aliases-early.inc)
; gfx_typeerr is an alias of pl_typeerr.
; Evidence: tools/dupspan_indep.py.
gfx_typeerr     equ     pl_typeerr

; --- gfx_point_gate / gfx_mode_gate / gfx_work_area -------------------------
; (docs/spec-basic-lineerr.md.) The ordering rule:
;
;   a graphics statement moves the work area to the point its mandatory
;   arguments resolve to, and refuses a wrong SCREEN mode immediately after
;   that -- after every fault the mandatory arguments can raise, and before the
;   first optional argument is looked at.
;
; Measured on the VG-8020 and the CF-3300 at all five verbs that have a precheck:
; in SCREEN 0 `PSET((Q$<5),21)` is ERR 13 and `PSET(20,21),0*(1/0)` is ERR 5, so
; the gate lies strictly between the coordinate and the colour; the second also
; leaves GRPACX/GRPACY and GXPOS/GYPOS on (20,21), so the work-area write lies
; before the gate. The same holds for LINE, for CIRCLE across its two mandatory
; arguments (a bad radius is ERR 13, a bad colour ERR 5) and for PAINT.
;
; Three entry points because CIRCLE's two mandatory arguments are resolved at two
; different request sites: the common case wants both halves (gfx_point_gate),
; CIRCLE's centre wants the work area alone (gfx_work_area) and CIRCLE's radius
; the gate alone (gfx_mode_gate). The radius site gates on every int request, not
; just the first: gating twice is the same as gating once (the second test can only
; pass), so no "which argument am I on" flag is needed.
;
; in:  BC = x, DE = y (the resolved point). BC, DE and HL are all preserved --
; every caller still holds the cursor in HL, and PSET's caller still needs the
; point in BC/DE for its own range test. Clobbers A only.
gfx_point_gate:
                call    gfx_work_area
                ; fall through into the gate
gfx_mode_gate:
                ld      a,(SCRMOD)
                cp      3                   ; MULTICOLOUR, whose pixel ops
                ret     z                   ; the tenant implements
                cp      2                   ; SCREEN 2
                ret     z
                jp      gfx_err5            ; SCREEN 0/1 -> Illegal function call
gfx_work_area:
                ld      (GXPOS),bc          ; pending pixel target X
                ld      (GRPACX),bc         ; last-referenced point X
                ld      (GYPOS),de
                ld      (GRPACY),de
                ret

; --- gfx_eval_int16: "evaluate + strict-int16-check" pair -------------------
; in: HL = cursor at the expression. out: DE = value, HL advanced past the
; expression (ERR 6 aborts if the magnitude exceeds int16 -- get_int16_checked's
; own contract). Clobbers A (+ whatever eval/get_int16_checked already clobber).
gfx_eval_int16:
                call    eval
                jp      get_int16_checked   ; tail call: ret serves both

; --- gfx_chk_dom: the shared "is this int16 inside its domain?" leaf ---------
; (docs/spec-basic-paintbord.md.) in: DE = an already-eval'd +
; get_int16_checked'd value; A = the high-nibble mask that names the domain --
;
;     A = $F0  ->  0..15    (a colour nibble)
;     A = $00  ->  0..255   (a byte)
;
; out: A = E, the checked value. ERR 5 (Illegal function call) if outside.
;
; Every domain here is "the value fits in k low bits", so `mask AND e OR d` is zero
; exactly when it does; `or d` folds in the >255/negative half, because such an
; int16 has a non-zero high byte. One routine serves the colour rule (0..15) and
; PAINT's border rule (0..15 in MULTICOLOUR, 0..255 in SCREEN 2), which differ only
; in the mask.
; It does not set flags for the caller: A is the value on return, so a caller that
; wants to compare it must do so itself.
gfx_chk_dom:
                and     e
                or      d                   ; non-zero -> outside the domain
                jp      nz,gfx_err5
                ld      a,e
                ret

; --- gfx_store_colour_checked: range-check + store the colour -------------------
; in: DE = an already-eval'd + get_int16_checked'd colour value. Range-checks
; 0..15 (ERR 5 if outside) and stores to GFX_C. Used by the PSET / LINE / PAINT
; colour parses. CIRCLE does not check its colour in the resident: the tenant
; does, and reports through GFX_RES. Clobbers A.
gfx_eval_colour:                            ; eval + strict int16 + 0..15 + GFX_C, the
                ; Evidence: docs/spec-basic-graphics-g5.md §8.
                call    eval                ; three colour sites' pair
                call    get_int16_checked   ; DE = int16, ERR 6 -- two calls, not
                                            ; gfx_eval_int16, so the depth under eval
                                            ; is unchanged; falls into the check + store
gfx_store_colour_checked:
                ld      a,$F0               ; the 0..15 domain
                call    gfx_chk_dom         ; A = E; ERR 5 if outside
                ld      (GFX_C),a
                ret

; =============================================================================
; CIRCLE (+ ellipse aspect + start/end-angle arcs + negative-angle spokes).
; docs/spec-basic-graphics-g4.md. Entry: HL just past the CIRCLE token.
; Grammar (§3): CIRCLE [STEP](x,y),r[,[c][,[start][,[end][,aspect]]]].
;
; The tenant (sub/graphics.asm, GFX_OP=4) owns only the midpoint-circle octant
; generator, the 8.8 minor scale and the integer cross-product arc mask; this
; resident stub owns the grammar walk, the SCREEN-2 precheck, every ERR raise,
; the math-pack SIN/COS calls (the tenant has no float) and the work-area writes.
;
; Defaults (not pinned by a captured case, own choice, following the public
; MSX-BASIC language reference): an omitted start is 0 radians, an omitted end a
; full turn (2*pi, the same boundary vector as 0 by periodicity, so no separate
; math-pack call is needed for it).
;
; Both boundary vectors are computed eagerly the moment the "start,end,..." zone is
; entered (circ_start_intro), so every exit path has a valid GFX_SVX/SVY/EVX/EVY;
; the given-value paths overwrite the default afterward. GFX_ARCF is set to 1 only
; by an actually given start or end (never by entering the zone alone), so
; "CIRCLE(x,y),r,c,,,aspect" (both omitted) still yields the full ellipse (ARCF=0).
;
; Spokes (§5.3) are drawn after the arc/circle op, via the GFX_OP=3 line op reusing
; GFX_SVX/SVY or GFX_EVX/EVY directly as the endpoint offset -- the same r-scaled
; (+ minor-scaled) vector used for the arc mask boundary test.
; =============================================================================
ex_circle:
                ; CIRCLE is an eval-bounce co-routine (docs/spec-circle-coroutine-space.md).
                ; The grammar walk and the angle/aspect float math live in the page-1
                ; tenant gfx_circle_parse (sub/circleparse.asm). The tenant can't call
                ; eval/parse_coord (main page-1, switched out under it), so it walks the
                ; grammar over the RAM token stream and requests each value via
                ; GFX_DREQ; this resident servicer resolves the request (parse_coord /
                ; gfx_eval_int16 / eval), advances the shared cursor GFX_DPTR, and
                ; re-enters. On "done" it makes the GFX_OP=4 geometry call (the parse
                ; tenant can't nest-call the page-0 tenant). HL enters just past the
                ; CIRCLE token.
                inc     hl                  ; past the CIRCLE token
                ; The SCREEN-2 gate is not here: CIRCLE has two mandatory arguments and
                ; the gate belongs after the second, so it is in cp_req_int below:
                ; `CIRCLE(20,21),(Q$<5)` in SCREEN 0 is ERR 13 (the radius fault wins)
                ; while `CIRCLE(20,21),5,0*(1/0)` is ERR 5 (the colour fault does not).
                ld      (GFX_DPTR),hl       ; seed the shared token cursor
                xor     a
                ld      (GFX_DRESUME),a     ; first entry is a fresh parse
                ld      (GFX_RES),a         ; clear the tenant error slot
cp_loop:
                call    sr_inl1             ; run the page-1 parse tenant; CF=1 if absent
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CIRCLEPARSE)
                jp      c,gfx_absent
                ld      a,(GFX_DREQ)
                ld      hl,(GFX_DPTR)       ; the cursor (ld sets no flags): the request's
                                            ; resolution point AND cp_done's continuation
                or      a
                jr      z,cp_done           ; 0 = the tenant finished parsing
                dec     a
                jr      z,cp_req_coord      ; DREQ=1: parse centre (x,y)
                dec     a
                jr      z,cp_req_int        ; DREQ=2: eval int16 (r / c)
                ; DREQ=3: eval a float expression (angle / aspect) -> ARGA canonical
                call    eval                ; HL advanced; value in FAC
                push    hl                  ; arga_widen clobbers HL (ld hl,ARGA); it
                call    arga_widen          ; cannot raise, so GFX_DPTR is
                pop     hl                  ; stored after it with nothing observable lost
                jr      cp_store
cp_req_coord:
                call    parse_coord         ; BC=cx, DE=cy (STEP resolved), HL advanced
                ld      (GFX_CXC),bc
                ld      (GFX_CYC),de
                call    gfx_work_area       ; work area := the CENTRE, before the radius
                                            ; is even requested (both references)
                jr      cp_store            ; gfx_work_area preserves HL
cp_req_int:
                call    gfx_eval_int16      ; DE=value, HL advanced (ERR 6 if > int16)
                call    gfx_mode_gate       ; the gate, AFTER the value. Runs on every
                                            ; int request rather than only the radius:
                                            ; gating twice is gating once, and that is
                                            ; cheaper than a "which argument" flag
                ld      (GFX_DVAL),de
cp_store:                                   ; one store for all three requests
                ld      (GFX_DPTR),hl       ; the advanced cursor
                ld      a,1
                ld      (GFX_DRESUME),a
                jr      cp_loop
cp_done:
                ld      a,(GFX_RES)
                or      a
                jp      nz,raise_error      ; the tenant's ERR code (ERR 2/5/6 sites)
                ld      a,4                 ; GFX_OP = 4 -> tenant CIRCLE geometry
                call    gfx_call            ; GFX_OP := A, gfx_tenant, gfx_absent on CF.
                                            ; Its push/pop of HL keeps HL = GFX_DPTR,
                                            ; loaded at the top of cp_loop's dispatch (the
                                            ; geometry op never writes GFX_DPTR)
                jp      exec_stmt           ; continue the statement stream after CIRCLE

; =============================================================================
; PAINT (SCREEN-2 flood fill). docs/spec-basic-graphics-g5.md. Entry: HL
; just past the PAINT token. Grammar (§3): PAINT [STEP](x,y)[,[C][,[B]]].
;
; The tenant (sub/graphics.asm, GFX_OP=5) owns the whole scanline span-fill
; engine; this resident stub owns the grammar walk, the SCREEN-2 precheck, the
; off-screen-seed ERR 5 (distinct from PSET/LINE, which silently clip/no-op a
; point -- spec §3), the C/B parses (incl. the MSX2 tile$ -> ERR 13 reject and the
; 4th-argument -> ERR 2 reject), and the work-area writes. The tenant's own
; span-stack overflow (GFX_POVF) is surfaced here as ERR 7 (Out of memory).
;
; PAINT calls gfx_point_gate at the same site as the other four verbs; the only
; thing that distinguishes it is the extra off-screen-seed reject underneath
; (spec §3), which no sibling has.
; =============================================================================
ex_paint:
                inc     hl                  ; past the PAINT token
                call    parse_coord         ; BC = seed x, DE = seed y (STEP resolved)
                ; --- work area := the seed, then the SCREEN-2 gate ---
                ; Neither is first or last: `PAINT((Q$<5),21)` in SCREEN 0 is ERR 13 (the gate
                ; does not open the routine), and `PAINT(20,21),0*(1/0)` leaves GRPAC/GXPOS on
                ; (20,21) (the write does not wait for the last field), on both references;
                ; This departs from docs/spec-basic-graphics-g5.md §6, which deferred the write.
                ; PAINT shares the gate with its siblings, MULTICOLOUR included. The fill
                ; stops at an already-C cell, as the references do, so the walk pitch is 4
                ; in MC to land on the next cell (sub/graphics.asm gfx_pstep).
                call    gfx_point_gate      ; work area + mode gate, BC/DE/HL preserved
                ; The off-screen-seed test sits below the work-area write: `PAINT(300,100)`
                ; leaves GRPACX/GRPACY and GXPOS/GYPOS on the raw unclipped (300,100)
                ; before raising ERR 5 on both references, also in SCREEN 0 and through STEP (which writes the
                ; resolved point). The seed test versus the mode gate is unordered: both
                ; raise ERR 5 with the same work area.
                call    gfx_in_range        ; CF = 1 iff 0<=x<=255 and 0<=y<=191
                jp      nc,gfx_err5         ; off-screen seed -> ERR 5 (not a silent clip)
                ; --- default colour = FORCLR ---
                ld      a,(FORCLR)
                and     $0F
                ld      (GFX_C),a
                ; --- optional ",[C][,[B]]" ---
                call    skip_comma
                jr      nz,ep_default_b     ; no fields at all -> C=FORCLR, B=C
                rst    $10                ; consume the comma; Z iff end of statement
                jp      z,loc_missing       ; dangling comma -> ERR 24
                cp      ','
                jr      z,ep_parse_b        ; ",," -> C omitted; HL on the comma before B
                ; The comma is already consumed, so end of statement here is a dangling
                ; comma, not an omitted argument: `PAINT(50,50),` is ERR 24 (Missing
                ; operand) and does not paint, as the VG-8020 and the CF-3300 (docs/spec-basic-paintmiss.md). The verb's own grammar swallows the comma,
                ; so the deferred ERR 24 of eval never sees it.
                ; --- given C: a string operand (MSX2 tile$) -> ERR 13; else eval + range-check 0..15 ---
                call    str_eval_one        ; CF=1 iff a string operand (HL past it)
                jp      c,gfx_typeerr       ; a string colour operand -> Type mismatch
                call    gfx_eval_colour     ; ERR 6 if > int16, ERR 5 outside 0..15; GFX_C=value
                call    skip_comma
                jr      nz,ep_default_b     ; no ",B" -> B = C
                ; ...falls into ep_parse_b with HL on the comma introducing B
ep_parse_b:
                ; Reached both from the comma that ends a given C (`PAINT(x,y),15,`) and from
                ; the `,,` route. A dangling comma is ERR 24 either way. A third comma
                ; (the `cp ','` below) is a fourth argument: ERR 2.
                rst     $10                 ; consume the comma before B; Z iff end
                jp      z,loc_missing       ; dangling comma -> ERR 24
                cp      ','
                jp      z,ep_syntax         ; a 3rd comma => a 4th argument -> ERR 2
                ; --- given B: eval, then range-check against the mode's domain ---
                ; B is 0..255 in SCREEN 2 and 0..15 in MULTICOLOUR; outside that, ERR 5, as the
                ; VG-8020 and the CF-3300 agree (docs/spec-basic-paintbord.md).
                ; The check reads the full int16, not the stored byte: 256 is $0100 and
                ; would pass a byte-only test. The domain is checked before the fill and
                ; before any trailing 4th argument is looked at (`PAINT(10,10),9,16,` is
                ; ERR 5 in SCREEN 3 but ERR 2 in SCREEN 2, where 16 is in the domain).
                ; Evidence: scratchpad/paintmc_probe.py.
                call    gfx_eval_int16      ; DE = value (silent int16); ERR 6 if > int16
                ld      a,(SCRMOD)
                cp      3                   ; MULTICOLOUR?
                ld      a,$F0               ; ...then B is a nibble, 0..15
                jr      z,ep_b_dom          ; (`ld a,n` does not touch the flags)
                xor     a                   ; SCREEN 2: B is a whole byte, 0..255
ep_b_dom:
                call    gfx_chk_dom         ; A = E; ERR 5 outside the mode's domain
                ; No trailing-token check here: a complete `PAINT(x,y),C,B` fills, then
                ; exec_stmt's boundary guard rejects any leftover token (`,`, `,X`, `,:`) as
                ; ERR 2, after the fill as the VG-8020 and the CF-3300 do (docs/spec-basic-paint4.md).
                ; ep_draw guards HL across the
                ; tenant and `jp exec_stmt`s, so the cursor lands on the leftover token.
                ; ep_parse_b's third-comma site raises ERR 2 before B is complete (no fill).
                jr      ep_store_b          ; GFX_B := A, shared with the default arm
                ; The dangling-comma raiser is not a shared tail: ep_default_b below is also
                ; reached by the legitimate omissions (`PAINT(x,y)`, `PAINT(x,y),15`), which
                ; must keep painting. Only the two `jp z,loc_missing` sites raise 24.
ep_default_b:
                ld      a,(GFX_C)           ; B omitted -> B = C
ep_store_b:
                ld      (GFX_B),a           ; low byte only (spec §6: GFX_B is 1 B)
ep_draw:
                ld      a,5                 ; GFX_OP = 5 -> tenant PAINT
                call    gfx_call            ; op in A; HL restored, gfx_absent owns the bail
                ld      a,(GFX_POVF)
                or      a
                jp      z,exec_stmt         ; chain the next statement; span-stack overflow -> ERR 7
ep_overflow:
                ld      a,7                 ; Out of memory
                jp      raise_error
                ; ep_syntax = pl_syntax (play.asm); its equ is in basic/aliases-early.inc.

    IF G6_RESIDENT
; ===========================================================================
; G6 -- DRAW <string>. docs/spec-basic-graphics-g6.md.
;
; The resident half evaluates the string, hands its body to the tenant, then
; serves the tenant's substitution requests until it is finished. The DRAW
; language itself is in the tenant (sub/graphics.asm gfx_draw_op).
;
; Co-routine: `=expr;` and `X expr$;` need eval/str_eval, which a page-0 tenant
; cannot reach. The tenant copies the text to GFX_DEXP, sets GFX_DREQ and
; returns; we resolve that one substitution into GFX_DVAL/GFX_DVLEN and
; re-enter with GFX_DRESUME=1. The tenant banks the value and re-parses the
; same command. An ordinary DRAW string costs one subrom_call.
;
; Clean-room: own-design; the DRAW language is the public MSX-BASIC language
; reference and every behavioural rule is our own black-box measurement
; (scratchpad/g6_draw_notes.md). No disassembly.
; ===========================================================================
ex_draw:
                inc     hl                  ; past the DRAW token
                ; The mode gate is first here: `DRAW 5` in SCREEN 0 is ERR 5, while in SCREEN 2
                ; it is ERR 13, so the mode is refused before the string is evaluated
                ; (PSET/PRESET/LINE/CIRCLE/PAINT order a mandatory-argument fault first).
                ; docs/spec-basic-lineerr.md §11.
                call    skip_spaces         ; str_eval needs HL on the operand, not the space
                call    gfx_mode_gate       ; mode gate, before the operand
                call    str_eval            ; STRPTR -> [len][ptr]; CF=1 iff a string
                ; str_eval declines both for "nothing here" and "not a string"; the references
                ; answer 24 and 13: `DRAW`, `DRAW:`, `DRAW+` -> 24, `DRAW 5` -> 13 (in SCREEN 2;
                ; SCREEN 0 is refused by the mode gate first). An EOL/':' peek would give 13
                ; for a stray operator, so delegate to els_tc_common (basic/missing.asm):
                ; it evaluates the operand numerically and check_expr_errors decides. Nothing
                ; is pushed here, so entering the common label directly is safe
                ; (docs/spec-basic-drawop.md).
                jp      nc,els_tc_common    ; 24 / 13, decided by eval
                call    check_expr_errors   ; surface a deferred string error
                push    hl                  ; guard the statement cursor
                call    gdw_hand_string     ; GFX_DVAL/GFX_DVLEN = the body + length
                ld      a,(ATRBYT)
                and     $0F
                ld      (GFX_C),a           ; a colourless DRAW plots in ATRBYT, not FORCLR
                ld      a,6                 ; GFX_OP = 6 -> tenant DRAW
                ld      (GFX_OP),a
                xor     a
                ld      (GFX_DRESUME),a     ; the first entry is a fresh parse
gdw_call:
                call    gfx_tenant  ; CF=1 iff the sub-ROM is absent
                jp      c,gfx_absent        ; raise_error resets SP: the pushed cursor goes
                ld      a,(GFX_DREQ)
                or      a
                jr      z,gdw_finish        ; the tenant is done
                ld      hl,GFX_DEXP         ; both requests evaluate the scratch text
                dec     a                   ; (ld sets no flags; dec a sets Z)
                jr      z,gdw_want_int
                ; --- the tenant wants a STRING (the X command) ---
                call    str_eval
                jp      nc,gfx_typeerr      ; X of a numeric expression -> Type mismatch
                call    gdw_hand_string
                jr      gdw_resume
gdw_want_int:
                call    gfx_eval_int16      ; DE = the coerced int16 (ERR 6 if > int16)
                ld      (GFX_DVAL),de
gdw_resume:
                ld      a,1
                ld      (GFX_DRESUME),a
                jr      gdw_call
gdw_finish:
                pop     hl
                ld      a,(GFX_RES)
                or      a
                jp      nz,raise_error      ; the tenant's ERR code
                jp      exec_stmt

; --- gdw_hand_string: the just-evaluated string (STRPTR) -> GFX_DVAL/GFX_DVLEN.
; The tenant reads the body in place: a later eval here only looks a variable
; up and allocates nothing, so the body cannot move.
; Evidence: scratchpad/drawalloc_probe.out.
gdw_hand_string:
                ld      hl,(STRPTR)         ; the [len][ptr] descriptor
                ld      a,(hl)
                ld      (GFX_DVLEN),a
                call    pu_deref_body       ; HL = body address (A preserved)
                ld      (GFX_DVAL),hl
                ret
    ENDIF

; ===========================================================================
; G7 -- SPRITES: SPRITE$(n)= / SPRITE$(n) / PUT SPRITE / SPRITE ON|OFF|STOP
; docs/spec-basic-graphics-g7.md. The resident half only evaluates (eval, the
; string heap and the token cursor are page-1 resident). Every decision after
; the values -- entry size and address, domain checks, early-clock rule, x4
; pattern scaling, the merge that keeps the byte already in the entry for an
; omitted argument -- is the page-0 tenant's (sub/graphics.asm, GFX_OP = 7/8/9).
;
; Every rule is a black-box measurement (scratchpad/g7_sprite_notes.md), never a
; disassembly.
; ===========================================================================
; --- gfx_syntax: a trappable Syntax error (ERR 2) ---
; Not `jp stmt_error`: that prints and aborts the RUN, so `ON ERROR GOTO` never sees
; it; the reference raises a trappable ERR 2 for every malformed sprite statement.
; gfx_syntax = pl_syntax (play.asm); its equ is in basic/aliases-early.inc.
; It lives outside `IF G7_RESIDENT` because the G8 block uses it too (interp.asm's
; ex_letkw refuses `LET VDP(0)=` / `LET BASE(0)=` with it); an equ emits no bytes.

    IF G7_RESIDENT

; --- ex_sprite: the statement forms that start with the SPRITE token ---
; `SPRITE$(n) = <string$>` (the pattern write) and `SPRITE ON|OFF|STOP`, which
; arm the sprite trap when TRAPS_T4 is built and are accepted no-ops otherwise;
; all are legal in every mode, SCREEN 0 included. A bare `SPRITE` is ERR 2.
ex_sprite:
                inc     hl                  ; past the SPRITE token
                ld      a,(hl)
                cp      '$'                 ; the `$` is separate ASCII (crunch pin)
                jr      z,spr_assign
                call    skip_spaces
    IF TRAPS_T4
                ; Shared decode (basic/program.asm onoff_decode), built only with TRAPS_T4
                ; (spec-basic-missing-class S-MC-5);
                ; the ELSE arm decodes inline.
                call    onoff_decode        ; A = ZTS_OFF / ZTS_ON / ZTS_STOP
                jp      nc,gfx_syntax       ; bare SPRITE -> ERR 2
spr_set:
                ; No edge-shadow seed: SPRITE is a level sampled per frame (sprtrap.asm), so a
                ; collision already present when `SPRITE ON` runs fires (docs/spec-traps-t4-sprite.md §1.3). `SPRITE STOP` is a
                ; plain suspend: it does not latch, and a collision during the suspension
                ; is forgotten.
                inc     hl                  ; consume the ON/OFF/STOP sub-keyword
                push    hl                  ; guard the exec-continue ptr across set_state
                ld      hl,ZTRAP+ZTI_SPRITE*ZTRAP_ENTSZ
                ; Shared tail: set a trap state and resume. Its canonical is in
                ; basic/program.asm, not here: this arm is under IF G7_RESIDENT + IF TRAPS_T4,
                ; while program.asm's STOP arm is always assembled.
                jp      trap_state_done
    ELSE
                cp      ON_TOKEN
                jr      z,spr_on
                cp      OFF_TOKEN
                jr      z,spr_off
                cp      STOP_TOKEN
                jp      nz,gfx_syntax       ; bare SPRITE -> ERR 2
spr_on:
spr_off:
                jp      ex_sep              ; accepted no-op (trap not built)
    ENDIF

; --- SPRITE$(n) = <string$> ------------------------------------------------
; Writing needs a graphics mode (SCREEN 0 -> ERR 5) although reading does not.
; The tenant does the copy: short strings zero-pad, long ones truncate.
spr_assign:
                inc     hl                  ; past the '$'
                ld      a,(SCRMOD)
                or      a
                jp      z,gfx_err5          ; SPRITE$= in SCREEN 0 -> ERR 5
                call    spr_parse_index     ; GFX_SN = n; HL past ')'
                call    skip_eq             ; skip_spaces + cp EQ_TOKEN
                jp      nz,gfx_syntax       ; `SPRITE$(0)` with no `=` -> ERR 2
                call    str_eval_next       ; past `=` and spaces (both references); STRPTR -> [len][ptr]
                                            ; CF=1 iff a string
                jp      nc,gfx_typeerr      ; SPRITE$(0)=5 -> ERR 13
                call    check_expr_errors
                push    hl                  ; guard the statement cursor
                ld      hl,(STRPTR)         ; the [len][ptr] descriptor; the tenant
                ld      (GFX_SDESC),hl      ; dereferences it (bodies live in page-3 RAM)
                ld      a,7                 ; GFX_OP = 7 -> tenant pattern write
                ; Shared tail: run the sprite tenant and resume. The caller sets A to the op;
                ; one saved cursor must be on top of the stack, which pop_exec takes.
spr_stmt_done:
                call    spr_tenant
                jp      pop_exec            ; pop hl + exec_stmt

; --- ev_f_sprite: SPRITE$(n) as a string FACTOR -----------------------------
; Reached from str_eval_one (basic/strvar.asm) with HL ON the SPRITE token. The
; result is EXACTLY the entry size the tenant reports -- never the length that was
; assigned (§3). Legal in every screen mode, SCREEN 0 included.
ev_f_sprite:
                inc     hl                  ; past the SPRITE token
                ld      a,(hl)
                cp      '$'
                jp      nz,str_eval_no      ; not SPRITE$ -> not a string operand
                inc     hl
                call    spr_parse_index     ; GFX_SN = n; HL past ')'
                push    hl                  ; guard the cursor across the read
                ld      a,8                 ; GFX_OP = 8 -> tenant pattern read
                call    spr_tenant
                ld      a,(GFX_VLEN)
                call    str_temp_alloc      ; HL = temp descriptor, DE = body (0 = failed)
                ld      (STRPTR),hl
                ld      a,d
                or      e
                jr      z,spr_rd_done       ; allocation failed -> the empty temp stands
                ld      hl,GFX_VBUF
                ld      a,(GFX_VLEN)
                ld      c,a
                ld      b,0
                ldir
spr_rd_done:
                jp      sfi_done            ; pop hl, then str_eval_ok

; --- spr_parse_index: "(n)" -> GFX_SN, HL past ')' -------------------------
; n is an ordinary numeric expression (ERR 6 beyond int16, inside gfx_eval_int16);
; its 0..255 domain is the tenant's check, so the ERR 5 comes back through
; spr_tenant like every other sprite domain error. Clobbers A, DE.
spr_parse_index:
                call    g8_open_paren       ; DE = n, HL past ')' (same grammar as VDP(n)/BASE(n))
                ld      (GFX_SN),de
                ret

    ENDIF   ; G7_RESIDENT -- reopened after spr_tenant below

; --- spr_tenant: run one sprite tenant op (A = GFX_OP) and raise its error --
; The sprite ops carry no colour, so this leaves GFX_C alone (sprites do not touch
; the shared graphics attribute; the tenant's ATRBYT stamp skips ops 7/8/9).
; Clobbers A, IX. Also called by the G8 block (g8_run), so it is assembled outside
; IF G7_RESIDENT; nothing falls into or out of this label.
spr_tenant:
                ld      (GFX_OP),a
                xor     a
                ld      (GFX_RES),a         ; 0 = no error; the tenant sets 5 on a domain miss
                call    gfx_tenant  ; CF=1 iff the sub-ROM is absent; clobbers all
                                            ; (every caller guards its own cursor)
                jp      c,gfx_absent        ; defensive
                ld      a,(GFX_RES)
                or      a
                ret     z
                jp      raise_error         ; the tenant's ERR code

    IF G7_RESIDENT

; --- ex_put_sprite: PUT SPRITE p[,(x,y)|STEP(dx,dy)][,c][,n] ---------------
; Reached from ex_put (basic/field.asm) with HL ON the SPRITE token. Parses into
; the parameter block with a "given" flag per optional argument, then ONE tenant
; call does the merge. Coordinates go over raw (unwrapped, possibly negative): the
; tenant applies the mod-256 store and the early-clock rule, and the work area
; keeps the raw value.
ex_put_sprite:
                inc     hl                  ; past the SPRITE token
                ld      a,(SCRMOD)
                or      a
                jp      z,gfx_err5          ; PUT SPRITE in SCREEN 0 -> ERR 5
                xor     a
                ld      (GFX_SFLAGS),a
                call    gfx_eval_int16      ; DE = plane (domain checked by the tenant)
                ld      (GFX_SN),de
                call    skip_comma
                jp      nz,gfx_syntax       ; `PUT SPRITE 0` -> ERR 2
                rst    $10     
                cp      '('
                jr      z,pspr_coords
                cp      STEP_TOKEN
                jr      z,pspr_coords
                cp      ','
                jr      z,pspr_optional     ; `PUT SPRITE p,,c,n` keeps BOTH coordinates
                jp      gfx_syntax          ; `PUT SPRITE 0,` -> ERR 2
pspr_coords:
                call    parse_coord         ; BC = x, DE = y (int16, STEP resolved)
                ld      (GXPOS),bc          ; the work area takes the raw coordinate
                ld      (GRPACX),bc
                ld      (GYPOS),de
                ld      (GRPACY),de         ; the tenant reads GXPOS/GYPOS as its coordinates
                ld      a,1                 ; bit 0 = coordinates given
                ld      (GFX_SFLAGS),a
                call    skip_comma
                jr      nz,pspr_go
pspr_optional:
                rst    $10                ; past the ',' before the colour
                cp      ','
                jr      z,pspr_pattern      ; colour omitted -> keep the entry's colour
                call    gfx_eval_int16      ; DE = colour (domain checked by the tenant)
                ld      (GFX_SC),de
                ld      a,(GFX_SFLAGS)
                or      $02                 ; bit 1 = colour given
                ld      (GFX_SFLAGS),a
                call    skip_comma
                jr      nz,pspr_go
pspr_pattern:
                inc     hl                  ; past the ',' before the pattern number
                call    gfx_eval_int16      ; DE = pattern number
                ld      (GFX_SPATN),de
                ld      a,(GFX_SFLAGS)
                or      $04                 ; bit 2 = pattern given
                ld      (GFX_SFLAGS),a
                ; No trailing-token check here: a complete `PUT SPRITE p,(x,y),c,n` places the
                ; sprite, then exec_stmt's boundary guard rejects any leftover token (`,`,
                ; `,X`, `,:`) as ERR 2, after the placement as the references do. pspr_go
                ; guards HL across the tenant and `jp exec_stmt`s, so the cursor lands on the
                ; leftover token. The incomplete-argument sites in ex_put_sprite
                ; (`PUT SPRITE 0`, `0,`) raise before the placement (docs/spec-basic-sprite5.md).
pspr_go:
                push    hl
                ld      a,9                 ; GFX_OP = 9 -> tenant attribute merge
                jp      spr_stmt_done       ; shared tenant-and-resume tail

    ENDIF


    IF G8_RESIDENT
; =============================================================================
; G8 -- VDP(n) / BASE(n): the VDP-register and table-base pseudo-arrays.
; docs/spec-basic-graphics-g8.md. The reads are wholly resident: both are plain
; work-area fetches (RG0SAV.. and BASETAB), so marshalling them into the tenant
; would cost more than it saves. The writes marshal to the tenant (GFX_OP 13/14),
; which owns the ports, the domain checks and the register programming.
; BASETAB is maintained per mode by the C-BIOS runtime, so BASE(n) just reads it.

; --- ev_f_vdp / ev_f_base: the function forms (expr.asm dispatch, IX cursor) --
; One body for both: they differ only in the index limit and in whether the
; result is a byte from the register mirrors or a word from the table. Returns
; DE = value with FACTYP int, the ERR/ERL single-token pattern. The expression
; evaluator runs on HL, so this switches cursors the way ev_f_point does.
ev_f_vdp:
                ld      a,9                 ; VDP(n): n in 0..8
                jr      g8_fn
ev_f_base:
                ld      a,20                ; BASE(n): n in 0..19
g8_fn:
                ld      (GFX_G8V),a         ; park the limit in RAM, not a register:
                                            ; eval clobbers BC on its float path (a
                                            ; fractional index like VDP(1.7) would give a bogus ERR 5)
                inc     ix                  ; past the VDP / BASE token
                push    ix
                pop     hl
                call    g8_open_paren       ; DE = n, HL past ')'
                push    hl
                pop     ix
                ; The "index must be a byte" test is gfx_chk_dom with an empty mask (`and 0 /
                ; or d`); the value comes back in A. The limit stays addressed because
                ; GFX_G8V is read twice: as the ceiling, then to tell BASE from VDP.
                xor     a                   ; the 0..255 domain: only D must be 0
                call    gfx_chk_dom         ; A = E; ERR 5 if the index is not a byte
                ld      hl,GFX_G8V
                cp      (hl)
                jp      nc,gfx_err5         ; index outside its domain -> ERR 5
                ld      a,(hl)
                cp      20
                ld      hl,RG0SAV           ; RG0SAV..+7 = register mirrors, +8 = STATFL (VDP(8))
                jr      nz,g8_fn_byte
                ex      de,hl
                add     hl,hl               ; BASE: the word at BASETAB + 2n
                ld      de,BASETAB
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                jr      g8_int_result
g8_fn_byte:
                add     hl,de
                ld      e,(hl)
                ld      d,0
; Entered by fallthrough from the code above, so this jp stays in place.
g8_int_result:
                jp      evsgn_settype

    ENDIF   ; G8_RESIDENT -- reopened after g8_num_operand below

; --- g8_open_paren: HL at "(<expr>)" -> DE = value, HL past the ')' --------
; Shared by the function forms above, the assignment forms below and
; spr_parse_index (`SPRITE$(n)` and `VDP(n)` are the same grammar), so it is
; assembled when either G7 or G8 is built.
g8_open_paren:
                call    skip_spaces
                cp      '('
                jp      nz,gfx_syntax
                inc     hl
                call    g8_num_operand      ; DE = n (ERR 13 on a string, ERR 6 > int16)
; close_paren = skip_spaces / cp ')' / jp nz,ERR 2 / inc hl; also called by pc_
; (graphics) and exp_pos_arg (print). raise_error resets SP, so raising one frame
; deeper is the same raise.
close_paren:
                call    skip_spaces
                cp      ')'
                jp      nz,gfx_syntax
                inc     hl
                ret

; --- g8_num_operand: eval a NUMERIC operand, ERR 13 on a string -----------
; `VDP("A")=1` / `VDP(0)="A"` / `BASE(0)="A"` are Type mismatch on the references;
; gfx_eval_int16 alone would silently take the string's numeric residue.
; str_eval_one is the detector ex_paint uses (CF=1 = string operand, HL past it;
; CF=0 leaves HL for eval).
g8_num_operand:
                call    str_eval_one
                jp      c,gfx_typeerr
                jp      gfx_eval_int16      ; tail call: its ret serves ours

    IF G8_RESIDENT

; --- ex_vdp_assign / ex_base_assign: the STATEMENT forms -------------------
; A statement whose first token is VDP/BASE is the assignment (spec §2), so these
; hang off interp.asm's dispatch rather than ex_let. `LET VDP(0)=2` is ERR 2 on the
; reference and falls out for free: ex_letkw only accepts a variable name.
ex_vdp_assign:
                ld      a,13                ; GFX_OP = 13 -> tenant VDP register write
                jr      g8_assign
ex_base_assign:
                ld      a,14                ; GFX_OP = 14 -> tenant BASE write + reprogram
g8_assign:
                push    af                  ; [OP] on the STACK, not in GFX_OP: the index and value
                                            ; are full expressions, and POINT (op 2) / SPRITE$ (op 8) write
                                            ; GFX_OP while they evaluate (`VDP(7)=POINT(0,0)` would run
                                            ; POINT again). An error below exits through raise_error, which
                                            ; unwinds SP, so the push is never stranded.
                                            ; Evidence: scratchpad/g8opclob_probe.out.
                inc     hl                  ; past the VDP / BASE token
                call    g8_open_paren       ; DE = n, HL past ')'
                ld      (GFX_G8N),de
                call    skip_eq             ; skip_spaces + cp EQ_TOKEN
                jp      nz,gfx_syntax       ; `VDP(0)` alone / `VDP(0),1` -> ERR 2
                rst    $10                  ; past '='; Z iff end of line or ':'
                jr      z,g8_missing        ; `VDP(0)=` / `VDP(0)=:` -> ERR 24
                call    g8_num_operand      ; DE = value (ERR 13 on a string)
                ld      (GFX_G8V),de
                call    skipsp_test
                jr      z,g8_run
                cp      ':'
                jp      nz,gfx_syntax       ; `VDP(0)=1,2` -> a trappable ERR 2, not
g8_run:                                     ; exec_stmt's run-aborting stmt_error
                pop     af                  ; A = OP, now that nothing else can write GFX_OP
                push    hl                  ; keep the cursor across the tenant call
                ; Not `jp spr_stmt_done`: that tail is under IF G7_RESIDENT and this arm
                ; under IF G8_RESIDENT, and the two switches are independent.
                call    spr_tenant          ; GFX_OP := A, then the tenant
                jp      pop_exec            ; pop hl + exec_stmt
g8_missing:
                ld      a,24                ; Missing operand
                jp      raise_error
    ENDIF
