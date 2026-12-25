# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: graphics pixel-math leaves, no emulator (msxtest Z80 sim).

G1 (docs/spec-basic-graphics-g1.md §6): sub/graphics.asm `gfx_calc_addr`, the
SCREEN-2 (x,y) -> pattern-byte address + mask primitive.

G2 (docs/spec-basic-graphics-g2.md §8): the pure-math leaves G2 adds:
  * gfx_color_rmw     the colour-clash decision (sub/graphics.asm)  [rom_base=0]
  * gfx_point_extract the POINT pixel-colour read (sub/graphics.asm) [rom_base=0]
  * gfx_in_range      the resident on-screen range test (basic/graphics.asm)
                      -- in the main ROM [rom_base=MAIN_BASE]

Oracle: the VG-8020 black-box pins (spec-basic-graphics.md §11.2/§11.3/§11.8 and
the G2 capture pass). Assembles the real asm and drives it by label; locks the
logic that the VG-8020 differential (basic_probe_graphics.py) proves. Never ROM
disassembly.
"""
import os
import random
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main, carry, load_symbols  # noqa: E402



def _w16(v):
    return v & 0xFFFF



SUB_ROM = tp("zb_graphics_sub.rom")
SUB_SYM = tp("zb_graphics_sub.sym")
RES_ROM = tp("zb_graphics_res.rom")
RES_SYM = tp("zb_graphics_res.sym")

# --- gfx_calc_addr (G1): (x,y) -> (pattern byte addr, MSB-first mask) ---------
ADDR_CASES = [
    # x,   y,    addr,  mask
    (0,   0,     0,    0x80),   # origin
    (8,   0,     8,    0x80),   # next char column -> +8 bytes
    (0,   8,   256,    0x80),   # next char row    -> +256 bytes
    (3,   0,     0,    0x10),   # x&7=3 -> $80>>3
    (255, 191, 6143,   0x01),   # bottom-right pixel
    (1,   0,     0,    0x40),
    (7,   0,     0,    0x01),
    (9,   0,     8,    0x40),
    (128, 96, 3200,    0x80),
    (255, 0,   248,    0x01),
    (0,   191, 5895,   0x80),
]

# --- gfx_color_rmw (G2): in A=c, B=cur, D=mask, E=pattern -> A=colour, E=pattern --
# Oracle: spec-basic-graphics.md §11.3 and the VRAM readings in
# evidence/drawclash_vram.out. cur = hi(fg)|lo(bg).
#   c == bg               -> clear the bit, colour unchanged
#   (pattern|mask) == $FF and c != fg -> clear the bit, bg := c (fg kept)
#   otherwise             -> set the bit, colour (c<<4)|bg
#   (c, cur, mask, pattern, want_colour, want_pattern)
RMW_CASES = [
    (15, 0x04, 0x80, 0x00, 0xF4, 0x80),  # PSET(0,0),15 after COLOR15,4 -> $F4 (§11.3)
    (6,  0xF4, 0x40, 0x80, 0x64, 0xC0),  # clash: PSET(1,0),6 rewrites the shared fg
    (4,  0xF4, 0x80, 0x80, 0xF4, 0x00),  # c == bg(4) -> clear the bit, colour untouched
    (1,  0x04, 0x80, 0x00, 0x14, 0x80),  # bg=4, c=1 -> set, $14
    (13, 0x04, 0x80, 0x00, 0xD4, 0x80),  # omitted-c PSET uses FORCLR=13 -> $D4
    (6,  0x64, 0x80, 0x00, 0x64, 0x80),  # PRESET(0,0),6 == PSET,6 (§11.3)
    (0,  0x40, 0x80, 0x80, 0x40, 0x00),  # c=0 == bg 0 -> clear
    (3,  0x21, 0x80, 0xFF, 0x23, 0x7F),  # full byte, new colour -> bg
    (3,  0x21, 0x01, 0xFE, 0x23, 0xFE),  # seven set + the eighth -> $FE / $23
    (2,  0x21, 0x80, 0xFF, 0x21, 0xFF),  # full byte, SAME colour -> unchanged
    (2,  0x21, 0x01, 0xFE, 0x21, 0xFF),  # the eighth in the same colour -> $FF
    (5,  0x23, 0x40, 0x7F, 0x53, 0x7F),  # not full -> the ordinary clash ($7F / $53)
    (1,  0x21, 0x80, 0xFF, 0x21, 0x7F),  # c == bg on a full byte -> clear
]

# --- gfx_point_extract (G2): in A=pattern, B=mask, C=colour -> A=nibble --------
#   bit set -> hi (fg) nibble ; bit clear -> lo (bg) nibble
#   (pattern, mask, colour, expected_nibble)
POINT_CASES = [
    (0x80, 0x80, 0xD4, 13),   # bit set, colour fg13|bg4 -> 13
    (0x00, 0x80, 0xD4, 4),    # bit clear -> bg 4
    (0x40, 0x40, 0x94, 9),    # bit set (mid mask), fg9|bg4 -> 9
    (0x00, 0x01, 0x94, 4),    # bit clear -> bg 4
    (0xFF, 0x01, 0x2A, 2),    # bit set, fg2|bg10 -> 2
]

# --- gfx_in_range (G2): in BC=x, DE=y (int16) -> CF=1 iff on-screen -----------
#   (x, y, in_range?)
RANGE_CASES = [
    (0, 0, True), (255, 191, True), (255, 0, True), (0, 191, True),
    (100, 100, True), (128, 96, True),
    (256, 0, False), (0, 192, False), (300, 100, False), (32767, 0, False),
    (0xFFFF, 0, False),      # -1
    (0, 0xFFFF, False),      # y = -1
    (100, 192, False),
]


# --- gfx_draw_seg: the dots of a line, in order --------------------------------
# Oracle: the VG-8020 captured bitmaps (evidence/g3_line_char.out). pybres() is the
# rule that fits them and 96 random lines over a drawing (gate: hrun-acceptance): from
# the upper end, at equal height from the second point; err = dmaj>>1, step at
# err >= dmaj. It is asserted == the captures; the asm is then asserted == pybres.
CAPTURED = {
    (0, 0, 20, 7): {(x, y) for y, xs in {
        0: [0, 1], 1: [2, 3, 4], 2: [5, 6, 7], 3: [8, 9], 4: [10, 11, 12],
        5: [13, 14, 15], 6: [16, 17, 18], 7: [19, 20]}.items() for x in xs},
    (0, 0, 7, 20): {(x, y) for x, ys in {
        0: [0, 1], 1: [2, 3, 4], 2: [5, 6, 7], 3: [8, 9], 4: [10, 11, 12],
        5: [13, 14, 15], 6: [16, 17, 18], 7: [19, 20]}.items() for y in ys},
    (0, 0, 15, 15): {(i, i) for i in range(16)},
    (0, 15, 15, 0): {(x, 15 - x) for x in range(16)},
}
# battery for asm == pybres (both directions -> direction independence; axis-aligned)
BRES_LINES = list(CAPTURED) + [
    (20, 7, 0, 0), (7, 20, 0, 0), (15, 15, 0, 0), (15, 0, 0, 15),  # reversed
    (0, 2, 20, 2), (3, 0, 3, 20), (5, 5, 5, 5),                     # horiz/vert/degenerate
    (0, 0, 200, 70), (200, 70, 0, 0), (10, 100, 100, 10),          # bigger, both dirs
]


def pybres(x0, y0, x1, y1):
    if y0 >= y1:
        x0, y0, x1, y1 = x1, y1, x0, y0
    dx, dy, sx = abs(x1 - x0), y1 - y0, 1 if x1 >= x0 else -1
    steep = dy > dx
    major, minor = (dy, dx) if steep else (dx, dy)
    x, y, err, pts = x0, y0, major >> 1, [(x0, y0)]
    for _ in range(major):
        err += minor
        step = err >= major
        if step:
            err -= major
        x += sx if step or not steep else 0
        y += 1 if step or steep else 0
        pts.append((x, y))
    return pts


def _rd16s(m, name):
    b = m.peek(m.addr(name), 2)
    v = b[0] | (b[1] << 8)
    return v - 0x10000 if v >= 0x8000 else v


def zbres(m, x0, y0, x1, y1, plotter="gfx_rmw_g2"):
    """The dots gfx_draw_seg plots (SCREEN 3: with plotter gfx_rmw_at_mc), in order; the plot itself spoils every register it may."""
    for name, val in (("GFX_X1", x0), ("GFX_Y1", y0), ("GFX_X2", x1), ("GFX_Y2", y1)):
        m.poke_w(m.addr(name), val)
    pts = []

    def plot(mm):
        pts.append((mm.cpu.e, mm.cpu.d))
        mm.cpu.a = mm.cpu.bc = mm.cpu.de = mm.cpu.hl = 0x55
    m.trap(plotter, plot)
    m.call("gfx_draw_seg")
    del m.traps[m.addr(plotter)]
    return pts


# --- PAINT (docs/keywords/PAINT.md) -----------------------------------------
# The tenant's span-fill engine (sub/graphics.asm gfx_paint_flood/_process/
# _scan_row + the span stack below SP) is pure RAM-and-VDP-access logic. msxtest has
# no VDP model (real colour-clash/latch behaviour is differential-only,
# probes/basic/basic_probe_graphics.py), so gfx_paint_read (the border test's VDP
# read) and gfx_paint_plot (the paint) are trapped against a host-side "virtual
# screen" dict {(x,y): colour}. The span stack and the extend/scan/push/pop
# control flow are the real assembled tenant.
def py_paint_flood(screen, w, h, seed, C, B):
    """Oracle for gfx_paint_inside's rule: 4-connected flood from seed, painting
    C, stopping a walk at a pixel whose colour is already C and, only when
    C == B, also at one whose colour is B (see sub/graphics.asm gfx_paint_op's
    header for why "already C" is needed). Bit-aware: a pixel absent from
    `screen` is undrawn background; it can never be a B-border, only the
    "already C" rule stops it. `screen` encodes "drawn" as "has an entry" (a
    fixture never stores a drawn pixel of colour 0). `screen` is mutated in
    place; returns the painted-pixel set."""
    def inside(x, y):
        if not (0 <= x < w and 0 <= y < h):
            return False
        if (x, y) in screen:
            colour = screen[(x, y)]
            # In SCREEN 2 a drawn pixel bounds only when C == B. Measured on both
            # references: with C != B the walk does not bound at all and fills
            # past every wall, including one whose colour is neither B nor C;
            # the rival "only B-coloured pixels stop bounding" is refuted by the
            # same rows. Written from the rule, not from the Z80: the
            # emulator-side rows (ntwall_sep / ntwall_probe / graphics-
            # acceptance) validate against the references, and this oracle is an
            # independent expression of the same rule so the two can disagree.
            if C != B:
                return colour != C
            return colour != B and colour != C
        return C != 0               # background (bit clear) -- B can't block it
    sx, sy = seed
    if not inside(sx, sy):
        return set()
    stack, painted = [(sx, sy)], set()
    while stack:
        x, y = stack.pop()
        if not inside(x, y):
            continue
        screen[(x, y)] = C
        painted.add((x, y))
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if inside(nx, ny):
                stack.append((nx, ny))
    return painted


def run_asm_paint(m, screen, seed, C, B):
    """Drive the real gfx_paint_op against `screen` (mutated in place) via
    trapped gfx_paint_read/gfx_paint_plot. Returns GFX_POVF (1 = the span
    stack overflowed and the fill aborted early).

    gfx_paint_read (header in sub/graphics.asm) reports both the effective
    colour and, via Zf, whether the pixel is drawn (present in `screen`); a
    pixel absent from `screen` is undrawn background, Zf=1. This model cannot
    represent real VDP colour clash (one group's shared attribute byte); that
    is gated by the PAINT phases of probes/basic/basic_probe_graphics.py. The
    trapped model validates the flood-fill graph walk (topology, stack
    behaviour, termination) against the Python oracle below."""
    # gfx_paint_op's gfx_pstk_reset sets the span stack up from SP and ARYEND,
    # and ARYEND is found by walking the arrays from ARYTAB to their $00
    # terminator, so the harness supplies an empty array region as a booted
    # machine has. Otherwise ARYTAB=0 and the walk runs through the ROM forever.
    m.poke_w(m.addr("ARYTAB"), 0x9000)
    m.poke(0x9000, b"\x00")
    m.poke(m.addr("GFX_POVF"), 0)

    def do_read(mm):
        pt = (mm.cpu.e, mm.cpu.d)
        drawn = pt in screen
        mm.cpu.a = screen.get(pt, 0)
        mm.cpu.f = 0x00 if drawn else 0x40   # Zf=1 iff bit clear (background)
    m.trap("gfx_paint_read", do_read)

    # The SCREEN-2 neighbour-row scan asks gfx_paint_cell for a whole cell's
    # eight answers at once (C = the inside mask, bit 7 = column x&$F8), so that
    # leaf is trapped too, against the same virtual screen and the rule
    # gfx_paint_read's trap feeds gfx_paint_inside: in SCREEN 2 "inside" is
    # "effective colour != C", an undrawn pixel reading 0 (gfx_paint_cell's
    # header derives it). Untrapped, the cell path reads the idle bus ($FF) and
    # the first case runs away. The leaf's real byte logic is
    # tests/test_paintcell.py's subject (real VRAM bytes, old path vs new).
    def do_cell(mm):
        c = mm.peek(mm.addr("GFX_C"))[0]
        x0, y = mm.cpu.e & 0xF8, mm.cpu.d
        mask = 0
        for k in range(8):
            if screen.get((x0 + k, y), 0) != c:
                mask |= 0x80 >> k
        mm.cpu.c = mask
        mm.cpu.f &= ~0x01                    # CF=0: gpsr_next's "more"
    m.trap("gfx_paint_cell", do_cell)

    def do_plot(mm):
        x = mm.peek(mm.addr("GFX_PTESTX"))[0]
        y = mm.peek(mm.addr("GFX_PTESTY"))[0]
        c = mm.peek(mm.addr("GFX_C"))[0]
        screen[(x, y)] = c
    m.trap("gfx_paint_plot", do_plot)

    # Second write path: a span's whole cells go through gfx_paint_row, which
    # splits the span the way gbf_row splits a `,BF` scanline and writes each
    # fully covered cell blind through gfx_span_bytes (pattern $00 + the colour
    # in the background nibble; docs/spec-basic-paintvram.md). Untrapped, those
    # pixels are absent from the model, gfx_paint_read reports them undrawn, and
    # the walk is driven by a screen that never got painted.
    # in: B = cell count, D = y, E = x of the first (cell-aligned) whole cell.
    # This is still a pixel model; the byte encoding it stands for is gated by
    # basic_probe_graphics.py's PHASE H-V.
    def do_span_bytes(mm):
        n, y, x0 = mm.cpu.b, mm.cpu.d, mm.cpu.e
        c = mm.peek(mm.addr("GFX_C"))[0]
        for k in range(n * 8):
            screen[(x0 + k, y)] = c
    m.trap("gfx_span_bytes", do_span_bytes)

    # SCREEN 2 explicitly: gfx_paint_row and gbf_row both branch on gfx_is_mc
    # (SCRMOD == 3), and an unset mode takes whatever the simulated RAM holds.
    m.poke(m.addr("SCRMOD"), 2)
    m.poke_w(m.addr("GXPOS"), seed[0])
    m.poke_w(m.addr("GYPOS"), seed[1])
    m.poke(m.addr("GFX_C"), C)
    m.poke(m.addr("GFX_B"), B)
    m.call("gfx_paint_op", max_steps=4_000_000)
    return m.peek(m.addr("GFX_POVF"))[0]


def rect_ring(x0, y0, x1, y1):
    """The 4 edges of an axis-aligned rectangle, as a set of (x,y) points."""
    pts = set()
    for x in range(x0, x1 + 1):
        pts.add((x, y0)); pts.add((x, y1))
    for y in range(y0, y1 + 1):
        pts.add((x0, y)); pts.add((x1, y))
    return pts


def naive_flood_pushes(w, h, seed, B, budget):
    """Teeth oracle: the same per-pixel stack shape as a scanline flood, but
    without gfx_paint_inside's "already == C" stop (only "!= B"): a painted
    pixel (marked 1, deliberately != B) always re-qualifies as fillable, so
    revisits never stop. Returns the push count (capped at `budget`) to show it
    explodes rather than converging."""
    def inside_naive(x, y, scr):
        return 0 <= x < w and 0 <= y < h and scr.get((x, y), 0) != B
    scr, stack, pushes = {}, [seed], 0
    while stack and pushes < budget:
        x, y = stack.pop()
        if not inside_naive(x, y, scr):
            continue
        scr[(x, y)] = 1
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if inside_naive(nx, ny, scr):
                stack.append((nx, ny))
                pushes += 1
    return pushes


def build_sub():
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "sub"), "--bin",
                    os.path.join(ROOT, "sub", "sub.asm"), SUB_ROM, SUB_SYM],
                   check=True, capture_output=True, cwd=ROOT)


def build_reloc():
    assemble_main(RES_ROM, RES_SYM)



# --- G6 DRAW (docs/spec-basic-graphics-g6.md §3/§4) --------------------------
# The two pure leaves of the DRAW tenant. Both are exactly measured rules, so
# the fixtures below are the measurements (evidence/g6_draw_notes.md §3/§4),
# not a re-derivation of the implementation.
#
#   gdrw_scale   distance = signed16((n * S) mod 65536) / 4, truncating toward
#                zero. The wrap is load-bearing: it makes `U32767` move down one
#                pixel on the reference.
#   gdrw_rotate  one angle step is (dx,dy) -> (dy,-dx); A1 turns U into L.
def zscale(m, n, s):
    m.poke_w(m.addr("GFX_DARG"), n & 0xFFFF)
    m.poke(m.addr("GFX_DSCALE"), [s & 0xFF])
    m.call("gdrw_scale")
    return _rd16s(m, "GFX_DARG")


def py_scale(n, s):
    p = (n * s) & 0xFFFF
    if p >= 0x8000:
        p -= 0x10000
    return int(p / 4) if p < 0 else p // 4     # truncate toward zero


def zrotate(m, dx, dy, angle):
    m.poke_w(m.addr("GFX_DDX"), dx & 0xFFFF)
    m.poke_w(m.addr("GFX_DDY"), dy & 0xFFFF)
    m.poke(m.addr("GFX_DANGLE"), [angle])
    m.call("gdrw_rotate")
    return _rd16s(m, "GFX_DDX"), _rd16s(m, "GFX_DDY")


# (n, S) pairs: the five large-count wraps measured on the reference, the
# quarter-unit cases, and the negative-rounding cases that discriminate
# truncate-toward-zero from floor (S3U-10 gives 7 on the reference, not 8).
DRAW_SCALE_CASES = [(n, s) for n, s in [
    (10, 4), (1, 4), (0, 4), (10, 1), (10, 2), (10, 3), (10, 5), (10, 7),
    (2, 5), (100, 255), (1000, 9), (9000, 9), (20000, 5), (123, 4),
    (32767, 4), (32768, 4), (33000, 4), (40000, 4), (65535, 4),
    (-5, 4), (-10, 3), (-10, 5), (-2, 1), (-2, 3), (-1, 4),
]]

MEASURED_SCALE = {          # the reference's own answers, as dy for `U<n>`
    (32767, 4): -1, (32768, 4): 0, (33000, 4): 232, (40000, 4): 7232,
    (65535, 4): -1, (10, 3): 7, (10, 5): 12, (2, 5): 2, (-10, 3): -7,
}

ROTATE_CASES = [
    # (dx, dy, angle, want) -- U is (0,-10), E is (+10,-10)
    ((0, -10), 0, (0, -10)),
    ((0, -10), 1, (-10, 0)),      # A1 turns U into L (measured)
    ((0, -10), 2, (0, 10)),       # A2 turns U into D
    ((0, -10), 3, (10, 0)),       # A3 turns U into R
    ((10, -10), 1, (-10, -10)),   # A1 turns E into H (measured)
    ((10, 0), 1, (0, -10)),       # A1 turns R into U
]

def run():
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} {msg}")

    # --- sub-ROM leaves (rom_base=0) ---
    build_sub()
    m = Machine(SUB_ROM, SUB_SYM, rom_base=0)

    for x, y, want_addr, want_mask in ADDR_CASES:
        cpu = m.call("gfx_calc_addr", d=y, e=x)
        check(cpu.hl == want_addr and cpu.c == want_mask,
              f"gfx_calc_addr x={x:>3} y={y:>3} -> addr={cpu.hl:>5} "
              f"(want {want_addr:>5}) mask=${cpu.c:02X} (want ${want_mask:02X})")

    for c, cur, mask, pat, want_col, want_pat in RMW_CASES:
        cpu = m.call("gfx_color_rmw", a=c, b=cur, d=mask, e=pat)
        ok = cpu.a == want_col and cpu.e == want_pat
        check(ok, f"gfx_color_rmw c={c:>2} cur=${cur:02X} mask=${mask:02X} pat=${pat:02X} "
                  f"-> col=${cpu.a:02X} pat=${cpu.e:02X}"
                  + ("" if ok else f"  want col=${want_col:02X} pat=${want_pat:02X}"))

    for pat, mask, col, want in POINT_CASES:
        cpu = m.call("gfx_point_extract", a=pat, b=mask, c=col)
        check(cpu.a == want,
              f"gfx_point_extract pat=${pat:02X} mask=${mask:02X} col=${col:02X} "
              f"-> {cpu.a} (want {want})")

    # --- pybres == the VG-8020 captured bitmaps (locks the oracle generator) ---
    for line, want in CAPTURED.items():
        got = set(pybres(*line))
        check(got == want, f"pybres{line} == captured VG-8020 bitmap "
              f"({len(got)} pts)" + ("" if got == want else f"  DIFF {got ^ want}"))

    # --- gfx_draw_seg == pybres, dot for dot in the same order --------------------
    rnd = random.Random(7)
    more = [tuple(rnd.randrange(n) for n in (256, 192, 256, 192)) for _ in range(60)]
    more += [(0, 0, 255, 191), (255, 0, 0, 191), (255, 191, 0, 190), (0, 0, 255, 0), (255, 0, 0, 0), (9, 191, 9, 0)]
    for line in BRES_LINES + more:
        want = pybres(*line)
        got = zbres(m, *line)
        check(got == want, f"gfx_draw_seg {line} -> {len(got)} dots"
              + ("" if got == want else f"  first difference {[p for p in zip(got, want) if p[0] != p[1]][:2]}"))

    # SCREEN 3: the same line between the end points' 4x4 cells.
    mode = m.peek(m.addr("SCRMOD"), 1)
    m.poke(m.addr("SCRMOD"), b"\x03")
    for line in BRES_LINES + more:
        want = [(4 * x, 4 * y) for x, y in pybres(*(c // 4 for c in line))]
        got = zbres(m, *line, plotter="gfx_rmw_at_mc")
        check(got == want, f"gfx_draw_seg SCREEN 3 {line} -> {len(got)} cells")
    m.poke(m.addr("SCRMOD"), mode)

    # --- gfx_clamp_coords: every line endpoint clamps to the screen, X to 0..255,
    # Y to 0..191 -- measured against the VG-8020 on 14 discriminating rows over
    # all four edges (LINE, spokes, box outlines).
    CLAMP_CASES = [
        # (x1, y1, x2, y2) -> clamped
        ((10, 20, 200, 150), (10, 20, 200, 150)),      # on-screen: unchanged
        ((-40, 20, 100, 80), (0, 20, 100, 80)),        # x1 < 0
        ((300, 20, 100, 80), (255, 20, 100, 80)),      # x1 > 255
        ((50, 250, 120, 100), (50, 191, 120, 100)),    # y1 > 191
        ((128, 96, 129, -304), (128, 96, 129, 0)),     # the arc_big_r400 spoke
        ((300, 300, 400, 400), (255, 191, 255, 191)),  # fully off -> corner
        ((-50, -50, 305, 241), (0, 0, 255, 191)),      # both endpoints off
        ((0, 0, 255, 191), (0, 0, 255, 191)),          # exact bounds: unchanged
        ((256, 192, -1, -32768), (255, 191, 0, 0)),    # one-off + extremes
        ((32767, 0, 0, 32767), (255, 0, 0, 191)),      # int16 max both axes
    ]
    for coords, want in CLAMP_CASES:
        for name, v in zip(("GFX_X1", "GFX_Y1", "GFX_X2", "GFX_Y2"), coords):
            m.poke_w(m.addr(name), _w16(v))
        m.call("gfx_clamp_coords")
        got = tuple(_rd16s(m, n) for n in ("GFX_X1", "GFX_Y1", "GFX_X2",
                                           "GFX_Y2"))
        check(got == want, f"gfx_clamp_coords {coords} -> {got} (want {want})")

    # --- gbf_split: the per-scanline run split --------------------------------
    # fl = (xl+7)>>3, fr = ((xr+1)>>3)-1; B = fr-fl+1 whole bytes (0 = none),
    # D = x of the first whole cell. Both halves are computed in 16 bits, and
    # the last three rows show why: xl+7 overflows a byte above 248 and fr
    # reaches -1 below xr=7. In 8 bits `LINE(255,0)-(255,0),,BF` would report
    # 32 whole bytes and blind-fill the whole scanline.
    SPLIT_CASES = [
        # (xl, xr) -> (whole-byte count, x of the first whole cell)
        ((0, 7), (1, 0)),          # exactly one cell
        ((8, 15), (1, 8)),         # exactly one cell, not the first
        ((0, 15), (2, 0)),         # two cells
        ((3, 20), (1, 8)),         # partial | whole | partial
        ((4, 11), (0, None)),      # 8 px, straddling: NO whole byte
        ((5, 5), (0, None)),       # one pixel
        ((0, 6), (0, None)),       # fr = -1
        ((0, 255), (32, 0)),       # the whole scanline
        ((1, 254), (30, 8)),       # the whole scanline bar both end pixels
        ((248, 255), (1, 248)),    # the LAST cell, whole
        ((249, 255), (0, None)),   # the last cell, partial -> fl = 32 > fr
        ((255, 255), (0, None)),   # xl+7 = 262: the 8-bit overflow row
    ]
    for (xl, xr), (want_n, want_x) in SPLIT_CASES:
        m.poke_w(m.addr("GFX_TX1"), _w16(xl))
        m.poke_w(m.addr("GFX_TX2"), _w16(xr))
        cpu = m.call("gbf_split")
        ok = cpu.b == want_n and (want_x is None or cpu.d == want_x)
        check(ok, f"gbf_split x={xl}..{xr} -> {cpu.b} whole byte(s) at x={cpu.d}"
                  f" (want {want_n}"
                  f"{'' if want_x is None else ' at x=%d' % want_x})")

    # gbf_shr3 is the 16-bit >>3 both halves use, including values a byte cannot
    # hold.
    for v, want in ((0, 0), (7, 0), (8, 1), (255, 31), (256, 32), (262, 32),
                    (0xFFFF, 0x1FFF)):
        cpu = m.call("gbf_shr3", h=(v >> 8) & 0xFF, l=v & 0xFF)
        check(cpu.hl == want, f"gbf_shr3 {v} -> {cpu.hl} (want {want})")

    # --- G5 PAINT -- the span stack -------------------------------------------
    # It grows down from GFX_PBASE and refuses below GFX_PFLOOR, so its capacity
    # is whatever memory the two cursors leave -- not a constant. The arms set the
    # cursors directly (gfx_pstk_reset derives them from SP and ARYEND).
    def pstk_setup(base, n):
        m.poke_w(m.addr("GFX_PBASE"), base)
        m.poke_w(m.addr("GFX_PSP"), base)
        m.poke_w(m.addr("GFX_PFLOOR"), base - 3 * n)   # room for exactly n entries
        m.poke(m.addr("GFX_POVF"), 0)

    pstk_setup(0xD000, 10)
    seq = [(1, 2, 3), (10, 20, 30), (191, 0, 255)]
    for y, xl, xr in seq:
        m.call("gfx_pstk_push", a=y, b=xl, c=xr)
    got = []
    while True:
        cpu = m.call("gfx_pstk_pop")
        if not carry(cpu):
            break
        got.append((cpu.a, cpu.b, cpu.c))
    check(got == list(reversed(seq)), f"gfx_pstk push/pop LIFO order {got}")
    _psp = m.peek(m.addr("GFX_PSP"), 2)
    check(_psp[0] | _psp[1] << 8 == 0xD000,
          "gfx_pstk: popping everything returns the cursor to the base")

    for n in (5, 200):
        # the capacity follows the room given, not a fixed count
        pstk_setup(0xD000, n)
        for i in range(n):
            m.call("gfx_pstk_push", a=i & 0xFF, b=0, c=0)
        ovf = m.peek(m.addr("GFX_POVF"))[0]
        check(ovf == 0, f"gfx_pstk: {n} entries fit in room for {n} (ovf={ovf})")
        m.call("gfx_pstk_push", a=99, b=0, c=0)
        ovf2 = m.peek(m.addr("GFX_POVF"))[0]
        check(ovf2 == 1, f"gfx_pstk: entry {n + 1} crosses the floor and sets overflow")

    # teeth: the last legal entry (the one ending exactly at the floor) stores its
    # payload, and the refused one did not overwrite it
    pstk_setup(0xD000, 4)
    for i in range(3):
        m.call("gfx_pstk_push", a=0, b=0, c=0)
    m.call("gfx_pstk_push", a=77, b=88, c=99)      # the 4th = last legal entry
    m.call("gfx_pstk_push", a=11, b=22, c=33)      # refused
    cpu = m.call("gfx_pstk_pop")
    check(carry(cpu) and (cpu.a, cpu.b, cpu.c) == (77, 88, 99),
          "teeth: the boundary push stores its payload and the refused one does "
          "not overwrite it (anti-green-build)")
    # an empty stack pops nothing and says so with CF clear
    pstk_setup(0xD000, 4)
    cpu = m.call("gfx_pstk_pop")
    check(not carry(cpu), "gfx_pstk: an EMPTY stack pops nothing (CF clear)")

    # --- G5 PAINT -- gfx_paint_inside/gfx_paint_passable decision logic -----
    # (gfx_paint_read trapped: A = the pixel's colour.) `passable`: not the border colour. `inside`: not the paint
    # colour either. In SCREEN 2 the resident makes the two the same, so only SCREEN 3 has rows with C != B.
    for b, c, colour, passable, inside in [
        (5, 5, 5, False, False),  # SCREEN 2: the paint colour bounds the fill
        (5, 5, 3, True,  True),   # ... and nothing else does
        (0, 0, 0, False, False),
        (5, 7, 5, False, False),  # SCREEN 3: the border colour
        (5, 7, 7, True,  False),  # painted already: walked over, not pushed again
        (5, 7, 3, True,  True),
    ]:
        for name, want in (("gfx_paint_passable", passable), ("gfx_paint_inside", inside)):
            m.trap("gfx_paint_read", lambda mm, c=colour: setattr(mm.cpu, "a", c))
            m.poke(m.addr("GFX_B"), b)
            m.poke(m.addr("GFX_C"), c)
            m.poke(m.addr("GFX_PTESTX"), 10)
            m.poke(m.addr("GFX_PTESTY"), 10)
            cpu = m.call(name)
            check(carry(cpu) == want, f"{name} B={b} C={c} colour={colour} -> {carry(cpu)} want {want}")

    # --- G5 PAINT -- whole-algorithm span-fill vs the Python oracle ---------
    # Case A: bounded box, C==B -- fill self-limits to the interior (spec's
    # bounded case).
    W, H = 40, 30
    walls_a = rect_ring(5, 5, 20, 20)
    screen_asm = {p: 2 for p in walls_a}
    screen_py = dict(screen_asm)
    seed_a = (12, 12)
    ovf_a = run_asm_paint(m, screen_asm, seed_a, C=2, B=2)
    want_a = py_paint_flood(screen_py, W, H, seed_a, C=2, B=2)
    got_a = {p for p, c in screen_asm.items() if c == 2 and p not in walls_a}
    check(ovf_a == 0 and got_a == want_a,
          f"G5 bounded box C==B: painted interior == oracle ({len(got_a)} pts)"
          + ("" if got_a == want_a else f"  DIFF {sorted(got_a ^ want_a)[:8]}"))
    leak = {p for p in got_a if not (5 < p[0] < 20 and 5 < p[1] < 20)}
    check(not leak, f"G5 bounded box: no leak outside the ring {sorted(leak)[:5]}")

    # Case B: concave L-shaped room, C==B -- a notch wall juts partway into the
    # room; the fill must wrap around its open end into the far chamber.
    # Regression pin: gfx_paint_scan_row only tests columns within its caller's
    # [xL,xR], so a span popped by gfx_paint_process must re-extend its own
    # left/right bounds (gfx_paint_extend_lr's header, sub/graphics.asm), else
    # the fill stalls at the notch and never reaches the far chamber. C == B
    # keeps it bounded: with C != B the reference does not bound at all, the
    # fill covers the whole domain and the notch discriminates nothing. The
    # C != B regime has its own case below.
    walls_b = rect_ring(2, 2, 25, 20)
    for y in range(2, 12):
        walls_b.add((14, y))
    screen_asm_b = {p: 2 for p in walls_b}
    screen_py_b = dict(screen_asm_b)
    seed_b = (5, 5)
    ovf_b = run_asm_paint(m, screen_asm_b, seed_b, C=2, B=2)
    want_b = py_paint_flood(screen_py_b, W, H, seed_b, C=2, B=2)
    got_b = {p for p, c in screen_asm_b.items() if c == 2 and p not in walls_b}
    check(ovf_b == 0 and got_b == want_b,
          f"G5 concave L-room C==B: matches oracle ({len(got_b)} pts)"
          + ("" if got_b == want_b else f"  DIFF {sorted(got_b ^ want_b)[:8]}"))
    check(any(x > 14 for x, y in got_b),
          "G5 concave room: fill wraps around the notch into the far chamber")
    check(not any(x < 2 or x > 25 or y < 2 or y > 20 for x, y in got_b),
          "G5 concave room C==B: the ring still bounds it (anti-overshoot pin)")

    # Case B2: the same room with C != B: the fill must leave the ring
    # entirely. The anti-overshoot pin above stops this pair being satisfied by
    # "paint everything always".
    screen_asm_b2 = {p: 2 for p in walls_b}
    screen_py_b2 = dict(screen_asm_b2)
    ovf_b2 = run_asm_paint(m, screen_asm_b2, seed_b, C=9, B=2)
    # The full 256x192 domain, not W x H: run_asm_paint always drives the real
    # gfx_paint_op over 256x192. Case B could use the 40x30 window because the
    # ring bounded the fill well inside it; here it does not, and a 40x30 oracle
    # reports a spurious 49152-point DIFF.
    want_b2 = py_paint_flood(screen_py_b2, 256, 192, seed_b, C=9, B=2)
    got_b2 = {p for p, c in screen_asm_b2.items() if c == 9}
    check(ovf_b2 == 0 and got_b2 == want_b2,
          f"G5 concave L-room C!=B: R-FLOOD, matches oracle ({len(got_b2)} pts)"
          + ("" if got_b2 == want_b2 else f"  DIFF {sorted(got_b2 ^ want_b2)[:8]}"))
    check(any(x < 2 or x > 25 or y < 2 or y > 20 for x, y in got_b2),
          "G5 concave room C!=B: the fill escapes the ring (the R-FLOOD row)")

    # Case C: seed at the screen corner (0,0) -- exercises the hardcoded
    # x=0/y=0 screen-edge stops against the REAL full domain (0..255x0..191);
    # an enclosing wall only on the right/bottom, relying on the screen edge
    # itself for the other two sides.
    walls_c = set()
    for y in range(0, 16):
        walls_c.add((15, y))
    for x in range(0, 16):
        walls_c.add((x, 15))
    screen_asm_c = {p: 2 for p in walls_c}
    screen_py_c = dict(screen_asm_c)
    seed_c = (0, 0)
    ovf_c = run_asm_paint(m, screen_asm_c, seed_c, C=4, B=4)
    want_c = py_paint_flood(screen_py_c, 256, 192, seed_c, C=4, B=4)
    got_c = {p for p, c in screen_asm_c.items() if c == 4}
    check(ovf_c == 0 and got_c == want_c and (0, 0) in got_c,
          f"G5 edge seed (0,0): matches oracle incl. the screen corner ({len(got_c)} pts)"
          + ("" if got_c == want_c else f"  DIFF {sorted(got_c ^ want_c)[:8]}"))

    # teeth: without gfx_paint_inside's "already == C" stop (only "!= B"), a
    # naive flood on the same open room (case B, C!=B) never converges -- the
    # own-design "!=B AND !=C" rule is load-bearing for termination, not just an
    # optimisation (see gfx_paint_op's own header).
    BUDGET = 20000
    naive_pushes = naive_flood_pushes(W, H, seed_b, B=2, budget=BUDGET)
    check(naive_pushes >= BUDGET,
          f"teeth: naive '!=B only' flood explodes past {BUDGET} pushes on the "
          f"SAME open room ({naive_pushes}) -- the 'already==C' rule is "
          "load-bearing for termination (anti-green-build)")
    check(len(want_b) < BUDGET,
          f"sanity: the real (correct) painted set is small/finite ({len(want_b)} "
          f"pts) vs the naive explosion's {BUDGET}+ pushes above")

    # --- resident leaf (resident) ---
    build_reloc()
    mr = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    for x, y, want in RANGE_CASES:
        cpu = mr.call("gfx_in_range", b=(x >> 8) & 0xFF, c=x & 0xFF,
                      d=(y >> 8) & 0xFF, e=y & 0xFF)
        got = carry(cpu)
        check(got == want,
              f"gfx_in_range x={x:>5} y={y:>5} -> {'in' if got else 'off':>3} "
              f"(want {'in' if want else 'off'})")

    # --- G6 DRAW leaves (same sub-ROM machine) ---
    for n, sc in DRAW_SCALE_CASES:
        got, want = zscale(m, n, sc), py_scale(n, sc)
        check(got == want, f"gdrw_scale n={n:>6} S={sc:>3} -> {got:>7} (want {want})")
    for (n, sc), want in MEASURED_SCALE.items():
        got = zscale(m, n, sc)
        check(got == want, f"gdrw_scale MEASURED n={n} S={sc} -> {got} (want {want})")
    # teeth: floor rounding instead of truncate-toward-zero would break exactly
    # the negative cases, so assert the two disagree where they should
    check(py_scale(-10, 3) == -7 and (-30 // 4) == -8,
          "teeth: the negative-count rule is truncate-toward-zero, not floor")
    for (dx, dy), ang, want in ROTATE_CASES:
        got = zrotate(m, dx, dy, ang)
        check(got == want, f"gdrw_rotate ({dx},{dy}) A{ang} -> {got} (want {want})")

    print("-------------------")
    print("test_graphics:", "PASS" if fails == 0 else f"FAIL ({fails})")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
