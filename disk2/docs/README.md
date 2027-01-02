<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The DOS 2 ROM

A clean-room MSX-DOS 2 kernel in a ROM of its own, without a floppy driver. It starts, also beside the disk ROM of a machine and
with that ROM's drives, sets up the memory mapper support, and does the calls on files, directories, drives and devices. It starts MSXDOS2.SYS from a disk, or MSX-DOS 1, and has Disk BASIC 2. The plan: [dos2-kernel-plan.md](../../docs/archive/dos2-kernel-plan.md).

| Page | What |
|---|---|
| [versions.md](versions.md) | the two ROMs: 2.20 for the cartridge, 2.31 for the turbo R |
| [start.md](start.md) | how the ROM starts, and what lies where in memory |
| [mapper-support.md](mapper-support.md) | EXTBIO device 4 and the 16 mapper routines |
| [files.md](files.md) | drives, files and directories; what happens when the disk is changed |
| [fcb.md](fcb.md) | the calls with a file control block |
| [drives.md](drives.md) | formatting, the RAM disk, drive letters, the "Insert disk" prompt, sector buffers |
| [msx-dos.md](msx-dos.md) | how MSX-DOS 2 starts, what the kernel offers MSXDOS2.SYS, and MSX-DOS 1 on this kernel |
| [disk-basic.md](disk-basic.md) | Disk BASIC 2: its statements, its start, the way to MSX-DOS and back |
| [console.md](console.md) | the character functions, the line editor, processes, the environment, error texts |
| [device-handles.md](device-handles.md) | function calls 43h-4Ch and 52h-56h on CON, NUL, AUX and PRN |

## Building and testing

`make dos2` builds `build/dos2.rom`, the cartridge, and `build/dos2_msxtr.rom`, the turbo R's, 64 KB each. `make dos2-check` compares the first with the recorded answers of kernel 2.20, `make
dos2-check-tr` the second with those of 2.31. In openMSX: `-cart build/dos2.rom -romtype MSXDOS2`.

## Sources

- The MSX-DOS 2.20 Function Specification and Program Interface Specification, the System Specification 2.00, the MSX2 Technical Handbook.
- Measurements of kernels 2.20, 2.30 and 2.31 from outside: what calls return, published cells, mapper ports. The recordings are `evidence/dos2k_*.out`.
- No source or disassembly of any DOS 2 kernel, of COMMAND2 or of Nextor was used: [allowed-sources.md](../../docs/allowed-sources.md).
