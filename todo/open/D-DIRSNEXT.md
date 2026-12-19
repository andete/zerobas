- [ ] **D-DIRSNEXT — SNEXT reads the root sector at every call: MSX-DOS DIR re-reads per entry**
      🎚️ TIER 3 — speed (DIR, and any SFIRST / SNEXT loop: one disk revolution per entry found).
      🤖 **AUTONOMOUS** — measure the references first, then a design from what they do.
      (Filed 2026-12-19, found while closing D-DIRKEEP.)

      📍 **WHY OURS RE-READS:** dsm_p1_pre (disk/kernel-console.asm) builds each found FCB in the other half of
        FAT_MBUF, so dsm_p1_post drops the held-sector tag (DIR_TAG) and snext_body clears FAT_DIRSEC: the next
        SNEXT reads its sector again. D-DIRKEEP's hold therefore does not reach DIR.
      🔮 **UNMEASURED:** that the references read each root sector once per DIR (their tag would hold across SNEXT
        calls, as it holds across CLOSE / FILES / KILL in evidence/AE_dirtag.out).
      ➡️ NEXT: log the FDC commands of `DIR` on a disk with a two-sector root (the CF-3300, the VG-8020 + NMS 1200,
        ours; the MSX-DOS boot disk is local only, so the run file holds the FDC lines, no listing). If the
        references read once: move the found-FCB scratch out of FAT_MBUF (a place they use: measure, RAM is
        Joost's call) or build it straight in the DTA when that is not in page 1, then keep the tag.
