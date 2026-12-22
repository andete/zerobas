- [ ] **D-CBIOSTURBOR — A turbo R C-BIOS machine to stage the turbo R BIOS calls on**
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
      ✅ PART 1 DONE 2026-12-22 (`make msxtr-acceptance`): the target (cbios/src/main_msxtr_jp.asm, sub_msxtr.asm, turbor.asm), the machine
        zerobas_CBIOS_MSXTR_JP[_DISK], CHGCPU, GETCPU, the start-up ending in R800 DRAM mode, a restart through $0000, port $F4 with
        RDRES / WRRES, NEWPAD / GTPAD 0-11, GTPDL and the cassette stubs. zerobas-dos and MSX-DOS 1 start from a disk on the R800.
      ✅ PART 2 DONE 2026-12-22: PCMPLY and PCMREC, in the same gate.
      ⏭ LEFT: the recording rate (ours is PCMPLY's, the references' differs under openMSX: docs/turbor/main/PCMREC.md); whether the ROM's copy in RAM for DRAM mode is worth a machine with the turbo R's own memory chip
        (nothing a program reads shows it but the 64 KB that refuse writes); the MSX2 / MSX2+ probes on the turbo R row.
