- [ ] **D-NOBASICSTART — C-BIOS without BASIC crashes after the disk ROM's date question**
      🎚️ TIER 3 (filed 2026-12-22, seen while testing the BLT disk calls).
      🤖 **AUTONOMOUS** — a disk ROM fix; the disk ROM is the hard budget, so measure the room first.
      With no disk that starts, the disk ROM asks the date, and RETURN then crashes a zerobas_CBIOS_*_DISK machine: RAM reads $FF,
      or the machine starts over ([`AE_xhookorder.out`](../../evidence/AE_xhookorder.out), the last three machines). Cause: hrunc_tail
      (disk/kernel-errtext.asm) always enters BASIC through its fixed addresses, and there is none. Wanted: with no BASIC, H.RUNC
      returns, so that C-BIOS shows its "no cartridge" message.
      Open: how the disk ROM can tell that there is no BASIC.
      Seen with it: the question comes on the MSX2 and MSX2+ builds too. The three MSX2 references never ask, and give the clock
      chip's date (docs/bdos/SYSTEM.md, "With a clock chip"). Our disk ROM does not use the clock chip.
