- [x] **D-SELECTKEY — The SELECT key delivers nothing; the references deliver $18**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      Row 7 bit 6: $18 on both machines; C-BIOS's scode_tbl_otherkeys has $00 there, so zerobas's key scan (C-BIOS's)
      produces nothing. A cbios-repack table byte.
      🔬 **CHECKED STATICALLY (2026-12-03): the fix is in zerobas's pin.** C-BIOS 1daded1 ("Keyboard: the SELECT key gives
        $18") is an ancestor of the repack's PINNED_TAG c0c0b31; its src/main.asm has row 7 = `$00,$00,$1B,$09,$03,$08,$18,$0D`
        (bit 6 $18), and cbios-repack/dead-bodies-main.patch removes only the graph / code tables, not scode_tbl_otherkeys.
        ➡️ To close: MEASURE it -- the typing harness cannot press SELECT; a probe that holds row 7 bit 6 through the
        debugger (XINP1's @keyset) with the frame interrupt ON, then reads the key buffer, on the VG-8020 against zerobas.
      ✅ **CLOSED 2026-12-27**: measured, `$18` on the VG-8020, NMS 8250, FS-A1WSX and on ours of all four generations ([`selectkey_probe.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/selectkey_probe.out)).
