- [x] **D-SAVSTKSTMT — A BASIC compiler started in a subroutine ends in `RETURN without GOSUB`**
      🎚️ TIER 1 — happy path: a turbo R game with such a compiler stops with an error.
      🤖 **AUTONOMOUS** — the originals set `SAVSTK` to the stack's place at every statement, behind `H.NEWS`; ours only when a frame comes or goes.
      ✅ **CLOSED 2026-12-29**: set there too ([savstk_probe.out](../../evidence/savstk_probe.out), six originals); the game runs.
