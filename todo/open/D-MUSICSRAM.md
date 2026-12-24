- [ ] **D-MUSICSRAM — C-BIOS's FM music cartridge gets the FM-PAC's 8 KB of SRAM**

  🎚️ TIER 4 — an extra for games that save to an FM-PAC (Joost asked, 2026-12-24).

  🤖 **AUTONOMOUS** — after D-CBIOSVIDEO, which C-BIOS 0.36 waits for.

  The cartridge (cbios/configs/openMSX/extensions/C-BIOS_MSX-MUSIC.xml) uses openMSX's MSX-MUSIC device, which has no SRAM. Its FMPAC device
  has it. To find out: does that device take a 16 KB ROM, and do games that look for an FM-PAC accept `APRLOPLL` in place of `PAC2OPLL`?
  The MSX2+ and turbo R machines stay without: no real one has it (nine machine files checked).
