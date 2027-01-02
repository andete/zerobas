- [x] **D-CBIOSTURBOR — A turbo R C-BIOS machine to stage the turbo R BIOS calls on**
      🎚️ TIER 2 — after the first D-CBIOSMSX2FIX fixes.
      🤖 **AUTONOMOUS** — Joost 2026-12-22 said yes to the first target at the recommended size (the last paragraph).
      🧭 **JOOST 2026-12-21** (D-MSX2STAGE question 5): turbo R alongside MSX2 -- the staging area plans a turbo R
        C-BIOS machine from the start.
      C-BIOS has no turbo R build (its configs stop at MSX2+). D-TRSPEC measured the turbo R calls on the Panasonic
      FS-A1GT / FS-A1ST, reference against reference. Staging their fixes needs a C-BIOS turbo R target in cbios/
      (main ROM, sub-ROM, the R800 / mode-switch calls) and a zerobas_CBIOS_TURBOR machine in
      tools/install_machines.py; then rows in biosl_run.py against the FS-A1GT, pinned like msx2stage-acceptance.
      📏 SCOUTED 2026-12-22 with a throwaway build and machine (the MSX2+ JP sources with MODEL_MSX = MODEL_MSXTR, which cbios/src has and no
        target uses; the MSX2+ JP staging machine with the S1990, the timer, the pause port and the PCM added):
        - It assembles without a source edit and starts: the date question, then "No cartridge found.".
        - Switched by the S1990's register, the R800 starts from $0000 and gets through the same start-up to the date question.
        - Our disk ROM works on it with a WD2793. A real turbo R has another disk controller (TC8566AF), which our disk ROM does not drive.
        - The main ROM has room: one free run is 10.8 KB.
      To write for a first target: CHGCPU, GETCPU, PCMPLY and PCMREC (each has a measured page in docs/turbor/main); the start-up's end in
        R800 DRAM mode, with the BIOS copied to RAM; and what docs/turbor/remeasured.md found different: port $F4's sense in RDRES and
        WRRES, NEWPAD / GTPAD 0-11 and GTPDL doing nothing, the cassette entries as stubs.
      🧭 **JOOST 2026-12-22: yes.** The first target: MSX2+ C-BIOS on turbo R hardware with the list above, one
        Japanese machine (both turbo Rs are Japanese). Left out: MSX-DOS 2, MSX-MIDI and the TC8566AF.
        MSX-MIDI came after all on 2026-12-23: the port in the machine, $002E, and the BIOS's interrupt part, as the FS-A1GT.
      ✅ PART 1 DONE 2026-12-22 (`make msxtr-acceptance`): the target (cbios/src/main_msxtr_jp.asm, sub_msxtr.asm, turbor.asm), the machine
        zerobas_CBIOS_MSXTR_JP[_DISK], CHGCPU, GETCPU, the start-up ending in R800 DRAM mode, a restart through $0000, port $F4 with
        RDRES / WRRES, NEWPAD / GTPAD 0-11, GTPDL and the cassette stubs. zerobas-dos and MSX-DOS 1 start from a disk on the R800.
      ✅ PART 2 DONE 2026-12-22: PCMPLY and PCMREC, in the same gate.
      ✅ PART 3 DONE 2026-12-22: the MSX2 / MSX2+ probes on the turbo R row: no probe that agrees on the MSX2+ row
        shows a fault here. 91 of the 97 are pinned as row msxtr in msx2stage-acceptance. Not measured here: xsubbltd (disk) and
        xknj2 (kanji font), whose harnesses know the MSX2 rows only. Of the probes that differ on both rows only xmode's extra
        bytes were read one by one (cells no one sets); the others' counts are close, not compared byte for byte.
      ✅ PART 4 DONE 2026-12-22, found with three turbo R games: the machine has the slots of the real ones (main ROM 0-0, MSX-MUSIC
        0-2, RAM 3-0, sub-ROM 3-1, disk ROM 3-2); RDSLT and WRSLT reach page 0 of 0-1, 0-2 and 0-3 (C-BIOS did not start with
        slot 0 expanded); a disk starts on the Z80. Fray's first screens are then the FS-A1GT's, and Seed of Dragon plays.
        Illusion City runs to its menu; its letters are there since D-KANJIFONT (2026-12-23).
      ✅ PART 5 2026-12-22: xwv read byte by byte. The start-up now writes the main ROM's slot, $80, to $FFF7, as the FS-A1GT does; the
        rest of xwv is power-on cells and the tick a case falls on.
      ✅ PART 6 DONE 2026-12-22: the 24 probes with bytes wrong only on the turbo R row, read one by one. None shows a fault of this
        build. Running each at five different starting moments removed most; the rest are power-on contents of cells no one writes, the
        clock chip's own time, the timer tick a case falls on (JIFFY, the joystick port's bit 6), the number of polls in a port log,
        and IX as C-BIOS's own inner call leaves it (it differs from the reference on the MSX2+ row too). Found on the way: every
        reference, MSX1 to turbo R, calls H.ISFL from ISFLIO; zerobas and C-BIOS did not, and now do (probe xisflhk).
      🧭 **JOOST 2026-12-23**: CALSLT into page 0 of 0-1, 0-2 and 0-3 is finished before a C-BIOS release.
      ✅ PART 7 DONE 2026-12-23: measured with a ROM of our own in those places ([`xcals0.py`](../../probes/bios/xcals0.py)). The FS-A1GT and
        FS-A1ST do not go there: they run the main ROM's routine at that address. The FS-A1WSX crashes. Our turbo R build does as
        the turbo Rs now, all 15 cases, and msxtr-acceptance runs them. CALLF passes the caller's F in IY's low byte, on every build.
      🧭 **JOOST 2026-12-23**: "shouldn't our turbo-r config have a midi port?" MSX-MIDI is no longer left out.
      ✅ PART 8 DONE 2026-12-23: the machine has the FS-A1GT's MSX-MIDI, $002E says so, and the interrupt handler calls H.MDIN and H.MDTM as
        measured on the FS-A1GT ([`xmidi.py`](../../probes/bios/xmidi.py), in msxtr-acceptance). Illusion City offers its MIDI choice.
      ⏭ LEFT:
        The BIOS's copy in RAM for DRAM mode: D-TRDRAM. The recording rate has its own item, D-PCMRECRATE.
      ✅ **CLOSED 2026-12-26**: all eight parts are done; what was left has its own items (D-TRDRAM, D-PCMRECRATE).
