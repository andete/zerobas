- [ ] **D-TRBASICCPU — The turbo R's BASIC runs on the slow Z80, where the real one uses the R800**
      🎚️ TIER 1 — BASIC is about five times as slow as it should be there (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`trbasiccpu.py`](../../evidence/trbasiccpu.py), [`trbasiccpu.out`](../../evidence/trbasiccpu.out): the FS-A1GT and the
      FS-A1ST switch to the R800's DRAM mode after H.RUNC and before BASIC's title when there is no disk in the drive. With a disk without
      MSX-DOS 2 they stay on the Z80, for the prompt as for the program on the disk. Ours stays on the Z80 always: C-BIOS switches in the part
      of its start-up that a build with BASIC leaves out.
      Without a disk ROM the main ROM should do it (`boot_main`), as C-BIOS does. With one, the disk ROM knows whether there was a disk.
      Afterwards: a disk put in later, on the R800; `PLAY`, `CALL PAUSE`, and the recorded answers of the turbo R's suites.
