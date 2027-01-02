- [x] **D-DISKROMENTRIES — The small BASIC lacks addresses a real disk ROM calls**
      🎚️ TIER 2 — with a real disk interface `BLOAD`, `COPY` and `FILES` do not work on the small BASIC.
      🤖 **AUTONOMOUS** — the addresses and what each takes and gives are measured; needs the entries in `loader/pieces.asm`, in very little room.
      Found 2026-12-23 by running the small BASIC's disk programs with other makers' disk ROMs in the place of ours (NMS 1200, CF-3300,
      NMS 8250, FS-A1F, HB-F500). The disk ROMs of all five machines measured call the same addresses with CALBAS
      ([`xdiskentries_calls.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/xdiskentries_calls.out), registers in
      [`xdiskentries_regs.out`](../../evidence/xdiskentries_regs.out), by [`xdiskentries.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xdiskentries.py)).
      ✅ **LOAD and RUN**: the word under H.BINL's return address is an AF, and a disk ROM answers 61 when Z is set in it (MERGE). It
        then goes on at `$739A` to run the program. The full BASIC had both right by luck: a leftover word with Z clear, and zero
        bytes from `$739A` to `RUN` at `$73AC`. Both are there on purpose now, in both BASICs.
      ✅ **The full BASIC is complete (2026-12-23).** `make realdisk-acceptance`: 24 programs (loading, BLOAD in every form, BSAVE,
        SAVE, FILES, COPY, KILL, NAME, sequential and random files, MKI$ to CVD) with the disk ROMs of the five machines, all with
        the screen of the VG-8020 with an NMS 1200. The build before it: 6 of 23. Most addresses were there since D-IFACEVALID; what
        was missing or wrong:
        - `$6AFA` opens the file in FILNAM as file 0; `$6F0B` an address from the text; `$6EF4` the end of every BLOAD: file 0
          closed, with `,R` (RUNBNF) the code at SAVENT called, then the rest of the line
        - `$4AFF` also clears PTRFIL (D-IFACEVALID had it as `xor a / ret`)
        - `$4756` a number 0..32767; `$4C5F` `=` and an expression; `$521B` the next character, then GETBYT; `$5597` GETYPR
        - `$521C` and `$521F` give Z at the end of the statement
        - `$517A` is not a check of the string room: it converts DAC to the type in A. MKD$ of a single gave wrong digits
        - `$54F7` turns line addresses into numbers before a tokenised SAVE. Ours ran unrelated code there by luck; now a `ret`
        - a disk ROM leaves COPY, KILL, NAME, FILES, FIELD, LSET, RSET, DSKO$ and BSAVE through the word under the hook's return
          address, which MS-BASIC has as NEWSTT. Ours had none for them, so the rest of the line was lost
        - `$739A` closes file 0 before it runs the program; it stayed marked open, and a disk ROM then refused a later COPY
        - `$6A0E` takes a drive without a name (`FILES "A:"`): FILNAM blank. E = 1 only with an extension; Z = no drive given
      ✅ **The small BASIC too (2026-12-23)**: `$4AFF`, `$6A0E`, `$6AFA`, `$6EF4`, `$6F0B`, `$7323`, `$7328`. The 13 disk programs give the
        reference's screens with all five disk ROMs. 16,361 bytes, 23 free.
