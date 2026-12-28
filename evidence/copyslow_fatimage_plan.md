# D-COPYSLOW step 3 -- the FAT image(s) with the CF-3300's write-back (PLAN, no code)

Read-only sweep, 2026-12-01, HEAD `8be91918c` (step 2 B6 done). Nothing built, run or committed. Sources: our own
code, [D-COPYSLOW.md](../todo/done/D-COPYSLOW.md), the recorded `scratchpad/AE_*.out`, `build/disk.sym` (sizes =
label-to-next-label distances, padding included -- an upper bound). "Predicted" = by reading. "Not determined" = not proved.
Abbreviations: fpb = basic/fat-prim-body.inc, f = disk/fat.asm, k = disk/kernel.asm, d = disk/driver.asm,
rt = disk/runtime.asm, pe = disk/pageenv.asm, eq = disk/equates.inc, i = disk/init.asm, sv = basic/sysvars.inc.

## 0. Answer first

- **Why COPY seeks:** the engine holds ONE FAT sector (WBUF, tagged by FAT_FATSEC) and reads entries out of the DATA
  buffer (fat_next_cluster, fpb:467-505, reads the FAT sector into FAT_DBUF = SECTOR_BUF). Per destination cluster a
  WRBLK copy does: a FAT read for the free scan (fac_loop, fpb:682-706: fac_cacheinit says "nothing cached" when clean),
  a mark + link patched in WBUF, then **both FAT copies written** (wx_out -> frl_flush -> fat_write_buf_allfats,
  d:428-433, f:441-461); the source's RDBLK reads its FAT sector per cluster (frs_head -> fat_advance, fpb:589-597).
  Each is a trip from the data track to track 0 and back. Plus a sector-1 media read at EVERY mounting BDOS call
  (fat_geom_read, k:264-275). 32 KB: 209 R / 139 W / **128 seeks** vs the CF's 150 / 72 / 16 (AE_copytime32_s6b.out).
- **The CF (recorded only):** one 1536 B image per drive (A $E595, B $DF94; DPB +19 points at it), loaded at each
  operation's mount (sector 1 media read, then FAT sectors 1..n) and kept while DSKCHG answers "unchanged" (the timed
  2 s rule zerobas already copies: k:55-69); written back ONLY when changed, at the operation's end, both copies, each
  copy written whole then read back whole (no-store reads); never written onto a disk swapped in mid-operation.
- **Design:** the image at the DPB +19 address; every FAT read / write is a RAM access; a dirty flag; one `img_flush`
  at the CF's points; the per-sector cache (FAT_FATSEC, WRTMP2's tag, FAT_DEFER's 3 bits, FAT_FCACHE, the SAVE /
  ASAVE / LOAD holds, the straddle paths) deleted. **ROM: predicted net SAVING (~800 B of engine replaced by ~300 B).**
- **Must measure first (M1-M3):** where the CF writes back in a multi-chunk COPY (FCLOSE or each WRBLK); what it does
  with a DIRTY image after a > 2 s pause; and where A's image goes with CTRL held -- **zerobas's CTRL slot 6 already
  overlaps $E595-$E5A8 TODAY** (finding, §4.6).

## 1. How zerobas reads and writes the FAT today

| routine | site | reads | writes | cache it uses |
|---|---|---|---|---|
| fat_mount -> fat_geom_read | fpb:207, k:264-275 | sector 1 -> SECTOR_BUF (media ID; BPB sector 0 if none) | -- | none; resets FAT_DEFER := 0 (fpb:277) and FAT_ALLOCHINT := 2 (fpb:290) every call, then dpb_mnt (k:8002) |
| fat_locate | k:7106-7127 | -- | PARITY, BYTEIDX | entry -> (sector, byte index) |
| fat_next_cluster | fpb:467-538 | the entry's sector -> **SECTOR_BUF** (FAT_DBUF), the next one too on a straddle (fnc_straddle) | FAT_FATSEC | none, except LOAD: FAT_DEFER bit 7 -> sector into WBUF, tagged by FAT_FCACHE (fpb:486-497; set k:6353, cleared k:6385) |
| fat_read_file_sector / frs_head | fpb:560-597 | data sector; fat_advance per cluster end | FAT_CURCLUS / CLUSSEC | none |
| fat_alloc_cluster | fpb:656-750 | scan from FAT_ALLOCHINT; sector -> WBUF when FAT_WRTMP2 differs | EOC via fat_write_fat_entry_hot; ALLOCHINT := c+1 | WRTMP2 = scan's sector; fac_cacheinit (f:359) seeds it only when WBUF is dirty |
| fac_entry_from_wbuf / fac_straddle | fpb:751-777 | the next sector on a straddle (flushing a dirty WBUF first) | -- | WRTMP2 |
| fac_cached_entry | rt:32-43 | as above | -- | WRTMP2 (getalloc, fat_have_free_cluster) |
| fat_write_fat_entry | fpb:794-920 | the sector (fat_read_fat_sector -> rd_fatsec, always) | patch in WBUF; a straddle writes both copies then reads the next sector (fwe_byte1) | -- |
| fat_write_fat_entry_hot | f:406-438 | only if FAT_FATSEC differs (flushing dirty first) | as above | FAT_FATSEC |
| fwe_finish | fpb:906-916 | -- | **both copies at once** unless FAT_DEFER bit 0 asked to wait -> bit 1 "dirty" | FAT_DEFER |
| fat_write_buf_allfats | f:441-461 | -- | WBUF -> FAT_FATSEC + k*SECPERFAT, k < NUMFATS | clears FAT_DEFER |
| frl_defer / frl_flush / frl_xdone / frl_xfail | k:367-386 | -- | flush if bit 1 | FAT_DEFER |
| fdh_rehold (SAVE hold, bit 2) | pe:145-151; set sv-savdisk.inc:45-46, k:2627 (SAVE ,A) | -- | -- | FAT_DEFER |
| fat_count_upto / fcf_* (free count, SAVE fits) | fpb:956-1060; fatfits-body.inc:28 | every FAT sector, straddles | -- | WRTMP / WRTMP2 as counters |
| fat_have_free_cluster, getalloc_body | k:5293-5320, k:8874-8920 | every sector via fac_cached_entry | -- | WRTMP2 |
| frnd_next, frl_alloc, frl_ext (GET / PUT) | f:128-140, k:28-48 | per step | deferred, one flush per call (frl_xdone) | FAT_DEFER |
| fdel / KILL / wrblk shrink | k:9350-9360, fat-delete-body.inc:78, k:5020-5060 | fat_next_cluster per cluster | fwfe_zero / fat_write_fat_entry: **both copies per cluster** | none |
| wroe_step (A') | k:3240-3253 | none when the cluster is our fresh tail (CURCLUS + 1 = ALLOCHINT) | -- | ALLOCHINT |
| rh_check / rh_flush / rh_init | d:573-598, k:7223-7244, k:218 | -- (a data cache, NOT FAT: PUT's held DATA sector in WBUF) | RND_HSEC | -- |

**A WRBLK-based COPY, per destination cluster** (wrblk_read_or_extend_sector, k:4646-4683; AE_copyslow_fatpaths.out,
11-27, before A' -- the 128 KB split by path is not recorded): (1) the cluster ends -> wroe_step: no read (A');
(2) wroe_need_extend -> wroe_ext (d:414-433): frl_defer, fat_alloc_cluster scans -- WBUF is clean after the last
flush, so fac_cacheinit = $FFFF and **one FAT read** (R2/R3; +1 on a straddle); the EOC and the link are patched in
WBUF (deferred); wx_out -> frl_flush -> **two writes** (Wn in FAT1, Wn+3 in FAT2); (3) fat_read_file_sector
**pre-reads the destination sector** before wrblk_body overwrites it (k:4683, k:4410 wr_sbuf) -- data, not FAT,
but it costs a rotation per sector. The source side (RDBLK, one 32 KB call): frs_head -> fat_advance ->
fat_next_cluster: **one FAT read per cluster into SECTOR_BUF**. Net: ~1 + 2 track-0 commands per destination
cluster and 1 per source cluster, each a seek out and back: 128 seeks for 32 clusters.

## 2. What the CF-3300 does (D-COPYSLOW.md's measurements only)

- **Image:** fixed $E595, sized for the largest FAT: 360 KB fills $E595-$E994, 720 KB $E595-$EB94 (AE_fatdest.out).
  Drive B's at $DF94-$E593 after the B: prompt; back on A:, A's is re-read (Q6, AE_sessops.out). DPB +19: A $E595,
  B $DF94 (drvswap_probe). Its one cell under the image: $E594, written in every operation (U2). The CTRL layout of
  the image: **not determined**.
- **Load:** every operation runs the same mount: sector 2 (1-based = logical 1) -> $EF95 (media check), then 2,3,4 ->
  $E595/$E795/$E995 (Q5, AE_dosops.out). Each COPY / DIR reads it again, swap or not (Q3: 12 FAT reads per COPY,
  6 per DIR, AE_fatcache.out); within a COPY no FAT read in the data phase (AE_fatdest.out order). Cause (our
  inference, not measured on its kernel): DSKCHG's timed answer -- "unchanged" within ~2 s of the last sector
  command (D-DSKCHG, k:7334-7341). Also unexplained: R2 R3 into $EB95 mid-COPY (not determined).
- **Write-back:** only when changed (REN / TYPE / DIR write no FAT; COPY, DEL, SAVE do). Order at the COPY's end:
  `E1 D1  W2 W3 W4 R2 R3 R4  W5 W6 W7 R5 R6 R7` -- directory sector written + read back, then each copy written
  whole and read back whole; the read-backs store nothing (no buffer window). SAVE writes data, directory, both
  copies before returning (SESS=basic3). Channel PRINT# x200: 33 R / 28 W for ~20 data sectors (AE_fdcchan.out) ->
  ONE write-back at CLOSE. 32 KB COPY: 72 W = 64 + 8 (one write-back); **128 KB: 281 W = 256 + 25 (~3 write-backs:
  per WRBLK chunk or per FCLOSE -- not determined, M1)**.
- **Swap mid-COPY (Q4):** the CF writes the remaining data to the new disk, never its FAT or directory, then stalls
  (hang or openMSX artefact: not determined).
- **Not recorded:** a dirty image after a > 2 s pause (M2); DSKRST / an unclosed WRBLK; the read-back error face;
  a FAT larger than 3 sectors; CTRL (M3).

## 3. The design

**3.1 Places.** Image A = $E595..+1535, image B = $DF94..+1535; the address comes from the mounted drive's DPB
+19..20 (dpb_mnt fills it: DSK_CURDRV 0 -> $E595, 1 -> $DF94; ~8 B in dpb_mnt, k:8002 / dpb_fill f:1546), as the CF.
State: **IMG_ST** 1 B -- bit 0 A loaded, bit 1 B loaded, bit 7 dirty (the mounted drive's; one physical drive, so
one dirty image at a time, flushed before any swap). Home: $E594, the CF's cell under A's image (pending M3/M4 --
under CTRL zerobas's slot 6 covers it). Geometry: the 7 FAT_* cells (eq:343-364) stay the engine's decoded copy.

**3.2 Load (`img_load`, ~25 B).** fat_mount (fpb:207) keeps its sector-1 media read into SECTOR_BUF (the CF's
$EF95 read; Joost ruled no $EF95 buffer), derives the geometry as now, dpb_mnt, then ONE DSKIO read of SECPERFAT
sectors from FATSTART into the image; IMG_ST := this drive loaded, clean. SECPERFAT > 3 (BPB-path disks only; fmd_tab
f:fmd_tab max 3): refuse the mount (Q6). FAT_ALLOCHINT's reset (fpb:290) goes with it.
**Skip (`mnt_keep`, ~20 B):** at fat_mount's top, after dsel_bdos (k:265): if IMG_ST says this drive is loaded and
JIFFY - DSK_STAMP < 100 (dskchg_body's test, k:58-63, shared as a helper) -> no read: refill the FAT_* cells from the
DPB (`dpb_geo`, ~30 B: SPC = +6+1, FATSTART +8, NUMFATS +10, FIRSTDATA +12, TOTCLUS = +14 +1, SECPERFAT +16, FIRSTROOT
+17) -- the cells are per-call (2.4b-1a) and INIT's stack (SP $F2EC) runs just above them, so they are not trusted
across calls. This is the CF's "unchanged" path: no media read, no image read, no seek to track 0.
**Invalidate (IMG_ST := 0):** INIT (beside rh_init, i:617); dskchg "unknown" reaches fat_mount through getdpb (d:403) and
the > 2 s test reloads anyway; dsel_bdos's swap (k:5800-5810) and drv_select (k:677) -- after flushing a dirty image,
BEFORE the prompt; FORMAT (dskfmt_body, k:7402); DSKO$ / WRABS (f:1864) / an external $4010 DSKIO write that hits the
FAT span (not determined how to tell ours from a caller's: the cheap form is "any WRABS / DSKO$ invalidates").

**3.3 Access.** `fat_ent` replaces fat_locate (k:7106): HL = DPB+19 base + cluster*3/2, PARITY kept. Read = 2 loads
+ nibble (~20 B) -- no straddle, no I/O, no carry-flag error. Write = patch + IMG_ST bit 7 (~28 B). Then:
fat_next_cluster, fat_read_fat_sector, rd_fatsec, fac_entry_from_wbuf, fac_cached_entry, fat_b01, fnc_* -> fat_ent
reads; fat_write_fat_entry / _hot / fwfe_zero -> one `fat_set`; fat_alloc_cluster / fat_have_free_cluster /
getalloc's scan / fat_count_upto -> one RAM scan (`fat_scan`: count-or-first-free, registers only -- no read_sector
inside, so WRTMP / WRTMP2 become registers). LOAD's FCACHE path, wroe_step (k:3240, A' is free once a read is RAM),
fac_cacheinit / fac_flushdirty, fdh_rehold, frl_defer, and SAVE / SAVE ,A / LOAD's FAT_DEFER stores (sv-savdisk.inc:45,
k:2626, k:6353, k:6385) all go. Allocation start: the caller's own last cluster + 1 (FWR_CLUS / WRBLK_PREVCLUS /
GP_CLUS), wrapping to 2 -- no hint cell (Q4); a RAM scan of 713 entries is ~50 ms worst case per allocation.

**3.4 Write-back (`img_flush`, ~45 B).** If bit 7: for k = 0..NUMFATS-1: write SECPERFAT sectors image -> FATSTART +
k*SECPERFAT, then read each back (into WBUF -- after rh_flush, since PUT's held sector lives there -- Q1), clear bit 7.
Errors: the writes and reads go through bdos_dskio (fpb:122, DISKVE under MSX-DOS: Retry / Ignore / Abort as for any
sector); bit 7 stays set on a failure. Called at (pending M1): **FCLOSE** (close_read, d:1011, after the directory
update, as `E1 D1 W..`), **FDEL** (k:9330), **Disk BASIC CLOSE** (hce_fat k:2692 / hk_chclose k:3013), **KILL**,
**SAVE / BSAVE / SAVE ,A end** (sdw_end k:7747-7755, before fat_dir_update -- the CF's order is directory first: Q1),
**DSKRST** ($0D, today a stub: rt:222-230), and **before a swap prompt**. Not at: REN, DIR, TYPE, FILES, LOAD.
The write-through sites go: wx_out's flush (d:428), frl_xdone's (k:367), fwe_finish's allfats (fpb:906-916).

**3.5 Drive B.** Two logical drives only (DRVCNT 2, i:566-578). With CTRL held, $DF94-$E593 is BASIC's (HIMEM
$E48D, eq:718; slots from $E4A6) and B is never mounted. Under MSX-DOS a B: operation still mounts the BASIC-named
drive (D-DOSDRVBX), so B's image is only reached from Disk BASIC until that is fixed (Q8).

**3.6 The 7 parked cells.** FAT_FATSEC, FAT_WRTMP, FAT_WRTMP2, FAT_FCACHE: deleted (no sector tag; registers).
FAT_ALLOCHINT: deleted (3.3) or a cell outside the image (Q4). FAT_DEFER: becomes IMG_ST bit 7 (main's declarations
sv:3414 / 3417 and disk.asm:95-98's asserts go). **RND_HSEC is not a FAT cell** (PUT's held data sector, read on
every read_sector by rh_check): it needs a home outside the image (Q3; candidates by reading: $EFEC-$EFFD, the gap
between B5's cells and P1_BLIT -- its MSX-DOS-side use not determined, needs the atlas).

**3.7 ROM room.** check_disk_walls needs a build; the last recorded run said 154 B usable, largest hole 40 B
(scratchpad/AE_s3b_reloc.out, an older build -- never quote, re-run `make basic-reloc`). From build/disk.sym:

| deleted / rewritten | B | new | B (est.) |
|---|---:|---|---:|
| fat_next_cluster..fat_b01 (fpb, $6960) | 90 | fat_ent + read | 40 |
| fat_alloc_cluster..fac_comb ($69FB) | 127 | fat_scan (alloc + count) | 45 |
| fat_write_fat_entry..fwe_err ($6A7A) | 119 | fat_set (+dirty) | 28 |
| fat_count_free..fcf_done ($6AF1) | 168 | (fat_scan) | 0 |
| fac_cacheinit..fwba_loop (f, $4796-$4801) | 83 | img_flush | 45 |
| fat_locate (k) 34, rd_fatsec 10, fac_cached_entry 24 | 68 | img_load + mnt_keep + dpb_geo | 75 |
| fat_have_free_cluster 41, getalloc scan ~40 | 81 | calls into fat_scan | 15 |
| frl_xdone..frl_flush 34, fdh_rehold 12, wroe_step 26 | 72 | DPB +19, IMG_ST invalidations, flush calls (~8 sites) | 40 |
| **total** | **~808** | | **~288** |

Predicted net ~+500 B, an upper bound on the deletions (sizes include padding). Region by region the new code is
sited where the old was, so each commit must be checked per pin (the $47C1 fill holds the WRZER veneer at $47D1,
f:424-427 -- fat_write_fat_entry_hot is split around it). Not determined until built.

## 4. Hazards

1. **DSKCHG / disk changes.** The skip trusts the 2 s window: a swap within 2 s of a sector command goes unseen --
   the CF's own rule (k:7334). MSX-DOS programs that call DSKCHG ($4013) get "unknown" after 2 s and getdpb reloads.
   A program that writes FAT sectors with WRABS / DSKIO and then uses the BDOS within 2 s would meet a stale image
   (the CF: not determined) -> invalidate on WRABS / DSKO$ (3.2). FORMAT must invalidate.
2. **A dirty image across a > 2 s gap.** With write-back at CLOSE, a Disk BASIC output channel stays dirty between
   statements; typed PRINT#s in direct mode are > 2 s apart, so the next mount would RELOAD over the unwritten
   allocations -> lost / cross-linked clusters at CLOSE. Never reload over a dirty image; whether to write it back
   first or keep it is M2's answer (the CF on a swapped disk did NOT write -- Q4 -- which argues "keep").
3. **Read-back error paths.** A failed write (write-protect: DSKIO code 0) or read-back (CRC) goes through DISKVE
   under MSX-DOS (bdos_dskio) and DISKOP_ERR under BASIC (dc_result fpb:127). Abort leaves bit 7 set; the next mount's
   rule (hazard 2) decides its fate. The CF's face for these: not measured. Whether the read-back COMPARES: Q1.
4. **Disk BASIC's own FAT users.** SAVE's hold (sv-savdisk.inc:45) and SAVE ,A's (k:2626) are subsumed (one
   write-back at the end -- the CF's SAVE writes both copies before returning: match). LOAD's FCACHE path goes; LOAD
   gains the image load (media + 3 reads; today media + ~1-2) -- the CF's footprint, ~0.4 s slower after idle; also
   FILES / DIR +3 reads after idle (the CF does 6 FAT reads per DIR). Timing-sensitive rows (loaddi, verbclock-type
   probes) may move. PUT's RND_HSEC is untouched in mechanism but rh_check no longer meets FAT reads into WBUF.
   GET / PUT chain extension (frl_ext k:28) loses its per-call flush -> written at CLOSE, as the CF (recslow note:
   "none before CLOSE").
5. **The boot.** INIT mounts via getdpb (i:772) before H.RUNC, on INIT's stack (SP $F2EC, just above the geometry
   cells); the boot loader reads MSXDOS.SYS with RDBLK within 2 s -> the skip path, hence dpb_geo (3.2). dpb_boot_b
   (k:225) builds B's DPB from A's mount: its +19 must be $DF94, its image NOT loaded (IMG_ST bit 1 clear). INIT must
   clear IMG_ST before getdpb (power-on RAM).
6. **CTRL layout -- a live overlap today.** dout_slot0 (f:1372-1381) puts slot 0 at CTRL_HIMEM + 62 - 37 = $E4A6, so
   slot 6 = $E584-$E5A8: it covers $E595-$E5A0 (all 7 parked cells) NOW, and A's image after step 3. Only slots 1-2
   were measured on the CF with CTRL ($E4CB / $E4F0, AE_s1b_slots.out); k:6030's assert guards only the plain layout.
   Where the CF keeps A's image with CTRL (its HIMEM is 1558 B above the plain one: 1536 + one 21 B DPB + 1?) is M3.
   Predicted repro today: CTRL boot, OPEN six files, write #6 past a cluster -> FAT_FATSEC lands in slot 6's FCB.
7. **TXTMAX $E7AD sits inside A's image.** Heap ceiling = min(HIMEM, TXTCEIL) (str-engine.asm:427-433, interp.asm:
   250-260): with HIMEM $DE77 nothing reaches $E595, but `CLEAR 200,&HE600` lets strings over the image (the CF has
   the same exposure, D-COPYSLOW 11-29 note). And **hdl_direct bounds a LOAD by TXTMAX+1 (rt:631-633), not HIMEM**:
   a program file ending in $DE77-$E7AC is read over FCB #0 ($DE90), the slots and (step 3) the image before any
   OOM -- whether a later check stops it first: not determined (read hdl_walk). TXTMAX -> $E595 (or $DF94) is Q5;
   it changes main (ld de,TXTMAX immediates), the floor census (38 DISK-ONLY names in [TXTMAX, TXTMAX_NODISK)) and
   txtceil / floorcensus / wszero rows. TXTMAX_NODISK $F380 is untouched (no disk, no image).
8. **RAM below $E595.** Nothing declared in $E000-$E594 (docs/ram-map.md) and the atlas shows no zerobas write in
   $DF94-$E594 in any scenario (docs/ram-atlas.md rows $DF94-$E594); zerobas's claim ends at DOS_RESV_TOP $DF93
   (i:400). With CTRL: see 6.
9. **Host unit tests** seed WBUF / FAT_FATSEC / FAT_DEFER directly: test_fat_next_cluster, test_fat_alloc_cluster,
   test_fat_alloc_hint, test_fat_write_fat_entry, test_fat_have_free_cluster, test_fat_read_file_sector,
   test_save_fathold, test_hk_dpbsave, test_loadrun, test_rand_extend, test_rand_straddle, test_seqin,
   test_wrblk_extend (+ tests/msxtest.py's seeds). Mechanism tests (alloc_hint, save_fathold) retire with their
   mechanism; the rest re-seed the image.

## 5. Steps (each one commit; FULL battery for RAM moves -- `make gates` collects 22 of 68 suites)

**S0 -- measure (no code).** M1: the CF's 128 KB COPY, the full ordered FDC list (fatdest_probe.py@75c35e018 on MSXBUDIC.ROM):
are the ~3 FAT write-backs each preceded by `E D` (an FCLOSE) or by a data run (end of a WRBLK)? plus zerobas's own
count of COMMAND.COM's RDBLK / WRBLK / FCLOSE calls (our PCs). M2: Disk BASIC on the CF -- OPEN, PRINT# past a
cluster, 5 s idle, PRINT# past another, CLOSE: FAT reads after the pause? the chain on disk afterwards? M3: CTRL
boot on the CF -- FAT-read landing windows (fatdest-style) and DPB A +19's value; OPEN #6's slot. Optional M4:
$E594's values across DIR / COPY / DEL (state tag?); M5: DSKRST and an exit without FCLOSE after WRBLK.

**S1 -- A's image, reads from RAM, writes still through.** img_load on every mount (no skip yet), DPB +19, IMG_ST;
fat_ent read path; fat_set patches the image and writes the touched sector(s) through FROM the image to both copies
(no WBUF read, no straddle re-read); scans in RAM. Deletes FAT_FATSEC / WRTMP / WRTMP2 / FCACHE, LOAD's bit 7,
fac_cacheinit, rd_fatsec, fac_cached_entry, the straddle paths. 🔮 32 KB COPY: FAT reads ~81 -> ~20 (each of ~4-5
mounts now costs 4), writes unchanged (139), seeks ~128 -> ~70-90, time 76.5 -> ~60-65 s.
Gates: copy, catcopy, wcache, dossession, nobasic-dossession, nobasic, bdos, bdos-cfhost, bdosf37d, bdosunop,
diskfull, diskbasic, programs, bootkeys, diskguard, nodisk, savedate, dskio, dskfmt, fmtdos, loaddi, seqwmode, seqmix,
wrblkalt, fcb0, diskascii, asavechan, asavedev, p1dta, p1multi, fdcmasked, geteject, dskib, diskfre, fat-error,
endclose, ramatlas (re-measure); the 13 unit tests of 4.9; ram-map-check, diskrom-abi-check, walls, dead code; the
disk corpus; seqbugs unchanged.
**S2 -- the mount skip.** mnt_keep + dpb_geo; IMG_ST cleared by INIT, dsel_bdos / drv_select swaps, FORMAT, WRABS /
DSKO$. 🔮 32 KB: ~-12 reads (no media + image reload per BDOS call), ~-8 seeks, ~-3 s; DIR / FILES within 2 s of
another command: 0 FAT reads. Gates: S1's + dossession's swap rows, bootkeys, dskib, geteject, dskchg probe rows.
**S3 -- the write-back (the CF's).** bit 7 dirty; img_flush at the points M1 settles; write-through removed (wx_out,
frl_xdone, fwe_finish); fdh_rehold, frl_defer, SAVE / ASAVE holds, FAT_DEFER deleted; read-back; the dirty rule of
hazard 2 per M2. 🔮 32 KB COPY: ~146 R / ~72 W / ~16-20 seeks (CF 150 / 72 / 16), time ~35-45 s (CF 21.8);
128 KB: ~530-545 R / ~265-280 W / ~50 seeks, ~150-180 s (CF 68.8) -- the ACCEPTANCE (1.5x) NOT met: the rest is
WRBLK's pre-read of every destination sector (a read + a rotation per sector, k:4683) and single-sector source reads,
a separate step. Channel PRINT# x200: 64 W -> ~30 (CF 28). Gates: S1's + savedate, asavechan, diskfull (66 paths:
the dirty image on a disk-full exit), wcache's rows rewritten to the new counts, a new swap-mid-COPY row (AE_swapmid).
**S4 -- drive B's image** ($DF94; Disk BASIC first; MSX-DOS after D-DOSDRVBX) + the CTRL layout per M3.
**S5 -- cells and ceiling:** RND_HSEC's home (Q3), the allocation start (Q4), TXTMAX (Q5), docs: concepts/disk.md's
work-area table, spec-diskwcache.md / tier2-m30-alloc-hint-spec.md marked superseded, the item's measurements.

## 6. Questions for Joost

- **Q1 read-back:** read only (the FDC's CRC / RNF is the check) or compare with the image? Into WBUF (after rh_flush)
  or a driver "verify, discard" mode? The CF stores nothing (AE_fatdest.out: the R2-R7 read-backs land in no buffer).
- **Q2 eager load** on every non-skipped mount (the CF's footprint: +3 reads for LOAD / FILES / DIR after idle) or
  lazy (first FAT use)? Charter: faithful incl. speed -> eager recommended.
- **Q3 RND_HSEC:** keep PUT's held-sector mechanism and re-home the word (where?), or follow the CF's data-buffer tag
  ($F23F, AE_buftag.out) in a later step? It is not a FAT cell, so step 3 cannot simply delete it.
- **Q4 allocation start:** from the caller's last cluster (no cell) or keep a hint (the CF's $F302 candidate is
  FAT_CLUSSEC's since B1)?
- **Q5 TXTMAX:** move the disk build's ceiling to $E595 (protects A's image from CLEAR-raised heaps and LOAD's
  hdl_direct bound) -- a divergence only in what a CLEAR above the image destroys -- or leave it at $E7AD?
- **Q6 a FAT over 3 sectors** (BPB-path disks): refuse the mount, or keep an uncached fallback (bytes)?
- **Q7 a dirty image at a > 2 s mount:** decide after M2 (keep / write back first / discard).
- **Q8 drive B:** in step 3 (Disk BASIC only) or after D-DOSDRVBX?
- **Q9 the CTRL slot-6 overlap (4.6):** file it as its own item now, or fold it into S4?
