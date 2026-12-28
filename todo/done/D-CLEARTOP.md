- [x] **D-CLEARTOP — After `CLEAR n,address` the VG-8020 has one more byte of string space, until a collection**
      🎚️ TIER 6 — every edge: one byte, only right after CLEAR with an address.
      🤖 **AUTONOMOUS** — measured; needs the collector to handle it.
      `CLEAR 20,&HC000:A$=STRING$(21,"X")` works on the VG-8020 and is Out of string space on zerobas. FRETOP is MEMSIZ + 1 there
      after it (not after `CLEAR n`, MAXFILES or RUN) and MEMSIZ again after FRE(""). TO DO: measure where a live string goes at
      the first collection; then CLEAR's address arm adds 1 to FRETOP and str_gc (basic/strspace.asm) takes a body that ends
      at MEMSIZ + 1, which has to move down by one (its LDDR only moves up).
      ✅ **CLOSED 2026-12-28**: Joost decided that zerobas keeps the size that was asked for; the original's extra byte is not copied.
