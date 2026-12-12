- [x] **D-STAGEHOKVLD — HOKVLD bit 0: find whose job it is; if the main BIOS's, stage it in zerobas for C-BIOS**
      🎚️ TIER 6 — every edge (filed 2026-12-12). ~5 B of disk ROM; low priority.
      🤖 **AUTONOMOUS** — a work-area measurement, then either the staging or closing the item.
      INIT's set_ramad (disk/init.asm) sets HOKVLD bit 0 (EXTBIO valid), which both references read 1 from the Disk
      BASIC prompt on (scratchpad/strout_run.out). Unmeasured: who sets it there. Measure on a diskless VG-8020 boot
      (work-area read only). Set without a disk ROM: the main BIOS's job -- stage it in the repack main ROM, C-BIOS
      inbox item, and the disk ROM drops the store once the pinned stock C-BIOS has it (as D-STAGEERAFNK). Clear
      without one: it belongs in the disk ROM; close this.
      ✅ **CLOSED 2026-12-12: the disk ROM's job** ([`AE_hokvld_owner.out`](../../scratchpad/AE_hokvld_owner.out)): a diskless
        VG-8020 leaves $FB20 0; with the NMS 1200, and on the CF-3300, it is set to 1 from page 1 in the disk ROM's slot.
        The store stays in set_ramad.
