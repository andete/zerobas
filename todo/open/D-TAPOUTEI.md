- [ ] **D-TAPOUTEI — TAPOUT leaves interrupts off; the references keep the entry state**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      The VG-8020's and NMS 8250's TAPOUT: DI in -> DI out, EI in -> EI out. zerobas's leaves interrupts off. A spec page
      rule for TAPOUT may already pin the DI-in half only: check docs/concepts/cassette.md first.
      🔬 **CHECKED (2026-12-03): STILL OPEN in zerobas's pin.** The pinned C-BIOS (c0c0b31, src/tape.asm tapout) does `di` on
        entry and returns with no `ei` on either exit (the byte's and tapout_brk's), so EI in -> DI out stays. docs/bios/
        TAPOUT.md's one rule (R-TU-OK) reads only the carry, so its live check passing (scratchpad/AE_c032_live.out) says
        nothing about the interrupt state. ➡️ Measure EI in / DI in on the VG-8020 against zerobas (a TAPOUT case with the
        interrupt state recorded), then the fix -- in C-BIOS (a cbios-repack patch or upstream: Joost's call).
      📏 **MEASURED (2026-12-03):** scratchpad/xtapei.asm (XTAP1 cut to its STMOTR / TAPOON setup, then one TAPOUT entered
        with DI and one with EI, each followed by the full record, +8 the interrupt state), `--row nodisk`: DI in -> 0 on
        both; **EI in -> 1 on the VG-8020, 0 on zerobas** ([`AE_tapoutei.out`](../../scratchpad/AE_tapoutei.out), records 14 / 15; predicted: hit). TAPOUT's carry
        and A agree. ➡️ The fix is C-BIOS's (src/tape.asm tapout: `di` on entry, no `ei` back): handed to the C-BIOS side
        (its inbox, 2026-12-03); zerobas takes it with the next pin.
