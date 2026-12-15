- [x] **D-WASEGHIMEM — CLEAR with a new ceiling left the relocated file blocks' mode bytes as the RAM held them**
      (Found 2026-12-15 while fixing CALL FORMAT: a RAM chain one byte lower turned clearclose's himem row red.)
      🎚️ TIER 1 — CLEAR with a HIMEM argument, then file I/O: it must close and reopen files as the CF-3300 does.
      🐞 DEFECT — `CLEAR 200,&HE000` (MAXFILES=1) puts FCB #1 at $DEF7 and FCB #0 at $DDEE. Our CLEAR closed the
      files and stored the ceiling but never wrote the blocks' mode bytes at their new place, so whatever the RAM
      held there read as an open file: the boot path's MSX-DOS RAM chain (install_dos_env) had left a byte at
      $DEF7, and when that chain moved down a byte it was nonzero, so the reopen was `e 54`.
      The first account here (the $F368 / $F36B bodies as the reader) was wrong: with both hooks RET the row
      stayed red.
      ✅ Joost 2026-12-15: "follow the reference". Measured on the CF-3300, black-box:
        * under BASIC $F368 = C9 57 DF and $F36B = C9 59 DF: RET, the address kept; HIMEM $DE77 as ours.
          hrunc_tail (disk/kernel-errtext.asm) now writes $C9 into both before BASIC starts.
        * after `CLEAR 200,&HE000` both mode bytes read 0 (evidence/clearmode_ref.out); ours read 255 255.
          CLEAR's and MAXFILES's end (fch_modes_zero, basic/files.asm) now zeroes block +0 of #0 .. #MAXFILES.
      The spare byte that held WA_SEG at $DEC8 is gone; clearclose 7/7 with WA_SEG at $DEC7.
