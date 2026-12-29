- [x] **D-PLAYWORD — A cartridge calls the word of `PLAY` in the statement table through `CALBAS`; ours was in page 0**
      🎚️ TIER 1 — happy path: a cartridge does not start.
      🤖 **AUTONOMOUS** — `CALBAS` puts the BASIC ROM in the page of the address it calls. With the word at an address below `$4000`, the cartridge itself stayed in page 1 and `PLAY` ran into the cartridge's code.
      ✅ **CLOSED 2026-12-29**: the table names the fixed entry `$73E5` for `PLAY` (and `$401C` for `WAIT`), which jump to the routine wherever it stands. The build checks that the words of `PLAY` and `CALL` are in page 1 (`tools/check_isr_page0.py`). The cartridge shows its title picture as on the original.
