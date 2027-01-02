- [x] **D-JPHARDWARE — hardware of the Japanese MSX2+ and turbo R that our staging machines do not have**
      🎚️ TIER 5 — two details; found by comparing the machine files with openMSX's for the real ones (filed 2026-12-23, after Joost asked).
      🤖 **AUTONOMOUS** — change `tools/install_machines.py`, measure against the FS-A1WSX and FS-A1GT.
      HAVE: the auto-fire slider (added 2026-12-23), kanji font, MSX-MUSIC, clock chip, pause, PCM, MSX-MIDI, E6 timer, R800.
      0. ✅ DONE 2026-12-23: the FM music cartridge for any machine (`-ext zerobas-music`; C-BIOS's extension C-BIOS_MSX-MUSIC). 33 pieces of
         music as the FS-A1GT on an MSX1 and an MSX2. No kanji cartridge: without Kanji BASIC it is of little use.
      1. ✅ DONE 2026-12-23: the Toshiba T9769C engine chip on our turbo R, as on both real ones. It costs one T-state more per access to the
         VDP's ports on the Z80 ([`AE_vdpwait.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_vdpwait.out)). Not on our MSX2+: Panasonic's and Sanyo's have such a
         chip, Sony's do not, and without it a VRAM access that comes too soon shows up sooner.
      2. ✅ DONE 2026-12-23, nothing to add: the BIOS has no part in the Panasonic's 5.37 MHz mode. The FS-A1WSX starts at 3.58 MHz, also
         with any one of the 88 keys held from power-on, and a program switches it with OUT ($40),8 and port $41
         ([`AE_turbo537.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_turbo537.out)). Our MSX2+ is a plain one, like Sony's, without that device.
      NOT HERE: the turbo R's DRAM mode (D-TRDRAM); the makers' built-in software with its switch and SRAM. The disk controller is no
      gap of these machines: our disk ROM drives a WD2793 on every machine, and no other one anywhere.
