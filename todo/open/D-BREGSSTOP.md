- [ ] **D-BREGSSTOP — Under Microsoft's MSXDOS.SYS on a C-BIOS host a program's FCB run never returns**
      🎚️ TIER 1 — an MSX-DOS program stops the machine: "ERROR:SYNTAX" (no-BASIC C-BIOS) or a reboot (our REPACK).
      🔭 **SCOUT-THEN-ASK** — the trigger is narrowed; the cause needs a clean-room way to see why the interrupt path
        differs, and Joost's call on how far a trace may follow it.
      (Filed 2026-12-20, reported by zerobas-dos with its 1.0.1 answer: its BREGS 1 on C-BIOS 0.35.)

      📍 **REPRODUCED** on this tree's disk ROM, CBIOS2_CUR_MSX1_EU_NOBASIC_DISK and C-BIOS_MSX1_EU_REPACK_DISK, with
        Microsoft's MSX-DOS 1.03 + COMMAND 1.11: zerobas-dos's bregs.asm, BREGS 1 (FDEL, FMAKE, WRSEQ x2, FCLOSE,
        FOPEN, RDSEQ x2, ...) stops while it prints the second RDSEQ's row. The same program finishes on the CF-3300
        with Microsoft's files, and on our host with zerobas-dos's MSXDOS.SYS. The program keeps its own stack in
        page 0 ($05xx).
      📏 **SEEN (writes, slots, stack contents):** at the stop an interrupt arrives while the program runs its own
        code, page 0 on RAM; code in page-3 RAM then writes $FC to port A8 (page 0 to the main ROM) with SP still at
        $05Dx, so the return reads the main ROM's bytes and the machine runs into empty RAM. On the CF-3300 no write
        to A8 happens at all while SP < $4000. Both machines' $0038 vector in page-0 RAM is the same; H.KEYI is
        five NOPs ($00) on the CF-3300 and five RETs ($C9) on ours; H.TIMI calls each disk ROM through RST 30.
        IFF after BDOS calls is EI on both, and a page-0 stack with console output alone does not stop ours.
      ➡️ **NEXT:** find which state the disk sequence leaves that makes the interrupt path switch page 0 on ours and
        not on the CF-3300: compare work-area RAM and hooks before and after each call of BREGS 1, both machines.
