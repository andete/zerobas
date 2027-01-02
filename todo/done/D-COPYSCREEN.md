- [x] **D-COPYSCREEN — `COPY SCREEN` is missing on MSX2 and up**
      🎚️ TIER 4 — a statement for the video digitiser that few machines have; a program using it stops with `Syntax error`.
      🤖 **AUTONOMOUS** — measure on the originals, then build it in the sub-ROM, which has room.
      WHAT: measured on the NMS 8250, HB-F700P, FS-A1WSX and FS-A1GT, none with a digitiser: `COPY SCREEN`, `COPY SCREEN 0` and
      `COPY SCREEN 0,1` do nothing visible in SCREEN 0; `COPY SCREEN 5` and `COPY SCREEN 9` give error 5, `COPY SCREEN,` error 24,
      `COPY SCREEN 1,2,3` error 2, `COPY SCREEN"x"` error 13. zerobas gives error 2 for all.
      TO DO: which VDP registers the statement writes in SCREEN 5 to 8 for each argument, and which hook it calls; build that.
      ✅ **CLOSED 2026-12-30**: `bas_copy_screen` ([cbios/src/basic_sub.asm](../../cbios/src/basic_sub.asm)). It calls no hook. The mask goes to register 7
      and the digitise bit of register 0 is on for one frame, or two in mode 1. Check: [copyscreen_probe.py](../../probes/bios/copyscreen_probe.py), 35 statements
      on four originals and ours; errors: [copyscreen.msx2.bas](../../probes/basic/answers/copyscreen.msx2.bas).
