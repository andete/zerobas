<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Index by address

Every address in the disk ROM that has to stay where it is. Outside code calls the first three kinds; the last
kind only keeps a piece of our own code at a known place (above the FDC's registers, or ahead of a pinned
entry).

| Address | What | Kind |
|---|---|---|
| $4010 | [DSKIO](bios/DSKIO.md) | a published BIOS entry |
| $4013 | [DSKCHG](bios/DSKCHG.md) | a published BIOS entry |
| $4016 | [GETDPB](bios/GETDPB.md) | a published BIOS entry |
| $4019 | [CHOICE](bios/CHOICE.md) | a published BIOS entry |
| $401C | [DSKFMT](bios/DSKFMT.md) | a published BIOS entry |
| $401F | [MTOFF](bios/MTOFF.md) | a published BIOS entry |
| $4022 | [BASENT: leave MSX-DOS for BASIC](fixed/4022.md) | fixed entry |
| $4025 | [FORMAT from MSX-DOS](fixed/4025.md) | fixed entry |
| $402D | [an entry the MSX-DOS boot calls (a bare return)](fixed/402D.md) | fixed entry |
| $4030 | [get the work area](fixed/4030.md) | fixed entry |
| $41EF | [VERSION](bdos/VERSION.md) | the MSX-DOS kernel calls it for this BDOS function |
| $41FD | [an entry the MSX-DOS boot calls (a bare return)](fixed/41FD.md) | fixed entry |
| $4217 | the page-0 slot bridges kept in place | internal: no outside caller |
| $4257 | DSKIO's body kept in place | internal: no outside caller |
| $436C | [FDEL](bdos/FDEL.md) | the MSX-DOS kernel calls it for this BDOS function |
| $4392 | [FREN](bdos/FREN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $43A4 | a sector write routine kept in place | internal: no outside caller |
| $4462 | [FOPEN](bdos/FOPEN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $44F4 | CHOICE's menu text kept in place | internal: no outside caller |
| $4558 | [an entry the MSX-DOS boot calls (a bare return)](fixed/4558.md) | fixed entry |
| $456F | [FCLOSE](bdos/FCLOSE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $461D | [FMAKE](bdos/FMAKE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $46BA | [RDABS](bdos/RDABS.md) | the MSX-DOS kernel calls it for this BDOS function |
| $46C8 | [an entry the MSX-DOS boot calls (a bare return)](fixed/46C8.md) | fixed entry |
| $46E6 | WRSEQ's body kept in place | internal: no outside caller |
| $4720 | [WRABS](bdos/WRABS.md) | the MSX-DOS kernel calls it for this BDOS function |
| $4775 | [RDSEQ](bdos/RDSEQ.md) | the MSX-DOS kernel calls it for this BDOS function |
| $477D | [WRSEQ](bdos/WRSEQ.md) | the MSX-DOS kernel calls it for this BDOS function |
| $4788 | [RDRND](bdos/RDRND.md) | the MSX-DOS kernel calls it for this BDOS function |
| $4793 | [WRRND](bdos/WRRND.md) | the MSX-DOS kernel calls it for this BDOS function |
| $47B2 | [RDBLK](bdos/RDBLK.md) | the MSX-DOS kernel calls it for this BDOS function |
| $47BE | [WRBLK](bdos/WRBLK.md) | the MSX-DOS kernel calls it for this BDOS function |
| $47D1 | [WRZER](bdos/WRZER.md) | the MSX-DOS kernel calls it for this BDOS function |
| $4C29 | the FDC transfer guard kept in place | internal: no outside caller |
| $4E4B | [an entry the MSX-DOS boot calls (a bare return)](fixed/4E4B.md) | fixed entry |
| $4EDE | [an entry the MSX-DOS boot calls (a bare return)](fixed/4EDE.md) | fixed entry |
| $4FB8 | [SFIRST](bdos/SFIRST.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5006 | [SNEXT](bdos/SNEXT.md) | the MSX-DOS kernel calls it for this BDOS function |
| $501E | [FSIZE](bdos/FSIZE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $504E | [LOGIN](bdos/LOGIN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5058 | [SETDTA](bdos/SETDTA.md) | the MSX-DOS kernel calls it for this BDOS function |
| $505D | [ALLOC](bdos/ALLOC.md) | the MSX-DOS kernel calls it for this BDOS function |
| $509F | [DSKRST](bdos/DSKRST.md) | the MSX-DOS kernel calls it for this BDOS function |
| $50A9 | [drive and work-area set-up](fixed/50A9.md) | fixed entry |
| $50C4 | [CURDRV](bdos/CURDRV.md) | the MSX-DOS kernel calls it for this BDOS function |
| $50C8 | [SETRND](bdos/SETRND.md) | the MSX-DOS kernel calls it for this BDOS function |
| $50D5 | [SELDSK](bdos/SELDSK.md) | the MSX-DOS kernel calls it for this BDOS function |
| $50E0 | [BUFIN](bdos/BUFIN.md) | the MSX-DOS kernel calls it for this BDOS function: the line routine |
| $53A7 | [CONOUT](bdos/CONOUT.md) | the MSX-DOS kernel calls it for this BDOS function: the worker the shell's output goes through (TAB expansion, the column) |
| $543C | [CONST](bdos/CONST.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5445 | [CONIN](bdos/CONIN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $544E | [INNOE](bdos/INNOE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5454 | [CONOUT](bdos/CONOUT.md) | the MSX-DOS kernel calls it for this BDOS function: the character primitive |
| $5462 | [DIRIN](bdos/DIRIN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $546E | [AUXIN](bdos/AUXIN.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5474 | [AUXOUT](bdos/AUXOUT.md) | the MSX-DOS kernel calls it for this BDOS function |
| $553C | [GDATE](bdos/GDATE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5552 | [SDATE](bdos/SDATE.md) | the MSX-DOS kernel calls it for this BDOS function |
| $55DB | [GTIME](bdos/GTIME.md) | the MSX-DOS kernel calls it for this BDOS function |
| $55E6 | [STIME](bdos/STIME.md) | the MSX-DOS kernel calls it for this BDOS function |
| $55FF | [VERIFY](bdos/VERIFY.md) | the MSX-DOS kernel calls it for this BDOS function |
| $5C11 | [an entry one program calls](fixed/5C11.md) | fixed entry |
| $5E10 | [an entry one boot code calls](fixed/5E10.md) | fixed entry |
| $5FE5 | [an entry the MSX-DOS boot calls (a bare return)](fixed/5FE5.md) | fixed entry |
| $607B | [COMMAND.COM's callback](fixed/607B.md) | fixed entry |
| $75A5 | [an entry the MSX-DOS boot calls (a bare return)](fixed/75A5.md) | fixed entry |
| $77B8 | [an entry the MSX-DOS boot calls (a bare return)](fixed/77B8.md) | fixed entry |
| $782B | [an entry the MSX-DOS boot calls (a bare return)](fixed/782B.md) | fixed entry |
| $7FC0 | code resumes above the FDC registers ($7F80–$7FBF) | internal: no outside caller |
| $7FD1 | CONOUT's emitter, above the FDC registers | internal: no outside caller |

The BDOS-function rows: under MSX-DOS 1, the kernel in RAM handles `CALL 5` and calls a page-1 routine of the
disk ROM at a fixed address for each function. The addresses were found by watching which page-1 address the
kernel calls for each function number on the CF-3300.

**See also:** [README](README.sample.md) · [$5C11](fixed/5C11.md), the worked example of a pin
