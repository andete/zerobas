- [x] **D-BDOSEDGES — MSX-DOS 1 disk ROM: eight faults found by reading the code**
      🎚️ TIER 2 — reason: some of them damage a file.
      🤖 **AUTONOMOUS** — measured on the six originals, then repaired.
      1. The data buffer's tag has no drive: with files open on A: and B: one drive's sector is taken for the other's.
      2. PUT, GET and the block calls from 16 MB on wrap to the start of the file. Originals: 66 `Disk full`, 55 for GET.
      3. WRRND into a partial last record doesn't grow a file of 64 KB or more, or past record 255. Originals: it grows.
      4. WRZER with the DTA in page 1 fills the gap with the record.
      5. FMAKE with a `?` in the name wipes the first match. Originals: $FF, nothing changed.
      6. FREN writes the new name in small letters. Originals: capitals.
      7. A new file can get cluster 1 after a file that starts there was deleted.
      8. SFIRST with a DTA from $3FE0 to $3FFF loses the part from $4000 on.
      Done: 1 to 6 and 8 are repaired. 7 is no fault: the originals do the same.
      Tests: [farrecord](../../probes/basic/answers/farrecord.out), [fcbrandom](../../probes/basic/answers/fcbrandom.out),
      [fcbnames](../../probes/basic/answers/fcbnames.out), [page1dta_probe.py](../../probes/disk/page1dta_probe.py),
      [twodrivefiles_probe.py](../../probes/disk/twodrivefiles_probe.py).
      ✅ **CLOSED 2026-12-30**: every fault that the originals don't share is repaired.
