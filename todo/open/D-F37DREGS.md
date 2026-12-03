- [ ] **D-F37DREGS — THE $F37D BDOS RETURNS OTHER WORKING REGISTERS THAN BOTH REFERENCES**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/SYSTEM.md R-BS-WORK / R-BS-SLOT: the two references agree on F and the open
      parts of BC / DE / HL / IX for every case, and leave IY = the inter-slot call's value ($0110 / $0314); zerobas
      differs (F, HL / BC working values, IX / IY as entered). Working values; fix only if a caller is found.
      ➕ 2026-12-03: an outside full $F37D sweep (no MSXDOS.SYS loaded; CF-3300, VG-8020 + NMS 1200,
        NMS 8250, zerobas) found the same class on many rows -- e.g. SFIRST HL = $ECB6 DE = $C0A1 (CF $2000 / $000C), FOPEN
        HL = 0 BC = 0 (CF $FF00 / $FFFA), SDATE HL = $1C88 DE = $016E (CF $0400 / $0007); every published output agrees.
        SETDTA's A and the interrupt state after a call: D-F37DSETDTAA.
