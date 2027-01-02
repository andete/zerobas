- [x] **D-DOS2KBOOTSP — `disk.rom` enters a boot sector on another stack than the references**
      🎚️ TIER 2 — a disk with a boot sector of its own that loads to high memory can overwrite our stack where it leaves theirs alone.
      🤖 **AUTONOMOUS** — measured with the disk "ours" of probes/dos2/dos2k_boot_probe.py, the registers at our own boot sector: every reference has
      `SP` = $C1FC at $C01E with carry clear and $C1FE with carry set (CF-3300, NMS 8250, HB-F700P, FS-A1WSX, both turbo Rs in DOS 1 mode).
      `disk.rom` leaves the stack where it was at the start: $F07C and $F076. Our DOS 2 kernel has it right (disk2/boot.asm).
      `disk.rom` has little room for it.
      ✅ **CLOSED 2026-12-27**: `SP` is $C1FC at the first call and $C1FE at the second, with `A` = 0, as on four references
      ([bootsp_ref.out](../../evidence/bootsp_ref.out), [bootsp_ours.out](../../evidence/bootsp_ours.out)). The caller's stack pointer waits in `$F31B`, where DSKCHG's old clock was.
      `CALL SYSTEM` entered the boot sector twice and now once, as the references. The 145 disks of the collection run as before on MSX1 and MSX2.
