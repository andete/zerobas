- [x] **D-SWAPCRLF — The CF-3300's drive-swap prompt waits for the key before CR LF; zerobas prints it first**
      🎚️ TIER 6 — the cursor's place while the prompt waits; the screen after the key is the same.
      🤖 **AUTONOMOUS** — black box against the CF-3300 (a screen taken DURING the wait).
      BDOSXD SFIRST B:, FOPEN A:, SNEXT, keys at 25 and 40 s only, screen at 60 s: both stop at the third "Insert
      diskette for drive B: / and strike a key when ready"; the CF-3300's cursor (the `.` the screen dump shows) is
      right after "ready", zerobas's at the start of the next line ([`AE_xd_snext_scr.out`](../../evidence/AE_xd_snext_scr.out) the CF-3300,
      [`AE_xd_snext_fix_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xd_snext_fix_scr.out) zerobas). dsel_bdos (disk/kernel.asm) prints dsl_text_2, which runs on into
      dsl_text_nl (disk/driver.asm), then `jp innoe_body`. The kernel.asm comment above dsel_bdos says
      "CR LF, and waits" -- from XB2_stock.out, a screen taken after the key, which cannot tell the two orders apart.
      📏 **BASIC's prompt MEASURED (2026-12-02), the same rule plus one more difference:** `PRINT DSKF(2)` at Disk
        BASIC's prompt, the CF-3300 against the C-BIOS target (screens during the wait and after a key, the key from
        a run of spaces typed after the command so one lands after the prompt's flush):
        the CF-3300 prints CR LF FIRST even at column 1 (a blank row between the command and "Insert diskette"),
        then the text, WAITS with the cursor after "ready", then ONE CR LF (" 367" on the next row); zerobas's
        dsl_prompt prints the first CR LF only mid-line (`ld a,(CSRX) / dec a / call nz`), then the text with its CR
        LF, waits, and a second CR LF -- a blank row after the prompt instead of before it; and while it waits no
        cursor is drawn ([`AE_swcr_basic_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_basic_scr.out), [`AE_swcr_basic_key_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_basic_key_scr.out)).
        🔴 APPARATUS: under the `National_CF-3300_ZEROBASDISK` host (the CF-3300's own BASIC with our disk ROM),
        A>BASIC ends in "Type mismatch in 0" ([`AE_swcr_basiconly_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_basiconly_scr.out)): basent_tramp starts BASIC through the main
        ROM's $4002 cartridge header, which zerobas's main ROM has and a stock BASIC ROM does not -- the same fact
        D-DISKRUN placed on 2026-10-21. Measure BASIC-side prompts on `C-BIOS_MSX1_EU_REPACK_DISK`
        (ZEROBAS_OURS_MACHINE) as here.
      ➡️ When picked up (both arms, ~+9 B, in the $607B..$75A5 region): dsl_text_2 ends at "ready" (a 0 there; DSKFMT
      prints `dsl_text_2 + 1` and then needs its own CR LF -- measure the CF-3300's DSKFMT prompt first); dsel_bdos
      after its key `ld hl, dsl_text_nl / jp fmt_pr` (+6); dsl_prompt's CR LF unconditional (the CSRX test goes,
      -4). The BASIC wait's missing cursor is DK_CHGET through calbak: measure where zerobas's CHGET draws it.
      🔨 **THE CR LF ORDER FIXED (2026-12-03), both arms:** dsl_text_2 stops at "ready"; under MSX-DOS dsel_bdos waits,
        then CR LF (dsb_key, in front of $5C11); under BASIC dsl_prompt's first CR LF is unconditional (the CSRX test
        went, -4 B) and its CR LF after the key was already there; DSKFMT, which prints `dsl_text_2 + 1` too, gets its
        CR LF after its key (fmt_key_nl, in front of $7F7C) -- its wait's cursor moves after "ready" as well (not
        measured on the CF-3300; dskfmt- / fmtdos-acceptance green). After: MSX-DOS's third prompt waits with the
        cursor after "ready" ([`AE_swcr_dos_fix_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_dos_fix_scr.out); predicted: hit); BASIC's `PRINT DSKF(2)` lays out row for row as the
        CF-3300's -- a blank row before "Insert diskette", " 367" on the row after "ready"
        ([`AE_swcr_basic_key_fix_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_basic_key_fix_scr.out); predicted " 367 two rows below": MISSED in the wording -- one row, the CF-3300's).
      ➡️ LEFT: BASIC's wait draws no cursor (DK_CHGET through calbak). 📏 Ruled out (2026-12-03): CHGET's own wait
        -- `DEFUSR=159:POKE -855,1:CLS:A=USR(0)` (CSRSW 1) shows NO cursor on the CF-3300 nor on the C-BIOS target
        ([`AE_chget_csr1_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_chget_csr1_scr.out); predicted "the CF-3300 shows one": MISSED; the same with
        the POKE after the CLS, [`AE_chget_csr1b_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_chget_csr1b_scr.out)). So the CF-3300's prompt does something of
        its own around its wait: read CSRSW and the cursor cell during the prompt's wait on the CF-3300 (work area
        and VRAM only) before any fix.
        📏 (2026-12-16, D-DOSCURSOR) Under MSX-DOS the CF-3300's CHGET draws the cursor with CSRSW = 0 (the date
        prompt's wait, [`DOSCURSOR_cf3300.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DOSCURSOR_cf3300.out)) -- so CSRSW 0 is not what hides BASIC's; read the cells during
        the DSKIB wait next (the screen probe's CUR line).
      ✅ **CLOSED 2026-12-18: BASIC's wait draws the cursor too.** `PRINT DSKF(2)`'s prompt 20 s into its wait, both
        machines: the cursor drawn right after "ready", CSRSW 0, CSRX 28 ([`AE_swcr_basic_wait_cur.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swcr_basic_wait_cur.out);
        the screen probe prints the CUR line now). The CR LF order was fixed on 12-03; the missing cursor went with
        D-DOSCURSOR (12-16), whose CHGET path draws it -- not re-traced here, the screen is the measure.

