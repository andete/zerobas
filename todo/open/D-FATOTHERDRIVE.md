- [ ] **D-FATOTHERDRIVE — A failed FAT write is lost when a statement uses the other drive**
      🎚️ TIER 5 — reason: a file loses its last clusters without a message, but only when the FAT's sector can be read and not written.
      🤖 **AUTONOMOUS** — a file on B: grows, the next statement uses A:, then `CLOSE`. Our disk ROM writes B:'s FAT at the change of the drive (`img_drop`,
      disk/pageenv.asm) and drops the error. With a FAT sector that cannot be written, `CLOSE` gives 69 on the NMS 8255, and 0 on ours. On a write-protected disk
      there is no difference: the data sector that waits gives the error first. The originals keep each FAT with a byte of status just under it ($E594 for A:,
      $DF93 for B:); ours has one byte for both drives, $E594. The repair, some 25 bytes in a full disk ROM: a status per drive in those two places; when the
      write at the change of the drive fails, that drive's status stays "not written", and `CLOSE` tries again. The byte of B: must go to 0 when a drive C: or D:
      is selected (they share B:'s image), and at FORMAT, `DSKO$` and a write through $4010.
