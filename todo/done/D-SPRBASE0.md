- [x] **D-SPRBASE0 — In SCREEN 0, ATRBAS / PATBAS read 0**
      (Filed 2026-10-16.)
      🎚️ TIER 6 — CALATR / CALPAT in text mode; no title known.
      🤖 **AUTONOMOUS** — measure first.
      📏 evidence/calatr_probe.out rows atr / pat8 / calatr2: in SCREEN 0 (even
      after a SCREEN 2) zerobas's CALATR answers $0014 for sprite 5 where the
      VG-8020 answers $1B14 -- ATRBAS ($F928) and PATBAS ($F926) are 0 on zerobas
      and $1B00 / $3800 on the VG-8020. ➡️ Which writes them (C-BIOS's INITXT, or
      zerobas's SCREEN) -- read the cells around each SCREEN on both.
      Fixed by the rewrite of the mode statements; checked 2026-12-26: `SCREEN 0` at once, after `SCREEN 2` and after `SCREEN 1`, a machine-code
      program calling CALATR and CALPAT for sprite 5: $1B14 and $3828, and the cells $1B00 and $3800, on the VG-8020, the NMS 8250,
      zerobas_MSX1_EU and zerobas_MSX2_EU alike.
