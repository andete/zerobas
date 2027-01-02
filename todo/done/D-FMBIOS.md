- [x] **D-FMBIOS — C-BIOS's FM BIOS: the seven calls of MSX-MUSIC on MSX2+ and turbo R play music data as the real machines do**
      🎚️ TIER 2 — a published interface that every MSX2+ and turbo R with MSX-MUSIC has (filed 2026-12-23).
      🤖 **AUTONOMOUS** — Joost 2026-12-23: "I think adding the fm bios calls is worth it to make the msx2+ and turbo-r c-bios more faithful".
      WRTOPL $4110, INIOPL $4113, MSTART $4116, MSTOP $4119, RDDATA $411C, OPLDRV $411F, TSTBGM $4122 in `cbios/src/music.asm` only print a
      debug line. A program that calls them is silent.
      SOURCE: MSX Datapack vol. 2, 3.1 (hardware) and 3.3 (FM BIOS): the calls, the 160-byte work area, the music data, the voice format.
      REFERENCES: the FM-PAC, FS-A1WSX and FS-A1GT, by the writes to the YM2413's ports, registers and the caller's own RAM. No ROM bytes read.
      VOICES: the 64 in ROM are somebody's sound design. Our own, made to sound close; the chip's 15 fixed ones are the chip's.
      FIRST: a probe that plays the same data on a reference and on ours and compares the chip writes frame by frame.
      NOT IN IT: FM BASIC (CALL MUSIC), which needs a BASIC; the FM-PAC's own name, switch and SRAM.
      ✅ DONE 2026-12-23. `cbios/src/music.asm` has the seven calls and a player; the turbo R has its own build of it (`music_msxtr.asm`),
      because the R800 needs other waits between two writes to the chip. `probes/bios/xfm.py` plays 33 pieces of data through the calls and
      logs every write to the chip with its frame: the turbo R and MSX2+ machines write what the FS-A1GT writes, in the same frames and
      order (401 lines, `evidence/AE_xfm.out`). The FS-A1WSX and the FM-PAC write the same but for the voice INIOPL sets first.
      `make msxtr-acceptance` runs the comparison, against the recording.
      MEASURED, where the Datapack is silent: a part's first note comes at the first OPLDRV; codes $87 to $FE do nothing; Q 0 and 8 sound the
      whole note; a repeat begins in the frame the last part ends in and clears the sustain; MSTOP keeps the sustain, and TSTBGM goes on
      saying that a tune plays.
      VOICES: 64 of our own, by the names in the Datapack; recorded one by one, all but "silence" sound, none clips. A program that takes a
      voice from ROM ($82, RDDATA) sounds a little different from the real machine; the chip's 15 fixed voices are the chip's.
      LEFT: the registers that the book does not promise (all after INIOPL, MSTART and MSTOP) differ.
