# D-COPYSLOW step 2 (rest) -- the buffers to the CF-3300's places (ADDRESS PLAN, no code)

Read-only sweep of our own source, 2026-12-01, HEAD `ad6a59769`. Nothing built, nothing run, no emulator.
Sources: [docs/ram-map.md](../docs/ram-map.md) (generated, per address), [docs/ram-atlas.md](../docs/ram-atlas.md) (measured
writes per run; columns VG / VGHBD / CF / ZBND plain / ZBD dos / ZBD basic, moments b I H D B, writers M D S R),
[disk/equates.inc](../disk/equates.inc), [disk/init.asm](../disk/init.asm), [basic/sysvars.inc](../basic/sysvars.inc),
[disk/basic-resident-abi.inc](../disk/basic-resident-abi.inc), and the item [D-COPYSLOW.md](../todo/done/D-COPYSLOW.md).
"Predicted" = got by reading, not run. "Not determined" = not proved.
Abbreviations: eq = disk/equates.inc, i = disk/init.asm, k = disk/kernel.asm, d = disk/driver.asm, f = disk/fat.asm,
pe = disk/pageenv.asm, sv = basic/sysvars.inc, fpb = basic/fat-prim-body.inc.

## 0. Answer first

- **57 distinct declared addresses + 2 buffers sit in $E595-$F194 today** (disk 51 rows, basic 35 rows, sub ROM declares
  none but USES 5 of basic's names). By use: **23 reached by a BASIC-less C-BIOS running MSX-DOS**, **29 Disk-BASIC-only**,
  **4 BOOT-ONLY** (main's SCAN_*), **1 CF-BIOS-host-only and unreachable by design** (DRV_TRAMP). **None is dead** in the
  strict sense (2.4a already deleted the dead ones); DRV_TRAMP is design debt, and `tests/msxtest.py:245-249` still seeds
  the deleted DBUF_PTR / MBUF_PTR (harness leftover, D-COPYSLOWCLEAN's).
- **Main and sub ROMs do not assemble a single buffer access.** basic/fat.asm:366/377 include the FAT bodies "nothing
  assembles here"; no `basic/*.asm`, `sub/`, `sub2/` code line names FSECTOR_BUF / FWBUF / FAT_DBUF / FAT_MBUF (grep).
  So **moving the two buffers is disk-ROM equates + main's two sysvars equates, main ROM byte-identical (predicted)**.
- **Target:** WBUF -> **$EB95**, SECTOR_BUF -> **$ED95** (the CF's DRVTBL +9 / +7). DSKBUF_PTR then holds $EB95 --
  **the CF-3300's own value** ([spec-basic-dskio.md:28-32](../disk/docs/archive/spec-basic-dskio.md)).
- **No $EF95 buffer in this step (question Q1).** zerobas's mount reads go into SECTOR_BUF (k:268-272, rd_dbuf + fat_media,
  then the boot sector), and every DSKIO transfer clears DBUF_TAG (d:36 `dbt_clr`) -- so a separate mount buffer saves no
  read today. And $EF95-$F194 is not free: P1_BLIT is at $EFFE by ruling ("Keep $EFFE until step 3"), and **zerobas's
  boot/H.RUNC stack runs in $F048-$F09F** (atlas, ZBD dos/basic: `I:M` $F08C-$F09F, `H:M` $F048-$F09F; interp.asm:205-221
  runs init_ext_roms and hrunc on the HIMEM-$F380 layout's stack). A sector read there at H.RUNC would overwrite it.
- **Two blockers, both RAM, no ROM bytes:** the 15 B BDOS_WR*/FWR_* block has no free CF home (12 B free in the kernel
  cells, 26 B wanted) -- an overlay sweep (step B2) decides; and SECTOR_BUF's target span holds 87 B of Disk-BASIC /
  BOOT-ONLY cells that must move first (step B5, main + sub + disk equates; home = Q2).
- **Code changes, only:** 2.5 (DRVTBL on every host, DRV_TRAMP gone: net ROM SAVING, est. ~20 B, not measured) and the
  disk.asm asserts (0 B). Every other step is equates-only.

## 1. Inventory -- every declared cell in $E595-$F194 (DOS = reached under a BASIC-less C-BIOS running MSX-DOS)

### 1a. $E595-$EB94 (the CF's drive-A FAT image -- must end up empty for step 3)

| addr | name(s) | B | declared | who uses it | DOS? | atlas ZBD | note |
|---|---|---:|---|---|---|---|---|
| $E595 | FAT_FATSEC | 2 | eq:417 | disk (fpb 9, f 4, k 1, rt 1) | DOS | H D B | parked 2.4b plan(2); step 3 deletes |
| $E597 | FAT_WRTMP | 2 | eq:534 | disk | DOS | D B | parked; step 3 |
| $E599 | FAT_WRTMP2 | 2 | eq:535 | disk | DOS | D B | parked; step 3 |
| $E59B | FAT_ALLOCHINT | 2 | eq:636 | disk (fpb 3, k 2) | DOS | H D B | parked; step 3 (CF candidate $F302) |
| $E59D | FAT_DEFER | 1 | eq:558, sv:3409 | disk; main declares (sv-savdisk.inc names it) | DOS reads, BASIC LOAD sets bit 7 | H D B | parked; step 3 |
| $E59E | FAT_FCACHE | 1 | eq:564, sv:3412 | disk (LOAD) | BASIC | -- | parked; step 3 |
| $E59F | RND_HSEC | 2 | eq:569 | disk: rh_check in read_sector (d:567-590) reads it on EVERY read; PUT sets it | DOS reads, BASIC sets | H | parked; step 3 |
| $E5A1-$E7AC | -- | 524 | -- | nothing (U3, D-COPYSLOW; atlas blank) | -- | -- | free; TXTMAX $E7AD (sv:2594) is a NOT-A-CELL ceiling |
| $E8AD | SECTOR_BUF = FAT_DBUF = FSECTOR_BUF = BD_LINE | 512 | eq:331/525, sv:3378/3398, f:1025 | disk only (~60 sites) | DOS | H D(DR) B(DR) | data buffer, dskio's page-1 bounce (d:43-59), BASENT trampoline (k:3681-3686), mount reads (k:268-272), date line |
| $E8C6/$E8C7 | BD_DAY / BD_MON | 1+1 | f:1028-1029 | disk INIT date prompt | DOS (boot) | in SECTOR_BUF | travel with SECTOR_BUF |
| $EAAD | WBUF = FAT_MBUF = FWBUF | 512 | eq:549/526, sv:3393/3399 | disk only | DOS | D B | dir / FAT sector; DSKI$ buffer (k:5826) |

### 1b. $EB95-$ED94 (the CF's dir/FAT buffer -- WBUF's target)

| addr | name(s) | B | declared | who | DOS? | atlas ZBD | note |
|---|---|---:|---|---|---|---|---|
| $ECA1 | WRBLK_MULACC (= WBUF+500) | 4 | eq:642 | disk WRBLK (k 11) | DOS | in WBUF | moves with WBUF, no action |
| $ECB6 | FAT_CURCLUS | 2 | eq:347 | disk (fpb 5, k 11, d 1, rt 1): srd_load / fat_read_file_sector; ASCII LOAD keeps it across hook calls | DOS | H D B | **must move** |
| $ECB8 | FAT_CLUSSEC | 1 | eq:348 | same | DOS | H D B | **must move** (keep +2 adjacency) |
| $ED54-$ED62 | BDOS_WRCLUS / WRFIRST / WRSECIDX / WRBUFLEN / WRBYTES / DIRSEC / DIROFF = FWR_* | 15 | eq:498-504, aliases eq:527-533 | disk: SEQWRITE (per call since S3/S4), SAVE / SAVE ,A / COPY / BSAVE (FWR_*), fat_find's outputs (DIRSEC/DIROFF) | DOS | WRFIRST/WRBYTES B; DIRSEC/OFF H D B | **must move**; no free 15 B home (Q4 / step B2) |
| $ED6B | BDOS_SRCHIDX | 2 | eq:401 | disk SFIRST/SNEXT (k:8907-8927) -- persistent between calls | DOS | D | **must move**; CF home $F2FE (measured, drvswap_probe) |
| $ED79 | FREAD_LEFT | 4 | i:259 | disk ASCII LOAD / MERGE (fatio-body 4, rt 6, k 2) | BASIC | -- | **must move**; S6c-e (parked) delete it |
| $ED81 | FREAD_OFF | 2 | i:258 | same | BASIC | -- | **must move**; S6c-e delete it |

### 1c. $ED95-$EF94 (the CF's data buffer -- SECTOR_BUF's target)

| addr | name(s) | B | declared | who | DOS? |
|---|---|---:|---|---|---|
| $ED9F | DRV_TRAMP | 20 | i:384 | disk build_drvtbl (i:689-709), only behind set_ramad's $FF gate (CF-BIOS host); nothing can call it (DRVTBL finding) | CF-host only; atlas: never written on ZBD |
| $EE4D | FCH_RECLENS | 32 | sv:4276 | disk k:1111/3331, sub/filestmt.asm:202-206 | BASIC |
| $EE77/$EE79/$EE7D | GP_SRC / GP_LEFT / GP_RECNO | 2/2/4 | sv:4713-4714/4280 | disk (k, f, d, rt) | BASIC |
| $EEC3 | FLD_CUROFF | 2 | sv:951 | disk k | BASIC |
| $EEC6-$EEC9 | LRSET_JUST / LRSET_W / LRSET_DEST | 1/1/2 | sv:958-960 | disk k (JUST), basic/field.asm, sub/lrsetst.asm | BASIC |
| $EEEE/$EEF9/$EEFB | COPY_SRC / COPY_CLUS / COPY_LEFT | 11/2/4 | sv:4664-4666 | disk k (BASIC COPY) | BASIC |
| $EF42-$EF47 | SCAN_PRIM / SLOT / INIT / IY | 1/1/2/2 | sv:3085-3088 | main islands/basicrom/missing/subrom-boot -- **live across every cartridge INIT** (held across RDSLT/CALSLT) | BOOT-ONLY (main's scan; not on the nobasic host) |
| $EF48 | DISK_FCB = DISK_FCB_DRV = DK_FCB_DRV | 1 | sv:3098-3099, k:668 | INIT stores 0 (i:610), **fat_mount reads it on every mount (k:265, dsel_bdos)**, BASIC parsers write it | **DOS** |
| $EF49 | DISK_FCB_NAME | 11 | sv:3100 | disk (k 18, d 2, fpb ff_name), main pdfcb/bload, sub2 | BASIC (BDOS paths pass FAT_NAMEPTR) |
| $EF59/$EF5B | DSV_PTR / DSV_END | 2/2 | sv:3212-3213 | main sv-*.inc, sub/loadsave.asm | BASIC |
| $EF62 | FMT_RESULT | 1 | sv:3246 | main format.asm, disk k | BASIC |
| $EF63 | FILES_ENTIDX | 1 | sv:3267 | disk k, pe | BASIC |

### 1d. $EF95-$F194 (the CF's media-check / bounce buffer)

| addr | name(s) | B | declared | who | DOS? |
|---|---|---:|---|---|---|
| $EFFE | P1_BLIT | 27 | i:270, assert disk.asm:103 | installed at H (atlas ZBD `H:D`), called by dskio's bounce (d:59) | DOS (ruled: stays until step 3) |
| $F019 | FLD_END | 2 | sv:4155 | disk k | BASIC |
| $F07B-$F088 | GP_SEC / WITHIN / CLUS / CLIDX / SECINCL / PHYS / FLAGS | 2/2/2/2/1/2/1 | sv:4167-4175 | disk k, rt, f | BASIC |
| $F09A / $F09D | GP_RECLEN / FILES_HASPAT | 2/1 | sv:4288/4291 | disk k | BASIC |
| $F048-$F09F | (no cell) | -- | -- | **zerobas's boot stack**: ZBD `I:M` $F08C-$F09F, `H:M`/`H:MD` $F048-$F09F (both runs); ZBD basic also `B:M` $F052-$F073, $F08A-$F08F | boot / H.RUNC; the B:M writes not determined |

Count: 1a 9 rows (7 cells + 2 buffer rows incl. BD_DAY/MON) ... totals as in section 0 (57 addresses: 23 DOS / 29 BASIC /
4 BOOT / 1 CF-host). BASIC-only list: FAT_FCACHE, FREAD_LEFT/OFF, FCH_RECLENS, GP_* x11, FLD_CUROFF, FLD_END, LRSET_* x3,
COPY_* x3, DISK_FCB_NAME, DSV_* x2, FMT_RESULT, FILES_ENTIDX, FILES_HASPAT.

## 2. Target map

### 2a. The buffers

| buffer | today | target | CF evidence | change |
|---|---|---|---|---|
| WBUF / FAT_MBUF / FWBUF (dir, FAT, DSKI$) | $EAAD | **$EB95-$ED94** | DRVTBL +9 = EB95 ([AE_drvtbl.out](AE_drvtbl.out)); $F351 = EB95 (spec-basic-dskio.md:28) | eq:549, sv:3393 |
| SECTOR_BUF / FAT_DBUF / FSECTOR_BUF (data, bounce, BASENT tramp, date line) | $E8AD | **$ED95-$EF94** | DRVTBL +7 = ED95; CF dos atlas `D:DR` at $ED95-$EF14 = ZBD's `D:DR` in SECTOR_BUF today | eq:331, sv:3378 |
| media-check / bounce | none (SECTOR_BUF) | **none this step** (Q1) | CF DRVTBL +5 = EF95; its page-1 bounce lands there ([AE_p1wa.out](AE_p1wa.out)) | -- |
| A's FAT image span $E595-$EB94 | parked cells + both buffers | **only the 7 parked FAT-cache cells** (step 3 deletes them) | CF DPB A +19 = $E595 | -- |

DSKBUF_PTR (k:5826, `ld hl,FWBUF`) follows automatically -> $EB95, the CF's value. WRBLK_MULACC (WBUF+500) -> $ED89.
BD_LINE / BD_DAY / BD_MON and the BASENT trampoline follow SECTOR_BUF.

### 2b. Every cell that must leave $EB95-$F194

| cell | B | to | evidence it is free / the CF's | risk |
|---|---:|---|---|---|
| BDOS_SRCHIDX | 2 | **$F2FE** | CF working entry root index (drvswap_probe: 2B/2C, FF at prompt); reserved for it by copyslow_overlay_plan §1; ZBD atlas never writes $F2FE-$F2FF | persistent SFIRST->SNEXT; nothing else there |
| FAT_CURCLUS + FAT_CLUSSEC | 3 | **$F300-$F302** (contiguous) | ZBD atlas never writes $F300-$F303; above INIT's SP $F2EC (overlay plan §1 precaution: live across DSKIO / FAT engine) | the CF's $F302-$F303 is its ALLOCHINT candidate -- if step 3 keeps a hint, it needs another cell (Q5) |
| FREAD_LEFT + FREAD_OFF | 6 | **$F2E6-$F2EB** (LEFT $F2E6, OFF $F2EA) | free since 2.4b-4 (overlay plan "Free after"); ZBD atlas blank; BASIC-only, never live at boot | interim: S6c-e delete both |
| BDOS_WR* / FWR_* block | 15 | **not determined** -- step B2 | the kernel cells have 1 B left ($F303). Candidate: overlay the RDBLK block $F2CD-$F2DB (15 B, same size, internal layout kept): RDBLK cells are per-call (overlay plan §2b), BDOS_WR* are per-call under DOS since S3/S4; FWR_* live across SAVE ,A's hook calls and COPY / f0_fill (S6b) -- none of which runs RDBLK or INPUT# (din_fill -> k47b2_seek) **as far as read; not proved** | Q4 |
| DRV_TRAMP | 20 | **deleted** (2.5) | DRVTBL +5/+7/+9 are buffers on the CF; nothing can call them (D-COPYSLOW "DRVTBL ON BOTH") | code change |
| SCAN_* | 6 | **$EF95-$EF9A** (Q2) | ZBD atlas blank $EF95-$EFFD in every run; below the stack's lowest write $F048 by 75 B | live across disk INIT -> **must leave before SECTOR_BUF arrives** (INIT may read a sector: dpb_boot_b on the CF-BIOS host, the date prompt into BD_LINE) |
| DISK_FCB (DRV + NAME) | 12 | **$EF9B-$EFA6** (Q2) | same | DRV is DOS: written at INIT, read at H.RUNC's mount -- clear of the measured stack |
| FCH_RECLENS, GP_SRC/LEFT/RECNO, FLD_CUROFF, LRSET_*, COPY_*, DSV_*, FMT_RESULT, FILES_ENTIDX | 69 | **$EFA7-$EFEB** (Q2), each group's internal layout kept | same; 87 B in all into 105 B ($EF95-$EFFD) | main + sub + disk operands change |
| P1_BLIT, FLD_END, GP_SEC..FLAGS, GP_RECLEN, FILES_HASPAT | -- | **stay** | not in a target buffer once Q1 = "no $EF95 buffer" | Q1 |

Alternative home for the BASIC cells, if Q2 says no to $EF95+: the CF's own Disk-BASIC cells at **$DE78-$DE8F** (atlas, CF
basic: `B:D` on every byte; CF dos: `H:D` only) -- but 24 B, its CONTENT unmeasured, and zerobas lays DOS-only RAM code
there at H (ZBD `H:D`), so DK_FCB_DRV (DOS) cannot go there. Not recommended without a values probe.

## 3. Hazards

1. **The boot / H.RUNC stack is in the CF's media span** (§1d). Anything that reads a sector into $EF95-$F194 at INIT
   or H.RUNC corrupts it -- the reason Q1 is a question and not a step. The CF's own stack at H.RUNC is elsewhere (CF dos
   column: no `M` write in $F048-$F09F). Whatever moves INTO $EF95+ must not be live across the boot either -- only
   DK_FCB_DRV is, and $EF9B is 173 B below the lowest measured write. **Re-run ramatlas after B5 and B6.**
2. **SCAN_* are live across every cartridge INIT** (main's scan holds them across CALSLT, sv:3080-3084). B5 before B6.
3. **disk/disk.asm asserts** (disk.asm:73-85): `SECTOR_BUF - FSECTOR_BUF`, `WBUF - FWBUF` (keep); `FAT_SECPERCLUS < WBUF +
   512` (still true, $F2B8); **`SECTOR_BUF + 512 - WBUF` must flip to `WBUF + 512 - SECTOR_BUF`** (order reverses). Add:
   `WBUF < $EB95` -> error (A's image end), `SECTOR_BUF + 512 > P1_BLIT` -> error. disk.asm:89-94 (FAT_DEFER / FCACHE <=
   TXTMAX_NODISK) unchanged. disk.asm:103 (P1_BLIT run <= FLD_END) unchanged while both stay.
4. **Address-compares / code in the buffer:** d:584-587 (`cp high/low FAT_MBUF`, symbolic -- fine); k:3681-3686 runs the
   BASENT trampoline from SECTOR_BUF (position-independent, k:3688 -- fine at $ED95); k:1185-1196 SFIRST's DTA scratch =
   SECTOR_BUF halves via DOS_DTAPTR (symbolic). No literal $E8AD / $EAAD in any `.asm`, test or probe (grep).
5. **DRVTBL** (i:837-846): +5/+7/+9 = DRV_TRAMP+0/5/10, written only on the CF-BIOS host (i:689); on C-BIOS +9 = FWBUF via
   k:5826 and +5/+7 are power-on $C9 (AE_drvtbl.out). 2.5 publishes `dw <media>, SECTOR_BUF, WBUF` on every host --
   must come AFTER B4/B6 or use the symbols (it should use the symbols). DRV_TRAMP sits in SECTOR_BUF's target: delete it
   before B6.
6. **dskio's page-1 bounce** (d:43-59) and P1_BLIT read SECTOR_BUF by symbol, page 3 either way -- fine. P1_DEST $F2F7
   unaffected.
7. **MSX-DOS / $F37D / DTA:** MSXDOS.SYS writes none of $E595-$F194 (atlas ZBD dos: only `D:D`, and `D:DR` inside SECTOR_BUF
   -- RAM code writing the data buffer; the CF shows the same `D:DR` in ITS data buffer). Predicted: after B6 the ZBD
   `D:DR` rows move to $ED95+, matching the CF's column. DOS_DTAPTR $F23D untouched.
8. **TXTMAX / diskless:** buffers move UP (away from TXTMAX $E7AD), so the disk build's heap ceiling is unaffected. The
   diskless build (TXTMAX_NODISK $F380, sv:2608) loses nothing: every cell moved is DISK-ONLY or BOOT-ONLY and stays below
   $F380 -> floorcensus-acceptance / wszero-acceptance must stay green. (Step 3's edge, already filed in the item: a
   CLEAR to $F380 lets the heap reach $E7AD over A's future image.)
9. **CTRL boot (D-BOOTKEYS):** HIMEM $E48D, FCB slot n = $E4CB + 37(n-1), so a 6th slot would be $E584-$E5A8 -- over the
   parked FAT-cache cells. Whether a CTRL boot allows disk file #6: **not determined** (pre-existing; Q6).
10. **Probe apparatus:** [omsx_session.py:76-83](../probes/disk/omsx_session.py) OWN_RAM_RANGES is ALREADY stale (P1_BLIT
    $EE40, WA_SEG $EA9C) and lists DRV_TRAMP -- update it in 2.5 / B6, or the PC gate misclassifies.
    [tests/msxtest.py:170-176/245-249](../tests/msxtest.py) seeds P1_BLIT / SECTOR_BUF / WBUF by symbol (fine).
11. **ram-map / atlas are generated:** `make ram-map-doc` each commit; tools/ram-width-allow.txt may need a pin moved.

## 4. Steps (each one commit; DOS-path first per Joost 2026-12-01)

Step 0 (no commit): re-measure the 32 KB / 128 KB COPY (copytime_probe.py@75c35e018) -- the ruling's first item; the baseline
every step after is scored against.

| # | commit | files | ROM bytes | DOS? |
|---|---|---|---|---|
| B1 | BDOS_SRCHIDX -> $F2FE; FAT_CURCLUS/CLUSSEC -> $F300-$F302; FREAD_LEFT/OFF -> $F2E6/$F2EA | eq:347-348/401, i:258-259 | 0 (operands) | yes |
| B2 | **read-only sweep** (scratchpad, no commit): live ranges of the 15 B BDOS_WR*/FWR_* block vs the RDBLK block and every other per-call cell, the overlay plan's method; output: an address or "none" -> Joost (Q4) | -- | -- | yes |
| B3 | BDOS_WR*/FWR_* -> the B2 address (+ an `IF` assert per overlay) | eq:498-504 | 0 | yes |
| B4 | WBUF / FWBUF -> $EB95; disk.asm asserts (hazard 3: adjacency check deferred to B6, add `WBUF >= $EB95`) | eq:549, sv:3393, disk.asm:73-85 | 0; main byte-identical (verify) | yes |
| B4b | 2.5: DRVTBL +1/+5/+7/+9/+11/+15 as the CF on every host, DRV_TRAMP + drv_targets deleted, OWN_RAM_RANGES updated | i:684-846, probes/disk/omsx_session.py | **~ -20 B** (est.: bdt_tramp loop + 4 B table; the gate move not priced) | yes |
| B5 | Disk-BASIC / BOOT cells out of $ED95-$EF94 into $EF95-$EFEB (Q2), group layouts kept | sv:951-960/3085-3100/3212-3267/4276-4280/4664-4714; ABI regenerated | 0 (main, sub, disk operands) | SCAN_* / DK_FCB_DRV yes, rest BASIC |
| B6 | SECTOR_BUF / FSECTOR_BUF -> $ED95; adjacency assert flipped, `SECTOR_BUF + 512 <= P1_BLIT` added | eq:331, sv:3378, disk.asm:82-84 | 0; main byte-identical (verify) | yes |

Then step 3 (A's image at $E595, B's at $DF94 -- P1_BLIT's home decided with it), step 4, D-COPYSLOWCLEAN.

**Gates, every commit:** ram-map-check (after `make ram-map-doc`), diskrom-abi-check, switch-build-check, `make basic-reloc`
(walls; B4/B6 main byte-identical), ramatlas-acceptance (re-measure; regenerate docs/ram-atlas.md), nobasic-acceptance,
bdos-acceptance, bdos-cfhost-acceptance, bdosf37d-acceptance, dossession-acceptance, copy-acceptance, catcopy-acceptance,
wcache-acceptance, p1dta-acceptance, p1multi-acceptance, fdcmasked-acceptance, bootkeys-acceptance (CTRL layout),
diskguard-acceptance, diskbasic-acceptance, programs-acceptance; seqwmode-acceptance, fcb0-acceptance, seqbugs_probe.py rows
R1..R4 unchanged; SDSNAT1C + frayd1.dsk through the disk corpus (boot-path changes: B4b, B5, B6); a C-BIOS re-pin note
(disk ROM changes).
**Per step extra:** B1 -- test_fat_read_file_sector, test_wrblk_extend (FAT_CURCLUS), diskascii-acceptance (FREAD_*),
SFIRST/SNEXT in dossession. B3 -- test_wrseq_position, test_wrblk_fsize, test_wrblk_extend, test_seqin, test_fat_dir_create,
test_hk_auto_name, asavechan-acceptance, diskascii-acceptance. B4 -- dskio-acceptance (DSKI$/DSKO$ through $F351),
test_rand_straddle, test_rand_extend, test_fat_write_fat_entry, test_save_fathold, test_loadrun. B4b -- bdos-cfhost-acceptance,
nobasic-acceptance on all three hosts. B5 -- nodisk-acceptance, floorcensus-acceptance, wszero-acceptance, test_open_len,
test_field, test_hk_dpbload / dpbsave, test_loadbase, test_wildcard, test_bootdate, test_rand_*; LSET/RSET, FIELD, COPY,
FILES rows of diskbasic. B6 -- test_getdpb, test_fat_find, test_fat_next_cluster, test_bootdate (BD_LINE), test_p1rdblk,
p1dta / p1multi (bounce), the BASENT rows of dossession (trampoline in SECTOR_BUF).

## 5. Questions only Joost can answer

- **Q1 -- a media-check / bounce buffer at $EF95?** Evidence for "not now": zerobas mounts into SECTOR_BUF (k:268-272), and
  d:36 clears DBUF_TAG on every transfer, so a separate buffer saves nothing until dbt_clr becomes per-buffer; P1_BLIT is at
  $EFFE by his ruling; the boot / H.RUNC stack is in $F048-$F09F (atlas). Evidence for "yes": DRVTBL +5 publishes it on the
  CF, and its page-1 bounce uses it (AE_p1wa.out). A "yes" needs: the boot stack moved below the claim first (as the CF's),
  P1_BLIT rehomed (step 3), mount reads + bounce redirected, dbt_clr per buffer -- ROM cost not determined.
- **Q2 -- may the 87 B of Disk-BASIC / BOOT cells live at $EF95-$EFEB** (zerobas has no media buffer there; all measured
  idle on zerobas, 75 B below the stack)? If not: the CF's $DE78-$DE8F (24 B, unmeasured content, and not for DK_FCB_DRV),
  or wait for step 3 to say whether $DF94-$E593 (B's image) stays empty.
- **Q3 -- DRVTBL +5 (2.5): publish $EF95 even though zerobas keeps no buffer there** (the CF's value; a program that writes
  through it would hit the B5 cells), or leave +5 unwritten?
- **Q4 -- the 15 B BDOS_WR*/FWR_* block:** take the B2 sweep's overlay (RDBLK block, predicted safe, not proved), or resume
  2.4b-5 S6c-S6e first (SAVE ,A as channel #0 removes FWR_*'s only cross-call use, and ASCII LOAD / MERGE remove FREAD_*)?
  That reorders his "non-BASIC first".
- **Q5 -- FAT_CURCLUS at $F300-$F302** takes the CF's $F302 (its ALLOCHINT candidate). Acceptable as interim, with step 3
  deciding the hint's cell?
- **Q6 -- not determined, for the record:** whether a CTRL boot allows disk file #6 (slot $E584-$E5A8 over the parked cells);
  what main writes at $F052-$F073 / $F08A-$F08F in the ZBD basic run's B moment (no cell declared there).
