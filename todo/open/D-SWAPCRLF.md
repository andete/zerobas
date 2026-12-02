- [ ] **UNDER MSX-DOS THE CF-3300'S DRIVE-SWAP PROMPT WAITS FOR THE KEY *BEFORE* ITS CLOSING CR LF; ZEROBAS PRINTS THE
      CR LF FIRST (D-SWAPCRLF, found 2026-12-02 by D-DOSDRVBX2 (1)'s screen).**
      🎚️ TIER 6 — the cursor's place while the prompt waits; the screen after the key is the same.
      🤖 **AUTONOMOUS** — black box against the CF-3300 (a screen taken DURING the wait).
      BDOSXD SFIRST B:, FOPEN A:, SNEXT, keys at 25 and 40 s only, screen at 60 s: both stop at the third "Insert
      diskette for drive B: / and strike a key when ready"; the CF-3300's cursor (the `.` the screen dump shows) is
      right after "ready", zerobas's at the start of the next line ([`AE_xd_snext_scr.out`](../../scratchpad/AE_xd_snext_scr.out) the CF-3300,
      [`AE_xd_snext_fix_scr.out`](../../scratchpad/AE_xd_snext_fix_scr.out) zerobas). dsel_bdos (disk/kernel.asm) prints dsl_text_2, which runs on into
      dsl_text_nl (disk/driver.asm), then `jp innoe_body`. The kernel.asm comment above dsel_bdos says
      "CR LF, and waits" -- from XB2_stock.out, a screen taken after the key, which cannot tell the two orders apart.
      ➡️ When picked up: a 0 after "ready" (dsl_text_2 is also DSKFMT's swap text, `dsl_text_2 + 1`: check that the
      CF-3300's DSKFMT prompt waits the same way first), then after the key `ld hl, dsl_text_nl / jp fmt_pr`, about
      7 B in the region holding dsel_bdos. BASIC's prompt (drv_select, D-DSKIB) is a separate path: measure it too.
