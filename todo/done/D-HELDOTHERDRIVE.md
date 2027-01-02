- [x] **D-HELDOTHERDRIVE — A write error is lost when the waiting sector belongs to the other drive**
      🎚️ TIER 2 — reason: a file can lose 512 bytes without any message.
      🤖 **AUTONOMOUS** — a file is open for output on B: and its last full sector still waits in the data buffer. The next statement goes to A:. Our disk ROM
      then writes the sector (`img_inval` in `cur_set`, disk/kernel-rdblk.asm) and drops the error; `CLOSE` succeeds. Two originals with two drives (NMS 8255,
      FS-5500F2) keep the sector, and write it when a statement needs the buffer for data, or at CLOSE: `SAVE`, `BSAVE`, `COPY`, `BLOAD`, `INPUT$` and enough
      `PRINT#` give the error 68 or 69 themselves; after `FILES`, `KILL`, `NAME`, `DSKF` and `OPEN` it comes at CLOSE. Found by `random_baddisk.py`, pair 2b, seed 251.
      The repair: the sector stays, `dbuf_flush` writes it to `DBUF_DRV`, and a read compares the drive with the tag's too.
      ✅ **CLOSED 2026-12-31**: a sector that waits stays in the buffer when the drive changes. `dbuf_flush` writes it to its own drive and comes back, and the error reaches the statement
      that needed the buffer, or `CLOSE`: 34 of 34 as the two originals (probes/disk/heldsector_probe.py). With one drive as A: and B: the questions for a disk are the originals' too.
