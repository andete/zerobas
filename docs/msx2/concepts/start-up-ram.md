<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# RAM across a soft reset

A program can start the machine again with `JP $0000` and find its own data in RAM afterwards. This page says which RAM
the start-up changes before the first cartridge's INIT runs.

Measured by [xramkeep.asm](../../../probes/bios/spec/xramkeep.asm): a cartridge fills $8000-$F37F with a pattern, jumps to
$0000 and compares at its next INIT, in steps of 16 bytes
([evidence/AE_xramkeep_msx2.out](../../../evidence/AE_xramkeep_msx2.out), decoded by
[xramkeep_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xramkeep_decode.py)).

| machine | changed |
|---|---|
| NMS 8250, HB-F900 | $8000-$800F, $F030-$F09F, $F160-$F17F, $F270-$F27F, $F360-$F37F |
| FS-A1WSX | the same, but $F040-$F09F |
| CF-3300, VG-8020 (MSX1) | the same, but $F060-$F09F |

- **$8010-$F02F is kept** on all five. The stack is just below $F08E at INIT.
- RAM from $F380 up is the work area, which the start-up sets; it was not compared.
- Pages 0 and 1, the other memory mapper segments and a hardware reset were not measured.

## C-BIOS

C-BIOS keeps $8010-$F02F too (MSX1, with zerobas's BASIC: $EF90-$EF9F changes as well). It also changes $F300-$F35F, and on
MSX2 and MSX2+ it leaves $8000-$800F alone. The MSX2 and MSX2+ start-up logo is unpacked at $C000-$EA7F; what was there
waits in VRAM $08000-$0AA7F and is put back. So VRAM page 1 of SCREEN 5 does not survive the logo.
