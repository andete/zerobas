- [ ] **D-DISKROMENTRIES — The BASIC addresses a real disk ROM calls are not all there**
      🎚️ TIER 2 — with a real disk interface `BLOAD`, `COPY` and `FILES` do not work, on either BASIC.
      🤖 **AUTONOMOUS** — the addresses and what each takes and gives are measured; needs the entries, then a test.
      Found 2026-12-23 by running the small BASIC's disk programs with other makers' disk ROMs in the place of ours (NMS 1200, CF-3300,
      NMS 8250, FS-A1F, HB-F500). The disk ROMs of all five machines measured call the same addresses with CALBAS
      ([`xdiskentries_calls.out`](../../evidence/xdiskentries_calls.out), registers in
      [`xdiskentries_regs.out`](../../evidence/xdiskentries_regs.out), by [`xdiskentries.py`](../../evidence/xdiskentries.py)).
      ✅ **LOAD and RUN**: the word under H.BINL's return address is an AF, and a disk ROM answers 61 when Z is set in it (MERGE). It
        then goes on at `$739A` to run the program. The full BASIC had both right by luck: a leftover word with Z clear, and zero
        bytes from `$739A` to `RUN` at `$73AC`. Both are there on purpose now, in both BASICs.
      ➡️ **TO DO**, for BLOAD, COPY and FILES, in the full BASIC first:
        - `$6A0E` the file name at HL into FILNAM, HL past it; `$6AFA` that file opened as file 0, PTRFIL set, HL kept
        - `$4AFF` PTRFIL := 0, A = 0, the rest kept; `$6F0B` an address from the text at HL into DE
        - `$7323` a new line unless TTYPOS = 0; `$7328` a new line; A = 0 from both
      Then for the other statements, full BASIC only: `$46FF`, `$4756`, `$4C5F`, `$517A`, `$521B`, `$521F`, `$54F7`, `$5597`, `$6627`, `$6A6D`,
      `$6B24` (OPEN, FIELD, GET / PUT, BSAVE): first look which of these are there already.
      The test: the disk programs of `make loader-acceptance` with a real disk ROM, against the reference's screens in the .out file.
      It needs reference ROMs, so it runs here and not in CI.
