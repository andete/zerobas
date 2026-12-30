<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The MSX1 disk ROM

A disk ROM is the 16 KB cartridge ROM on a disk interface. It drives the floppy controller, adds the
disk statements to MSX BASIC, and starts MSX-DOS. These pages describe what one must do, measured on
real disk ROMs (the National CF-3300 and the Philips NMS 1200), and how ours does it.

## A disk ROM's life

```mermaid
flowchart TD
    P[Power on] --> I["INIT: claim RAM, hooks and the drive table"]
    I --> K{boot sector on the disk?}
    K -- "MSX-DOS on it" --> D["MSX-DOS: the BDOS at $F37D"]
    K -- no --> B["MSX BASIC with disk statements"]
    B -- "a file statement" --> H["the BASIC hooks: H.NULO, H.INDS, H.BAKU, ..."]
    H --> F["the file channels"]
    F --> S["the BIOS entries: DSKIO, DSKCHG, ..."]
    D --> S
    S --> C["the floppy controller"]
    B -- "CALL SYSTEM" --> D
    D -- "BASIC command" --> B
```

## Reading order

1. **Overview:** [Boot and INIT](overview/boot-and-init.md) · [The hardware and the driver](overview/hardware-and-driver.md) ·
   [How a BASIC hook works](overview/basic-hooks.md) · [File channels](overview/file-channels.md) ·
   [MSX-DOS](overview/msx-dos.md) · [The FCB, the DTA and the extent](overview/fcb.md) · [Device names in FCB calls](overview/devices.md) · [FAT12](overview/fat12.md) · [The work area](overview/work-area.md) · [Where we differ](overview/differences.md)
2. **Reference, one page per entry:**
   - [BIOS entries](bios/): [DSKIO](bios/DSKIO.md) · [DSKCHG](bios/DSKCHG.md) · [GETDPB](bios/GETDPB.md) ·
     [CHOICE](bios/CHOICE.md) · [DSKFMT](bios/DSKFMT.md) · [MTOFF](bios/MTOFF.md)
   - [BDOS functions](bdos/): files: [FMAKE](bdos/FMAKE.md) · [FOPEN](bdos/FOPEN.md) · [FCLOSE](bdos/FCLOSE.md) ·
     [SFIRST](bdos/SFIRST.md) · [SNEXT](bdos/SNEXT.md) · [FSIZE](bdos/FSIZE.md) · [FREN](bdos/FREN.md) · [FDEL](bdos/FDEL.md);
     records: [WRSEQ](bdos/WRSEQ.md) · [RDSEQ](bdos/RDSEQ.md) · [WRRND](bdos/WRRND.md) · [RDRND](bdos/RDRND.md) ·
     [SETRND](bdos/SETRND.md) · [WRBLK](bdos/WRBLK.md) · [RDBLK](bdos/RDBLK.md) · [WRZER](bdos/WRZER.md);
     console: [CONOUT](bdos/CONOUT.md) · [STROUT](bdos/STROUT.md) · [DIRIO](bdos/DIRIO.md) · [CONIN](bdos/CONIN.md) ·
     [DIRIN](bdos/DIRIN.md) · [INNOE](bdos/INNOE.md) · [CONST](bdos/CONST.md) · [BUFIN](bdos/BUFIN.md) · [AUXIN](bdos/AUXIN.md) ·
     [AUXOUT](bdos/AUXOUT.md) · [LSTOUT](bdos/LSTOUT.md);
     system: [TERM](bdos/TERM.md) · [VERSION](bdos/VERSION.md) · [DSKRST](bdos/DSKRST.md) · [SELDSK](bdos/SELDSK.md) ·
     [LOGIN](bdos/LOGIN.md) · [CURDRV](bdos/CURDRV.md) · [SETDTA](bdos/SETDTA.md) · [ALLOC](bdos/ALLOC.md) ·
     [GDATE](bdos/GDATE.md) · [SDATE](bdos/SDATE.md) · [GTIME](bdos/GTIME.md) · [STIME](bdos/STIME.md);
     sectors: [VERIFY](bdos/VERIFY.md) · [RDABS](bdos/RDABS.md) · [WRABS](bdos/WRABS.md)
   - [BASIC hooks](hooks/), the file channels: [H.PARD](hooks/H.PARD.md) · [H.POSD](hooks/H.POSD.md) · [H.NODE](hooks/H.NODE.md) ·
     [H.NOFO](hooks/H.NOFO.md) · [H.NULO](hooks/H.NULO.md) · [H.GETP](hooks/H.GETP.md) · [H.FILO](hooks/H.FILO.md) ·
     [H.INDS](hooks/H.INDS.md) · [H.BAKU](hooks/H.BAKU.md) · [H.DGET](hooks/H.DGET.md) · [H.EOF](hooks/H.EOF.md) ·
     [H.LOC](hooks/H.LOC.md) · [H.LOF](hooks/H.LOF.md) · [H.NTFL](hooks/H.NTFL.md) · [H.BINS](hooks/H.BINS.md) ·
     [H.BINL](hooks/H.BINL.md)
   - the statements and functions: [H.FILE](hooks/H.FILE.md) (FILES) · [H.KILL](hooks/H.KILL.md) ·
     [H.NAME](hooks/H.NAME.md) · [H.COPY](hooks/H.COPY.md) · [H.DSKF](hooks/H.DSKF.md) · [H.DSKI](hooks/H.DSKI.md) ·
     [H.DSKO](hooks/H.DSKO.md) · [H.FIELD](hooks/H.FIELD.md) · [H.LSET](hooks/H.LSET.md) · [H.RSET](hooks/H.RSET.md) ·
     [H.MKI](hooks/H.MKI.md) · [H.MKS](hooks/H.MKS.md) · [H.MKD](hooks/H.MKD.md) · [H.CVI](hooks/H.CVI.md) ·
     [H.CVS](hooks/H.CVS.md) · [H.CVD](hooks/H.CVD.md)
   - the system: [H.ERRP](hooks/H.ERRP.md) · [H.RUNC](hooks/H.RUNC.md) · [H.TIMI](hooks/H.TIMI.md) · [H.PHYD](hooks/H.PHYD.md) · [H.FORM](hooks/H.FORM.md)
   - [Fixed addresses](fixed/): the published entries [$4022 BASENT](fixed/4022.md) · [$4025 FORMAT](fixed/4025.md) · [$4029 all motors off](fixed/4029.md) ·
     [$4030](fixed/4030.md); the kernel's [$50A9](fixed/50A9.md) · [$5183](fixed/5183.md) · [$607B](fixed/607B.md); entries programs call:
     [$402D](fixed/402D.md) · [$5604](fixed/5604.md) · [$5C11](fixed/5C11.md) · [$5E10](fixed/5E10.md); the boot cluster's bare returns:
     [$41FD](fixed/41FD.md) · [$4558](fixed/4558.md) · [$46C8](fixed/46C8.md) ·
     [$4E4B](fixed/4E4B.md) · [$4EDE](fixed/4EDE.md) · [$5597](fixed/5597.md) · [$5FE5](fixed/5FE5.md) · [$75A5](fixed/75A5.md) ·
     [$77B8](fixed/77B8.md) · [$782B](fixed/782B.md)
3. **[Every address on one page](index-by-address.md).**

## Every reference page has the same parts

What it is · Called by · In / Out · Behaviour · Errors · Our implementation · Differences · Evidence ·
Not yet measured.
