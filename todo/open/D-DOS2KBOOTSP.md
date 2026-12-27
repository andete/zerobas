- [ ] **D-DOS2KBOOTSP — `disk.rom` enters a boot sector on another stack than the references**
      🎚️ TIER 2 — a disk with a boot sector of its own that loads to high memory can overwrite our stack where it leaves theirs alone.
      🤖 **AUTONOMOUS** — measured with the disk "ours" of evidence/dos2k_boot_probe.py, the registers at our own boot sector: every reference has
      `SP` = $C1FC at $C01E with carry clear and $C1FE with carry set (CF-3300, NMS 8250, HB-F700P, FS-A1WSX, both turbo Rs in DOS 1 mode).
      `disk.rom` leaves the stack where it was at the start: $F07C and $F076. Our DOS 2 kernel has it right (disk2/boot.asm).
      `disk.rom` has little room for it.
