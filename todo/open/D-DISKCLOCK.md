- [ ] **D-DISKCLOCK — The disk ROM does not use the MSX2 clock chip**
      🎚️ TIER 3 — filed 2026-12-22, seen while testing the BLT disk calls.
      🤖 **AUTONOMOUS** — Joost 2026-12-22 chose the full chip test, in the one shared disk ROM; the room (about 125 B) is to be found first.
      On our MSX2 and MSX2+ machines the disk ROM asks the date at start-up, and GDATE and GTIME do not follow the clock. The three
      MSX2 references never ask. They give the clock chip's date and time in GDATE and GTIME, and in the files they write
      (docs/bdos/SYSTEM.md, "With a clock chip"). The CF-3300, our MSX1 reference, has no clock chip and asks.
      📏 SCOUTED 2026-12-22 ([`AE_xdiskclock.out`](../../evidence/AE_xdiskclock.out), the clock chip's port accesses during start-up):
        - The five disk ROMs measured test for the chip, the MSX1 ones too. In block 2 they write a changed value to register 0 and read
          it back, and put the old value back each time. If the first try fails, they stop there and ask the date.
        - With a clock chip added, the CF-3300 and the VG-8020 with an HBD-F1 pass the test and read registers 0-12 of the time block. The
          VG-8020's screen then goes to BASIC without the question. So the chip decides, not the MSX generation.
        - Size, from an assembled sketch: 217 B without the calls to it: test 52, date at start-up 65 (with the shared reading code), GTIME
          15, SDATE and STIME 60, the time in file stamps 25. The disk ROM has 93 B free, in 5 runs, so about 150 B have to be found.
        - The start-up part alone (no question, files get the right date but time 0) is 117 B of these.
        - RAM: $F338 already holds what COMMAND.COM looks at before it asks the date, so no new cell should be needed. To be measured.
        - Cheaper: every MSX2 and later has the chip, so the BIOS's version number ($002D) can replace the 52 B test; about 170 B then
          (estimated, not built). An MSX1 with a clock cartridge is then still asked the date, unlike on the reference disk ROMs.
      📝 Told Joost 2026-12-22: the MSX1 machine, the main target, gains nothing from this and pays the room. Proposed: after turbo R, when
        the room is found or MSX2 disk support is wanted. The full chip test is the more faithful form.
        - Third form: clock support only in the disk ROM built for the MSX2 and later machines, so the MSX1 one keeps its room; that build
          is still about 125 B short (217 B against 93 free), and there are two disk ROMs to test.
      🧭 **JOOST 2026-12-22:** "option A is the only good one indeed": test for the chip as the reference disk ROMs do, one disk ROM for
        every machine. If the room cannot be found without losing something, ask first.
