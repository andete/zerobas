- [x] **D-FATOTHERDRIVE — A failed FAT write is lost when a statement uses the other drive**
      🎚️ TIER 5 — reason: a file loses its last clusters without a message, but only when the FAT's sector can be read and not written.
      🤖 **AUTONOMOUS** — a file on B: grows, the next statement uses A:, then `CLOSE`. Our disk ROM writes B:'s FAT at the change of the drive (`img_drop`,
      disk/pageenv.asm) and drops the error. With a FAT sector that cannot be written, `CLOSE` gives 69 on the NMS 8255, and 0 on ours. On a write-protected disk
      there is no difference: the data sector that waits gives the error first. The
      originals do not write a FAT at a change of the drive at all: each drive's FAT waits in memory with a byte of status just under it ($E594 for A:, $DF93 for
      B:), and CLOSE, KILL on that drive and what closes the files (NEW, END, RUN, CLEAR) write it, and so does BDOS call 0Dh. Measured on the NMS 8255 and the
      FS-5500F2 with two drives, the CF-3300 and the NMS 8250 with one and the disks changed. Ours has one byte for both drives, $E594. The repair: the two bytes of
      status in those places, no write at the change of the drive (only when there are more than two drives: C: and D: share B:'s image), and call 0Dh writes the
      FAT of both. Some 50 bytes in a full disk ROM.
      ✅ **CLOSED 2027-01-01**: done as above. Each image has its byte of status, a change of the drive writes nothing with one or two drives, and call 0Dh writes
      both. The room came from seven routines that do the same in fewer bytes. Check: [fatwaits_probe.py](../../probes/disk/fatwaits_probe.py) in twodrives-acceptance,
      20 rows recorded on the four originals: all 20 the same on ours, 10 on the ROM before.
