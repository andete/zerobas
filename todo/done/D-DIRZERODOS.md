- [x] **D-DIRZERODOS — MSX-DOS DIR on an all-zero disk: ours says File not found, the references raise a disk error**
      (Filed 2026-12-19 from the companion DOS project's re-run on d505cccc5.)
      🎚️ TIER 3 — an unformatted disk under MSX-DOS looks empty instead of failing.
      🤖 **AUTONOMOUS** — after the error code is measured.
      📏 **MEASURED (companion DOS project, its run zb_d505cccc5_20261219.out, cmd_format2 step 14):** the CF-3300
        answers "Disk error" with the Abort / Retry question; the VG-8020 + HBD-F1, the NMS 8250 and the fourth
        reference "Unsupported media type"; ours "File not found". D-DIRZERODISK (e419a0370) made Disk BASIC's mount
        refuse a FAT whose first byte is no media ID (Disk I/O error, both references); under MSX-DOS the same
        refusal reaches SFIRST as a failed mount, which snext_body answers as no match (ds_none), with no call of
        the disk-error handler (DISKVE).
      ➡️ Asked the DOS project (2026-12-19) for the code each reference passes to the DISKVE handler on this row
        (registers at the handler's entry). The references split ("Disk error" / "Unsupported media type"): the
        VG-8020's value ships unless the codes say otherwise. Then: the failed mount under MSX-DOS goes through the
        disk-error handler with that code.
      📏 **CODES (companion DOS project, 2026-12-19, its badmedia runs of 2026-12-14):** only the FAT's first byte
        counts. CF-3300: C = 0Ch, B = the byte, A = the drive ("Disk error reading drive A", the question). VG-8020
        + HBD-F1 and NMS 8250: C = 0Ah, B = the byte ("Unsupported media type", no question).
      ✅ **FIXED (2026-12-19), the VG-8020's value (a split):** fgr_bad (disk/driver.asm), fat_geom_read's no-media-ID
        exit, asks the handler under MSX-DOS with C = 0Ah, B = the byte, A = DSK_CURDRV; its answer as bdos_dskio's
        (Retry reads the media sector again, Abort warm-boots, Ignore fails the mount). Under BASIC unchanged
        (Disk I/O error, both references). evidence/AE_dirzerodos.out: DIR on an all-zero disk now prints the
        VG-8020's two lines. Room 585 -> 553 B.
      ➡️ Left (filed as D-ZEROCMD): the command typed right after the error. The VG-8020 answers "Bad command or file
        name" (no disk error), ours raises the media error again.
