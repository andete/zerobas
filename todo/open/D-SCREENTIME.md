- [ ] **D-SCREENTIME — INITXT, INIT32 and the key scan take less time than on the originals**
      🎚️ TIER 5 — reason: one cartridge is known to need it, with a margin of 0.2 ms.
      🤖 **AUTONOMOUS** — FILVRM, CLS, CLRSPR and INIGRP take as long as on the originals ([screentime_probe](../../probes/bios/screentime_probe.py)). INITXT and INIT32 do not: 0.3 s on an MSX1 and
      0.5 to 0.7 s on the later originals, 30 to 40 ms here; they copy the letter shapes there much more slowly. A frame interrupt with the key scan takes 1.48 ms there and 0.92 here.
      A text adventure of 1987 for the MSX2 (an English translation) breaks on that. Decide whether programs need it, or the speed is worth more.
