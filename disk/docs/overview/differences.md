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
- **A cartridge that claims RAM before the disk ROM:** the CF-3300 moves its drive-A DPB down; ours keeps it
  at $F195 (D-DPBMOVE).

- **As the second disk ROM, under an MSX-DOS 2 cartridge:** DSKCHG does not fill the parameter block again.
- **With another maker's interface in a later slot:** `CALL FORMAT` offers A: and B: only, not C: and D:.
- **As the second disk ROM beside a third one:** ours stays out when another disk ROM or cartridge came between it and the master.

## Per entry

- **[DSKCHG](../bios/DSKCHG.md):** 
  - The window follows the CF-3300 (60 interrupts), not the NMS 1200 (49–56): one count cannot be both, and the
    disk ROM follows the CF-3300.
  - The working registers when it reads differ (D-DSKCHGREGS).
- **[DSKFMT](../bios/DSKFMT.md):** The registers after a format (F, C, E, HL) differ. Tracked as D-DSKFMTREGS.
- **[GETDPB](../bios/GETDPB.md):** A, C and HL come back with other values. Tracked as D-GETDPBMEDIA.
- **[FCLOSE](../bdos/FCLOSE.md):** The flags other than the carry (zero, sign, parity) differ after FCLOSE. Nothing known reads them.
- **[FOPEN](../bdos/FOPEN.md):** Ours opens any extent: it does not refuse an extent the file does not reach. Tracked as D-FCBEXTENT.
- **[SETDTA](../bdos/SETDTA.md):** The references answer A = $08 and F = 0; ours answers other working values. Nothing known reads them. Tracked as D-F37DREGS.
- **[WRBLK](../bdos/WRBLK.md):** 
  - Shrinking with HL = 0: the CF-3300's own truncation leaves the file unclosable (FCLOSE answers $FF and never writes the FAT chain); ours closes it. A deliberate difference.
- **[WRSEQ](../bdos/WRSEQ.md):** Past the file's end, ours writes the record at the end of the file instead of at +32 within extent +12, and does not refuse extent 255. Tracked as D-FCBEXTENT.
- **[WRZER](../bdos/WRZER.md):** 
  - Ours leaves +14 as it was (D-FSIZERS).
  - Below the end ours keeps +28 / +30; growing with a gap it points them at the record's cluster, where the references point at the one the zero fill ended in (D-WRZEREXT).
- **[H.BINL](../hooks/H.BINL.md):** For LOAD ,R ours goes through RUN, which closes the other open files; the NMS 1200 goes on at MS-BASIC's $739A and keeps them open.
- **[H.DSKI](../hooks/H.DSKI.md):** A sector far past the end of the disk: the CF-3300 raises no error, ours raises 69 (Disk I/O error).
- **[H.FIELD](../hooks/H.FIELD.md):** FIELD on a file opened to `LPT:`: the reference raises 5 (Illegal function call), ours 61 (Bad file mode). Tracked as D-LPTFIELD.

**See also:** [Index by address](../index-by-address.md) · the README's reference pages
