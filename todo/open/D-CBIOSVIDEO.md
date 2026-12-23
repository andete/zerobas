- [ ] **D-CBIOSVIDEO — Split C-BIOS's video.asm into a main-ROM, a sub-ROM and a small shared file**
      🎚️ TIER 2 — structure only, but Joost may hold C-BIOS 0.36 for it (C-BIOS, 2026-12-23; not decided).
      🤖 **AUTONOMOUS** — the layout proposal, now. The patches wait for C-BIOS's note that the 0.36 patches are in.
      Asked by C-BIOS for Joost, 2026-12-23; we propose the layout and make the patches, on C-BIOS's branch as it is then.
      video.asm is in both ROMs, 3,468 lines with 120 `IF`s. The two ROMs do not do the same: in SCREEN 0-4 with ACPAGE not 0 the sub-ROM's
      NRDVRM follows the page, the main ROM's does something else.
      Order: a proposal; then one step that only moves code, every built ROM the same byte for byte; then one change per patch.
      The MSX1 main ROMs have no sub-ROM: their calls stay in the main ROM's file. Small code comes first.
      C-BIOS moves parts already, where the two ROMs differ: the sub-ROM's graphics cursor calls are in sub.asm, 25's mode setup follows.
      🧭 **JOOST 2026-12-23**: "the most important of all, follow the references! We can trace the slot changes and see what actually happens."
      ✅ **MEASURED**: evidence/subrom_use_probe.py and evidence/subrom_use_probe.out. Four MSX2 and MSX2+ machines agree on which main-ROM calls go to the sub-ROM.
        Ours differ in CLS, DSPFNK, the six moves, MAPXY in SCREEN 3; GRPPRT, READC, NSETCX, SCANR and SCANL in SCREEN 0, 1 and 3; and SETC, which
        stays in the main ROM in SCREEN 5-8. These are the later patches, one change each.
      ✅ **STEP 1 TRIED** on C-BIOS's branch: a file per ROM (MSX1 main, MSX2 main, sub) gives all 20 ROMs byte for byte the same.
      The layout proposal is with C-BIOS.
