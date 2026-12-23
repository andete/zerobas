- [ ] **D-JPHARDWARE — hardware of the Japanese MSX2+ and turbo R that our staging machines do not have**
      🎚️ TIER 5 — two details; found by comparing the machine files with openMSX's for the real ones (filed 2026-12-23, after Joost asked).
      🤖 **AUTONOMOUS** — change `tools/install_machines.py`, measure against the FS-A1WSX and FS-A1GT.
      HAVE: the auto-fire slider (added 2026-12-23), kanji font, MSX-MUSIC, clock chip, pause, PCM, MSX-MIDI, E6 timer, R800.
      0. An FM music cartridge for any machine, as `zerobas-disk` is: `zerobas-music`, our FM BIOS with a cartridge's name in place of
         APRLOPLL. No kanji cartridge: without Kanji BASIC it is of little use, and the Japanese machines have the font built in.
      1. The Toshiba T9769C engine chip, in the FS-A1WSX and both turbo Rs. It is said to make the CPU wait longer at the VDP's ports. Measure
         the time of a run of OUT ($98) on the references and ours, add the chip, and run msx2stage- and msxtr-acceptance again.
      2. The 5.37 MHz mode of the Panasonic and Sanyo MSX2+ (a switched device behind ports $40-$41, with its own SRAM). Not in the MSX2+
         standard and not in Sony's. First find out whether the BIOS has a part in it: which key at start-up, what the ports read.
      NOT HERE: the turbo R's DRAM mode (D-TRDRAM); the makers' built-in software with its switch and SRAM. The disk controller is no
      gap of these machines: our disk ROM drives a WD2793 on every machine, and no other one anywhere.
