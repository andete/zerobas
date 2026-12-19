- [ ] **D-F37DREGS — The $F37D BDOS returns other working registers than both references**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/SYSTEM.md R-BS-WORK / R-BS-SLOT: the two references agree on F and the open
      parts of BC / DE / HL / IX for every case, and leave IY = the inter-slot call's value ($0110 / $0314); zerobas
      differs (F, HL / BC working values, IX / IY as entered). Working values; fix only if a caller is found.
      ➕ 2026-12-03: an outside full $F37D sweep (no MSXDOS.SYS loaded; CF-3300, VG-8020 + NMS 1200,
        NMS 8250, zerobas) found the same class on many rows -- e.g. SFIRST HL = $ECB6 DE = $C0A1 (CF $2000 / $000C), FOPEN
        HL = 0 BC = 0 (CF $FF00 / $FFFA), SDATE HL = $1C88 DE = $016E (CF $0400 / $0007); every published output agrees.
        SETDTA's A and the interrupt state after a call: D-F37DSETDTAA.
      ➕ 2026-12-18 (companion DOS project, cmd_progenv): CONST (0Bh) through $F37D returns BC 0B0B / HL C924 on ours
        against 3C0B / 3C00 on the NMS 8250; through $0005 they agree.

      ⚖️ **JOOST 2026-12-19: leave it.** Measured (docs/bdos/CONIN.md's XN / XN2 / XN3 run files): after a $F37D call
        both references leave H = B = the low byte of the console entry reached ($3C CONST, $45 CONIN, $54 DIRIO,
        $4E / $62 for 08h / 07h, $A7 CONOUT), L = A, C = the function, and F as each function's last instruction
        left it (CONST: $42 with A 0, $AC with A $FF). Undefined working registers, no program found that reads them;
        matching F would mean copying each function's final instructions.
