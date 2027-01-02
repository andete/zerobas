- [x] **D-DSKISECT — A sector past the disk's end: DSKI$ / DSKO$ error here, silent success on references**
      🎚️ TIER 6 — every error: a raw-sector number past a 720 KB disk's last (1439), on the CF-3300 and the VG-8020 +
      NMS 1200 a silent success.
      🤖 **AUTONOMOUS** — measure first.
      📏 **SEEN (2026-12-04, D-FOREIGNBASIC step 2's run, evidence/AE_step2_basic2.out@a5bdd1314, rows dskierr / dskoerr /
        dskprog):** on disk/test720.dsk the CF-3300 and the NMS 1200 answer `PRINT DSKI$(0,1440)` with an empty line
        and Ok, `DSKO$ 0,1440` with Ok, and in a program under ON ERROR no error at all; zerobas DISK prints "Disk
        offline" (ERR 70 at line 20 in the program) and "Disk I/O error". Sector -1 (65535) is silent on all three.
      ➡️ **STEPS:** (1) what the references DID: read sector 1439 and 1440 into the buffer at (&HF351) after filling it
        with a pattern -- was anything read, was it the wrap of sector 0, or left alone (RAM reads only); (2) the same
        through DSKIO ($4010) from a USR stub -- the error code and the carry DSKIO gives there, our driver vs the CF-3300;
        (3) then decide where ours differs (the driver's sector->track/side mapping or a range check of our own).
      ✅ **CLOSED 2026-12-28**: six originals read the FAT's first sector before the transfer and raise that read's error; the transfer's own result is
        ignored, for a sector past the end, a wrong checksum and a protected disk alike. Ours looks at that sector only after a transfer that failed
        (`hkd_xfr`). [The recorded answers](../../evidence/dskierr_probe.out).
