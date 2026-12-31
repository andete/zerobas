- [ ] **D-OPENIOERR — OPEN FOR INPUT or APPEND of a file with an unreadable first sector: the originals keep it open**
      🎚️ TIER 6 — reason: only a damaged disk shows it, and OPEN gives the same error.
      🤖 **AUTONOMOUS** —
      After `Disk I/O error` from OPEN, `INPUT$(1,#1)` gives no error on the originals and LOF(1) is right; ours says `File not OPEN`. Disk BASIC 1 and 2 alike.
      Measured on the NMS 8250 with and without MSX-DOS 2, and the FS-A1GT.
      After a failed APPEND, `PRINT #1` gives error 52 on the originals, 59 on ours (seed 93 of `probes/programs/random_baddisk.py`).
