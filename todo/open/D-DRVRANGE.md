- [ ] **D-DRVRANGE — A drive number past B: DSKIO / DSKCHG and ALLOC answer for drive A; the references refuse**
      🎚️ TIER 6 — every error: only a program that names a drive the machine does not have.
      🤖 **AUTONOMOUS** — both references agree.
      📏 2026-12-22 ([`xdrvb.asm`](../../probes/bios/spec/xdrvb.asm), [`AE_xdrvb.out`](../../evidence/AE_xdrvb.out)): DSKIO and DSKCHG with A = 2: A $0C, Cy set, B 1 on
        the CF-3300 and the NMS 1200, nothing read; ours uses drive A. ALLOC (E = 3, $FF): A $FF there, drive A's figures here.
        SELDSK with E 2 / $FF and GETDPB with A 1 / 2 give the same result on all three.
