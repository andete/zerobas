- [ ] **D-FPOS — `FPOS` is not a word here: `PRINT FPOS(1)` reads an array**
      🎚️ TIER 6 — every edge: no program seen using it; on a disk file its answer is not measured yet.
      🤖 **AUTONOMOUS** — a function token, its hook H.FPOS and a cartridge's function 16.
      Measured 2026-12-24 with `evidence/devcart_probe.py`: on the VG-8020 and the CF-3300 `FPOS(1)` on a cartridge's file calls the
        handler with A = 16, and its value is what the handler leaves in DAC. zerobas prints 0 and never asks.
      A disk file and a closed one are Internal error on both references, after H.FPOS; a built-in device is Illegal function call.
      ➡️ BUILT, held back: a new keyword needs a new knife run (`kwknife.py --all` and `--allfn`) first.
