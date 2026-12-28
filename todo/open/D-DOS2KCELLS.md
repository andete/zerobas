- [ ] **D-DOS2KCELLS — check every RAM cell of both disk ROMs against where the references keep the same thing**
      🎚️ TIER 4 — RAM usage: a program that reads or writes a reference's cell finds something else in ours.
      🤖 **AUTONOMOUS** — what is left is point 4 under LEFT. The list is made, dos2.rom is done, and so are nine cells of disk.rom. Joost, 2026-12-27: "have another look if we use any other made-up ram locations for our disk roms". The rule: only
      measured RAM locations, the same as the references'. Follow the list of D-OWNCELLS, which did this for BASIC.
      What to go through: disk/equates.inc and disk/disk.asm (disk.rom), disk2/equates.inc and the memory between $E61A and $F1C9 (dos2.rom).
      Per cell: what we keep in it, where the references keep the same thing and the run in evidence/ that shows it, and one of
        - the same place: done;
        - another place that is measured: move ours there;
        - the reference has it nowhere, or keeps it on the stack or in a register: do the same, or free the cell;
        - can't be measured, or the references differ: a question for Joost, with what was tried.
      Done when the list is in evidence/ and no cell is left without a run or a decision.
      📏 **THE LIST (2026-12-27):** [diskcells_list.md](../../evidence/diskcells_list.md), measured with [doscells.py](../../probes/dos2/doscells.py). Repaired at once: `gate` in disk.rom changed `$F313`,
      the published version cell, for a moment to look at it; it only reads it now.
      ➡️ LEFT, disk.rom (a few bytes free):
        1. ✅ done (2026-12-27): the nine cells the references had elsewhere are where they have them, with their values
           ([doscells_ours.out](../../evidence/doscells_ours.out)). VERIFY (`$F30D`) and DSKCHG's clock (`$F1C0`) had moved before, with Joost's approval.
        2. cells the references do not have. The disk's layout is ✅ done (2026-12-28): it is read from the drive's parameter block, and so is the media ID when a transfer gets none.
           That repaired damage to B: with disks of two formats in two drives ([twoformats_probe.py](../../evidence/twoformats_probe.py)). The transfer in progress (`$F314`-`$F31A`, `$F2F0`-`$F2F2`) is ✅ done (2026-12-28): a frame on the stack.
        3. ✅ done (2026-12-28, with Joost's word): which addresses each call writes on six originals ([doscells_writes.out](../../evidence/doscells_writes.out)), addresses only.
           The originals never write `$F31D`-`$F322` in these calls, and `$F2C5`-`$F2DB` only in `NAME`. `$F2EA` and `$F2E4` had no user in ours and are free.
        4. the originals have no such cells either, so ours should do without, as far as the disk ROM's room allows:
           ✅ the file's first cluster and size (`$F31D`-`$F322`, and the first cluster once more in `$F2CF`), done 2026-12-28: they are in the FCB and the directory entry;
           ✅ the cluster being written and the sector in it (`$F2CD`, `$F2D1`), done 2026-12-28: they are where the originals have them, `$F2EC` and `$F2DD`.
              The place of the directory entry is worked out when a file is closed, no longer at every write;
           ✅ five cells in the parameters of a `DEF FN` call (`$F771`, `$F772`, `$F7A3`-`$F7A7`), done 2026-12-28: the character to print stays in `E`, the slots to go back to
              and the line editor's buffer are on the stack, the length of the old line is read from that buffer, and the interrupted program's stack pointer is the first word of the interrupt's own stack;
           ✅ the record size of a block read and of a block write is one cell (`$F2CD`; `$F2C8` is free), done 2026-12-28;
           ✅ whether a block write has a position yet (`$F2CA`), done 2026-12-28: `$FFFF` in the cell of the sector in the file says it;
           ✅ the place of a new directory entry (`$F2D8`-`$F2DB`, four bytes), done 2026-12-28: the first free entry's number is in `$F2FE`, as in the originals
              ([dirfull.out](../../evidence/dirfull.out): a full directory, freed places and files made again, the same on six originals and ours);
           ➡️ the rest of the block functions' work in `$F2C5`-`$F2DB`.
              Next `$F2CB`, the directory sector a search is in: let `fat_find` walk by the entry's number in `$F2B8` (`fr_entry`, as `dirscan_match` does); the sector is
              the directory's first plus that number / 16. ⚠️ Not from `$F245`: a drive of another disk ROM clears it after every transfer, and a deletion or a rename would
              write to a wrong sector. A search that runs off a full directory must leave `$F2B8` as it was. Check with `evidence/dirfull.bas` and a two-ROM machine.
      ✅ dos2.rom (2026-12-27): `$F230`-`$F237` are free. Joost allowed a log of the addresses 2.20 writes in `$F1C9`-`$F37F` ([dos2k_writes_220.out](../../evidence/dos2k_writes_220.out)): after its INIT it
        never writes those eight. What we had there follows from `$F34D` or is in the kernel's own memory. `$F200`-`$F20B` between INIT and the first H.RUNC stay ours, approved by Joost (2026-12-27): the addresses do not tell where 2.20 has them.
