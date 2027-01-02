- [x] **D-DOSCIBDOS — The BDOS exercisers on zerobas-dos: every row agrees or is excused, and runs in CI (1.0.1)**
      🎚️ TIER 2 — bdos-cfhost-acceptance cannot join CI's zerobas-dos suites (D-DOSCI) until the rows agree.
      ✅ **DONE (2026-12-20)** — Joost ruled to keep ours on BDOSXS.
      (Filed 2026-12-20 from D-DOSCI.)

      📏 **MEASURED (evidence/AE_dosci_bdos.out@a5bdd1314):** disk_bdos_acceptance on three DOS disks, the CF-3300 against
        C-BIOS with our disk ROM:
        - zerobas-dos 1.0: 31/52 converge (BDOSX5 did not build then).
        - Microsoft's MSXDOS.SYS 1.03 with zerobas-dos's COMMAND.COM: 48/53.
        - Microsoft's MSX-DOS 1.03 with COMMAND.COM 1.11: 53/53.
        Every A agrees. With zerobas-dos's MSXDOS.SYS, the other registers a BDOS call returns are each disk ROM's
        own leftovers (BDOSX4's FMAKE: B C D E = FF FA DC 7A on the CF-3300, 00 07 05 00 on ours); with
        Microsoft's MSXDOS.SYS they are the same on both machines (00 00 01 C0). The 5 rows left with Microsoft's
        MSXDOS.SYS (DEVNX, DEVNX2, DEVNX4, DEVNX5, BDOSXS: IX and a few bytes) follow zerobas-dos's COMMAND.COM,
        not COMMAND 1.11.
      📏 **zerobas-dos 1.0.1 (same evidence file):** 45/53. Its answer: after an FCB function BC = 0 and HL = 0, A
        as Microsoft's; DE = the FCB + 37 for every FCB function (Microsoft's: + 32 / 33 / 36 / 37 / 15 by function),
        declined for room; SETRND's A declined; IX, IY and F follow the disk ROM under Microsoft's MSXDOS.SYS too.
        Left: BDOSX, DEVNX, DEVNX2, DEVNX4, DEVNX5, BDOSXS, BDOSXM, BDOSXL.
      🔎 **FOUND (2026-12-20):** the DEVNX / DEVNX2 / DEVNX4 / DEVNX5 bytes ($02 on the CF-3300, $2B ours) are a gap
        in OUR disk ROM, shown up by zerobas-dos's disk layout: a device FCB's +25 is not the constant $2B we write
        but the directory index where the disk ROM's last search stopped, carried between calls (DLOC.COM,
        evidence/DLOC_run.out): the found entry (FOPEN, SFIRST, SNEXT), the new one (FMAKE), the first $00 entry on a
        miss and after FDEL; FCLOSE and a device open leave it. $2B was DEVNX.COM's own index on the Microsoft test
        disk. The CF-3300 keeps it at $F2B8, which is our FAT_SECPERCLUS: placing our one byte is 🙋 Joost's.
        Not yet measured: FREN, FSIZE, BASIC's searches, a root with no $00 entry.
      ✅ **FIXED (2026-12-20, Joost's option 1):** $F2B8 is DIR_LAST, the carried index, in the CF-3300's cell; sectors
        per cluster has no cell of its own any more: it is read from the DPB's cluster mask, as on the CF-3300 (the
        reference keeps it nowhere else). The CF-3300 keeps no mount flag (evidence/MSTATE_cf.out: $E594 and the DPB
        unchanged across mounts; $F2B8 = $FF after a failed mount or an empty drive), and drive B reads no FAT after a
        swap away and back (evidence/RDBLKB_cf.out), so the remount test is: A, its image not valid; B, DIR_LAST $FF.
        DLOC is byte-identical on both disk layouts and gates in the BDOS suite (55/55 on REPACK and NOBASIC). On
        zerobas-dos's disk DEVNX, DEVNX2, DEVNX4 and DEVNX5 now agree: 50/55, left BDOSX, BDOSXS, BDOSXM, BDOSXL
        and LOWSTK (zerobas-dos installs its own $0038 handler, so the row never reaches its anchor there).
      ✅ **BDOSX FIXED (2026-12-20):** the CF-3300's SETRND keeps A as it came in, leaves $F306 set, and exits BC 2,
        DE 0, HL 1, F 0 (evidence/SETRND_exit.out); ours cleared $F306 and set A = L = $25, which was Microsoft's
        dispatcher A seen through its "$F306 still set: HL := B, A" rule. 51/55 on zerobas-dos's disk; left BDOSXS,
        BDOSXM, BDOSXL (and LOWSTK, which cannot run there).
      ✅ **BDOSXL + BDOSXM FIXED (2026-12-20):** output through $5454 is raw on the CF-3300 (the column at $F237 left
        alone) whatever C and $F306 hold (evidence/C54_run.out: the program calls $5454 through CALSLT with each mix);
        ours took it as DIRIO's only when the caller's return address was Microsoft's dispatcher ($D88A). 54/56 on
        zerobas-dos's disk; left BDOSXS (and LOWSTK, which cannot run there).
      🔎 **BDOSXS FOUND (2026-12-20, evidence/XSWAP_cf.out@a5bdd1314):** a CF-3300 quirk, not a DOS difference. The program calls
        DSKCHG itself after the swap (B = 0 back, "unknown"); the CF-3300's kernel DSKCHG at the next SFIRST then says
        unchanged, and the search starts in root sector 7 still buffered from the OLD disk (no read of it). On
        Microsoft's disk that sector is full, so sectors 8 and 9 come from the new disk, where SWAPPED.TXT lies: both
        agree by luck. On zerobas-dos's disk SWAPPED.TXT is in sector 7: the CF-3300 does not find it, ours does.
        Without the program's DSKCHG calls both machines agree byte for byte. Ours is the more correct (the new
        disk's directory); matching means keeping a stale directory sector across a program's DSKCHG. 🙋 Joost.
      ✅ **CLOSED (2026-12-20):** BDOSXS kept as ours (Joost): its 18 bytes are excused on zerobas-dos's disk only, each
        pinned to ours (ZDOS_ALLOWLIST in disk_bdos_acceptance); LOWSTK is skipped there (ZDOS_SKIP). The suite is
        recorded on zerobas-dos's disk (tests/recorded/zerobas-dos-bdos.json, 55/55, 2 skipped) and is the sixth suite
        of `make zerobas-dos-acceptance`, replayed in CI. The recorded layer now keeps a launch's printer log
        (OmsxRun.side_outs) and writes a replay back into a read-only image. zerobas-dos told (inbox note
        2026-12-20-bdos-rows-agree-and-setrnd-a). Filed: D-DPBFATPTR (the DPB's +19/+20).
      ➡️ **NEXT (1.0.1):** on zerobas-dos's disk, gate DE as the FCB + 37 and leave IX / IY / F out after FCB
        functions (a ZEROBAS_DOS_DISK-aware excuse in disk_bdos_acceptance), then read each row still left: one that
        differs in A or in memory the program owns is ours or theirs to find. When all agree, record and add
        bdos-cfhost-acceptance to zerobas-dos-acceptance.
      ➡️ **EARLIER NEXT:** when zerobas-dos answers, re-run on its new release (`make zerobas-dos-disk` after the pin
        moves). Rows that agree: record them and add bdos-cfhost-acceptance to zerobas-dos-acceptance. A row that
        still differs with zerobas-dos matching Microsoft is ours.
