- [ ] **D-BASICPUB — Published BASIC ROM entry points (math pack, interpreter) are not at their addresses**
      (Found 2026-10-15 by D-BASICINT.)
      🎚️ TIER 1 — happy path: machine code that calls the published BASIC ROM
      (PROPOSED -- the same class Joost ruled in for the undocumented three;
      he confirms or re-tiers it in the question below).
      🔁 **STANDING** — Joost 2026-10-16, *"maybe later, as needed for now"*: no bulk
      layout project; an entry is built (D-BASICINT's method) when a measured
      title calls it. ~~🙋 NEEDS-JOOST~~.
      📏 2026-11-01: the titles that call these internals run on two other European MSX1s
      and reset on an MSX2 -- see D-TAPELOAD's (A1) block for the runs; Joost asked for that
      measurement before deciding (A1) and this item's scope.
      📚 MSX2 Technical Handbook (allowed source B): App. 2 publishes ~70
      math-pack entries with their contracts ($268C DECSUB ... $383F INTEXP; DAC
      $F7F6, ARG $F847), ch. 2 eight interpreter internals for CALL-statement
      extensions (CHRGTR $4666, FRMEVL $4C64, FRMQNT $542F, GETBYT $521C, FRESTR
      $67D0, PTRGET $5EA4, NEWSTT $4601, READYR $409B). zerobas implements the
      RST-vector contracts but none of these addresses. The cost is a LAYOUT
      project: ~80 pinned entries across $268C-$67D0, part inside the repacked
      C-BIOS region, some 1 B apart (FOUT $3425 / PUFOUT $3426), and the float
      core's format differs from DAC's BCD (D-ROMSIZE step 4 meets it).
      ✅ **RULED (Joost, 2026-10-16): "maybe later, as needed for now"** -- see the
      STANDING line at the top. ~~🙋 Joost: in scope, and at which tier?~~
      ~~📏 A concrete case, 2026-10-16: Loopy Laundry calls ~25 BASIC-ROM
      internals~~ -- WITHDRAWN the same day: those were the reference's own hook
      returns, not game calls (D-TAPELOAD's correction note). Demonia's $72E9 /
      $72D4 are real calls, but undocumented: D-BASICINT's class, not this item's.
      📏 **2026-12-15: the interpreter half is pinned.** All eight Handbook ch. 2 entries are fixed addresses in
        tools/pin_plan.py's PINS (pin-check fails on a moved one): CHRGTR $4666, FRMEVL $4C64, FRMQNT $542F, GETBYT
        $521C, FRESTR $67D0, PTRGET $5EA4, NEWSTT $4601, READYR $409B. The math pack's ~70 App. 2 entries stay "as
        needed" by the standing ruling above.
      📏 **2026-12-26: a measured title calls the math pack.** A commercial MSX1 cartridge calls IMULT, `$3193` (HL = DE times HL), as
        its music starts. On the VG-8020 and the NMS 8250 it runs; with our BASIC other code is there and the machine resets. Found by
        `probes/programs/cartcorpus_run.py`: of 124 cartridges it is the only one that got worse with BASIC in the machine, 107 look the
        same and 8 run only with BASIC. IMULT is now
        at its address (`make cartentry-acceptance`), and the cartridge looks the same as on the VG-8020 and the NMS 8250.
      📏 **2026-12-27: how many programs call the math pack themselves: two.** Counted on real machines' ROMs: a published entry reached with
        a return address in the program's own memory, BASIC in page 0. 843 cartridges, 43 seconds each, on the VG-8020 and the NMS 8250:
        one calls IMULT (`$3193`, in place since 2026-12-26), none anything else. 130 disks, 64 seconds each, on the CF-3300 and the
        NMS 8250: one, a demo for the MSX2, calls IDIV (`$31E6`) in a loop. IDIV is at its address now, the same as the references in 60
        rows with and without BASIC in page 1 (`probes/cartridge/idiv_probe.py`, `make cartentry-acceptance`). Not counted: tapes, and what a
        program does later than that.
      💰 **What the other 59 would cost.** At their address are IMULT, IDIV, DECADD, FMULT, FRCSNG, VMOVE, VMOVFM and VMOVMF; 67 are published.
        A jump to a routine we have is 3 bytes, about 35 entries. About 24 have no routine of their own here, the short moves
        between DAC, ARG, registers and the stack, by estimate 5 to 10 bytes each. Together about 300 bytes in page 0, where the MSX1 has
        71 free in 23 gaps; and a fixed address every few bytes cuts the routines around it into pieces. So it needs a round of
        shrinking first.
      Joost, 2026-12-27: the other 59 are not in the first release.
      Three more are at their address since 2026-12-29, because a disk game calls them: DECSUB `$268C`, XDCOMP `$2F5C` and FRCINT `$2F8A`.
