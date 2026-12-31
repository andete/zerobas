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

- **A damaged file, its directory size larger than its data:** the originals' COPY makes a file of the wrong size; ours copies the data there is.
- **As the second disk ROM, under an MSX-DOS 2 cartridge:** DSKCHG does not fill the parameter block again.
- **FCLOSE after a WRBLK that was refused, on a write-protected disk:** the originals fail again at the close; ours has nothing left to
  write and answers 0.

- **A disk statement after `CLEAR n,top` with a top of $EC00 or more:** the program has the disk ROM's memory then. The originals restart or hang
  (the Sony HBD-F1 sometimes works); ours answers Disk offline (70), and works again after a CLEAR to a lower top.

- **`LOAD` at the prompt after `POKE -1`:** the originals put page 1's subslot back to the disk ROM's; ours keeps the program's value.
- **A disk call from a BASIC program with RAM in page 0:** on the VG-8020 with an HBD-F1 page 0 stays that RAM during the call; on ours it is the
  BIOS until the call comes back, so a sector read into page 0 is lost. Five other reference machines hang (evidence/page0basic_probe.py).
- **A read from a sequential file that failed, tried again:** the originals go on 256 bytes back for each error, so BASIC gets some lines twice; ours goes on where
  it was. When `OPEN` for INPUT or APPEND can open the file but not
  read it, the file is open after the error, as on the originals; a read then gives `Disk I/O error` again on ours, and what the buffer held on the originals.
- **One drive as A: and B:, a file on one disk with a sector still to be written:** a statement that reads from the other disk
  makes the originals ask for that disk, for the first one again to write the sector, and once more for the other. Ours writes the sector before it asks, so it asks once.
- **Ignore after a sector that cannot be read, under MSX-DOS:** the originals leave out the rest of a big read but count it as read, and hand the disk-error
  handler the number of sectors left in B. Ours reads the rest, and B is always 1.
- **Accented letters in a file name:** a European disk ROM makes a capital of them, sometimes without the accent (é becomes E); ours keeps the letter, as the Japanese disk ROMs do. A file saved
  under such a name on a European machine is found on ours when you type the name as `FILES` shows it.
- **An impossible name in an FCB:** a control character, one of `" + , . / : ; = [ ]`, or a blank as the first letter. The originals answer $FF without touching the
  disk; ours looks for the file, or makes it
  ([measured](https://github.com/andete/zerobas/blob/d0b09693f809/evidence/fcbchars_probe.out)). BASIC refuses such a name on both.

## Per entry

- **[BUFIN](../bdos/BUFIN.md):** BS over a TAB wipes one place on the screen; the originals wipe
  all it took (D-BUFINCTLBS). SELECT that stops inside a graphic character at the last free place stores its first byte.
- **[$535D](../fixed/535D.md):** after a TAB, A = $09; 0 on the originals.
- **[DSKCHG](../bios/DSKCHG.md):** 
  - The window follows the CF-3300 (60 interrupts), not the NMS 1200 (49–56): one count cannot be both, and the
    disk ROM follows the CF-3300.
  - The working registers when it reads differ (D-DSKCHGREGS).
- **[DSKFMT](../bios/DSKFMT.md):** The registers after a format (F, C, E, HL) differ. Tracked as D-DSKFMTREGS.
- **[GETDPB](../bios/GETDPB.md):** A, C and HL come back with other values. Tracked as D-GETDPBMEDIA.
- **[FCLOSE](../bdos/FCLOSE.md):** The flags other than the carry (zero, sign, parity) differ after FCLOSE. Nothing known reads them.
- **[SETDTA](../bdos/SETDTA.md):** The references answer A = $08 and F = 0; ours answers other working values. Nothing known reads them. Tracked as D-F37DREGS.
- **[SNEXT](../bdos/SNEXT.md):** BASIC's `OPEN`, `SAVE`, `BSAVE` and `NAME` end or move a search a program has going on the originals; on ours it goes on.
- **[WRBLK](../bdos/WRBLK.md):** 
  - Shrinking with HL = 0: the CF-3300's own truncation leaves the file unclosable (FCLOSE answers $FF and never writes the FAT chain); ours closes it. A deliberate difference.
  - A block over a whole sector of which a part was read or written just before, without a FCLOSE: the originals lose the new bytes at the close; ours keeps them. A deliberate difference.
- **A copy over a longer file:** `COPY` on the originals leaves the longer file's length when the byte at `$F5E3` (BASIC's line buffer `BUF`) is not 0. Ours always gives the copy the source's length. A deliberate difference.
- **A file longer than its chain of clusters:** `COPY` on the originals reads the last, partly filled sector even when the chain has ended, from a place outside the disk. Ours stops at the end of the chain. A deliberate difference.
- **[H.NTFL](../hooks/H.NTFL.md):** At the end of a BSAVE the mode is 4 on ours, 2 on the references; the file is the same.

**See also:** [Index by address](../index-by-address.md) · the README's reference pages
