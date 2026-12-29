- [x] **D-VPEEKROUND — `VPEEK(100.9999999#)` reads another address on the NMS 8250**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — Ours does as the VG-8020 on every generation. Measure `VPEEK`, `VPOKE` and `BASE` with such numbers on the MSX2 and later.
      ✅ **CLOSED 2026-12-29**: not `VPEEK` but every address: on six originals `DEFUSR`, and on MSX2 and later `VPEEK` and `VPOKE` too, round a number that is not negative to six digits first ([address_round.bas](../../probes/basic/answers/address_round.bas)). One routine here does that now, HEX$'s own.
