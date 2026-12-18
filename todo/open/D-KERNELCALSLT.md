- [ ] **D-KERNELCALSLT — The CF-3300 kernel reaches DSKCHG / DSKIO through page-0 CALSLT; ours calls them directly**
      (Split from D-DOSDEFACTO (5b) at its close, 2026-12-18.)
      🎚️ TIER 6 — only a program that hooks page 0's CALSLT under MSX-DOS can see it; no file or screen differs.
      ⛔ **BLOCKED** — Joost ruled 2026-12-18: leave it filed; not picked until he says otherwise.
      📏 Measured ([PG0SVC_run.out](../../evidence/PG0SVC_run.out), breakpoints on page 0's services only): in FOPEN,
        RDSEQ, SFIRST and ALLOC the CF-3300's kernel calls DSKCHG ($4013) and DSKIO ($4010) through page-0 CALSLT
        (IY = the disk ROM's slot, returning to $607B); ours calls its driver directly.
      ➡️ If taken up: our $4010 entry drops the FAT image on a write (an outside caller's), so the kernel's own calls
        through it would need telling apart (a flag, or a second entry); it costs ROM bytes and an inter-slot call
        per transfer.
