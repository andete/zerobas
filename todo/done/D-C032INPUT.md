- [x] **D-C032INPUT — Input facts to check: BREAKX on CTRL+STOP, ISCNTC / CKCNTC idle, OUTDO with PRTFLG**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      (1) BREAKX on CTRL+STOP also empties the key buffer and marks STOP down in OLDKEY row 7 ($EF). (2) ISCNTC / CKCNTC
      with no break pending: A 0, F Z+H+P/V, interrupts on (D-ISCNTCEI covered ISCNTC). (3) OUTDO with PRTFLG 1, $FF or 2
      goes to the printer through OUTDLP; H.OUTD stays $C9 x5 after boot.
      ✅ **CLOSED 2026-12-27**: already rules of the pages, compared with the references: R-BX-BUF ([BREAKX](../../docs/bios/BREAKX.md)), R-IS-AF ([ISCNTC](../../docs/bios/ISCNTC.md)), R-CK-AF ([CKCNTC](../../docs/bios/CKCNTC.md)) and the printer rows of [OUTDO](../../docs/bios/OUTDO.md).
