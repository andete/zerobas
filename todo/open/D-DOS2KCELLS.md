- [ ] **D-DOS2KCELLS — check every RAM cell of both disk ROMs against where the references keep the same thing**
      🎚️ TIER 4 — RAM usage: a program that reads or writes a reference's cell finds something else in ours.
      🤖 **AUTONOMOUS** — the list is made and dos2.rom is done; disk.rom's moves are under LEFT. Joost, 2026-12-27: "have another look if we use any other made-up ram locations for our disk roms". The rule: only
      measured RAM locations, the same as the references'. Follow the list of D-OWNCELLS, which did this for BASIC.
      What to go through: disk/equates.inc and disk/disk.asm (disk.rom), disk2/equates.inc and the memory between $E61A and $F1C9 (dos2.rom).
      Per cell: what we keep in it, where the references keep the same thing and the run in evidence/ that shows it, and one of
        - the same place: done;
        - another place that is measured: move ours there;
        - the reference has it nowhere, or keeps it on the stack or in a register: do the same, or free the cell;
        - can't be measured, or the references differ: a question for Joost, with what was tried.
      $F2F0 (the disk's media byte) is approved.
      Done when the list is in evidence/ and no cell is left without a run or a decision.
      📏 **THE LIST (2026-12-27):** [diskcells_list.md](../../evidence/diskcells_list.md), measured with [doscells.py](../../probes/dos2/doscells.py). Repaired at once: `gate` in disk.rom changed `$F313`,
      the published version cell, for a moment to look at it; it only reads it now.
      ➡️ LEFT, disk.rom (a few bytes free):
        1. nine cells the references have elsewhere: move ours there. They matter during a call only. ✅ VERIFY (`$F30D`) and DSKCHG's clock (`$F1C0`), which last from one call to the next, moved on 2026-12-27 with
           Joost's approval; [doscells_ours.out](../../evidence/doscells_ours.out) has the same values and the same answers as the CF-3300's.
        2. cells the references do not have: the transfer in progress (`$F314`-`$F31A`) and the disk's layout (`$F2B9`-`$F2C3`). These need room.
        3. the cells not found: measure in the middle of a call.
      ✅ dos2.rom (2026-12-27): `$F230`-`$F237` are free. Joost allowed a log of the addresses 2.20 writes in `$F1C9`-`$F37F` ([dos2k_writes_220.out](../../evidence/dos2k_writes_220.out)): after its INIT it
        never writes those eight. What we had there follows from `$F34D` or is in the kernel's own memory. `$F200`-`$F20B` between INIT and the first H.RUNC stay ours, approved by Joost (2026-12-27): the addresses do not tell where 2.20 has them.
