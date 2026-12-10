<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Where we differ from the reference

Every known difference between this disk ROM and the reference machines (the National CF-3300, the Philips
NMS 1200), each with the item that tracks it. Most are working registers that no known program reads; the few
that a program could see are listed first.

## A program or a user can see these

- **CALL SYSTEM with MSXDOS.SYS deleted:** the CF-3300 repeats "Boot error"; ours restarts Disk BASIC with its
  banner (D-SYSBOOTERR).
- **CALL SYSTEM after a data-disk start, the DOS disk put in later:** the CF-3300 restarts Disk BASIC; ours
  answers Illegal function call (D-SYSLATE).
- **Drive B's FAT** is not kept in its own image: ours loads it into drive A's (D-DRVBIMAGE).
- **A cartridge that claims RAM before the disk ROM:** the CF-3300 moves its drive-A DPB down; ours keeps it
  at $F195 (D-DPBMOVE).

## Per entry

- **[DSKCHG](../bios/DSKCHG.md):** 
  - The window follows the CF-3300 (60 interrupts), not the NMS 1200 (49–56): one count cannot be both, and the
    disk ROM follows the CF-3300.
  - The working registers when it reads differ (D-DSKCHGREGS).
- **[DSKFMT](../bios/DSKFMT.md):** The registers after a format (F, C, E, HL) differ. Tracked as D-DSKFMTREGS.
- **[DSKIO](../bios/DSKIO.md):** 
  - B = 0: the references read 256 sectors; ours transfers nothing. Tracked as D-PHYDIOB0.
  - The working registers (F, HL and the rest) differ. Tracked as D-PHYDIOREGS.
- **[GETDPB](../bios/GETDPB.md):** Ours reads the disk and fills the block of the format **on the disk**, whatever B says; with no disk it fails with A = 2 and the carry set. Tracked as D-GETDPBMEDIA.
- **[CONIN](../bdos/CONIN.md) · [CONST](../bdos/CONST.md) · [DIRIN](../bdos/DIRIN.md) · [DIRIO](../bdos/DIRIO.md) · [INNOE](../bdos/INNOE.md):** Ours keeps no held key: CONST leaves the key in the BIOS buffer and output takes none. A program that calls CONST and then reads gets the same key; one that types ahead while output runs can see keys in another order. Tracked as D-F37DCONHOLD.
- **[FCLOSE](../bdos/FCLOSE.md):** The flags other than the carry (zero, sign, parity) differ after FCLOSE. Nothing known reads them.
- **[FOPEN](../bdos/FOPEN.md):** Ours opens any extent: it does not refuse an extent the file does not reach. Tracked as D-FCBEXTENT.
- **[SETDTA](../bdos/SETDTA.md):** The references answer A = $08 and F = 0; ours answers other working values. Nothing known reads them. Tracked as D-F37DREGS.
- **[TERM](../bdos/TERM.md):** From BASIC, ours ends the program but does not run the rest of the calling line. Tracked as D-F37DTERMLINE.
- **[WRBLK](../bdos/WRBLK.md):** 
  - In the new cluster a write past the end goes into, the references build the sector from their sector buffer (the last sector they transferred), so its bytes before the write are that sector's; ours keeps the disk's. Tracked as D-WRBLKGAP.
  - Shrinking with HL = 0: the CF-3300's own truncation leaves the file unclosable (FCLOSE answers $FF and never writes the FAT chain); ours closes it. A deliberate difference.
- **[WRSEQ](../bdos/WRSEQ.md):** Past the file's end, ours writes the record at the end of the file instead of at +32 within extent +12, and does not refuse extent 255. Tracked as D-FCBEXTENT.
- **[WRZER](../bdos/WRZER.md):** 
  - Ours leaves +14 as it was (D-FSIZERS).
  - Below the end ours keeps +28 / +30; growing with a gap it points them at the record's cluster, where the references point at the one the zero fill ended in (D-WRZEREXT).
- **[H.BINL](../hooks/H.BINL.md):** For LOAD ,R ours goes through RUN, which closes the other open files; the NMS 1200 keeps them open. The word the reference returns through is not one BASIC pushed, and no word of BASIC's stack runs the program, so ours cannot copy that path.
- **[H.DSKI](../hooks/H.DSKI.md):** A sector far past the end of the disk: the CF-3300 raises no error, ours raises 69 (Disk I/O error).
- **[H.MKD](../hooks/H.MKD.md):** `S$=MKD$` with no parenthesis: ours raises 24 (Missing operand), the references 2 (Syntax error). Tracked as D-MKNOPAREN.
- **[H.MKI](../hooks/H.MKI.md):** `S$=MKI$` with no parenthesis: ours raises 24 (Missing operand), the references 2 (Syntax error). Tracked as D-MKNOPAREN.
- **[H.MKS](../hooks/H.MKS.md):** `S$=MKS$` with no parenthesis: ours raises 24 (Missing operand), the references 2 (Syntax error). Tracked as D-MKNOPAREN.
- **[H.NAME](../hooks/H.NAME.md):** On a write-protected disk the references raise 68 (Disk write protected); ours raises error 0. Tracked as D-NAMEWP.

**See also:** [Index by address](../index-by-address.md) · the README's reference pages
