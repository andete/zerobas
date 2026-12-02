- [ ] **DSKIO WITH A MEDIA BYTE THAT IS NONE ($EE): THE CF-3300 REFUSES IT -- A 12, CY 1 -- WITH A DISK OR WITHOUT;
      ZEROBAS TRANSFERS (D-DSKIOMEDIA, found 2026-12-02 by D-DISKCONTRACT gap 8).**
      🎚️ TIER 6 — every error: a bad parameter from the caller.
      🤖 **AUTONOMOUS** — black box against the CF-3300.
      📏 Found on the empty-drive DSKFMT run (dskfmt.asm `--waitkey`, the drive emptied at t=30): after the first
      read fails the program reads on with media $EE (its unread buffer's fill) -- the CF-3300 answers 12 seven times,
      zerobas 2 (not ready) ([`AE_g8_fmtempty.out`](../../scratchpad/AE_g8_fmtempty.out)). Separated with a disk PRESENT: phydioerr-acceptance's new row
      `read_badmedia` (sector 0, C $EE): the CF-3300 [R F 1 A 12 B 1], zerobas [R F 0 A 0 B 0] -- it reads the sector
      ([`AE_badmedia.out`](../../scratchpad/AE_badmedia.out); predicted: hit). So the CF-3300 checks the media byte BEFORE the drive, zerobas not at
      all. PINNED in disk_probe_phydioerr.py's KNOWN.
      ➡️ Which media bytes the CF-3300 takes ($F8..$FF? $F0?) -- a row per byte -- then dskio's check in front of
      the drive test (disk/driver.asm), answering 12.
