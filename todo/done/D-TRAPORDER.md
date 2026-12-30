- [x] **D-TRAPORDER — several traps due at once ran in the wrong order**
      🎚️ TIER 3 — reason: a running program with two traps sees it: its handlers finish in another order.
      🤖 **AUTONOMOUS** — the originals start with the first entry of `TRPTBL` (KEY 1) and let the handler do one statement before the
      next trap interrupts it; zerobas started with the last entry and allowed no statement in between. An `ON ERROR` handler's first
      statement had one extra `H.NEWS` call for the same reason.
      ✅ **CLOSED 2026-12-30**: both repaired in `basic/traps.asm` and `basic/interp.asm` (`go_first`), no bytes used. Checks: [eight combinations of traps](../../evidence/traporder_probe.out) and [H.NEWS per statement](../../probes/basic/answers/newscount.bas), the same as on six originals.
