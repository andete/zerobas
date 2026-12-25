; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; graphics.asm — the graphics engine, a page-0 sub-ROM tenant
; (SUBROM_IDX_GRAPHICS). graphics_tenant dispatches on GFX_OP: 0 the
; VDP-latch self-test (graphics_selftest), 5 PAINT (gfx_paint_op), 6 DRAW (gfx_draw_op, the
; macro-language interpreter), 7-12 the sprite pattern and attribute work
; (gfx_spr_*), 13 VDP(n)= (gfx_vdp_wr) and 14 BASE(n)= (gfx_base_wr). Below the
; dispatcher sit the VDP-access floor (gfx_vram_wr / gfx_vram_rd, the pixel
; address routines gfx_calc_addr for SCREEN 2 and gfx_calc_addr_mc for SCREEN 3)
; and the shared arithmetic and clamp helpers. The resident halves in basic/
; evaluate the arguments and call in through subrom_call.
;
; The tenant runs under the RAM interrupt trampoline (basic/subromcall.asm), so
; it may EI and keep H.TIMI/JIFFY serviced during a long draw; music keeps
; playing (docs/spec-basic-graphics.md §2). The BIOS is paged out here, so there is no
; CALSLT WRTVRM: VDP access is direct port I/O.
;
; Reading the VDP status port ($99), which the frame ISR does every VBLANK,
; resets the address latch flip-flop. A VBLANK between the two $99 address
; writes would turn the second byte into a fresh first byte and send the data
; to the wrong cell. gfx_vram_wr/rd therefore do address setup and data
; transfer as one di-guarded unit; the compute between byte accesses stays
; interruptible.
;
; Clean-room: own design from the public TMS9918A hardware contract (see
; basic/PROVENANCE.md); no reference-ROM disassembly.

; --- self-test VRAM window ---
; Unused by the display in both SCREEN 0 and SCREEN 1 (name, pattern, font,
; colour tables and cursor/sprite paths all sit below $2000), so a mismatch can
; only come from the latch race, never from a legitimate ISR VRAM write.
GFX_ST_BASE     equ     $2000
GFX_ST_END      equ     $4000       ; one past the last cell (8 KB pass)

; ===========================================================================
; graphics_tenant — selector-dispatched on GFX_OP; entered under DI by CALSLT.
; The short pixel ops (1/2) use the lean gfx_rd_raw/gfx_wr_raw with no
; per-access di/ei. Only the long self-test EIs, and it uses the di-guarded
; gfx_vram_wr/rd.
; ===========================================================================
graphics_tenant:
                ld      a,(GFX_OP)
                ; --- stamp the shared graphics attribute: every statement that
                ; resolves a colour leaves it in GFX_C, so one copy here covers
                ; PSET/PRESET/LINE/CIRCLE/PAINT. Not stamped: op 0 (floor probe),
                ; POINT (op 2, GFX_C is stale), DRAW (op 6, reads ATRBYT and writes
                ; it only on `C n`), and ops 7 and up (sprites carry a per-sprite
                ; colour that is not ATRBYT).
                cp      2
                jr      z,gt_nostamp
                cp      6
                jr      z,gt_nostamp
                cp      7                   ; ops 7 and up: no stamp
                jr      nc,gt_nostamp
                or      a
                jr      z,gt_nostamp
                push    af
                ld      a,(GFX_C)
                ld      (ATRBYT),a
                pop     af
gt_nostamp:
                sub     5                   ; 1 to 4 are free
                jp      z,gfx_paint_op      ; GFX_OP == 5 (PAINT)
                dec     a
                jp      z,gfx_draw_op       ; GFX_OP == 6 (DRAW)
                sub     3
                jp      z,gfx_spr_attr      ; GFX_OP == 9 (PUT SPRITE attribute merge)
                dec     a
                jp      z,gfx_spr_xsave     ; GFX_OP == 10 (snapshot the attribute x bytes)
                dec     a
                jp      z,gfx_spr_xrest     ; GFX_OP == 11 (restore them after CHGMOD)
                dec     a
                jp      z,gfx_spr_size_apply ; GFX_OP == 12 (apply SCREEN's sprite size)
                dec     a
                jp      z,gfx_vdp_wr        ; GFX_OP == 13 (VDP(n) = v)
                dec     a
                jp      z,gfx_base_wr       ; GFX_OP == 14 (BASE(n) = v)
                ; GFX_OP == 0 (or any other value) falls through to
                ; graphics_selftest.

; ===========================================================================
; graphics_selftest — GFX_OP=0, the interrupt-under-draw gate body. Entered
; under DI by CALSLT. Checks two things in one run:
;   * interrupts are serviced while drawing under EI -> JIFFY delta >= 1
;   * the di-guarded latch keeps every VRAM access correct under them -> a full
;     write-then-read-back of the 8 KB block has zero mismatches.
; Writes f(addr) = low(addr) XOR high(addr) to every cell, then reads every cell
; back and counts cells != f(addr). Both passes run with interrupts live (~8
; VBLANKs). Built with GFX_UNGUARDED=1 the guard is stripped and BAD > 0, which
; shows the test can fail.
; Results: GFX_DJ = JIFFY delta, GFX_BAD = mismatch count.
; ===========================================================================
graphics_selftest:
                ld      a,(JIFFY)           ; snapshot the frame counter (low byte)
                ld      (GFX_DJ),a          ; GFX_DJ temporarily holds J0
                ei                          ; interrupts ON: the ISR now reads $99 each VBLANK
                ; --- write pass: f(addr) to every cell in the window ---
                ld      hl,GFX_ST_BASE
                ld      de,GFX_ST_END
gst_wr:
                ld      a,l
                xor     h                   ; A = f(addr) = low XOR high
                ld      c,a
                call    gfx_vram_wr         ; VRAM[HL] = C (di-guarded); HL/DE preserved
                inc     hl
                ld      a,h
                cp      d
                jr      nz,gst_wr
                ld      a,l
                cp      e
                jr      nz,gst_wr
                ; --- read-back pass: count cells that do NOT hold f(addr) ---
                ld      hl,GFX_ST_BASE
                ld      de,GFX_ST_END
                ld      b,0                 ; B = mismatch count (saturating)
gst_rd:
                call    gfx_vram_rd         ; A = VRAM[HL] (di-guarded); HL/DE/B preserved
                ld      c,a                 ; C = value read back
                ld      a,l
                xor     h                   ; A = expected f(addr)
                cp      c
                jr      z,gst_rd_next
                inc     b                   ; mismatch
                jr      nz,gst_rd_next
                dec     b                   ; saturate at 255 (never wraps to a false 0)
gst_rd_next:
                inc     hl
                ld      a,h
                cp      d
                jr      nz,gst_rd
                ld      a,l
                cp      e
                jr      nz,gst_rd
                di                          ; leave the EI region cleanly before returning
                ld      a,b
                ld      (GFX_BAD),a         ; publish the mismatch count
                ld      a,(JIFFY)           ; JIFFY after
                ld      hl,GFX_DJ
                sub     (hl)                ; delta = now - J0 (mod 256; >=1 iff serviced)
                ld      (GFX_DJ),a
                ret

; ===========================================================================
; gfx_vram_wr — write one byte to VRAM, di-guarded.
;   in:  HL = VRAM address, C = data byte.
;   clobbers A only; preserves HL / BC / DE. Returns with interrupts enabled.
; Address setup and data write are one DI unit, so no ISR status read can reset
; the latch mid-setup and no ISR VRAM access can clobber the address.
; ===========================================================================
gfx_vram_wr:
    IF GFX_UNGUARDED = 0
                di
    ENDIF
                ld      a,l
                out     (VDP_ADDR),a        ; address low
                ld      a,h
                or      $40                 ; write-enable bit
                out     (VDP_ADDR),a        ; address high | $40
                ld      a,c
                out     (VDP_DATA),a        ; store (auto-increments the VDP pointer)
    IF GFX_UNGUARDED = 0
                ei
    ENDIF
                ret

; ===========================================================================
; gfx_vram_rd — read one byte from VRAM, di-guarded.
;   in:  HL = VRAM address.   out: A = data byte.
;   preserves HL / BC / DE. Returns with interrupts enabled.
; ===========================================================================
gfx_vram_rd:
    IF GFX_UNGUARDED = 0
                di
    ENDIF
                ld      a,l
                out     (VDP_ADDR),a        ; address low
                ld      a,h
                out     (VDP_ADDR),a        ; address high (NO $40 -> read mode)
    IF GFX_UNGUARDED = 0
                nop                         ; fetch window: $98 is valid only ~30 T after the
                nop                         ; address write; sooner returns the stale previous
                nop                         ; byte. Stripped with the guard (GFX_UNGUARDED=1).
                nop
                nop
                nop
                nop
                nop
                nop
    ENDIF
                in      a,(VDP_DATA)        ; fetch (auto-increments)
    IF GFX_UNGUARDED = 0
                ei
    ENDIF
                ret

; ===========================================================================
; gfx_calc_addr — SCREEN 2 pixel (x,y) -> pattern-plane VRAM byte address + mask.
;   in:  D = y (0..191), E = x (0..255).
;   out: HL = pattern byte address = (y>>3)*256 + (x>>3)*8 + (y&7)
;        C  = MSB-first bit mask = $80 >> (x&7).
;   The colour-plane byte is HL + GFX_COLOR_OFST. Pure leaf (no ports, no RAM).
;   clobbers A/B; preserves DE.
; ===========================================================================
; Evidence: tests/test_graphics.py.
gfx_calc_addr:
                ; --- mask = $80 >> (x & 7), by table lookup ---
                ; The table must not cross a 256-byte page (H is its high byte);
                ; padded and asserted at the table.
                ld      a,e
                and     $07
                add     a,low gca_masks
                ld      l,a
                ld      h,high gca_masks
                ld      c,(hl)              ; C = bit mask
                ; --- addr low = (x & $F8) + (y & 7) ---   ((x>>3)*8 == x & $F8)
                ld      a,e
                and     $F8
                ld      l,a
                ld      a,d
                and     $07
                add     a,l                 ; <=248 + <=7 = <=255, no carry into H
                ld      l,a
                ; --- addr high = y >> 3 ---
                ld      a,d
                rrca
                rrca
                rrca
                and     $1F                 ; y<=191 -> y>>3 <= 23
                ld      h,a
                ret
    IF ($ & $FF) > $F8
                ds      $100 - ($ & $FF), $00   ; on to the next page
    ENDIF
gca_masks:
                db      $80,$40,$20,$10,$08,$04,$02,$01
    IF (gca_masks & $FF) > $F8
                db      GCA_MASKS_CROSSES_A_PAGE__H_WOULD_BE_WRONG
    ENDIF

; ===========================================================================
; gfx_calc_addr_mc — the SCREEN 3 (MULTICOLOUR) address model.
;   in:  D = y (0..191), E = x (0..255), the same logical surface as SCREEN 2
;   out: HL = pattern-generator address, C = nibble mask ($F0 high / $0F low)
;   Clobbers A; B is preserved.
;
; Measured, docs/screen3-scout-2026-08-22.md §6 (BASE() puts the SCREEN 3 name
; table at $0800, generator at $0000, no colour table):
;     cx = x>>2   cy = y>>2                (the 4x4 hardware cell)
;     addr = (cy>>3)*256 + (cx>>1)*8 + (cy&7)
;     high nibble when cx is even, low nibble when cx is odd
; (cx>>1)*8 is x & $F8, as in gfx_calc_addr; only the row term and the mask
; differ.
;
; There is no colour table, hence no colour clash: each cell carries its colour
; in its nibble.
; ===========================================================================
gfx_calc_addr_mc:
                ld      a,e
                and     $F8                 ; (cx>>1)*8 == x & $F8, as in G2
                ld      l,a
                ld      a,d
                and     $1F
                rrca
                rrca
                and     $07                 ; (y>>2) & 7  == cy & 7
                add     a,l                 ; <=248 + <=7 = 255, no carry into H
                ld      l,a
                ld      a,d
                and     $E0
                rlca
                rlca
                rlca                        ; y>>5 == cy>>3, 0..5
                ld      h,a
                ld      c,$F0               ; cx even -> the HIGH nibble
                ld      a,e
                and     $04                 ; bit 2 of x IS bit 0 of cx
                ret     z
                ld      c,$0F               ; cx odd -> the LOW nibble
                ret

; ===========================================================================
; gfx_rmw_at_mc — plot one MC cell. in: D=y, E=x (caller-checked in range),
; GFX_C = colour 0..15. Caller holds DI. Updates CLOC/CMASK as the SCREEN 2 path
; does. Clobbers A/BC/DE/HL.
; ===========================================================================
gfx_rmw_at_mc:
                call    gfx_calc_addr_mc    ; HL = addr, C = nibble mask
                ld      (CLOC),hl
                ld      a,c
                ld      (CMASK),a
                call    gfx_rd_raw          ; A = the current byte (HL preserved)
                ld      b,a
                ld      a,c
                cpl
                and     b                   ; keep the OTHER cell's nibble
                ld      b,a
                ld      a,(GFX_C)
                ld      d,a
                rlca
                rlca
                rlca
                rlca
                or      d                   ; the colour in BOTH nibbles
                and     c                   ; ...keep only ours
                or      b                   ; ...merge with the preserved half
                ld      c,a
                jr      gfx_wr_raw          ; tail: HL = addr, C = the new byte

; ===========================================================================
; gfx_point_mc — read one MC cell's colour. in: D=y, E=x. out: A = 0..15.
; Caller holds DI. Clobbers A/BC/HL.
; ===========================================================================
gfx_point_mc:
                call    gfx_calc_addr_mc
                call    gfx_rd_raw          ; A = the byte (C = mask preserved)
                ld      b,a
                ld      a,c
                cp      $0F
                ld      a,b
                jr      z,gpm_low
                rrca
                rrca
                rrca
                rrca                        ; high nibble -> down
gpm_low:
                and     $0F
                ret

; ===========================================================================
; gfx_is_mc — Zf=1 iff the current screen mode is 3 (MULTICOLOUR). Clobbers A.
; ===========================================================================
gfx_is_mc:
                ld      a,(SCRMOD)
                cp      3
                ret

; ===========================================================================
; gfx_wr_raw / gfx_rd_raw — one VRAM byte via direct ports, for the short pixel
; ops. gfx_wr_raw: HL = addr, C = data. gfx_rd_raw: HL = addr -> A = data.
; Clobbers A.
;
; No per-access di/ei: the caller provides any di bracket.
;
; VDP fetch window (gfx_rd_raw): a VRAM read is two $99 address writes (high
; byte without $40) then a read of $98, but $98 is valid only once the VDP has
; fetched VRAM[addr] into its read-ahead latch (~30 T-states). Reading sooner
; returns the stale previous byte. The eight NOPs are that gap, as the BIOS
; RDVRM gets from its call framing. The G2 differential is byte-identical to the
; VG-8020 with them.
gfx_wr_raw:
                ld      a,l
                out     (VDP_ADDR),a        ; address low
                ld      a,h
                or      $40                 ; write-enable bit
                out     (VDP_ADDR),a        ; address high | $40
                ld      a,c
                out     (VDP_DATA),a        ; store (auto-increments)
                ret
gfx_rd_raw:
                ld      a,l
                out     (VDP_ADDR),a        ; address low
                ld      a,h
                out     (VDP_ADDR),a        ; address high (NO $40 -> read mode)
                nop                         ; fetch window (~32 T)
                nop
                nop
                nop
                nop
                nop
                nop
                nop
                in      a,(VDP_DATA)        ; fetch (now VRAM[addr] is in the latch)
                ret

; ===========================================================================
; gfx_color_rmw — the SCREEN 2 colour-clash decision (pure leaf).
;   in:  A = plot colour c (0..15), B = current colour byte `cur`,
;        D = the pixel's mask, E = the current pattern byte.
;   out: A = the colour byte to write, E = the pattern byte to write.
;        Clobbers C.
; Rules, as the VG-8020:
;   * c == cur's bg nibble -> clear the bit; colour unchanged.
;   * setting the bit would make the pattern $FF while c != cur's fg nibble ->
;     clear the bit and set bg := c: the old pixels keep fg and the new one
;     gets the background, so the byte shows two colours.
;   * otherwise set the bit and write fg = c, preserving bg: the 8-pixel colour
;     clash (a later pixel in the group rewrites the shared fg nibble).
; ===========================================================================
; Evidence: evidence/drawclash_vram.out.
gfx_color_rmw:
                ld      c,a                 ; C = c (plot colour)
                ld      a,b
                and     $0F                 ; A = bg nibble
                cp      c
                jr      z,gcr_clear         ; c == bg -> clear the pixel
                ld      a,d
                or      e                   ; the pattern with the bit set
                inc     a
                jr      z,gcr_full          ; ... would be $FF
                dec     a
                ld      e,a                 ; E = the new pattern
gcr_fg:
                ld      a,b
                and     $0F
                ld      b,a                 ; B = bg nibble
                ld      a,c
                rlca
                rlca
                rlca
                rlca                        ; A = c << 4
                or      b                   ; A = (c<<4) | bg
                ret
gcr_full:
                dec     a
                ld      e,a                 ; E = $FF, for the c == fg case
                ld      a,c
                rlca
                rlca
                rlca
                rlca                        ; A = c << 4
                xor     b
                and     $F0
                jr      z,gcr_fg            ; c == fg: the ordinary set (no change)
                ld      a,d
                cpl
                ld      e,a                 ; E = ~mask: every other pixel stays set
                ld      a,b
                and     $F0
                or      c                   ; A = fg | c: c becomes the background
                ret
gcr_clear:
                ld      a,d
                cpl
                and     e                   ; pattern &= ~mask
                ld      e,a
                ld      a,b                 ; colour unchanged
                ret

; ===========================================================================
; gfx_point_extract — a pixel's colour from its pattern and colour bytes (pure
; leaf). in: A = pattern byte, B = mask, C = colour byte. out: A = the hi (fg)
; nibble if the pattern bit is set, else the lo (bg) nibble. Clobbers A/flags;
; preserves BC/DE/HL.
; ===========================================================================
gfx_point_extract:
                and     b                   ; pattern & mask -> Z iff the bit is clear
                ld      a,c                 ; A = colour byte (flags from `and b` intact)
                jr      z,gpe_bg
                rrca                         ; bit set -> fg = hi nibble -> shift down
                rrca
                rrca
                rrca
gpe_bg:
                and     $0F                 ; low nibble (bg, or the shifted-down fg)
                ret

; ---------------------------------------------------------------------------
; gfx_draw_seg — draw the segment GFX_X1/Y1 - GFX_X2/Y2, both ends included. Interrupts
; are on; each dot's VRAM access has its own di. The longer axis moves with every dot, the
; other one when the error, dmaj>>1 at first, reaches dmaj. In SCREEN 3 a dot is a 4x4 cell: where in
; its cell an end point lies makes no difference (as the VG-8020). Clobbers everything.
; ---------------------------------------------------------------------------
gfx_draw_seg:
    IF DEFINED MSX2_BASIC
                ld      a,(SCRMOD)
                cp      5
                jp      nc,gfx_seg_vdp
    ENDIF
                ld      a,(GFX_X1)
                ld      e,a
                ld      a,(GFX_Y1)
                ld      d,a
                ld      a,(GFX_X2)
                ld      l,a
                ld      a,(GFX_Y2)
                ld      h,a
                call    gfx_is_mc
                jr      nz,gds_dots
                call    gds_cells           ; SCREEN 3: the line runs in 4x4 cells
                ex      de,hl
                call    gds_cells
                ex      de,hl
gds_dots:
                ld      a,d
                cp      h
                jr      c,gds_down
                ex      de,hl
gds_down:                                   ; D = y, E = x of the first dot, HL = the last
                ld      a,h
                sub     d
                ld      b,a                 ; B = the height
                ld      c,1
                ld      a,l
                sub     e
                jr      nc,gds_right
                neg
                ld      c,$FF
gds_right:
                ld      h,a                 ; H = the width
                ld      a,c
                ld      (GFX_SX),a
                ld      l,b
                xor     a
                ld      c,a
                ld      a,h
                cp      b
                jr      nc,gds_wide
                ld      l,h
                ld      h,b
                inc     c
gds_wide:                                   ; H = dmaj, L = dmin
                ld      a,c
                ld      (GFX_STEEP),a
                ld      b,h                 ; B = dots to go after this one
                ld      c,h
                srl     c                   ; C = the error
gds_loop:
                push    hl
                push    de
                push    bc
                di
                call    gfx_is_mc
                jr      z,gds_mc
                call    gfx_rmw_g2
gds_put:
                ei
                pop     bc
                pop     de
                pop     hl
                ld      a,b
                or      a
                ret     z
                dec     b
                ld      a,(GFX_STEEP)
                or      a
                jr      nz,gds_steep
                ld      a,(GFX_SX)
                add     a,e
                ld      e,a
                ld      a,c
                add     a,l
                jr      c,gds_dy
                cp      h
                jr      c,gds_err
gds_dy:
                sub     h                   ; (right as a byte after a carry too)
                inc     d
gds_err:
                ld      c,a
                jr      gds_loop
gds_steep:
                inc     d
                ld      a,c
                add     a,l
                jr      c,gds_dx
                cp      h
                jr      c,gds_err
gds_dx:
                sub     h
                ld      c,a
                ld      a,(GFX_SX)
                add     a,e
                ld      e,a
                jr      gds_loop

gds_mc:
                sla     d                   ; back to dots
                sla     d
                sla     e
                sla     e
                call    gfx_rmw_at_mc
                jr      gds_put
gds_cells:                                  ; H and L, dots -> cells
                srl     h
                srl     h
                srl     l
                srl     l
                ret

; ---------------------------------------------------------------------------
; gfx_rmw_at — plot one pixel with the colour-clash RMW. in: D=y, E=x (in range,
; caller-checked), GFX_C = colour 0..15. Caller HOLDS DI: reads go through
; gfx_rd_raw (fetch-window settle), writes through gfx_wr_raw, so no ei here.
; Updates CLOC/CMASK. Clobbers A/BC/HL.
; ---------------------------------------------------------------------------
gfx_rmw_at:
                ; SCREEN 3: DRAW and PAINT both reach VRAM through
                ; this routine, so one branch covers their write side.
                call    gfx_is_mc
                jp      z,gfx_rmw_at_mc
gfx_rmw_g2:                                 ; (SCREEN 2 only)
                call    gfx_calc_addr       ; HL = pattern addr, C = mask (B clobbered)
                ld      (CLOC),hl
                ld      a,c
                ld      (CMASK),a
                call    gfx_rd_raw          ; A = pattern byte (HL preserved)
                ld      e,a                 ; E = pattern byte
                ld      a,h                 ; colour addr = pattern addr + $2000
                add     a,$20               ; pattern high <= $17 -> no carry out
                ld      h,a
                call    gfx_rd_raw          ; A = colour byte (HL = colour addr)
                ld      b,a
                ld      a,(CMASK)
                ld      d,a                 ; D = mask (y is no longer needed)
                ld      a,(GFX_C)
                call    gfx_color_rmw       ; A = colour byte, E = pattern byte
                ld      c,a
                call    gfx_wr_raw          ; colour[HL] = C (unchanged on a clear)
                ld      a,h
                sub     $20                 ; back to pattern addr
                ld      h,a
                ld      c,e
                jp      gfx_wr_raw          ; pattern[HL] = E ; ret

; ---------------------------------------------------------------------------
; gfx_span_bytes — the whole-byte blind fill, as a callable leaf. in: B = cell
; count (>=1), D = y, E = x of the first whole cell (cell-aligned). Writes each
; cell row as `pattern := $00, colour := GFX_C`: the colour in the background
; nibble with the foreground forced to 0, as the VG-8020 stores a run covering
; all eight pixels of a cell (docs/bffill-msx1-characterization.md). Shared by
; LINE ,BF and PAINT. Callers are EI on entry; the di bracket is per byte, not
; per bit. SCREEN 2 only: both callers test gfx_is_mc first.
; Clobbers everything.
; ---------------------------------------------------------------------------
gfx_span_bytes:
                push    bc
                call    gfx_calc_addr       ; HL = pattern addr (B clobbered)
                pop     bc
                ld      de,8                ; +1 cell column, same pixel row
gsb_lp:
                di                          ; the latch-reset race, once per byte
                ld      c,0
                call    gfx_wr_raw          ; pattern := $00 (blind: no read)
                ld      a,h
                add     a,$20               ; pattern high <= $17 -> no carry out
                ld      h,a
                ld      a,(GFX_C)
                ld      c,a
                call    gfx_wr_raw          ; colour := C (fg nibble 0)
                ld      a,h
                sub     $20
                ld      h,a
                ei
                add     hl,de               ; 16-bit: cell 31 at y&7 = 7 is at low byte 255; inc l would wrap
                djnz    gsb_lp
                ret
; ---------------------------------------------------------------------------
; gbf_split -- the run split for one scanline. Pure: no VDP, no RAM writes.
;
;     fl = (xl + 7) >> 3         the first cell wholly inside
;     fr = ((xr + 1) >> 3) - 1   the last cell wholly inside
;
; out: B = fr-fl+1, the whole-byte count (0 = none, and then D is junk)
;      D = x of the first whole cell (fl*8)
;
; Both are computed in 16 bits on purpose: xl+7 overflows a byte for xl > 248
; and fr reaches -1 for xr < 7. In 8 bits LINE(255,0)-(255,0),,BF would
; blind-fill the whole scanline.
; ---------------------------------------------------------------------------
gbf_split:
                ld      hl,(GFX_TX1)
                ld      de,7
                add     hl,de
                call    gbf_shr3
                ex      de,hl               ; DE = fl
                ld      hl,(GFX_TX2)
                inc     hl
                call    gbf_shr3
                dec     hl                  ; HL = fr (may be -1)
                or      a
                sbc     hl,de               ; fr - fl
                jp      m,gbf_sp_none
                ld      a,l
                inc     a
                ld      b,a                 ; B = whole-byte count (1..32)
                ld      a,e
                add     a,a
                add     a,a
                add     a,a                 ; fl*8; fl <= 31 on this branch
                ld      d,a
                ret
gbf_sp_none:
                ld      b,0
                ret

; gbf_shr3 -- HL >>= 3, logical.
gbf_shr3:
                srl     h
                rr      l
                srl     h
                rr      l
                srl     h
                rr      l
                ret

; Draws the segment GFX_X1/Y1 - GFX_X2/Y2 and leaves GXPOS and GYPOS as it does. Clobbers everything.
gdrw_segment:
                call    gfx_clamp_coords    ; both endpoints, as LINE
                call    gfx_draw_seg        ; the rasteriser
                jp      gdrw_gxpos

; gfx_pstk_reset -- base = SP - GFX_PAINT_MARGIN, floor = STREND, empty,
; overflow flag clear. Clobbers A/BC/DE/HL.
; Evidence: evidence/paintmc_probe.py.
gfx_pstk_reset:
                ld      hl,0
                add     hl,sp
                ld      de,-GFX_PAINT_MARGIN
                add     hl,de               ; the empty position
                ld      (GFX_PBASE),hl
                ld      (GFX_PSP),hl
                ld      hl,(STREND)         ; the first free byte above the arrays
                ld      (GFX_PFLOOR),hl
                xor     a
                ld      (GFX_POVF),a
                ret

; gfx_pstk_push -- IN: A=y, B=xL, C=xR. Pushes one entry; if it would cross the
; floor, sets GFX_POVF=1 and drops it (the flood aborts, the resident raises
; ERR 7). OUT: CF=1 iff it was dropped (the floor test's own borrow, which
; nothing after it touches -- gpsr_push reads it). Clobbers A/DE/HL; B/C
; preserved.
gfx_pstk_push:
                ld      hl,(GFX_PSP)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the new entry
                ld      de,(GFX_PFLOOR)
                push    hl
                or      a
                sbc     hl,de               ; entry - floor (A untouched)
                pop     hl
                jr      c,gpp_ovf           ; below the floor -> out of memory
                ld      (GFX_PSP),hl
                ld      (hl),a
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),c
                ret
gpp_ovf:
                ld      a,1
                ld      (GFX_POVF),a
                ret

; gfx_pstk_pop -- OUT: CF=1 and A=y,B=xL,C=xR (an entry was popped), or CF=0
; (empty; A/B/C untouched). Clobbers DE/HL (+A/B/C on success only).
gfx_pstk_pop:
                ld      hl,(GFX_PSP)
                ld      de,(GFX_PBASE)
                or      a
                sbc     hl,de               ; top - base (A untouched)
                ret     z                   ; empty: Z, and CF clear from the sbc
                add     hl,de               ; HL = top again
                ld      a,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      (GFX_PSP),hl
                scf
                ret
; ---------------------------------------------------------------------------
; gfx_paint_pitch -- writes GFX_PPITCH, the flood's coordinate pitch: 1 in
; SCREEN 2, 4 in MULTICOLOUR. Called once per statement by gfx_paint_op; the
; step sites read the cached byte with `ld hl,GFX_PPITCH`.
;
; In multicolour four adjacent logical pixels are one 4x4 cell, so a walk
; advancing by 1 would re-test the cell it just painted; with the default
; border B == C that cell reads as a border to its own neighbour and the walk
; stops after the seed. Stepping by 4 always lands on an untouched cell.
;
; gfx_paint_flood snaps the seed onto the same lattice with `or 3`, so every
; coordinate the flood holds is the bottom-right pixel of its cell. x=255 and
; y=191 are lattice points in both modes, so `cp 255` / `cp 191` stay the
; upper-bound tests and only the lower-edge tests are "< pitch".
;
; The byte is cached rather than derived from SCRMOD at each step site, which
; made every SCREEN-2 PAINT about 35% slower.
; ---------------------------------------------------------------------------
; Evidence: tools/check_dead_code.py.
gfx_paint_pitch:
                call    gfx_is_mc
                ld      a,4                 ; MULTICOLOUR: one cell is 4 pixels
                jr      z,gpp_pitch_set
                ld      a,1
gpp_pitch_set:
                ld      (GFX_PPITCH),a
                ret

; ---------------------------------------------------------------------------
; gfx_paint_plot -- paints the pixel at (GFX_PTESTY,GFX_PTESTX) with GFX_C.
; di-guarded RMW as gfx_plot_cur, without its 16-bit clip test: the fill never
; generates an out-of-range pixel. Clobbers everything.
; ---------------------------------------------------------------------------
gfx_paint_plot:
                ld      a,(GFX_PTESTY)
                ld      d,a
                ld      a,(GFX_PTESTX)
                ld      e,a
                di
                call    gfx_rmw_at
                ei
                ret

; ---------------------------------------------------------------------------
; gfx_paint_read -- IN: D=y, E=x. OUT: A = the pixel's colour 0..15; an undrawn
; pixel of SCREEN 2 has its group's background colour. di-guarded; clobbers
; BC/DE/HL.
; ---------------------------------------------------------------------------
gfx_paint_read:
                di
                call    gfx_is_mc
                jr      nz,gprd_g2
                call    gfx_point_mc        ; A = the cell's colour nibble 0..15
                ei
                ret
gprd_g2:
                call    gfx_calc_addr       ; HL = pattern addr, C = mask
                call    gfx_rd_raw          ; A = pattern byte
                ld      d,a                 ; D = pattern byte
                ld      b,c                 ; B = mask (gfx_point_extract's own IN)
                ld      a,h                 ; colour addr = pattern addr + $2000
                add     a,$20               ; pattern high <= $17 -> no carry out
                ld      h,a
                call    gfx_rd_raw          ; A = colour byte
                ld      c,a                 ; C = colour byte
                ei
                ld      a,d                 ; A = pattern byte
                jp      gfx_point_extract   ; A = the colour

; ---------------------------------------------------------------------------
; gfx_paint_inside -- IN: (GFX_PTESTY)=y, (GFX_PTESTX)=x. OUT: CF=1 iff the
; pixel needs fill: it is not the border colour and not GFX_C already.
; Used to decide whether to push a pixel as the start of a new span: the
; "already C" stop keeps a painted region from being pushed over and over,
; which bounds span-stack use. Not used by gfx_paint_extend_lr's walk, which goes
; over pixels of colour C in SCREEN 3. Clobbers everything.
; gfx_paint_passable leaves B = the pixel's colour, so the C test here needs no
; re-read. SCREEN 2 scans with gfx_paint_cell instead; this routine serves
; MULTICOLOUR's per-column scan. A change to the SCREEN-2 meaning of "inside"
; must change both.
; ---------------------------------------------------------------------------
; Evidence: tests/test_paintcell.py.
gfx_paint_inside:
                call    gfx_paint_passable  ; CF=0 iff the border; B = colour
                ret     nc
                ld      a,(GFX_C)
                cp      b
                ret     z                   ; == C already -> CF=0 (own-design stop)
                scf
                ret

; ---------------------------------------------------------------------------
; gfx_paint_passable -- IN/OUT/clobbers as gfx_paint_inside, but CF=1 iff the
; pixel is not the border colour, GFX_B. In SCREEN 2 that is the paint colour,
; whatever border PAINT was given (basic/graphics.asm ex_paint, as PNTINI does it):
; a line in any other colour is painted over, one in the paint colour bounds the
; fill, and an undrawn pixel counts by its background colour.
; Evidence: evidence/ntwall_sep.py, evidence/paint_random.out.
; ---------------------------------------------------------------------------
gfx_paint_passable:
                ld      a,(GFX_PTESTY)
                ld      d,a
                ld      a,(GFX_PTESTX)
                ld      e,a
                call    gfx_paint_read      ; A = the pixel's colour
                ld      b,a
                ld      a,(GFX_B)
                cp      b
                ret     z                   ; the border: CF=0
                scf
                ret

; ---------------------------------------------------------------------------
; gfx_paint_op -- GFX_OP=5 entry. EI for the (possibly long) fill; DI only
; around each pixel's VDP access (gfx_paint_read/gfx_paint_plot bracket their
; own). Seed = (GXPOS,GYPOS) low bytes, already range-checked on-screen by the
; resident (an off-screen seed is ERR 5 there). GFX_C/GFX_B = the paint/border
; colours the resident marshalled.
; ---------------------------------------------------------------------------
gfx_paint_op:
                ei
                call    gfx_paint_pitch     ; GFX_PPITCH := 1 / 4
                call    gfx_pstk_reset
                call    gfx_paint_flood
                di
                ret

; ---------------------------------------------------------------------------
; gfx_paint_extend_lr -- IN: span (GFX_PFY,GFX_PXL,GFX_PXR) known to lie in
; the fillable region. Extends PXL leftward and PXR rightward while passable
; (stops at the border or the x=0/255 edge). Updates GFX_PXL/GFX_PXR in
; place. Clobbers everything + GFX_PSCX.
;
; Called for the seed and for every popped span: gfx_paint_scan_row only tests
; columns within its caller's [xL,xR], so a pushed sub-span is maximal only
; within that range and its true extent (e.g. a notch reopening into a wider
; area) is found by re-walking it.
;
; It only looks; gfx_paint_row paints the span afterwards. Painting on the way
; would turn a line of another colour in the same eight pixels into the paint
; colour, and the walk would take it for the border.
; ---------------------------------------------------------------------------
gfx_paint_extend_lr:
gpel_left:
                ld      hl,GFX_PPITCH       ; 1 (SCREEN 2) / 4 (MC)
                ld      a,(GFX_PXL)
                cp      (hl)
                jr      c,gpel_left_done    ; x < pitch -> screen edge, stop
                sub     (hl)
                ld      (GFX_PSCX),a        ; candidate x
                ld      (GFX_PTESTX),a
                ld      a,(GFX_PFY)
                ld      (GFX_PTESTY),a
                call    gfx_paint_passable
                jr      nc,gpel_left_done
                ld      a,(GFX_PSCX)
                ld      (GFX_PXL),a
                jr      gpel_left
gpel_left_done:
gpel_right:
                ld      hl,GFX_PPITCH
                ld      a,(GFX_PXR)
                cp      255                 ; 255 is a lattice point in both modes
                jr      z,gpel_right_done   ; x=255 -> screen edge, stop
                add     a,(hl)
                ld      (GFX_PSCX),a
                ld      (GFX_PTESTX),a
                ld      a,(GFX_PFY)
                ld      (GFX_PTESTY),a
                call    gfx_paint_passable
                jr      nc,gpel_right_done
                ld      a,(GFX_PSCX)
                ld      (GFX_PXR),a
                jr      gpel_right
gpel_right_done:
                ret

; ---------------------------------------------------------------------------
; gfx_paint_flood -- extend the seed to its maximal span
; (gfx_paint_extend_lr), push it, then drain the stack via gfx_paint_process
; until empty or GFX_POVF fires. Clobbers everything.
;
; A seed that already has the border colour (in SCREEN 2 the paint colour) paints
; nothing (docs/spec-basic-paints2seed.md).
; ---------------------------------------------------------------------------
gfx_paint_flood:
                ; Snap the seed onto the pitch lattice. C = pitch-1 = 0 (SCREEN 2, a
                ; no-op `or 0`) or 3 (MULTICOLOUR), which moves the seed to the
                ; bottom-right pixel of its own cell (cx = x>>2 is unchanged), the
                ; lattice every later step keeps it on. See gfx_paint_pitch.
                ld      a,(GFX_PPITCH)
                dec     a                   ; C = the lattice mask: 0 / 3
                ld      c,a
                ld      a,(GYPOS)
                or      c
                ld      (GFX_PFY),a
                ld      a,(GXPOS)
                or      c
                ld      (GFX_PXL),a
                ld      (GFX_PXR),a
                ld      (GFX_PTESTX),a
                ld      a,(GFX_PFY)
                ld      (GFX_PTESTY),a
                call    gfx_paint_passable
                ret     nc                  ; on the border -> paint NOTHING at all
                call    gfx_paint_extend_lr
                ; --- push the discovered seed span, then drain the stack ---
                ld      a,(GFX_PXL)
                ld      b,a
                ld      a,(GFX_PXR)
                ld      c,a
                ld      a,(GFX_PFY)
                call    gfx_pstk_push       ; A=y,B=xL,C=xR
gpf_drain:
                call    gfx_pstk_pop
                ret     nc                  ; stack empty -> fill complete
                ld      (GFX_PFY),a
                ld      a,b
                ld      (GFX_PXL),a
                ld      a,c
                ld      (GFX_PXR),a
                call    gfx_paint_process
                ld      a,(GFX_POVF)
                or      a
                ret     nz                  ; overflow signalled mid-process -> abort
                jr      gpf_drain

; ---------------------------------------------------------------------------
; gfx_paint_process -- PROCESS(y,xL,xR) on (GFX_PFY)/(GFX_PXL)/(GFX_PXR):
; first re-extend [xL,xR] to its true extent (gfx_paint_extend_lr; needed on
; every popped span, not just the seed), then paint the span (idempotent where
; pixels are already C), then for rows y-pitch and y+pitch (clipped to 0..191)
; scan [xL,xR] for maximal inside sub-spans and push them via
; gfx_paint_scan_row. Clobbers everything + GFX_PSCX.
; ---------------------------------------------------------------------------
gfx_paint_process:
                call    gfx_paint_extend_lr
                call    gfx_paint_row       ; paint xL..xR at row y
                ; --- neighbour row y-pitch (skip if already at the top) ---
                ld      hl,GFX_PPITCH
                ld      a,(GFX_PFY)
                cp      (hl)
                jr      c,gpp_up_done
                sub     (hl)
                call    gfx_paint_scan_row
gpp_up_done:
                ; --- neighbour row y+pitch (skip if y==191) ---
                ld      hl,GFX_PPITCH
                ld      a,(GFX_PFY)
                cp      191                 ; 191 is a lattice point in both modes
                ret     z
                add     a,(hl)
                jp      gfx_paint_scan_row  ; tail call: ret serves both

; ---------------------------------------------------------------------------
; gfx_paint_row -- paint row (GFX_PFY), columns (GFX_PXL)..(GFX_PXR).
;
; A fill must leave the same VRAM bytes as the references, not those of eight
; PSETs: a per-pixel clash RMW on a blank SCREEN 2 leaves pattern $FF / colour
; $F4 where the references leave $00 / $0F for the same visible screen. POINT
; cannot see that, but the next write into the cell can:
; `PAINT(128,96),15 : PSET(128,96),6` leaves one pixel in 6 (the cell was all
; background, so the PSET claims the free foreground nibble).
;
; So split the span as gbf_row splits a box scanline:
;
;       [ left partial ] [ whole bytes ] [ right partial ]
;
; The partials go through the per-pixel clash RMW; each whole cell is written
; blind as pattern $00 with the colour in the background nibble
; (gfx_span_bytes).
;
; The partials must stay per-pixel: a span end that is not cell-aligned shares
; its cell with pixels outside the fill, on a bounded fill the wall itself,
; whose pattern bit must survive.
;
; SCREEN 2 only. In MULTICOLOUR a byte is two cells and there is no colour
; table, so gfx_span_bytes has nothing to store; fall through to the per-pixel
; walk, which also honours GFX_PPITCH's 4 (the same test as gbf_row).
;
; Uses GFX_TX1/GFX_TX2 as gbf_split's inputs: the BOX corner stashes, dead for
; the whole of a PAINT. Clobbers everything + GFX_PSCX.
; ---------------------------------------------------------------------------
; Evidence: evidence/vram_fidelity.py.
gfx_paint_row:
                call    gfx_is_mc
                jr      z,gpr_pixels        ; MC: no colour table -> per-pixel
                ; gbf_split's inputs are 16-bit; GFX_PXL and GFX_PXR are adjacent
                ; bytes (PXL first), so one load gets both.
                ld      hl,(GFX_PXL)        ; L = PXL, H = PXR
                ld      a,h
                ld      h,0
                ld      (GFX_TX1),hl        ; TX1 = PXL
                ld      l,a
                ld      (GFX_TX2),hl        ; TX2 = PXR
                call    gbf_split           ; B = whole-cell count (0 = none)
                                            ; D = x of the first whole cell
                ld      a,b
                or      a
                jr      z,gpr_pixels        ; not one whole cell -> all per-pixel
                ; --- left partial: PXL .. D-1 ---
                push    bc
                push    de
                ld      hl,GFX_PXL
                ld      a,d
                sub     (hl)                ; A = D - PXL (D is inside the span)
                jr      z,gpr_no_left
                ld      b,a                 ; B = pixel count
                ld      c,(hl)              ; C = first x
                call    gpr_part
gpr_no_left:
                pop     de
                pop     bc
                ; --- right partial: (D + 8*count) .. PXR ---
                ; The carry out of this multiply is load-bearing: 32 cells from x=0
                ; end at 256, which wraps to 0 in 8 bits and would start a right
                ; partial at column 0, repainting the whole row pixel by pixel (the
                ; 8-vs-16-bit trap of gbf_split's `LINE(255,0)-(255,0),,BF`).
                push    bc
                push    de
                ld      a,d
                ld      c,b                 ; C = the cell count to walk off
gpr_mul:
                add     a,8
                jr      c,gpr_no_right      ; reached 256 -> nothing to the right
                dec     c
                jr      nz,gpr_mul
                ld      c,a                 ; C = first x past the whole cells
                ld      a,(GFX_PXR)
                sub     c
                jr      c,gpr_no_right      ; PXR < C -> span ended cell-aligned
                inc     a
                ld      b,a                 ; B = PXR - C + 1
                call    gpr_part
gpr_no_right:
                pop     de
                pop     bc
                ; --- the whole cells, blind ---
                ld      e,d                 ; E = x of the first whole cell
                ld      a,(GFX_PFY)
                ld      d,a                 ; D = y
                jp      gfx_span_bytes      ; tail call: ret serves both

; gpr_part -- paint B pixels of row (GFX_PFY) from column C through the
; per-pixel clash RMW. SCREEN 2 only, so the step is 1. The counters ride the
; Z80 stack across the call because gfx_paint_plot clobbers every register.
gpr_part:
                push    bc
                ld      a,(GFX_PFY)
                ld      (GFX_PTESTY),a
                ld      a,c
                ld      (GFX_PTESTX),a
                call    gfx_paint_plot
                pop     bc
                inc     c
                djnz    gpr_part
                ret

; gpr_pixels -- the whole span one pixel at a time: MULTICOLOUR (the blind
; store means nothing and the pitch is 4) and any SCREEN-2 span too narrow to
; contain a whole cell.
gpr_pixels:
                ld      a,(GFX_PXL)
                ld      (GFX_PSCX),a
gpp_paint_lp:
                ld      a,(GFX_PFY)
                ld      (GFX_PTESTY),a
                ld      a,(GFX_PSCX)
                ld      (GFX_PTESTX),a
                call    gfx_paint_plot
                ld      hl,GFX_PXR
                ld      a,(GFX_PSCX)
                cp      (hl)
                ret     z
                ld      hl,GFX_PPITCH       ; A still = GFX_PSCX
                add     a,(hl)
                ld      (GFX_PSCX),a
                jr      gpp_paint_lp

; ---------------------------------------------------------------------------
; gfx_paint_scan_row -- IN: A = row ny (0..191, caller-clipped). Scans
; columns (GFX_PXL)..(GFX_PXR) of row ny for maximal inside sub-spans and
; pushes each. Scratch: GFX_PSCY (the row, stashed since gfx_paint_inside
; clobbers everything), GFX_PSCX (scan cursor), GFX_PSPA (pending sub-span's
; start column). Clobbers everything.
;
; SCREEN 2 takes gpsr_cells, which tests a cell (eight columns) per VDP visit
; instead of a column per gfx_paint_inside call. This per-column loop serves
; MULTICOLOUR (pitch 4, no colour table, a different border rule).
; ---------------------------------------------------------------------------
gfx_paint_scan_row:
                ld      (GFX_PSCY),a
                ld      d,a                 ; D = y (gpsr_cells keeps it for the row)
                call    gfx_is_mc           ; Zf=1 iff MULTICOLOUR (clobbers A only)
                jr      nz,gpsr_cells       ; SCREEN 2 -> a cell at a time
gpsr_columns:
                ld      a,(GFX_PXL)
                ld      (GFX_PSCX),a
gpsr_loop:
                ld      hl,GFX_PXR
                ld      a,(GFX_PSCX)
                cp      (hl)
                jr      z,gpsr_test         ; PSCX == PXR -> last column, still test it
                jr      nc,gpsr_ret         ; PSCX > PXR -> row fully scanned
gpsr_test:
                ld      a,(GFX_PSCY)
                ld      (GFX_PTESTY),a
                ld      a,(GFX_PSCX)
                ld      (GFX_PTESTX),a
                call    gfx_paint_inside
                jr      nc,gpsr_advance     ; not inside -> skip this column
                ; --- found the start of a sub-span; extend right while
                ; Inside and while still within [xL,xR] ---
                ld      a,(GFX_PSCX)
                ld      (GFX_PSPA),a        ; span start = current column
gpsr_extend:
                ld      hl,GFX_PXR
                ld      a,(GFX_PSCX)
                cp      (hl)
                jr      nc,gpsr_span_end    ; PSCX>=PXR -> can't extend further
                ld      hl,GFX_PPITCH
                add     a,(hl)
                ld      (GFX_PTESTX),a
                ld      a,(GFX_PSCY)
                ld      (GFX_PTESTY),a
                call    gfx_paint_inside
                jr      nc,gpsr_span_end    ; next column not inside -> span ends
                ld      a,(GFX_PTESTX)
                ld      (GFX_PSCX),a        ; commit the extension
                jr      gpsr_extend
gpsr_span_end:
                ld      a,(GFX_PSPA)
                ld      b,a
                ld      a,(GFX_PSCX)
                ld      c,a
                ld      a,(GFX_PSCY)
                call    gfx_pstk_push       ; A=y,B=xL,C=xR
                ld      a,(GFX_POVF)
                or      a
                jr      nz,gpsr_ret         ; overflow -> unwind, caller aborts
gpsr_advance:
                ld      hl,GFX_PXR
                ld      a,(GFX_PSCX)
                cp      (hl)
                ret     z                   ; was the last column -> row scan done
                ld      hl,GFX_PPITCH
                add     a,(hl)
                ld      (GFX_PSCX),a
                jr      gpsr_loop
gpsr_ret:
                ret

; ---------------------------------------------------------------------------
; gpsr_cells -- gfx_paint_scan_row's SCREEN-2 body. The unit of work is a
; cell: eight horizontally adjacent pixels share one pattern byte and one
; colour byte, so gfx_paint_cell fetches the pair once and answers all eight
; "inside?" questions as one byte, which the walk reads out of a register with
; `sla c`. A one-entry read cache under gfx_paint_read was built and bought little:
; PAINT is Z80-loop-bound (docs/spec-basic-paintscan.md).
;
; It pushes exactly what the per-column loop pushes: every maximal run of
; inside columns in [xL,xR], left to right, returning at the first push that
; overflows. Two states, each its own copy of the bit walk, so the state is the
; program counter and not a flag:
;   SEEK  (no run open)  -- `sla c` until a 1 (inside): the run opens at E.
;   RUN   (open at PSPA) -- `sla c` until a 0: push (PSPA, E-1), back to SEEK.
; Running off xR in RUN pushes (PSPA, xR) and ends the row. The column that
; closed a run is not re-tested (nothing in a scan writes VRAM, so the answer
; would be the same).
; B counts the columns still to walk in this cell, clipped at xR by
; gpsr_fetch, so the bits `sla` shifts in from the right are never read. A cell
; with no transition in it (C == $00 in SEEK, $FF in RUN) is stepped over whole.
;
; Registers for the whole row: D = y, E = the column under test, C = the
; cell's inside mask with E's bit at bit 7, B = columns left. 256 wraps E to 0,
; which is xR+1 when xR = 255, so `xR+1 == E` is the one end test.
; ---------------------------------------------------------------------------
gpsr_cells:
                ld      a,(GFX_PXL)
                ld      e,a                 ; E = xL, the first column to test
                call    gpsr_fetch          ; C = inside mask, B = columns to walk
                ld      a,e
                and     7
                jr      z,gpsr_seek_cell    ; xL cell-aligned -> bit 7 is xL already
gpsr_align:
                sla     c                   ; drop the cell's columns left of xL
                dec     a
                jr      nz,gpsr_align
; --- SEEK: no sub-span open ---
gpsr_seek_cell:
                ld      a,c
                or      a
                jr      z,gpsr_seek_next    ; nothing inside in the rest of this cell
gpsr_seek:
                sla     c
                jr      c,gpsr_open         ; column E is inside -> a sub-span opens
gpsr_seek_step:
                inc     e
                djnz    gpsr_seek           ; (B = 0 out of here: gpsr_next adds nothing)
gpsr_seek_next:
                call    gpsr_next
                ret     c                   ; past xR -> row scanned, nothing open
                jr      gpsr_seek_cell
; --- RUN: a sub-span is open from GFX_PSPA ---
gpsr_open:
                ld      a,e
                ld      (GFX_PSPA),a        ; span start = column E
                jr      gpsr_run_step       ; (E itself is consumed: step past it)
gpsr_run_cell:
                ld      a,c
                inc     a
                jr      z,gpsr_run_next     ; every column inside -> step over them all
gpsr_run:
                sla     c
                jr      nc,gpsr_close       ; column E not inside -> close at E-1
gpsr_run_step:
                inc     e
                djnz    gpsr_run
gpsr_run_next:
                call    gpsr_next
                jr      nc,gpsr_run_cell
                jr      gpsr_push           ; ran off xR -> close at E-1 = xR; its ret is ours
gpsr_close:
                call    gpsr_push
                ret     c                   ; overflow -> unwind, the flood aborts
                jr      gpsr_seek_step      ; E (not inside) is consumed: step past it

; gpsr_push -- push the sub-span (GFX_PSPA, E-1) on row D. OUT: CF=1 iff the
; span stack overflowed (gfx_pstk_push's CF, which is GFX_POVF's value: a
; refused push leaves GFX_PSP where it was, so once one is refused every later
; one is too). Preserves BC/DE; clobbers A/HL.
gpsr_push:
                push    bc
                push    de
                ld      c,e
                dec     c                   ; C = xR of the sub-span
                ld      a,(GFX_PSPA)
                ld      b,a                 ; B = its xL
                ld      a,d                 ; A = y
                call    gfx_pstk_push       ; A=y,B=xL,C=xR; CF=1 iff refused
                pop     de
                pop     bc
                ret

; gpsr_next -- IN: D = y, E = the column after the last one walked, B = the
; columns still to step over (0 after a walk ran out, the whole count when a
; cell was stepped over without one). OUT: E += B; then CF=1 iff E == xR+1 (the
; row is scanned; 256 wraps to 0 on both sides, so xR = 255 needs no case of
; its own); else CF=0 and gpsr_fetch's C/B for E's cell. The CF=0 is
; gfx_paint_cell's closing `xor` (XOR always clears carry), so the flag is
; part of that leaf's contract.
; gpsr_fetch -- the same without the end test (the row's first cell: xL = 0
; with xR = 255 would read as "already past"). OUT: C = gfx_paint_cell's inside
; mask; B = the columns to walk from E, to the cell's end or to xR if that
; falls first (1..8). Both preserve DE; clobber A/HL.
gpsr_next:
                ld      a,e
                add     a,b
                ld      e,a                 ; step over what the walk did not
                ld      a,(GFX_PXR)
                inc     a
                cp      e
                scf                         ; CF=1: "past xR" (Zf from the cp kept)
                ret     z
gpsr_fetch:
                ld      a,e
                and     7
                xor     7
                ld      b,a                 ; B = 7 - (x & 7): the cell's columns right of E
                ld      a,(GFX_PXR)
                sub     e                   ; xR - x, never negative
                cp      b
                jr      nc,gpf_count
                ld      b,a                 ; xR is inside this cell -> stop there
gpf_count:
                inc     b                   ; ...and E itself (gfx_paint_cell keeps B)
; ---------------------------------------------------------------------------
; gfx_paint_cell -- IN: D = y, E = x (SCREEN 2). OUT: C = the inside mask of
; x's cell: bit 7-k set iff column (x & $F8)+k needs fill, gfx_paint_inside's
; answer column for column; CF=0 (gpsr_next's "more"). Reads the pattern/colour
; pair once (di-guarded, as gfx_paint_read). Preserves B/DE; clobbers A/HL.
; Relies on gfx_calc_addr leaving B alone.
;
; In SCREEN 2 the border is the paint colour, so gfx_paint_inside is just
; "colour != C", and each nibble of the colour byte
; answers for every column whose pattern bit picks it. With F/G = $FF iff the
; fg/bg nibble != C (else $00):
;     mask = (P AND F) OR (~P AND G)  =  G XOR (P AND (F XOR G))
; i.e. $FF, P, ~P or $00. (MULTICOLOUR differs -- a cell is its colour and B
; does bound there -- so it keeps the per-column loop.)
; ---------------------------------------------------------------------------
gfx_paint_cell:
                call    gfx_calc_addr       ; HL = pattern addr (C = pixel mask, unused)
                di
                call    gfx_rd_raw          ; A = pattern byte P
                ld      c,a
                ld      a,h                 ; colour addr = pattern addr + $2000
                add     a,$20
                ld      h,a
                call    gfx_rd_raw          ; A = colour byte (fg:bg)
                ei
                ld      h,a                 ; H = colour byte
                ld      a,(GFX_C)
                ld      l,a                 ; L = C
                ld      a,h
                and     $0F
                sub     l
                neg                         ; CF=1 iff bg != C
                sbc     a,a                 ; A = G
                push    af
                ld      a,h
                rrca
                rrca
                rrca
                rrca
                and     $0F
                sub     l
                neg                         ; CF=1 iff fg != C
                sbc     a,a                 ; A = F
                pop     hl                  ; H = G
                xor     h
                and     c
                xor     h                   ; A = G XOR (P AND (F XOR G)); CF=0
                ld      c,a
                ret

; ===========================================================================
; G6 -- DRAW (the MML-style macro language). GFX_OP=6.
; docs/spec-basic-graphics-g6.md.
;
; The tenant interprets a command string the resident has already pre-passed:
; `=var;` has become a 3-byte binary literal escape (GFX_DESC + int16 LE) and
; `X strvar;` has been spliced inline. The frames are the strings' own bodies
; (see gdrw_pushframe). The tenant never touches a BASIC variable: a page-0
; tenant has the float pack switched out, so the int coercion behind `=var;` is
; unreachable here. Everything below is buffer walking plus integer maths.
;
; Movement renders through the segment primitive (gfx_draw_seg over
; GFX_X1/Y1/X2/Y2), so DRAW inherits the line rasteriser, its per-pixel
; clip-by-masking and its EI-between-pixels/DI-per-pixel-RMW discipline:
; `PSET(20,20):DRAW"M53,37"` and the same LINE give identical bitmaps.
;
; Own-design: the DRAW language is the public MSX-BASIC reference and the
; numeric rules (scale arithmetic, relative-only angle rotation, persistent
; state, GXPOS residue) come from black-box measurement. See sub/PROVENANCE.md.
; ===========================================================================
; Evidence: evidence/g6_draw_notes.md.
gfx_draw_op:
                ld      (GFX_DSP),sp        ; the error tail restores this
                ei                          ; interrupts live for the whole draw
                ld      a,(GFX_DRESUME)
                or      a
                jr      nz,gdo_resume
                ; --- fresh entry: frame 0 = the DRAW string, read in place ---
                xor     a
                ld      (GFX_RES),a         ; 0 = ok until something raises
                ld      (GFX_DREQ),a
                ld      (GFX_DFTOP),a
                ld      (GFX_DSUBN),a
                call    gdrw_pushframe      ; (GFX_DVAL,GFX_DVLEN) -> a new frame
                jr      gdo_loop

                ; --- re-entry after the resident resolved one substitution ---
                ; The cursor was rewound to this command's start, so banking the
                ; value and falling into the loop re-parses the command, which now
                ; finds the value ready in a GFX_DSUB slot.
gdo_resume:
                xor     a
                ld      (GFX_DREQ),a
                ld      a,(GFX_DSUBN)
                add     a,a                 ; slot index -> byte offset
                ld      e,a
                ld      d,0
                ld      hl,GFX_DSUB
                add     hl,de
                ld      de,(GFX_DVAL)
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ld      a,(GFX_DVLEN)
                ld      (GFX_DSUBLEN),a     ; only X uses the length half
                ld      a,(GFX_DSUBN)
                inc     a
                ld      (GFX_DSUBN),a
                jr      gdo_loop_cmd        ; cursor is already at the command start

gdo_loop:
                xor     a
                ld      (GFX_DSUBN),a       ; a NEW command: no banked values carry over
                                            ; (a resume enters at gdo_loop_cmd instead, so
                                            ; M's two substitutions do accumulate)
                call    gdrw_peek     
                jp      c,gdo_frame_end     ; end of this frame
gdo_loop_cmd:
                ld      hl,(GFX_DPTR)
                ld      (GFX_DCMD),hl       ; the rewind point for a substitution
                xor     a
                ld      (GFX_DSUBI),a       ; no substitution consumed yet this pass
                ld      (GFX_DFB),a         ; a fresh command: no prefixes pending
                ld      (GFX_DFN),a
gdo_pfx:
                call    gdrw_getc           ; A = next char, upcased
                cp      'B'
                jr      nz,gdo_notb
                ld      a,1
                ld      (GFX_DFB),a         ; B = move without drawing
                jr      gdo_pfx_next
gdo_notb:
                cp      'N'
                jr      nz,gdo_dispatch
                ld      a,1
                ld      (GFX_DFN),a         ; N = draw, then restore the position
gdo_pfx_next:
                call    gdrw_peek     
                jp      c,gdo_frame_end     ; a bare trailing B / N is accepted (measured)
                jr      gdo_pfx
                ; --- command letter dispatch ---
gdo_dispatch:
                ld      hl,gdrw_dirtab      ; the eight direction letters first
                ld      b,8
                ld      c,0                 ; C = index into gdrw_dirvec
gdo_dscan:
                cp      (hl)
                jr      z,gdo_dir
                inc     hl
                inc     c
                djnz    gdo_dscan
                cp      'M'
                jp      z,gdo_m
                cp      'C'
                jr      z,gdo_c
                cp      'S'
                jr      z,gdo_s
                cp      'A'
                jr      z,gdo_a
                cp      'X'
                jp      z,gdo_x
                jp      gdrw_err5           ; unknown letter -> ERR 5

; --- C n: colour. The shared graphics attribute: DRAW reads ATRBYT and
; writes it only here, so `LINE ..,4 : DRAW"BM..R8"` draws in 4 and
; `DRAW"C6.." : SCREEN2 : DRAW".."` still draws in 6.
gdo_c:
                call    gdrw_arg_byte       ; >255 or negative -> ERR 5
    IF DEFINED MSX2_BASIC
                call    gfx_colour_mode
                jp      c,gdrw_err5
    ELSE
                cp      16
                jp      nc,gdrw_err5        ; C > 15 -> ERR 5 (measured)
    ENDIF
                ld      (GFX_C),a           ; the colour this DRAW plots with
                ld      (ATRBYT),a          ; ...and the shared attribute, so it sticks
                jr      gdo_next

; --- S n: scale, quarter units; S0 means 4 (a real reset, not "leave
; unchanged"). That mapping makes 0 a usable sentinel for the never-set state
; gdrw_scale reads: no explicit S can store it.
gdo_s:
                call    gdrw_arg_byte       ; S > 255 -> ERR 5 (measured: S255 ok, S256 not)
                or      a
                jr      nz,gdo_s_set
                ld      a,4                 ; S0 == S4
gdo_s_set:
                ld      (GFX_DSCALE),a
                jr      gdo_next

; --- A n: angle 0..3 = 0/90/180/270 degrees.
gdo_a:
                call    gdrw_arg_byte
                cp      4
                jp      nc,gdrw_err5        ; A > 3 -> ERR 5 (measured)
                ld      (GFX_DANGLE),a
                jr      gdo_next

; --- U D L R E F G H: move `n` (default 1) in the letter's direction; E F G H
; move n in BOTH axes. C = the letter's index into gdrw_dirvec.
gdo_dir:
                ld      hl,gdrw_dirvec
                ld      b,0
                sla     c                   ; 2 bytes per entry: [sx][sy]
                add     hl,bc
                push    hl                  ; -> the (sx,sy) pair
                call    gdrw_arg_opt        ; count; absent -> 1 (measured: bare `U` = 1)
                call    gdrw_scale          ; GFX_DARG = the scaled, signed distance
                pop     hl
                ld      a,(hl)
                inc     hl
                ld      b,(hl)              ; A = sx, B = sy  (each -1 / 0 / +1)
                push    bc
                call    gdrw_axis           ; HL = sx * distance
                ld      (GFX_DDX),hl
                pop     bc
                ld      a,b
                call    gdrw_axis           ; HL = sy * distance
                ld      (GFX_DDY),hl
gdo_rel_go:                                 ; (M's relative arm joins here too)
                call    gdrw_rotate         ; the angle applies to RELATIVE motion
                call    gdrw_move_rel
                jr      gdo_next

; --- end of one command: an optional single ';' terminates it. A LEADING ';', a
; doubled ';;' or a ',' between commands is ERR 5 (measured) -- which falls out
; of consuming at most one here and letting the next dispatch reject the rest.
gdo_next:
                call    gdrw_peek           ; A = the next char (peek does not advance)
                jr      c,gdo_frame_end
                cp      ';'
                jp      nz,gdo_loop
                call    gdrw_getc           ; consume the terminator
                jp      gdo_loop

; --- a frame ran out: pop back to the X that pushed it, or finish -----------
gdo_frame_end:
                ld      a,(GFX_DFTOP)
                dec     a
                jr      z,gdo_done          ; frame 0 exhausted -> the statement is done
                ld      (GFX_DFTOP),a
                dec     a
                add     a,a
                add     a,a                 ; 4 B per saved frame
                ld      e,a
                ld      d,0
                ld      hl,GFX_DFSTK
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      (GFX_DPTR),de       ; the outer frame's cursor (past its ';')
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      (GFX_DEND),de
                jp      gdo_loop
gdo_done:
                xor     a
                ld      (GFX_DREQ),a        ; nothing left to resolve -> the resident stops
                di                          ; leave the EI region before returning via CALSLT
                ret

; --- exit to the resident to have ONE substitution resolved --------------
; in: A = the request kind (1 = int, 2 = string). The name text is already in
; GFX_DEXP. The cursor rewinds to the command start, so the re-entry re-parses
; this command with the value banked.
gdo_want:
                ld      (GFX_DREQ),a
                ld      hl,(GFX_DCMD)
                ld      (GFX_DPTR),hl
                ld      sp,(GFX_DSP)        ; reached from deep inside the parser
                di
                ret

; --- X expr$; -- execute a substring -----------------------------------------
; It executes, continues after the ';', nests, state set inside it persists on
; return, and an empty string is a no-op. Pushing a frame gives all of these:
; the persistent S/A/colour cells are never saved.
gdo_x:
                call    gdrw_sub_scan       ; text -> GFX_DEXP; cursor past the ';';
                                            ; CF=1 iff a resolved value is waiting
                jr      c,gdo_x_have
                ld      a,2                 ; ask the resident for a STRING
                jr      gdo_want
gdo_x_have:
                ld      (GFX_DVAL),hl       ; the string's body address
                ld      a,(GFX_DSUBLEN)
                ld      (GFX_DVLEN),a
                or      a
                jr      z,gdo_next          ; empty string -> nothing to execute
                call    gdrw_pushframe
                jp      gdo_loop
; ---------------------------------------------------------------------------
; gdrw_pushframe -- make the string at (GFX_DVAL, GFX_DVLEN bytes) the current
; frame, saving the outer frame's cursor. The frame is the string's own body,
; read in place, as the VG-8020 reads it: no allocation happens during a DRAW (a substitution only
; resolves a variable reference), so no body moves.
; ---------------------------------------------------------------------------
; Evidence: evidence/drawalloc_probe.out, evidence/drawbuf_probe.out, evidence/drawinplace_before.out.
gdrw_pushframe:
                ld      a,(GFX_DFTOP)
                or      a
                jr      z,gpf_no_save       ; frame 0 has no outer frame to save
                cp      GFX_DFCAP
                jp      nc,gdrw_err5        ; X nested too deep
                dec     a
                add     a,a
                add     a,a
                ld      e,a
                ld      d,0
                ld      hl,GFX_DFSTK
                add     hl,de
                ld      de,(GFX_DPTR)
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                ld      de,(GFX_DEND)
                ld      (hl),e
                inc     hl
                ld      (hl),d
gpf_no_save:
                ld      a,(GFX_DFTOP)
                inc     a
                ld      (GFX_DFTOP),a
                ld      hl,(GFX_DVAL)
                ld      (GFX_DPTR),hl       ; the frame starts at the body itself
                ld      a,(GFX_DVLEN)
                ld      e,a
                ld      d,0
                add     hl,de
                ld      (GFX_DEND),hl       ; ...and ends after its last byte
                ret

; ---------------------------------------------------------------------------
; gdrw_sub_scan -- at a `=`/`X` argument: copy the text up to the next ';' into
; GFX_DEXP (NUL-terminated) and advance the cursor past that ';'. No ';' before
; the frame ends -> ERR 5.
; out: CF=1 and HL = the value the resident already resolved for this position;
;      CF=0 if it has not been resolved yet (the caller must request it).
; ---------------------------------------------------------------------------
gdrw_sub_scan:
                ld      de,GFX_DEXP
                ld      b,GFX_DEXP_CAP
gss_lp:
                call    gdrw_peek_raw       ; the name is DATA: no upcasing
                jr      c,gdrw_err5         ; frame ended with no ';'
                cp      ';'
                jr      z,gss_end
                ld      (de),a
                inc     de
                call    gdrw_bump
                djnz    gss_lp
                jr      gdrw_err5           ; longer than the expression scratch
gss_end:
                call    gdrw_bump           ; consume the ';'
                xor     a
                ld      (de),a              ; NUL-terminate for the resident's eval
; A substitution is a variable reference only: a number, `(`, a string literal,
; a sign or an empty text is ERR 5 (the resident's eval would accept some).
; All of those start below 'A'; a name, upper or lower case, does not.
; Evidence: evidence/drawsub_probe.py.
                ld      a,(GFX_DEXP)
                cp      'A'
                jr      c,gdrw_err5
                ; --- is this position's value already resolved? ---
                ld      a,(GFX_DSUBI)
                ld      c,a
                ld      a,(GFX_DSUBN)
                cp      c
                ret     z                   ; CF=0: not yet; the caller requests it
                ld      a,c
                add     a,a
                ld      e,a
                ld      d,0
                ld      hl,GFX_DSUB
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      a,c
                inc     a
                ld      (GFX_DSUBI),a       ; this slot is now consumed
                ex      de,hl               ; HL = the banked value
                scf
                ret

; --- M: absolute when the first operand has no sign prefix, relative when it is
; '+'/'-' prefixed, and then the second operand's prefix is optional (`M+20,10`
; is relative in both axes, `M20,+10` absolute in both).
gdo_m:
                call    gdrw_arg_signed     ; HL = GFX_DARG, A = 1 iff a sign was present
                push    hl
                push    af
                call    gdrw_getc           ; (ran off the end -> ERR 5, inside getc)
                cp      ','
                jr      nz,gdrw_err5        ; no 2nd operand -> ERR 5
                call    gdrw_arg_signed
                pop     af
                pop     de                  ; DE = the first operand, HL = the second
                or      a
                jr      z,gdo_m_abs         ; no sign on operand 1 -> absolute move
                ; --- relative: both operands are scaled AND rotated ---
                push    hl
                ex      de,hl
                call    gdrw_scale_hl
                ld      (GFX_DDX),hl
                pop     hl
                call    gdrw_scale_hl
                ld      (GFX_DDY),hl
                jp      gdo_rel_go          ; rotate + move, shared with U..H
gdo_m_abs:
                call    gdrw_move_abs
                jp      gdo_next

; ---------------------------------------------------------------------------
; gdrw_err5 -- every parse/range rejection lands here. The tenant's entry SP is
; restored so a helper nested any number of calls deep can just jump here.
gdrw_err5:
                ld      sp,(GFX_DSP)
                ld      a,5                 ; Illegal function call
                ld      (GFX_RES),a
                jp      gdo_done

; --- direction letters, and their unit vectors (E F G H move in BOTH axes) ---
gdrw_dirtab:    db      'U', 'D', 'L', 'R', 'E', 'F', 'G', 'H'
gdrw_dirvec:    db      0,-1                ; U
                db      0,1                 ; D
                db      -1,0                ; L
                db      1,0                 ; R
                db      1,-1                ; E
                db      1,1                 ; F
                db      -1,1                ; G
                db      -1,-1               ; H

; ---------------------------------------------------------------------------
; gdrw_axis -- in: A = a unit sign (-1/0/+1), GFX_DARG = distance.
; out: HL = sign * distance. Clobbers A/DE.
; ---------------------------------------------------------------------------
gdrw_axis:
                ld      hl,0
                or      a
                ret     z                   ; sign 0 -> no motion on this axis
                ld      hl,(GFX_DARG)
                inc     a
                ret     nz                  ; sign was +1 (A was $FF+1=0 only for -1)
                jr      gdrw_negate_hl      ; sign -1 -> HL = -distance

; ---------------------------------------------------------------------------
; gdrw_rotate -- apply the persistent angle to (GFX_DDX,GFX_DDY). One 90-degree
; step is (dx,dy) -> (dy,-dx): A1 turns U into L and E into H.
gdrw_rotate:
                ld      a,(GFX_DANGLE)
                or      a
                ret     z
                ld      b,a
gdrw_rot_step:
                ld      de,(GFX_DDX)        ; DE = the old dx
                ld      hl,(GFX_DDY)
                ld      (GFX_DDX),hl        ; dx' = dy
                ex      de,hl
                call    gdrw_negate_hl      ; (touches A/HL only: B survives)
                ld      (GFX_DDY),hl        ; dy' = -dx
                djnz    gdrw_rot_step
                ret

; ---------------------------------------------------------------------------
; gdrw_negate_hl -- HL = -HL.
; ---------------------------------------------------------------------------
gdrw_negate_hl:
                ld      a,h
                cpl
                ld      h,a
                ld      a,l
                cpl
                ld      l,a
                inc     hl
                ret

; ---------------------------------------------------------------------------
; gdrw_scale -- scale GFX_DARG by the S setting:
;
;     distance = signed16( (n * S) mod 65536 ) / 4, truncating toward zero
;
; in/out: GFX_DARG. The product is taken mod 65536 on purpose: that wrap makes
; `U32767` move down one pixel. Two departures from the one-line model
; (measured on both references; docs/spec-basic-lineerr.md §12):
;
;   * S = 0 means never set, not `S4`: the multiply does not run until an `S`
;     has executed (`DRAW"BU40000"` moves 40000, `DRAW"S4BU40000"` moves 7232).
;     The cell starts at 0 and `gdo_s` maps `S0` to 4, so no explicit `S`
;     collides with the sentinel.
;   * The sign boundary is $8001, not $8000: $FFFC reads as -4 but $8000 reads
;     as +32768 ($8000 is the one 16-bit value equal to its own negation).
;
; The state is global, not per substring: an `S` inside an `X` substring persists
; after it returns, an outer `S` applies inside, and the `=V;` substitution path
; behaves as a literal count. Nothing here may be re-scoped per substring or
; re-armed per substitution (docs/spec-basic-lineerr.md §12.9).
;
; gdrw_scale_hl -- the same with HL in: stores HL to GFX_DARG first. Both entries
; return HL = GFX_DARG.
; ---------------------------------------------------------------------------
gdrw_scale_hl:
                ld      (GFX_DARG),hl
gdrw_scale:
                ld      a,(GFX_DSCALE)
                or      a
                ret     z                   ; never set: GFX_DARG passes straight through
                                            ; GFX_DARG passes straight through
                ld      de,(GFX_DARG)
                ld      hl,0
                ld      b,a
gdrw_sc_mul:
                add     hl,de               ; HL = n * S, mod 65536 by construction
                djnz    gdrw_sc_mul
                bit     7,h
                jr      nz,gdrw_sc_neg
gdrw_sc_pos:
                srl     h                   ; non-negative: a plain logical >>2
                rr      l
                srl     h
                rr      l
                jr      gdrw_sc_store
gdrw_sc_neg:
                call    gdrw_negate_hl      ; negative: divide the magnitude, then negate
                bit     7,h                 ; ...unless it is still
                jr      nz,gdrw_sc_pos      ; negative ($8000 alone), which reads as +32768
                                            ; on both references
                srl     h                   ; truncation toward zero (S3U-10 gives 7, not 8)
                rr      l
                srl     h
                rr      l
                call    gdrw_negate_hl
gdrw_sc_store:
                ld      (GFX_DARG),hl
                ret

; ---------------------------------------------------------------------------
; gdrw_move_rel -- target = cursor + (GFX_DDX,GFX_DDY), then draw/move.
; ---------------------------------------------------------------------------
gdrw_move_rel:
                ld      hl,(GRPACX)
                ld      de,(GFX_DDX)
                add     hl,de
                push    hl
                ld      hl,(GRPACY)
                ld      de,(GFX_DDY)
                add     hl,de
                pop     de
                ; fall through

; ---------------------------------------------------------------------------
; gdrw_move_abs -- draw (unless B) from the cursor to the target, DE = x and HL = y, then
; advance the cursor (unless N).
;
; Both endpoints are clamped to the screen before rasterising, as LINE does; the
; ideal line is never clipped. GRPAC still follows the unclipped coordinate
; (`DRAW"BM300,250"` leaves GRPACX/GRPACY on 300/250), so the clamp sits below
; gdrw_move_rel's target arithmetic, and gdrw_mv_cursor takes the raw target.
; ---------------------------------------------------------------------------
; Evidence: evidence/drawclamp_char.py.
gdrw_move_abs:
                ld      a,(GFX_DFB)
                or      a
                jr      nz,gdrw_mv_cursor   ; B prefix: move only, GXPOS untouched
                push    hl
                push    de
                ld      (GFX_Y2),hl
                ld      (GFX_X2),de
                ld      hl,(GRPACX)
                ld      (GFX_X1),hl
                ld      hl,(GRPACY)
                ld      (GFX_Y1),hl
                call    gdrw_segment
                pop     de
                pop     hl
gdrw_mv_cursor:
                ld      a,(GFX_DFN)
                or      a
                ret     nz                  ; N prefix: the position does not advance
                ld      (GRPACX),de
                ld      (GRPACY),hl
                ret

; ---------------------------------------------------------------------------
; gdrw_gxpos -- the GXPOS/GYPOS residue after a drawn segment: the pending-target
; cells end at whichever endpoint has the greater y, ties going to the target. A
; downward or horizontal move leaves the target there, an upward move leaves the
; start.
;
; The cells take the clamped endpoint (GFX_X2/Y2 and GFX_X1/Y1 after
; gfx_clamp_coords), not the raw one: `DRAW"A0S4M300,250"` from (10,10) leaves
; GXPOS/GYPOS on 255/191 while GRPACX/GRPACY keep 300/250. Clamping is monotonic,
; so clamp-then-compare agrees with compare-then-clamp, ties included. SCREEN 3
; leaves them in blocks of 4 x 4. gfx_draw_seg only reads these four cells.
; ---------------------------------------------------------------------------
; Evidence: evidence/drawclamp_wa2.py, evidence/circgrp1_probe.out.
gdrw_gxpos:
    IF DEFINED MSX2_BASIC
                ld      a,(SCRMOD)
                cp      5
                jr      c,gdrw_gx_lower
                ld      hl,(GRPACX)         ; SCREEN 5 and up: always the start, not clamped
                ld      (GXPOS),hl
                ld      hl,(GRPACY)
                ld      (GYPOS),hl
                ret
gdrw_gx_lower:
    ENDIF
                ld      hl,(GFX_Y2)         ; the CLAMPED target y
                ld      de,(GFX_Y1)         ; the CLAMPED start y
                or      a
                sbc     hl,de               ; target.y - start.y
                ld      hl,(GFX_X2)
                ld      a,(GFX_Y2)
                jp      p,gdrw_gx_store
                ld      hl,(GFX_X1)         ; target is HIGHER up -> the start wins
                ld      a,e
gdrw_gx_store:
                ld      e,a
                call    gfx_is_mc
                jr      nz,gdrw_gx_keep
                srl     l                   ; SCREEN 3: in blocks of 4 x 4
                srl     l
                srl     e
                srl     e
gdrw_gx_keep:
                ld      d,0
                ld      (GXPOS),hl
                ld      (GYPOS),de
                ret

; ---------------------------------------------------------------------------
; Buffer walking. GFX_DPTR is the cursor, GFX_DEND one past the last byte.
;   gdrw_peek  -- A = the next char (upcased), whitespace skipped, cursor unmoved;
;                 CF=1 at the end
;   gdrw_getc  -- the same, and consumes it (a fetch past the end is ERR 5: it
;                 means a command's required argument ran off the end)
;   gdrw_peek_raw -- no skipping or upcasing: gdrw_sub_scan walks a `=var;`
;                 expression with it, and that text is data whose spaces the
;                 resident's evaluator must see.
; Whitespace is skipped before every character fetch, not just between commands:
; `DRAW"R 10"`, `DRAW"R1 0"` (= R10) and `DRAW"M 53,37"` all parse.
; All preserve BC/DE/HL: the decimal accumulator in gdrw_arg_try runs in DE
; across these calls.
; ---------------------------------------------------------------------------
gdrw_peek_raw:
                push    hl
                push    de
                ld      hl,(GFX_DPTR)
                ld      de,(GFX_DEND)
                or      a
                sbc     hl,de               ; CF=1 iff cursor < end
                ccf                         ; -> CF=1 iff cursor >= end (exhausted)
                jr      c,gdrw_pk_out
                ld      hl,(GFX_DPTR)
                ld      a,(hl)
                or      a                   ; CF=0: a character was returned
gdrw_pk_out:
                pop     de                  ; (pop does not disturb the flags)
                pop     hl
                ret
gdrw_peek:
                call    gdrw_peek_raw
                ret     c
                cp      ' '                 ; whitespace is skipped before every fetch
                jr      z,gdrw_pk_ws
                cp      9                   ; `DRAW"R1 0"` is R10 on both references
                jr      z,gdrw_pk_ws
                cp      'a'
                jr      c,gdrw_pk_ok
                cp      'z'+1
                jr      nc,gdrw_pk_ok
                sub     32                  ; lowercase letters are accepted
gdrw_pk_ok:
                or      a                   ; CF=0
                ret
gdrw_pk_ws:
                call    gdrw_bump           ; consume it and look again
                jr      gdrw_peek
gdrw_bump:
                push    hl
                ld      hl,(GFX_DPTR)
                inc     hl
                ld      (GFX_DPTR),hl
                pop     hl
                ret
gdrw_getc:
                call    gdrw_peek
                jp      c,gdrw_err5         ; ran off the end mid-command -> ERR 5
                push    af
                call    gdrw_bump
                pop     af
                ret

; ---------------------------------------------------------------------------
; Argument parsing.
;   gdrw_arg_opt    -- optional: a missing argument means 1 (bare `U` = 1)
;   gdrw_arg_req    -- required: a missing argument is ERR 5 (bare `S`/`A`/`C`)
;   gdrw_arg_signed -- required, and returns A=1 iff a '+'/'-' sign was present
;                      (that makes `M` relative)
;   gdrw_arg_byte   -- gdrw_arg_req, then 0..255 or ERR 5; A = the value, CF=0
; All leave the value in GFX_DARG and in HL. A value is decimal digits or the
; resident pre-pass's GFX_DESC escape (a resolved `=var;`), optionally signed.
; A decimal value above 65535 is ERR 5.
; ---------------------------------------------------------------------------
gdrw_arg_opt:
                call    gdrw_arg_try
                ret     c                   ; got one
                ld      hl,1
                ld      (GFX_DARG),hl       ; absent -> 1
                ret
gdrw_arg_req:
                call    gdrw_arg_try
                ret     c
                jp      gdrw_err5           ; required argument missing
gdrw_arg_signed:
                call    gdrw_arg_try
                jp      nc,gdrw_err5
                ld      a,(GFX_DTMP)        ; gdrw_arg_try stashed the sign-seen flag
                ret
gdrw_arg_byte:
                call    gdrw_arg_req        ; HL = GFX_DARG
                ld      a,h
                or      a
                jp      nz,gdrw_err5        ; >255 or negative -> ERR 5
                ld      a,l
                ret

; gdrw_arg_try -- CF=1 if an argument was parsed (into GFX_DARG, and HL =
; GFX_DARG), CF=0 if the next token is not one. Clobbers DE. GFX_DTMP = 1 iff a
; sign prefix was present.
gdrw_arg_try:
                xor     a
                ld      (GFX_DTMP),a        ; no sign seen yet
                ld      (GFX_DTMP+1),a      ; ...and not negative
                call    gdrw_peek
                jr      c,gdrw_at_none      ; end of buffer -> there is no argument
                cp      '+'
                jr      z,gdrw_at_sign
                cp      '-'
                jr      nz,gdrw_at_body
                ld      a,1
                ld      (GFX_DTMP+1),a      ; negate at the end
gdrw_at_sign:
                call    gdrw_getc           ; consume the sign
                ld      a,1
                ld      (GFX_DTMP),a        ; a sign WAS present (M's abs/rel switch)
gdrw_at_body:
                call    gdrw_peek
                jp      c,gdrw_err5         ; a lone sign with no value -> ERR 5
                cp      '='
                jr      z,gdrw_at_sub
                cp      '0'
                jr      c,gdrw_at_none
                cp      '9'+1
                jr      nc,gdrw_at_none
                ; --- decimal digits ---
                ld      de,0
gdrw_at_digit:
                call    gdrw_peek
                jr      c,gdrw_at_end
                cp      '0'
                jr      c,gdrw_at_end
                cp      '9'+1
                jr      nc,gdrw_at_end
                call    gdrw_getc
                sub     '0'
                ld      c,a
                push    bc
                ld      h,d
                ld      l,e
                add     hl,hl               ; *2
                jp      c,gdrw_err5         ; > 65535 -> ERR 5
                ld      b,h
                ld      c,l
                add     hl,hl               ; *4
                jp      c,gdrw_err5
                add     hl,hl               ; *8
                jp      c,gdrw_err5
                add     hl,bc               ; *10
                jp      c,gdrw_err5
                pop     bc
                ld      b,0
                add     hl,bc               ; + the digit
                jp      c,gdrw_err5
                ex      de,hl
                jr      gdrw_at_digit
gdrw_at_sub:
                call    gdrw_getc           ; consume the '='
                call    gdrw_sub_scan       ; text -> GFX_DEXP; cursor past the ';'
                jr      c,gdrw_at_sub_have
                ld      a,1                 ; not resolved: request an int16 from
                jp      gdo_want            ; the resident; re-parse on re-entry
gdrw_at_end:
                ex      de,hl               ; HL = the decimal value (DE is clobbered)
gdrw_at_sub_have:
                ld      (GFX_DARG),hl       ; the banked, already-coerced int16
                ld      a,(GFX_DTMP+1)      ; (HL = GFX_DARG from here to the exit)
                or      a
                jr      z,gdrw_at_ok
                call    gdrw_negate_hl
                ld      (GFX_DARG),hl
gdrw_at_ok:
                scf                         ; CF=1: an argument was parsed
                ret
gdrw_at_none:
                ld      a,(GFX_DTMP)
                or      a
                jp      nz,gdrw_err5        ; a sign with no number -> ERR 5
                ret                         ; CF=0 (the `or a`): no argument here

; ===========================================================================
; PUT SPRITE in SCREEN 1 to 3 (docs/spec-basic-graphics-g7.md). GFX_OP = 9.
; ===========================================================================
; gfx_spr_attr merges the given arguments into the attribute entry for plane GFX_SN.
; The resident half evaluates; decided here are the entry address, the domain checks
; (returned as GFX_RES = 5), the early-clock rule for a negative x, the x4 pattern scaling
; in 16x16 mode, and the merge that makes an omitted argument keep the byte already there.
;
; VRAM access uses the di-guarded gfx_vram_wr / gfx_vram_rd, so each byte's
; address latch is atomic against the ISR. These run under
; the DI CALSLT entered with. Clean-room: own design; table addresses and the VDP
; port contract are published hardware documentation, the behavioural rules come
; from black-box measurement. No disassembly.

; --- gvw_body / gvr_body: move B bytes between VRAM (HL) and RAM (DE) -------
; Evidence: evidence/g7_sprite_notes.md.
gvw_body:
                ld      a,(de)
                ld      c,a
                call    gfx_vram_wr         ; di-guarded byte (HL/BC/DE preserved)
                inc     hl
                inc     de
                djnz    gvw_body
                ret
gvr_body:
                call    gfx_vram_rd         ; A = VRAM[HL], di-guarded
                ld      (de),a
                inc     hl
                inc     de
                djnz    gvr_body
                ret

gfx_spr_err5:
                ld      a,5                 ; the resident raises this as ERR 5
                ld      (GFX_RES),a
                scf
                ret

; --- gfx_spr_attr: GFX_OP = 9, PUT SPRITE ----------------------------------
; A read-modify-write of the 4-byte entry [y][x][pattern][colour]: every argument
; but the plane is optional and an omitted one keeps the byte already there.
; Coordinates are stored mod 256, with no clip and no error.
gfx_spr_attr:
                ld      hl,(GFX_SN)
                ld      a,h
                or      a
                jr      nz,gfx_spr_err5
                ld      a,l
                cp      32
                jr      nc,gfx_spr_err5     ; plane > 31 -> ERR 5
                ld      h,0
                add     hl,hl
                add     hl,hl
                ld      de,GFX_SATR_BASE
                add     hl,de
                push    hl                  ; [entry address]
                ld      de,GFX_VBUF
                ld      b,4
                call    gvr_body            ; the merge base = the current entry
                ld      a,(GFX_SFLAGS)
                bit     0,a
                jr      z,gsat_colour       ; coordinates omitted -> keep y AND x
                ld      a,(GYPOS)
                ld      (GFX_VBUF),a        ; y, mod 256
                ld      a,(GFX_VBUF+3)
                and     $7F                 ; x >= 0 clears the early-clock bit again
                ld      c,a
                ld      hl,(GXPOS)
                ld      a,h
                or      a
                jp      p,gsat_xpos
                ld      a,l                 ; negative x: attr_x = (x + 32) AND $FF ...
                add     a,32
                ld      l,a
                ld      a,c
                or      $80                 ; ... and the early-clock bit goes on
                ld      c,a
gsat_xpos:
                ld      a,l
                ld      (GFX_VBUF+1),a
                ld      a,c
                ld      (GFX_VBUF+3),a
gsat_colour:
                ld      a,(GFX_SFLAGS)
                bit     1,a
                jr      z,gsat_pattern
                ld      hl,(GFX_SC)
                ld      a,h
                or      a
                jr      nz,gsat_err5
                ld      a,l
                cp      16
                jr      nc,gsat_err5        ; colour > 15 -> ERR 5
                ld      c,a
                ld      a,(GFX_VBUF+3)
                and     $80                 ; keep the early-clock bit just computed
                or      c
                ld      (GFX_VBUF+3),a
gsat_pattern:
                ld      a,(GFX_SFLAGS)
                bit     2,a
                jr      z,gsat_store
                ld      hl,(GFX_SPATN)
                ld      a,h
                or      a
                jr      nz,gsat_err5        ; negative / > 255 -> ERR 5
                ld      a,(RG1SAV)
                and     $02
                ld      a,l
                jr      z,gsat_pat_ok       ; 8x8: stored as-is, domain 0..255
                cp      64
                jr      nc,gsat_err5        ; 16x16: domain 0..63 ...
                add     a,a                 ; ... and the stored byte is 4n
                add     a,a
gsat_pat_ok:
                ld      (GFX_VBUF+2),a
gsat_store:
                pop     hl                  ; [entry address]
                ld      de,GFX_VBUF
                ld      b,4
                jp      gvw_body
gsat_err5:
                pop     hl                  ; drop the guarded entry address
                jp      gfx_spr_err5

; --- gfx_spr_xsave / gfx_spr_xrest: GFX_OP = 10 / 11 -----------------------
; A mode set initialises the 32 attribute entries to y=209, pattern=plane and
; colour=FORCLR and leaves the x byte alone, so a stale x survives `SCREEN 2`.
; C-BIOS CHGMOD does the same except that it also zeroes x. The resident
; brackets its CHGMOD with these two: snapshot the 32 x bytes into GFX_VBUF,
; then put them back.
; Evidence: evidence/g7_chgmod_init.py.
gfx_spr_xsave:
                ld      hl,GFX_SATR_BASE+1  ; the x byte of plane 0
                ld      de,GFX_VBUF
                ld      b,32
gsxs_lp:
                call    gfx_vram_rd
                ld      (de),a
                inc     de
                jr      gsxs_step
gfx_spr_xrest:
                call    gfx_spr_size_apply  ; re-apply SCREEN's sprite-size bits, which
                                            ; CHGMOD has just overwritten in register 1
                ld      hl,GFX_SATR_BASE+1
                ld      de,GFX_VBUF
                ld      b,32
gsxr_lp:
                ld      a,(de)
                ld      c,a
                call    gfx_vram_wr
                inc     de
                inc     hl                  ; 4 bytes per attribute entry
                inc     hl
                inc     hl
                inc     hl
                djnz    gsxr_lp
                ret
gsxs_step:
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                djnz    gsxs_lp
                ret

; --- gfx_spr_size_apply: GFX_OP = 12 -- SCREEN's sprite size -> VDP register 1
; The size bits live in RG1SAV 1..0 and must survive CHGMOD, which rewrites the
; register. The write is a direct port pair (a page-0 tenant has no BIOS);
; RG1SAV is updated to match, so the entry-size and pattern-scaling paths agree.
gfx_spr_size_apply:
                ld      a,(RG1SAV)
                and     $FC
                ld      c,a
                ld      a,(GFX_SSIZE)
                and     $03
                or      c
                ld      (RG1SAV),a
                di                          ; the 2-byte register write is one latch unit
                out     (VDP_ADDR),a
                ld      a,$81               ; $80 | 1 = "write VDP register 1"
                out     (VDP_ADDR),a
                ei
                ret

; ===========================================================================
; G8 -- VDP(n)= and BASE(n)= (docs/spec-basic-graphics-g8.md).
; The read halves are resident; only the writes land here, because only this
; island owns the VDP ports. Both ops take the index in GFX_G8N and the value in
; GFX_G8V and report a domain miss as GFX_RES = the ERR code, 0 = ok.
; ===========================================================================

; --- gfx_vdp_wr: GFX_OP = 13 -- VDP(n) = v ---------------------------------
; n in 0..7 (VDP(8) is the read-only status copy -> ERR 5), v in 0..255 after
; the resident's truncating coercion. The write updates the RAM mirror and the
; chip: a mirror-only write would pass every read-back while doing nothing.
gfx_vdp_wr:
                ld      hl,(GFX_G8N)
                ld      de,(GFX_G8V)
                ld      a,h
                or      a
                jr      nz,g8_err5          ; index outside 0..255 -> ERR 5
                ld      a,l
                cp      8
                jr      nc,g8_err5          ; 8 (read-only) and beyond -> ERR 5
                ld      a,d
                or      a
                jr      nz,g8_err5          ; value outside 0..255 -> ERR 5
                ld      c,l                 ; C = register number
                ld      a,e                 ; A = value
                jr      g8_wrvdp

g8_err5:
                ld      a,5                 ; Illegal function call
                ld      (GFX_RES),a
                ret

; --- g8_wrvdp: A -> VDP register C, RAM mirror included --------------------
; The WRTVDP contract, reimplemented for a page-0 island (no BIOS to call). The
; two port writes are one latch unit, so an ISR status read cannot land between
; them. Clobbers HL, B.
g8_wrvdp:
                ld      hl,RG0SAV
                ld      b,0
                add     hl,bc
                ld      (hl),a              ; mirror first: readers see the new value
                di
                out     (VDP_ADDR),a
                ld      a,c
                or      $80                 ; $80 | n = "write VDP register n"
                out     (VDP_ADDR),a
                ei
                ret

; --- gfx_base_wr: GFX_OP = 14 -- BASE(n) = v -------------------------------
; Validate, store the word, and reprogram R0..R6 only when the slot's group is
; the current screen mode.
gfx_base_wr:
                ld      hl,(GFX_G8N)
                ld      a,h
                or      a
                jr      nz,g8_err5
                ld      a,l
                cp      20
                jr      nc,g8_err5          ; n outside 0..19 -> ERR 5
                call    g8_group            ; A = n mod 5 (slot kind), B = group
                ld      c,a                 ; C = slot kind
                ld      de,(GFX_G8V)
                ld      a,d
                and     $C0
                jr      nz,g8_err5          ; negative or >= $4000 -> ERR 5
                call    g8_grain            ; HL = grain-1, the alignment mask
                ld      a,e
                and     l
                jr      nz,g8_err5
                ld      a,d
                and     h
                jr      nz,g8_err5          ; not a multiple of the grain -> ERR 5

                ld      hl,(GFX_G8N)
                add     hl,hl
                ld      bc,BASETAB
                add     hl,bc
                ld      (hl),e
                inc     hl
                ld      (hl),d

                ld      a,(GFX_G8N)
                call    g8_group            ; B = the slot's group
                ld      a,(SCRMOD)
                cp      b
                ret     nz                  ; cross-group write: stored, nothing programmed
                ; fall through with A = SCRMOD

; --- g8_reprogram: program R0..R6 from a group's five table words ----------
; IN: A = the current screen mode. The source group is g8_gmap[mode], not the
; mode itself: SCREEN 1 programs from group 2 and SCREEN 2 from group 3, ignoring
; the register the written slot owns (as the reference does). R7 is untouched
; and R0/R1 keep every non-mode bit, so a `SCREEN 2,1` sprite size survives a
; BASE write.
g8_reprogram:
                ld      hl,g8_gmap
                ld      e,a
                ld      d,0
                add     hl,de
                ld      a,(hl)              ; A = source group g
                ld      (GFX_G8N),a         ; stash the group: the mask and mode-bit choices below need it


                ; IX = BASETAB + 10g (the group's five words)
                ld      l,a
                ld      h,0
                ld      d,h
                ld      e,l
                add     hl,hl               ; 2g
                add     hl,hl               ; 4g
                add     hl,de               ; 5g
                add     hl,hl               ; 10g
                ld      de,BASETAB
                add     hl,de
                push    hl
                pop     ix
; --- R2..R6, each the group's word divided by its granularity (unrolled)
                ld      l,(ix+0)
                ld      h,(ix+1)
                ld      b,10
                ld      c,2                 ; R2 = name / $400
                call    g8_wrshifted
                ld      l,(ix+2)
                ld      h,(ix+3)
                ld      b,6
                ld      c,3                 ; R3 = colour / $40
                call    g8_wrshifted
                ld      l,(ix+4)
                ld      h,(ix+5)
                ld      b,11
                ld      c,4                 ; R4 = pattern generator / $800
                call    g8_wrshifted
                ld      l,(ix+6)
                ld      h,(ix+7)
                ld      b,7
                ld      c,5                 ; R5 = sprite attribute / $80
                call    g8_wrshifted
                ld      l,(ix+8)
                ld      h,(ix+9)
                ld      b,11
                ld      c,6                 ; R6 = sprite pattern generator / $800
                call    g8_wrshifted
                ; --- R0/R1: mode bits only, everything else preserved
                ld      a,(RG0SAV)
                and     $FD                 ; clear M3
                ld      e,a
                ld      a,(GFX_G8N)
                cp      2
                ld      a,e
                jr      nz,g8_rp_r0
                or      $02                 ; GRAPHIC 2 -> M3
g8_rp_r0:
                ld      c,0
                call    g8_wrvdp
                ld      a,(RG1SAV)
                and     $E7                 ; clear M1 (bit 4) and M2 (bit 3)
                ld      e,a
                ld      a,(GFX_G8N)
                or      a
                jr      nz,g8_rp_notext
                ld      a,e
                or      $10                 ; group 0 (text) -> M1
                jr      g8_rp_r1
g8_rp_notext:
                cp      3
                ld      a,e
                jr      nz,g8_rp_r1
                or      $08                 ; group 3 (multicolor) -> M2
g8_rp_r1:
                ld      c,1
                jp      g8_wrvdp

; --- g8_wrshifted: HL >> B -> VDP register C (with GRAPHIC 2's low bits) ---
; In GRAPHIC 2 the colour register's low 7 bits and the pattern-generator
; register's low 2 bits must all be 1 (TMS9918A contract: colour $2000 -> $FF,
; pattern $0000 -> $03). Only a group-2 reprogram sees that; every other group
; divides plainly. Clobbers A, B, HL.
g8_wrshifted:
                srl     h
                rr      l
                djnz    g8_wrshifted
                ld      a,l
                push    af
                ld      a,(GFX_G8N)         ; the source group
                cp      2
                jr      nz,g8_ws_plain
                ld      a,c
                cp      3
                jr      z,g8_ws_colour
                cp      4
                jr      nz,g8_ws_plain
                pop     af
                or      $03                 ; pattern generator
                jp      g8_wrvdp
g8_ws_colour:
                pop     af
                or      $7F                 ; colour table
                jp      g8_wrvdp
g8_ws_plain:
                pop     af
                jp      g8_wrvdp

; --- g8_group: A = n (0..19) -> A = n mod 5, B = n / 5 ---------------------
; A compare ladder over a bounded index: no divide.
g8_group:
                ld      b,0
g8_grp_lp:
                cp      5
                ret     c
                sub     5
                inc     b
                jr      g8_grp_lp

; --- g8_grain: B = group, C = slot kind -> HL = grain-1 (alignment mask) ---
; name $400, colour $80, pattern $800, sprite attribute $80, sprite pattern
; $800 -- except that in group 2 the colour and pattern bases are $2000-granular.
; Preserves BC/DE.
g8_grain:
                push    de
                ld      hl,g8_graintab
                ld      d,0
                ld      e,c
                add     hl,de
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl               ; HL = the plain grain mask
                ld      a,b
                cp      2
                jr      nz,g8_gr_done
                ld      a,c
                cp      1
                jr      z,g8_gr_g2
                cp      2
                jr      nz,g8_gr_done
g8_gr_g2:
                ld      hl,$1FFF            ; group 2 colour/pattern: $2000-granular
g8_gr_done:
                pop     de
                ret

; The screen mode -> the group the reprogram reads. Modes 0 and 3 read their own;
; SCREEN 1 reads group 2 and SCREEN 2 reads group 3.
g8_gmap:        db      0, 2, 3, 3
g8_graintab:    dw      $03FF, $007F, $07FF, $007F, $07FF; ---------------------------------------------------------------------------
; gfx_clamp_coords -- clamp GFX_X1/Y1/X2/Y2 in place: X to 0..255, Y to
; 0..191 (docs/spokeline-msx1-characterization.md). Both endpoints of every line are
; clamped to the screen before rasterising; the ideal line is not clipped. Covers LINE segments, CIRCLE spokes
; (the centre clamps too) and BOX outlines (box fill is clamp-invariant). A fully
; off-screen LINE or BOX lights exactly one pixel at (255,191). DRAW reaches it
; through gdrw_move_abs. Clobbers A, B, C, DE, HL.
; ---------------------------------------------------------------------------
gfx_clamp_coords:
    IF DEFINED MSX2_BASIC
                ld      a,(SCRMOD)
                cp      5
                jp      nc,gfx_clamp_vdp
    ENDIF
                ld      hl,GFX_X1           ; X1,Y1,X2,Y2 -- contiguous int16s
                ld      b,4
gcc_lp:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = coord, HL -> its high byte
                ld      a,255               ; max: the X rows (b=4, b=2)
                bit     0,b
                jr      z,gcc_max
                ld      a,191               ; max: the Y rows (b=3, b=1)
gcc_max:
                bit     7,d
                jr      nz,gcc_zero         ; negative -> clamp to 0
                inc     d
                dec     d
                jr      nz,gcc_hi           ; high byte set -> definitely > max
                ld      c,a
                ld      a,e
                cp      c
                ld      a,c
                jr      c,gcc_next          ; low < max -> in range
                jr      z,gcc_next          ; low == max -> in range
gcc_hi:
                ld      (hl),0              ; clamp to max: high 0, low max
                dec     hl
                ld      (hl),a
                inc     hl
                jr      gcc_next
gcc_zero:
                ld      (hl),0              ; clamp to 0
                dec     hl
                ld      (hl),0
                inc     hl
gcc_next:
                inc     hl                  ; -> the next cell's low byte
                djnz    gcc_lp
                ret

    IF DEFINED MSX2_BASIC
; ===========================================================================
; SCREEN 5 and up, for CIRCLE and DRAW: the VDP's commands. The other statements are in C-BIOS's sub-ROM.
; ===========================================================================
; The colour A as SETATR makes it: C-flag set if the mode does not have it. Clobbers L.
gfx_colour_mode:
                ld      l,a
                ld      a,(SCRMOD)
                cp      8
                jr      z,gcm_byte
                cp      6
                ld      a,l
                jr      z,gcm_sc6
                cp      16
                ccf
                ret
gcm_sc6:
                cp      32
                ccf
                ret     c
                cp      16
                jr      c,gcm_pair
                and     15
                ret
gcm_pair:
                and     3                   ; both of the pixels in the nibble
                ld      l,a
                add     a,a
                add     a,a
                add     a,l
                ret
gcm_byte:
                ld      a,l
                or      a
                ret

; The last X in HL. Clobbers A.
gfx_last_x:
                ld      hl,255
                ld      a,(SCRMOD)
                sub     6
                cp      2
                ret     nc
                inc     h                   ; SCREEN 6 and 7
                ret

; GFX_X1, Y1, X2 and Y2 to the nearest place on the screen. Clobbers all.
gfx_clamp_vdp:
                ld      bc,GFX_X1
                call    gcv_pair
gcv_pair:
                call    gfx_last_x
                call    gcv_one
                ld      hl,211
gcv_one:
                ld      a,(bc)
                ld      e,a
                inc     bc
                ld      a,(bc)
                ld      d,a
                dec     bc
                rla
                jr      nc,gcv_high
                ld      de,0                ; negative
gcv_high:
                or      a
                sbc     hl,de
                jr      nc,gcv_store
                add     hl,de
                ex      de,hl               ; beyond the last
gcv_store:
                ld      a,e
                ld      (bc),a
                inc     bc
                ld      a,d
                ld      (bc),a
                inc     bc
                ret

; Waits until the VDP is done with its last command. Interrupts are off on return. Clobbers A.
gfx_vdp_wait:
                di
                ld      a,2
                out     ($99),a
                ld      a,$80 + 15
                out     ($99),a
                in      a,($99)
                rrca
                ld      a,0
                out     ($99),a
                ld      a,$80 + 15
                out     ($99),a
                ret     nc
                ei
                jr      gfx_vdp_wait

; Writes to port C go to the VDP's registers from A on. Clobbers A, C.
gfx_vdp_from:
                out     ($99),a
                ld      a,$80 + 17
                out     ($99),a
                ld      c,$9B
                ret

; The segment GFX_X1/Y1 - GFX_X2/Y2, on the screen, with LOGOPR: from its upper end down, at equal height from the second
; point, as DOGRPH in C-BIOS's sub-ROM does. Clobbers everything.
gfx_seg_vdp:
                ld      hl,(GFX_X1)
                ld      bc,(GFX_X2)
                ld      a,(GFX_Y2)
                ld      e,a
                ld      a,(GFX_Y1)
                cp      e
                jr      c,gsv_down
                ld      d,a
                ld      a,e
                ld      e,d
                push    hl
                ld      h,b
                ld      l,c
                pop     bc
gsv_down:                                   ; from (HL,A) down to (BC,E)
                ld      d,a
                ld      a,e
                sub     d
                ld      e,a                 ; the height
                push    hl
                or      a
                sbc     hl,bc
                ld      b,0                 ; ARG: to the right
                jr      z,gsv_longer
                ld      b,4                 ; to the left
                jr      nc,gsv_longer
                ld      b,0
                xor     a
                sub     l
                ld      l,a
                sbc     a,a
                sub     h
                ld      h,a
gsv_longer:                                 ; HL = the width
                inc     h
                dec     h
                jr      nz,gsv_send
                ld      a,e
                cp      l
                jr      c,gsv_send
                ld      e,l                 ; the height is the longer, or as long
                ld      l,a
                inc     b
gsv_send:
                call    gfx_vdp_wait
                ld      a,36
                call    gfx_vdp_from
                ex      (sp),hl
                out     (c),l
                out     (c),h
                out     (c),d
                ld      a,($FAF6)           ; ACPAGE
                out     (c),a
                pop     hl
                out     (c),l
                out     (c),h
                out     (c),e
                xor     a
                out     (c),a
                ld      a,(GFX_C)
                out     (c),a
                out     (c),b
                ld      a,($FB02)           ; LOGOPR
                and     $0F
                or      $70                 ; LINE
                out     (c),a
                ei
                ret
    ENDIF
