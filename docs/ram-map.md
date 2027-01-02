<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The RAM map: what each address is for

Every cell that the source of zerobas and C-BIOS gives a name: the work area of the MSX standard from `$F380` up, and zerobas's own cells below it.

This page is generated: `make ram-map-doc` writes it from `basic/sysvars.inc`, `disk/equates.inc`, `disk/*.asm` and C-BIOS's `systemvars.asm` and `hooks.asm`, and
`make ram-map-check` fails when it is out of date. To change a row, change the comment at the cell.

How to read it:

* **component** is whose note it is: `basic`, `disk`, or `bios` for a cell that only C-BIOS's definitions describe.
* **purpose** is the comment at the cell, cut off when it is long. It says what zerobas uses the cell for; the published meaning is in the MSX2 Technical Handbook.
* **Not used by name**: no routine of zerobas names the cell. It can still be read or written as one of a row of cells, as the copies of the VDP's registers are.
* **size** is empty when the source does not give it. That does not mean one byte.
* **inside** names a buffer of the other component that covers the address. Parts of the disk ROM's memory and BASIC's overlap on purpose: they are never in use together.
* An address that is not here can still be in use, as part of a longer cell in front of it.

* **basic** — 4 declared addresses in this project's own workspace `$E000..$F37F` (4 with a machine-readable width), plus **182** in the MSX standard work area at or above `$F380`.
* **disk** — 69 declared addresses in this project's own workspace `$E000..$F37F` (64 with a machine-readable width), plus **95** in the MSX standard work area at or above `$F380`.

## This project's own workspace (`$E000..$F37F`)

| address | size | component | name(s) | purpose | inside |
|---|---|---|---|---|---|
| `$E594` | 1 B | `disk` | `IMG_ST` | drive A's FAT image state: bit 0 = loaded and valid, bit 7 = dirty (1 B) |  |
| `$E595` | 1536 B | `disk` | `FAT_IMG` | drive A's FAT image ($E595..$EB94, 1536 B) |  |
| `$EB95` | 512 B | `basic` | `FAT_MBUF/FWBUF` | DISK-ONLY: FAT/dir metadata sector buffer ($EB95..$ED94; the CF-3300's) |  |
| `$EB95` | 512 B | `disk` | `FAT_MBUF/FWBUF/WBUF` | DISK-ONLY: FAT/dir metadata sector buffer ($EB95..$ED94; the CF-3300's) |  |
| `$EB97` | 127 B | `disk` | `BD_LINE` | dnb_line's line, CR LF after it (127 bytes) | `basic` FAT_MBUF/FWBUF |
| `$ED89` | 4 B | `disk` | `WRBLK_MULACC` | 32-bit product accumulator (LE) | `basic` FAT_MBUF/FWBUF |
| `$ED95` | 512 B | `basic` | `FAT_DBUF/FSECTOR_BUF` | DISK-ONLY: file data / read sector buffer ($ED95..$EF94; the CF-3300's) |  |
| `$ED95` | 512 B | `disk` | `FAT_DBUF/FSECTOR_BUF/SECTOR_BUF` | DISK-ONLY: file data / read sector buffer ($ED95..$EF94; the CF-3300's) |  |
| `$EF9B` | 2 B | `disk` | `DK_FCB_DRV` | the drive of the call that runs: 0 the default, 1 A:, 2 B: (1 B) |  |
| `$F01B` | 37 B | `disk` | `SLOT6_CTRL` | CTRL boot: disk file #6's FCB, $F01B..$F03F |  |
| `$F0A0` | 121 B | `disk` | `BOOT_STKTOP/XFER` | $F0A0..$F118, the transfer block's copy (xb_inst), per call: in the per-call transfer area |  |
| `$F195` | 18 B | `disk` | `DRVA_DPB/INIT_HIMEM` | INIT's (first) claim: the CF-3300's HIMEM at its H.RUNC entry, |  |
| `$F1AA` |  | `disk` | `W50A9_RET_DE` | DE (= IX) on return: disk work-area pointer |  |
| `$F1BF` | 1 B | `disk` | `MOTOR_CNT` | (1 B) interrupts left until the motor goes off, 0 = none counting (ms_timi); |  |
| `$F1C0` | 1 B | `disk` | `DSKCHG_CNT` | (1 B) interrupts left in which DSKCHG answers "unchanged": fdc_prep sets DSKCHG_FRAMES at every sector |  |
| `$F1C2` | 1 B | `disk` | `DRV_SEL` | the drive the controller has selected, 0 or 1; always 0 with one drive (1 B) |  |
| `$F1C3` | 2 B | `disk` | `DRV_TRACK` | the track of each drive, kept when the other one is selected (2 B) |  |
| `$F1C5` | 1 B | `disk` | `G_DRV` | guest: the drive in the mechanism, 0 A:, 1 B: (1 B) |  |
| `$F1C8` | 1 B | `disk` | `DRV_NUM` | the drives found at the start, 1 or 2 (1 B) |  |
| `$F1C9` |  | `disk` | `RES_PRINT` | resident $-string print routine the kernel CALLs (§8.28) |  |
| `$F1D9` | 48 B | `disk` | `P1_BLIT` | the page-1 mover and the page switches (48 B), resident in the fixed area where both references |  |
| `$F23B` | 1 B | `disk` | `PRN_ECHO` | (1 B) the printer-echo flag: Ctrl-P 1, Ctrl-N 0 |  |
| `$F23D` | 2 B | `disk` | `DOS_DTAPTR` | disk work-area current-DTA cache (word, LE) |  |
| `$F23F` | 2 B | `disk` | `DBUF_TAG` | the logical sector SECTOR_BUF holds, set only by SEQREAD's |  |
| `$F241` | 1 B | `disk` | `DBUF_DRV` | (1 B) the drive of the sector DBUF_TAG names |  |
| `$F242` | 1 B | `disk` | `DBUF_HELD` | (1 B) 1 = held unwritten, 2 = its write failed, 0 = nothing held |  |
| `$F245` | 1 B | `disk` | `DIR_TAG` | (1 B) $FF = none |  |
| `$F247` | 1 B | `disk` | `CURDRV_CELL` | current-drive index ($00=A:); read by $50C4 (M18) (1 B) |  |
| `$F24E` |  | `disk` | `RES_STUBS` | no-op segment-hook stub table base (§8.29) |  |
| `$F2B8` | 1 B | `disk` | `DIR_LAST/RES_STUBS_END` | one past the last stub ($F2B7); $F2B8+ = kernel data (§8.61) |  |
| `$F2B9` | 11 B | `disk` | `SRCH_NAME` | the 8.3 name a directory search looks for (11 B) |  |
| `$F2DC` | 1 B | `disk` | `WRBLK_RECSEC` | wrblk_seek's sector-in-cluster (1 B) |  |
| `$F2DD` | 1 B | `disk` | `FAT_CLUSSEC` | sector index within current cluster (byte) |  |
| `$F2DE` | 2 B | `disk` | `RDBLK_DONE/WRBLK_CNT` | BYTES still to write this call (word, counts down to 0) |  |
| `$F2E0` | 2 B | `disk` | `RDBLK_CNT/WRBLK_PREVCLUS` | cluster before the current step's advance/allocate (word); |  |
| `$F2E2` | 2 B | `disk` | `BDOS_DTA/RDBLK_DST` | the running transfer address, from DOS_DTAPTR at each transfer (word) |  |
| `$F2E6` | 2 B | `disk` | `RDBLK_BUFPOS/WRBLK_KEEPCNT` | byte offset into SECTOR_BUF (word, 0..512); WRRND's too |  |
| `$F2E8` | 2 B | `disk` | `RDBLK_REQ/WRBLK_REQ` | the ORIGINAL requested count (word; WRBLK returns HL = requested, |  |
| `$F2EC` | 2 B | `disk` | `FAT_CURCLUS` | current cluster in the open file's chain (word) |  |
| `$F2EE` | 2 B | `disk` | `WRBLK_CURSEC` | word: sector-in-file the iterator currently sits |  |
| `$F2F4` | 3 B | `disk` | `WRBLK_REC` | the 24-bit BYTE offset of the next write (3 bytes) |  |
| `$F2FE` | 1 B | `disk` | `DIR_FREE` | its index (byte) |  |
| `$F307` | 2 B | `disk` | `SRCH_FCB` | word -> the FCB of the last SFIRST through $F37D, the search SNEXT goes on with (2 B) |  |
| `$F30B` | 1 B | `disk` | `BDOS_SRCHIDX` | the directory index where SFIRST / SNEXT stopped; the next one goes on behind it ($FF: from the start) (1 B) |  |
| `$F30D` | 1 B | `disk` | `VERIFY_F` | (1 B) BDOS VERIFY: 0 off, else on, where the references keep it (evidence/doscells.out) -- verify_body |  |
| `$F30F` | 4 B | `disk` | `KANJ_TAB` | the first halves of a kanji: from one byte up to before the next, twice; zeros but in the kanji mode, where CALL KANJI writes them (4 B) |  |
| `$F313` | 1 B | `basic` | `DOSVER` | PUBLISHED, DISK-ONLY: the version of the MSX-DOS 2 kernel, 0 without one (1) |  |
| `$F313` | 1 B | `disk` | `DOSVER` | PUBLISHED: the version of an MSX-DOS 2 kernel, 0 without one (1 B) |  |
| `$F31B` | 2 B | `disk` | `BOOT_SP` | the caller's stack pointer while a boot sector runs on the one below it (2 B) |  |
| `$F323` | 2 B | `disk` | `DISKVE` | word -> a cell holding the disk-error handler's address |  |
| `$F325` | 2 B | `disk` | `BREAKV` | word -> a cell holding the Ctrl-C break handler's address (MSX-DOS sets both) |  |
| `$F331` | 5 B | `disk` | `F37D_DOOR` | the $F37D target, a 5-byte CALLF door -- the CF-3300's place (5 B) |  |
| `$F336` | 1 B | `disk` | `HOLD_F` | the console's held key: $FF while one is held, else 0 -- the CF-3300's place (1 B) |  |
| `$F337` | 1 B | `disk` | `HOLD_K` | the held key (CONST, or console output, took it from the BIOS buffer) (1 B) |  |
| `$F338` | 1 B | `disk` | `CLK_FOUND` | $FF: the clock chip is there, 0: not (1 B). The references' cell and values; |  |
| `$F33B` | 2 B | `disk` | `DATE_DAYS` | the DOS date: a day count since 1980-01-01, where the CF-3300 keeps it (1461 = 1984-01-01 from boot) (2 B) |  |
| `$F33D` | 2 B | `disk` | `BASENT_REQ` | 'B','S' while BASENT restarts BASIC from MSX-DOS, 'B','T' from a boot loader's fallback, 'B','B' from a program: disk INIT then keeps the DOS date an… |  |
| `$F33F` | 1 B | `disk` | `DSK_CURDRV` | the logical drive the one physical drive holds now -- 0 A:, 1 B: (1 B) |  |
| `$F340` | 1 B | `disk` | `DOS_F340` | disk work-area flag the kernel reads at init (§8.33); $00 = ok (1 B) |  |
| `$F341` | 4 B | `disk` | `RAMAD0` | RAM-slot id per page ($F341-$F344), MSX2 TH work area |  |
| `$F346` | 1 B | `disk` | `DOS_F346` | disk work area: MSX-DOS has been booted -- CALL SYSTEM's gate (1 B) |  |
| `$F347` | 1 B | `disk` | `DRVCNT` | DRVTBL-1: logical-drive count ($02); read by $50D5 (M17) (1 B) |  |
| `$F348` | 16 B | `disk` | `DRVTBL/HOOK_SLOT` | our slot byte = DRVTBL+0 itself (INIT copies it there) (1) |  |
| `$F349` | 2 B | `disk` | `RESV_TOP` | the reserved top = DRVTBL+1 itself: the lowest address the disk system uses; BASIC and MSX-DOS stay below it (2 B) |  |
| `$F34B` | 2 B | `disk` | `CLAIM_D` | $4030's work-area value, GETWRK_AREA - N = DRVTBL+3 itself (2 B) |  |
| `$F34D` | 2 B | `disk` | `SECBUF` | PUBLISHED: word -> the first disk ROM's sector buffer (ours: FAT_MBUF), a driver's to use (2 B) |  |
| `$F351` | 2 B | `basic` | `DSKBUF_PTR` | DISK-ONLY: word -> the DSKI$/DSKO$ sector buffer (2) |  |
| `$F351` | 2 B | `disk` | `DSKBUF_PTR` | word -> the DSKI$/DSKO$ sector buffer; the disk ROM writes it |  |
| `$F355` | 2 B | `disk` | `DPBLIST` | (2 B) the published DPB-pointer list's drive-A word (the CF-3300 has |  |
| `$F359` |  | `disk` | `W50A9_RET_HL` | HL on return: disk work-area pointer (DRVTBL+$11 region) |  |
| `$F365` |  | `disk` | `F365_STUB` | fixed disk-work-area slot-read stub (IN A,($A8);RET; M15 §7.1) |  |
| `$F368` | 21 B | `disk` | `WA_JMPTAB` | disk-work-area resident jump table ($F368-$F37C, 7 slots) |  |
| `$F37D` | 2 B | `disk` | `SYSTEM` | SYSTEM sysvar: BDOS entry-point word |  |

## The MSX standard work area (`$F380` and above)

| address | size | component | name(s) | purpose | inside |
|---|---|---|---|---|---|
| `$F380` |  | `basic` | `CLR_HIMEM_TOP` | 62336: highest address CLEAR accepts |  |
| `$F39A` | 20 B | `basic` | `USRTAB` | 20 B total, 10 USR jump vectors of 2 B each. |  |
| `$F3AE` |  | `basic` | `LINL40` | text columns for SCREEN 0 (WIDTH default) |  |
| `$F3AE` | 1 B | `disk` | `BD_LINL40` | MSX2 TH work area: LINL40, SCREEN 0's width (1 B) |  |
| `$F3AF` |  | `basic` | `LINL32` | text columns for SCREEN 1 (WIDTH default) |  |
| `$F3B0` |  | `basic` | `LINLEN` | current line length (active width) |  |
| `$F3B0` |  | `disk` | `LINLEN` | current line length = the active width (ditto) |  |
| `$F3B1` |  | `basic` | `CRTCNT` | number of text rows on the screen (MSX work area) |  |
| `$F3B2` |  | `basic` | `CLMLST` | PRINT's last comma-zone column: LINLEN - LINLEN MOD 14 - 14, |  |
| `$F3B3` | 2 B | `basic` | `BASETAB/TXTNAM` | BASE(0..19): 20 LE words, 4 groups of 5 (name, colour, |  |
| `$F3B5` | 2 B | `bios` | `TXTCOL` | BASE(1): color table address for SCREEN 0, unused? (ini:$0000) |  |
| `$F3B7` | 2 B | `basic` | `TXTCGP` | SCREEN 0 pattern generator base (2 B) |  |
| `$F3B9` | 2 B | `bios` | `TXTATR` | BASE(3): sprite attribute table address for SCREEN 0, unused (ini:$0000) used to initialize ATRBAS when SCREEN 0 is activated. Not used by name |  |
| `$F3BB` | 2 B | `bios` | `TXTPAT` | BASE(4): sprite pattern table address for SCREEN 0, unused (ini:$0000) used to initialize PATBAS when SCREEN 0 is activated. Not used by name |  |
| `$F3BD` | 2 B | `basic` | `T32NAM` | SCREEN 1 name table base (2 B) |  |
| `$F3BF` | 2 B | `bios` | `T32COL` | BASE(6): color table address for SCREEN 1 (ini:$2000) |  |
| `$F3C1` | 2 B | `basic` | `T32CGP` | SCREEN 1 pattern generator base (2 B) |  |
| `$F3C3` | 2 B | `bios` | `T32ATR` | BASE(8): sprite attribute table address for SCREEN 1 (ini:$1B00) used to initialize ATRBAS when SCREEN 1 is activated |  |
| `$F3C5` | 2 B | `bios` | `T32PAT` | BASE(9): sprite pattern table address for SCREEN 1 (ini:$0800) used to initialize PATBAS when SCREEN 1 is activated |  |
| `$F3C7` | 2 B | `bios` | `GRPNAM` | BASE(10): name table address for SCREEN 2 (ini:$1800) used to initialize NAMBAS when SCREEN 2 is activated |  |
| `$F3C9` | 2 B | `bios` | `GRPCOL` | BASE(11): color table address for SCREEN 2 (ini:$2000) |  |
| `$F3CB` | 2 B | `basic` | `GRPCGP` | SCREEN 2's pattern table VRAM address (2) |  |
| `$F3CD` | 2 B | `bios` | `GRPATR` | BASE(13): sprite attribute table address for SCREEN 2 (ini:$1B00) used to initialize ATRBAS when SCREEN 2 is activated |  |
| `$F3CF` | 2 B | `bios` | `GRPPAT` | BASE(14): sprite pattern table address for SCREEN 2 (ini:$3800) used to initialize PATBAS when SCREEN 2 is activated |  |
| `$F3D1` | 2 B | `bios` | `MLTNAM` | BASE(15): name table address for SCREEN 3 (ini:$0800) used to initialize NAMBAS when SCREEN 3 is activated |  |
| `$F3D3` | 2 B | `bios` | `MLTCOL` | BASE(16): color table address for SCREEN 3 (ini:$0000) the color table is unused in SCREEN 3. Not used by name |  |
| `$F3D5` | 2 B | `basic` | `MLTCGP` | SCREEN 3's pattern table VRAM address (2) |  |
| `$F3D7` | 2 B | `bios` | `MLTATR` | BASE(18): sprite attribute table address for SCREEN 3 (ini:$1B00) used to initialize ATRBAS when SCREEN 3 is activated |  |
| `$F3D9` | 2 B | `bios` | `MLTPAT` | BASE(19): sprite pattern table address for SCREEN 3 (ini:$3800) used to initialize PATBAS when SCREEN 3 is activated |  |
| `$F3DB` | 1 B | `basic` | `CLIKSW` | keyboard click: 0 = off, nonzero = on (1) |  |
| `$F3DC` |  | `basic` | `CSRY` | cursor row (1-based); the CSRLIN pseudo-variable reads it |  |
| `$F3DD` |  | `basic` | `CSRX` | cursor column (1-based); C-BIOS sysvars / PRINT comma zones |  |
| `$F3DE` |  | `basic` | `CNSDFG` | function-key display flag: $FF = shown, 0 = hidden |  |
| `$F3DE` |  | `disk` | `CNSDFG` | PUBLISHED (MSX2 TH): the function-key row shown (non-zero) |  |
| `$F3DF` | 8 B | `basic` | `RG0SAV` | VDP register 0..7 mirrors ($F3DF..$F3E6); RG1SAV = +1 |  |
| `$F3E0` |  | `basic` | `RG1SAV` | VDP register 1 mirror; bits 1..0 = SCREEN's sprite-size |  |
| `$F3E1` |  | `bios` | `RG2SAV` |  |  |
| `$F3E2` |  | `bios` | `RG3SAV` | Not used by name |  |
| `$F3E3` |  | `bios` | `RG4SAV` | Not used by name |  |
| `$F3E4` |  | `bios` | `RG5SAV` | Not used by name |  |
| `$F3E5` |  | `bios` | `RG6SAV` | Not used by name |  |
| `$F3E6` |  | `bios` | `RG7SAV` |  |  |
| `$F3E7` |  | `basic` | `STATFL` | VDP status-register copy kept by the frame ISR |  |
| `$F3E8` | 1 B | `bios` | `TRGFLG` | information about the joystick and space bar 7 6 5 4 3 2 1 0 \| \| \| \|       +-- Space bar, trig(0) (0 = pressed) \| \| \| +---------- Stick 1, Trigger 1… |  |
| `$F3E9` |  | `basic` | `FORCLR` | foreground colour |  |
| `$F3EA` |  | `basic` | `BAKCLR` | background colour |  |
| `$F3EB` |  | `basic` | `BDRCLR` | border colour |  |
| `$F3EC` | 3 B | `bios` | `MAXUPD` | Jump instruction used by Basic LINE command. The routines used are: RIGHTC, LEFTC, UPC and DOWNC. Not used by name |  |
| `$F3EF` | 3 B | `bios` | `MINUPD` | Jump instruction used by Basic LINE command. The routines used are: RIGHTC, LEFTC, UPC and DOWNC. Not used by name |  |
| `$F3F2` | 1 B | `basic` | `ATRBYT` | current graphics attribute / plot colour (1) |  |
| `$F3F3` |  | `basic` | `QUEUES` | (2) the queue table's address: QUETAB as the boot leaves it |  |
| `$F3F5` | 1 B | `bios` | `FRCNEW` | CLOAD flag =0 when CLOAD =255 when CLOAD? |  |
| `$F3F6` |  | `basic` | `SCNCNT` | key-scan countdown: the interrupt scans the keyboard when it reaches 0 (MSX work area) |  |
| `$F3F6` | 1 B | `disk` | `BD_SCNCNT` | MSX work area: SCNCNT, the key-scan countdown (1 B) |  |
| `$F3F7` | 1 B | `bios` | `REPCNT` | key repeat counter. Counts down every keyboard scan while the key buffer is empty. If it reaches 0, keyrepetition starts. If another key is pressed t… |  |
| `$F3F8` | 2 B | `basic` | `PUTPNT` | the key buffer's put pointer (2) |  |
| `$F3FA` | 2 B | `basic` | `GETPNT` | the key buffer's get pointer (2) |  |
| `$F3FA` | 2 B | `disk` | `KEY_GETPNT` | MSX work area GETPNT: the key buffer's get pointer (word); con_chk reads the |  |
| `$F3FC` | 2 B | `basic` | `CS120_LOW` | 1200-baud reference low-signal length word |  |
| `$F401` | 2 B | `basic` | `CS240_LOW` | 2400-baud reference low-signal length word |  |
| `$F406` | 2 B | `basic` | `ACT_LOW` | active low-signal length word (the live baud) |  |
| `$F408` | 2 B | `bios` | `HIGH_` | lengths of signal for 1 for the current speed of the tape system either equal to the content of F3FE-F3FF or the content of F403-F404 (ini: 38, 45). Not used by name |  |
| `$F40A` | 1 B | `bios` | `HEADER` | lengths of synchronization block for the current speed of the tape system either equal to the content of F400 or the content of F405 (ini: 15). Not used by name |  |
| `$F40B` | 2 B | `basic` | `ASPCT1` | published: the aspect ratio's 1st word -- $100 at the prompt (2) |  |
| `$F40D` | 2 B | `basic` | `ASPCT2` | published: the aspect ratio's 2nd word -- $100 at the prompt (2) |  |
| `$F40F` | 5 B | `bios` | `ENDPRG` | work area for the BASIC statement RESUME NEXT contains a fake end of basic program (ini: 58, 0, 0, 0, 0) |  |
| `$F414` | 1 B | `basic` | `ERRFLG` | 1 B: last error's MSX ERR code (0 = none yet). |  |
| `$F415` | 1 B | `basic` | `LPTPOS` | printer head column, 0-based (1) |  |
| `$F415` | 1 B | `disk` | `LPTPOS` | printer head column, 0-based (1) |  |
| `$F416` | 1 B | `basic` | `PRTFLG` | PUBLISHED: 1 while LPRINT or LLIST writes to the printer, else 0 (1) |  |
| `$F416` |  | `disk` | `PRTFLG` | PUBLISHED: OUTDO prints on the printer (not 0) or the screen |  |
| `$F417` |  | `basic` | `NTMSXP` |  |  |
| `$F418` | 1 B | `bios` | `RAWPRT` | switch indicating of printing routines should use raw-mode or should convert: =0 to convert tabs and unknown characters to spaces and remove graphica… |  |
| `$F419` | 2 B | `bios` | `VLZADR` | work area for the BASIC command VAL: contains address of character that has temporarily been replaced by 0 by VAL. Not used by name |  |
| `$F41B` | 1 B | `bios` | `VLZDAT` | work area for the BASIC command VAL: contains the character originally at the location of VLZADR. Not used by name |  |
| `$F41C` |  | `basic` | `CURLIN` | the number of the line that runs, $FFFF for a typed one and at the prompt |  |
| `$F41C` |  | `disk` | `CURLIN` | PUBLISHED (MSX2 TH): the line being run, $FFFF in direct mode |  |
| `$F41E` | 1 B | `basic` | `KBFMIN` | TOKBUF-1; a `:`, the byte before the direct-mode statement that SAVTXT names (1) |  |
| `$F41F` | 318 B | `basic` | `TOKBUF` | crunch buffer = the reference's KBUF (318 B) |  |
| `$F459` | 255 B | `disk` | `ED_LINE` | BUFIN builds the line here (in KBUF, idle under MSX-DOS), as the CF-3300 (evidence/AE_buftmpl_watch.out); 255 B max, to BUF $F55E | `basic` TOKBUF |
| `$F55D` | 1 B | `bios` | `BUFMIN` | byte used as first byte of BUF for input statements, giving them always an extra ',' (ini:44 == ','). Not used by name |  |
| `$F55E` |  | `basic` | `LINEBUF/STRSCR` | ASCII input line = the reference's BUF (LINEMAX B) (1 B) |  |
| `$F55E` | 1 B | `disk` | `BUF/LINEBUF` | ASCII input line = the reference's BUF (LINEMAX B) (1 B) |  |
| `$F562` | 15 B | `bios` | `SX` | used by bitblit routines to store the register data |  |
| `$F564` |  | `bios` | `SY` |  |  |
| `$F566` |  | `bios` | `DX` |  |  |
| `$F567` |  | `basic` | `GFX_DEXP` | $F567: the variable behind `=` or X in a DRAW or PLAY string, for the evaluator (40 B) |  |
| `$F568` |  | `basic` | `DISK_FCB/DISK_FCB_DRV/FLD_CUROFF` | DISK-ONLY: FIELD: the next field's first byte, in the channel's record at block+9 (2) |  |
| `$F568` |  | `disk` | `FLD_CUROFF` | DISK-ONLY: FIELD: the next field's first byte, in the channel's record at block+9 (2) |  |
| `$F569` |  | `basic` | `DISK_FCB_NAME` | DISK-ONLY: +1..+11: 8.3 name field (11 bytes) |  |
| `$F569` |  | `disk` | `DISK_FCB_NAME` | DISK-ONLY: +1..+11: 8.3 name field (11 bytes) |  |
| `$F56A` | 2 B | `basic` | `FLD_END` | DISK-ONLY: FIELD: the end of the channel's record, block+9+reclen -- ERR 50's bound (2) |  |
| `$F56A` | 2 B | `disk` | `FLD_END` | DISK-ONLY: FIELD: the end of the channel's record, block+9+reclen -- ERR 50's bound (2) |  |
| `$F56C` |  | `bios` | `NY` |  |  |
| `$F56E` |  | `bios` | `CDUMMY` |  |  |
| `$F56F` |  | `bios` | `ARG_` |  |  |
| `$F570` |  | `bios` | `L_OP` |  |  |
| `$F576` | 2 B | `disk` | `REC_NEW` | OPEN's LEN=, from H.NOFO to H.NULO: +14, the record size, of the name's block (2 B) |  |
| `$F578` | 12 B | `disk` | `NAM_NEW` | MEASURED: NAME's new name, drive first: +16 of the old name's block (12 B) |  |
| `$F58D` | 12 B | `disk` | `COPY_DST` | MEASURED: COPY's destination as typed, drive first (12 B) |  |
| `$F5B2` |  | `disk` | `BSV_STUB/FND_FCB` | the CALLF stub to bsv_go the name's parse returns through (5 B), in BUF |  |
| `$F5B7` | 1 B | `disk` | `BSV_VERB` | bit 7 = BSAVE, else BLOAD (1 B), in BUF |  |
| `$F5B8` | 1 B | `disk` | `BSV_DRV` | the drive (1 B), in BUF. Not yet in the name's block: the statement's text may stand there |  |
| `$F5D7` | 37 B | `disk` | `COPY_DFCB` | MEASURED: COPY's destination FCB (37 B) |  |
| `$F660` | 1 B | `bios` | `ENDBUF` | last usable byte of BUF |  |
| `$F661` | 1 B | `basic` | `TTYPOS` | BASIC's 0-based print column (1) |  |
| `$F661` |  | `disk` | `TTYPOS` | the column, from 0 (MSX standard work area) |  |
| `$F662` | 1 B | `bios` | `DIMFLG` | switch indicating during variable lookup for arrays, if this has not already been done for a DIM BASIC statement |  |
| `$F663` | 1 B | `basic` | `FACTYP/VALTYP_PUB` | 2=int / 3=string / 4=single / 8=double; also the type of a name just read (1) |  |
| `$F663` | 1 B | `disk` | `FACTYP` | 2=int / 3=string / 4=single / 8=double; also the type of a name just read (1) |  |
| `$F664` | 1 B | `bios` | `DORES` | workarea for coding of BASIC statements. switch indicating if keywords have to be encoded or not. E.g. in DATA fields they should not be encoded 0: e… |  |
| `$F665` | 1 B | `bios` | `DONUM` | workarea for coding of BASIC statements. swithc indication of numbers have to be encoded; values: $0: encode as const, $1: encode as line number, $FF… |  |
| `$F666` | 2 B | `bios` | `CONTXT` | work area for evaluation of expressions: contains address of first character after the code of the last evaluated expression |  |
| `$F668` | 1 B | `bios` | `CONSAV` | work area for evaluation of expressions: contains information byte about the encoding of the last evaluated constant number; value of this constant i… |  |
| `$F669` | 1 B | `bios` | `CONTYP` | work area for evaluation of expressions: contains type of last evaluated number constant; the value is in CONLO, for values of CONTYP, see VALTYP Str… |  |
| `$F66A` | 8 B | `bios` | `CONLO` | work area for evaluation of expressions: contains the value of the last evaluated number contant; value starts at F66A, and takes bytes as needed for… |  |
| `$F672` | 2 B | `basic` | `MEMSIZ` | MS-BASIC: top of string space = HIMEM - ((MAXF+1)*267 + 2), set by mem_set (basic/main.asm) (2) |  |
| `$F672` |  | `disk` | `MEMSIZ` | PUBLISHED: top of string space |  |
| `$F674` | 2 B | `basic` | `STKTOP` | MS-BASIC: top of BASIC's stack = MEMSIZ - the string space, set by mem_set (2) |  |
| `$F674` |  | `disk` | `STKTOP` | PUBLISHED: top of BASIC's stack |  |
| `$F676` |  | `basic` | `TXTTAB` | sysvar: pointer to the BASIC text base |  |
| `$F676` |  | `disk` | `TXTTAB` | sysvar: pointer to the BASIC text base |  |
| `$F678` | 2 B | `basic` | `TEMPPT` | published cursor: next free slot (2 B) |  |
| `$F678` |  | `disk` | `TEMPPT` | PUBLISHED: the next free temporary string descriptor |  |
| `$F67A` |  | `basic` | `TEMPPOOL` | TEMPST: low (deepest-push) address |  |
| `$F698` | 3 B | `basic` | `RVDESC/TEMPBASE` | $F698: high boundary (the pool's exclusive top) |  |
| `$F698` |  | `disk` | `DSCTMP` | PUBLISHED: the descriptor STRINI ($6627) fills, [length, address] |  |
| `$F69B` | 2 B | `basic` | `FRETOP` | heap low boundary; heap occupies (2 B) |  |
| `$F69B` |  | `disk` | `FRETOP` | the string heap's low boundary -- the work area ends below it |  |
| `$F69D` | 2 B | `bios` | `TEMP3` | temporary storage for administration of the basic interpreter. Not used by name |  |
| `$F69F` | 2 B | `bios` | `TEMP8` | temporary storage for garbage collection |  |
| `$F6A1` | 2 B | `bios` | `ENDFOR` | address of first byte in BASIC-code after last FOR statement |  |
| `$F6A3` | 2 B | `bios` | `DATLIN` | line number of last used line of DATA statements |  |
| `$F6A5` | 1 B | `bios` | `SUBFLG` | switch indicating if a variable is allowed to be an array variable. This is e.g. not allowed for the loop variable of a FOR statement 0 = allowed, 1… |  |
| `$F6A6` | 1 B | `bios` | `FLKINP` | switch indicating if currently a READ or INPUT statement is being executed |  |
| `$F6A7` | 2 B | `bios` | `TEMP` | temporary storage for administration of the basic interpreter |  |
| `$F6A9` | 1 B | `bios` | `PTRFLG` | switch indicating if there are still linenumber constants in the BASIC code that are encoded as pointers? |  |
| `$F6AA` | 1 B | `basic` | `AUTFLG` | the standard AUTO-mode flag: with it set INLIN reads the line from column 1 ; AUTO: the character shown behind the number (1) |  |
| `$F6AB` | 2 B | `bios` | `AUTLIN` | last generated AUTO line number |  |
| `$F6AD` | 2 B | `bios` | `AUTINC` | last used AUTO increment |  |
| `$F6AF` | 2 B | `basic` | `SAVTXT` | 2 B: the current statement, as MS-BASIC keeps it: the `:` before it (es_sep), or |  |
| `$F6B1` | 2 B | `basic` | `SAVSTK` | 2 B: SP anchor for the trap unwind (the reference's SAVSTK) |  |
| `$F6B1` |  | `disk` | `SAVSTK` | PUBLISHED: BASIC's saved stack pointer |  |
| `$F6B3` | 2 B | `basic` | `ERRLIN` | 2 B: last error's line number, or 65535 if it |  |
| `$F6B5` | 2 B | `basic` | `DOT` | 2 B: the line `.` names. Cold value 0 (init). |  |
| `$F6B7` | 2 B | `bios` | `ERRTXT` | work area of the error system; contains the address of the first byte of the statement that last failed; on failure it is stored with the content of… |  |
| `$F6B9` | 2 B | `basic` | `ONELIN` | 2 B: ON ERROR handler line's LINK address (the |  |
| `$F6BB` | 1 B | `basic` | `ONEFLG` | 1 B: $FF = currently inside a handler (no RESUME |  |
| `$F6BB` | 1 B | `disk` | `ONEFLG` | 1 B: $FF = currently inside a handler (no RESUME |  |
| `$F6BC` | 2 B | `bios` | `TEMP2` | temporary storage for the interpreter |  |
| `$F6BE` | 2 B | `bios` | `OLDLIN` | line number of last program break, reset at 0 at any program change |  |
| `$F6C0` | 2 B | `bios` | `OLDTXT` | address of first statement that is not executed due to a break |  |
| `$F6C2` | 2 B | `basic` | `VARTAB` | published: the program's end = where the variables begin (2 B) |  |
| `$F6C2` |  | `disk` | `VARTAB` | PUBLISHED: the program text's end, the simple variables' start |  |
| `$F6C4` | 2 B | `basic` | `ARYTAB` | published: scalar-region end == array base (2 B) |  |
| `$F6C6` | 2 B | `basic` | `STREND` | published: the first free byte above the arrays (2 B) |  |
| `$F6C6` |  | `disk` | `STREND` | PUBLISHED: the arrays' end -- CALL FORMAT's work area starts here |  |
| `$F6C8` | 2 B | `bios` | `DATPTR` | address where data needs to be searched at next READ statement |  |
| `$F6CA` | 26 B | `basic` | `DEFTBL` | per-letter default-type map, A..Z (26) -- |  |
| `$F6E4` | 2 B | `bios` | `PRMSTK` | contains address ; of previous parameter block on the stack needed for garbage collection |  |
| `$F6E6` | 2 B | `bios` | `PRMLEN` | amount of valid bytes in PARM1 |  |
| `$F6E8` | 100 B | `bios` | `PARM1` | contains definitions of the variables in the parameter lists of self defined functions |  |
| `$F74C` | 2 B | `bios` | `PRMDRV` | previous value of PRMSTK |  |
| `$F74E` | 2 B | `bios` | `PRMLN2` | number of valid bytes in PARM2 |  |
| `$F750` | 100 B | `bios` | `PARM2` | area used for calculation of values that end up in PARM1 |  |
| `$F7B4` | 1 B | `bios` | `PRMFLG` | switch indicating of while searching a variable name PARM1 has been looked at; 0 = no, 1 = yes |  |
| `$F7B5` | 2 B | `bios` | `ARYTA2` | address of first byte where it is no longer needed to search for a variable name; it is equal to ARYTAB when the normal variable area is searched, an… |  |
| `$F7B7` | 2 B | `bios` | `NOFUNS` | switch indicating if PARM1 contains a valid parameter block 0 = no, 1 = yes. Not used by name |  |
| `$F7B8` | 2 B | `bios` | `TEMP9` | temporary memory used while searching parameter blocks on the stack |  |
| `$F7BA` | 2 B | `bios` | `FUNACT` | counter of the nesting depth of the function being evaluated. Not used by name |  |
| `$F7BC` | 8 B | `bios` | `SWPTMP` | work area when executing the SWAP statement; the first variable is stored here |  |
| `$F7C4` | 1 B | `basic` | `TRACEFLAG` | = TRCFLG: TRON state, 175 = TRON / 0 = TROFF (1 B) |  |
| `$F7C5` |  | `basic` | `FBUFFR` | published: number-conversion buffer (43 B) |  |
| `$F7C6` |  | `basic` | `FOUTBUF/MATH_T` | HEX$, OCT$ and BIN$ make their digits here; the maths' three doubles (24) |  |
| `$F7CE` | 8 B | `basic` | `MATH_A` | the reduced argument (8) |  |
| `$F7D6` | 8 B | `basic` | `MATH_X` | SQR's argument, TAN's other half, ^'s y while LOG runs (8) |  |
| `$F7EA` | 2 B | `basic` | `MATH_N` | ^'s exponent (int16); the sign of ATN's argument (2) |  |
| `$F7EC` | 1 B | `basic` | `MATH_J` | a polynomial's coefficients left (1) |  |
| `$F7F0` |  | `bios` | `DECTMP` | Not used by name |  |
| `$F7F2` |  | `bios` | `DECTM2` | Not used by name |  |
| `$F7F4` | 1 B | `basic` | `FPD_N/NF_END` | where the text ends (its 0). It has room down to FBUFFR; the longest one is 46 |  |
| `$F7F6` |  | `basic` | `DAC/FAC` | = FAC; published decimal accumulator (FAC lives there) |  |
| `$F7F6` | 8 B | `disk` | `FAC` | float accumulator = DAC: value bytes as tokenised (8) |  |
| `$F7F8` | 2 B | `basic` | `STRPTR` | DAC+2: the descriptor [len:1][ptr:2] of the string in hand (2 bytes) | `disk` FAC |
| `$F7FE` |  | `basic` | `DACG` | the guard digits of each |  |
| `$F806` |  | `basic` | `FO_DIG/MP_T` | basic/numtext.asm: the digits, one a byte (14), the format byte and the exponent |  |
| `$F814` |  | `basic` | `NF_FORM` | the format byte |  |
| `$F815` |  | `basic` | `NF_EXP` | the exponent to show |  |
| `$F826` |  | `basic` | `MP_ACC` | fp_mul: the 28-digit product, packed, MSD first (14, and one for the shift) |  |
| `$F836` |  | `bios` | `HOLD2` | Not used by name |  |
| `$F83E` |  | `bios` | `HOLD` | Not used by name |  |
| `$F847` | 8 B | `disk` | `ARG` | PUBLISHED: the math pack's second operand (8 B) |  |
| `$F84F` |  | `basic` | `ARGG` |  |  |
| `$F857` |  | `basic` | `RNDX` | published 8 B seed; byte 0 reads 00 (1) |  |
| `$F858` | 7 B | `basic` | `RND_SEED` | packed BCD, MSD-first, 7 bytes ($F858..$F85E) |  |
| `$F85F` | 1 B | `basic` | `MAXF` | = MAXFIL: current MAXFILES ceiling (0..FCH_CEIL); default 1 (1) |  |
| `$F85F` |  | `disk` | `MAXFIL` | PUBLISHED: the highest file number (MAXFILES) |  |
| `$F860` | 2 B | `basic` | `FILTAB` | MS-BASIC: file-table pointer = MEMSIZ + 2; its next word (NULBUF) FILTAB + 2*(MAXF+1) + 9, kept live (file_tab) (4) |  |
| `$F860` | 2 B | `disk` | `FILTAB` | PUBLISHED: -> the file pointer table (its next word: NULBUF) |  |
| `$F862` |  | `disk` | `NULBUF` | PUBLISHED: -> file #0's buffer |  |
| `$F864` |  | `basic` | `PTRFIL` | PUBLISHED: the block of the file in use (2), 0 = none |  |
| `$F864` |  | `disk` | `PTRFIL` | PUBLISHED: -> the block of the file in use, 0 = none |  |
| `$F866` |  | `basic` | `FILNAM` | MS-BASIC: the 11-byte name BASIC parsed (8.3, blank-padded) |  |
| `$F866` | 11 B | `disk` | `FILNAM` | PUBLISHED: the 11-byte name BASIC parsed (8.3, blank-padded) |  |
| `$F867` | 7 B | `basic` | `SCAN_K` | SCANR's last SCREEN 2 run (2), FILNAM+1 $F867 as the VG-8020 keeps it | `disk` FILNAM |
| `$F871` | 11 B | `bios` | `FILNM2` | second filename if needed, e.g. the NAME command |  |
| `$F87C` |  | `disk` | `NLONLY` | PUBLISHED: not 0 while a program is loaded |  |
| `$F87D` |  | `disk` | `SAVEND` | PUBLISHED: BSAVE / BLOAD's end address |  |
| `$F87F` | 160 B | `bios` | `FNKSTR` | storage area for the text of the function keys 10x16 bytes, but strings need to be zero-terminated, soo maximum length of command is 15 characters |  |
| `$F91F` | 1 B | `basic` | `CGPNT` | published: the font's slot (1 B) then address (2 B) |  |
| `$F922` |  | `basic` | `NAMBAS` | name-table base of the current text mode (MSX work area) |  |
| `$F924` | 2 B | `bios` | `CGPBAS` | start address of the pattern table in the VRAM |  |
| `$F926` | 2 B | `basic` | `PATBAS` | the sprite pattern table's VRAM address (2) |  |
| `$F928` | 2 B | `basic` | `ATRBAS` | the sprite attribute table's VRAM address (2) |  |
| `$F92A` | 2 B | `basic` | `CLOC` | computed VRAM byte address of the current pixel (2) |  |
| `$F92C` | 1 B | `basic` | `CMASK` | MSB-first bit mask of the current pixel (1) |  |
| `$F92D` | 4 B | `bios` | `MINDEL` | work area for graphical calculations. Not used by name |  |
| `$F92F` |  | `bios` | `MAXDEL` | Not used by name |  |
| `$F931` | 2 B | `bios` | `ASPECT` | ratio of # of dots in the horizontal and vertical direction if = $0100 then ASPCT1 and ASPCT2 are used if < $0100 then it is the # of dots in one dir… |  |
| `$F933` | 1 B | `bios` | `CENCNT` | F934: ; distance, in # of dots from the center of the most distant point of the circle |  |
| `$F935` | 1 B | `bios` | `CLINEF` | switch indication if the start and/or end point need to be connected to the center bit 7: connect end point; 1 = yes bit 0: connect start point; 1 =… |  |
| `$F936` | 2 B | `bios` | `CNPNTS` | used during calculation of CIRCLE |  |
| `$F938` | 1 B | `bios` | `CPLOTF` | direction of drawing of circle: 00 = from CSTCNT towards CENCNT FF = from CENCNT towards CSTCNT |  |
| `$F939` | 2 B | `bios` | `CPCNT` | used during calculation of CIRCLE. Not used by name |  |
| `$F93B` | 2 B | `bios` | `CPCNT8` | ; contains the total # of dots of the full circle, even when only a part is drawn. Not used by name |  |
| `$F93D` | 2 B | `bios` | `CRCSUM` | used during calculation of CIRCLE |  |
| `$F93F` | 2 B | `bios` | `CSTCNT` | ; distance in dots from the center towards the closest circle point |  |
| `$F941` | 1 B | `bios` | `CSCLXY` | switch indicating if the X or Y direction needs to be streched: 0 = X, 1 = Y |  |
| `$F942` | 2 B | `basic` | `CSAVEA` | published: SCANR's run start, the CLOC of its first pixel (2 B) |  |
| `$F944` | 1 B | `basic` | `CSAVEM` | published: SCANR's run start, its CMASK (1 B) |  |
| `$F945` | 2 B | `bios` | `CXOFF` | horizontal distance towards the center. Not used by name |  |
| `$F947` | 2 B | `bios` | `CYOFF` | vertical distance towards the center. Not used by name |  |
| `$F949` | 1 B | `bios` | `LOHMSK` | leftmost position of protrusion towards the left |  |
| `$F94A` | 1 B | `bios` | `LOHDIR` | new workdirection for protrusion towards the left |  |
| `$F94B` | 2 B | `bios` | `LOHADR` | leftmost position of protrusion towards the left |  |
| `$F94D` | 1 B | `bios` | `LOHCNT` | size of protrusion towards the left |  |
| `$F94F` | 2 B | `bios` | `SKPCNT` | # of pixels that may be skipped |  |
| `$F951` | 2 B | `bios` | `MOVCNT` | # of movements |  |
| `$F953` | 1 B | `bios` | `PDIREC` | current direction; $40 = \/, $C0 = /\, $00 = stop |  |
| `$F954` | 1 B | `bios` | `LFPROG` | indicate if paint towards the left worked |  |
| `$F955` | 1 B | `bios` | `RTPROG` | indicate of a paint towards the right worked |  |
| `$F956` | 2 B | `bios` | `MCLTAB` | start address of a jumptable for subcommands contained in a string variable, used for both PLAY and DRAW where this systemvar points to either the PL… |  |
| `$F958` | 1 B | `bios` | `MCLFLG` | switch indication if MCLTAB is for PLAY or DRAW $0 = DRAW, $FF = PLAY |  |
| `$F959` | 6 B | `basic` | `QUETAB` | 4 x 6-byte ring descriptors (3 voice + 1 RS232) |  |
| `$F971` |  | `bios` | `QUEBAK` | Putback characters for queues. TODO: what purpose do these have exactly?. Not used by name |  |
| `$F975` | 128 B | `basic` | `VOICAQ` | voice-0 packet buffer (128 B) |  |
| `$F9F5` | 128 B | `basic` | `VOICBQ` | voice-1 packet buffer (128 B) |  |
| `$FA75` | 128 B | `basic` | `VOICCQ` | voice-2 packet buffer (128 B) |  |
| `$FAF5` |  | `bios` | `RS2IQ/DPPAGE` | in MSX2 the content of RS2IQ is used differently: |  |
| `$FAF6` |  | `bios` | `ACPAGE` |  |  |
| `$FAF7` | 1 B | `bios` | `AVCSAV` | AV control port value storage |  |
| `$FAF8` |  | `basic` | `EXBRSA` |  |  |
| `$FAF9` | 1 B | `bios` | `CHRCNT` | character count for ROMA-KANA |  |
| `$FAFA` | 2 B | `bios` | `ROMA` | character save for ROMA-KANA. Not used by name |  |
| `$FAFC` |  | `bios` | `MODE` | ROMA-KANA extension mode switch or VRAM size?? |  |
| `$FAFE` | 2 B | `bios` | `XSAVE` | x position for mouse or lightpen |  |
| `$FB00` | 2 B | `bios` | `YSAVE` | y position for mouse or lightpen |  |
| `$FB02` |  | `bios` | `LOGOPR` |  |  |
| `$FB20` | 1 B | `disk` | `HOKVLD` | bit 0: the EXTBIO hook ($FFCA) is valid, MSX2 TH work area (1 B) |  |
| `$FB21` | 1 B | `basic` | `DISKSLOT_OK` | nonzero = DISKSLOT valid (1 B; the disk ROM's drive count once INIT ran) |  |
| `$FB21` | 1 B | `disk` | `DISKSLOT_OK/DRVTBL_S` | nonzero = DISKSLOT valid (1 B; the disk ROM's drive count once INIT ran) |  |
| `$FB22` | 1 B | `basic` | `DISKSLOT` | disk ROM slot id for CALSLT (1) |  |
| `$FB29` | 3 B | `disk` | `DRVINT` | PUBLISHED: four entries, slot and address of the timer routine that was in H.TIMI before |  |
| `$FB35` | 1 B | `bios` | `PRSCNT` | status about the parsing of a PLAY string bit 7: only one time parsed; 1 = yes bit 1-0: number of parsed strings (0-3) |  |
| `$FB36` | 2 B | `bios` | `SAVSP` | storage of stack |  |
| `$FB38` |  | `basic` | `VOICEN` | voice currently being parsed (0..2) |  |
| `$FB39` | 2 B | `bios` | `SAVVOL` | storage of volume of a muted voice. Not used by name |  |
| `$FB3B` | 1 B | `bios` | `MCLLEN` | size of string being parsed (also used by DRAW) |  |
| `$FB3C` |  | `basic` | `MCLPTR` | address of the MML string being parsed (source cursor) |  |
| `$FB3E` |  | `basic` | `QUEUEN` | active queue # scratch (0..2) |  |
| `$FB3F` |  | `basic` | `MUSICF` | bitmask: bit v = voice v queue active (SET LAST) |  |
| `$FB40` |  | `basic` | `PLYCNT` | count of PLAY statements parsed, not yet executed |  |
| `$FB41` | 37 B | `basic` | `VCBA` | Voice Control Block, voice 0 (37 B) |  |
| `$FB66` |  | `basic` | `VCBB` | Voice Control Block, voice 1 |  |
| `$FB8B` |  | `basic` | `VCBC` | Voice Control Block, voice 2 |  |
| `$FBB0` | 1 B | `bios` | `ENSTOP` | switch indicating if software reset is enabled 0 = n, 1 = yes; can be used to reset BASIC by pressing SHIFT-CODE-GRAPH; does not erase the existing p…. Not used by name |  |
| `$FBB1` | 1 B | `basic` | `BASROM` | != 0: a protected ROM BASIC, not breakable (1) |  |
| `$FBB2` |  | `basic` | `LINTTB` | per-row continuation table, one byte per row: 0 = the row |  |
| `$FBCA` |  | `bios` | `FSTPOS` | FBCA-FBCB storage of location of cursor for INLIN and QINLIN FBCA: CSRY , FBCB: CSRX |  |
| `$FBCC` |  | `bios` | `CURSAV` | ASCII code of the character currently covered by the cursor TODO: is the name CURSAV or CODSAV ? |  |
| `$FBCD` | 1 B | `basic` | `FNKSWI` | function-key set shown: 1 = F1..F5 (1) |  |
| `$FBCE` | 10 B | `basic` | `FNKFLG` | 10 B, published: FNKFLG(n) = 1 while KEY(n) is ON, else 0 (OFF and |  |
| `$FBD8` | 1 B | `basic` | `TRAPPEND` | 1 B = ONGSBF, the published count of the events that wait for a trap that is ON (the BIOS adds |  |
| `$FBD9` | 1 B | `bios` | `CLIKFL` | flag indicating if a keyclick has already been generated, to avoid keyclicks for a key that generates two ASCII codes $00 = no click, $0F = click |  |
| `$FBDA` | 11 B | `basic` | `OLDKEY` | the key matrix as of the last scan, 11 B, active low (1) |  |
| `$FBE5` | 11 B | `basic` | `NEWKEY` | key matrix snapshot, 11 B (row 6 bit 0 = SHIFT) |  |
| `$FBF0` |  | `bios` | `KEYBUF` | keyboard buffer; each char entered via the keyboard ends up here |  |
| `$FC17` |  | `bios` | `LIMPNT` | LIMPNT: something about "key buffer pointer". Not used by name |  |
| `$FC18` | 40 B | `bios` | `LINWRK` | work area for processing the last typed line |  |
| `$FC40` | 8 B | `bios` | `PATWRK` | storage for the patter of an ASCII character used when writing an ASCII character in a graphical mode |  |
| `$FC48` | 2 B | `bios` | `BOTTOM` | lowest address of the RAM memory; initialized at startup and not changed normally |  |
| `$FC4A` | 2 B | `basic` | `HIMEM` | highest RAM address BASIC may use (2 bytes) |  |
| `$FC4A` |  | `disk` | `HIMEM` | the published BASIC ceiling (MSX2 Technical Handbook work area); lowered at init |  |
| `$FC4C` | 54 B | `basic` | `ZTRAP` | 18 entries * 3 B = 54 B ($FC4C..$FC81). Each entry = |  |
| `$FC9A` | 1 B | `basic` | `DISKOP_ERR` | DISK-ONLY: ERR code of the last DSKIO failure, 0 = none (1) |  |
| `$FC9A` | 1 B | `disk` | `DISKOP_ERR` | DISK-ONLY: ERR code of the last DSKIO failure, 0 = none (1) |  |
| `$FC9B` | 1 B | `basic` | `INTFLG` | STOP / CTRL-STOP latch (1) |  |
| `$FC9C` | 1 B | `bios` | `PADY` | last read Y-position of a touchpad |  |
| `$FC9D` | 1 B | `bios` | `PADX` | last read X-position of a touchpad |  |
| `$FC9E` |  | `basic` | `JIFFY` | MSX software clock, bumped by the timer ISR (MSX2 TH work area) |  |
| `$FC9E` |  | `disk` | `JIFFY` | MSX software clock, bumped by the timer ISR (MSX2 TH work area) |  |
| `$FCA0` | 2 B | `basic` | `INTVAL` | 2 B, published: the INTERVAL period in frames (ON INTERVAL=n) |  |
| `$FCA2` | 2 B | `basic` | `INTCNT` | 2 B, published: the interrupt's count to the next INTERVAL event; it counts every |  |
| `$FCA4` | 2 B | `bios` | `LOWLIM` | parameter used at tap input, given a value during reading of a headerblock from tape |  |
| `$FCA5` |  | `bios` | `WINWID` | Not used by name |  |
| `$FCA6` | 1 B | `basic` | `GRPHED/GRP_HDR` | 1 = a CHR$(1) header is pending on the GRP: channel (the next byte draws |  |
| `$FCA7` |  | `bios` | `ESCCNT` | FCA7 ESCCNT State of a state machine that handles the printing of escape sequences. A subset of the VT52 escape sequences is supported. values: $00:… |  |
| `$FCA8` | 1 B | `basic` | `INSFLG` | published insert-mode flag: $FF on, 0 off (1 B) |  |
| `$FCA9` |  | `basic` | `CSRSW` | cursor display: 0 = off, 1 = on |  |
| `$FCAA` | 1 B | `bios` | `CSTYLE` | shape of cursor; 0 = block; 1 = insert pressing the INS key changes the value of CSTYLE can be changed with escape sequences x4 and y4 |  |
| `$FCAB` |  | `bios` | `CAPST` | switch indicating if the CAPS-LOCK is on $00 = off, $FF = on (unofficial: $80 = perma-on) |  |
| `$FCAC` | 1 B | `bios` | `KANAST` | dead key control in non-japanese MSX models adds a mark on the next char pressed, if applicable 0 = no dead key 1 = dead key                => accent… |  |
| `$FCAD` | 1 B | `bios` | `KANAMD` | only used in japanese MSX models; it defines the used typeset (ini: $40) |  |
| `$FCAE` |  | `disk` | `FLBMEM` | PUBLISHED: 0 at a BLOAD, and at a BSAVE from RAM |  |
| `$FCAF` |  | `basic` | `SCRMOD` | current screen mode (0..3) |  |
| `$FCB0` |  | `bios` | `OLDSCR` |  |  |
| `$FCB1` |  | `bios` | `CASPRV` |  |  |
| `$FCB2` |  | `bios` | `BRDATR` |  |  |
| `$FCB3` | 2 B | `basic` | `GXPOS` | pending plot X (int16 LE) |  |
| `$FCB5` | 2 B | `basic` | `GYPOS` | pending plot Y (int16 LE) |  |
| `$FCB7` | 2 B | `basic` | `GRPACX` | last-referenced point X (int16 LE) |  |
| `$FCB9` | 2 B | `basic` | `GRPACY` | last-referenced point Y (int16 LE) |  |
| `$FCBB` |  | `bios` | `DRWFLG` |  |  |
| `$FCBC` |  | `bios` | `DRWSCL` |  |  |
| `$FCBD` |  | `bios` | `DRWANG` |  |  |
| `$FCBE` |  | `disk` | `RUNBNF` | PUBLISHED: BLOAD's ,R: its letter, else 0 |  |
| `$FCBF` |  | `disk` | `SAVENT` | PUBLISHED: BSAVE / BLOAD's execution address |  |
| `$FCC1` | 1 B | `basic` | `EXPTBL` | expanded-slot flags, 1 byte/primary, bit7 = expanded |  |
| `$FCC1` | 1 B | `disk` | `EXPTBL` | expanded-slot flags, 1 byte/primary, bit 7 = expanded |  |
| `$FCC5` |  | `disk` | `SLTTBL` | SLTTBL base: per-primary mirror of the secondary-slot regs |  |
| `$FCC9` |  | `disk` | `SLTATR` | MSX2 TH work area: a byte for each page of each slot |  |
| `$FD09` | 2 B | `disk` | `SLTWRK` | PUBLISHED: 2 B per slot x page, a ROM's work-area pointer (MSX2 TH work area) |  |
| `$FD89` | 16 B | `basic` | `PROCNM` | PUBLISHED: a CALL statement's name, 0-terminated, for an expansion ROM (16) |  |
| `$FD89` |  | `disk` | `PROCNM` | PUBLISHED: a CALL statement's name, 0-terminated (expansion-ROM STATEMENT handler) |  |
| `$FD99` |  | `disk` | `DEVICE` | PUBLISHED: the disk ROMs started so far in the ROM scan |  |
| `$FD9A` | 5 B | `bios` | `H_KEYI` | called at start of interrupt subroutine, before it has been checked if the interrupt was from VDP; used by e.g. RS232 |  |
| `$FD9F` | 5 B | `basic` | `H_TIMI` | timer-interrupt hook, 5-byte inter-slot call area |  |
| `$FD9F` |  | `disk` | `HOOK_LO/H_TIMI` | the timer interrupt: the motor's switch-off (ms_timi), then the earlier claim |  |
| `$FDA4` | 5 B | `bios` | `H_CHPU` | called at start of CHPUT(00A2) |  |
| `$FDA9` | 5 B | `bios` | `H_DSPC` | called at start of the subroutine drawing the cursor |  |
| `$FDAE` | 5 B | `bios` | `H_ERAC` | called at start of the subroutine that removes the cursor |  |
| `$FDB3` | 5 B | `bios` | `H_DSPF` | called at start of DSPFNK(00CF) |  |
| `$FDB8` | 5 B | `bios` | `H_ERAF` | called at start of ERAFNK(00CC) |  |
| `$FDBD` | 5 B | `bios` | `H_TOTE` | called at start of TOTEXT(00D2) |  |
| `$FDC2` | 5 B | `bios` | `H_CHGE` | called at start of CHGET(009F) |  |
| `$FDC7` | 5 B | `bios` | `H_INIP` | called at start of the subroutine that fills the pattern-table can be used to override the default ASCII patterns |  |
| `$FDCC` | 5 B | `bios` | `H_KEYC` | called at part of subroutine that decodes combined keystrokes like with CTRL/CODE/GRAPH/SHIFT to an ASCII code; can be used to override the working o… |  |
| `$FDD1` | 5 B | `bios` | `H_KYEA` | called at start of the subroutine that decodes single keystrokes can be used to override the working of the keyboard. Not used by name |  |
| `$FDD6` | 5 B | `bios` | `H_NMI` | called at start of NMI interrupt subroutine |  |
| `$FDDB` | 5 B | `bios` | `H_PINL` | called at start of PINLIN(00AE) |  |
| `$FDE0` | 5 B | `bios` | `H_QINL` | called at start of QINLIN(00B4) |  |
| `$FDE5` | 5 B | `bios` | `H_INLI` | called at start of INLIN(00B1) |  |
| `$FDEA` | 5 B | `bios` | `H_ONGO` | BASIC interpreter hook |  |
| `$FDEF` |  | `basic` | `H_DSKO/ex_dsko` | DSKO$ handler -- the CF-3300 claims $FDEF and does |  |
| `$FDEF` |  | `disk` | `H_DSKO` | DSKO$. Black-box on the CF-3300: un-claiming $FDEF |  |
| `$FDF4` |  | `basic` | `ex_set` |  |  |
| `$FDF9` |  | `basic` | `H_NAME/ex_name` | NAME handler |  |
| `$FDF9` |  | `disk` | `H_NAME` | NAME (channel verbs) |  |
| `$FDFE` |  | `basic` | `H_KILL/ex_kill` | KILL handler |  |
| `$FDFE` |  | `disk` | `H_KILL` | KILL |  |
| `$FE03` |  | `basic` | `ex_ipl` | IPL, CMD and an MSX1's SET are an extension's (evidence/hookadd_probe.out) |  |
| `$FE08` |  | `basic` | `H_COPY` | COPY handler (the standard slot) |  |
| `$FE08` |  | `disk` | `H_COPY` | COPY |  |
| `$FE0D` |  | `basic` | `ex_cmd` |  |  |
| `$FE12` |  | `basic` | `H_DSKF` | DSKF handler |  |
| `$FE12` |  | `disk` | `H_DSKF` | DSKF |  |
| `$FE17` |  | `basic` | `H_DSKI` | DSKI$ handler |  |
| `$FE17` |  | `disk` | `H_DSKI` | DSKI$ |  |
| `$FE1C` | 5 B | `bios` | `H_ATTR` | implementation hook for ATTR$ |  |
| `$FE21` |  | `basic` | `H_LSET/ex_lset` | LSET handler |  |
| `$FE21` |  | `disk` | `H_LSET` | LSET |  |
| `$FE26` |  | `basic` | `H_RSET/ex_rset` | RSET handler |  |
| `$FE26` |  | `disk` | `H_RSET` | RSET |  |
| `$FE2B` |  | `basic` | `H_FIELD/ex_field` | FIELD handler |  |
| `$FE2B` |  | `disk` | `H_FIELD` | FIELD |  |
| `$FE30` |  | `basic` | `H_MKI` | MKI$ handler (disk/kernel-date.asm hk_mki) |  |
| `$FE30` |  | `disk` | `H_MKI` | MKI$ |  |
| `$FE35` |  | `basic` | `H_MKS` | MKS$ handler |  |
| `$FE35` |  | `disk` | `H_MKS` | MKS$ |  |
| `$FE3A` |  | `basic` | `H_MKD` | MKD$ handler |  |
| `$FE3A` |  | `disk` | `H_MKD` | MKD$ |  |
| `$FE3F` |  | `basic` | `H_CVI` | CVI handler |  |
| `$FE3F` |  | `disk` | `H_CVI` | CVI |  |
| `$FE44` |  | `basic` | `H_CVS` | CVS handler |  |
| `$FE44` |  | `disk` | `H_CVS` | CVS |  |
| `$FE49` |  | `basic` | `H_CVD` | CVD handler |  |
| `$FE49` |  | `disk` | `H_CVD` | CVD |  |
| `$FE4E` |  | `disk` | `H_GETP` | MS-BASIC: the file block's address and mode |  |
| `$FE53` | 5 B | `bios` | `H_SETF` | called when PTRFIL(F864) is being given a new value |  |
| `$FE58` |  | `basic` | `H_NOFO` | OPEN's mode known: C = the mode, A = the file number, HL = the text after `AS n` |  |
| `$FE58` |  | `disk` | `H_NOFO` | MS-BASIC: OPEN's mode known (C), the text after `AS n` at HL |  |
| `$FE5D` |  | `basic` | `H_NULO` | open the file at the block HL: A = the drive, E = the mode, FILNAM = the name |  |
| `$FE5D` |  | `disk` | `H_NULO` | MS-BASIC: open the file at the block (E = the mode) |  |
| `$FE62` |  | `basic` | `H_NTFL` | close the file at the block HL (= PTRFIL) |  |
| `$FE62` |  | `disk` | `H_NTFL` | MS-BASIC: close the file at the block |  |
| `$FE67` |  | `basic` | `H_MERG` | LOAD / RUN / MERGE's name parsed: A = D = the drive, E = 1, HL = the text past it |  |
| `$FE6C` |  | `basic` | `H_SAVE` | SAVE's name parsed: as H_MERG |  |
| `$FE71` |  | `basic` | `H_BINS` | SAVE of the program tokenised, to the file at PTRFIL that NULO opened ($80) |  |
| `$FE71` |  | `disk` | `H_BINS` | MS-BASIC: SAVE of the program, tokenised |  |
| `$FE76` |  | `basic` | `H_BINL` | a tokenised program from the file at PTRFIL, opened by NULO; never returns |  |
| `$FE76` |  | `disk` | `H_BINL` | MS-BASIC: LOAD of a tokenised file |  |
| `$FE7B` |  | `basic` | `H_FILE/ex_files` |  |  |
| `$FE7B` |  | `disk` | `H_FILE` |  |  |
| `$FE80` |  | `basic` | `H_DGET` | GET / PUT handler |  |
| `$FE80` |  | `disk` | `H_DGET` | MS-BASIC: GET / PUT's record I/O, the block at HL |  |
| `$FE85` |  | `basic` | `H_FILO` | one byte to the output file at the block HL; BASIC pushed HL, DE, BC, AF (the byte) |  |
| `$FE85` |  | `disk` | `H_FILO` | MS-BASIC: one byte to an output file (the byte in the AF it pushed) |  |
| `$FE8A` |  | `basic` | `H_INDS` | the next byte of the input file at the block HL; BASIC pushed HL, DE, BC |  |
| `$FE8A` |  | `disk` | `H_INDS` | MS-BASIC: the next byte of an input file |  |
| `$FE8F` | 5 B | `bios` | `H_RSLF` | DISKBASIC entry for selecting the previous disk station for disk IO |  |
| `$FE94` | 5 B | `bios` | `H_SAVD` | DISKBASIC entry for remembering the current disk station |  |
| `$FE99` |  | `basic` | `H_LOC` | LOC of the file at the block HL, into DAC |  |
| `$FE99` |  | `disk` | `H_LOC` | MS-BASIC: LOC(n), the block at HL |  |
| `$FE9E` |  | `basic` | `H_LOF` | LOF of the file at the block HL, into DAC |  |
| `$FE9E` |  | `disk` | `H_LOF` | MS-BASIC: LOF(n) |  |
| `$FEA3` |  | `basic` | `H_EOF` | EOF of the file at the block HL, into DAC |  |
| `$FEA3` |  | `disk` | `H_EOF` | MS-BASIC: EOF(n) |  |
| `$FEA8` | 5 B | `bios` | `H_FPOS` | implementation hook for FPOS |  |
| `$FEAD` |  | `basic` | `H_BAKU` | give one byte (C) back to the input file at the block HL |  |
| `$FEAD` |  | `disk` | `H_BAKU` | MS-BASIC: give one byte back to an input file (C), HL = the block |  |
| `$FEB2` |  | `basic` | `H_PARD` | a file name's device prefix: HL = the name, A = E = its length |  |
| `$FEB2` |  | `disk` | `H_PARD` | MS-BASIC: a file name's device prefix |  |
| `$FEB7` |  | `basic` | `H_NODE` | the device of a name without one: A = $FF in, the device out |  |
| `$FEB7` |  | `disk` | `H_NODE` | MS-BASIC: the device of a name without one |  |
| `$FEBC` |  | `basic` | `H_POSD` | a name that starts with `*`: a disk ROM goes on at $6F1D, else Bad file name |  |
| `$FEBC` |  | `disk` | `H_POSD` | MS-BASIC: a name that starts with `*` (the NMS 1200 writes `inc sp / inc sp / jp $6F1D` here) |  |
| `$FEC1` | 5 B | `bios` | `H_DEVN` | called when searching a device by name. Not used by name |  |
| `$FEC6` | 5 B | `bios` | `H_GEND` | BASIC interpreter hook |  |
| `$FECB` |  | `basic` | `H_RUNC` | BASIC clears its program state: NEW / a typed line / RUN / the cold start |  |
| `$FECB` |  | `disk` | `H_RUNC` | BASIC clears its program state (NEW / a typed line / RUN / the cold start): |  |
| `$FED0` | 5 B | `bios` | `H_CLEA` | called when doing CLEAR |  |
| `$FED5` | 5 B | `bios` | `H_LOPD` | BASIC interpreter hook |  |
| `$FEDA` |  | `basic` | `H_STKE` | BASIC reset its stack (MSX2 TH hook list) |  |
| `$FEDA` |  | `disk` | `H_STKE` | BASIC's start-up is over, and each reset of its stack |  |
| `$FEDF` | 5 B | `bios` | `H_ISFL` | called at the start of ISFLIO(014A) |  |
| `$FEE4` |  | `basic` | `H_OUTD` | published hook OUTDO calls first (MSX2 TH hook table) |  |
| `$FEE9` | 5 B | `bios` | `H_CRDO` | BASIC interpreter hook |  |
| `$FEEE` | 5 B | `bios` | `H_DSKC` | BASIC interpreter hook |  |
| `$FEF3` | 5 B | `bios` | `H_DOGR` | called before a line of DRAW is drawn |  |
| `$FEF8` | 5 B | `bios` | `H_PRGE` | called at the end of a BASIC program |  |
| `$FEFD` |  | `basic` | `H_ERRP` | error-print hook |  |
| `$FEFD` |  | `disk` | `H_ERRP` | error-print hook: this ROM prints ERR 60..71 |  |
| `$FF02` |  | `basic` | `H_ERRF` | called next, and for a break, with HL = the text about to be printed. |  |
| `$FF07` |  | `basic` | `H_READ` | prompt printed ("Ok" / ZB) |  |
| `$FF0C` |  | `basic` | `H_MAIN` | about to read a line at command level |  |
| `$FF11` | 5 B | `bios` | `H_DIRD` | called when executing a BASIC statement in direct mode |  |
| `$FF16` | 5 B | `bios` | `H_FINI` | BASIC interpreter hook |  |
| `$FF1B` | 5 B | `bios` | `H_FINE` | BASIC interpreter hook |  |
| `$FF20` | 5 B | `bios` | `H_CRUN` | called while encoding a just typed BASIC statement |  |
| `$FF25` | 5 B | `bios` | `H_CRUS` | called while encoding a just typed BASIC statement |  |
| `$FF2A` | 5 B | `bios` | `H_ISRE` | called when a keyword has been found while encoding a just typed BASIC statement |  |
| `$FF2F` | 5 B | `bios` | `H_NTFN` | called when a function has been found while encoding a just typed BASIC statement |  |
| `$FF34` | 5 B | `bios` | `H_NOTR` | called when a non-keyword has been found while encoding a just typed BASIC statement |  |
| `$FF39` | 5 B | `bios` | `H_SNGF` | BASIC interpreter hook. Not used by name |  |
| `$FF3E` | 5 B | `bios` | `H_NEWS` | BASIC interpreter hook |  |
| `$FF43` | 5 B | `bios` | `H_GONE` | BASIC interpreter hook |  |
| `$FF48` |  | `basic` | `H_CHRG` | published hook CHRGTR calls first (MSX2 TH hook table) |  |
| `$FF4D` | 5 B | `bios` | `H_RETU` | BASIC interpreter hook |  |
| `$FF52` | 5 B | `bios` | `H_PRTF` | BASIC interpreter hook |  |
| `$FF57` | 5 B | `bios` | `H_COMP` | BASIC interpreter hook |  |
| `$FF5C` | 5 B | `bios` | `H_FINP` | BASIC interpreter hook |  |
| `$FF61` | 5 B | `bios` | `H_TRMN` | BASIC interpreter hook |  |
| `$FF66` | 5 B | `bios` | `H_FRME` | BASIC interpreter hook |  |
| `$FF6B` | 5 B | `bios` | `H_NTPL` | BASIC interpreter hook |  |
| `$FF70` | 5 B | `bios` | `H_EVAL` | called when calculating the value of an expression in BASIC |  |
| `$FF75` | 5 B | `bios` | `H_OKNO` | BASIC interpreter hook |  |
| `$FF7A` | 5 B | `bios` | `H_FING` | BASIC interpreter hook |  |
| `$FF7F` | 5 B | `bios` | `H_ISMI` | called when setting a value to a substring with MID$ |  |
| `$FF84` | 5 B | `bios` | `H_WIDT` | called when executing the WIDTH statement |  |
| `$FF89` | 5 B | `bios` | `H_LIST` | called when executing the LIST statement |  |
| `$FF8E` | 5 B | `bios` | `H_BUFL` | BASIC interpreter hook |  |
| `$FF93` | 5 B | `bios` | `H_FRQI` | BASIC interpreter hook |  |
| `$FF98` | 5 B | `bios` | `H_SCNE` | BASIC interpreter hook |  |
| `$FF9D` | 5 B | `bios` | `H_FRET` | BASIC interpreter hook |  |
| `$FFA2` | 5 B | `bios` | `H_PTRG` | called when looking up a variable in BASIC |  |
| `$FFA7` |  | `disk` | `HPHYD` | PHYDIO hook (5 RAM bytes, default C9) |  |
| `$FFAC` |  | `disk` | `H_FORM` | the BIOS FORMAT hook: H.FORM, MSX2 TH hook table; |  |
| `$FFB1` |  | `basic` | `H_ERRO` | PUBLISHED error hook: called on EVERY |  |
| `$FFB6` | 5 B | `bios` | `H_LPTO` | called at start of LPTOUT(00A5) |  |
| `$FFBB` | 5 B | `bios` | `H_LPTS` | called at start of LPTSTT(00A8) |  |
| `$FFC0` | 5 B | `bios` | `H_SCRE` | called when executing SCREEN |  |
| `$FFC5` | 5 B | `bios` | `H_PLAY` | called when executing PLAY |  |
| `$FFCA` | 15 B | `disk` | `EXTBIO` | the extended BIOS's hook, and DISINT ($FFCF) and ENAINT ($FFD4) behind it, MSX2 TH (15 B) |  |
| `$FFE7` | 16 B | `bios` | `RG8SAV` | storage of VDP 8-23 |  |
| `$FFF7` | 1 B | `bios` | `MAINSLOT` | slot address of main-rom |  |
| `$FFF9` |  | `basic` | `LINENO_CEIL` |  |  |
| `$FFFA` | 3 B | `bios` | `RG25SAV` | storage of VDP 25-27 |  |

