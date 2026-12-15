- [ ] **D-WASEGHIMEM — under BASIC the $F368 / $F36B bodies sit above HIMEM; CLEAR n,&HE000 hands them to BASIC**
      (Found 2026-12-15 while fixing CALL FORMAT: a WA_SEG one byte lower turned clearclose's himem row red.)
      🎚️ TIER 1 — CLEAR with a HIMEM argument, then file I/O: it must close and reopen files as the CF-3300 does.
      🐞 DEFECT — measured on the repack disk machine: after boot HIMEM = $DE77, $F368 = JP $DEC7/$DEC8 (WA_SEG_ROM)
      and $F36B = JP WA_SEG_RAM, the 27 bytes install_resident copies at init under the BASIC host too. With
      `CLEAR 200,&HE000` the file blocks cover $DDEA..$DFFF, and CLEAR's close runs while BASIC's bytes are there.
      WA_SEG at $DEC8: 7/7 (by layout luck). At $DEC7: `e 54` at the reopen. With $DEC0..$DEE8 zeroed before the
      CLEAR: LOF 0, the file's data lost. A 1-byte spare keeps $DEC8 for now (disk/runtime.asm, int_h_hiram_end).
      🙋 **NEEDS-JOOST** — RAM placement: where should the BASIC-host bodies of $F368 / $F36B live (or should they be wa_stub
      under BASIC, as build_wa_table's comment says they are until MSX-DOS starts)? List every reader of $DE77..$DFFF
      first, BASIC and MSX-DOS. The CF-3300 points these hooks at its own $DFxx code.
