- [x] **D-NEWSTTCALL — `$4601` called on a text in RAM: does it come back**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — A turbo R's system disk calls BASIC's `$4601` some 400 times on texts such as `:CALL SYSTEM` and expects it to return. Measure from our own program on the originals, then on ours.
      ✅ **CLOSED 2026-12-29**: it does not come back, on the originals neither: after the text BASIC goes on to `Ok`. Ours does the same in all 18 cases ([newsttcall_probe.out](../../evidence/newsttcall_probe.out)).
