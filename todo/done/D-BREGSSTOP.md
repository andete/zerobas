- [x] **D-BREGSSTOP — Under Microsoft's MSXDOS.SYS on a C-BIOS host a program's FCB run never returns**
      🎚️ TIER 1 — an MSX-DOS program stops the machine: "ERROR:SYNTAX" (no-BASIC C-BIOS) or a reboot (our REPACK).
      ✅ **FIXED** 2026-12-20 — the disk ROM's $0038 handler runs on its own stack.
      (Filed 2026-12-20, reported by zerobas-dos with its 1.0.1 answer: its BREGS 1 on C-BIOS 0.35.)

      📍 **REPRODUCED** on this tree's disk ROM, CBIOS2_CUR_MSX1_EU_NOBASIC_DISK and C-BIOS_MSX1_EU_REPACK_DISK, with
        Microsoft's MSX-DOS 1.03 + COMMAND 1.11: zerobas-dos's bregs.asm, BREGS 1, stopped while it printed the second
        RDSEQ's row. The CF-3300 finished it; zerobas-dos's MSXDOS.SYS installs its own $0038 handler and finished too.
      🔎 **CAUSE (ours):** the handler page 0's $0038 jumps to, at $DDAE, is the disk ROM's own copy
        (int_h_hiram_tmpl; the vector is written by the disk ROM on both machines). It pushed onto the interrupted
        stack, paged the main BIOS into page 0 and called KEYINT. BREGS keeps its stack at $05xx, so the first
        interrupt that arrived while BREGS ran its own code (10.74 s; the CF-3300 took two such, at 17.69 s and
        21.64 s, without harm) lost its return address with page 0. A stack in page 1 fails the same way: H.TIMI
        pages the disk ROM in there. The 48-byte private stack the comments described had no code using it any more.
      🔧 **FIX:** the handler saves SP and runs on its own stack, top at $DDAE growing down into the $4030 work area:
        where both references write during MSX-DOS (docs/ram-atlas.md: $DD62-$DDAD, main ROM, disk ROM and RAM
        writers) and no machine writes $DCB5-$DD61 below. Measured depth on ours: down to $DD62, the same 76 bytes the
        CF-3300 reaches. 48 bytes was too small (KEYINT + H.TIMI's RST 30 overran it into PG_SV_A8).
      🧪 **GATE:** LOWSTK in disk_bdos_acceptance.py (probes/disk/lowstk.asm): stacks in page 0, 1 and 2, 20 interrupts
        each in the program's code. Old handler: ours never reaches the anchor (FAIL); fixed: 0-byte diff vs the
        CF-3300 (evidence/LOWSTK_fix.out@a5bdd1314). It needs Microsoft's MSXDOS.SYS (zerobas-dos uses its own handler), so it
        runs in the local bdos suites, not in CI.
      📝 **CORRECTION:** an earlier draft of this item said H.KEYI is five NOPs on the CF-3300: wrong, it is five RETs
        on both (filled at 0.64 s there).
