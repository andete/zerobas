- [x] **D-MUSICSRAM — C-BIOS's FM music cartridge gets the FM-PAC's 8 KB of SRAM**

  🎚️ TIER 4 — an extra for games that save to an FM-PAC (Joost asked, 2026-12-24).

  🤖 **AUTONOMOUS** — after D-CBIOSVIDEO, which C-BIOS 0.36 waits for.

  The cartridge (cbios/configs/openMSX/extensions/C-BIOS_MSX-MUSIC.xml) uses openMSX's MSX-MUSIC device, which has no SRAM. Its FMPAC device
  has it. To find out: does that device take a 16 KB ROM, and do games that look for an FM-PAC accept `APRLOPLL` in place of `PAC2OPLL`?
  The MSX2+ and turbo R machines stay without: no real one has it (nine machine files checked).

  ✅ **DONE 2026-12-24**: the cartridge has a ROM of its own (cbios/src/music_cart.asm): PAC2OPLL, and INIOPL turns the ports on, as the FM-PAC's does
  (probes/bios/fmpac_probe.py, `make fmcart-acceptance`). openMSX's device crashes on a 16 KB ROM when a program selects another bank, so the file has the
  16 KB four times. Not tried: a game that saves to it.
