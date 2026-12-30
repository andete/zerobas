- [ ] **D-BIOSRAMSLOT — MSX-DOS does not start where the BIOS and the RAM are in one expanded slot**
      🎚️ TIER 3 — reason: a few real machines (BIOS in 0-0, RAM in 0-2) with this disk ROM in a cartridge; Disk BASIC works there, and no C-BIOS machine is laid out so.
      🤖 **AUTONOMOUS** — the cause is known; the fix needs about 30 bytes in a disk ROM that has 7 left.
      Measured with an MSX1 machine file of our own ROMs, slot 0 expanded, the BIOS in 0-0 and 64 KB in 0-2, and the disk ROM in slot 1: the disk's boot code opens MSXDOS.SYS, and after that first call page 0 is the BIOS. MSX-DOS never runs, BASIC starts, and `CALL SYSTEM` gives `Illegal function call`.
      Cause: `br_mainin` ([disk/runtime.asm](../../disk/runtime.asm)) switches page 0's subslot when the BIOS shares page 3's primary slot, but `br_back` and the interrupt handler put only the primary slot back. `page0_ram_out` ([disk/kernel-date.asm](../../disk/kernel-date.asm)) has to put the BIOS's subslot back there too.
      A way: when `install_dos_env` finds both in one primary slot, it changes the two ways back in the RAM copy to go through `br_p0in` with `RAMAD0`; other machines keep today's code.
