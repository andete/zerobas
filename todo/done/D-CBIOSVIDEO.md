- [x] **D-CBIOSVIDEO — Split C-BIOS's video.asm into a main-ROM, a sub-ROM and a small shared file**
      🎚️ TIER 2 — structure only, but C-BIOS 0.36 waits for it (C-BIOS, 2026-12-24).
      🤖 **AUTONOMOUS** — zerobas's copy first (Joost 2026-12-23: "zerobas is staging for c-bios and c-bios follows, so we fix it here first").
      Asked by C-BIOS for Joost, 2026-12-23; we propose the layout and make the patches, on C-BIOS's branch as it is then.
      video.asm is in both ROMs, 3,468 lines with 120 `IF`s. The two ROMs do not do the same: in SCREEN 0-4 with ACPAGE not 0 the sub-ROM's
      NRDVRM follows the page, the main ROM's does something else.
      Order: a proposal; then one step that only moves code, every built ROM the same byte for byte; then one change per patch.
      The MSX1 main ROMs have no sub-ROM: their calls stay in the main ROM's file. Small code comes first.
      C-BIOS moves parts already, where the two ROMs differ: the sub-ROM's graphics cursor calls are in sub.asm, 25's mode setup follows.
      🧭 **JOOST 2026-12-23**: "the most important of all, follow the references! We can trace the slot changes and see what actually happens."
      ✅ **MEASURED**: evidence/subrom_use_probe.py and evidence/subrom_use_probe.out. Four MSX2 and MSX2+ machines agree on which main-ROM calls go to the sub-ROM.
      ✅ **DONE HERE**: step 1, a file per ROM (video_msx1.asm, video_msx2.asm, video_sub.asm): every ROM the same byte for byte.
      ✅ **DONE HERE**: step 3, the calls that go to the sub-ROM are those of the four machines, in every SCREEN 0-8, and SETC in SCREEN 10.
        evidence/subrom_same_probe.out compares what the 15 moved calls do: the screen, the cells and HL as on the machines; scratch registers differ.
      ✅ **DONE HERE**: step 2, video_shared.asm (36 pieces the MSX2 main ROM and the sub-ROM have alike, 7 of them on MSX1 too) and
        video_main.asm (5 the two main ROMs have alike). Every routine has the same bytes as before but for addresses; one JR in GRPPRT became a JP.
      ✅ **DONE HERE**: the MSX2+ has its own sub-ROM, cbios_sub_msx2+.rom (Joost 2026-12-23: "having a few more tiny files doesn't matter to be more
        faithful"). It no longer asks the main ROM which machine it is, as the machines don't either. The MSX2+ machine files name it.
      ✅ **DONE HERE**: the MSX2's is cbios_sub_msx2.rom, C-BIOS's name (Joost 2026-12-23: "follow c-bios in this"), from sub_msx2.asm.
      ✅ **DELIVERED 2026-12-24**: ten patches for C-BIOS: the two steps, one patch per call that moves, and a Makefile that compares contents, not dates.
        On C-BIOS's own tree every call runs in the machines' ROM and leaves their screen, 825 cases a machine.
