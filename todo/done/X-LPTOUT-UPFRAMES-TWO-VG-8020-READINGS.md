- [x] **lptout_upframes: two VG-8020 readings of the same bytes disagree**
      🎚️ APPARATUS — a measurement to settle before building on either reading.
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      gate's form `Break in 20`, the scratch form `[C-1 0]`) -- the
      auto-repeat racing the return? Read it with the key logged before
      building on either.
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ **SETTLED 2026-12-15** ([evidence/upframes_rerun.out](../../evidence/upframes_rerun.out), re-created from
        evidence/brklatch_wip.patch@a5bdd1314). Not a race: each VG-8020 reading repeats exactly, and the two forms are two hold
        lengths (a short hold prints the frame count, a hold of 1.5 s or more `Break in 20`). Counted on the keyboard
        port, VG-8020 and zerobas agree at every hold (`[C 26 1]` at 1.0 s; `Break in 20` at 2.0 and 2.9 s), and
        STOP alone leaves neither LPTOUT. Counted on NEWKEY+7 as the parked row did, zerobas reads `[C 1]`: right
        after LPTOUT's return its NEWKEY row 7 still shows STOP up, because the MSX1 C-BIOS interrupt refreshes NEWKEY
        every third frame. That cadence is C-BIOS's, so nothing here changes.
