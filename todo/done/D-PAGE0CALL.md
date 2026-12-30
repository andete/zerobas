- [x] **D-PAGE0CALL — a call to page 1 or 2 from BASIC with RAM in page 0 jumps into BASIC's file blocks**
      🎚️ TIER 2 — reason: a program on a disk stops at its title.
      🤖 **AUTONOMOUS** — found by the menu disks ([D-MENUDISKS](../open/D-MENUDISKS.md)).
      A loaded program puts RAM into pages 0 and 1 and resets the disk through `$F37D`. The routine that keeps page 0 as RAM during such a call lies behind `$DE90`, where BASIC's file blocks overwrite it. The VG-8020 gets through; five other originals hang.
      ✅ **CLOSED 2026-12-30**: when BASIC starts, such a call is sent through the BIOS's `CALSLT` (one opcode changed in the block, no new RAM). The program starts on all our machines. Page 0 is the BIOS during the call, a listed difference; the routine that keeps it RAM does not fit below `$DE90`. Check: `make page0basic-acceptance`.
