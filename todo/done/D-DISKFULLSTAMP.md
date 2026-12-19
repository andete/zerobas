- [x] **D-DISKFULLSTAMP — A BSAVE / SAVE that fills the disk leaves 1 KB of data; the CF-3300 leaves the header**
      (Found 2026-12-08 by the channel conversion; filed 2026-12-11 from D-FULLRED.)
      🎚️ TIER 5 — the error is right (66 Disk full); only the leftover file differs.
      🤖 **AUTONOMOUS** — but the room is the disk ROM's: about 65 B, none free today.
      📏 **MEASURED** (`make diskfull-acceptance`, rows bstamp and sstamp): with one cluster free, the CF-3300
        leaves BSAVE's file 8 B (the 7-byte header and $1A) and a tokenised SAVE's 1 B ($FF); ours leaves 1024 B
        of the data. SAVE ,A and PRINT # + CLOSE match.
      ➡️ When picked up: count the clusters first (fat_count_upto, basic/fat-prim-body.inc) and, when the image
        does not fit, write only the header, close and raise 66, as the engine did before the channel conversion
        (eeaeb8add, basic/sv-bsvdisk.inc's bsv_full / sav_full).
      ✅ **DONE (2026-12-19), with D-BASDUP slice 5b:** SAVE and BSAVE now write as the CF-3300 (the marker and
        header in one WRBLK, the data in one more), so a full disk refuses the data whole and the file keeps the
        header. BSAVE's $1A waits in the emptied record, and dwr_fail writes what the record holds before FCB #0's
        FCLOSE. `make diskfull-acceptance` PASS with no filed rows (evidence/AE_diskfullstamp.out). The ~65 B
        estimate held: slice 5b and this together cost 62 B.
