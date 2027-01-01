- [x] **D-FILIDXMAX — With a maker's disk ROM, `FIELD` with a file number above MAXFILES gives a random error instead of 52**
      🎚️ TIER 2 — a program's own mistake: "Bad file number" on the originals, 5 or 59 on ours, and it reads a file block that isn't there.
      🤖 **AUTONOMOUS** — The disk ROM asks BASIC's `$6A6D` for the block. On four originals that entry gives error 52 itself when A is above `MAXFIL`.
      Ours looks the block up whatever A is. Our own disk ROMs check the number before the call. Found with random programs under Nextor.
      ✅ **CLOSED 2027-01-01**: `$6A6D` refuses such a number itself, as on the originals. `fieldnum` in `make realdisk-acceptance` runs it with five makers' disk ROMs.
