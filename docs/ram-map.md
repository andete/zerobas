<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The RAM map — every declared address, and what it is for

🔴 **GENERATED. Do not edit.** `make ram-map-doc` rewrites it from
`basic/sysvars.inc`, `sub/`, `disk/equates.inc` and `disk/*.asm`;
`make ram-map-check` fails if it has drifted. Change a cell's
comment, not this file.

Each row is ONE address. **Purpose is the author's own comment**,
quoted and truncated, never a paraphrase — a generated map that
summarises is a second place for the truth to drift.

🔴 **THREE THINGS THIS TABLE CANNOT TELL YOU**, and they are the
three that have cost this project days:

* **A cell addressed only as an offset in code has no `equ` and is
  not here at all.** Absence from this table is not emptiness.
* **A blank SIZE means the extent is not machine-readable** — it is
  pinned in `tools/ram-width-allow.txt` with the reason. It does
  NOT mean one byte.
* **A width can be present and WRONG.** `; 32 B … (word)` read as 2
  and `; (4 B each)` read as 4 for a 32-byte array, both on
  2026-09-21. No gate catches that; only reading does.

⚠️ **OVERLAP IS DESIGNED HERE.** The standalone disk ROM's buffers
sit on top of BASIC's cells on purpose, and the cassette buffers
sit inside both of main's disk buffers. The `also` column names the
other component's cell at the same address; the `inside` column
names the other component's BUFFER this address falls within. That
second one is the question a per-component map cannot answer.

* **basic** — 70 declared addresses in this project's own workspace `$E000..$F37F` (69 with a machine-readable width), plus **460** in the MSX standard work area at or above `$F380`.
* **disk** — 129 declared addresses in this project's own workspace `$E000..$F37F` (120 with a machine-readable width), plus **80** in the MSX standard work area at or above `$F380`.

## This project's own workspace (`$E000..$F37F`)

| address | size | component | name(s) | purpose | inside |
|---|---|---|---|---|---|
| `$E8AD` | 512 B | `basic` | `FAT_DBUF/FSECTOR_BUF` | DISK-ONLY: file data / read sector buffer ($E8AD..$EAAC) |  |
| `$E8AD` | 512 B | `disk` | `BD_LINE/FAT_DBUF/FSECTOR_BUF/SECTOR_BUF` | DISK-ONLY: file data / read sector buffer ($E8AD..$EAAC) |  |
| `$E8C6` | 1 B | `disk` | `BD_DAY` | the day, while the rest is parsed (1 B) | `basic` FAT_DBUF/FSECTOR_BUF |
| `$E8C7` | 1 B | `disk` | `BD_MON` | the month (1 B) -- MUST follow BD_DAY: | `basic` FAT_DBUF/FSECTOR_BUF |
| `$EAAD` | 512 B | `basic` | `FAT_MBUF/FWBUF` | DISK-ONLY: FAT/dir metadata sector buffer ($EAAD..$ECAC) |  |
| `$EAAD` | 512 B | `disk` | `FAT_MBUF/FWBUF/WBUF` | write-back FAT/dir sector buffer ($EAAD..$ECAC) = main FWBUF |  |
| `$ECA1` | 4 B | `disk` | `WRBLK_MULACC` | 32-bit product accumulator (LE) | `basic` FAT_MBUF/FWBUF |
| `$ECA5` | 4 B | `disk` | `WRBLK_MULOP` | 32-bit shifted-RS operand (LE), doubled each iteration | `basic` FAT_MBUF/FWBUF |
| `$ECA9` | 3 B | `disk` | `WRBLK_MULN` | 24-bit shifting copy of RR_start (bit tested each iteration) | `basic` FAT_MBUF/FWBUF |
| `$ECAD` | 1 B | `disk` | `FAT_SECPERCLUS` | sectors per cluster (byte) |  |
| `$ECAE` | 2 B | `disk` | `FAT_FATSTART` | first FAT sector (= reserved sectors) (word) |  |
| `$ECB0` | 2 B | `disk` | `FAT_FIRSTROOT` | first root-directory sector (word) |  |
| `$ECB2` | 2 B | `disk` | `FAT_TOTCLUS` | total clusters + 2, from fat_mount (word; D-WCACHE W1 -- |  |
| `$ECB4` | 2 B | `disk` | `FAT_FIRSTDATA` | first data sector (word) |  |
| `$ECB6` | 2 B | `disk` | `FAT_CURCLUS` | current cluster in the open file's chain (word) |  |
| `$ECB8` | 1 B | `disk` | `FAT_CLUSSEC` | sector index within current cluster (byte) |  |
| `$ECB9` | 2 B | `disk` | `FAT_FIRSTCLUS` | first cluster of the found file (word) |  |
| `$ECBB` | 4 B | `disk` | `FAT_FILESIZE` | file size in bytes (4-byte LE) |  |
| `$ECBF` | 1 B | `disk` | `FAT_PARITY` | 1 = odd cluster, 0 = even (FAT12 nibble pack) (1 B) |  |
| `$ECC0` | 2 B | `disk` | `FAT_BYTEIDX` | byte index within a FAT sector (word, 0..511) |  |
| `$ECC2` | 2 B | `disk` | `FAT_FATSEC` | FAT sector currently read (word) |  |
| `$ECC4` | 1 B | `disk` | `FAT_B0` | first FAT byte of a 12-bit entry (1 B) |  |
| `$ECC5` | 1 B | `disk` | `FAT_B1` | second FAT byte of a 12-bit entry (1 B) |  |
| `$ECC6` | 2 B | `disk` | `FAT_NAMEPTR` | -> 11-byte search name (word) |  |
| `$ECC8` | 2 B | `disk` | `FAT_DIRSEC` | current root-dir sector being scanned (word) |  |
| `$ECCA` | 2 B | `disk` | `FAT_DIRREM` | root-dir sectors remaining to scan (word) |  |
| `$ECCC` |  | `disk` | `BDOS_RECIDX` | next 128-byte record within SECTOR_BUF (0..4) |  |
| `$ECCD` | 2 B | `disk` | `BDOS_DTA` | current DTA pointer (word; default DTA_DEFAULT) |  |
| `$ED4F` | 4 B | `disk` | `BDOS_BYTESLEFT` | bytes of the open file not yet delivered (4-byte LE) |  |
| `$ED53` | 1 B | `disk` | `BDOS_WRMODE` | 1 = a file is open for sequential write (byte) |  |
| `$ED54` | 2 B | `disk` | `BDOS_WRCLUS/FWR_CLUS` | chain-tail cluster currently being filled (word) |  |
| `$ED56` | 2 B | `disk` | `BDOS_WRFIRST/FWR_FIRST` | file's first cluster, 0 until first allocated (word) |  |
| `$ED58` | 1 B | `disk` | `BDOS_WRSECIDX/FWR_SECIDX` | sector index within the current cluster (byte) |  |
| `$ED59` | 2 B | `disk` | `BDOS_WRBUFLEN/FWR_BUFLEN` | bytes of the current sector in SECTOR_BUF (word, 0..512); a SEQWRITE file's are on disk already (D-SEQMIX) |  |
| `$ED5B` | 4 B | `disk` | `BDOS_WRBYTES/FWR_BYTES` | total bytes written so far = final file size (4-byte LE) |  |
| `$ED5F` | 2 B | `disk` | `BDOS_DIRSEC/FWR_DIRSEC` | logical sector holding the open file's dir entry (word) |  |
| `$ED61` | 2 B | `disk` | `BDOS_DIROFF/FWR_DIROFF` | byte offset of that dir entry within its sector (word) |  |
| `$ED63` | 2 B | `disk` | `FAT_WRTMP` | transient scratch for the FAT12 write helpers (word) |  |
| `$ED65` |  | `disk` | `FAT_WRTMP2` | second transient (free-cluster scan cached sector) |  |
| `$ED67` | 1 B | `disk` | `FAT_NUMFATS` | number of FAT copies (byte; from BPB +16) (1 B) |  |
| `$ED68` | 2 B | `disk` | `FAT_SECPERFAT` | sectors per FAT copy (word; from BPB +22) |  |
| `$ED6B` | 2 B | `disk` | `BDOS_SRCHIDX` | runtime dir-search cursor (word; M19) |  |
| `$ED6D` | 1 B | `disk` | `BOOT_SV_A8/RRND_RECSEC` | r0 & 3 (record-in-sector) across the sector-seek loop (1 B) |  |
| `$ED6E` | 1 B | `disk` | `BOOT_SV_SEC/RRND_CLUSSEC` | FAT_CLUSSEC-1 across the cluster->sector multiply loop (1 B) |  |
| `$ED79` |  | `disk` | `FREAD_LEFT/RDBLK_REQ` | records requested (HL on entry) (word) |  |
| `$ED7B` | 2 B | `disk` | `RDBLK_RECSIZE` | record size from FCB+14 (word) |  |
| `$ED7D` | 2 B | `disk` | `RDBLK_DONE` | records delivered so far (word; = HL on return) |  |
| `$ED7F` | 2 B | `disk` | `RDBLK_CNT` | bytes left in the current record (word) |  |
| `$ED81` | 2 B | `disk` | `FREAD_OFF/RDBLK_BUFPOS` | byte index within FAT_DBUF (0..512) (word) |  |
| `$ED83` | 2 B | `disk` | `RDBLK_DST` | current DTA write pointer (word; from BDOS_DTA) |  |
| `$ED85` | 2 B | `disk` | `P1_DEST` | saved page-1 destination word (dskio bounce path) |  |
| `$ED87` | 4 B | `disk` | `COPY_STAMP/WRBLK_REC` | $ED87..$ED8A: Disk BASIC COPY's SOURCE time/date (+22..25), carried to the |  |
| `$ED8A` | 1 B | `disk` | `WRBLK_RECSEC` | wrblk_seek's sector-in-cluster (D-WRBLKSEEK; its old record-in-sector use died with D-WRBLKRS) (1 B) |  |
| `$ED8B` | 2 B | `disk` | `DPSAVE_SP/WRBLK_RS` | hk_dpsave's SP, so sv_load_error ABORTS the SAVE (D-DISKFULL). |  |
| `$ED8D` | 2 B | `disk` | `WRBLK_CNT` | D-WRBLKRS: BYTES still to write this call (word, counts down to 0) |  |
| `$ED8F` | 2 B | `disk` | `WRBLK_REQ` | the ORIGINAL requested count (word; HL is pinned-preserved |  |
| `$ED91` | 2 B | `disk` | `WRBLK_PREVCLUS` | cluster before the current step's advance/allocate (word); |  |
| `$ED93` | 2 B | `disk` | `WRBLK_KEEPCNT` | shrink path: clusters-to-keep walk countdown (word) |  |
| `$ED95` | 2 B | `disk` | `WRBLK_NEXTCLUS` | shrink path: next cluster to free, saved across the |  |
| `$ED97` | 1 B | `disk` | `WRBLK_CURVALID` | byte: 0 = iterator not yet positioned this call (1 B) |  |
| `$ED98` | 2 B | `disk` | `WRBLK_CURSEC` | word: sector-in-file the iterator currently sits |  |
| `$ED9A` | 2 B | `disk` | `FAT_ALLOCHINT` | next cluster to try in fat_alloc_cluster's scan (word) |  |
| `$ED9C` | 3 B | `disk` | `RDBLK_RRSTART` | k_47B2 entry RR, FCB+33..35 (24-bit, 3 bytes) |  |
| `$ED9F` | 20 B | `disk` | `DRV_TRAMP` | 4 CALLF trampolines, 5 bytes each ($ED9F-$EDB2; |  |
| `$EDB3` | 2 B | `disk` | `BDOS_SEQREC` | records delivered so far by RDSEQ (K, word) |  |
| `$EDB5` | 2 B | `disk` | `DBUF_PTR` | word -> the 512-byte DATA/sector buffer |  |
| `$EDB7` | 2 B | `disk` | `MBUF_PTR` | word -> the 512-byte FAT/dir METADATA buffer |  |
| `$EDB9` | 1 B | `basic` | `FAT_DEFER` | DISK-ONLY: deferred-FAT-write flag, read only by the FAT body (1) |  |
| `$EDB9` | 1 B | `disk` | `FAT_DEFER` | (1) |  |
| `$EDBA` | 1 B | `basic` | `FAT_FCACHE` | DISK-ONLY: the FAT sector in FAT_MBUF during a LOAD (FAT_DEFER bit 7) (1) |  |
| `$EDBA` | 1 B | `disk` | `FAT_FCACHE` | (1) |  |
| `$EDBB` | 2 B | `disk` | `RND_HSEC` | (2) word |  |
| `$EDBD` | 2 B | `basic` | `DSK_STAMP` | DISK-ONLY: JIFFY at the last sector command (fdc_prep; DSKCHG's clock, D-DSKCHG; after disk.rom's RND_HSEC $EDBB) (2) |  |
| `$EDBD` | 2 B | `disk` | `DSK_STAMP` | (2) |  |
| `$EDFD` | 1 B | `basic` | `FAT_SECPERCLUS` | DISK-ONLY: sectors per cluster (byte) |  |
| `$EDFE` | 2 B | `basic` | `FAT_FATSTART` | DISK-ONLY: first FAT sector (= reserved sectors) (word) |  |
| `$EE00` | 2 B | `basic` | `FAT_FIRSTROOT` | DISK-ONLY: first root-directory sector (word) |  |
| `$EE02` | 2 B | `basic` | `FAT_TOTCLUS` | DISK-ONLY: total clusters + 2, from fat_mount (word; D-WCACHE W1 -- |  |
| `$EE04` | 2 B | `basic` | `FAT_FIRSTDATA` | DISK-ONLY: first data sector (word) |  |
| `$EE06` | 2 B | `basic` | `FAT_CURCLUS/FCH_STATE0` | DISK-ONLY: current cluster in the open file's chain (word) |  |
| `$EE08` | 1 B | `basic` | `FAT_CLUSSEC` | DISK-ONLY: sector index within current cluster (byte) |  |
| `$EE09` | 2 B | `basic` | `FAT_FIRSTCLUS` | DISK-ONLY: first cluster of the found file (word) |  |
| `$EE0B` | 4 B | `basic` | `FAT_FILESIZE` | DISK-ONLY: file size in bytes (4-byte LE) |  |
| `$EE0F` | 1 B | `basic` | `FAT_NUMFATS` | DISK-ONLY: number of FAT copies (byte; from BPB +16) (1 B) |  |
| `$EE10` | 2 B | `basic` | `FAT_SECPERFAT` | DISK-ONLY: sectors per FAT copy (word; from BPB +22) |  |
| `$EE12` | 1 B | `basic` | `FAT_PARITY` | DISK-ONLY: 1 = odd cluster, 0 = even (FAT12 nibble pack) (1 B) |  |
| `$EE13` | 2 B | `basic` | `FAT_BYTEIDX` | DISK-ONLY: byte index within a FAT sector (word, 0..511) |  |
| `$EE15` | 2 B | `basic` | `FAT_FATSEC` | DISK-ONLY: FAT sector currently read (word) |  |
| `$EE17` | 1 B | `basic` | `FAT_B0` | DISK-ONLY: first FAT byte of a 12-bit entry (1 B) |  |
| `$EE18` | 1 B | `basic` | `FAT_B1` | DISK-ONLY: second FAT byte of a 12-bit entry (1 B) |  |
| `$EE19` | 2 B | `basic` | `FAT_NAMEPTR` | DISK-ONLY: -> 11-byte search name (word) |  |
| `$EE1B` | 2 B | `basic` | `FAT_DIRSEC` | DISK-ONLY: current root-dir sector being scanned (word) |  |
| `$EE1D` | 2 B | `basic` | `FAT_DIRREM` | DISK-ONLY: root-dir sectors remaining to scan (word) |  |
| `$EE1F` | 2 B | `basic` | `FAT_WRTMP` | DISK-ONLY: transient scratch for the FAT12 write helpers (word) |  |
| `$EE21` | 2 B | `basic` | `FAT_WRTMP2` | DISK-ONLY: second transient (free-cluster scan cached sector) (2 B) |  |
| `$EE23` | 2 B | `basic` | `FREAD_OFF` | DISK-ONLY: next byte index within FSECTOR_BUF (0..512) (word) |  |
| `$EE25` | 4 B | `basic` | `FREAD_LEFT` | DISK-ONLY: bytes of the open file still undelivered (4-byte LE) |  |
| `$EE29` | 2 B | `basic` | `FWR_CLUS` | DISK-ONLY: chain-tail cluster currently being filled (word) |  |
| `$EE2B` | 2 B | `basic` | `FWR_FIRST` | DISK-ONLY: file's first cluster, 0 until first allocated (word) |  |
| `$EE2D` | 1 B | `basic` | `FWR_SECIDX` | DISK-ONLY: sector index within the current cluster (byte) |  |
| `$EE2E` | 2 B | `basic` | `FWR_BUFLEN` | DISK-ONLY: bytes currently buffered in FSECTOR_BUF (word, 0..512) |  |
| `$EE30` | 4 B | `basic` | `FWR_BYTES` | DISK-ONLY: total bytes written so far = final file size (4-byte LE) |  |
| `$EE34` | 2 B | `basic` | `FWR_DIRSEC` | DISK-ONLY: logical sector holding the open file's dir entry (word) |  |
| `$EE36` | 2 B | `basic` | `FWR_DIROFF` | DISK-ONLY: byte offset of that dir entry within its sector (word) |  |
| `$EE4D` | 32 B | `basic` | `FCH_RECLENS` | DISK-ONLY: 32 B ($EE4D..$EE6C). ~~$EA92..$EAFF free (110 B)~~ |  |
| `$EE4D` | 32 B | `disk` | `FCH_RECLENS` | DISK-ONLY: 32 B ($EE4D..$EE6C). ~~$EA92..$EAFF free (110 B)~~ |  |
| `$EE77` | 2 B | `basic` | `GP_SRC` | DISK-ONLY: pass cursor into FSECTOR_BUF (2) |  |
| `$EE77` | 2 B | `disk` | `GP_SRC` | DISK-ONLY: pass cursor into FSECTOR_BUF (2) |  |
| `$EE79` | 2 B | `basic` | `GP_LEFT` | DISK-ONLY: record bytes still to move, ends $EA3E (2 B) |  |
| `$EE79` | 2 B | `disk` | `GP_LEFT` | DISK-ONLY: record bytes still to move, ends $EA3E (2 B) |  |
| `$EE7D` | 4 B | `basic` | `GP_RECNO` | DISK-ONLY: 4 B ($EE7D..$EE80): GET / PUT's record number, |  |
| `$EE7D` | 4 B | `disk` | `GP_RECNO` | DISK-ONLY: 4 B ($EE7D..$EE80): GET / PUT's record number, |  |
| `$EEC3` | 2 B | `basic` | `FLD_CUROFF` | DISK-ONLY: FIELD: the next field's first byte, in the channel's record at block+9 (2) |  |
| `$EEC3` | 2 B | `disk` | `FLD_CUROFF` | DISK-ONLY: FIELD: the next field's first byte, in the channel's record at block+9 (2) |  |
| `$EEC6` | 1 B | `basic` | `LRSET_JUST` | DISK-ONLY: LSET/RSET: the verb's token, bit 0 = right-justify (1) |  |
| `$EEC6` | 1 B | `disk` | `LRSET_JUST` | DISK-ONLY: LSET/RSET: the verb's token, bit 0 = right-justify (1) |  |
| `$EEC7` | 1 B | `basic` | `LRSET_W` | DISK-ONLY: LSET/RSET: destination field width (1) |  |
| `$EEC8` | 2 B | `basic` | `LRSET_DEST` | DISK-ONLY: LSET/RSET: destination ADDRESS of the store (2). (2 B) |  |
| `$EEEE` | 11 B | `basic` | `COPY_SRC` | DISK-ONLY: the source's 11-byte 8.3 name field |  |
| `$EEEE` | 11 B | `disk` | `COPY_SRC` | DISK-ONLY: the source's 11-byte 8.3 name field |  |
| `$EEF9` | 2 B | `basic` | `COPY_CLUS` | DISK-ONLY: the source's first cluster (word) |  |
| `$EEF9` | 2 B | `disk` | `COPY_CLUS` | DISK-ONLY: the source's first cluster (word) |  |
| `$EEFB` | 4 B | `basic` | `COPY_LEFT` | DISK-ONLY: bytes still to copy (4-byte LE) |  |
| `$EEFB` | 4 B | `disk` | `COPY_LEFT` | DISK-ONLY: bytes still to copy (4-byte LE) |  |
| `$EF42` | 1 B | `basic` | `SCAN_PRIM` | BOOT-ONLY: primary slot currently being scanned (1) |  |
| `$EF43` | 1 B | `basic` | `SCAN_SLOT` | BOOT-ONLY: candidate slot id for RDSLT/CALSLT (1) |  |
| `$EF44` | 2 B | `basic` | `SCAN_INIT` | BOOT-ONLY: candidate ROM's INIT entry address (2) |  |
| `$EF46` | 2 B | `basic` | `SCAN_IY` | BOOT-ONLY: CALSLT slot word: high byte = slot (IYh) (2) |  |
| `$EF48` |  | `basic` | `DISK_FCB/DISK_FCB_DRV` | +0: drive code (0=default,1=A,2=B); read only by the FCB header stamp (D-FCBHDR) |  |
| `$EF48` | 1 B | `disk` | `DK_FCB_DRV` | DISK_FCB+0 (basic/sysvars.inc DISK_FCB_DRV) (1 B) |  |
| `$EF49` | 11 B | `basic` | `DISK_FCB_NAME` | DISK-ONLY: +1..+11: 8.3 name field (11 bytes) |  |
| `$EF49` | 11 B | `disk` | `DISK_FCB_NAME` | DISK-ONLY: +1..+11: 8.3 name field (11 bytes) |  |
| `$EF59` | 2 B | `basic` | `DSV_PTR` | DISK-ONLY: SAVE: current source byte pointer (2) |  |
| `$EF59` | 2 B | `disk` | `DSV_PTR` | DISK-ONLY: SAVE: current source byte pointer (2) |  |
| `$EF5B` | 2 B | `basic` | `DSV_END` | DISK-ONLY: SAVE/BSAVE: last source byte addr, inclusive (2) |  |
| `$EF5B` | 2 B | `disk` | `DSV_END` | DISK-ONLY: SAVE/BSAVE: last source byte addr, inclusive (2) |  |
| `$EF61` | 1 B | `basic` | `FMT_GEOMSEL` | DISK-ONLY: main -> tenant: 0 = 360k, 1 = 720k (1) |  |
| `$EF61` | 1 B | `disk` | `FMT_GEOMSEL` | DISK-ONLY: main -> tenant: 0 = 360k, 1 = 720k (1) |  |
| `$EF62` | 1 B | `basic` | `FMT_RESULT` | DISK-ONLY: tenant -> main: 0 = ok, 1 = DSKIO write error (1) |  |
| `$EF62` | 1 B | `disk` | `FMT_RESULT` | DISK-ONLY: tenant -> main: 0 = ok, 1 = DSKIO write error (1) |  |
| `$EF63` | 1 B | `basic` | `FILES_ENTIDX` | DISK-ONLY: FILES: dir entry index 0..15 within a sector (1) |  |
| `$EF63` | 1 B | `disk` | `FILES_ENTIDX` | DISK-ONLY: FILES: dir entry index 0..15 within a sector (1) |  |
| `$EFFE` | 27 B | `disk` | `P1_BLIT` | installed blit routine (27 B, D-TPAPTAIL (b); D-IFFREAD2) -- declared |  |
| `$F019` | 2 B | `basic` | `FLD_END` | DISK-ONLY: FIELD: the end of the channel's record, block+9+reclen -- ERR 50's bound (2) |  |
| `$F019` | 2 B | `disk` | `FLD_END` | DISK-ONLY: FIELD: the end of the channel's record, block+9+reclen -- ERR 50's bound (2) |  |
| `$F07B` | 2 B | `basic` | `GP_SEC` | DISK-ONLY: file logical-sector index of the record (2) |  |
| `$F07B` | 2 B | `disk` | `GP_SEC` | DISK-ONLY: file logical-sector index of the record (2) |  |
| `$F07D` | 2 B | `basic` | `GP_WITHIN` | DISK-ONLY: byte offset of the record within its sector (0/256, 2) (2 B) |  |
| `$F07D` | 2 B | `disk` | `GP_WITHIN` | DISK-ONLY: byte offset of the record within its sector (0/256, 2) (2 B) |  |
| `$F07F` | 2 B | `basic` | `GP_CLUS` | DISK-ONLY: current cluster during the chain walk (2) |  |
| `$F07F` | 2 B | `disk` | `GP_CLUS` | DISK-ONLY: current cluster during the chain walk (2) |  |
| `$F081` | 2 B | `basic` | `GP_CLIDX` | DISK-ONLY: cluster steps still to walk (2) |  |
| `$F081` | 2 B | `disk` | `GP_CLIDX` | DISK-ONLY: cluster steps still to walk (2) |  |
| `$F083` | 1 B | `basic` | `GP_SECINCL` | DISK-ONLY: sector index within the final cluster (1) |  |
| `$F083` | 1 B | `disk` | `GP_SECINCL` | DISK-ONLY: sector index within the final cluster (1) |  |
| `$F084` | 2 B | `basic` | `GP_PHYS` | DISK-ONLY: resolved absolute physical sector (2) |  |
| `$F084` | 2 B | `disk` | `GP_PHYS` | DISK-ONLY: resolved absolute physical sector (2) |  |
| `$F088` | 1 B | `basic` | `GP_FLAGS` | DISK-ONLY: bit0 = extend (PUT allocates; GET does not) (1) |  |
| `$F088` | 1 B | `disk` | `GP_FLAGS` | DISK-ONLY: bit0 = extend (PUT allocates; GET does not) (1) |  |
| `$F097` | 1 B | `basic` | `FMT_SEC` | DISK-ONLY: CALL FORMAT: current sector index being written (1) |  |
| `$F098` | 2 B | `basic` | `FMT_DESC` | DISK-ONLY: CALL FORMAT: chosen geometry descriptor pointer (2) |  |
| `$F09A` | 2 B | `basic` | `GP_RECLEN` | DISK-ONLY: active channel's record length (word), loaded per calc |  |
| `$F09A` | 2 B | `disk` | `GP_RECLEN` | DISK-ONLY: active channel's record length (word), loaded per calc |  |
| `$F09D` | 1 B | `basic` | `FILES_HASPAT` | DISK-ONLY: FILES: 1 = a filespec pattern is in DISK_FCB_NAME (1) |  |
| `$F09D` | 1 B | `disk` | `FILES_HASPAT` | DISK-ONLY: FILES: 1 = a filespec pattern is in DISK_FCB_NAME (1) |  |
| `$F195` | 18 B | `disk` | `DRVA_DPB/INIT_HIMEM` | INIT's (first) claim: the CF-3300's HIMEM at its H.RUNC entry, |  |
| `$F1AA` |  | `disk` | `W50A9_RET_DE` | DE (= IX) on return: disk work-area pointer |  |
| `$F1C9` |  | `disk` | `RES_PRINT` | resident $-string print routine the kernel CALLs (§8.28) |  |
| `$F23B` | 1 B | `disk` | `PRN_ECHO` | (1 B) the printer-echo flag: Ctrl-P 1, Ctrl-N 0 (D-BUFINCTL, AE_prnflag.out; M27) |  |
| `$F23C` | 1 B | `disk` | `VERIFY_F` | (1 B) (was $F1C5; a fixed-area byte nothing else writes -- MSX-DOS session watched) BDOS VERIFY: 0 off, else on -- verify_body stores E, INIT clears… |  |
| `$F23D` | 2 B | `disk` | `DOS_DTAPTR` | disk work-area current-DTA cache (word, LE; M19) |  |
| `$F242` | 1 B | `disk` | `W50A9_WRKB` | the one work-area cell $50A9 clears (semantic: black-box) (1 B) |  |
| `$F247` | 1 B | `disk` | `CURDRV_CELL` | current-drive index ($00=A:); read by $50C4 (M18) (1 B) |  |
| `$F24E` |  | `disk` | `RES_STUBS` | no-op segment-hook stub table base (§8.29) |  |
| `$F2B8` |  | `disk` | `RES_STUBS_END` | one past the last stub ($F2B7); $F2B8+ = kernel data (§8.61) |  |
| `$F313` | 1 B | `disk` | `DSK_MEDIA` | D-SIDES: the media ID DSKIO seats sectors by (bit 0 two sides, bit 1 8 a track) (1 B) |  |
| `$F314` | 1 B | `disk` | `FDC_IFF` | saved caller IFF2 across a sector op (1 = was EI) (1 B) |  |
| `$F315` | 1 B | `disk` | `FDC_CNT` | remaining sector count (1 B) |  |
| `$F316` | 2 B | `disk` | `FDC_LSEC` | current logical sector (word) |  |
| `$F318` | 2 B | `disk` | `FDC_DEST` | current transfer address (word) |  |
| `$F31A` | 1 B | `disk` | `FDC_TRY` | read attempt counter (1 B) |  |
| `$F323` | 2 B | `disk` | `DISKVE` | word -> a cell holding the disk-error handler's address (D-DISKVE) |  |
| `$F331` | 5 B | `disk` | `F37D_DOOR` | D-COPYSLOW 2.1: the $F37D target, a 5-byte CALLF door -- the CF-3300's place (5 B) |  |
| `$F33B` | 2 B | `disk` | `DATE_DAYS` | the DOS date: a day count since 1980-01-01, where the CF-3300 keeps it (1461 = 1984-01-01 from boot; D-DOSDATE) (2 B) |  |
| `$F33D` | 2 B | `disk` | `BASENT_REQ` | D-DOSBASIC: 'B','A' while BASENT restarts BASIC from MSX-DOS, 'B','D' (D-BOOTDATE) from a boot loader's fallback -- disk INIT then keeps the DOS date… |  |
| `$F33F` | 1 B | `disk` | `DSK_CURDRV` | D-DSKIB: the logical drive the one physical drive holds now -- 0 A:, 1 B: (1 B) |  |
| `$F340` | 1 B | `disk` | `DOS_F340` | disk work-area flag the kernel reads at init (§8.33); $00 = ok (1 B) |  |
| `$F341` | 4 B | `disk` | `RAMAD0` | RAM-slot id per page ($F341-$F344), MSX2 TH work area |  |
| `$F346` | 1 B | `disk` | `DOS_F346` | disk work area: MSX-DOS has been booted -- CALL SYSTEM's gate (D-F346) (1 B) |  |
| `$F347` | 1 B | `disk` | `DRVCNT` | DRVTBL-1: logical-drive count ($02); read by $50D5 (M17) (1 B) |  |
| `$F348` | 16 B | `disk` | `DRVTBL/HOOK_SLOT` | our slot byte = DRVTBL+0 itself (was $F1C8; INIT copied it there) (1) |  |
| `$F34B` | 2 B | `disk` | `CLAIM_D` | $4030's work-area value, GETWRK_AREA - N = DRVTBL+3 itself (was $F1C6) (2 B) |  |
| `$F351` | 2 B | `basic` | `DSKBUF_PTR` | DISK-ONLY: word -> the DSKI$/DSKO$ sector buffer (2) |  |
| `$F351` | 2 B | `disk` | `DSKBUF_PTR` | word -> the DSKI$/DSKO$ sector buffer; the disk ROM writes it |  |
| `$F355` | 2 B | `disk` | `DPBLIST` | (2 B) the published DPB-pointer list's drive-A word (D-CLAIM473: the CF-3300 has |  |
| `$F359` |  | `disk` | `W50A9_RET_HL` | HL on return: disk work-area pointer (DRVTBL+$11 region) |  |
| `$F365` |  | `disk` | `F365_STUB` | fixed disk-work-area slot-read stub (IN A,($A8);RET; M15 §7.1) |  |
| `$F368` | 21 B | `disk` | `WA_JMPTAB` | disk-work-area resident jump table ($F368-$F37C, 7 slots) |  |
| `$F37D` | 2 B | `disk` | `SYSTEM` | SYSTEM sysvar: BDOS entry-point word |  |

## The MSX standard work area (`$F380` and above)

🔴 **THIS PROJECT USES THESE CELLS; IT DOES NOT OWN THEM.**
Their addresses and meanings are the MSX standard's (and
C-BIOS's), not this tree's, so the *purpose* column quotes
our comment about why WE touch the cell — which is not the
same thing as the standard's definition of it. Look the cell
up in the MSX2 Technical Handbook before relying on a row.

⚠️ **AND THEY ARE DELIBERATELY OUTSIDE THE ARITHMETIC.** The
unattributed-run walk and the width ratchet both stop at
`$F380`: a gap here would be bytes the BIOS owns and
we merely never named, and demanding our comments re-declare
extents the standard already fixes would be noise, not rigour.

| address | size | component | name(s) | purpose | inside |
|---|---|---|---|---|---|
| `$F380` |  | `basic` | `CLR_HIMEM_TOP` | 62336: highest address CLEAR accepts |  |
| `$F38C` | 14 B | `basic` | `CLPRIM` | MSX work area: the BIOS's RAM inter-slot call primitive, |  |
| `$F39A` | 20 B | `basic` | `USRTAB` | 20 B total, 10 USR jump vectors of 2 B each. |  |
| `$F3AE` |  | `basic` | `LINL40` | text columns for SCREEN 0 (WIDTH default) |  |
| `$F3AE` | 1 B | `disk` | `BD_LINL40` | MSX2 TH work area: LINL40, SCREEN 0's width (1 B) |  |
| `$F3AF` |  | `basic` | `LINL32` | text columns for SCREEN 1 (WIDTH default) |  |
| `$F3B0` |  | `basic` | `LINLEN` | current line length (active width) |  |
| `$F3B0` |  | `disk` | `LINLEN` | current line length = the active width (ditto) |  |
| `$F3B1` |  | `basic` | `CRTCNT` | number of text rows on the screen (MSX work area; D-SCREDIT) |  |
| `$F3B2` |  | `basic` | `CLMLST` | PRINT's last comma-zone column: LINLEN - LINLEN MOD 14 - 14, |  |
| `$F3B3` | 2 B | `basic` | `BASETAB/TXTNAM` | BASE(0..19): 20 LE words, 4 groups of 5 (name, colour, |  |
| `$F3B7` | 2 B | `basic` | `TXTCGP` | SCREEN 0 pattern generator base (2 B) |  |
| `$F3BD` | 2 B | `basic` | `T32NAM` | SCREEN 1 name table base (2 B) |  |
| `$F3C1` | 2 B | `basic` | `T32CGP` | SCREEN 1 pattern generator base (2 B) |  |
| `$F3CB` | 2 B | `basic` | `GRPCGP` | SCREEN 2's pattern table VRAM address (2) |  |
| `$F3D5` | 2 B | `basic` | `MLTCGP` | SCREEN 3's pattern table VRAM address (2) |  |
| `$F3DB` | 1 B | `basic` | `CLIKSW` | keyboard click: 0 = off, nonzero = on (1) |  |
| `$F3DC` |  | `basic` | `CSRY` | cursor row (1-based); the CSRLIN pseudo-variable reads it |  |
| `$F3DD` |  | `basic` | `CSRX` | cursor column (1-based); C-BIOS sysvars / PRINT comma zones |  |
| `$F3DD` |  | `disk` | `CSRX` | cursor column, 1-based (MSX standard work area; |  |
| `$F3DE` |  | `basic` | `CNSDFG` | function-key display flag: $FF = shown, 0 = hidden |  |
| `$F3DF` | 8 B | `basic` | `RG0SAV` | VDP register 0..7 mirrors ($F3DF..$F3E6); RG1SAV = +1 |  |
| `$F3E0` | 2 B | `basic` | `RG1SAV` | VDP register 1 mirror; bits 1..0 = SCREEN's sprite-size |  |
| `$F3E7` |  | `basic` | `STATFL` | VDP status-register copy kept by the frame ISR |  |
| `$F3E9` |  | `basic` | `FORCLR` | foreground colour |  |
| `$F3EA` |  | `basic` | `BAKCLR` | background colour |  |
| `$F3EB` |  | `basic` | `BDRCLR` | border colour |  |
| `$F3EC` | 2 B | `basic` | `GFX_SN` | $F3EC: SPRITE$ entry index / PUT SPRITE plane (2) |  |
| `$F3EE` | 2 B | `basic` | `GFX_SDESC` | $F3EE: SPRITE$(n)= RHS string descriptor |  |
| `$F3F0` | 2 B | `basic` | `GFX_SC` | $F3F0: PUT SPRITE colour (2). x/y need no cells -- (2 B) |  |
| `$F3F2` | 1 B | `basic` | `ATRBYT` | current graphics attribute / plot colour (1) |  |
| `$F3F3` |  | `basic` | `QUEUES` | (2) the queue table's address: QUETAB as the boot leaves it |  |
| `$F3F5` |  | `basic` | `GFX_CPHASE` | CIRCLE-parse co-routine phase (sub/circleparse.asm): |  |
| `$F3F6` |  | `basic` | `SCNCNT` | key-scan countdown: the interrupt scans the keyboard when it reaches 0 (MSX work area; D-BOOTSCAN) |  |
| `$F3F6` | 1 B | `disk` | `BD_SCNCNT` | MSX work area: SCNCNT, the key-scan countdown (1 B) |  |
| `$F3F8` | 2 B | `basic` | `PUTPNT` | the key buffer's put pointer (2) |  |
| `$F3FA` | 2 B | `basic` | `GETPNT` | the key buffer's get pointer (2) |  |
| `$F3FC` | 2 B | `basic` | `CS120_LOW` | 1200-baud reference low-signal length word |  |
| `$F401` | 2 B | `basic` | `CS240_LOW` | 2400-baud reference low-signal length word |  |
| `$F406` | 2 B | `basic` | `ACT_LOW` | active low-signal length word (the live baud) |  |
| `$F40B` | 2 B | `basic` | `ASPCT1` | published: the aspect ratio's 1st word -- $100 at the prompt (2) |  |
| `$F40D` | 2 B | `basic` | `ASPCT2` | published: the aspect ratio's 2nd word -- $100 at the prompt (2) |  |
| `$F410` | 2 B | `basic` | `GFX_DTX` | $F410: move target X (2) |  |
| `$F412` | 2 B | `basic` | `GFX_DTY` | $F412: ...Y (2) |  |
| `$F414` | 1 B | `basic` | `ERRFLG` | 1 B: last error's MSX ERR code (0 = none yet). |  |
| `$F415` | 1 B | `basic` | `LPTPOS` | printer head column, 0-based (1) |  |
| `$F415` | 1 B | `disk` | `LPTPOS` | printer head column, 0-based (1) |  |
| `$F416` |  | `basic` | `PRTFLG` | the published "output to the printer" flag: OUTDO |  |
| `$F417` |  | `basic` | `NTMSXP` |  |  |
| `$F419` | 2 B | `basic` | `GFX_G8N` | $F419: written index n (int16 LE) (2) |  |
| `$F41B` | 1 B | `basic` | `GFX_VLEN` | $F41B: the entry size the tenant read back (1) |  |
| `$F41C` |  | `basic` | `CURLIN` | D-CURLIN (Joost, 2026-09-24): the PUBLISHED current |  |
| `$F41F` |  | `basic` | `BROM_TEXT/TOKBUF` | repack: crunch buffer = the reference's KBUF (318 B) |  |
| `$F421` | 1 B | `basic` | `BROM_SLOT` | 1 B: its slot id |  |
| `$F55E` |  | `basic` | `LINEBUF/STRSCR` | repack: ASCII input line = the reference's BUF (LINEMAX B) (1 B) |  |
| `$F55E` |  | `disk` | `LINEBUF/STRSCR` | repack: ASCII input line = the reference's BUF (LINEMAX B) (1 B) |  |
| `$F567` |  | `basic` | `FOR_CUR/GFX_DEXP/PU_FDESC` | scratch: a working copy of one FOR frame (25), and |  |
| `$F56A` |  | `basic` | `FOR_LIM/PU_COMMAS/PU_WP` | pu_fmt_int scratch write pointer (2) -- ALIASED by |  |
| `$F56B` | 1 B | `basic` | `PU_DEC` | PRINT USING `.`: decimal places requested (D-PUDOT) (1) |  |
| `$F56C` | 1 B | `basic` | `PU_FMTLEN` | live format length (1) |  |
| `$F56D` | 1 B | `basic` | `PU_POS` | current scan index into the format (1) |  |
| `$F56E` | 1 B | `basic` | `PU_W` | current field width (1) |  |
| `$F56F` | 1 B | `basic` | `PU_TYPE` | field type: 0 num #, 1 str &, 2 str !, 3 str \..\ (1) |  |
| `$F570` | 1 B | `basic` | `PU_FLAGS` | bit0 = trailing separator (suppress NL); bit1 = wrapped (1) |  |
| `$F571` | 1 B | `basic` | `GFX_MODE` | GFX_OP=3 sub-mode: 0=segment 1=box outline 2=box fill (1) |  |
| `$F572` | 1 B | `basic` | `GFX_ASPMAJ` | 0 = x-major (aspect<=1), 1 = y-major (aspect>1) (1) |  |
| `$F573` |  | `basic` | `FOR_STEP/GFX_ARCF` | 0 = full circle (ignore S/E), 1 = arc (apply the mask) (1) |  |
| `$F574` | 1 B | `basic` | `GFX_SNEG` | resident: start angle was negative -> spoke pending (1) |  |
| `$F575` | 1 B | `basic` | `GFX_ENEG` | resident: end angle was negative -> spoke pending (1) |  |
| `$F57C` | 2 B | `basic` | `FOR_LINE` | CURLINE of the FOR (2) |  |
| `$F57E` |  | `basic` | `FOR_BODY` | the loop body's text pointer (2) |  |
| `$F57F` | 1 B | `basic` | `GFX_DFTOP` | $F57F: X-frame stack depth (1) |  |
| `$F580` |  | `basic` | `FOR_SIGN/GFX_DFSTK` | $F580: saved [ptr][end] per outer frame -- |  |
| `$F5A0` | 1 B | `basic` | `GFX_POVF` | 1 = the stack overflowed; resident raises ERR 7 (1) |  |
| `$F5A1` | 1 B | `basic` | `GFX_PTESTX` | gfx_paint_inside/gfx_paint_plot: pixel-under-test X (1) |  |
| `$F5A2` | 1 B | `basic` | `GFX_PTESTY` | ...Y (1) |  |
| `$F5A3` | 1 B | `basic` | `GFX_PFY` | gfx_paint_flood/_process: current span's row (1) |  |
| `$F5A4` | 1 B | `basic` | `GFX_PXL` | ...current span's left column (1) |  |
| `$F5A5` | 1 B | `basic` | `GFX_PXR` | ...current span's right column (1) |  |
| `$F5A6` | 1 B | `basic` | `GFX_PSCX` | gfx_paint_process/_scan_row: scan cursor column (1) |  |
| `$F5A7` | 1 B | `basic` | `GFX_PSCY` | gfx_paint_scan_row: the neighbour row being scanned (1) |  |
| `$F5A8` | 1 B | `basic` | `GFX_PSPA` | gfx_paint_scan_row: pending sub-span's start column (1) |  |
| `$F5A9` | 14 B | `basic` | `GFX_CS_M1/GFX_PSTK` | $F5A9: the PAINT/arc union's base ($F5A9..$F5B6): CS_M1/M2 +0..+7, PSP/PBASE/PFLOOR +8..+13 |  |
| `$F5AD` | 4 B | `basic` | `GFX_CS_M2` | $F5AD: r*r for the same compare (4) |  |
| `$F5B1` | 2 B | `basic` | `GFX_PSP` | the span stack's top (lowest used byte) (2) |  |
| `$F5B3` | 2 B | `basic` | `GFX_PBASE` | its empty position = SP - GFX_PAINT_MARGIN (2) |  |
| `$F5B5` | 2 B | `basic` | `GFX_PFLOOR` | the lowest byte it may use = ARYEND + 2 (2) |  |
| `$F5B7` | 1 B | `basic` | `GFX_PPITCH` | $F5B7: 1 or 4, live only inside a PAINT (1) |  |
| `$F5B8` | 2 B | `basic` | `GFX_TX1` | box: stashed corner 1 X (2) |  |
| `$F5BA` | 2 B | `basic` | `GFX_TY1` | box: stashed corner 1 Y (2) |  |
| `$F5BC` | 2 B | `basic` | `GFX_TX2` | box: stashed corner 2 X (2) |  |
| `$F5BE` | 2 B | `basic` | `GFX_TY2` | box: stashed corner 2 Y (2) |  |
| `$F5C0` | 2 B | `basic` | `GFX_FILLCNT` | box fill: scanlines remaining (2) |  |
| `$F5C2` | 2 B | `basic` | `GFX_YSTEP` | box fill: row step, $0001/$FFFF (2) |  |
| `$F5C4` | 2 B | `basic` | `GFX_SVX` | start boundary vector X, screen-offset scaled ints (2) |  |
| `$F5C6` | 2 B | `basic` | `GFX_SVY` | start boundary vector Y (2) |  |
| `$F5C8` | 2 B | `basic` | `GFX_EVX` | end boundary vector X (2) |  |
| `$F5CA` | 2 B | `basic` | `GFX_EVY` | end boundary vector Y (2) |  |
| `$F5CC` | 1 B | `basic` | `GFX_FULLW` | full-wrap flag (0/1): the two boundaries land in the |  |
| `$F5CD` | 2 B | `basic` | `GFX_QX` | midpoint-circle octant state: x (2) |  |
| `$F5CF` | 2 B | `basic` | `GFX_QY` | midpoint-circle octant state: y (2) |  |
| `$F5D1` | 2 B | `basic` | `GFX_QD` | midpoint-circle octant state: d (signed) (2) |  |
| `$F5D3` | 2 B | `basic` | `GFX_PX` | tenant scratch: current (mirrored+scaled) offset X, |  |
| `$F5D5` | 2 B | `basic` | `GFX_PY` | tenant scratch: current offset Y (2) |  |
| `$F5D7` | 2 B | `basic` | `GFX_CS_AX` | circleparse scratch: cpt_angle_from_arga's neg-flag |  |
| `$F5D9` | 2 B | `basic` | `GFX_CS_AY` | circleparse scratch: cpt_angle_from_arga / |  |
| `$F5DB` | 2 B | `basic` | `GFX_M` | D-ARCMASK: M = floor(r/sqrt(2)), the octant's top |  |
| `$F5DD` | 2 B | `basic` | `GFX_WS_P` | wedge START boundary: in-octant position, 0..M-1 (2) |  |
| `$F5DF` | 1 B | `basic` | `GFX_WS_O` | wedge START boundary: octant 0..7 (1) |  |
| `$F5E0` | 2 B | `basic` | `GFX_WE_P` | wedge END boundary: in-octant position, 0..M-1 (2) |  |
| `$F5E2` | 1 B | `basic` | `GFX_WE_O` | wedge END boundary: octant 0..7 (1) |  |
| `$F5E3` | 1 B | `basic` | `GFX_WRAPF` | wedge wraps 0: pair S > pair E lexicographically (1) |  |
| `$F5E4` | 2 B | `basic` | `RN_PTR` | RENUM: the reference-pass cursor (2) |  |
| `$F5E6` | 2 B | `basic` | `RN_OLD` | RENUM: old line to start renumbering at (2) |  |
| `$F5E8` | 2 B | `basic` | `DB_SKIP` | rendered bytes still to discard (2 B; TEMPTOP's old cell) |  |
| `$F5EA` | 2 B | `basic` | `DB_RESSKIP` | resume: bytes of the resume token already drained (2 B) |  |
| `$F5EC` | 2 B | `basic` | `DB_SP` | the render's SP to abort to (2 B; FAC's old cell) |  |
| `$F5EE` | 2 B | `basic` | `DT_TOK` | detok: the current token's start in the line (2 B) |  |
| `$F5F0` | 2 B | `basic` | `DT_TOKN` | detok: bytes the current token has emitted (2 B) |  |
| `$F5F2` | 2 B | `basic` | `DB_RESPTR` | resume: the token to restart at (2 B) |  |
| `$F5F4` | 2 B | `basic` | `DB_CUR` | wave-3 detok: the DETOKBUF write cursor, held across (2 B) |  |
| `$F5F6` | 1 B | `basic` | `DB_MORE` | 1 = the render ran past the window (1 B) |  |
| `$F5F7` | 1 B | `basic` | `DB_RESUME` | 1 = this render may abort + resume (detok only) (1 B) |  |
| `$F5F8` | 1 B | `basic` | `GFX_DJ` | JIFFY delta observed while drawing under EI (1) |  |
| `$F5F9` | 1 B | `basic` | `GFX_BAD` | VRAM read-back mismatch count (1) |  |
| `$F5FA` | 2 B | `basic` | `SSE_OUT/TSV_PTR` | tenant -> main: next statement's start, or |  |
| `$F5FC` | 1 B | `basic` | `TSV_CNT` | tape save: loop counter (1) |  |
| `$F5FD` | 1 B | `basic` | `PRDEV` | PRINT# device sink selector (1) |  |
| `$F600` | 94 B | `basic` | `DB_WIN` | the render window, one page (94 B) |  |
| `$F65E` |  | `basic` | `CLR_SAVE/LOC_COL/MIDS_DEST/OO_RECLEN_CHAN` | OPEN scratch: channel # stashed across the LEN= eval (1) |  |
| `$F65E` | 2 B | `disk` | `MIDS_DEST` | MID$ statement: the target descriptor's address (2 B) |  |
| `$F65F` |  | `basic` | `IN_RDLEN/LOC_ROW/OO_DEVTYPE` | OPEN device-channel type being parsed (transient, 1) | `disk` MIDS_DEST |
| `$F661` | 1 B | `basic` | `TTYPOS` | BASIC's 0-based print column (D-ADDR29 N set) (1) |  |
| `$F662` | 1 B | `basic` | `GFX_SARGN` | $F662: how many extra SCREEN arguments have been |  |
| `$F663` | 1 B | `basic` | `FACTYP/VALTYP_PUB` | PUBLISHED value type: 2 int / 4 single / 8 double (1) |  |
| `$F663` | 1 B | `disk` | `FACTYP` | 2=int / 4=single / 8=double (1) |  |
| `$F664` |  | `basic` | `VRAM_FLAG` | 1 = ",S" VRAM save/load (1) -- published DORES, idle (D-WSZERO s6) |  |
| `$F664` |  | `disk` | `VRAM_FLAG` | 1 = ",S" VRAM save/load (1) -- published DORES, idle (D-WSZERO s6) |  |
| `$F665` | 2 B | `basic` | `GFX_G8V` | $F665: written value (int16 LE) (2) |  |
| `$F667` | 2 B | `basic` | `TGT_ADDR` | $F667: element address, or 0 = scalar (2) |  |
| `$F669` | 1 B | `basic` | `GFX_SSIZE` | $F669: SCREEN's sprite-size argument while a mode |  |
| `$F66A` | 2 B | `basic` | `PU_FMTD` | -> the format's [len][ptr] descriptor (2) |  |
| `$F66C` | 2 B | `basic` | `GFX_DDX` | $F66C: this command's dx (int16) (2) |  |
| `$F66E` | 2 B | `basic` | `GFX_R` | radius (int16, >=0 -- resident guards G4-rneg) (2) |  |
| `$F670` | 2 B | `basic` | `GFX_ASPS` | 8.8 minor scale S, round(minor_ratio*256); 256=no scale (2) |  |
| `$F672` | 2 B | `basic` | `MEMSIZ` | MS-BASIC: top of string space = HIMEM - ((MAXF+1)*267 + 2), kept live (heap_cells, D-BOOTCELLS) (2) |  |
| `$F672` |  | `disk` | `MEMSIZ` | PUBLISHED: top of string space |  |
| `$F674` | 2 B | `basic` | `STKTOP` | MS-BASIC: top of BASIC's stack = MEMSIZ - POOLSIZE = the varceil, kept live (sh_ctl_reset, D-BOOTCELLS) (2) |  |
| `$F674` |  | `disk` | `STKTOP` | PUBLISHED: top of BASIC's stack |  |
| `$F676` |  | `basic` | `TXTTAB` | sysvar: pointer to the BASIC text base |  |
| `$F676` |  | `disk` | `TXTTAB` | sysvar: pointer to the BASIC text base |  |
| `$F678` | 2 B | `basic` | `TEMPPT` | PUBLISHED cursor: next free slot (2 B) |  |
| `$F67A` |  | `basic` | `TEMPPOOL` | TEMPST: low (deepest-push) address |  |
| `$F698` | 3 B | `basic` | `RVDESC/TEMPBASE` | [len:1][ptr:2] scratch descriptor (3 B) |  |
| `$F698` | 3 B | `disk` | `RVDESC` | [len:1][ptr:2] scratch descriptor (3 B) |  |
| `$F69B` | 2 B | `basic` | `FRETOP` | heap low boundary; heap occupies (2 B) |  |
| `$F69B` |  | `disk` | `FRETOP` | the string heap's low boundary -- the work area ends below it (D-DSKFMT) |  |
| `$F69D` | 1 B | `basic` | `BL_STAT` | 1 B: tenant -> main. 0 = loaded, 1 = `load -- published TEMP3 (D-WSZERO) |  |
| `$F69F` | 2 B | `basic` | `BL_OFS` | 2 B: main -> tenant, BLOAD's offset (0 = none) -- published TEMP8 (D-WSZERO; was SW_ADDR's) |  |
| `$F69F` | 2 B | `disk` | `BL_OFS` | 2 B: main -> tenant, BLOAD's offset (0 = none) -- published TEMP8 (D-WSZERO; was SW_ADDR's) |  |
| `$F6A1` | 2 B | `basic` | `RESTORE_LINE` | link-field a READ seeks DATA from when unpositioned (2) |  |
| `$F6A3` | 2 B | `basic` | `DATALINE` | link-field of the line holding DATAPTR (2) |  |
| `$F6A5` | 1 B | `basic` | `GFX_DRESUME` | $F6A5: resident->tenant: 1 = resuming (1) |  |
| `$F6A6` | 1 B | `basic` | `FCH_RDMODE` | current read: 0=INPUT# (stop at ','/CR), 1=LINE (1) |  |
| `$F6A6` | 1 B | `disk` | `FCH_RDMODE` | current read: 0=INPUT# (stop at ','/CR), 1=LINE (1) |  |
| `$F6A7` | 2 B | `basic` | `BL_PTR` | 2 B: main -> tenant, the token cursor after BLOAD -- published TEMP (D-WSZERO) |  |
| `$F6A9` | 1 B | `basic` | `RDV_MODE` | $F6A9: main -> tenant MODE (1 B), D-READVAR: |  |
| `$F6AA` | 1 B | `basic` | `AUTFLG` | the standard AUTO-mode flag: with it set INLIN reads the line from column 1 (D-PINLINSTART; zerobas's BASIC never sets it) (1) |  |
| `$F6AB` | 2 B | `basic` | `AU_NUM/RN_NEW/USRC_KEY` | AUTO: the line number being prompted (2) |  |
| `$F6AD` | 2 B | `basic` | `AU_INC/RN_INC/USRC_AFTER` | USR cache: cursor after `USR(...)` (2) |  |
| `$F6AF` | 2 B | `basic` | `SAVTXT` | 2 B: the CURRENT statement's text pointer, |  |
| `$F6B1` | 2 B | `basic` | `SAVSTK` | 2 B: SP anchor for the trap unwind. Written by |  |
| `$F6B1` |  | `disk` | `SAVSTK` | PUBLISHED: BASIC's saved stack pointer |  |
| `$F6B3` | 2 B | `basic` | `ERRLIN` | 2 B: last error's line number, or 65535 if it |  |
| `$F6B5` | 2 B | `basic` | `DOT` | 2 B: the line `.` names. Cold value 0 (init). |  |
| `$F6B7` | 2 B | `basic` | `ERRRESUME_TXT` | 2 B: ERRRESUME's old [2..3], the erroring statement's |  |
| `$F6B9` | 2 B | `basic` | `ONELIN` | 2 B: ON ERROR handler line's LINK address (the |  |
| `$F6BB` | 1 B | `basic` | `ONEFLG` | 1 B: $FF = currently inside a handler (no RESUME |  |
| `$F6BB` | 1 B | `disk` | `ONEFLG` | 1 B: $FF = currently inside a handler (no RESUME |  |
| `$F6BC` | 2 B | `basic` | `FN_RESUME` | D-FNEXPR: cursor past a filename expr (2 B) -- published TEMP2 (D-WSZERO) |  |
| `$F6BC` | 2 B | `disk` | `FN_RESUME` | D-FNEXPR: cursor past a filename expr (2 B) -- published TEMP2 (D-WSZERO) |  |
| `$F6BE` | 2 B | `basic` | `CONTLINE` | saved CURLINE for CONT (2) |  |
| `$F6C0` | 2 B | `basic` | `CONTPTR` | saved resume token pointer for CONT (2) |  |
| `$F6C2` | 2 B | `basic` | `VARTAB` | PUBLISHED: variable-table base = (PRGEND)+2 (2 B) |  |
| `$F6C4` | 2 B | `basic` | `ARYTAB` | PUBLISHED: scalar-region end == array base (2 B) |  |
| `$F6C6` | 2 B | `basic` | `STREND` | PUBLISHED: array-region end = ARYEND (2 B) |  |
| `$F6C6` |  | `disk` | `STREND` | PUBLISHED: the arrays' end -- CALL FORMAT's work area starts here (D-DSKFMT) |  |
| `$F6C8` | 2 B | `basic` | `DATAPTR` | next unread DATA item (ASCII) in the program (2) |  |
| `$F6CA` | 26 B | `basic` | `DEFTBL` | per-letter default-type map, A..Z (26) -- |  |
| `$F6E4` | 2 B | `basic` | `FNSP` | newest FN frame's address, 0 = no FN call live (2) |  |
| `$F6E6` | 1 B | `basic` | `FN_FST` | tenant -> main: 0 = frame saved, 1 = pool full -> ERR 7 (1) |  |
| `$F6E8` | 1 B | `basic` | `GFX_DSUBLEN` | $F6E8: slot 0's string length (X only) (1) |  |
| `$F6E9` | 1 B | `basic` | `GFX_DREQ` | $F6E9: tenant->resident: 0 = done, 1 = resolve an |  |
| `$F6EA` | 1 B | `basic` | `ARY_OP/TKNAME` | tokeniser: 1 = previous char was part of a name |  |
| `$F6EB` |  | `basic` | `ARY_KEY/TKRADIX` | tokeniser: &H/&O accumulator radix (16 or 8) |  |
| `$F6EC` | 1 B | `basic` | `TKRTOK` | tokeniser: &H/&O constant token to emit, $0C/$0B (1 B) |  |
| `$F6ED` |  | `basic` | `ARY_TYPE/CLPTR` | CLOAD/LOAD: store cursor into the program area (2) |  |
| `$F6ED` | 2 B | `disk` | `CLPTR` | CLOAD/LOAD: store cursor into the program area (2) |  |
| `$F6EE` | 1 B | `basic` | `ARY_NIDX` | parsed subscript/bound count for the CURRENT | `disk` CLPTR |
| `$F6EF` | 2 B | `basic` | `ARY_IDXP/CLINK` | CLOAD/LOAD: saved link word of the current line |  |
| `$F6EF` | 2 B | `disk` | `CLINK` | CLOAD/LOAD: saved link word of the current line |  |
| `$F6F2` |  | `basic` | `GFX_OP/LST_LO/RN_TGT/SL_DELLO/SL_NUM` | main->tenant op: 0=selftest(G1) 1=plot(PSET/PRESET) 2=point (1) |  |
| `$F6F3` | 1 B | `basic` | `GFX_C` | main->tenant: resolved plot colour 0..15 (PSET/PRESET) (1) |  |
| `$F6F4` |  | `basic` | `GFX_RES/SL_SLOT` | tenant->main: POINT result colour 0..15 (1) |  |
| `$F6F5` | 1 B | `basic` | `GFX_REL` | parse_coord: 1 = STEP (relative) coordinate, 0 = absolute (1) |  |
| `$F6F6` |  | `basic` | `LST_HI/RN_LINE/SL_DELHI/SL_SIZE` | RENUM: the OLD number of the line it is in -- |  |
| `$F6F7` |  | `basic` | `ARY_ADDR` | [tenant return, RESOLVE] element address (2) |  |
| `$F6F8` |  | `basic` | `LST_PTR/SL_DELPTR/SL_TOK` | DELETE: the statement cursor, on the token |  |
| `$F6F9` | 1 B | `basic` | `ARY_ERR` | [tenant return] 0 ok; 1 Subscript-oor; (1 B) |  |
| `$F6FA` | 2 B | `basic` | `CURLINE` | link-field addr of the line being executed (2) |  |
| `$F6FC` | 2 B | `basic` | `GOTOTGT` | pending branch-target line addr (2) |  |
| `$F6FE` | 1 B | `basic` | `GOTOFLAG` | 1 = a branch (GOTO) is pending (1 B) |  |
| `$F6FF` | 1 B | `basic` | `ENDFLAG` | 1 = END/STOP reached, stop the run (1 B) |  |
| `$F6FF` | 1 B | `disk` | `ENDFLAG` | 1 = END/STOP reached, stop the run (1 B) |  |
| `$F700` | 2 B | `basic` | `RESUMEPTR` | mid-line resume token pointer (2) |  |
| `$F702` | 1 B | `basic` | `RESUMEFLAG` | 1 = resume at RESUMEPTR (set by RETURN / NEXT) (1 B) |  |
| `$F703` | 4 B | `basic` | `GFX_DSUB` | $F703: the resolved values, 2 slots (M takes two) (4) |  |
| `$F707` | 1 B | `basic` | `SEQ_EOF` | seqio tenant -> main: 1 = the TAPE channel is at its end (D-EOFCAS; S10.C) (1 B) |  |
| `$F708` | 2 B | `basic` | `ARY_CUR` | [D-ARR-C] the text cursor, parked across the engine call (2) |  |
| `$F70A` | 2 B | `basic` | `GFX_X1` | LINE endpoint 1 X (int16 LE) -- resident marshals, tenant reads |  |
| `$F70C` | 2 B | `basic` | `GFX_Y1` | LINE endpoint 1 Y (int16 LE) |  |
| `$F70E` | 2 B | `basic` | `GFX_X2` | LINE endpoint 2 X (int16 LE) |  |
| `$F710` | 2 B | `basic` | `GFX_Y2` | LINE endpoint 2 Y (int16 LE) |  |
| `$F712` | 2 B | `basic` | `GFX_DPTR` | $F712: parse cursor in the current frame (2) |  |
| `$F714` | 2 B | `basic` | `GFX_DEND` | $F714: one past the current frame's last byte (2) |  |
| `$F716` | 2 B | `basic` | `GFX_DCMD` | $F716: current command's start cursor, |  |
| `$F718` | 1 B | `basic` | `GFX_DSUBN` | $F718: substitutions RESOLVED for this command (1) |  |
| `$F719` | 1 B | `basic` | `GFX_DSUBI` | $F719: substitutions SEEN so far this re-parse (1) |  |
| `$F71A` | 2 B | `basic` | `SL_CEIL` | store_line: the ceiling a store stays below (2 B) |  |
| `$F71C` | 16 B | `basic` | `FCH_MODES` | 16 B ($F71C..$F72B) |  |
| `$F71C` | 16 B | `disk` | `FCH_MODES` | 16 B ($F71C..$F72B) |  |
| `$F72C` | 2 B | `basic` | `GFX_DARG` | $F72C: last parsed argument (int16 LE) (2) |  |
| `$F72E` | 2 B | `basic` | `ARL_GETBYTE` | ascii_read_lines byte-source vector (2) |  |
| `$F730` | 2 B | `basic` | `CAS_BUFP` | base of the tape buffer in use (2 B) |  |
| `$F732` | 1 B | `basic` | `RL_AUTO` | read_line: 1 = AUTO's polling mode (1) |  |
| `$F733` | 1 B | `basic` | `FCH_ACTIVE` | channel live in the engine globals, 0 = none (1) |  |
| `$F733` | 1 B | `disk` | `FCH_ACTIVE` | channel live in the engine globals, 0 = none (1) |  |
| `$F734` | 1 B | `basic` | `GFX_DVLEN` | $F734: that string's length (1) |  |
| `$F735` | 1 B | `basic` | `GFX_DFN` | $F735: 1 = N (no-update) prefix pending (1) |  |
| `$F736` | 1 B | `basic` | `CONTVALID` | 1 = a CONT resume point is valid (1) |  |
| `$F737` |  | `basic` | `CAL_CNT` | cassette ASCII load: read position in the |  |
| `$F738` | 1 B | `basic` | `CAL_NEEDFILL` | cassette ASCII load: whether the buffer CAL_CURHI (1 B) |  |
| `$F739` |  | `basic` | `CAL_SAVE/CAS_WCNT` | cassette ASCII load: parked byte across a prefetch (1) |  |
| `$F73A` | 1 B | `basic` | `FCH_NUM` | open channel's file number, 0 = none open (1) |  |
| `$F73B` | 1 B | `basic` | `FCH_MODE` | open mode: 0=none, 1=INPUT, 2=OUTPUT (1) |  |
| `$F73C` | 1 B | `basic` | `DIRECTF` | 1 = executing a DIRECT-mode line, 0 = running a (1 B) |  |
| `$F73D` | 1 B | `basic` | `PRMWANT` | D-OKSTORE: nonzero = print the prompt (1) |  |
| `$F73E` | 2 B | `basic` | `ERRRESUME` | 2 B (was 4): resume context captured at trap time — |  |
| `$F740` | 2 B | `basic` | `GFX_SOCT` | start: trunc(\|a0\|*4/pi), RAW/unmasked int16 (the |  |
| `$F742` | 2 B | `basic` | `GFX_SU14` | start: trunc(frac * 16384), 0..16383 (2) |  |
| `$F744` | 2 B | `basic` | `GFX_EOCT` | end: trunc(\|a1\|*4/pi), RAW/unmasked (2) |  |
| `$F746` | 2 B | `basic` | `GFX_EU14` | end: trunc(frac * 16384) (2) |  |
| `$F748` | 2 B | `basic` | `GFX_CXC` | centre X (int16 LE) (2) |  |
| `$F74A` | 2 B | `basic` | `GFX_CYC` | centre Y (int16 LE) (2) |  |
| `$F74C` | 2 B | `basic` | `FN_BASE/FN_PTR/FOR_STK_END` | RETIRED AS A STACK; the literal survives ONLY as |  |
| `$F74E` | 2 B | `basic` | `FN_DPTR` | 2 B: the definition cursor, tenant-only |  |
| `$F750` | 2 B | `basic` | `FN_KEY` | 2 B: the formal (or the $FFFF body/result phase |  |
| `$F752` | 1 B | `basic` | `FN_TYP` | 1 B: its type -- and the ERR code on req 0 |  |
| `$F753` | 1 B | `basic` | `FN_FEND` | 1 B: low byte of one-past the live frame. |  |
| `$F754` | 1 B | `basic` | `FN_SLOTP` | 1 B: low FN_PAREA + 11 x the formals parked so |  |
| `$F755` | 1 B | `basic` | `FN_RTYPE` | 1 B: the FN's own resolved type (its result type) |  |
| `$F756` |  | `basic` | `FN_PAREA/HORNER_G/MATH_T/PU_NUM/RND_LE/SQRT_X` | PRINT USING numeric render buffer, 0-terminated (32 B) |  |
| `$F756` |  | `disk` | `WA_CHAIN` | base of the inter-slot scratch chain (was WA_SEG's) |  |
| `$F768` |  | `basic` | `MATH_A/RND_STATE/SQRT_Y` | fp_atan's persistent reduced-argument "a" -- |  |
| `$F771` | 1 B | `disk` | `CONOUT_CHAR` | CONOUT: saved char (1 B) |  |
| `$F772` | 1 B | `disk` | `PG_SV_A8` | shared: saved $A8 config (1 B) |  |
| `$F776` |  | `basic` | `DEFT_PTR/PU_DIG/RDV_LINE` | D-PUEXP: flt_fmt's significant digits, point removed (32 B) |  |
| `$F778` | 2 B | `basic` | `RDV_VAL` | $F778: the value read (int16 LE) (2) |  |
| `$F77A` |  | `basic` | `MATH_N/MATH_SIGN/RDV_ST/SQRT_K` | signed net count of the x'/y<->x/y-under-100^k |  |
| `$F77B` | 1 B | `basic` | `MATH_RECIP/SQRT_ITER` | Heron loop iteration counter, 1-based (the stop- |  |
| `$F77C` | 1 B | `basic` | `MATH_BREAK/MATH_J/SQRT_POW10` | final decision-loop (§10.4 step 4, REVISED |  |
| `$F796` | 2 B | `basic` | `GFX_CX` | Bresenham: current pixel X (int16, may be off-screen) (2) |  |
| `$F798` | 2 B | `basic` | `GFX_CY` | Bresenham: current pixel Y (int16) (2) |  |
| `$F79A` | 2 B | `basic` | `GFX_ERR` | Bresenham: error accumulator, in [0,DMAJ) (2) |  |
| `$F79C` | 2 B | `basic` | `GFX_DMAJ` | Bresenham: major-axis delta (2) |  |
| `$F79E` | 2 B | `basic` | `GFX_DMIN` | Bresenham: minor-axis delta (2) |  |
| `$F7A0` | 2 B | `basic` | `GFX_CNT` | Bresenham: major steps still to take (2) |  |
| `$F7A2` | 1 B | `basic` | `GFX_STEEP` | Bresenham: 0 = x-major, 1 = y-major (1) |  |
| `$F7A3` | 2 B | `basic` | `GFX_SMIN` | Bresenham: minor-axis step, $0001 (+1) or $FFFF (-1) (2) |  |
| `$F7A3` |  | `disk` | `INT_SP_SAVE/INT_STK_TOP` | caller SP saved above the stack top (word) |  |
| `$F7A5` | 1 B | `basic` | `GFX_SDX` | init scratch: sign of (x2-x1), $01/$FF (1) |  |
| `$F7A5` | 2 B | `disk` | `CONIN_BUF` | CONIN: buffer base (word) |  |
| `$F7A6` | 1 B | `basic` | `GFX_SDY` | init scratch: sign of (y2-y1), $01/$FF (1) | `disk` CONIN_BUF |
| `$F7A7` | 1 B | `basic` | `SV_OP` | 1 B: main -> tenant, SV_OP_* engine selector |  |
| `$F7A7` | 1 B | `disk` | `CONIN_MAX` | CONIN: max length ([DE+0]) (1 B) |  |
| `$F7A8` | 1 B | `basic` | `SV_STAT` | 1 B: tenant -> main, 0 = written, 1 = load_error |  |
| `$F7A8` | 1 B | `disk` | `CONIN_COUNT` | CONIN: running fill count (1 B) |  |
| `$F7A9` |  | `basic` | `GFX_DTMP` | $F7A9: mul/sign scratch (2) -- rotate no longer (D-REREAD sub batch 2) |  |
| `$F7AB` | 1 B | `basic` | `RL_STAT` | tenant -> main: 0 = Enter, $FF = Ctrl-STOP / Ctrl-C (1) |  |
| `$F7AC` | 2 B | `basic` | `GFX_DSP` | $F7AC: tenant entry SP -- an error deep in the (2 B) |  |
| `$F7AE` | 1 B | `basic` | `RL_LAST` | the logical line's last row at Enter (1) |  |
| `$F7AF` | 1 B | `basic` | `RL_KEY` | main -> tenant: the key CHGET returned (main waits in CHGET, as before) (1) |  |
| `$F7B0` | 2 B | `basic` | `PLN_NUM` | 2 B: the parsed line number (BC), $FFFF if the |  |
| `$F7B2` | 2 B | `basic` | `PLN_PTR` | 2 B: LINEBUF pointer at the body (HL) |  |
| `$F7B4` | 2 B | `basic` | `MRG_PTR` | MERGE: write cursor into LINEBUF for the current line (2) |  |
| `$F7B6` | 1 B | `basic` | `TKLNUM` | tokeniser: 1 = line-number mode is armed (1) |  |
| `$F7B9` | 1 B | `basic` | `FN_PAREA_END/FPERR` | runtime numeric-error flag: 0 none / 1 overflow / (1 B) |  |
| `$F7B9` | 1 B | `disk` | `FPERR` | runtime numeric-error flag: 0 none / 1 overflow / (1 B) |  |
| `$F7BA` | 2 B | `basic` | `GFX_DDY` | $F7BA: ...dy (2) |  |
| `$F7BC` | 2 B | `basic` | `CURPTR/SW_ADDR` | current load pointer (2 bytes) -- SWPTMP+0 |  |
| `$F7BC` | 2 B | `disk` | `CURPTR` | current load pointer (2 bytes) -- SWPTMP+0 |  |
| `$F7BE` |  | `basic` | `ENDPTR/SW_TYPE` | 1 B: its type (1 = string, 2/4/8 numeric) |  |
| `$F7BE` | 2 B | `disk` | `ENDPTR` | final load address (2 bytes) -- SWPTMP+2 |  |
| `$F7BF` |  | `basic` | `SW_ADDR1` | 2 B: operand 1, held across operand 2's parse | `disk` ENDPTR |
| `$F7C0` |  | `basic` | `EXECPTR` | execution address (2 bytes) -- SWPTMP+4 |  |
| `$F7C0` | 2 B | `disk` | `EXECPTR` | execution address (2 bytes) -- SWPTMP+4 |  |
| `$F7C1` | 1 B | `basic` | `SW_TYPE1` | 1 B: operand 1's type | `disk` EXECPTR |
| `$F7C2` |  | `basic` | `SVT_SP/SW_MODE` | 2 B: the sub-ROM SAVE tenant's SP at dispatch, so its |  |
| `$F7C4` | 1 B | `basic` | `TRACEFLAG` | = TRCFLG: TRON state, 175 = TRON / 0 = TROFF (1 B) |  |
| `$F7C5` |  | `basic` | `FBUFFR/TKOVF` | published: number-conversion buffer (43 B) |  |
| `$F7C6` |  | `basic` | `FOUTBUF/HORNER_ACC/MATH_R/NUMBUF/SQRT_R` | PRINT / STR$ / LIST / HEX$: integer-format scratch (8 of its 24 B, 0-term) |  |
| `$F7D8` | 1 B | `basic` | `HORNER_CNT` | fp_poly_horner's own remaining-term loop |  |
| `$F7D9` | 2 B | `basic` | `HORNER_PTR` | fp_poly_horner's own advancing coeff- |  |
| `$F7DE` | 8 B | `basic` | `DIVREM` | fp_div: the running remainder, packed BCD (8) |  |
| `$F7E6` | 2 B | `basic` | `FPD_PB` | fp_div: address of the packed divisor's last nonzero byte (2) |  |
| `$F7E8` | 1 B | `basic` | `FPD_SH` | fp_div: low byte of the remainder's last byte that can be nonzero (1) |  |
| `$F7E9` | 1 B | `basic` | `FPD_SLOT` | fp_div: low byte of the next quotient digit's ARGA slot (1) |  |
| `$F7ED` | 8 B | `basic` | `LHS_FAC` | ...and the LHS operand's raw FAC bytes (8) |  |
| `$F7F5` | 1 B | `basic` | `LHS_FACTYP` | ev_e/ev_t binary-op sites: the LHS operand's FACTYP, |  |
| `$F7F6` | 8 B | `basic` | `DAC/FAC` | float accumulator = DAC: value bytes as tokenised (8) |  |
| `$F7F6` | 8 B | `disk` | `FAC` | float accumulator = DAC: value bytes as tokenised (8) |  |
| `$F7FE` | 1 B | `basic` | `CVT_MODE/TKNZPOS` | domain_convert_core: 0 = the strict signed domain, |  |
| `$F7FF` | 1 B | `basic` | `TKDCOUNT/USRC_TYPE` | classification digit count = D, saturating (1) |  |
| `$F800` | 1 B | `basic` | `TKSTORED/VS_TARGET_TYPE` | digits actually written to TKDIG, capped 24 (1) |  |
| `$F801` |  | `basic` | `TKFLAGS/VS_INT_VAL` | bit0=dot bit1=exp bit2=expD bit3=! bit4=# bit5=% (1) |  |
| `$F802` | 1 B | `basic` | `TKPC` | target precision digit count: 6 / 14 (1) |  |
| `$F803` | 1 B | `basic` | `MC_TYPE/TKLEAD` | evmc_sub1 (expr.asm): the operand's FACTYP (4/8), |  |
| `$F804` |  | `basic` | `FOSIGCOUNT/TKVALEND` | significant digit count = s, trailing zeros |  |
| `$F806` | 18 B | `basic` | `ARGA` | operand A / working result, FPNUM record (18) |  |
| `$F806` | 18 B | `disk` | `ARGA` | operand A / working result, FPNUM record (18) |  |
| `$F818` | 18 B | `basic` | `ARGB/CVT` | fac_to_int_strict/addr + flt_to_int16 (float.asm) |  |
| `$F82A` | 24 B | `basic` | `GFX_VBUF/MULCAND/MULPROD/PLY_XSP/RND_ACCLE/TKDIG` | tokeniser/formatter: significant-digit array, $F82A..$F841 |  |
| `$F82C` | 2 B | `basic` | `MULTPLR/PLY_NUMOVF` | mul16x16_32: multiplier operand, shifted in place (2) |  |
| `$F82E` |  | `basic` | `MUL32` | mul16x16_32: 32-bit unsigned product, LE |  |
| `$F831` | 1 B | `basic` | `FP_SHIFTAMT` | dig15_shr/dig15_shl: shift-amount parameter (1) |  |
| `$F832` | 5 B | `basic` | `WIDIG` | widen_int_to: binary->BCD digit scratch, up to |  |
| `$F837` |  | `basic` | `PLF_RA` | pop_lhs_and_probe: scratch home for its own |  |
| `$F838` | 1 B | `basic` | `RND_I` | multiply-add loop: S/acc digit index i |  |
| `$F839` |  | `basic` | `PLF_RA2/RND_J` | ...and for its DIRECT caller's (combine_add/ (2 B) |  |
| `$F83A` | 1 B | `basic` | `RND_IJ` | multiply-add loop: i+j, the target |  |
| `$F83B` |  | `basic` | `ISRCH_A/RND_AJ` | multiply-add loop: A_LE[j], stashed |  |
| `$F83C` | 1 B | `basic` | `RND_CARRY` | multiply-add loop: running BCD carry, |  |
| `$F83D` |  | `basic` | `ISRCH_B/RND_K` | $F83D: resolved B-operand body base (2 B) |  |
| `$F83E` |  | `basic` | `DIVPAD` | fp_div: the divisor, packed BCD at nibbles 1..14 (8) |  |
| `$F842` | 1 B | `basic` | `TKPOS` | running digit-position counter (1) |  |
| `$F843` | 1 B | `basic` | `TKINTLEN` | integer-part digit count = P (1) |  |
| `$F844` | 1 B | `basic` | `TKHAVESIG` | 1 once the first nonzero digit is seen (1) |  |
| `$F845` |  | `basic` | `TKEXP` | signed explicit exponent, saturated +-9999 (2) |  |
| `$F846` | 1 B | `basic` | `MUL_I` | fp_mul: outer-loop digit index i, 13 downto 0; |  |
| `$F847` |  | `basic` | `MUL_PP/TKEXPD` | fp_mul: MULPROD write-cursor for the inner loop (2) |  |
| `$F848` | 1 B | `basic` | `TKEXPSIGN` | 1 = the exponent being parsed is negative (1) |  |
| `$F849` | 2 B | `basic` | `TKDEXP` | signed dec_exp, pre-/post-round (2) |  |
| `$F84B` |  | `basic` | `TKSRCSAVE` | (2) |  |
| `$F84C` | 1 B | `basic` | `FP_OPMODE` | combine_add/combine_sub shared body: 0=add, |  |
| `$F84D` |  | `basic` | `WSRC` | widen_fac_to/widen_lhsframe_to (shared unpack |  |
| `$F84F` | 2 B | `basic` | `FP_LHSVAL` | combine_*: the LHS operand's plain int16 value, |  |
| `$F851` | 2 B | `basic` | `FP_TMP_B` | combine_*: the RHS operand's plain int16 value, |  |
| `$F853` | 1 B | `basic` | `FP_RSIGN` | signed_div_de_bc/signed_mod_de_bc: result sign (1) |  |
| `$F854` | 1 B | `basic` | `MUL_ADIG` | fp_mul: A[i], the current outer-loop digit (1) |  |
| `$F855` | 1 B | `basic` | `MUL_CARRY` | fp_mul: running carry within one outer pass |  |
| `$F856` | 1 B | `basic` | `KEYARG` | D-KEYSTR: main -> keystr_tenant op/slot (0 = |  |
| `$F857` |  | `basic` | `RNDX` | PUBLISHED 8 B seed; byte 0 reads 00 (1) |  |
| `$F858` | 7 B | `basic` | `RND_SEED` | packed BCD, MSD-first, 7 bytes ($F858..$F85E) |  |
| `$F85F` | 1 B | `basic` | `MAXF` | = MAXFIL: current MAXFILES ceiling (0..FCH_CEIL); default 1 (1) |  |
| `$F860` | 2 B | `basic` | `FILTAB` | MS-BASIC: file-table pointer = MEMSIZ + 2; its next word (NULBUF) FILTAB + 2*(MAXF+1) + 9, kept live (heap_cells, D-BOOTCELLS) (4) |  |
| `$F860` | 2 B | `disk` | `FILTAB` | PUBLISHED: -> the file pointer table (its next word: NULBUF) |  |
| `$F862` |  | `disk` | `NULBUF` | PUBLISHED: -> file #0's buffer |  |
| `$F864` | 1 B | `basic` | `PRDEST` | PRINT destination: 0=screen, 1=file channel (1) |  |
| `$F866` | 6 B | `basic` | `CAS_WANT/TSV_NAME` | tape save: 6-char filename buffer (space-padded), FILNAM $F866..$F86B |  |
| `$F867` |  | `basic` | `SCAN_K` | SCANR's last SCREEN 2 run (2), FILNAM+1 $F867 as the VG-8020 keeps it (D-SCANLPAINT) |  |
| `$F86C` | 1 B | `basic` | `CAS_WANT_ON` | FILNAM+6; bit 0: 1 = match CAS_WANT, 0 = next file (bare form); bit 7: CLOAD = want $D3; bit 6: BLOAD = $D0 (D-CASBIN); neither = $EA (D-CASTYPE) (1) |  |
| `$F871` |  | `basic` | `CAS_HDRNAME` | 6-char name read from the current tape header (6) -- FILNM2+0 |  |
| `$F877` |  | `basic` | `CAS_HDRID` | file-type id byte read from the current header (1) -- FILNM2+6 |  |
| `$F878` |  | `basic` | `CAS_VERIFY` | 1 = CLOAD? compare-mode (no store) (1) -- FILNM2+7 |  |
| `$F879` |  | `basic` | `CAS_VMIS` | sticky: 1 = a verify mismatch was seen (1) -- FILNM2+8 |  |
| `$F87C` | 1 B | `basic` | `VARTYPE` | var_name_key: the RESOLVED type (2/4/8) of the |  |
| `$F87D` | 2 B | `basic` | `TSV_END` | tape save: last source-byte address, inclusive (2) |  |
| `$F87F` |  | `basic` | `FNKSTR` | measured base (D-KEYSTR scout) |  |
| `$F91F` | 1 B | `basic` | `CGPNT` | published: the font's slot (1 B) then address (2 B) |  |
| `$F922` |  | `basic` | `NAMBAS` | name-table base of the current text mode (MSX work area; D-SCREDIT) |  |
| `$F926` | 2 B | `basic` | `PATBAS` | the sprite pattern table's VRAM address (2) |  |
| `$F928` | 2 B | `basic` | `ATRBAS` | the sprite attribute table's VRAM address (2) |  |
| `$F92A` | 2 B | `basic` | `CLOC` | computed VRAM byte address of the current pixel (2) |  |
| `$F92C` | 1 B | `basic` | `CMASK` | MSB-first bit mask of the current pixel (1) |  |
| `$F942` | 2 B | `basic` | `CSAVEA` | published: SCANR's run start, the CLOC of its first pixel (2 B) |  |
| `$F944` | 1 B | `basic` | `CSAVEM` | published: SCANR's run start, its CMASK (1 B) |  |
| `$F956` | 2 B | `basic` | `INP_CURSOR` | console INPUT LINEBUF read pointer (2 B) |  |
| `$F958` | 1 B | `basic` | `GFX_SFLAGS` | $F958: which arguments were GIVEN -- (1 B) |  |
| `$F959` | 6 B | `basic` | `QUETAB` | 4 x 6-byte ring descriptors (3 voice + 1 RS232) |  |
| `$F971` |  | `basic` | `PLY_LASTDUR` | QUEBAK+0 (2): saved write pointer across pt_length |  |
| `$F973` |  | `basic` | `PLY_PKMODE` | QUEBAK+2 (1): pt_put writes (1) or skips (0) the |  |
| `$F975` | 128 B | `basic` | `VOICAQ` | voice-0 packet buffer (128 B) |  |
| `$F9F5` | 128 B | `basic` | `VOICBQ` | voice-1 packet buffer (128 B) |  |
| `$FA75` | 128 B | `basic` | `VOICCQ` | voice-2 packet buffer (128 B) |  |
| `$FAF5` | 2 B | `basic` | `CSR_ADDR` | VRAM address of the cell the cursor covers (2 B) |  |
| `$FAF7` | 1 B | `basic` | `CSR_CHAR` | the character it covers, put back on removal (1 B) |  |
| `$FAF8` |  | `basic` | `EXBRSA` |  |  |
| `$FAF9` | 2 B | `basic` | `POOLSIZE` | 2 B: the size CLEAR recorded. Written ONLY by |  |
| `$FAFB` | 2 B | `basic` | `TXTCEIL` | the text ceiling boot chose: TXTMAX or TXTMAX_NODISK (2 B) |  |
| `$FAFD` | 1 B | `basic` | `CSR_ON` | 1 while the cursor is shown, else 0 (1 B) |  |
| `$FAFE` | 2 B | `basic` | `RL_HL` | main -> tenant: the write cursor (LINEBUF, or AUTO's preset) (2) |  |
| `$FB00` | 1 B | `basic` | `RL_ROW0` | the row where input began (1-based; 0 once scrolled off) (1) |  |
| `$FB01` | 1 B | `basic` | `RL_COL0` | the column where input began, after any prompt (1) |  |
| `$FB02` | 1 B | `basic` | `SUBSLOT` | slot id of zerobas-sub (bit7 exp \| 3-2 \| 3), 1 (1 B) |  |
| `$FB20` | 1 B | `disk` | `HOKVLD` | bit 0: the EXTBIO hook ($FFCA) is valid, MSX2 TH work area (1 B) |  |
| `$FB21` | 1 B | `basic` | `DISKSLOT_OK` | nonzero = DISKSLOT valid (1 B; the disk ROM's drive count once INIT ran -- D-DRVCOUNT) |  |
| `$FB21` | 1 B | `disk` | `DISKSLOT_OK` | nonzero = DISKSLOT valid (1 B; the disk ROM's drive count once INIT ran -- D-DRVCOUNT) |  |
| `$FB22` | 1 B | `basic` | `DISKSLOT` | disk ROM slot id for CALSLT (1) |  |
| `$FB35` |  | `basic` | `AUDIO_VMASK` | $FB35 main->tenant: voices-present bitmask |  |
| `$FB36` |  | `basic` | `BN_PTR/DISKOP_HL` | tenant -> main: the primitive's real HL output (SAVSP, idle) (was $EE3B) |  |
| `$FB38` |  | `basic` | `VOICEN` | voice currently being parsed (0..2) |  |
| `$FB3C` |  | `basic` | `MCLPTR` | address of the MML string being parsed (source cursor) |  |
| `$FB3E` |  | `basic` | `QUEUEN` | active queue # scratch (0..2) |  |
| `$FB3F` |  | `basic` | `MUSICF` | bitmask: bit v = voice v queue active (SET LAST) |  |
| `$FB40` |  | `basic` | `PLYCNT` | count of PLAY statements parsed, not yet executed |  |
| `$FB41` | 37 B | `basic` | `VCBA` | Voice Control Block, voice 0 (37 B) |  |
| `$FB66` |  | `basic` | `VCBB` | Voice Control Block, voice 1 |  |
| `$FB8B` |  | `basic` | `VCBC` | Voice Control Block, voice 2 |  |
| `$FBB1` | 1 B | `basic` | `BASROM` | != 0: a protected ROM BASIC, not breakable (1) |  |
| `$FBB2` |  | `basic` | `LINTTB` | per-row continuation table, one byte per row: 0 = the row |  |
| `$FBCD` | 1 B | `basic` | `FNKSWI` | function-key set shown: 1 = F1..F5 (D-ADDR29 N set) (1) |  |
| `$FBCE` | 10 B | `basic` | `FNKFLG` | 10 B, published: FNKFLG(n) = 1 while KEY(n) is ON, else 0 (OFF and |  |
| `$FBD8` | 1 B | `basic` | `TRAPPEND` | 1 B = ONGSBF, the published "a trap is pending" cell, which the |  |
| `$FBDA` | 11 B | `basic` | `OLDKEY` | the key matrix as of the last scan, 11 B, active low (1) |  |
| `$FBE5` | 11 B | `basic` | `NEWKEY` | key matrix snapshot, 11 B (row 6 bit 0 = SHIFT) |  |
| `$FC17` | 1 B | `basic` | `DISKOP_A` | tenant -> main: the primitive's real A output (LIMPNT, idle) (was $EE3A), |  |
| `$FC18` | 40 B | `basic` | `GFX_SPATN` | PUT SPRITE's pattern number (2) -- D-NTMSXPCLASH (2026-11-20): it was |  |
| `$FC4A` | 2 B | `basic` | `HIMEM` | highest RAM address BASIC may use (2 bytes) |  |
| `$FC4A` |  | `disk` | `HIMEM` | the published BASIC ceiling (MSX2 Technical Handbook, |  |
| `$FC4C` | 54 B | `basic` | `ZTRAP` | 18 entries * 3 B = 54 B ($FC4C..$FC81; was $EDD1..$EE06; it was |  |
| `$FC82` | 2 B | `basic` | `ZINTVAL` | 2 B: INTERVAL reload period in frames (0 = disarmed) |  |
| `$FC84` | 2 B | `basic` | `ZINTCNT` | 2 B: INTERVAL live down-counter (frames to next fire) |  |
| `$FC86` | 1 B | `basic` | `TRAPENA` | 1 B: count of traps currently in state ON. Gates the |  |
| `$FC87` | 1 B | `basic` | `TRAPSVC` | 1 B: count of live SERVICING entries == depth of the |  |
| `$FC88` | 1 B | `basic` | `SUBSLOT_OK` | 1 = a CD sub-ROM was found and recorded, else 0 (1 B) |  |
| `$FC89` | 1 B | `basic` | `STOPHOLD` | (TRPTBL tail, D-WSZERO) D-STOPTAP: frames Ctrl-STOP has been held (1) |  |
| `$FC8A` | 2 B | `basic` | `CSP` | the pool's allocation frontier, descending (2) |  |
| `$FC8C` | 2 B | `basic` | `CTLTOP` | the pool's TOP = strheap_varceil(), cached (2) |  |
| `$FC8E` | 2 B | `basic` | `TSP` | newest trap SERVICE record; valid iff TRAPSVC != 0 (2) |  |
| `$FC90` | 2 B | `basic` | `CTLLIM` | the pool's collision FLOOR = ARYEND+2 (2). Written (2 B) |  |
| `$FC92` | 2 B | `basic` | `GSP` | newest GOSUB frame's address; == CTLTOP if none (2) |  |
| `$FC94` | 2 B | `basic` | `FSP` | the FOR run's FLOOR: FOR frames are [CSP,FSP) (2) |  |
| `$FC96` | 2 B | `basic` | `PRGEND` | addr of the $0000 end-of-program marker (2 bytes) |  |
| `$FC96` | 2 B | `disk` | `PRGEND` | addr of the $0000 end-of-program marker (2 bytes) |  |
| `$FC98` | 1 B | `basic` | `DATASTATE` | 0 = unpositioned (RESTORE), 1 = ready, 2 = exhausted (1 B) |  |
| `$FC99` |  | `basic` | `GFX_DVAL` | $FC99: the resolved int16, or a string body ptr (2) |  |
| `$FC9A` | 1 B | `basic` | `DISKOP_ERR` | tenant -> main: ERR code of the last DSKIO failure, 0 = none (1) |  |
| `$FC9A` | 1 B | `disk` | `DISKOP_ERR` | tenant -> main: ERR code of the last DSKIO failure, 0 = none (1) |  |
| `$FC9B` | 1 B | `basic` | `INTFLG` | STOP / CTRL-STOP latch (1) |  |
| `$FC9E` |  | `basic` | `JIFFY` | MSX software clock, bumped by the timer ISR (MSX2 TH work area) |  |
| `$FC9E` |  | `disk` | `JIFFY` | MSX software clock, bumped by the timer ISR (MSX2 TH work area; D-DSKCHG) |  |
| `$FCA6` | 1 B | `basic` | `GRPHED/GRP_HDR` | published: 1 = the previous character was a graphic header (1 B) |  |
| `$FCA8` | 1 B | `basic` | `INSFLG` | PUBLISHED insert-mode flag: $FF on, 0 off (D-INSMODE) (1 B) |  |
| `$FCA9` |  | `basic` | `CSRSW` | cursor display: 0 = off, 1 = on |  |
| `$FCAC` | 1 B | `basic` | `DISKOP_OP/FOPEN_SEL` | main -> tenant: DISKOP_SEL_* primitive selector (1) |  |
| `$FCAC` | 1 B | `disk` | `DISKOP_OP/FOPEN_SEL` | main -> tenant: DISKOP_SEL_* primitive selector (1) |  |
| `$FCAD` | 1 B | `basic` | `ERRMARK` | error landmark marker byte (1 B) |  |
| `$FCAE` | 1 B | `basic` | `AUDIO_STATUS/BN_STAT/CM_STATUS/DEFT_STATUS/DISKOP_STATUS/LE_STATUS` | $FCAE tenant->main: 0 ok / nonzero ERR code |  |
| `$FCAE` | 1 B | `disk` | `DISKOP_STATUS` | tenant -> main: the disposition (1 B) |  |
| `$FCAF` |  | `basic` | `SCRMOD` | current screen mode (0..3) |  |
| `$FCB2` | 1 B | `basic` | `GFX_B` | border colour B, RANGE-CHECKED against the mode's |  |
| `$FCB3` | 2 B | `basic` | `GXPOS` | pending plot X (int16 LE) |  |
| `$FCB5` | 2 B | `basic` | `GYPOS` | pending plot Y (int16 LE) |  |
| `$FCB7` | 2 B | `basic` | `GRPACX` | last-referenced point X (int16 LE) |  |
| `$FCB9` | 2 B | `basic` | `GRPACY` | last-referenced point Y (int16 LE) |  |
| `$FCBB` | 1 B | `basic` | `GFX_DFB` | $FCBB: 1 = B (blank move) prefix pending (1) |  |
| `$FCBC` | 1 B | `basic` | `GFX_DSCALE` | $FCBC: persistent scale, quarter units, |  |
| `$FCBD` | 1 B | `basic` | `GFX_DANGLE` | $FCBD: persistent angle 0..3 (1) |  |
| `$FCBE` |  | `basic` | `RUNFLAG` | 1 = ,R handoff requested (set while parsing) (1) -- the published RUNBNF (D-WSZERO) |  |
| `$FCC1` | 1 B | `basic` | `EXPTBL` | expanded-slot flags, 1 byte/primary, bit7 = expanded |  |
| `$FCC1` | 1 B | `disk` | `EXPTBL` | expanded-slot flags, 1 byte/primary, bit 7 = expanded |  |
| `$FCC5` |  | `disk` | `SLTTBL` | SLTTBL base: per-primary mirror of the secondary-slot regs |  |
| `$FCC8` |  | `disk` | `SLTTBL3` | SLTTBL[3]: RAM mirror of slot-3 secondary-slot register (=SLTTBL+3) |  |
| `$FD09` | 2 B | `basic` | `ZB_HOST` | (2 B) ZB_HOST_SIG while zerobas BASIC hosts the disk ROM: slot 0's own SLTWRK |  |
| `$FD09` | 2 B | `disk` | `SLTWRK/ZB_HOST` | PUBLISHED: 2 B per slot x page, a ROM's work-area pointer (MSX2 TH work area) |  |
| `$FD0B` | 1 B | `basic` | `SUBSLOT2` | UNUSED: zerobas-sub2's slot id until it was retired (2f) |  |
| `$FD0C` | 1 B | `basic` | `SUB_PING` | (SLTWRK, D-WSZERO) PING page tag: $C0 (page 0) / $C1 (page 1) (1 B) |  |
| `$FD0D` | 1 B | `basic` | `SUB_INT_DELTA` | self-test tenant result: JIFFY ticks observed under EI (1) |  |
| `$FD0E` | 2 B | `basic` | `STRPTR` | pointer to the [len][bytes] descriptor (2 bytes) |  |
| `$FD0E` | 2 B | `disk` | `STRPTR` | pointer to the [len][bytes] descriptor (2 bytes) |  |
| `$FD89` |  | `disk` | `PROCNM` | PUBLISHED: a CALL statement's name, 0-terminated (expansion-ROM STATEMENT handler) |  |
| `$FD9F` | 5 B | `basic` | `H_TIMI` | timer-interrupt hook, 5-byte inter-slot call area |  |
| `$FDEF` |  | `basic` | `H_DSKO` | DSKO$ handler -- 🔴 WAS $FDF4 AND THAT WAS WRONG |  |
| `$FDEF` |  | `disk` | `HOOK_LO/H_DSKO` | DSKO$ (D-DSKIO) -- 🔴 WAS $FDF4 (D-DSKOHOOK |  |
| `$FDF4` |  | `basic` | `H_SYST` | CALL SYSTEM handler (D-CALLSYSTEM): see disk/equates.inc |  |
| `$FDF4` |  | `disk` | `H_SYST` |  |  |
| `$FDF9` |  | `basic` | `H_NAME` | NAME handler (channel verbs, D-CHANHOOK) |  |
| `$FDF9` |  | `disk` | `H_NAME` | NAME (channel verbs, D-CHANHOOK) |  |
| `$FDFE` |  | `basic` | `H_KILL` | KILL handler |  |
| `$FDFE` |  | `disk` | `H_KILL` | KILL |  |
| `$FE08` |  | `basic` | `H_COPY` | COPY handler (D-COPY; the standard slot) |  |
| `$FE08` |  | `disk` | `H_COPY` | COPY (D-COPY) |  |
| `$FE12` |  | `basic` | `H_DSKF` | DSKF handler |  |
| `$FE12` |  | `disk` | `H_DSKF` | DSKF |  |
| `$FE17` |  | `basic` | `H_DSKI` | DSKI$ handler (D-DSKIO) |  |
| `$FE17` |  | `disk` | `H_DSKI` | DSKI$ (D-DSKIO) |  |
| `$FE21` |  | `basic` | `H_LSET` | LSET handler |  |
| `$FE21` |  | `disk` | `H_LSET` | LSET |  |
| `$FE26` |  | `basic` | `H_RSET` | RSET handler |  |
| `$FE26` |  | `disk` | `H_RSET` | RSET |  |
| `$FE2B` |  | `basic` | `H_FIELD` | FIELD handler |  |
| `$FE2B` |  | `disk` | `H_FIELD` | FIELD |  |
| `$FE30` |  | `basic` | `H_MKI` | MKI$ handler (disk/kernel.asm hk_mki) |  |
| `$FE30` |  | `disk` | `H_MKI` | MKI$ -- the first verb routed this way (D-MKHOOK) |  |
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
| `$FE5D` |  | `basic` | `H_FOPEN` |  |  |
| `$FE5D` |  | `disk` | `H_FOPEN` |  |  |
| `$FE62` |  | `basic` | `H_CHCLOSE` | CLOSE of an OUTPUT channel / SAVE ,A's end (disk.rom hk_chclose) |  |
| `$FE62` |  | `disk` | `H_CHCLOSE` | S10.B: CLOSE of an OUTPUT channel |  |
| `$FE7B` |  | `basic` | `H_FILE` |  |  |
| `$FE7B` |  | `disk` | `H_FILE` |  |  |
| `$FE80` |  | `basic` | `H_DGET` | GET / PUT handler |  |
| `$FE80` |  | `disk` | `H_DGET` | S10.D: GET / PUT (hk_dget) -- A = 0 GET / 1 PUT, |  |
| `$FE85` |  | `basic` | `H_CHOUT` |  |  |
| `$FE85` |  | `disk` | `H_CHOUT` | S10.B: one byte out of an OUTPUT channel (A) |  |
| `$FE8A` |  | `basic` | `H_CHIN` | S10.C: an INPUT channel's byte / EOF / numeric item; S10.E: LOF / LOC (disk.rom hk_chin) |  |
| `$FE8A` |  | `disk` | `H_CHIN` | S10.C: an INPUT channel's byte / EOF / numeric item; S10.E: LOF / LOC |  |
| `$FECB` |  | `basic` | `H_RUNC` | BASIC clears its program state: NEW / a typed line / RUN / the cold start (D-NMSHOST) |  |
| `$FECB` |  | `disk` | `H_RUNC` | BASIC clears its program state (NEW / a typed line / RUN / the cold start): |  |
| `$FEDA` |  | `basic` | `H_STKE` | BASIC reset its stack (MSX2 TH hook list; D-HSTKE) |  |
| `$FEE4` |  | `basic` | `H_OUTD` | published hook OUTDO calls first (MSX2 TH hook table) |  |
| `$FEFD` |  | `basic` | `H_ERRP` | error-print hook (D-DISKERR): the errmsg tenant offers a code it |  |
| `$FEFD` |  | `disk` | `H_ERRP` | error-print hook (D-DISKERR): this ROM prints ERR 68..70 |  |
| `$FF07` |  | `basic` | `H_READ` | prompt printed ("Ok" / ZB) |  |
| `$FF0C` |  | `basic` | `H_MAIN` | about to read a line at command level |  |
| `$FF48` |  | `basic` | `H_CHRG` | published hook CHRGTR calls first (MSX2 TH hook table) |  |
| `$FFA7` |  | `disk` | `HPHYD` | PHYDIO hook (5 RAM bytes, default C9) |  |
| `$FFAC` |  | `basic` | `H_FORM` | CALL FORMAT handler (D-FMTHOOK) |  |
| `$FFAC` |  | `disk` | `H_FORM` | CALL FORMAT (D-FMTHOOK): H.FORM, MSX2 TH hook table; |  |
| `$FFB1` |  | `basic` | `H_ERRO` | PUBLISHED error hook (D-HERRO, 2026-10-27): called on EVERY |  |
| `$FFF9` |  | `basic` | `LINENO_CEIL` |  |  |

