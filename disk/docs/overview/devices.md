<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Device names in FCB calls

MSX-DOS 1 has five names that are devices, not files: **CON** (the screen and keyboard), **AUX**, **NUL**
(nothing), **LST** and **PRN** (the printer). A program uses them through the ordinary FCB calls, so
`COPY FILE.TXT CON` prints a file, `COPY FILE.TXT NUL` reads it and throws it away, and `COPY CON FILE.TXT`
writes what you type into a file.

The name counts, not the extension or the drive: `CON.TXT` and `B:CON` are CON too. A device name never
touches the disk.

## How a device FCB is marked

FOPEN or FMAKE of a device name fills the FCB without looking at the disk:

| FCB bytes | Value |
|---|---|
| +20..+21 | today's date |
| +24 | $F8 + the device: CON $FF, AUX $FE, NUL $FD, LST $FC, PRN $FB |
| +25 | $2B |
| the rest of +14..+31 | 0 |

Bit 7 of +24 is what the later calls look at: it is never set in a file's FCB.

## What each call does with a device

```mermaid
flowchart LR
    S[SFIRST] --> S1["found: A = 0, a made-up entry in the DTA"]
    O[FOPEN / FMAKE] --> O1["A = 0, the FCB marked, no disk access"]
    W[WRBLK / WRSEQ / WRRND / WRZER] --> W1{which device?}
    W1 -- CON --> W2["the screen: the DTA up to a ^Z"]
    W1 -- PRN / LST --> W4["the printer: the DTA up to a ^Z"]
    W1 -- AUX / NUL --> W3["the data is taken"]
    R[RDBLK] --> R1{CON?}
    R1 -- yes --> R2["typed lines, each with CR LF"]
    R1 -- no --> R3["end of file at once"]
    C[FCLOSE] --> C1["A = 0"]
```

- **SFIRST** finds a device name (not a wildcard like `CO?`). The DTA gets drive 01, the name with a blank
  extension, the device code where the attribute goes (+13), and today's date (+25..+26). SNEXT after it
  finds nothing. COMMAND.COM's `COPY CON X` searches its source like this before it opens it.
- **FREN** refuses a device as the new name, with any extension, as if a file of that name existed: A = $FF. A new name with a `?`
  counts too when the name built from it is a device's.
- **Writes** answer A = 0, HL = 0 (WRBLK: HL = the count). A record write sends 128 bytes, WRBLK the count
  times the record size (a record size of 0 is 128, and is written into the FCB). CON prints the bytes up
  to a ^Z; PRN and LST send them to the printer the same way (through LSTOUT), so `COPY FILE.TXT PRN`
  prints a file. AUX goes nowhere: an MSX has no AUX device.
- **The record fields move as a file's would**: WRSEQ advances the current record (+32, rolling over into
  the extent +12), WRRND and WRZER set it from the random record (+33..) and clear +14, WRBLK adds its count
  to the random record.
- **RDBLK from CON** reads whole lines, echoed, and delivers each with CR LF, until it has the count. A ^Z
  typed first on a line is the last byte delivered. After that CON is at its end: later reads deliver
  nothing (A = 1, HL = 0). A ^Z after other keys on a line is an ordinary key.
- **RDBLK from the other devices** is at its end at once: A = 1, HL = 0.

## Our implementation

One 15-byte name table and one match (`dev_name`), called first by FOPEN, FMAKE and SFIRST, before the
drive is selected, and by FREN for the new name. The writes check +24's bit 7 (`dw_chk`); each write's entry then moves the record fields
its own way and they share the sending (`dw_out`). The CON read runs through RDBLK's own transfer
loop: `dev_seek` takes CON off the sector path and `dnb` feeds the loop typed bytes, a line at a time, read
by the same line editor BUFIN uses. All in [disk/kernel-errtext.asm](../../kernel-errtext.asm),
[disk/kernel-basent.asm](../../kernel-basent.asm), [disk/runtime.asm](../../runtime.asm) and
[disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm).

## Differences from the reference

- After a device's block call the CF-3300 leaves +28..+30 = $51 $01 $01 and CON's +32 = 1; ours leaves them 0.
- A WRZER to a device at random record n sends n zero records after its own record on the CF-3300 (the
  records it fills in a file); ours sends only the record.
- On the CF-3300 +24's $40 is cleared by any CON read or write; ours clears it only at the ^Z, and uses
  that to know CON is at its end.
- A line typed past the count asked for loses its tail.

## Evidence

Measured on the CF-3300, against our ROM:
- [FOPEN / FMAKE / WRBLK / RDBLK on each name](https://github.com/andete/zerobas/blob/fc027f13d416/evidence/DEVNX_run1.out)
- [Extensions, drives, the sequential and random calls, how a CON read ends](https://github.com/andete/zerobas/blob/d85cc29ca2e6/evidence/DEVNX2_run1.out)
- [What a device write does to the record fields, and WRBLK's byte count](https://github.com/andete/zerobas/blob/c9ef31238145/evidence/DEVREC_fcb.out)
- [SFIRST and SNEXT on device names](https://github.com/andete/zerobas/blob/a00370a80ee9/evidence/DEVNX3_run1.out)
- [The calls COMMAND.COM makes for `COPY CON X`](https://github.com/andete/zerobas/blob/a00370a80ee9/evidence/COPYCON_bdoswatch.out)
- The DOS session's `COPY HELLO.TXT CON`, `COPY HELLO.TXT NUL` and `COPY CON TYPED.TXT` rows
  ([disk_probe_dossession.py](https://github.com/andete/zerobas/blob/067ecfd861c1/probes/disk/disk_probe_dossession.py)): the same screens and the same file.

**See also:** [The FCB, the DTA and the extent](fcb.md) · [FOPEN](../bdos/FOPEN.md) · [SFIRST](../bdos/SFIRST.md) ·
[RDBLK](../bdos/RDBLK.md) · [WRBLK](../bdos/WRBLK.md)
