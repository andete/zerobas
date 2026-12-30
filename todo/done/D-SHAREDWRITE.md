- [x] **D-SHAREDWRITE — Disk BASIC hangs on writing a file where the BIOS and the RAM are in one expanded slot**
      🎚️ TIER 3 — a few real machines (BIOS in 0-0, RAM in 0-2) with this disk ROM in a cartridge: `SAVE` and `CLOSE` hang the machine; reading works, and so does all of MSX-DOS.
      🤖 **AUTONOMOUS** — the cause is known; about 25 bytes in a disk ROM that has 3 left.
      WHAT: `P1_BLIT` ([disk/driver.asm](../../disk/driver.asm)) puts the RAM into page 1 for a copy and then this ROM back. ENASLT leaves slot 0's subslot for page 1 on the RAM's, so
      BASIC is gone from page 1 when the hook returns. Seen in SLTTBL: `$A0` before, `$A8` after.
      TO DO: with BASIC running, slot 0's subslot for page 1 back to 0 after `P1_BLIT` and after the transfer block `xb_ram`; then add `SAVE` to probes/disk/sharedslot_probe.py.
      ✅ **CLOSED 2026-12-30**: `p1_copy` ([disk/kernel-chanout.asm](../../disk/kernel-chanout.asm)) copies directly when both places are at `$8000` or higher, as all of BASIC's are; page 1 is switched only for a buffer that lies there. `SAVE`, `CLOSE`, `PUT`, `COPY` and `BSAVE` are in [probes/disk/sharedslot_probe.py](../../probes/disk/sharedslot_probe.py).
