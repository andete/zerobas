- [x] **D-PLAYERRNEXT — After a PLAY that failed in its second voice, the VG-8020's next PLAY fails too**
      🎚️ TIER 6 — every edge: it takes a trapped error in PLAY's second or third string, and then another PLAY.
      🤖 **AUTONOMOUS** — measured 2026-12-24 ([`before_error.out`](../../evidence/before_error.out), its last rows): after `PLAY"","BZ"`
      (error 5, trapped) a `PLAY""` is error 5 again there and plays an empty round here; after `PLAY"AZ"`, `PLAY"","B"` leaves only
      voice A playing there (MUSICF 1) and A and B here (3). A guess, not measured: the failed string's place and length stay
      behind and the next PLAY reads on from them. Measure next: which strings the second PLAY still parses, and whether a third PLAY
      is clean.
      ✅ **CLOSED 2026-12-27**: kept as it is. Measured again: `PLAY""` after the failed one is error 5 there and plays here. It copies a leftover of the first error, which helps no program. On [the page of known differences](../../docs/known-differences.md).
