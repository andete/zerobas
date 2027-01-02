- [x] **D-CLEARTOP1 — MSX1: after `CLEAR n,address` the originals have one byte more string memory at first**
      🎚️ TIER 6 — `CLEAR 100,&HCFFF:A$=STRING$(101,"x")` works on the CF-3300 and the VG-8020, and is "Out of string space" on ours, and on the MSX2 and later.
      🤖 **AUTONOMOUS** — `FRE("")` in between, or `CLEAR 100` without an address, and the originals refuse it too. Found while measuring `$668E`.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
