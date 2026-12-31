- [x] **D-PRTTAB — CTRL+P in MSX-DOS sends the printer a TAB; the originals send spaces**
      🎚️ TIER 4 — `TYPE` with CTRL+P on: columns come out wrong on a printer that has no tabs or others.
      🤖 **AUTONOMOUS** —
      `TYPE X.TXT` with the printer echo on, a line `AB`, TAB, `x`: five originals (CF-3300, VG-8020 with HBD-F1, NMS 8250, HB-F700P, FS-A1WSX) print six spaces for the TAB, up to the next multiple of 8 of CONOUT's count, as on the screen. Ours prints the TAB itself. A file copied to PRN keeps its TABs on all of them.
      ✅ **CLOSED 2026-12-31**: the echo stands in the loop that writes the spaces (`conout_echo`, disk/runtime.asm). Checked by the MSX-DOS row of evidence/kanjiprint_probe.out.
