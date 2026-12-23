- [ ] **D-CBIOSVIDEO — Split C-BIOS's video.asm into a main-ROM, a sub-ROM and a small shared file**
      🎚️ TIER 5 — structure only: no program sees it.
      ⛔ **BLOCKED** — starts when C-BIOS has taken over the 0.36 patches; C-BIOS sends a note.
      Asked by C-BIOS for Joost, 2026-12-23; we propose the layout and make the patches, on C-BIOS's branch as it is then.
      video.asm is in both ROMs, 3,468 lines with 120 `IF`s. The two ROMs do not do the same: in SCREEN 0-4 with ACPAGE not 0 the sub-ROM's
      NRDVRM follows the page, the main ROM's does something else.
      Order: a proposal; then one step that only moves code, every built ROM the same byte for byte; then one change per patch.
      The MSX1 main ROMs have no sub-ROM: their calls stay in the main ROM's file. Small code comes first.
