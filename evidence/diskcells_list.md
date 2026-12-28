<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The RAM cells of both disk ROMs, against the references (D-DOS2KCELLS)

The question per cell: do the references keep the same thing in the same place? Measured with [doscells.py](../probes/dos2/doscells.py): our own program makes
calls with numbers that are easy to recognise, and the data cells are read after each ([doscells.out](doscells.out)). The two references, the CF-3300 and the VG-8020 with the
HBD-F1, agree on every cell of the kernel. Only the driver's cells differ, for the drives' hardware differs. Which addresses are written when: [ram-atlas.md](../docs/ram-atlas.md).

## disk.rom: the same place

| Cell | What | Run |
|---|---|---|
| `$F195`, `$F1AA` | the drives' parameter blocks | doscells |
| `$F1BF` | the motor's countdown | doscells |
| `$F1C0` | DSKCHG's countdown, 60 after a command (the CF-3300; the HBD-F1 has it elsewhere) | doscells |
| `$F1C2`-`$F1C5`, `$F1C8` | the selected drive, the two tracks, the letter, the number of drives | [twodrives_ref.out](twodrives_ref.out) |
| `$F23D` | the transfer address | doscells |
| `$F23F`-`$F242` | the data buffer: its sector, its drive, not written yet | doscells |
| `$F2B8` | the directory index | doscells |
| `$F2B9`-`$F2C3` | the name that is looked for | doscells |
| `$F2DD`, `$F2EC` | the sector in the cluster, the current cluster | doscells |
| `$F2E2` | the running transfer address | doscells |
| `$F2E8` | the number of records | doscells |
| `$F2EE`, `$F2F4` | the sector of the file, the byte position in the file | doscells |
| `$F245`, `$F246` | the directory sector in the buffer, counted from the directory's first (FFh: none), and its drive | doscells |
| `$F30B` | the entry where SFIRST or SNEXT stopped | doscells |
| `$F306` | a function runs that answers in HL | doscells |
| `$F30D` | VERIFY: E as function 2Eh got it. The CF-3300 starts with 1, the HBD-F1 with 0, ours with 0 | doscells, [dos2k_writes_220.out](dos2k_writes_220.out) |
| `$F336`, `$F338`, `$F33B`, `$F33F`, `$F341`-`$F348`, `$F34B`, `$F351`, `$F355`, `$F37D` | the published and the known ones | [work-area.md](../disk/docs/overview/work-area.md) |
| the FAT images, the directory buffer, the data buffer, the FCBs | | [work-area.md](../disk/docs/overview/work-area.md) |

## disk.rom: how these nine were recognised

Ours had them somewhere else until 2026-12-27. The same run on ours now gives the same values in the same cells ([doscells_ours.out](doscells_ours.out)).

| What | Cell | What the run shows |
|---|---|---|
| where SNEXT goes on | `$F30B` | 02 after the first match (entry 2), 0B after the second (entry 11). With 1 put there SNEXT finds entry 2 again; 1 in `$F2B8` changes nothing. `$F2FE` is something else: the free entry that FMAKE found, FFh for none |
| the current cluster | `$F2EC` | 15Ah, 139h, 19Eh |
| the sector in the cluster | `$F2DD` | record 155h: 1. After a block of several records ours is one further |
| the running transfer address | `$F2E2` | 98F6h, B0D3h: behind the last byte |
| the number of records | `$F2E8` | 21h, 25h |
| the byte position in the file | `$F2F4` | AA80h, 1F95h, 1776h |
| the sector of the file | `$F2EE` | 55h, 0Fh at a read; at a write it is one more than ours, and a block read leaves ours alone |
| the directory sector in the buffer | `$F245`, `$F246` | 1 for entry 15h, 0 for entry 2 |
| the name that is looked for | `$F2B9`-`$F2C3` | the name itself |
| the free directory entry for a new file | `$F2FE` | 16h after making a file there. After "search first" the originals have FFh; ours leaves the cell alone, its search does not look for a free entry |

## disk.rom: the references have no such cell

Ours had twenty-one bytes for two things, and has none now:

- a transfer in progress (interrupts, count, sector, address, tries, media ID): `$F314`-`$F31A`, `$F2F0`-`$F2F2`. A DSKIO of three sectors writes no cell of the kernel on either reference: it is in registers or on the stack.
  In ours it is a frame on the stack. As the second disk ROM ours no longer has to put these cells back after each call.
- the disk's layout: `$F2F7`-`$F2F8`, `$F2FB`-`$F303`. The references take it from the parameter block.

The media ID comes from the parameter block too, when the caller gives none; `$F2F0` held that of the last disk.
One set of cells for two drives was wrong: with disks of two formats and files open on both, the FAT's second copy and the files' data went to the wrong sectors of B: ([twoformats_probe.py](twoformats_probe.py)).

## disk.rom: what the originals do with the rest

Which addresses each call writes on six originals, and on ours: [doscells_writes.out](doscells_writes.out) (addresses only, no values). The five with an MSX-DOS 1 kernel
agree on every cell of ours below. The FS-A1GT has the MSX-DOS 2 kernel, with a layout of its own.

| Ours | What | On the five |
|---|---|---|
| `$F2C4` | the first byte of what is left to read | written by the calls that look for a name |
| `$F2C5`-`$F2C7`, `$F2CD`-`$F2CE` | what is left to read, the record size of a block call | written by none of these calls; in Disk BASIC only by `NAME` ([diskbasic_cells_ref.out](diskbasic_cells_ref.out)) |
| `$F2DC` | the sector in the cluster | written by the calls that look for a name |
| `$F2DE`-`$F2E1`, `$F2E6`-`$F2E7` | a block write: what is left to write, the cluster before, the clusters to keep; a block read: the records delivered, the bytes left in the record, the place in the sector | written by every read and write of a file |

So the originals have no cell for the work in `$F2C5`-`$F2DB`: nothing of theirs can be found there after a call.
`$F2EA`, `$F2E4` and `$F31D`-`$F322` are free in ours too: the file's first cluster and size are read where they are, in the FCB (+26, +16) and in the directory entry.

- `$F33D`-`$F33E`, why BASIC starts again: all six write these two in `OPEN`, `BSAVE` and `BLOAD`, and in none of the calls above. What for is not measured.
- `$F2F9`-`$F2FA`, the slots while a boot sector runs: the five write them in every read and write of a file. No boot sector was run here.
- `$EF9B`-`$F09D`, Disk BASIC's statements. The references have a sector buffer there (D-FILECELLS).
- `$FC9A`, the disk error's code (D-RTYCNTERR), and `$FD0A`, by which zerobas's BASIC tells the disk ROM that it is there.

## dos2.rom

| Cell | What | Run on 2.20 |
|---|---|---|
| `$F1C9`, `$F365`, `$F36E`, `$F371`, `$F374`, `$F355` | the text routine, the slot register, the block copy, the serial port, the parameter blocks | [dos2k_entries_220.out](dos2k_entries_220.out) |
| `$F200` | the mapper's jump table | [dos2k_map_220.out](dos2k_map_220.out) |
| `$F2E1`, `$F349`-`$F354` | the drive of the last access, the lowest address, the buffers' addresses | [dos2k_basic_220.out](dos2k_basic_220.out) |
| `$F2FD`, `$F2FE`, `$F34B` | what MSXDOS2.SYS reads | [dos2k_cells.out](dos2k_cells.out) |
| `$F300`-`$F303`, `$F323`-`$F326`, `$F340` | what MSXDOS2.SYS writes | [dos2k_vect.out](dos2k_vect.out) |
| `$F306` | as above | [dos2k_entries_220.out](dos2k_entries_220.out) |
| `$F33F`, `$F347`, `$F348` | two letters for one drive, the drives, the slot | [dos2k_slave_which.out](dos2k_slave_which.out), [dos2k_slave_nms8250_220.out](dos2k_slave_nms8250_220.out) |
| `$F346` | FFh when a boot sector gets the machine | [dos2k_bootscr.out](dos2k_bootscr.out) |
| `$E61A`, `$EA39`, `$EB63`, `$EFB2`, `$EFB4` | HIMEM, the two stacks, the variable table, the transfer address | [dos2k_map_220_zb.out](dos2k_map_220_zb.out), [dos2k_devices_220.out](dos2k_devices_220.out), [dos2k_entry.out](dos2k_entry.out) |

`$F327` and `$F32C`, the serial port's own routines, are where the CF-3300 has them; on 2.20 only the entries `$F371` and `$F374` that lead there were called.

**Repaired: `$F230`-`$F237`.** The start kept eight bytes of its own there. Kernel 2.20 fills all of `$F1C9`-`$F37F` during its INIT and never writes these eight again
([dos2k_writes_220.out](dos2k_writes_220.out)), so nothing that changes is there on 2.20. Now they are free in ours too:

- how much lower our page-3 part lies follows from `$F34D`, the address of the first transfer buffer;
- BASIC's stack pointer, its HIMEM, the slot registers, and whether BASIC or MSX-DOS runs are in the kernel's own memory above HIMEM;
- the rest is in registers and on the stack.

**A place of our own, approved by Joost (2026-12-27): `$F200`-`$F20B`**, between INIT and the first `H.RUNC` only: the earlier `H.RUNC` and `H.TIMI`, and HIMEM as INIT found it. The mapper's jump table comes over them. 2.20 writes the whole range at that
time, so the addresses do not tell where it keeps these.

The rest between `$E61A` and `$F1C9` is the kernel's own memory, on 2.20 as well. It is not published, and was not read there.
