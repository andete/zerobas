- [ ] **D-MSX2LEFTOVERS — MSX2 BIOS calls that leave other register values than the references since C-BIOS 0.36**
      🎚️ TIER 5 — no program is known to depend on them; a program that reads a register the call may change would.
      🤖 **AUTONOMOUS** — a difference to close when a routine is worked on anyway; C-BIOS 0.36 chose the shorter code.
      WHAT: following C-BIOS 0.36 on 2026-12-24 made about 2,300 bytes of code go, and with it the values some calls left in registers they
      may change (A, F, BC, HL) and in the scratch cell CDUMMY. tests/msx2stage-pin.txt went from SAME to DIFFERS for the probes concerned;
      the differences that a program can meet with valid input were repaired. A DIFFERS row does not turn red when its count
      moves, so a new fault in one of those calls shows only as a changed count: compare the counts after a change to them.
      LEFT, outside the documented input: DELLNO and INSLNO with row 0 (the references work as if a row 255 came before; ours changes
      nothing); EOL from column 255 (the references clear 42 cells, C-BIOS one, on purpose); SETPAG with DPPAGE $80 and up (the top bits
      of R#11's copy; the VDP ignores them).
