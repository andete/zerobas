- [x] **D-READQUOTE — `READ X$` of `"a"b` leaves X$ unchanged**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — Error 2 on all machines; on the originals X$ is `a` afterwards.
      ✅ **CLOSED 2026-12-29**: the variable is stored first, then the rest is looked at, as with a number. [read_quote.out](../../probes/basic/answers/read_quote.out), six originals.
