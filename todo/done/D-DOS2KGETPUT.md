- [x] **D-DOS2KGETPUT — `disk.rom` on another BASIC than ours: PUT may act as GET, and MKS$ / MKD$ may go wrong**
      🎚️ TIER 4 — only for `disk.rom` in a machine with Microsoft's BASIC 2.0 or later. zerobas's own BASIC is not concerned.
      🤖 **AUTONOMOUS** — found while Disk BASIC 2 was made (evidence/dos2k_basic_220.out, disk2/docs/disk-basic.md); not tried
      with disk.rom. (1) At H.DGET, MS-BASIC 2.0 to 4.0 have the same value in C for GET and PUT; the high byte of the third
      word on the stack tells them apart (00h GET, 80h PUT). `ms_dget` goes by C, as MS-BASIC 1 has it, and zerobas's
      BASIC too. (2) disk/kernel-rdblk.asm calls BASIC's conversion at $2FB2 for MKS$ and MKD$ with the disk ROM in page 1;
      on BASIC 2.1 that routine needs BASIC there. To do: try both on an NMS 8250 with disk.rom, then repair, and
      complete disk/docs/hooks/H.DGET.md.
      ✅ **DONE** 2026-12-27: (1) by that word. (2) was true, on BASIC 1.0 too: MKS$(7) gave .3307, for BASIC's FRCSNG goes on in page 1 for an
      integer, and MKS$("A") gave no error. `mk_sng` and `num_chk` in disk/ do those themselves; rows `mksint`, `mkstr` and `mkistr` in
      foreignbasic-acceptance, session `convert` in probes/dos2/dos2basic.ses. In the DOS 2 ROM MKS$ of a negative integer was wrong too.
