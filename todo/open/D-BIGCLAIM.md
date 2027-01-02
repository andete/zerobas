- [ ] **D-BIGCLAIM — MSX2 and MSX2+: a cartridge that takes 512 bytes before the disk ROM starts has no drives on ours**
      🎚️ TIER 5 — reason: an extension that lowers HIMEM by more than 473 bytes in its INIT loses the disk; no such cartridge is known yet.
      🤖 **AUTONOMOUS** — a ROM change, so after the C-BIOS manual has gone out as 0.40a.
      `evidence/cartscan_probe.out`, "bytes taken": with HIMEM lowered by 512 the CF-3300 keeps its disk ROM out, as ours does (`CLAIM_NMAX`, `disk/kernel-basent.asm`); the NMS 8250, the
      HB-F700P and the FS-A1WSX start with their drives. Our limit follows the CF-3300 on all generations. The FS-A1GT is out at 200 already, ours on the turbo R is not at 512.
      First find the limits of the three MSX2 and MSX2+ machines, and look whether a cartridge of the collections takes that much. Then: what a larger limit costs, since our cells below
      `$F1C9` are in the way. The page is `docs/concepts/cartridge-start.md`.
