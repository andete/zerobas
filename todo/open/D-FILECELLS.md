- [ ] **D-FILECELLS — Disk BASIC's file statements keep their per-call state in other cells than both references**
      🎚️ TIER 4 — RAM usage: no program result differs; a PEEK of these cells after a file statement does.
      🔭 **SCOUT-THEN-ASK** — Joost 12-20: whenever we can match the reference, RAM cells included, we should; the
        cells are many, so measure which are the same job before any move, then ask.
      (Filed 2026-12-20 from D-ATLASQUOTES: docs/ram-atlas.md's `basic` scenario, OPEN / PRINT# / CLOSE / FILES.)

      📏 **MEASURED (evidence/ramatlas.json, the BASIC moment):** ours alone writes $F2C5-$F2DB, $F300-$F301,
        $F313-$F322 (the FAT engine's record size, first cluster, byte counts, current cluster, media, found
        file). Both the CF-3300 and the VG-8020 + HBD-F1 write, and ours does not, $F237, $F23C, $F243-$F244,
        $F248-$F24E, $F2E2-$F2FD, $F303, $F30B-$F30C, $F323-$F326, $F33D-$F33F, $F353-$F356, $F36E,
        $F378-$F37C. $F243-$F244 is the data buffer header's last word ($F195 on the CF-3300, D-DPBFATPTR).
      ➡️ **TO DO:** per reference cell, the job (value at the moment, which call writes it: data writes only), and
        which of ours does that job; then the list to Joost with the cost of each move.
