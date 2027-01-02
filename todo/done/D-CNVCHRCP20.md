- [x] **D-CNVCHRCP20 — CNVCHR'S UNDOCUMENTED F: `cp $20` MATCHES THE VG-8020 EXACTLY**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      With `cp $20` the undocumented F bits match the VG-8020 ($A3 for a converted code); zerobas's cnvchr-flags.patch
      (`cp $FF`) does not. docs/bios/CNVCHR.md's F rule decides; re-check its cases.
      ✅ **CHECKED LIVE -- CLOSED (2026-12-03), already as the VG-8020.** The pinned C-BIOS (c0c0b31) has the `cp $20` form
        ("F = $A3 (NZ and C)" for a converted code); zerobas's old cnvchr-flags.patch is gone from cbios-repack/.
        tools/spec_live.py on docs/bios/CNVCHR.md, zerobas measured live: 7 rules, 0 failing -- R-V-F (the whole F:
        $42 after the header, $A3 after a conversion, $41 OR (A AND $28) otherwise) holds in all 1536 cases
        ([`AE_cnvchr_live.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cnvchr_live.out); predicted: hit).
