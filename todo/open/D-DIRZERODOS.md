- [ ] **D-DIRZERODOS — MSX-DOS DIR on an all-zero disk: ours says File not found, the references raise a disk error**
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
