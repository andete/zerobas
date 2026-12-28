- [x] **D-L5GAP — a disk program waits seven disk revolutions longer than before disk.rom could be a later interface**
      🎚️ TIER 5 — speed: `L5_house` (random files, `COPY`, `LFILES`, `SAVE`) takes 37.7 seconds here instead of 36.3; the CF-3300 takes 48.9.
      🤖 **AUTONOMOUS** — after the release. Joost, 2026-12-27: "if we have small speed regressions I'm okay with it for now".
      Measured (`probes/programs/run_programs.py L5_house --gaps`, and GitHub's runs of 4965ac5a6 and 8b6f69087): the longest time without the frame interrupt went
      from 0.218 to 0.259 seconds (the CF-3300: 0.223), the number of such gaps from 12 to 17. `L5_files`, `L5_journal`, `L5_stock` and `L5_chain` stay under the CF-3300's longest.
      So somewhere a sector comes just too late and waits for the next turn of the disk. Not looked at: which statement, and which of the changes in
      disk/driver.asm and disk/kernel-dirsearch.asm (`gate` runs at every transfer now, and at every one below $8000 a second time).
      🏁 DONE WHEN: its longest gap is not above the CF-3300's again, and its entry in KNOWN_GAPS (probes/programs/run_programs.py) is gone.
      ✅ **CLOSED 2026-12-28**: its longest gap is 0.220 seconds (the CF-3300: 0.223) and there are 14 of them, since a running transfer is kept on the stack;
      it takes 40.2 seconds in GitHub's run, against 48.9. Its entry in KNOWN_GAPS is gone.
