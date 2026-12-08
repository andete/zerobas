; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; graphics.asm — the graphics engine, a page-0 sub-ROM tenant
; (SUBROM_IDX_GRAPHICS). graphics_tenant dispatches on GFX_OP: 0 the
; VDP-latch self-test (graphics_selftest), 1 PSET/PRESET (gfx_plot), 2 POINT,
; 3 LINE and the ,B / ,BF boxes (gfx_line_op), 4 CIRCLE with ellipses, arcs and
; spokes (gfx_circle_op), 5 PAINT (gfx_paint_op), 6 DRAW (gfx_draw_op, the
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
                dec     a
                jp      z,gfx_plot          ; GFX_OP == 1
                dec     a
                jp      z,gfx_point         ; GFX_OP == 2
                dec     a
                jp      z,gfx_line_op       ; GFX_OP == 3 (LINE / box)
                dec     a
                jp      z,gfx_circle_op     ; GFX_OP == 4 (CIRCLE)
                dec     a
                jp      z,gfx_paint_op      ; GFX_OP == 5 (PAINT)
                dec     a
                jp      z,gfx_draw_op       ; GFX_OP == 6 (DRAW)
                dec     a
                jp      z,gfx_spr_wpat      ; GFX_OP == 7 (SPRITE$(n)= pattern write)
                dec     a
                jp      z,gfx_spr_rpat      ; GFX_OP == 8 (SPRITE$(n) pattern read)
                dec     a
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
                ; asserted at the table.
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
; gfx_plot — GFX_OP=1: plot one SCREEN 2 pixel with the colour-clash RMW.
; The resident stub has range-checked the target (0..255 x 0..191) into
; GXPOS/GYPOS (low byte = coord) and the resolved colour into GFX_C. Reads the
; pattern and colour bytes first, applies gfx_color_rmw, then writes. Publishes
; CLOC/CMASK. Runs fully DI; returns nothing.
; ===========================================================================
gfx_plot:
                ; SCREEN 3: one nibble is both pixel and colour, so there is no
                ; clash. The tenant is entered under DI, which gfx_rmw_at_mc needs.
                call    gfx_is_mc
                jr      nz,gp_g2
                ld      a,(GXPOS)
                ld      e,a
                ld      a,(GYPOS)
                ld      d,a
                jr      gfx_rmw_at_mc       ; tail: publishes CLOC/CMASK itself
gp_g2:
                ; one DI around the whole RMW, as gfx_plot_cur
                ld      a,(GXPOS)           ; x (low byte; 0..255 guaranteed in-range)
                ld      e,a
                ld      a,(GYPOS)           ; y (low byte; 0..191)
                ld      d,a
    IF GFX_UNGUARDED = 0
                di
    ENDIF
                call    gfx_rmw_at
    IF GFX_UNGUARDED = 0
                ei
    ENDIF
                ret

gfx_point:                                  ; E = x, D = y (gfx_is_mc keeps them)
                ; POINT has no mode gate (the plotting ops do), so SCREEN 3 needs
                ; its own address model here: the SCREEN 2 model against MC VRAM
                ; would return a wrong colour with no error (measured: 1 here, 4 on both
                ; references; docs/screen3-scout-2026-08-22.md §5).
                call    gfx_is_mc
                jr      nz,gpt_g2
                call    gfx_point_mc
                ld      (GFX_RES),a
                ret
gpt_g2:
                call    gfx_calc_addr       ; HL = pattern addr, C = mask
                call    gfx_rd_raw          ; A = pattern byte (HL/BC/DE preserved -> C=mask)
                ld      d,a                 ; D = pattern byte
                ld      e,c                 ; E = mask
                ld      a,h                 ; colour addr = pattern addr + $2000
                add     a,$20               ; pattern high <= $17, so +$20 never carries out
                ld      h,a
                call    gfx_rd_raw          ; A = colour byte (D/E preserved)
                ld      c,a                 ; C = colour byte
                ld      a,d                 ; A = pattern byte
                ld      b,e                 ; B = mask
                call    gfx_point_extract   ; A = pixel colour nibble
                ld      (GFX_RES),a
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
; Evidence: scratchpad/drawclash_vram.out.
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

; ===========================================================================
; LINE (+ ,B / ,BF box) — GFX_OP=3; GFX_MODE selects segment/outline/fill.
; docs/spec-basic-graphics-g3.md. The tenant EIs at the top so a long draw keeps
; H.TIMI/JIFFY alive, and drops to a brief di only around each pixel's
; read-modify-write (gfx_plot_cur).
;
; Rasteriser (own design, host-fit to the VG-8020; spec §4.1): integer Bresenham,
; endpoints sorted so the major axis ascends
; (drawing is direction-independent), err = dmaj>>1, minor step when
; err >= dmaj (then err -= dmaj). It runs over the true int16 endpoints and
; plots only in-range pixels; that per-pixel test is the clip, so off-screen
; portions silently produce no pixel. gfx_bres_init/gfx_bres_next use RAM state
; only, no ports. gfx_calc_addr and gfx_color_rmw are shared with PSET; the
; per-pixel reads go through gfx_rd_raw for its fetch window, now inside the
; di bracket.
; ===========================================================================
gfx_line_op:
                ; --- work area: GXPOS/GYPOS + GRPACX/GRPACY = p2, the segment's
                ; endpoint. Order matters for the CIRCLE spokes, which call this
                ; op internally: gco_done draws the spokes first and writes the
                ; circle's own work-area values after, so a spoke's endpoint never
                ; survives as the last-referenced point.
                ld      hl,(GFX_X2)
                ld      (GXPOS),hl
                ld      (GRPACX),hl
                ld      hl,(GFX_Y2)
                ld      (GYPOS),hl
                ld      (GRPACY),hl
                call    gfx_clamp_coords    ; clamp all four endpoint coords to the screen
                ei                          ; interrupts live for the (possibly long) draw
                ld      a,(GFX_MODE)
                or      a
                jr      z,glo_seg           ; mode 0 -> one segment
                dec     a
                jr      z,glo_box           ; mode 1 -> box outline
                call    gfx_box_fill        ; mode 2 -> box fill
                call    gfx_bf_gxpos        ; BF's own work-area residue
                jr      glo_done
glo_seg:
                call    gfx_draw_seg
                jr      glo_done
glo_box:
                call    gfx_box_outline
glo_done:
                di                          ; leave the EI region before returning via CALSLT
                ret

; ---------------------------------------------------------------------------
; gfx_draw_seg — rasterise and plot the segment in GFX_X1/Y1/GFX_X2/Y2: dmaj+1
; pixels (the start plus one per major step). Interrupts must already be EI
; (caller = gfx_line_op / the box helpers); each pixel's VDP RMW is di-guarded
; inside gfx_plot_cur. Clobbers everything.
; ---------------------------------------------------------------------------
gfx_draw_seg:
                call    gfx_bres_init       ; state <- endpoints; CX/CY = start; CNT = dmaj
gds_loop:
                call    gfx_plot_cur        ; plot (CX,CY) if on-screen (di-guarded RMW)
                ld      hl,(GFX_CNT)
                ld      a,h
                or      l
                ret     z                   ; no steps left -> the last pixel is drawn
                dec     hl
                ld      (GFX_CNT),hl
                call    gfx_bres_next        ; advance one major step
                jr      gds_loop

; ---------------------------------------------------------------------------
; gfx_plot_cur — plot the pixel at (GFX_CX,GFX_CY) if it is on-screen, as a
; read-modify-write with the colour clash. GFX_C = colour. Interrupts are EI on
; entry; di only around the VDP access. Off-screen is a no-op.
; ---------------------------------------------------------------------------
gfx_plot_cur:
                ld      hl,(GFX_CX)
                ld      a,h
                or      a
                ret     nz                  ; x high byte != 0 -> x<0 or x>255 -> clip (skip)
                ld      hl,(GFX_CY)
                ld      a,h
                or      a
                ret     nz                  ; y high byte != 0 -> clip
                ld      a,l
                cp      192
                ret     nc                  ; y >= 192 -> clip
                ; --- on-screen: brief di around the read-modify-write ---
                di
                ld      a,(GFX_CY)
                ld      d,a                 ; D = y (0..191)
                ld      a,(GFX_CX)
                ld      e,a                 ; E = x (0..255)
                call    gfx_rmw_at
                ei
                ret

; ---------------------------------------------------------------------------
; gfx_rmw_at — plot one pixel with the colour-clash RMW. in: D=y, E=x (in range,
; caller-checked), GFX_C = colour 0..15. Caller HOLDS DI: reads go through
; gfx_rd_raw (fetch-window settle), writes through gfx_wr_raw, so no ei here.
; Updates CLOC/CMASK. Clobbers A/BC/HL. Also used by gfx_plot.
; ---------------------------------------------------------------------------
gfx_rmw_at:
                ; SCREEN 3: LINE, CIRCLE, DRAW and PAINT all reach VRAM through
                ; this routine, so one branch covers their write side.
                call    gfx_is_mc
                jp      z,gfx_rmw_at_mc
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
; gfx_bres_init — set up Bresenham state from GFX_X1/Y1/GFX_X2/Y2. Sorts so the
; major axis ascends. Sets GFX_CX/CY = the start (min-major) point, GFX_DMAJ/DMIN,
; GFX_ERR = DMAJ>>1, GFX_CNT = DMAJ, GFX_STEEP (0 = x-major, 1 = y-major) and
; GFX_SMIN (minor step $0001/$FFFF). RAM only, no ports. Clobbers A/BC/DE/HL.
; ---------------------------------------------------------------------------
gfx_bres_init:
                ld      hl,(GFX_X2)
                ld      de,(GFX_X1)
                or      a
                sbc     hl,de               ; HL = x2 - x1 (signed)
                call    gfx_abs16           ; HL = |dx|, A = sign(dx) ($01/$FF)
                ld      (GFX_DMAJ),hl       ; provisional adx
                ld      (GFX_SDX),a
                ld      hl,(GFX_Y2)
                ld      de,(GFX_Y1)
                or      a
                sbc     hl,de               ; HL = y2 - y1
                call    gfx_abs16           ; HL = |dy|, A = sign(dy)
                ld      (GFX_DMIN),hl       ; provisional ady
                ld      (GFX_SDY),a
                ; --- steep = ady > adx ? ---
                ld      hl,(GFX_DMIN)       ; ady
                ld      de,(GFX_DMAJ)       ; adx
                or      a
                sbc     hl,de               ; ady - adx
                jr      c,gbi_shallow       ; ady < adx -> x-major
                ld      a,h
                or      l
                jr      z,gbi_shallow       ; ady == adx -> x-major
                ; --- steep (y-major): DMAJ=ady, DMIN=adx (swap) ---
                ld      a,1
                ld      (GFX_STEEP),a
                ld      hl,(GFX_DMAJ)
                ld      bc,(GFX_DMIN)
                ld      (GFX_DMIN),hl       ; DMIN = adx
                ld      (GFX_DMAJ),bc       ; DMAJ = ady
                ld      a,(GFX_SDY)
                cp      $01
                jr      nz,gbi_st_p2        ; dy < 0 -> start p2, SMIN = -sign(dx)
                call    gbi_start_p1
                ld      a,(GFX_SDX)
                call    gbi_smin
                jr      gbi_fin
gbi_st_p2:
                call    gbi_start_p2
                ld      a,(GFX_SDX)
                xor     $FE                 ; flip sign byte: $01<->$FF
                call    gbi_smin
                jr      gbi_fin
gbi_shallow:
                xor     a
                ld      (GFX_STEEP),a       ; x-major; DMAJ=adx, DMIN=ady already
                ld      a,(GFX_SDX)
                cp      $01
                jr      nz,gbi_sh_p2        ; dx < 0 -> start p2, SMIN = -sign(dy)
                call    gbi_start_p1
                ld      a,(GFX_SDY)
                call    gbi_smin
                jr      gbi_fin
gbi_sh_p2:
                call    gbi_start_p2
                ld      a,(GFX_SDY)
                xor     $FE
                call    gbi_smin
gbi_fin:
                ld      hl,(GFX_DMAJ)
                ld      (GFX_CNT),hl        ; CNT = dmaj (major steps after the start)
                srl     h
                rr      l                   ; HL = dmaj >> 1
                ld      (GFX_ERR),hl
                ret

; start-point setters + minor-sign helper (used by gfx_bres_init)
gbi_start_p1:
                ld      hl,(GFX_X1)
                ld      (GFX_CX),hl
                ld      hl,(GFX_Y1)
                ld      (GFX_CY),hl
                ret
gbi_start_p2:
                ld      hl,(GFX_X2)
                ld      (GFX_CX),hl
                ld      hl,(GFX_Y2)
                ld      (GFX_CY),hl
                ret
; gbi_smin -- A = $01 (>=0) or $FF (<0) -> GFX_SMIN = $0001 / $FFFF.
gbi_smin:
                cp      $01
                jr      z,gbi_smin_pos
                ld      hl,$FFFF
                ld      (GFX_SMIN),hl
                ret
gbi_smin_pos:
                ld      hl,$0001
                ld      (GFX_SMIN),hl
                ret

; ---------------------------------------------------------------------------
; gfx_bres_next — advance the Bresenham state one major step: major coordinate
; += 1 (sorted ascending); err += dmin; if err >= dmaj then minor += SMIN and
; err -= dmaj. err stays in [0,dmaj) via a carry-aware compare/subtract, so it
; is correct for full 16-bit deltas (err+dmin can be 17-bit). RAM only.
; Clobbers A/BC/DE/HL.
; ---------------------------------------------------------------------------
gfx_bres_next:
                ; --- major step: STEEP ? CY++ : CX++ ---
                ld      a,(GFX_STEEP)
                or      a
                jr      nz,gbn_major_y
                ld      hl,(GFX_CX)
                inc     hl
                ld      (GFX_CX),hl
                jr      gbn_err
gbn_major_y:
                ld      hl,(GFX_CY)
                inc     hl
                ld      (GFX_CY),hl
gbn_err:
                ; --- err += dmin ; carry (bit 16) means definitely >= dmaj ---
                ld      hl,(GFX_ERR)
                ld      de,(GFX_DMIN)
                add     hl,de               ; HL = err+dmin ; CF = 17th bit
                ld      de,(GFX_DMAJ)
                jr      c,gbn_step          ; overflow past 65535 -> >= dmaj -> step
                or      a
                sbc     hl,de               ; HL = (err+dmin) - dmaj ; CF=1 iff < dmaj (borrow)
                jr      nc,gbn_step_stored  ; no borrow -> HL is the new err in [0,dmaj); step
                add     hl,de               ; borrow: restore err+dmin, NO minor step
                ld      (GFX_ERR),hl
                ret
gbn_step:
                or      a
                sbc     hl,de               ; HL = (65536+HL) - dmaj = new err (borrow expected)
gbn_step_stored:
                ld      (GFX_ERR),hl
                ; --- minor step: STEEP ? CX += SMIN : CY += SMIN ---
                ld      de,(GFX_SMIN)
                ld      a,(GFX_STEEP)
                or      a
                jr      nz,gbn_minor_x
                ld      hl,(GFX_CY)
                add     hl,de
                ld      (GFX_CY),hl
                ret
gbn_minor_x:
                ld      hl,(GFX_CX)
                add     hl,de
                ld      (GFX_CX),hl
                ret

; ---------------------------------------------------------------------------
; gfx_abs16 — HL = |HL| (signed 16-bit). A = $01 if the original HL >= 0, else
; $FF. Clobbers A/flags; preserves DE.
; ---------------------------------------------------------------------------
gfx_abs16:
                bit     7,h
                jr      z,gab_pos
                xor     a
                sub     l
                ld      l,a
                sbc     a,a                 ; A = 0 - borrow = $FF if borrow else $00
                sub     h                   ; A = (0 or -1) - h ...
                ld      h,a                 ; HL = 0 - HL (two's complement negate)
                ld      a,$FF
                ret
gab_pos:
                ld      a,$01
                ret

; ---------------------------------------------------------------------------
; gfx_box_outline — ,B: the four inclusive edges of the rectangle with corners
; GFX_X1/Y1 and GFX_X2/Y2, each an axis-aligned segment through gfx_draw_seg.
; The corners are stashed first because gfx_draw_seg consumes GFX_X1..Y2 per
; edge. Interrupts already EI (caller). Clobbers everything.
; ---------------------------------------------------------------------------
gfx_box_outline:
                call    gfx_box_stash       ; TX1/TY1/TX2/TY2 = the two corners
                ; top edge: (TX1,TY1)-(TX2,TY1)
                ld      hl,(GFX_TX1)
                ld      (GFX_X1),hl
                ld      hl,(GFX_TY1)
                ld      (GFX_Y1),hl
                ld      hl,(GFX_TX2)
                ld      (GFX_X2),hl
                ld      hl,(GFX_TY1)
                ld      (GFX_Y2),hl
                call    gfx_draw_seg
                ; bottom edge: (TX1,TY2)-(TX2,TY2)
                ld      hl,(GFX_TX1)
                ld      (GFX_X1),hl
                ld      hl,(GFX_TY2)
                ld      (GFX_Y1),hl
                ld      hl,(GFX_TX2)
                ld      (GFX_X2),hl
                ld      hl,(GFX_TY2)
                ld      (GFX_Y2),hl
                call    gfx_draw_seg
                ; left edge: (TX1,TY1)-(TX1,TY2)
                ld      hl,(GFX_TX1)
                ld      (GFX_X1),hl
                ld      (GFX_X2),hl
                ld      hl,(GFX_TY1)
                ld      (GFX_Y1),hl
                ld      hl,(GFX_TY2)
                ld      (GFX_Y2),hl
                call    gfx_draw_seg
                ; right edge: (TX2,TY1)-(TX2,TY2)
                ld      hl,(GFX_TX2)
                ld      (GFX_X1),hl
                ld      (GFX_X2),hl
                ld      hl,(GFX_TY1)
                ld      (GFX_Y1),hl
                ld      hl,(GFX_TY2)
                ld      (GFX_Y2),hl
                jp      gfx_draw_seg

; ---------------------------------------------------------------------------
; gfx_box_fill — ,BF: solid rectangle GFX_X1/Y1..GFX_X2/Y2 as one horizontal run
; per row, y stepping from TY1 toward TY2 by +-1 (order is irrelevant for a
; solid fill). Clobbers everything.
; ---------------------------------------------------------------------------
gfx_box_fill:
                call    gfx_box_stash
                ; the run splitter needs xl <= xr and gfx_box_stash does not
                ; sort. Both corners are post-clamp 0..255 with a zero high byte,
                ; so one byte compare and one byte swap do it. A reversed box is
                ; byte-identical to the forward one, and gfx_bf_gxpos takes the
                ; per-axis MAX, which a swap cannot move.
                ld      a,(GFX_TX1)
                ld      hl,GFX_TX2
                cp      (hl)
                jr      c,gbf_xsorted
                jr      z,gbf_xsorted
                ld      b,(hl)
                ld      (hl),a
                ld      a,b
                ld      (GFX_TX1),a
gbf_xsorted:
                ; X1/X2 are not preloaded: gbf_row rewrites them per scanline,
                ; once per partial end.
                ; row step = sign(TY2-TY1) ; count = |TY2-TY1| + 1
                ld      hl,(GFX_TY2)
                ld      de,(GFX_TY1)
                or      a
                sbc     hl,de
                call    gfx_abs16           ; HL = |dy|, A = sign
                inc     hl
                ld      (GFX_FILLCNT),hl    ; scanline count
                cp      $01
                jr      z,gbf_ystep_pos
                ld      hl,$FFFF
                jr      gbf_ystep_set
gbf_ystep_pos:
                ld      hl,$0001
gbf_ystep_set:
                ld      (GFX_YSTEP),hl
                ld      hl,(GFX_TY1)
                ld      (GFX_Y1),hl         ; first row = TY1
gbf_loop:
                ld      hl,(GFX_Y1)
                ld      (GFX_Y2),hl         ; horizontal segment: Y2 = Y1
                call    gbf_row
                ld      hl,(GFX_FILLCNT)
                dec     hl
                ld      (GFX_FILLCNT),hl
                ld      a,h
                or      l
                ret     z
                ld      hl,(GFX_Y1)
                ld      de,(GFX_YSTEP)
                add     hl,de
                ld      (GFX_Y1),hl
                jr      gbf_loop

; ---------------------------------------------------------------------------
; gbf_row — one scanline of a box fill, split into
;
;       [ left partial ] [ whole bytes ] [ right partial ]
;
; A fill covering all eight pixels of a cell row does not set the pattern bits
; (as the VG-8020, docs/bffill-msx1-characterization.md): it writes pattern $00
; and puts the colour in the background nibble, forcing fg to 0. Colour 0 needs
; no special case. Partial runs keep the per-pixel path.
;
; This is a fidelity rule, not just speed: the two storages render identically
; but diverge on the next draw into the cell. `LINE(0,0)-(7,7),15,BF :
; PSET(0,0),6` leaves one pixel in 6 (the cell was all background, so the PSET
; claims the free fg nibble); storing the cell as all foreground would repaint
; all eight. The speed (two blind writes per byte instead of eight RMWs) follows
; from it.
;
; in:  GFX_TX1 = xl, GFX_TX2 = xr (sorted, 0..255), GFX_Y1 = GFX_Y2 = y
; The partials go through gfx_draw_seg, which reads GFX_X1/GFX_X2, so this
; rewrites those two cells.
;
; The whole bytes are done first, while the split is still in registers:
; gfx_draw_seg clobbers every register, so running the fast pass last would mean
; computing the split twice.
; ---------------------------------------------------------------------------
gbf_row:
                ; SCREEN 3: the whole-byte path writes a pattern byte and a
                ; colour byte at +$2000, but an MC byte is two cells and there is
                ; no colour table, so fall back to the per-pixel rasteriser
                ; (gbf_rw_all). Slower in SCREEN 3, correct in both.
                call    gfx_is_mc
                jr      z,gbf_rw_all
                call    gbf_split           ; B = whole-byte count (0 = none)
                ld      a,b
                or      a
                jr      z,gbf_rw_all
                ld      e,d                 ; E = x of the first whole cell
                ld      a,(GFX_Y1)
                ld      d,a                 ; D = y
                call    gfx_span_bytes      ; shared with PAINT
                ; --- left partial: xl..(xl|7), iff xl is not cell-aligned ---
                ld      a,(GFX_TX1)
                and     $07
                jr      z,gbf_rw_right
                ld      a,(GFX_TX1)
                ld      l,a
                or      $07                 ; ...|7 IS 8*fl-1 whenever xl&7 != 0
                call    gbf_seg
gbf_rw_right:
                ; --- right partial: (xr & $F8)..xr, iff xr is not a cell end ---
                ld      a,(GFX_TX2)
                and     $07
                cp      $07
                ret     z
                ld      a,(GFX_TX2)
                ld      h,a
                and     $F8                 ; ...&$F8 IS 8*(fr+1) whenever xr&7 != 7
                ld      l,a
                ld      a,h
                jr      gbf_seg
gbf_rw_all:
                ; no whole byte in this run: per-pixel for the whole run
                ld      a,(GFX_TX1)
                ld      l,a
                ld      a,(GFX_TX2)
                ; fall through

; gbf_seg — draw the horizontal run L..A on the current row through the
; per-pixel rasteriser. GFX_Y1/GFX_Y2 are already this row's y.
gbf_seg:
                ld      h,0
                ld      (GFX_X1),hl
                ld      l,a
                ld      (GFX_X2),hl
                jp      gfx_draw_seg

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

; ---------------------------------------------------------------------------
; gfx_bf_gxpos -- GXPOS/GYPOS after a box FILL: the clamped box's bottom-right,
; max on each axis (not p2, and not the last pixel painted: the fill can run
; bottom-to-top). GRPACX/GRPACY keep the raw p2 as for every LINE; the B outline
; arm leaves the raw p2 in GXPOS/GYPOS and is untouched.
;
; The corners come from the stash (GFX_TX1..), which gfx_box_fill leaves alone;
; GFX_X1/Y1/X2/Y2 are overwritten by the row loop by then.
; ---------------------------------------------------------------------------
gfx_bf_gxpos:
                ld      hl,(GFX_TX1)
                ld      de,(GFX_TX2)
                call    gbf_max16
                ld      (GXPOS),hl
                ld      hl,(GFX_TY1)
                ld      de,(GFX_TY2)
                call    gbf_max16
                ld      (GYPOS),hl
                ret

; gbf_max16 -- HL = max(HL,DE). Both are post-clamp, so 0..255 with a zero high
; byte: a single low-byte compare decides it.
gbf_max16:
                ld      a,e
                cp      l
                ret     c                   ; e < l -> HL is already the max
                ex      de,hl
                ret

; gfx_box_stash -- copy the two corners GFX_X1/Y1/X2/Y2 into GFX_TX1/TY1/TX2/TY2.
gfx_box_stash:
                ld      hl,(GFX_X1)
                ld      (GFX_TX1),hl
                ld      hl,(GFX_Y1)
                ld      (GFX_TY1),hl
                ld      hl,(GFX_X2)
                ld      (GFX_TX2),hl
                ld      hl,(GFX_Y2)
                ld      (GFX_TY2),hl
                ret

; ===========================================================================
; CIRCLE (+ ellipse aspect, start/end-angle arcs, negative-angle spokes).
; GFX_OP=4. docs/spec-basic-graphics-g4.md.
;
; Midpoint circle (own design, host-fit to captured VG-8020 circles; spec §4.1):
;   x=0, y=r, d=1-r
;   while x<=y: emit the 8 mirrored octant points; if d<0: d+=2x+3
;               else: d+=2(x-y)+5, y--; x++
; State is GFX_QX/QY/QD; GFX_CX/CY hold the final absolute screen point fed to
; gfx_plot_cur.
;
; Aspect (§4.2): the resident resolves it into GFX_ASPMAJ (which raw offset is
; scaled: y if x-major, x if y-major) and an 8.8 factor GFX_ASPS (256 = none).
; Every mirrored point gets off' = sign(off)*((|off|*ASPS+128)>>8) on the
; selected offset (gfx_circ_scale).
;
; Arc mask (docs/arcmask-msx1-characterization.md): with GFX_ARCF=1 a point is
; kept iff its (octant, in-octant step index) pair lies in the closed cyclic
; interval between the two marshalled boundaries (gfx_circ_keep). The octant is
; static per mirror position (gco_e8tab), the step index is the loop's qx, and
; the test runs on the raw point before the minor scale, as the reference does.
; Boundaries, wrap flag and spoke endpoint vectors are computed once per circle
; by gfx_circ_wedge_prep from the (oct_raw, u14) records sub/circleparse.asm
; marshals. Spokes (negative angles) are drawn as line ops after the arc.
;
; Radius domain 0..32767: the upper bound is enforced by basic/graphics.asm
; cp_req_int (ERR 6 for |r|>=32768), the lower by sub/circleparse.asm
; cpt_after_r (ERR 5 for r<0). gfx_circ_scale carries |v|*ASPS at full width
; (gfx_mul16r), so the product has no precondition; the reference computes the
; same full-width, round-half-up product (docs/circovf-msx1-oracle.md).
; ===========================================================================
; Evidence: scratchpad/g4_circle_fit.py.
gfx_circle_op:
                ei                          ; interrupts LIVE for the (possibly long) draw
                ld      a,(GFX_ARCF)
                or      a
                jr      z,gco_noarc         ; full circle/ellipse -- wedge unused
                call    gfx_circ_wedge_prep ; wedge + spoke vectors from GFX_SOCT/EOCT
gco_noarc:
                call    gfx_circ_init
gco_loop:
                ; while QX <= QY, signed compare: r=0 (and the last step of any
                ; radius) can drive QY to -1, which an unsigned test reads as 65535 and
                ; never terminates. sbc sets S, so QX>QY is a plain `jp m`.
                ld      hl,(GFX_QY)
                ld      de,(GFX_QX)
                or      a
                sbc     hl,de               ; HL = QY - QX (signed)
                jp      m,gco_done          ; QY < QX -> done
                call    gco_emit8
                call    gfx_circ_next
                jr      gco_loop
gco_done:
                ; --- deferred spokes + work area ---
                ; The spokes are drawn after the arc (docs/spec-basic-graphics-g8.md §6).
                ; GXPOS = r / GYPOS = cy is the
                ; residue the reference leaves.
                ld      a,(GFX_SNEG)
                or      a
                call    nz,gco_spoke_s
                ld      a,(GFX_ENEG)
                or      a
                call    nz,gco_spoke_e
                ld      hl,(GFX_CXC)
                ld      (GRPACX),hl
                ld      hl,(GFX_CYC)
                ld      (GRPACY),hl
                ld      hl,(GFX_R)
                ld      (GXPOS),hl          ; quirk: GXPOS = r
                ld      hl,(GFX_CYC)
                ld      (GYPOS),hl          ; quirk: GYPOS = cy
                di                          ; leave the EI region before returning via CALSLT
                ret

; --- gco_spoke_s / gco_spoke_e / gco_spoke: a radius spoke ------------------
; Draws a line from the centre along the boundary vector (a negative start/end
; angle). IN (gco_spoke): HL = the vector's base cell (X at +0, Y at +2). Calls
; gfx_line_op directly.
gco_spoke_s:
                ld      hl,GFX_SVX
                jr      gco_spoke
gco_spoke_e:
                ld      hl,GFX_EVX
gco_spoke:
                push    hl
                ld      hl,(GFX_CXC)
                ld      (GFX_X1),hl
                ld      hl,(GFX_CYC)
                ld      (GFX_Y1),hl
                pop     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = vector X
                inc     hl
                push    hl                  ; stash the Y-cell address
                ld      hl,(GFX_CXC)
                add     hl,de
                ld      (GFX_X2),hl
                pop     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = vector Y
                ld      hl,(GFX_CYC)
                add     hl,de
                ld      (GFX_Y2),hl
                xor     a
                ld      (GFX_MODE),a        ; segment, not a box
                jp      gfx_line_op         ; tail call: its ret serves ours

; ===========================================================================
; Arc boundary: step-index wedge (docs/arcmask-msx1-characterization.md).
;
; With o = floor(theta/(pi/4)) and u the fraction into that octant, the
; reference's boundary is the octant loop's step index distributed linearly over
; the angle:
;
;     M   = floor(r/sqrt(2))     the octant's top step index
;     pos = floor(u*M)           position along the octant, always
;     k   = pos                  in an EVEN octant (step rises with theta)
;     k   = M - pos              in an ODD octant  (step falls with theta)
;
; both boundaries inclusive, the angle marshalled at single precision
; (sub/circleparse.asm cpt_boundary_prep).
; ===========================================================================

; ---------------------------------------------------------------------------
; gwp_pos -- IN: HL = u14 (0..16383). OUT: HL = (u14*M)>>14, 0..M-1.
; Uses GFX_M. Clobbers A, BC, DE.
; ---------------------------------------------------------------------------
; Evidence: scratchpad/arcmask_asmsim2.py.
gwp_pos:
                ld      de,(GFX_M)
                call    gfx_mul16u32        ; DE:HL = u14*M (<= 16383*23169 < 2^29)
                ld      a,h                 ; >>14 == (high<<2) | (H>>6)
                rlca
                rlca
                and     3
                ex      de,hl               ; HL = high word (<= 5791)
                add     hl,hl
                add     hl,hl               ; HL = high<<2
                ld      e,a
                ld      d,0
                add     hl,de
                ret

; ---------------------------------------------------------------------------
; gfx_circ_wedge_prep -- once per arc CIRCLE, BEFORE the octant loop:
;   GFX_M      = floor(r/sqrt(2))
;   GFX_WS_O/P = start boundary (octant, pos); GFX_WE_O/P = end boundary
;   GFX_WRAPF  = pair S > pair E lexicographically (the wedge crosses 0)
;   GFX_FULLW  = pairs equal but the RAW (oct,u14) records differ -- a
;                near-2*pi sweep, keep everything
;   GFX_SVX/EVX = pending spokes' endpoint vectors: the minor-scaled octant point
;                at the boundary (the reference's spoke at -0.01 lands on the
;                octant point (15,0))
; Clobbers everything incl. GFX_QX/QY/QD (gfx_circle_op re-inits after) and
; GFX_PX/PY/GFX_CS_AX as walk scratch.
; ---------------------------------------------------------------------------
gfx_circ_wedge_prep:
                ; M = floor(r/sqrt2): candidate (r*46341)>>16, then one floor
                ; correction. 46341/65536 > 1/sqrt2, so the candidate only overshoots,
                ; by at most 1; M is right iff 2*M*M <= r*r (both fit 32 bits).
                ld      hl,(GFX_R)
                ld      de,46341
                call    gfx_mul16u32        ; DE:HL = r*46341
                ex      de,hl               ; HL = candidate M = bits 16..31
                ld      (GFX_M),hl
                ld      d,h
                ld      e,l
                call    gfx_mul16u32        ; DE:HL = M*M
                add     hl,hl
                rl      e
                rl      d                   ; DE:HL = 2*M*M (< 2^31, no carry out)
                ld      (GFX_CS_M1),hl
                ld      (GFX_CS_M1+2),de
                ld      hl,(GFX_R)
                ld      d,h
                ld      e,l
                call    gfx_mul16u32        ; DE:HL = r*r
                ld      (GFX_CS_M2),hl
                ld      (GFX_CS_M2+2),de
                ld      hl,GFX_CS_M2
                ld      de,GFX_CS_M1
                call    gfx_cmp32           ; CF=1 iff r*r < 2*M*M -> overshoot
                jr      nc,gwp_mok
                ld      hl,(GFX_M)
                dec     hl
                ld      (GFX_M),hl
gwp_mok:
                ; --- the two wedge boundaries -------------------------------
                ld      hl,(GFX_SU14)
                call    gwp_pos
                ld      (GFX_WS_P),hl
                ld      a,(GFX_SOCT)
                and     7
                ld      (GFX_WS_O),a
                ld      hl,(GFX_EU14)
                call    gwp_pos
                ld      (GFX_WE_P),hl
                ld      a,(GFX_EOCT)
                and     7
                ld      (GFX_WE_O),a
                ; --- WRAPF / FULLW ------------------------------------------
                xor     a
                ld      (GFX_WRAPF),a
                ld      (GFX_FULLW),a
                ld      a,(GFX_WE_O)
                ld      b,a
                ld      a,(GFX_WS_O)
                cp      b                   ; OS vs OE
                jr      c,gwp_spokes        ; OS < OE -> plain wedge
                jr      nz,gwp_wrap         ; OS > OE -> wraps 0
                ld      hl,(GFX_WE_P)
                ld      de,(GFX_WS_P)
                or      a
                sbc     hl,de               ; PE - PS
                jr      c,gwp_wrap          ; PE < PS -> wraps 0
                ld      a,h
                or      l
                jr      nz,gwp_spokes       ; PE > PS -> plain wedge
                ; pairs equal: FULLW iff the raw records differ (near-2*pi sweep)
                ld      hl,GFX_SOCT
                ld      de,GFX_EOCT
                ld      b,4
gwp_raw:
                ld      a,(de)
                cp      (hl)
                jr      nz,gwp_full
                inc     hl
                inc     de
                djnz    gwp_raw
                jr      gwp_spokes          ; raw-identical -> zero-width wedge
gwp_full:
                ld      a,1
                ld      (GFX_FULLW),a
                jr      gwp_spokes
gwp_wrap:
                ld      a,1
                ld      (GFX_WRAPF),a
gwp_spokes:
                ; --- pending spokes: endpoint := octant point at boundary ---
                ld      a,(GFX_SNEG)
                or      a
                jr      z,gwp_no_s
                ld      a,(GFX_WS_O)
                ld      hl,(GFX_WS_P)
                ld      de,GFX_SVX
                call    gwp_spoke_vec
gwp_no_s:
                ld      a,(GFX_ENEG)
                or      a
                ret     z
                ld      a,(GFX_WE_O)
                ld      hl,(GFX_WE_P)
                ld      de,GFX_EVX
                ; fall through into gwp_spoke_vec; its ret serves ours

; ---------------------------------------------------------------------------
; gwp_spoke_vec -- IN: A = boundary octant (0..7), HL = boundary pos,
; DE = dest vector base (X at +0, Y at +2). Walks the midpoint loop to step
; k = pos (even octant) / M-pos (odd), mirrors (qx,qy) into the octant,
; applies the minor scale, stores the (vx,vy) the spoke line will draw to.
; Clobbers everything + GFX_QX/QY/QD + GFX_PX/PY/GFX_CS_AX scratch.
; ---------------------------------------------------------------------------
gwp_spoke_vec:
                push    de                  ; [dest base]
                push    af                  ; [octant]
                bit     0,a
                jr      z,gsv_keven
                ex      de,hl
                ld      hl,(GFX_M)
                or      a
                sbc     hl,de               ; k = M - pos (pos <= M-1 -> k >= 1)
gsv_keven:
                ld      (GFX_PX),hl         ; PX = k (walk target)
                call    gfx_circ_init
gsv_walk:
                ld      hl,(GFX_QX)
                ld      de,(GFX_PX)
                or      a
                sbc     hl,de
                jr      z,gsv_have          ; qx == k -> found
                ld      hl,(GFX_QX)
                ld      (GFX_PY),hl         ; prev qx
                ld      hl,(GFX_QY)
                ld      (GFX_CS_AX),hl      ; prev qy
                call    gfx_circ_next
                ld      hl,(GFX_QY)
                ld      de,(GFX_QX)
                or      a
                sbc     hl,de               ; still qx <= qy ?
                jp      p,gsv_walk
                ld      hl,(GFX_PY) ; k beyond the octant (the loop tops out
                ld      (GFX_QX),hl ; at M+1): use the last emitted step
                ld      hl,(GFX_CS_AX)
                ld      (GFX_QY),hl
gsv_have:
                pop     af                  ; octant
                ; mirror (qx,qy) into the octant. From the static map:
                ;   x-source is qy (swapped) for octants 0,3,4,7 <=> (o+1)&2=0
                ;   vx negative for octants 2,3,4,5             <=> (o+2)&4!=0
                ;   vy negative for octants 0,1,2,3             <=> o<4
                ld      c,a
                inc     a
                and     2
                jr      nz,gsv_noswap
                ld      hl,(GFX_QY)
                ld      de,(GFX_QX)
                jr      gsv_signs
gsv_noswap:
                ld      hl,(GFX_QX)
                ld      de,(GFX_QY)
gsv_signs:
                ld      a,c
                add     a,2
                and     4
                jr      z,gsv_xpos          ; vx stays positive
                xor     a                   ; negate HL (vx)
                sub     l
                ld      l,a
                sbc     a,a
                sub     h
                ld      h,a
gsv_xpos:
                ld      a,c
                and     4
                jr      nz,gsv_ypos         ; octant >= 4 -> vy positive
                call    gfx_neg16_de        ; vy := -vy
gsv_ypos:
                ld      (GFX_PX),hl         ; vx
                ld      (GFX_PY),de         ; vy
                call    gfx_asp_scale ; minor axis scaled
gsv_store:
                pop     de                  ; dest base
                ld      hl,(GFX_PX)
                ld      a,l
                ld      (de),a
                inc     de
                ld      a,h
                ld      (de),a
                inc     de
                ld      hl,(GFX_PY)
                ld      a,l
                ld      (de),a
                inc     de
                ld      a,h
                ld      (de),a
                ret

; ---------------------------------------------------------------------------
; gfx_circ_init -- IN: GFX_R (radius). OUT: GFX_QX=0, GFX_QY=r, GFX_QD=1-r.
; Pure (RAM only, no ports). Clobbers A, DE, HL.
gfx_circ_init:
                ld      hl,(GFX_R)
                ld      (GFX_QY),hl
                ld      hl,0
                ld      (GFX_QX),hl
                ld      hl,1
                ld      de,(GFX_R)
                or      a
                sbc     hl,de
                ld      (GFX_QD),hl
                ret

; ---------------------------------------------------------------------------
; gfx_circ_next -- advance the midpoint-circle state one step:
; d<0 ? d+=2x+3 : (d+=2(x-y)+5, y--); x++. Pure (RAM only). Clobbers A, DE, HL.
; ---------------------------------------------------------------------------
gfx_circ_next:
                ld      hl,(GFX_QD)
                bit     7,h
                jr      z,gco_else
                ld      hl,(GFX_QX)
                add     hl,hl               ; 2x
                ld      de,3
                add     hl,de
                ld      de,(GFX_QD)
                add     hl,de
                ld      (GFX_QD),hl
                jr      gco_incx
gco_else:
                ld      hl,(GFX_QX)
                ld      de,(GFX_QY)
                or      a
                sbc     hl,de               ; x - y (signed; may be negative)
                add     hl,hl               ; 2(x-y)
                ld      de,5
                add     hl,de
                ld      de,(GFX_QD)
                add     hl,de
                ld      (GFX_QD),hl
                ld      hl,(GFX_QY)
                dec     hl
                ld      (GFX_QY),hl
gco_incx:
                ld      hl,(GFX_QX)
                inc     hl
                ld      (GFX_QX),hl
                ret

; ---------------------------------------------------------------------------
; gco_emit8 -- emit the 8 mirrored points of the current (GFX_QX,GFX_QY),
; (+-x,+-y) and (+-y,+-x), each through gfx_circ_emit_point. Clobbers everything.
; Each mirror carries its static octant (it never depends on the point), so the
; arc mask needs no per-point atan. (BASIC angle = atan2(-dy, dx); octant o
; covers [o*pi/4, (o+1)*pi/4).) Table driven.
; ---------------------------------------------------------------------------
gco_emit8:
                ld      hl,gco_e8tab
gce8_lp:
                push    hl                  ; [table cursor] -- the emit clobbers all
                ld      bc,(GFX_QX)
                ld      de,(GFX_QY)
                bit     7,(hl)
                jr      z,gce8_nosw
                push    bc                  ; swap: BC=QY, DE=QX (the (+-y,+-x) four)
                push    de
                pop     bc
                pop     de
gce8_nosw:
                bit     6,(hl)
                call    nz,gfx_neg16_bc     ; (the neg helpers touch A only)
                bit     5,(hl)
                call    nz,gfx_neg16_de
                ld      a,(hl)
                and     7                   ; A = the mirror's static octant
                call    gfx_circ_emit_point
                pop     hl
                inc     hl
                ld      a,(hl)
                or      a
                jr      nz,gce8_lp
                ret
; Table: [bit 7 swap BC/DE][bit 6 negate BC][bit 5 negate DE][bits 0-2 octant];
; 0 ends.
gco_e8tab:      db      $06                 ; (+x,+y)  octant 6
                db      $21                 ; (+x,-y)  octant 1
                db      $45                 ; (-x,+y)  octant 5
                db      $62                 ; (-x,-y)  octant 2
                db      $87                 ; (+y,+x)  octant 7
                db      $A0                 ; (+y,-x)  octant 0
                db      $C4                 ; (-y,+x)  octant 4
                db      $E3                 ; (-y,-x)  octant 3
                db      0

; gfx_asp_scale -- the aspect's minor axis scaled in place: GFX_PX when y-major
; (GFX_ASPMAJ <> 0, aspect > 1), else GFX_PY (x-major, the no-scale default).
; Clobbers A, HL (and what gfx_circ_scale clobbers).
gfx_asp_scale:
                ld      a,(GFX_ASPMAJ)
                or      a
                jr      z,gas_y
                ld      hl,(GFX_PX)
                call    gfx_circ_scale      ; y-major: the minor axis is X
                ld      (GFX_PX),hl
                ret
gas_y:
                ld      hl,(GFX_PY)
                call    gfx_circ_scale      ; x-major: the minor axis is Y
                ld      (GFX_PY),hl
                ret

; gfx_circ_emit_point -- IN: A = the mirror's static octant (0..7), BC=dx (raw octant
; offset, signed), DE=dy (raw). The arc mask (gfx_circ_keep) runs first, on the raw
; point, because the reference masks before the minor scale. Then the minor-axis
; 8.8 scale (GFX_ASPMAJ selects which of dx/dy), then the plot at
; (GFX_CXC+dx',GFX_CYC+dy') via gfx_plot_cur (its own clip + DI-guarded RMW).
; Clobbers everything.
gfx_circ_emit_point:
                ld      (GFX_PX),bc
                ld      (GFX_PY),de
                call    gfx_circ_keep       ; CF=1 iff this point survives (A=octant)
                ret     nc
                call    gfx_asp_scale ; minor axis scaled
gcep_plot:
                ld      hl,(GFX_CXC)
                ld      de,(GFX_PX)
                add     hl,de
                ld      (GFX_CX),hl
                ld      hl,(GFX_CYC)
                ld      de,(GFX_PY)
                add     hl,de
                ld      (GFX_CY),hl
                jp      gfx_plot_cur        ; tail call: clip + DI-guarded RMW; ret

; ---------------------------------------------------------------------------
; gfx_circ_scale -- IN: HL=v (signed raw offset). OUT: HL = sign(v) *
; ((|v|*GFX_ASPS+128)>>8), the 8.8 minor scale. Clobbers A, BC, DE.
;
; |v| <= r <= 32767 (GFX_PX/GFX_PY are +-QX/QY from gco_emit8; QY starts at r and
; only decrements, QX climbs while QX<=QY), so gfx_abs16 never meets $8000.
; ASPS is 0..256. ASPS=256 (the default, and every aspect of exactly 1) is the
; identity and skips the multiply. That arm is load-bearing: 256 is the only
; ASPS whose exact result could reach 32768, which would hit $8000 at the
; re-negate. The multiply arm caps at (32767*255+128)>>8 = 32639, and
; gfx_mul16r carries the product at full width, so it cannot overflow
; (the reference computes it at full width: docs/circovf-msx1-oracle.md §3;
; $8000 verdicts: docs/fixpoint8000-msx1-sweep.md §4.2).
; ---------------------------------------------------------------------------
; Evidence: scratchpad/circovf_knives.py.
gfx_circ_scale:
                call    gfx_abs16           ; HL=|v|, A=sign ($01 pos / $FF neg)
                push    af
                ld      de,(GFX_ASPS)
                ld      a,d
                or      a
                jr      nz,gcs_signed ; ASPS=256 (D=1): scale is the identity
                ld      a,e                 ; A = ASPS, 0..255
                ex      de,hl               ; DE = |v|
                call    gfx_mul16r          ; HL = (|v|*ASPS+128)>>8, full width
gcs_signed:
                pop     af
                cp      $01
                ret     z                   ; was non-negative -> done
                ; negate HL (gfx_abs16's idiom); cannot meet $8000, see the header
                xor     a
                sub     l
                ld      l,a
                sbc     a,a
                sub     h
                ld      h,a
                ret

; ---------------------------------------------------------------------------
; gfx_circ_keep -- the step-index wedge test. IN: A = the current mirror's
; static octant (0..7); reads GFX_QX (the step index, always min(|dx|,|dy|)),
; GFX_M and the wedge cells. OUT: CF=1 iff the point is plotted: always when
; GFX_ARCF=0 or GFX_FULLW=1; else iff the point's normalized (octant,pos) pair
; lies in the closed cyclic interval from (GFX_WS_O,GFX_WS_P) to
; (GFX_WE_O,GFX_WE_P), by lexicographic pair compares; wrap is decided once per
; circle (GFX_WRAPF). Pure 16-bit arithmetic. Clobbers A, BC, DE, HL.
; ---------------------------------------------------------------------------
gfx_circ_keep:
                ld      c,a                 ; C = octant
                ld      a,(GFX_ARCF)
                or      a
                jr      z,gck_keep          ; full circle/ellipse -> keep
                ld      a,(GFX_FULLW)
                or      a
                jr      nz,gck_keep         ; near-2*pi wedge -> keep
                ; pos = qx (even octant) / M - qx (odd octant)
                ld      hl,(GFX_QX)
                bit     0,c
                jr      z,gck_norm
                ex      de,hl
                ld      hl,(GFX_M)
                or      a
                sbc     hl,de               ; M - qx (may be -1: qx tops at M+1)
gck_norm:
                ; normalize (C,HL) to 0 <= pos <= M-1. One step each way suffices
                ; (qx <= M+1); M=0 (r<=1) skips, pos is 0 either way.
                ld      de,(GFX_M)
                ld      a,d
                or      e
                jr      z,gck_pair
                bit     7,h
                jr      z,gck_n2
                add     hl,de               ; pos<0 -> borrow an octant
                dec     c
                jr      gck_pair
gck_n2:
                or      a
                sbc     hl,de
                jr      c,gck_n2u           ; pos < M -> in range; undo
                inc     c                   ; pos >= M -> carry an octant
                jr      gck_pair
gck_n2u:
                add     hl,de
gck_pair:
                ld      a,c
                and     7
                ld      c,a                 ; C = octant 0..7, HL = pos
                ; B := 1 iff P >= S  (octant compare, pos breaks the tie)
                ld      b,1
                ld      a,(GFX_WS_O)
                cp      c
                jr      c,gck_e             ; OS < Po -> P > S
                jr      nz,gck_plt_s        ; OS > Po -> P < S
                ld      de,(GFX_WS_P)
                push    hl
                or      a
                sbc     hl,de               ; pos - PS
                pop     hl
                jr      nc,gck_e            ; pos >= PS -> P >= S
gck_plt_s:
                ld      b,0
gck_e:
                ; A := 1 iff P <= E
                ld      a,(GFX_WE_O)
                cp      c
                jr      c,gck_pgt_e         ; OE < Po -> P > E
                jr      nz,gck_ple          ; OE > Po -> P < E
                ld      de,(GFX_WE_P)
                or      a
                sbc     hl,de               ; pos - PE (HL dead afterwards)
                jr      z,gck_ple
                jr      c,gck_ple
gck_pgt_e:
                xor     a
                jr      gck_comb
gck_ple:
                ld      a,1
gck_comb:
                ld      d,a
                ld      a,(GFX_WRAPF)
                or      a
                ld      a,d
                jr      nz,gck_or
                and     b                   ; plain wedge: P>=S AND P<=E
                jr      gck_fin
gck_or:
                or      b                   ; wraps 0:     P>=S OR  P<=E
gck_fin:
                or      a
                jr      nz,gck_keep
                ret                         ; CF=0 (the `or a` cleared it) -> reject
gck_keep:
                scf
                ret

; ---------------------------------------------------------------------------
; gfx_mul16u32 -- DE:HL := HL * DE, the full 32-bit unsigned product
; (shift-out-the-multiplier form; an own copy because a page-0 tenant cannot
; reach the main-ROM low region, which is swapped out during this CALSLT).
; OUT: DE = product high word, HL = product low word. Clobbers A, BC.
; ---------------------------------------------------------------------------
gfx_mul16u32:
                ld      b,h
                ld      c,l                 ; BC = multiplicand
                ld      hl,0                ; DE:HL = multiplier:accumulator
                ld      a,16
gm32_lp:
                add     hl,hl
                rl      e
                rl      d                   ; DE:HL <<= 1; the bit leaving D is
                                            ; the next multiplier bit, MSB first
                jr      nc,gm32_skip
                add     hl,bc
                jr      nc,gm32_skip
                inc     de                  ; carry from the low word into the high
gm32_skip:
                dec     a
                jr      nz,gm32_lp
                ret

; ---------------------------------------------------------------------------
; gfx_cmp32 -- unsigned compare of two 4-byte little-endian magnitudes.
; IN: HL -> a, DE -> b. OUT: CF=1 iff a < b. Clobbers A, B, DE, HL.
; A borrow-propagating subtract from the LSB up; ex/inc/djnz all leave CF
; alone, so the final borrow IS the comparison.
; ---------------------------------------------------------------------------
gfx_cmp32:
                ld      b,4
                or      a                   ; CF = 0 going in
gcm_lp:
                ld      a,(hl)
                ex      de,hl
                sbc     a,(hl)
                ex      de,hl
                inc     hl
                inc     de
                djnz    gcm_lp
                ret

; ---------------------------------------------------------------------------
; gfx_mul16r -- HL := (DE * A + 128) >> 8, the 8.8 round-half-up scale, the
; product carried at full width. IN: DE = 0..32767, A = 0..255.
; OUT: HL = 0..32639. Clobbers A, BC, DE.
;
; The 24-bit accumulator C:HL is shifted left once per multiplier bit (MSB
; first, `add a,a` supplying the bit), so no bit is discarded; 32767*255 < 2^24,
; so C cannot carry out. The result is deliberately not narrowed to a byte (see
; gfx_circ_scale).
; ---------------------------------------------------------------------------
gfx_mul16r:
                ld      hl,0
                ld      c,l                 ; C:HL = 0, the 24-bit accumulator
                ld      b,8
gmr_lp:
                add     hl,hl
                rl      c                   ; C:HL <<= 1
                add     a,a                 ; next multiplier bit (MSB first)
                jr      nc,gmr_skip
                add     hl,de
                jr      nc,gmr_skip
                inc     c                   ; carry into the top byte
gmr_skip:
                djnz    gmr_lp
                ld      de,128
                add     hl,de               ; round half-up
                jr      nc,gmr_rnd
                inc     c
gmr_rnd:
                ld      l,h
                ld      h,c                 ; HL = (product + 128) >> 8
                ret

; ---------------------------------------------------------------------------
; gfx_neg16_bc / gfx_neg16_de -- two's-complement negate BC / DE in place
; (gfx_abs16's idiom). Clobbers A.
; The only callers are gco_emit8's mirror loop (gco_e8tab), which passes GFX_QX /
; GFX_QY, both in -1..r with r <= 32767, so $8000 never arrives. If the radius
; domain ever widens, this is the site that needs a $8000 arm first
; (docs/fixpoint8000-msx1-sweep.md §4.2).
; ---------------------------------------------------------------------------
gfx_neg16_bc:
                xor     a
                sub     c
                ld      c,a
                sbc     a,a
                sub     b
                ld      b,a
                ret
gfx_neg16_de:
                xor     a
                sub     e
                ld      e,a
                sbc     a,a
                sub     d
                ld      d,a
                ret

; ===========================================================================
; PAINT (SCREEN-2 flood fill). GFX_OP=5. docs/spec-basic-graphics-g5.md.
; Scanline span-fill engine with a span stack (GFX_PSTK, sysvars.inc).
;
; Inside test: a pixel needs fill (gfx_paint_inside) iff its live effective
; colour is neither B nor already C. Stopping at already-C is the only
; termination argument available without parent-direction/overhang bookkeeping:
; re-scanning a filled span with a bare "!=B" test bounces forever between two
; open rows, while with "!=C" too a re-scan is an immediate no-op (amortized
; O(area), plain 3 B/entry (y,xL,xR) stack). It is also the reference's
; behaviour in SCREEN 2 and 3: with a barrier already coloured C inside an open
; area and a border colour B that appears nowhere, the fill stops at the barrier
; (`LINE(0,40)-(255,40),9 : PAINT(10,10),9,15` leaves POINT(10,0)=9 and
; POINT(10,60)=4). When C==B this is plain "!=B". In multicolour, with C != B a
; painted cell is still "!= B", so only the already-C rule ends the walk.
;
; EI/DI: gfx_paint_op EIs once for the whole fill; gfx_paint_read (the border
; test) and gfx_paint_plot each bracket their own di/ei around the VDP access.
;
; Overflow: gfx_pstk_push sets GFX_POVF=1 and declines to store past capacity;
; the flood loop checks GFX_POVF after every gfx_paint_process and aborts (di,
; ret) with an incomplete bitmap; the resident raises ERR 7, which resets SP.
; ===========================================================================

; ---------------------------------------------------------------------------
; Span stack: it lives in the free gap between the arrays and the machine stack,
; [ARYEND+2, SP - GFX_PAINT_MARGIN) (the bounds sub/strheap.asm's GC sort buffer
; uses, with PAINT's own margin from basic/sysvars.inc), and grows down, so the
; fill runs out when memory does. The margin keeps the tenant's frames and
; interrupt frames (the fill runs EI'd) clear of the entries; nothing allocates
; during a fill. Entries are [y][xL][xR], 3 B.
; ---------------------------------------------------------------------------

; gfx_pstk_reset -- base = SP - GFX_PAINT_MARGIN, floor = ARYEND + 2, empty,
; overflow flag clear. Clobbers A/BC/DE/HL.
; Evidence: scratchpad/paintmc_probe.py.
gfx_pstk_reset:
                ld      hl,0
                add     hl,sp
                ld      de,-GFX_PAINT_MARGIN
                add     hl,de               ; the empty position
                ld      (GFX_PBASE),hl
                ld      (GFX_PSP),hl
                call    strheap_aryend      ; HL = ARYEND
                inc     hl
                inc     hl                  ; the first free byte above the arrays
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
; gfx_paint_read -- IN: D=y, E=x. OUT: A = effective colour nibble 0..15;
; Zf=1 iff the pixel's pattern bit is clear (never-drawn background).
; di-guarded; clobbers BC/DE/HL.
;
; A group's shared colour byte only changes the apparent colour of set-bit
; pixels, so an undrawn pixel always reads as the group's background nibble.
; Testing "border" as plain "colour == GFX_B" would make a border colour equal
; to the current background (`PAINT(100,100),7,1` with BAKCLR=1) refuse to
; extend at all although nothing is drawn there; the reference still floods.
; So a border is a drawn pixel (bit set) whose colour is B; an undrawn pixel
; is never a border. (Empirical VG-8020 PAINT differential,
; docs/spec-basic-graphics-g5.md.)
; ---------------------------------------------------------------------------
gfx_paint_read:
                ; MULTICOLOUR arm: there is no pattern bit, a cell is its colour, so
                ; return Zf=0 always -- no MC cell is "never-drawn background" (a
                ; background-coloured cell is a border here, the opposite of
                ; SCREEN 2; `PAINT(10,10),9,4` with background 4 does not spread).
                ; `cp $FF` forces NZ and preserves A (a colour is 0..15, never $FF);
                ; `or a` would report colour 0 as background.
                di
                call    gfx_is_mc
                jr      nz,gprd_g2
                call    gfx_point_mc        ; A = the cell's colour nibble 0..15
                ei
                cp      $FF                 ; A preserved, Zf=0 -> "drawn", always
                ret
gprd_g2:
                call    gfx_calc_addr       ; HL = pattern addr, C = mask
                call    gfx_rd_raw          ; A = pattern byte
                ld      d,a                 ; D = pattern byte
                ld      e,c                 ; E = mask
                ld      a,h                 ; colour addr = pattern addr + $2000
                add     a,$20               ; pattern high <= $17 -> no carry out
                ld      h,a
                call    gfx_rd_raw          ; A = colour byte
                ld      c,a                 ; C = colour byte
                ld      a,d                 ; A = pattern byte
                and     e                   ; Zf=1 iff the bit is clear (background)
                push    af                  ; save that Zf across gfx_point_extract
                ld      a,d
                ld      b,e                 ; B = mask (gfx_point_extract's own IN)
                call    gfx_point_extract   ; A = effective colour nibble (clobbers flags)
                ld      b,a                 ; stash colour (LD r,r' never touches flags)
                pop     af                  ; restore the bit-clear Zf (A now stale)
                ld      a,b                 ; A = colour nibble; Zf still the bit test
                ei
                ret

; ---------------------------------------------------------------------------
; gfx_paint_inside -- IN: (GFX_PTESTY)=y, (GFX_PTESTX)=x. OUT: CF=1 iff the
; pixel needs fill: passable (gfx_paint_passable) and its colour is not GFX_C.
; An undrawn pixel is never a border but is stopped by "already C" if its
; background nibble equals GFX_C (a PAINT whose C equals the background is a
; no-op everywhere, as the PSET clash rule c==bg -> clear bit).
; Used to decide whether to push a pixel as the start of a new span: the
; "already C" stop keeps a painted region from being re-pushed over and over,
; which bounds span-stack use. Not used by extend_lr's walk, which needs the
; looser gfx_paint_passable (a border pixel eaten to C by a painted neighbour's
; group clash must not stop it). Clobbers everything.
; gfx_paint_passable leaves B = the pixel's colour, so the C test here needs no
; re-read. SCREEN 2 scans with gfx_paint_cell instead; this routine serves
; MULTICOLOUR's per-column scan. A change to the SCREEN-2 meaning of "inside"
; must change both.
; ---------------------------------------------------------------------------
; Evidence: tests/test_paintcell.py.
gfx_paint_inside:
                call    gfx_paint_passable  ; CF=0 iff a DRAWN==B border; B = colour
                ret     nc
                ld      a,(GFX_C)
                cp      b
                ret     z                   ; == C already -> CF=0 (own-design stop)
                scf
                ret

; ---------------------------------------------------------------------------
; gfx_paint_passable -- IN/OUT/clobbers as gfx_paint_inside, but CF=1 iff the
; pixel is not a drawn==B border. An undrawn pixel is always passable; so is an
; already-C pixel, unlike gfx_paint_inside. Used only by gfx_paint_extend_lr's
; walk: a span's extent is bounded by drawn border pixels alone, "already
; painted" belongs to the push decision. Re-painting an already-C pixel while
; walking through it is a no-op (the clash RMW is idempotent when the group's
; fg is already C). With the stricter test, a border pixel recoloured to C by
; an adjacent painted pixel's group clash ("border eaten") would look like a
; stop and trap the fill inside the wall (confirmed by the VG-8020 differential,
; docs/spec-basic-graphics-g5.md).
; ---------------------------------------------------------------------------
gfx_paint_passable:
                ld      a,(GFX_PTESTY)
                ld      d,a
                ld      a,(GFX_PTESTX)
                ld      e,a
                call    gfx_paint_read      ; A = colour; Zf=1 iff bit clear (background)
                ld      b,a                 ; B = colour (LD doesn't touch flags)
                jr      z,gpsb_ok           ; background -> always passable
                ; SCREEN 2: a drawn pixel is a border only when C == B. With C != B
                ; both references fill past every wall, even one in a third colour,
                ; so nothing bounds the walk; the one remaining stop is
                ; gfx_paint_inside's "already C". MULTICOLOUR is different: there the
                ; references do bound, because a cell is its colour and the
                ; drawn/undrawn distinction does not exist (as in gfx_paint_read).
                ; A = B is loaded once for both modes (`ld` leaves Zf alone).
                ; Evidence: scratchpad/ntwall_sep.py.
                call    gfx_is_mc           ; Zf=1 iff multicolour (clobbers A only)
                ld      a,(GFX_B)
                jr      z,gpsb_cmp          ; MC -> the plain DRAWN==B border test
                ld      hl,GFX_C
                cp      (hl)                ; B == C ?
                jr      nz,gpsb_ok          ; C != B -> nothing bounds this walk
gpsb_cmp:
                cp      b
                ret     z                   ; drawn AND == B -> CF=0 (border, blocked)
gpsb_ok:
                scf
                ret                         ; background, or drawn-but-!=B -> CF=1

; ---------------------------------------------------------------------------
; gfx_paint_op -- GFX_OP=5 entry. EI for the (possibly long) fill; DI only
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
; gfx_paint_extend_lr -- given a starting span (GFX_PFY,GFX_PXL,GFX_PXR)
; gfx_paint_extend_lr -- IN: span (GFX_PFY,GFX_PXL,GFX_PXR) known to lie in
; the fillable region. Extends PXL leftward and PXR rightward while passable
; (stops at a drawn==B border or the x=0/255 edge). Updates GFX_PXL/GFX_PXR in
; place. Clobbers everything + GFX_PSCX.
;
; Called for the seed and for every popped span: gfx_paint_scan_row only tests
; columns within its caller's [xL,xR], so a pushed sub-span is maximal only
; within that range and its true extent (e.g. a notch reopening into a wider
; area) is found by re-walking it.
;
; Uses gfx_paint_passable, not gfx_paint_inside: a wall pixel eaten by a
; painted neighbour's group clash reads as C, and the stricter test would stop
; the walk there (VG-8020 differential, docs/spec-basic-graphics-g5.md).
;
; Each newly crossed pixel is painted at once. A group clash takes effect only
; when a pixel is painted, so recording the bound and painting later would let
; the next wall pixel (another VRAM group) still read its old colour and stop
; the walk a group early. Painting inline lets one pass cross a chain of
; single-pixel "eaten" walls; the caller repaints the range, harmlessly.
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
                call    gfx_paint_plot      ; paint NOW (GFX_PTESTX/Y still set)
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
                call    gfx_paint_plot      ; paint NOW (GFX_PTESTX/Y still set)
                jr      gpel_right
gpel_right_done:
                ret

; ---------------------------------------------------------------------------
; gfx_paint_flood -- extend the seed to its maximal span
; (gfx_paint_extend_lr), push it, then drain the stack via gfx_paint_process
; until empty or GFX_POVF fires. Clobbers everything.
;
; The seed is painted and used as the flood origin even when its own colour
; equals GFX_B: `PAINT(100,100),7,1` on a plain background already equal to the
; border still floods, and so does a seed placed on a drawn border pixel.
; "== B stops the walk" applies only to pixels the flood extends into. A seed
; that already reads the paint colour is refused: see the admission test below
; (VG-8020 differential, docs/spec-basic-graphics-g5.md; docs/spec-basic-paints2seed.md).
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
                ; Seed admission. The test differs per mode:
                ;
                ;   MULTICOLOUR -- refuse iff the cell already reads B:
                ;     `LINE(20,20)-(60,60),15,B : PAINT(20,20),9,15`
                ;        -> POINT(20,20)=15 (the seed cell is still the wall),
                ;           POINT(40,40)=4 (the interior was never entered)
                ;     `PAINT(10,10),9,4` with the background at 4
                ;        -> POINT(10,10)=4, the seed itself unpainted
                ;     a seed already coloured C floods normally
                ;
                ;   SCREEN 2 -- the mirror: refuse iff it already reads C:
                ;     `PSET(10,10),9 : PAINT(10,10),9,7` -> POINT(10,0)=4
                ;     `LINE(20,20)-(60,60),15,B : PSET(30,30),9 : PAINT(30,30),9,15`
                ;        -> POINT(50,50)=4, the interior never entered
                ;     This also covers an undrawn seed, which only arises when
                ;     C == the background:
                ;     `LINE(20,20)-(60,60),15,B : PSET(35,30),9 : PAINT(30,30),4,15`
                ;        -> POINT(35,30)=9, that drawn pixel survives (a flood would
                ;           repaint it with C == bg and the clash rule would clear it;
                ;           it must be on the seed's row to reach the looser walk)
                ;
                ; gfx_paint_read takes D=y, E=x in registers; it does not read
                ; GFX_PTESTX/GFX_PTESTY.
                ld      a,(GFX_PFY)
                ld      d,a
                ld      a,(GFX_PXL)
                ld      e,a
                call    gfx_paint_read      ; A = the seed's EFFECTIVE colour
                ld      b,a
                call    gfx_is_mc           ; Zf=1 iff MULTICOLOUR (clobbers A only)
                ld      a,(GFX_B)           ; MC: the border colour
                jr      z,gpf_seed_cmp
                ld      a,(GFX_C)           ; SCREEN 2: the paint colour
gpf_seed_cmp:
                cp      b
                ret     z                   ; not admissible -> paint NOTHING at all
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
; Evidence: scratchpad/vram_fidelity.py.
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
; In SCREEN 2 gfx_paint_inside is just "effective colour != C": inside =
; passable AND colour != C, and passable fails only for a drawn pixel when
; C == B and colour == B, i.e. colour == C, which the second clause already
; refuses. So the border colour drops out, and each nibble of the colour byte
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
; Evidence: scratchpad/g6_draw_notes.md.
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
                cp      16
                jp      nc,gdrw_err5        ; C > 15 -> ERR 5 (measured)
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
; Evidence: scratchpad/drawalloc_probe.out, scratchpad/drawbuf_probe.out, scratchpad/drawinplace_before.out.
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
; Evidence: scratchpad/drawsub_probe.py.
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
                ld      (GFX_DTX),hl        ; provisional: absolute target X
                push    af
                call    gdrw_getc           ; (ran off the end -> ERR 5, inside getc)
                cp      ','
                jr      nz,gdrw_err5        ; no 2nd operand -> ERR 5
                call    gdrw_arg_signed
                ld      (GFX_DTY),hl
                pop     af
                or      a
                jr      z,gdo_m_abs         ; no sign on operand 1 -> absolute move
                ; --- relative: both operands are scaled AND rotated ---
                ld      hl,(GFX_DTX)
                call    gdrw_scale_hl
                ld      (GFX_DDX),hl
                ld      hl,(GFX_DTY)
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
                ld      (GFX_DTX),hl
                ld      hl,(GRPACY)
                ld      de,(GFX_DDY)
                add     hl,de
                ld      (GFX_DTY),hl
                ; fall through

; ---------------------------------------------------------------------------
; gdrw_move_abs -- draw (unless B) from the cursor to (GFX_DTX,GFX_DTY), then
; advance the cursor (unless N).
;
; Both endpoints are clamped to the screen before rasterising, as LINE does; the
; ideal line is never clipped. GRPAC still follows the unclipped coordinate
; (`DRAW"BM300,250"` leaves GRPACX/GRPACY on 300/250), so the clamp sits below
; gdrw_move_rel's target arithmetic and the cursor write in gdrw_mv_cursor reads
; the raw GFX_DTX/GFX_DTY.
; ---------------------------------------------------------------------------
; Evidence: scratchpad/drawclamp_char.py.
gdrw_move_abs:
                ld      a,(GFX_DFB)
                or      a
                jr      nz,gdrw_mv_cursor   ; B prefix: move only, GXPOS untouched
                ld      hl,(GRPACX)
                ld      (GFX_X1),hl
                ld      hl,(GRPACY)
                ld      (GFX_Y1),hl
                ld      hl,(GFX_DTX)
                ld      (GFX_X2),hl
                ld      hl,(GFX_DTY)
                ld      (GFX_Y2),hl
                call    gfx_clamp_coords    ; both endpoints, as LINE
                call    gfx_draw_seg        ; the rasteriser
                call    gdrw_gxpos
gdrw_mv_cursor:
                ld      a,(GFX_DFN)
                or      a
                ret     nz                  ; N prefix: the position does not advance
                ld      hl,(GFX_DTX)
                ld      (GRPACX),hl
                ld      hl,(GFX_DTY)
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
; so clamp-then-compare agrees with compare-then-clamp, ties included.
; gfx_bres_init only reads these four cells, so rasterisation leaves them intact.
; ---------------------------------------------------------------------------
; Evidence: scratchpad/drawclamp_wa2.py.
gdrw_gxpos:
                ld      hl,(GFX_Y2)         ; the CLAMPED target y
                ld      de,(GFX_Y1)         ; the CLAMPED start y
                or      a
                sbc     hl,de               ; target.y - start.y
                jp      m,gdrw_gx_start     ; target is HIGHER up -> the start wins
                ld      hl,(GFX_X2)
                ld      (GXPOS),hl
                ld      hl,(GFX_Y2)
                ld      (GYPOS),hl
                ret
gdrw_gx_start:
                ld      hl,(GFX_X1)
                ld      (GXPOS),hl
                ld      hl,(GFX_Y1)
                ld      (GYPOS),hl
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
; G7 -- sprites (docs/spec-basic-graphics-g7.md). GFX_OP = 7 / 8 / 9.
; ===========================================================================
;   GFX_OP = 7  -> gfx_spr_wpat: write pattern entry GFX_SN from GFX_VBUF
;          = 8  -> gfx_spr_rpat: read  pattern entry GFX_SN into GFX_VBUF
;          = 9  -> gfx_spr_attr: merge the given PUT SPRITE arguments into the
;                                attribute entry for plane GFX_SN
;
; The split: the resident half evaluates; everything downstream of the values is
; decided here: the 8/32-byte entry size from RG1SAV, the entry address and its
; `& $3FFF` wrap, the zero-pad, the domain checks (returned as GFX_RES = 5), the
; early-clock rule for a negative x, the x4 pattern scaling in 16x16 mode, and
; the merge that makes an omitted argument keep the byte already in the entry.
;
; VRAM access uses the di-guarded gfx_vram_wr / gfx_vram_rd, so each byte's
; address latch is atomic against the ISR. At most 32 bytes move; these run under
; the DI CALSLT entered with. Clean-room: own design; table addresses and the VDP
; port contract are published hardware documentation, the behavioural rules come
; from black-box measurement. No disassembly.

; --- gvw_body / gvr_body: move B bytes between VRAM (HL) and RAM (DE) -------
; Evidence: scratchpad/g7_sprite_notes.md.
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

; --- gfx_spr_addr: pattern entry GFX_SN -> HL = address, B = entry size -----
; The address is deliberately not clamped: `SPRITE$(255)` in 16x16 mode wraps
; inside the 16 KB of VRAM, as the reference does.
; n outside 0..255 -> CF set, GFX_RES = 5.
gfx_spr_addr:
                ld      a,(RG1SAV)
                and     $02                 ; bit 1 = 16x16 (bit 0 is magnification,
                ld      b,8                 ; which does not change the entry size)
                jr      z,gsa_size
                ld      b,32
gsa_size:
                ld      de,(GFX_SN)
                ld      a,d
                or      a
                jr      nz,gfx_spr_err5     ; n < 0 or n > 255 -> ERR 5
                ld      hl,0
                ld      a,b
gsa_mul:
                add     hl,de               ; HL = size * n
                dec     a
                jr      nz,gsa_mul
                ld      de,GFX_SPAT_BASE
                add     hl,de
                ld      a,h
                and     $3F                 ; AND $3FFF -- VRAM wraps, it does not clamp
                ld      h,a
                or      a                   ; CF = 0: address valid
                ret
gfx_spr_err5:
                ld      a,5                 ; the resident raises this as ERR 5
                ld      (GFX_RES),a
                scf
                ret

; --- gfx_spr_wpat: GFX_OP = 7, SPRITE$(n) = <string> -----------------------
; The resident hands over the string descriptor in GFX_SDESC; up to 32 body bytes
; are copied to GFX_VBUF and the rest of the entry is zero-padded.
gfx_spr_wpat:
                call    gfx_spr_addr
                ret     c
                push    hl                  ; [entry address]
                push    bc                  ; [entry size]
; stage the entry from the descriptor ([len][ptr] in page-3 RAM): the copy,
; the truncate and the zero-pad all happen here.
                ld      hl,(GFX_SDESC)
                ld      a,(hl)
                inc     hl
                ld      c,a                 ; C = the assigned length
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = body address
                ld      de,GFX_VBUF
                ld      b,32
gsw_lp:
                ld      a,c
                or      a
                jr      z,gsw_zero          ; body exhausted -> zero-pad the rest
                dec     c
                ld      a,(hl)
                inc     hl
                jr      gsw_put
gsw_zero:
                xor     a
gsw_put:
                ld      (de),a
                inc     de
                djnz    gsw_lp              ; a longer string is simply never read
                pop     bc                  ; [entry size]
                pop     hl                  ; [entry address]
                ld      de,GFX_VBUF
                jr      gvw_body            ; B = the entry size

; --- gfx_spr_rpat: GFX_OP = 8, A$ = SPRITE$(n) -----------------------------
; Always hands back EXACTLY the entry size (8 or 32) -- never the length that was
; assigned. The resident allocates a temp string of GFX_VLEN and copies GFX_VBUF.
gfx_spr_rpat:
                call    gfx_spr_addr
                ret     c
                ld      a,b
                ld      (GFX_VLEN),a
                ld      de,GFX_VBUF
                jr      gvr_body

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
; Evidence: scratchpad/g7_chgmod_init.py.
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
