- [x] **D-FILEFLAG — With a maker's disk ROM, `RUN"X"` after MAXFILES or CLOSE can load a text program as tokens**
      🎚️ TIER 1 — happy path: a program in ASCII loaded from a program that set MAXFILES. "Syntax error in 20556", or a hang.
      🤖 **AUTONOMOUS** — Bit 7 of byte 7 in a file's block says "a program in tokens". The disk ROM sets it at the open and never clears it. On the originals
      CLOSE, CLEAR and MAXFILES clear it in every block, file 0's too, also when the file is not open. Ours leaves it, and MAXFILES leaves in a new block what
      the memory held. Our own disk ROMs clear it at the open, which hid it. Found under Nextor; 2.20 and the HBD-F1 show it too.
      ✅ **CLOSED 2027-01-01**: CLOSE, CLEAR and MAXFILES clear the bit in every block, as on four originals, also behind a maker's disk ROM
      ([fifteen rows](../../evidence/fileflag_probe.out)).
