- [ ] **D-DRVBDIRECT — A direct DSKIO / DSKCHG on drive B asks for the disk swap on the references, not here**
      🎚️ TIER 3 — common errors: on a one-drive machine a program that copies A: to B: by sector (PHYDIO / DSKIO) would write on the source disk.
      🤖 **AUTONOMOUS** — both references agree; the room in the disk ROM is found first.
      📏 2026-12-22 ([`xdrvb.asm`](../../probes/bios/spec/xdrvb.asm), [`AE_xdrvb.out`](../../evidence/AE_xdrvb.out)): after a use of drive A, DSKIO with A = 1
        waits for a key (H.CHGE) on the CF-3300 and on the NMS 1200; ours reads drive A's disk at once and answers success. DSKCHG with
        A = 1 then A = 0 waits on the CF-3300 too (one-off run). The same drive again does not wait. Our swap prompt sits in the BDOS
        (disk/kernel.asm, D-DOSDRVB), so only BDOS callers get it.
      ➡️ Measure what is printed and which published routine prints it, then see whether ONE prompt in the driver serves the BDOS too:
        that may take less room than today's.
