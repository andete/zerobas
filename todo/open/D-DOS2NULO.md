- [ ] **D-DOS2NULO — BSAVE and BLOAD with `B:` give H.NULO drive 0 under our DOS 2 ROM**
      🎚️ TIER 6 — reason: only an extension that listens at H.NULO could see it; the statements themselves work.
      🤖 **AUTONOMOUS** — On the original machines H.NULO gets A = 2 for `BSAVE"B:X"` and `BLOAD"B:X"`; with [disk2](../../disk2/baschan.asm) 0. A drive that is not there (`OPEN"C:X"`) is refused there at H.PARD, ours lets it reach H.NULO with A = 3 and refuses it then. Seen with [drivehook_probe.py](../../evidence/drivehook_probe.py) on zerobas_MSXTR_JP_DISK.
