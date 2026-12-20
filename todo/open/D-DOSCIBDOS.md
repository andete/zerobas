- [ ] **D-DOSCIBDOS — The BDOS exercisers on zerobas-dos: 21 of 52 rows differ between the CF-3300 and ours**
      🎚️ TIER 2 — bdos-cfhost-acceptance cannot join CI's zerobas-dos suites (D-DOSCI) until the rows agree.
      ⛔ **BLOCKED** — on zerobas-dos: both causes are its files differing from Microsoft's (reported 2026-12-20).
      (Filed 2026-12-20 from D-DOSCI.)

      📏 **MEASURED (evidence/AE_dosci_bdos.out):** disk_bdos_acceptance on three DOS disks, the CF-3300 against
        C-BIOS with our disk ROM:
        - zerobas-dos 1.0: 31/52 converge (BDOSX5 did not build then).
        - Microsoft's MSXDOS.SYS 1.03 with zerobas-dos's COMMAND.COM: 48/53.
        - Microsoft's MSX-DOS 1.03 with COMMAND.COM 1.11: 53/53.
        Every A agrees. With zerobas-dos's MSXDOS.SYS, the other registers a BDOS call returns are each disk ROM's
        own leftovers (BDOSX4's FMAKE: B C D E = FF FA DC 7A on the CF-3300, 00 07 05 00 on ours); with
        Microsoft's MSXDOS.SYS they are the same on both machines (00 00 01 C0). The 5 rows left with Microsoft's
        MSXDOS.SYS (DEVNX, DEVNX2, DEVNX4, DEVNX5, BDOSXS: IX and a few bytes) follow zerobas-dos's COMMAND.COM,
        not COMMAND 1.11.
      ➡️ **NEXT:** when zerobas-dos answers, re-run on its new release (`make zerobas-dos-disk` after the pin
        moves). Rows that agree: record them and add bdos-cfhost-acceptance to zerobas-dos-acceptance. A row that
        still differs with zerobas-dos matching Microsoft is ours.
