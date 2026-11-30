- [ ] **D-F37DDTA — THE DTA CELL STARTS AT $0080 AND DSKRST DOES NOT RESET IT; THE REFERENCES: $0000, AND DSKRST -> $0080**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/SYSTEM.md R-BS-DTA: before any SETDTA the references' DTA cell ($F23D) reads
      $0000 (zerobas $0080, dta_init, disk/driver.asm); after SETDTA $A800 both read $A800; DSKRST then resets it
      to $0080 on the references, zerobas keeps $A800.
      📏 2026-11-30 (D-COPYSLOW 2.4b-2 S3, scratchpad/seqbugs_probe.py R4): a third case of the same cell. A Disk BASIC
      `OPEN` / `PRINT #` between two $F37D SEQWRITEs moves the CF-3300's $F23D to BASIC's own buffer: its second record
      is BASIC's 'Q' (W = "pQ"). zerobas's Disk BASIC never writes $F23D, so it writes the program's own DTA ('q', W =
      "pq"). Whatever the fix, it is the cell's writers, not SEQWRITE's (S3 made the writer per call: the clobbered,
      unprintable record of before is gone).
