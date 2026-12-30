- [x] **D-XBASICPAINT — PAINT inside CALL TURBO ON does nothing in SCREEN 5 and up on our MSX2 and MSX2+**
      🎚️ TIER 3 — reason: X-BASIC (BASIC-KUN) is widely used, and a program that fills a shape in SCREEN 5 to 8 shows it empty or stops.
      🤖 **AUTONOMOUS** — measure what the call does, then answer at that address.
      WHAT: for PAINT in SCREEN 5 and up X-BASIC jumps, through EXTROM ($015F), to $266E in the sub-ROM. That is a place inside the original sub-ROMs,
      not a published entry. Ours has other code there. A program with PSET, CIRCLE, a filled LINE and PAINT in SCREEN 5 answers 9 for a dot in the
      circle on the NMS 8250 and the FS-A1WSX; ours answers 4 (not filled) on the MSX2 and ends with "Type mismatch in 65534" on the MSX2+.
      In SCREEN 2, where X-BASIC calls BASIC's own $59E3, ours fills it as four originals do. The rest of the drawing agrees.
      FOUND: 2026-12-30, while looking at C-BIOS issue 27 (that issue itself, ON SPRITE GOSUB in the turbo part, is $7810 and works).
      HOW: registers and work area as X-BASIC sets them, then the call from a program of our own on the originals (result and picture only).
      ✅ **CLOSED 2026-12-30**: the sub-ROMs answer at $266E with BASIC's own PAINT; X-BASIC's PAINT in SCREEN 5 fills as on the NMS 8250, the FS-A1WSX
      and the FS-A1GT, and the call gives the same picture and HL as four originals in SCREEN 5 to 8 ([evidence/msx2calls_probe.out](../../evidence/msx2calls_probe.out)).
