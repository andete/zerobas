- [x] **D-LSETLIT — With a maker's disk ROM, `LSET X$="q"` hangs when X$ is a text from the program itself**
      🎚️ TIER 1 — happy path: `X$="x":LSET X$="q"`, also RSET. Our own disk ROMs do it right; with the HBD-F1's the machine hangs.
      🤖 **AUTONOMOUS** — The original copies such a text to the string memory first. Found with random programs on our BASIC with a maker's disk ROM.
      ✅ **CLOSED 2027-01-01**: a copy of our own ROM that prints the addresses asked for showed one we didn't have, the same with five makers' disk ROMs:
      `$668E`, room for a string of A bytes. It does what it does on six originals now ([ten cases](../../evidence/getspa_probe.out)), and `lsetlit` in
      `make realdisk-acceptance` runs LSET and RSET with all five.
