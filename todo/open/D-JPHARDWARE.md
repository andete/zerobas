- [ ] **D-JPHARDWARE — hardware of the Japanese MSX2+ and turbo R that our staging machines do not have**
      🎚️ TIER 5 — two details; found by comparing the machine files with openMSX's for the real ones (filed 2026-12-23, after Joost asked).
      🤖 **AUTONOMOUS** — change `tools/install_machines.py`, measure against the FS-A1WSX and FS-A1GT.
      HAVE: the auto-fire slider (added 2026-12-23), kanji font, MSX-MUSIC, clock chip, pause, PCM, MSX-MIDI, E6 timer, R800.
      0. ✅ DONE 2026-12-23: the FM music cartridge for any machine (`-ext zerobas-music`; C-BIOS's extension C-BIOS_MSX-MUSIC). 33 pieces of
         music as the FS-A1GT on an MSX1 and an MSX2. No kanji cartridge: without Kanji BASIC it is of little use.
      1. ✅ DONE 2026-12-23: the Toshiba T9769C engine chip on our turbo R, as on both real ones. It costs one T-state more per access to the
         VDP's ports on the Z80 ([`AE_vdpwait.out`](../../evidence/AE_vdpwait.out)). Not on our MSX2+: Panasonic's and Sanyo's have such a
         chip, Sony's do not, and without it a VRAM access that comes too soon shows up sooner.
      2. The 5.37 MHz mode of the Panasonic and Sanyo MSX2+ (a switched device behind ports $40-$41, with its own SRAM). Not in the MSX2+
         standard and not in Sony's. First find out whether the BIOS has a part in it: which key at start-up, what the ports read.
      NOT HERE: the turbo R's DRAM mode (D-TRDRAM); the makers' built-in software with its switch and SRAM. The disk controller is no
      gap of these machines: our disk ROM drives a WD2793 on every machine, and no other one anywhere.
