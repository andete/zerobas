- [x] **D-DOSCI — The MSX-DOS suites run in CI on zerobas-dos's boot disk**
      🎚️ TIER 2 — no MSX-DOS suite ran in CI: each boots Microsoft's MSXDOS.SYS and COMMAND.COM, which CI cannot have.
      (Joost 2026-12-20, after zerobas-dos 1.0 was released: use it for the MSX-DOS tests, some of them on CI.)

      📍 zerobas-dos (https://github.com/andete/zerobas-dos, BSD-2-Clause) is an open-source MSXDOS.SYS and
        COMMAND.COM. Its 1.0 release zip holds a 720 KB boot disk with the two files.
      ✅ **DONE:**
        - tools/zerobas-dos.pin + tools/fetch_zerobas_dos.py: `make zerobas-dos-disk` fetches the release zip and
          writes build/zerobas-dos-720k.dsk, both hash-checked.
        - ZEROBAS_DOS_DISK (probes/disk/omsx_session.py, DOS_DISK / dos_disk()) names the DOS disk the
          DOS-booting suites copy; unset, it is Microsoft's test.dsk as before.
        - dossession, bufinctl, ctlout, fmtdos and dskfmt record and replay their CF-3300 answers
          (tests/recorded/): dossession and ctlout launch through probe_refcache.cached_run; OmsxRun.run_job_raw
          does in a recorded mode; the refcache lets omsx_session's liveness heartbeat (`after realtime … zb_beat`)
          through its host-read rule (selftest KD5b, and KD5 still refuses it beside another realtime callback).
        - `make zerobas-dos-acceptance` runs the five on zerobas-dos's disk; ci.yml's second recorded job runs it
          with ZEROBAS_RECORDED=replay. Replayed with our machine measured (ZEROBAS_REFCACHE=refs): 31/31,
          11 rows, every row, 3/3, 4/4; a corrupted recorded answer turns ctlout red (exit 2).
        - dossession's big COPY now copies a 56 KB file the probe adds (BIGSRC.DAT), not a file only test.dsk has;
          BDOSX5's dummy names take four digits, so a DOS disk with few files fills its root directory.
        - Recording on a disk whose MSXDOS.SYS or COMMAND.COM is not zerobas-dos's pinned pair is refused
          (probes/lib/recorded.py `_dos_files_ok`, checked on the disk a run is given), so Microsoft's files
          never reach the published recordings. The 3388 entries already recorded held none.
      ➡️ **LEFT:** the BDOS exercisers (bdos-cfhost-acceptance) are D-DOSCIBDOS. On Microsoft's MSX-DOS the five
        suites keep running locally (tests/morning-local.txt). The other probes that name test.dsk directly are
        not moved.
