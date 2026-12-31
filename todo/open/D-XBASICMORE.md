- [ ] **D-XBASICMORE — X-BASIC (kun): run many more programs, and find the BASIC addresses it calls**
      🎚️ TIER 4 — reason: a compiler many people used; it calls BASIC at fixed addresses, and one missing address broke `ON SPRITE GOSUB`.
      🤖 **AUTONOMOUS** — Joost 2026-12-31: more testing with X-BASIC may show entry points we don't know yet. After the hand-over.

      📍 **NOW:** `$57F5`, `$59E3`, `$5B19`, `$5F5D`, `$7810` and the sub-ROM's `$266E` are known and there.
      ➡️ **TO DO:** random programs under `CALL RUN` and `CALL TURBO ON`/`OFF`, two originals against ours: statements, functions, arrays,
        sprites, drawing, traps, and what X-BASIC leaves to BASIC. On our machines: list the calls into the BASIC ROM that land on no entry of ours.
        X-BASIC's file never goes into the repository.
