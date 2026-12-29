- [x] **D-COPYTOERR — `COPY"A"TO(B$` gives error 5, the originals 13**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — On the MSX2 and the turbo R.
      ✅ **CLOSED 2026-12-29**: it was only so in a text screen; the originals read the place first and refuse the screen mode after it. The same
      list of cases showed a worse one: `COPY A% TO(x,y)`, with a blank behind the array's name, was a Syntax error on ours; only `COPY A%TO(x,y)`
      worked. Both repaired, 24 rows added: [copystmt2_probe.out](../../evidence/copystmt2_probe.out).
