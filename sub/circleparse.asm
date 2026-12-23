; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; circleparse.asm -- the CIRCLE grammar walk and angle/aspect float math
; ===========================================================================
; A page-1 sub-ROM tenant (SUBROM_IDX_CIRCLEPARSE) run as an eval-bounce
; co-routine (docs/spec-circle-coroutine-space.md). Main page 1 is switched
; out, so the tenant reads the program token stream from RAM, inlines
; skip_spaces, and requests each value from the resident `ex_circle` servicer
; through GFX_DREQ. The angle/aspect float math lives here (a page-1 tenant
; reaches the low-region float pack, as fp_sqrt does).
;
; Protocol (as DRAW's gfx_draw_op, docs section 3):
;   GFX_DPTR    shared token cursor (RAM); the resident seeds and advances it.
;   GFX_DRESUME 0 = fresh parse, 1 = resuming after a resolved request.
;   GFX_CPHASE  which arg was last requested (P_*), so resume lands correctly.
;   GFX_DREQ    tenant->resident: 0 = done; 1 = parse centre; 2 = eval int16;
;               3 = eval float -> DAC, a double.
;   GFX_DVAL    resident->tenant: the int16 value (DREQ 2). DAC holds DREQ 3.
;   GFX_RES     tenant->resident: 0 = ok, else the ERR code to raise (2/5/24).
; One subrom_call per PRESENT arg. The resident does the GFX_OP=4 geometry
; draw once GFX_DREQ comes back 0.
;
; Clean-room: the grammar and float glue are our own code; no disassembly was
; used. The CIRCLE language is the public MSX-BASIC reference.

P_CENTER        equ     0
P_R             equ     1
P_C             equ     2
P_START         equ     3
P_END           equ     4
P_ASPECT        equ     5

; --- circleparse_tenant: the co-routine entry (sub_p1_table index 19) --------
circleparse_tenant:
                ; Page-1 tenant: the interrupt's work is the BIOS's own, in
                ; page 0, so the angle arithmetic runs with interrupts enabled. No I/O here; only GFX_* work cells,
                ; which the ISR does not read. Trampoline contract: EI after
                ; entry, DI before ret.
                ei
                call    cpt_body
                di
                ret
cpt_body:
                ld      a,(GFX_DRESUME)
                or      a
                jr      nz,cpt_resume
                ; fresh parse: clear the error slot (A = 0 here), request the
                ; centre (x,y)
                ld      (GFX_RES),a
                ld      bc,1*256+P_CENTER   ; DREQ 1 = parse_coord
                jp      cpt_req

cpt_resume:
                ld      a,(GFX_CPHASE)
                or      a                   ; P_CENTER .. P_ASPECT are 0..5
                jr      z,cpt_after_center
                dec     a
                jr      z,cpt_after_r
                dec     a
                jr      z,cpt_after_c
                dec     a
                jr      z,cpt_after_start
                dec     a
                jr      z,cpt_after_end
                jp      cpt_after_aspect    ; P_ASPECT

; --- after the centre: the mandatory ",r" then request r -------------------
cpt_after_center:
                call    cpt_skipsp
                cp      ','                 ; the ",r" comma is mandatory
                jp      nz,cpt_err2
                call    cpt_advance         ; consume ','
                ld      bc,2*256+P_R        ; DREQ 2 = eval int16
                jr      cpt_req

; --- after r: r>=0 check, defaults, then the optional ",c" -----------------
; The radius domain is 0..32767, not 0..255. Enforcement is one test and one
; mask: the upper bound is ERR 6 past int16 from gfx_eval_int16 (resident),
; and the sign is the `res 7,h` below (r AND &H7FFF). `CIRCLE(128,96),1000`
; is accepted on both references (docs/circdom-msx1-characterization.md
; section 4). Cite this pair for the radius domain.
; A negative radius is not an error: the VG-8020 drops the sign bit. -1 and -5
; draw as long as 32767 does (nothing on screen), -32768 is radius 0 (one
; dot), and 65535 / -32769 / 70000 are Overflow.
; Evidence: evidence/circneg_run.out.
cpt_after_r:
                ld      hl,(GFX_DVAL)       ; r
                res     7,h                 ; the sign bit dropped, as on the VG-8020
                ld      (GFX_R),hl
                call    cpt_defaults
                call    cpt_comma           ; no optional fields -> draw
; The four `cpt_at_*` labels are reached only after a comma has been consumed,
; so a statement that ends at one of them has a dangling comma, not an omitted
; argument: Missing operand (ERR 24) on both references, at all four slots, on
; both the end-of-line and the `:` arm (docs/spec-basic-circmiss.md section 3).
; An omitted slot between commas is legal: the `cp ','` arm one line below each
; label carries it, and `CIRCLE(50,50),20,,0.1,6.2` still draws.
; The rule stops at the end of the list: a comma after a COMPLETE argument
; list is Syntax error (ERR 2), not 24. Where the ERR 2 is raised differs:
;   cpt_at_aspect (`...,6.2,,`): the aspect slot is itself empty, so the
;     reference raises before drawing. Its cpt_err2 stays.
;   cpt_asp_done  (`...,6.2,1,`): the list is complete (aspect present), so
;     the reference draws, then raises. The leftover comma is left to the
;     resident's cp_done boundary (draw-then-raise, as SWAP/PAINT/SPRITE;
;     docs/spec-basic-circle-restructure.md).
cpt_at_c:
                call    cpt_skipsp
                cp      ','
                jr      z,cpt_start_intro   ; c omitted; this comma also intros start
                ld      bc,2*256+P_C        ; DREQ 2
                jr      cpt_req_chk

; --- after c: 0..15 range check, then the optional ",start" ----------------
cpt_after_c:
                ld      hl,(GFX_DVAL)       ; c
                ld      a,h
                or      a
                jr      nz,cpt_err5         ; c<0 or >255 -> ERR 5
                ld      a,l
                cp      16
                jr      nc,cpt_err5         ; >15 -> ERR 5
                ld      (GFX_C),a
cpt_start_intro:
                call    cpt_comma           ; the comma introducing start, or draw
                call    cpt_angle_defaults
cpt_at_start:
                call    cpt_skipsp
                cp      ','
                jr      z,cpt_start_empty   ; start empty; comma intros end
                ld      bc,3*256+P_START    ; DREQ 3 = eval float -> DAC
                jr      cpt_req_chk

; --- after start angle: boundary prep, then the optional ",end" ------------
cpt_after_start:
                ld      bc,GFX_SNEG
                ld      de,GFX_SOCT
                call    cpt_angle_from_dac
cpt_start_empty:
                call    cpt_comma
cpt_at_end:
                call    cpt_skipsp
                cp      ','
                jr      z,cpt_end_empty     ; end empty; comma intros aspect
                ld      bc,3*256+P_END
                jr      cpt_req_chk

; --- after end angle: boundary prep, then the optional ",aspect" -----------
cpt_after_end:
                ld      bc,GFX_ENEG
                ld      de,GFX_EOCT
                call    cpt_angle_from_dac
cpt_end_empty:
                call    cpt_comma
cpt_at_aspect:
                call    cpt_skipsp
                cp      ','
                jr      z,cpt_err2          ; too many args -> Syntax error
                ld      bc,3*256+P_ASPECT
cpt_req_chk:                                ; the four cpt_at_* slots: A = the byte
                or      a                   ; after a consumed comma; end of
                jr      z,cpt_err24         ; statement here is a dangling
                cp      COLON               ; comma -> Missing operand
                jr      z,cpt_err24
cpt_req:                                    ; request: C = the phase, B = the DREQ
                ld      a,c
                ld      (GFX_CPHASE),a
                ld      a,b
                ld      (GFX_DREQ),a
                ret

; cpt_finish / cpt_err24 / cpt_err5 / cpt_err2: return control to the resident
; servicer. DREQ 0 = done; GFX_RES carries the ERR code (0 = ok). The
; resident's cp_done raises it before the GFX_OP=4 draw, so a raising exit
; never draws, as on both references. Clobbers A.
cpt_err24:
                ld      a,24
                ld      (GFX_RES),a
                jr      cpt_finish
cpt_err5:
                ld      a,5
                ld      (GFX_RES),a
                jr      cpt_finish
cpt_err2:
                ld      a,2
                ld      (GFX_RES),a
cpt_finish:
                xor     a
                ld      (GFX_DREQ),a
                ret

; --- after aspect: the aspect float math, then finish ----------------------
cpt_after_aspect:
                ld      a,(DAC)             ; the aspect, a double
                or      a
                jp      m,cpt_err5          ; aspect < 0 -> ERR 5
                cp      65
                ld      a,0
                jr      c,cpt_asp_go        ; aspect < 1
                ; aspect >= 1: y-major; minor_ratio = 1/aspect
                call    dac_to_arg
                call    one_to_dac
                call    fp_div
                ld      a,1
cpt_asp_go:
                ld      (GFX_ASPMAJ),a
                ; S := TRUNC(minor_ratio*256). The reference truncates, it does not
                ; round (docs/circdom-msx1-characterization.md section 5, measured at
                ; CIRCLE(128,96),r from the minor half-axis in the pattern plane):
                ;
                ;   aspect  aspect*256  floor  round  VG-8020
                ;     .3       76.80      76     77     76
                ;     .55     140.80     140    141    140
                ;     .1       25.60      25     26     25     (r=255)
                ;     .7      179.20     179    179    179     floor == round
                ;     .25      64.00      64     64     64     floor == round
                ld      de,256
                call    cpt_mul_trunc
                ld      (GFX_ASPS),de
cpt_asp_done:
                call    cpt_skipsp
                ; A trailing comma after a complete argument list (aspect
                ; present) is not a tenant error: the reference draws the
                ; circle, then raises Syntax error. Report success (GFX_RES
                ; stays 0) and leave GFX_DPTR on the comma; the resident's
                ; cp_done draws and its statement boundary raises ERR 2
                ; (trappable, after the draw). Other trailing junk also falls
                ; to cpt_finish.
                jr      cpt_finish

; ===========================================================================
; helpers
; ===========================================================================

; cpt_skipsp: load HL from GFX_DPTR, skip spaces, store back, return A = (HL).
; The cursor persists (skipping insignificant spaces is idempotent). Clobbers A,HL.
cpt_skipsp:
                ld      hl,(GFX_DPTR)
css_lp:
                ld      a,(hl)
                cp      ' '
                jr      nz,css_done
                inc     hl
                jr      css_lp
css_done:
                ld      (GFX_DPTR),hl
                ret

; cpt_comma: consume the `,` at the cursor (falls into cpt_advance) -- or, on
; anything else, leave the whole segment through cpt_finish (drops the caller's
; return, as cpt_angle_from_dac's refusal does). Clobbers A, HL.
cpt_comma:
                call    cpt_skipsp
                cp      ','
                jr      z,cpt_advance
                pop     hl
                jr      cpt_finish
; cpt_advance: consume one token byte (HL=GFX_DPTR, inc, store). Clobbers HL.
cpt_advance:
                ld      hl,(GFX_DPTR)
                inc     hl
                ld      (GFX_DPTR),hl
                ret

; cpt_defaults: the defaults for the optional fields.
cpt_defaults:
                ld      a,(FORCLR)
                and     $0F
                ld      (GFX_C),a
                ld      hl,256
                ld      (GFX_ASPS),hl
                ld      h,l                 ; HL = 0
                ld      (GFX_ASPMAJ),hl     ; ASPMAJ, ARCF (BUFTX+11, +12)
                ld      (GFX_SNEG),hl       ; SNEG, ENEG   (BUFTX+13, +14)
                ret

; cpt_angle_defaults: (oct,u14)=(0,0) for both boundaries. The all-zero record
; is angle 0's marshalling, the same boundary an omitted end (2*pi) yields by
; periodicity.
cpt_angle_defaults:
                xor     a
                ld      hl,GFX_SOCT
                ld      b,8                 ; SOCT..EU14, two 4-byte records
cad_lp:
                ld      (hl),a
                inc     hl
                djnz    cad_lp
                ret

; cpt_angle_from_dac: handle a given angle, DAC (a double). IN: BC=neg-flag cell
; (GFX_SNEG/ENEG), DE=dest record base (GFX_SOCT/EOCT).
; Sets the neg flag, forces |angle|, fills the boundary record, ARCF:=1.
cpt_angle_from_dac:
                push    de                  ; [dest record]
                ld      hl,DAC
                ld      a,(hl)
                and     $80
                ld      (bc),a              ; negative -> a spoke is drawn later
                res     7,(hl)              ; |angle|
                ; An arc angle whose magnitude reaches 6.283245 is Illegal
                ; function call on the VG-8020, start or end alike. Measured
                ; by bisection: 6.2832449# draws, 6.283245# refuses; in single
                ; precision 6.28324 draws and 6.28325 refuses. That is not
                ; 2*pi in any precision, so the rule is the measured boundary.
                ld      hl,cpt_angmax
                call    ld_arg
                call    fp_cmp              ; A = 1 (<) / 2 (=) / 4 (>); DAC is kept
                pop     hl                  ; HL = the dest record
                dec     a
                jr      z,cpt_ang_ok        ; |angle| < 6.283245
                pop     hl                  ; drop our caller's return: the refusal
                jp      cpt_err5            ; leaves the whole segment (GFX_RES = 5)
cpt_ang_ok:
                call    cpt_boundary_prep
                ld      a,1
                ld      (GFX_ARCF),a        ; actually GIVEN -> arc mode
                ret

; cpt_angmax: the smallest arc-angle magnitude refused, 6.283245.
cpt_angmax:     db      $41,$62,$83,$24,$50,0,0,0

; cpt_mul_trunc: DAC := DAC * DE (unsigned), DE := its integer part.
cpt_mul_trunc:
                ld      hl,ARG
                xor     a
                call    dbl_uint
                call    fp_mul
                jp      flt_to_int16

; cpt_boundary_prep: |angle| (DAC) -> (oct_raw, u14) record at HL.
; The reference's arc boundary is the octant loop's step index distributed
; linearly over the in-octant angle, evaluated in single precision
; (docs/arcmask-msx1-characterization.md section 5.5; matched 53 of 54
; reference planes). Steps:
;   P1  round to 6 significant digits, half-up. Load-bearing: the
;       reference keeps the axis point because to 6 digits 1.5707963 is pi/2.
;   P2  q = theta6 * (4/pi)
;   P3  oct_raw = trunc(q), in DE
;   P4  f = q - oct_raw
;   P5  u14 = trunc(f * 16384)           0..16383
; The quadrant signs are implicit in the octant index.
cpt_boundary_prep:
                push    hl
                call    fac_to_sng_dbl
                ld      hl,GFX_K_4PI
                call    mul_k
                call    flt_to_int16        ; DE = oct_raw
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                push    hl
                ld      hl,ARG
                call    dbl_int
                call    fp_sub              ; f
                ld      de,16384
                call    cpt_mul_trunc
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
fac_to_sng_dbl:                             ; DAC rounded to a single, as a double
                call    dac_sng             ; FACTYP := 4
                jp      dac_dbl

GFX_K_4PI:      db      $41,$12,$73,$23,$95,$44,$73,$51  ; 4/pi
