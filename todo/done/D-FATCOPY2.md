- [x] **D-FATCOPY2 — A bad sector in the first FAT: the originals read the second copy, ours gives error 69**
      🎚️ TIER 4 — reason: such a disk works in full on the originals; with ours every statement says `Disk I/O error`, and the files can't be saved from it.
      🤖 **AUTONOMOUS** —
      Sector 2 or 3 unreadable: FILES, OPEN, DSKF and KILL all work on the CF-3300, NMS 8250 and HB-F700P. With sector 1, or with 2 and 5 both, they give error 69.
      The disk ROM is full: room first (`tools/placer.py --need`).
      Test programs: seeds 5 and 76 of `probes/programs/random_baddisk.py`.
      ✅ **CLOSED 2026-12-31**: the second copy is read when the first fails, without a question at `A>`; only when both fail there is an error. When both have a bad sector, at different places, the
      originals differ (the CF-3300 still reads the disk, the NMS 8250 doesn't); ours is as the NMS 8250. With sector 1 unreadable and Ignore as the answer, the originals ask once more than ours.
