- [x] **D-GETDPBMEDIA — GETDPB gives other values back in A, C and HL than the reference**
      🎚️ TIER 6 — every edge (filed 2026-11-22; the block itself is the reference's since 2026-12-27).
      🤖 **AUTONOMOUS** — docs/disk/GETDPB.md R-GD-REGS (evidence/XDENT1_run1.out, XDENT2_run1.out): the
      VG-8020 + NMS 1200's GETDPB ($4016) returns A = 2 x (B - $F8), BC 0, DE = HL + 19. A and HL are working values
      that differ between the reference interfaces. disk.rom has no bytes left in that region.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
