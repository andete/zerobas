- [x] **D-CLSALLR — With a maker's disk ROM, `RUN"X",R` of a program in tokens closes the files that should stay open**
      🎚️ TIER 2 — a program that runs its next part with `,R` and goes on with an open file gets "File not OPEN".
      🤖 **AUTONOMOUS** — The disk ROM calls BASIC's `$6C1C`, "close all files". On four originals that entry returns at once when bit 7 of `NLONLY` (`$F87C`)
      is set, which `,R` does. Ours closes them. Our own disk ROMs don't call it there. Found with random programs under Nextor.
      ✅ **CLOSED 2027-01-01**: `$6C1C` returns at once when the bit is set. The open files stay open with the disk ROMs of five makers
      ([clsall.bas](../../probes/basic/answers/clsall.bas), and `runr` in `make realdisk-acceptance`).
