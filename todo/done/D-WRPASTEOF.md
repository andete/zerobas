- [x] **D-WRPASTEOF — a written sector that lies past the file's end is not read first, as both references**
      🎚️ TIER 3 — speed (one revolution per sector a growing file adds); WRBLK, so PRINT# / PUT and MSX-DOS alike.
      🤖 **AUTONOMOUS** — the kernel's WRBLK positioning (wroe_read in disk/kernel-wrblk.asm).

      📏 **MEASURED (2026-12-19, evidence/AE_verifydefault.out):** a 2 KB PRINT# file, VERIFY off: the CF-3300 and the
        VG-8020 + NMS 1200 write W1/2 W1/3 W1/4 W1/5 with no read; ours R1/2 W1/2 R1/3 W1/3 R1/4 R1/4 W1/4 R1/5 W1/5
        (also a duplicate R1/4). With VERIFY on the references give W R per sector, ours R W R.
      🧪 **TRIED (2026-12-19, backed out):** skipping fat_read_file_sector when the sector starts at or past
        FAT_FILESIZE. Alone it lost data: the skipped read was what flushed the previously held dirty sector
        (read_sector -> dbuf_chk), so the hold was overwritten and only the last sector reached the disk. With a
        dbuf_flush on the skip path the data was right with VERIFY off, but with VERIFY on the directory sector was
        written three times before the data (W0/8 x3 after OPEN). Not understood; the trace tooling that works is
        the program-mode Tcl-script structure (breakpoints at our dskio / fdc_write_phys / dskio_verify gated on a
        $D000 marker) -- breakpoints set from a direct-mode prologue never fired.
      ✅ **FIXED (2026-12-19):** wroe_read reads a part-written sector only when it starts below FAT_FILESIZE;
        past the end it writes out the held sector (what the read's dbuf_chk did) and clears SECTOR_BUF's clean tag
        (dbt_clr: the buffer is about to hold another sector), then goes on as for a whole sector. VERIFY off now
        W1/2 W1/3 W1/4 W1/5, as both references. The VERIFY-on repeat was not this change's: the three A0 writes are
        one fdc_write_phys, fdc_xfer re-issuing after Lost Data under an interrupt window (no restore between); the
        skipped read moved the writes against the 50 Hz interrupt. tests/test_wrblk_wholesec.py (4) now wants no
        read, (5) the file's own part-filled last sector still read. Wall time (evidence/AE_printspeed.out):
        put100 4.43 -> 3.23 s, write16k 27.63 -> 27.23 s.
