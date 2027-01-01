- [ ] **D-LSETLIT — With a maker's disk ROM, `LSET X$="q"` hangs when X$ is a text from the program itself**
      🎚️ TIER 1 — happy path: `X$="x":LSET X$="q"`, also RSET. Our own disk ROMs do it right; with the HBD-F1's the machine hangs.
      🤖 **AUTONOMOUS** — The original copies such a text to the string memory first. Found with random programs on our BASIC with a maker's disk ROM.
