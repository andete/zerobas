- [x] **D-GCSC01 — IN SCREEN 0 / 1 THE GRAPHICS-CURSOR CALLS WORK AS IN SCREEN 3 ON THE VG-8020**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      19 cases in SCREEN 1, 19 in SCREEN 0, registers included: MAPXYC, RIGHTC, LEFTC, UPC, DOWNC, TUPC, TDOWNC, SETC, READC
      and NSETCX behave exactly as in SCREEN 3 (CMASK $F0 / $0F, blocks, TDOWNC stopping at block row 47, CLOC $05x7, SETC a
      nibble into the pattern byte and no colour byte, NSETCX block by block). So GRPPRT in SCREEN 0 / 1 writes what SCREEN
      3 drawing writes. C-BIOS's SETC / RIGHTC / TDOWNC treat only SCRMOD 3 as blocks. (The NMS 8250 differs here.)
      📏🔨 **MEASURED AND FIXED -- CLOSED (2026-12-03).** No spec page had a SCREEN 0 / 1 case (MAPXYC 2; RIGHTC .. NSETCX
        none). Scratch variants of the round's own probes, each call's first four SCREEN 3 cases run with SCRMOD 0 and 1
        (evidence/xgfxscr01.asm@a5bdd1314: RIGHTC LEFTC UPC TUPC DOWNC TDOWNC, 48 cases; xgfx3scr01.asm: READC SETC NSETCX, 24),
        `--row nodisk`: all but SETC the VG-8020's byte for byte -- the pinned C-BIOS's a550e4b ([`AE_gcsc01.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_gcsc01.out)); SETC
        differed in all 8 cases ([`AE_gcsc01_b.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_gcsc01_b.out)): zerobas answers SETC with its OWN bios_setc (basic/islands.asm, D-SETCCOL),
        which took the SCREEN 3 path for SCRMOD 3 only -- SCREEN 0 / 1 wrote SCREEN 2's colour byte (VRAM block 8) and
        left the pattern byte, where the VG-8020 writes the nibble ($3F -> $35). Fix, 0 B: `cp 2 / jr nz, bsc_s3` -- blocks
        in every mode but SCREEN 2, C-BIOS's rule. After: 24 of 24 the VG-8020's ([`AE_gcsc01_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_gcsc01_fix.out); predicted: hit);
        GRPPRT, which draws SCREEN 0 / 1 / 3 through SETC ("every SCRMOD but 2"), follows. SETC.md / GRPPRT.md spec_live OK;
        unit, graphics-, paintbios-, linemax-acceptance green (evidence/AE_gc_*.out).
