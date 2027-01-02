- [x] **D-DISKCLOCK — The disk ROM does not use the MSX2 clock chip**
      🎚️ TIER 3 — filed 2026-12-22, seen while testing the BLT disk calls.
      🤖 **AUTONOMOUS** — Joost 2026-12-22 chose the full chip test, in the one shared disk ROM; the room (about 125 B) is to be found first.
      On our MSX2 and MSX2+ machines the disk ROM asks the date at start-up, and GDATE and GTIME do not follow the clock. The three
      MSX2 references never ask. They give the clock chip's date and time in GDATE and GTIME, and in the files they write
      (docs/bdos/SYSTEM.md, "With a clock chip"). The CF-3300, our MSX1 reference, has no clock chip and asks.
      📏 SCOUTED 2026-12-22 ([`AE_xdiskclock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xdiskclock.out), the clock chip's port accesses during start-up):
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
      📏 MEASURED 2026-12-22 ([`AE_xclkdos_msx2.out`](../../evidence/AE_xclkdos_msx2.out), xclkdos.asm; the three MSX2 references agree
        on every valid case):
        - GDATE and GTIME read the chip on each call. GDATE gives BC = hour, minute, and works the weekday out itself; the year is the
          chip's two digits + 1980. GTIME: BC = HL = hour, minute, D = second, E = 0.
        - SDATE writes year, month and day, STIME hour, minute and second; the chip's weekday is left alone. A refused call writes nothing.
        - A written file's date and time words (FCB +20, +22) are the chip's, the time in steps of 2 seconds.
        - $F338 is $FF when the chip is found, on all five disk ROMs; 0 when not, on the two MSX1 ones. The MSX2 machines never reach
          their disk ROM with the chip taken out ([`AE_xclkflag_ref.out`](../../evidence/AE_xclkflag_ref.out)).
      📐 DESIGN (synergy first; sizes counted by hand, not built):
        - One reader and one writer for three two-digit values in neighbouring registers (C = the highest one; H, L, D): year / month /
          day from register 12, hour / minute / second from 5. About 52 B and 45 B.
        - gdate_core starts with a refresh of DATE_DAYS from the chip through sdate_body's own checks (13 B): GDATE, the start-up
          date and every file stamp then follow the clock. Without a chip it reads 165 and sdate_body refuses it: no test needed.
        - GDATE's BC is a call of GTIME's body, which answers 0 without a chip: right on both kinds of machine.
        - The test, 28 B: one register of block 2, complemented and put back; its answer goes to $F338. dos_handoff_keep then stops
          saving and restoring that cell (-11 B). The date question asks $F338 (5 B).
        - SDATE 17 B, STIME 5 B, GTIME 5 B, the file's time word about 28 B (hl_x32 does its shift).
        - Total about 195 B; 93 B are free in runs of 16 B and more, 105 B in smaller ones. So about 110 B to find: same work done
          twice first, then the small pads.
        - Differs by choice: a date the chip should not hold (month 0, February 30) is refused and the last good one kept; the
          references pass it on.
      ✅ BUILT 2026-12-22, in the one disk ROM, nothing given up. Room: the page-1 switch existed four times and is now one resident copy
        (with other shared code, 96 B freed), the inter-slot frame size four times, now one routine. Without a chip the shared reader
        answers 0, 0, 0: GTIME gives its zeros and the date check refuses month 0, so nothing else asks whether there is a chip.
        `make clock-acceptance`: every call and the file stamp as the three references; without a chip as before. MSX-DOS 1.03 and
        zerobas-dos start at `A>` on a machine with a clock, `DATE` shows the day, as on the NMS 8250.
