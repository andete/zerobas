- [ ] **D-DOS2KCELLS — check every RAM cell of both disk ROMs against where the references keep the same thing**
      🎚️ TIER 4 — RAM usage: a program that reads or writes a reference's cell finds something else in ours.
      🙋 **NEEDS-JOOST** — may points 2 and 3 under LEFT wait until after the BASIC release? The list is made, dos2.rom is done, and so are nine cells of disk.rom. Joost, 2026-12-27: "have another look if we use any other made-up ram locations for our disk roms". The rule: only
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
        1. ✅ done (2026-12-27): the nine cells the references had elsewhere are where they have them, with their values
           ([doscells_ours.out](../../evidence/doscells_ours.out)). VERIFY (`$F30D`) and DSKCHG's clock (`$F1C0`) had moved before, with Joost's approval.
        2. cells the references do not have: the transfer in progress (`$F314`-`$F31A`) and the disk's layout (`$F2F7`-`$F2F8`, `$F2FB`-`$F303`). These need room: a cell takes 3 bytes of code
           to read, the parameter block or the stack more, at every place that uses one, and disk.rom has a few bytes left in all. On the references these addresses are the
           kernel's own scratch cells; no program is known that reads them.
        3. the cells not found: they would have to be read in the middle of a call. On a machine with a maker's disk ROM that needs Joost's word first.
      ✅ dos2.rom (2026-12-27): `$F230`-`$F237` are free. Joost allowed a log of the addresses 2.20 writes in `$F1C9`-`$F37F` ([dos2k_writes_220.out](../../evidence/dos2k_writes_220.out)): after its INIT it
        never writes those eight. What we had there follows from `$F34D` or is in the kernel's own memory. `$F200`-`$F20B` between INIT and the first H.RUNC stay ours, approved by Joost (2026-12-27): the addresses do not tell where 2.20 has them.
