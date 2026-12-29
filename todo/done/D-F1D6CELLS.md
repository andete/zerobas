- [x] **D-F1D6CELLS — something uses $F1D6..$F1D8 that no RAM map declares**
      🎚️ TIER 6 — nothing visible breaks today; an undeclared cell is a trap for the next thing placed there.
      🤖 **AUTONOMOUS** — measure, then declare the cell or move what uses it.
      (Found 2026-12-17, D-DISKVEWINDOW.) RES_PRINT's RAM copy at $F1C9 grew from 13 to 16 bytes, and spec-live's
      xbblk4.asm (the BDOS block functions through $F37D under BASIC, no STROUT, so RES_PRINT never runs) stopped
      reaching its done marker on both its rows; a build of the same length with NOPs in place of the new call failed
      the same way, a 13-byte one passes. docs/ram-map.md lists RES_PRINT at $F1C9 (13 B) and P1_BLIT at $F1D9;
      docs/ram-atlas.md has $F1D6-$F22B as one run with nothing named. The fix shipped kept RES_PRINT at 6 bytes.
      ➡️ When picked up: rebuild with RES_PRINT padded to 16 bytes in a worktree, run xbblk4.asm (tools/spec_live.py
      probes/bios/spec/xbblk_rules.py) with a read / write watchpoint on $F1D6..$F1D8, record each PC (our code: trace
      it; a reference's: the address only), then name the cell in disk/init.asm and the RAM map.
      ✅ **CLOSED 2026-12-30**: nothing uses them. A read and write watch on `$F1CF`-`$F1D8` stayed silent during the block functions (xbblk1, xbblk4) and a session of MSX-DOS and back to BASIC, while the same watch saw our writes at `$F1C9`-`$F1CE`.
