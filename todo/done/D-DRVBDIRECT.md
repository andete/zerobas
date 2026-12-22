- [x] **D-DRVBDIRECT — A direct DSKIO / DSKCHG on drive B asks for the disk swap on the references, not here**
      🎚️ TIER 3 — common errors: on a one-drive machine a program that copies A: to B: by sector (PHYDIO / DSKIO) would write on the source disk.
      🤖 **AUTONOMOUS** — both references agree; the room in the disk ROM is found first.
      📏 2026-12-22 ([`xdrvb.asm`](../../probes/bios/spec/xdrvb.asm), [`AE_xdrvb.out`](../../evidence/AE_xdrvb.out)): after a use of drive A, DSKIO with A = 1
        waits for a key (H.CHGE) on the CF-3300 and on the NMS 1200; ours reads drive A's disk at once and answers success. DSKCHG with
        A = 1 then A = 0 waits on the CF-3300 too (one-off run). The same drive again does not wait. Our swap prompt sits in the BDOS
        (disk/kernel.asm, D-DOSDRVB), so only BDOS callers get it.
      ➡️ Measure what is printed and which published routine prints it, then see whether ONE prompt in the driver serves the BDOS too:
        that may take less room than today's.
      ✅ **FIXED 2026-12-22** ([`phydrv.out`](../../evidence/phydrv.out), [`AE_fmtkeys2.out`](../../evidence/AE_fmtkeys2.out); CF-3300, NMS 1200, ours): ONE prompt (dsel_bdos)
        serves BASIC, MSX-DOS, FORMAT, DSKIO and DSKCHG, where there were three copies; the ROM has 109 B free, 100 before. Found on
        the way and fixed with it: FORMAT of A: after a use of B: formatted without asking for A:; `1` + RETURN at CALL FORMAT's menu
        started the format; a key typed before the swap prompt answered it (key_fresh: the held key, else KILBUF and wait); DSKCHG's
        "unchanged" returns the drive in A. The letter: called directly the references print a wrong one (C:, or A: for B:), through
        PHYDIO the right one; ours is always the right one.
