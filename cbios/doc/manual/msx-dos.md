# MSX-DOS 1 and 2

← [C-BIOS manual](README.md)

MSX-DOS is a system with a command line, which starts from a disk. C-BIOS has the part that is in ROM. The rest is on the system disk, and is not part of C-BIOS.

## Getting a system disk

[zerobas-dos](https://github.com/andete/zerobas-dos/releases) has free ones, as disk images that you can use at once. Original disks work too.

| You want | You need | Files on the disk |
|---|---|---|
| MSX-DOS 1 | any machine with a disk drive | `MSXDOS.SYS`, `COMMAND.COM` |
| MSX-DOS 2 | a turbo R, or an MSX2 or MSX2+ with a drive and the extension `C-BIOS_MSX-DOS2` | `MSXDOS2.SYS`, `COMMAND2.COM` |

    openmsx -machine C-BIOS_MSX2_DISK -diska msxdos1.dsk
    openmsx -machine C-BIOS_MSXturboR -diska msxdos2.dsk

MSX-DOS 1 shows the prompt `A>`, MSX-DOS 2 `A:\>` (on a Japanese machine `A:¥>`). Type `DIR` to see the files, and the name of a program to start it.

## From MSX-DOS to BASIC and back

| Type | Where | What happens |
|---|---|---|
| `BASIC` | MSX-DOS | you are in BASIC |
| `BASIC GAME.BAS` | MSX-DOS | BASIC starts and runs that program |
| `CALL SYSTEM` | BASIC | back to MSX-DOS. The program in memory is gone, so save it first |

`CALL SYSTEM` only works if the machine was started from a system disk. Otherwise it is an `Illegal function call`: put the system disk in and start the machine again.

## MSX-DOS 2

MSX-DOS 2 has directories, and its Disk BASIC can use them too:

    CALL MKDIR("GAMES")
    CALL CHDIR("GAMES")
    SAVE "TEST.BAS"
    FILES

`CALL RAMDISK(100)` makes a RAM disk of about 100 KB, as drive H:. It is empty again after the machine was off.

When a program does not work with MSX-DOS 2, start the turbo R with an MSX-DOS 1 disk, or hold the 1 key at the start. On an MSX2 or MSX2+, leave the extension out.

## Formatting a disk

Type `CALL FORMAT` in BASIC or `FORMAT` in MSX-DOS, and answer the questions. Everything on the disk is lost.

## More detail

Drive letters, keys at the start, and MSX-DOS 2 together with Nextor: [Disks and drive letters](disks.md).
For programmers: [the calls of MSX-DOS 1](https://github.com/andete/zerobas/blob/cbios-handover-4/disk/docs/README.md) and [MSX-DOS 2](https://github.com/andete/zerobas/blob/cbios-handover-4/disk2/docs/README.md).
