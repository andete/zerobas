# D-COPYSLOW 2.4b-5 (= S6) -- SAVE ,A and ASCII LOAD / MERGE from FCB #0 (DESIGN, no code)

Read-only sweep of our own source (2026-11-30, HEAD 3878b026e, after S5). Nothing was built or run, and no emulator
was used. Line numbers are from that tree. Addresses are from build/disk.sym (built 21:36, HEAD committed 21:37:
S5's equates, by its values). "Predicted" = got by reading, not run. "Not determined" = not proven.
Inputs: [D-COPYSLOW.md](../todo/done/D-COPYSLOW.md) (2026-11-28 "STATE BY KIND", "WHICH UNMATCHED CELLS MUST
SURVIVE A CALL", 2.4b-2 S1..S5), [copyslow_fcbstate_plan.md](copyslow_fcbstate_plan.md) (S1..S5; its row S6 is this),
[AE_bfiles_kind.out](AE_bfiles_kind.out) / [AE_bfiles_kindb.out](AE_bfiles_kindb.out).

## 0. Three corrections to the brief

1. **The CF-3300's FCB #0 is MEASURED for TOKENISED SAVE / LOAD only.** The MFKIND run typed `SAVE "P.BAS"` and
   `LOAD "P.BAS"` (AE_bfiles_kind.out:13, the final screen); steps `sv` / `ld` wrote $DE90-$DEB4 (:8-9). SAVE ,A,
   ASCII LOAD, MERGE, BSAVE and BLOAD were never run. That the CF's SAVE ,A / ASCII LOAD use FCB #0 is an
   extrapolation. zerobas's tokenised SAVE / LOAD / BSAVE / BLOAD each run inside ONE hook call (below), so they keep
   nothing between calls; only SAVE ,A and ASCII LOAD / MERGE do.
2. **The FWR block does not stop needing a home when SAVE ,A leaves it.** It is the shared per-call write scratch of
   `fat_flush_data_sector` for COPY, PRINT#, APPEND, DSKF, BSAVE / SAVE and the BDOS SEQWRITE (MSX-DOS too, where
   $DE90 is live bridge code: section 2). S6 makes it per call; a per-call home (24 B with FREAD_* and FAT_CURCLUS)
   is a separate step, and the free kernel cells hold 10 B (section 4, S6e).
3. **FAT_FATSEC / FAT_DEFER's hold / FAT_ALLOCHINT stay persistent across SAVE ,A's crossings** after S6: they are
   the FAT-cache cells parked at $E595-$E5A0 (D-COPYSLOW plan step (2)), which step 3 deletes. Not S6's.

## 1. Every reader and writer, and whether the value must survive between calls

k = [disk/kernel.asm](../disk/kernel.asm), d = [driver.asm](../disk/driver.asm), f = [fat.asm](../disk/fat.asm),
rt = [runtime.asm](../disk/runtime.asm), pe = [pageenv.asm](../disk/pageenv.asm), fpb =
[fat-prim-body.inc](../basic/fat-prim-body.inc), fio = [fatio-body.inc](../basic/fatio-body.inc), fiow =
[fatiow-body.inc](../basic/fatiow-body.inc), ficr = [fatiocreate-body.inc](../basic/fatiocreate-body.inc). All
shared bodies assemble only into disk.rom (k:6134-6169, k:3733); main / sub declare none of these cells (grep of
basic/sysvars.inc, disk/basic-resident-abi.inc, sub/, sub2/: no FWR_ / FREAD_ / FAT_CUR* / BDOS_WR* equate).

**The statements, by crossing count:**

| statement | entry | crossings | state between crossings |
|---|---|---|---|
| tokenised LOAD | hk_dpload k:6261 -> hdl_direct rt:622 / hd_* k:7094 | ONE call (marker byte, then the whole file) | none |
| BLOAD | hk_dpbload k:830 ("the whole load is one crossing", k:808-810) | ONE | none |
| tokenised SAVE / BSAVE | hk_dpsave k:6200 / hkds_go, sav_disk_write, bsv_* (k:6186-6198, k:780-800) | ONE | none |
| COPY | hkc_differ .. hkc_fin k:2106-2177 | ONE | none |
| **ASCII LOAD / MERGE** | hk_aopen k:3754 once, then **hk_agetb k:3784 per byte** (main dsk_agetbyte, [files.asm:2213](../basic/files.asm:2213)) | 1 + one per byte | FREAD_*, FAT_CURCLUS / CLUSSEC, SECTOR_BUF's sector |
| **SAVE ,A** | hk_fmake k:2490 -> hk_asav k:2603 once; hk_chout_e k:2611 per window (hco_blk, D-ASAVELINE) or byte; hk_chclose_e k:2675 -> sdw_end k:7712 | 1 + per line + 1 | FWR_* (+DIRSEC/DIROFF), FAT hold, SECTOR_BUF's partial sector |

Between two hk_agetb calls main runs mrg_storeline -> the sub-ROM tokeniser (files.asm:2202-2206); between two
hco_* calls, main's LIST. No disk hook runs in between (by reading; a Ctrl-STOP abandons the stream: not determined
what is left armed -- FAT_DEFER bit 2 in particular).

**FREAD_OFF $ED81 (2) / FREAD_LEFT $ED79 (4)** ([init.asm:258-259](../disk/init.asm:258), literals since 2.4b-4)

| routine | file:line | R/W | survives a call? |
|---|---|---|---|
| fat_io_find | fio:43-49 | W (LEFT := size, OFF := 512) | seeds the stream |
| fat_io_getbyte | fio:71-99 | R/W | **yes for hk_agetb** (ASCII); within one call for BLOAD k:841-873 and LOAD's marker k:6323 |
| hdl_direct / hd_rest / hd_full | rt:623-665 | R/W | within hk_dpload |
| hd_last / hd_end / hdl_walk / hw_* | k:7094-7182 | R/W (OFF = END pointer) | within hk_dpload |

**FAT_CURCLUS $ECB6 (2) / FAT_CLUSSEC $ECB8 (1)** ([equates.inc:347](../disk/equates.inc:347))

| routine | file:line | R/W | survives a call? |
|---|---|---|---|
| fat_open / fat_open_at / fat_advance | fpb:447-459 | W / R | per call, except under fat_io_getbyte (ASCII) |
| fat_read_file_sector / frs_to (`inc` CLUSSEC) / frs_head | fpb:560-614 | R/W | **yes for hk_agetb**; per call for COPY k:2127-2134, LOAD, BLOAD, rdblk_getbyte d:973, rrnd_pos k:9459/9490, wroe k:4563/4654 |
| rrnd_sector | k:1472-1474 | R | per call |
| wroe_step / wroe | k:3210-3219, k:4613-4642 | R/W | per call (WRBLK) |
| ws_walk / ws_at / wfk_cache | k:8133-8156, k:8181 | W / R | per call |
| k47b2_at / k47b2_walked | k:8293, k:8319 | W | per call (RDBLK, INPUT#, SEQREAD) |
| swr_pos -> wrblk_seek; bdos_seqwrite_body; wrseq_wr_writeback | d:949, k:9163-9165, rt:805 | R/W | per call (S3/S4) |
| srd_load -> frs_head | pe:80-81 | R | per call (S2) |

So FAT_CURCLUS / CLUSSEC survive a call **only** for ASCII LOAD / MERGE.

**FWR_* = BDOS_WR* $ED54-$ED5E (11, contiguous: assert k:7700) + FWR_DIRSEC / DIROFF $ED5F / $ED61**
([equates.inc:498-533](../disk/equates.inc:498))

| routine | file:line | R/W | survives a call? |
|---|---|---|---|
| wr_reset (fill 11 B) | k:7686-7699; callers fat_io_create ficr:49, COPY k:2124 | W | -- |
| fat_io_putbyte / fip_store | fiow:58-103 (BUFLEN, BYTES) | R/W | **yes for SAVE ,A** (hco_byte k:2637); within one call for SAVE / BSAVE (disk_putbyte k:579) |
| fat_io_close | fiow:112 | R | SAVE / BSAVE end (one call) |
| fat_flush_data_sector / ffds_* | fpb:1071-1134 (BUFLEN, CLUS, SECIDX, FIRST) | R/W | per call for every user; across crossings only inside SAVE ,A |
| hco_byte's disk-full stamp | k:2651-2659 (BYTES -= BUFLEN) | R/W | SAVE ,A |
| sdw_end | k:7713 (BUFLEN) -> frl_flush / fat_dir_update | R | SAVE ,A's and SAVE's close |
| fat_dir_update / fdir_wrback | fpb:1246-1265, fpb:1204 (DIRSEC, DIROFF, FIRST, BYTES) | R | close of SAVE ,A / SAVE / COPY / CLOSE (per call) |
| slot_rec (ff_found, fdcr_useslot) | fpb:372-380 | W DIRSEC / DIROFF | per call; **SAVE ,A's create leaves them for its close** |
| fat_count_upto / fcf_* (DSKF) | fpb:972-1055 | R/W (counter, $FFFF) | per call |
| fat_fits | [fatfits-body.inc:31-32](../basic/fatfits-body.inc:31) | W | per call |
| COPY hkc_n / hkc_nb / hkc_fin | k:2146-2175 | R/W | per call |
| dout_write / dwr_keep / dout_secread | k:2832-2884, k:2907-2908 | R/W (loaded from the channel FCB) | per call |
| hfa_* (APPEND) | k:2737, k:2752 | W | per call |
| close_read / dout_dirpos / hcc_stamp / fmake_fcb_fill | k:2320, k:2472-2473, k:3016-3020, k:8034-8035 | R/W | per call |
| new_taken / hkn_stamp (NAME) | d:227-235, d:712-721 | R/W | per call |
| fat_delete, rename's ff_name | [fat-delete-body.inc:42-47](../basic/fat-delete-body.inc:42), k:6549 | R | per call |
| cr_copy1, bsw_*, swr_pos, wrseq_wr_writeback, fcb_size_keep, wfs_geom | k:1692-1739, k:9164-9225, d:938-940, rt:741-804, k:3053-3054 | R/W | per call (S3/S4) |
| fat_wclus_x15 | k:6006 | R | per call |

So the FWR block survives a call **only** for SAVE ,A (create -> every crossing -> close). Unit tests name
FWR_BYTES / FWR_DIRSEC by symbol (tests/test_seqin.py, test_rand_straddle.py, test_hk_auto_name.py): an equate move
is transparent to them; a deletion is not.

## 2. $DE78-$DEF5 today

build/disk.sym: INT_H_HIRAM $DDAE, BR1_RAM $DE48, **BR2_RAM = BR_CALLF $DE74** (to $DEB1), **WA_SEG $DEB2**
(WA_SEG_RAM $DEB8, WA_SEG_SET $DEBC), BR5_RAM = BR_GO $DECD, BR_FRAME $DED3, BR_TGT $DEF6, BR_FRM $DEF8, BR_HL $DEFA,
BR_CFOP $DEFC, BR6_RAM = BR_CALS $DF02. Labels are template offsets ([pageenv.asm:180-210](../disk/pageenv.asm:180)).
So FCB #0 ($DE90-$DEB4) = BR_CALLF's last 34 B + WA_SEG's first 3 B; slot 1 ($DEB5..) overlays WA_SEG / br5 already.

- **Who lays it:** install_dos_env (rt:817-856), from lay_page0_env (pe:40) at INIT step 6
  ([init.asm:410](../disk/init.asm:410)) and CALL SYSTEM's hand-off (k:3974) -- nowhere else (grep). Its own
  comment: "WA_SEG and INT_H_HIRAM are BASIC's RAM until MSX-DOS starts" (rt:816).
- **Under BASIC nothing executes it (by reading):** page 0 is the BIOS, so RST 30h / the $F331 door's CALLF go to
  the BIOS (k:109-114); basent_tramp sets $F368 / $F36B back to C9 (k:3683-3696). Not proven by a run.
- **The atlas** ([ram-atlas.md:209-217](../docs/ram-atlas.md:209)): ZBD basic writes $DE78-$DEF5 at H only, and
  ZBD dos at H only; the CF basic writes $DE78-$DE8F at B, $DE90-$DEF5 at H. Its scenarios type
  `OPEN"Y.TXT"FOR OUTPUT AS` cut short and run no SAVE / LOAD, so no file statement shows there.
- **zerobas's own `sv` / `ld` steps** (AE_bfiles_kind.out:26-27): only `op` / `rn` write in $DE77-$DF93 (the slots).
- **With CTRL held** slot 0 = $E4A6-$E4CA ([fat.asm:1364-1376](../disk/fat.asm:1364)); the atlas shows no
  writer and no declared cell in $E494-$E593 (ram-atlas.md:240).

**Verdict:** $DE90-$DEB4 is free under Disk BASIC (predicted), and nothing there is live while a LOAD / SAVE runs.
Under MSX-DOS it is live code (BR_CALLF), so FCB #0 can never hold state for a BDOS caller, and CALL SYSTEM
re-lays it (k:3974) before DOS runs. Gate the round trip (dossession). Same exposure as slots 1..6: `CLEAR ,&HE600`
can put string space over it (D-COPYSLOW plan step (2)'s note).

## 3. The channel FCB shape, and which helpers fit FCB #0

- Slot n = claim + 62 + 37 (n-1) (dout_row k:1852); slot 0 = `dout_slot0` (f:1367) -- already a callable "HL =
  FCB #0". dout_row cannot reach it (A = 0 loops 256 times, k:1857-1862).
- dout_open (k:2435-2468): +0 drive 0, +1..11 the name (DISK_FCB_NAME), +12..36 zero, +14 RS = 1, then the block
  link and the mount. +25 = root index (dout_dirpos k:2471, dir_index k:8059), +26 first cluster, +28 cluster being
  filled / read, +30..31 its index in the chain (k:2364-2365), +16..19 size, +33..35 random record = byte offset
  (RS 1; set_rr d:731 stores +33..34 only).
- Helpers and their fit for FCB #0 (IX = slot 0):
  - `dop_fill` (to factor out of dout_open, k:2438-2450): yes. The block link (block +1..2) is a channel thing.
  - `dout_dirpos`: yes, after fat_io_create / fat_find leave FWR_DIRSEC / DIROFF.
  - `root_pos` (k:3060) back from +25 at the close: yes (wfs_geom k:3052 does exactly this).
  - `k47b2_at` (k:8261): yes for the reader. In WRBLK_REC = O, it sets BDOS_BYTESLEFT, FAT_CURCLUS / CLUSSEC and
    +28 / +30 (ci_cache, normally 0 FAT reads); then `srd_load` (pe:80) reads the sector with the DBUF_TAG test.
  - `rnd_cmp` (k:8329, CF = A:HL < size) for the per-byte EOF; `set_rr` for the position.
  - `dwr_secidx` (f:1349) / `dwr_keep` (k:2866): need +30 kept per flush. The writer below derives SECIDX from the
    size instead, so +30 is not needed for SAVE ,A (the CF keeps it; value parity is not asked).
  - `dout_write` / `dout_put` (the channel's 256 B record writer): would serve only if SAVE ,A became channel 0
    with block #0 as its record buffer -- Q1 below. It writes each sector in two halves plus a re-read
    (k:2837-2859): ~3 FDC commands per 512 B against fat_io_putbyte's 1, a tier-5 cost; not recommended unmeasured.
  - `wfk_cache`, `wrblk_seek`, `fcb_rec`: not needed.

## 4. Steps

ROM costs are hand estimates, not assembled. Regions (the `ds $xxxx - $` pins, k:1873 / 3221 / 3637 / 4074 /
4194 / 7996 / 8417): hk_fmake / hk_asav / hco_* / hk_chclose_e / dout_open are in **$55FF-$5C11**; hk_aopen /
hk_agetb in **$5E10-$5FE5**; fat-prim / fatio / fatiow / ficr bodies and sdw_end in **$607B-$75A5**; k47b2_at /
spc_div / rnd_cmp in **$75A5-$77B8**; dout_slot0 in fat.asm's **$4C29 fill** (padded flat); srd_load in pageenv.asm;
hdl_direct in runtime.asm. Room in each: **not determined** (needs a build + `tools/check_disk_walls.py`;
S2..S4 freed ~90 B but S4 spent some). Helpers are reached by call / jp and can be sited in any hole.
**Main ROM: 0 B in every step** (no main code or equate touches these cells or FCB #0).

| step | change | disk ROM (est.) | gates |
|---|---|---|---|
| **S6a** measure, no code | bfiles_probe.py@75c35e018 MFKIND-style, address only, both machines: per-byte writes in $DE77-$DF93, in block #0 (VARPTR(#0)..+264) and in $F2B8-$F30C for SAVE"A",A (a 2+ sector listing, sampled mid-listing too), ASCII LOAD, MERGE, BSAVE, BLOAD; plain boot and CTRL held. Answers Q1 / Q2. Plus a time row (MERGE / ASCII LOAD / SAVE ,A of ~10 KB) to score S6c / S6d's speed. | 0 | -- |
| **S6b** | Factor `dop_fill` out of dout_open (IX = FCB). hk_asav: after fat_io_create, IX := slot 0, dop_fill, dout_dirpos. hk_aopen: after fat_io_find, dop_fill, +16..19 := FAT_FILESIZE (copy4), +26 / +28 := FAT_FIRSTCLUS, +30 / +33..35 = 0. No reader yet: output must not change. | +25..35 | diskascii (merge, load_ascii, save_ascii), asavechan, asavedev, diskfull (`astamp`), savedate, diskbasic, programs, dossession (the CALL SYSTEM / A>BASIC round trip over $DE90), bootkeys (CTRL: $E4A6), ram-map-check |
| **S6c** | ASCII LOAD / MERGE from FCB #0. hk_agetb: IX := slot 0; A:HL := +33..35; rnd_cmp -> EOF (status 1); if P & 511 = 0: WRBLK_REC := P, k47b2_at, srd_load (Cy -> EOF, as fig_eof); C := SECTOR_BUF[P & 511]; +33..35 := P + 1. fat_io_getbyte stays for BLOAD / LOAD (one call each). FREAD_* and FAT_CURCLUS / CLUSSEC then survive no call. | hk_agetb ~+40..50 net (today ~10 B, k:3784-3794); hk_aopen part of S6b | diskascii, programs, diskbasic, loaddi, test_input, test_hk_dpbload, test_loadrun (fat_io_getbyte unchanged), seqmix / bdos (DBUF_TAG now also set by ASCII LOAD), S6a's time row |
| **S6d** | SAVE ,A from FCB #0. At hco_asav and hk_chclose_e entry, `asv_load`: IX := slot 0; FWR_FIRST := +26, FWR_CLUS := +28, FWR_BYTES := +16..19; S := size; FWR_BUFLEN := S = 0 ? 0 : ((S - 1) & 511) + 1; k := (S - BUFLEN) >> 9; FWR_SECIDX := k = 0 ? 0 : ((k - 1) & (SPC - 1)) + 1; FWR_DIRSEC / DIROFF := root_pos(+25). At hco_tail's success exit, `asv_keep`: +16..19 := FWR_BYTES, +26 / +28 := FIRST / CLUS. The FWR block then survives no call. | ~+90..110 | diskascii (save_ascii), asavechan, asavedev, diskfull (`astamp`: the 66 path, k:2647-2667), savedate, diskbasic, programs, catcopy + copy (COPY shares ffds), wcache (ffds), test_save_fathold, test_hk_dpbsave (SAVE / BSAVE share fatiow), S6a's time row |
| **S6e** | Homes for the now per-call cells: FAT_CURCLUS / CLUSSEC (3 B), FWR block (11 B, contiguous) + DIRSEC / DIROFF (4 B), FREAD_LEFT / OFF (6 B) = 24 B; free kernel cells $F2E6-$F2EB + $F300-$F303 = 10 B. Needs an overlay sweep (copyslow_overlay_plan.md's method: FREAD_* are LOAD / BLOAD-only and could share with RDBLK_* / WRBLK_*, which no LOAD calls) or another place -- Q4. Equates only. Also rewrite init.asm:236-256's stale "ALIASED ONTO THE RDBLK SCRATCH" block (they are literals since 2.4b-4). | 0 | ram-map-check, ram-width-allow, every subject set above + bdos, bdosf37d, bdos-cfhost, seqwmode, seqbugs, p1dta, p1multi, 13 unit tests of S5 |
| S6f (only if Q2 = yes) | tokenised SAVE / LOAD / BSAVE / BLOAD fill FCB #0 too (dop_fill + size / first), for the CF's measured footprint; no behaviour. | +15..25 | the S6b set + loadtail, savetail, bloadofs, bsavevar |

**Why S6d derives instead of storing SECIDX / BUFLEN (by reading fiow:58-105, ficr:49):** from wr_reset on, only
fat_io_putbyte moves BUFLEN / BYTES during SAVE ,A, and its flush is LAZY (the buffer stays at 512 until byte 513),
so after n bytes BUFLEN = ((n - 1) mod 512) + 1 and n - BUFLEN bytes are on disk. ffds leaves SECIDX = the next
sector's index in FWR_CLUS, SPC meaning "extend" (fpb:1093-1135) -- the formula above. FWR_CLUS = 0 until the first
flush, which ffds tests (fpb:1089-1092). Assumes SPC is a power of two (k47b2_at assumes it too, k:8289).

**Risks:**
- S6c moves where ASCII LOAD trusts SECTOR_BUF from "FREAD_OFF < 512" to "P & 511 <> 0": the same trust, nothing
  writes SECTOR_BUF between hk_agetb calls (by reading). It now sets DBUF_TAG via srd_load; a later SEQREAD hit on
  that tag is the same absolute sector with no DSKIO since (S1's rule) -- fip_store's no-DSKIO write follows
  fat_io_create's DSKIO, which clears it.
- set_rr stores 16 bits: an ASCII file >= 64 KB needs +35 too (`ld (ix+35), a`, +3 B). FREAD_LEFT is 32-bit today.
- Per-byte cost of S6c ~ today's fat_io_getbyte (estimate: dout_slot0 + IX ops vs the 4-byte LEFT decrement); per
  crossing cost of S6d ~ 400-600 T, per listing line. Neither measured -- S6a's time row.
- hk_agetb's contract: the byte in C, status in DISKOP_STATUS, CF = claimed (k:3770-3783); BC must cross intact.
- k47b2_at mounts if FAT_SECPERCLUS = 0 (k:8262-8266): only after a disk change mid-MERGE; today's path would not.
- The A>BASIC / CALL SYSTEM round trip: FCB #0 overwrites BR_CALLF; correctness rests on k:3974 re-laying it.

## 5. Questions for Joost (evidence, not guesses)

- **Q1. SAVE ,A / ASCII LOAD / MERGE on the CF-3300: FCB #0 only, or also block #0 as the record buffer?** Evidence:
  FCB #0 is measured for tokenised SAVE / LOAD only (AE_bfiles_kind.out:8-9, :13); MS-BASIC allocates block #0
  (heap_cells, [main.asm:486-506](../basic/main.asm:486); fcb0-acceptance). If block #0 is used, the faithful
  design is channel 0 through dout_put / din_fetch, at ~3x the FDC commands for SAVE ,A (section 3). S6a measures it.
- **Q2. Footprint parity for the one-call statements?** The CF's tokenised SAVE / LOAD write FCB #0; zerobas's
  keep nothing between calls and need no FCB. Fill it anyway (S6f, ~20 B, no behaviour), or not?
- **Q3. FCB #0's field values:** CF shape (size +16, +25 index, +26 / +28 clusters, RR = position) as recommended,
  or a verbatim copy of FWR_* / FREAD_* into the slot (~25 B instead of ~140 B for S6c + S6d, ~450 T a byte
  more for ASCII LOAD, not CF-shaped)?
- **Q4. Where the 24 B of per-call cells go** (S6e): an overlay over RDBLK_* / WRBLK_* in $F2C4-$F2FC, or a place
  among the CF's other spans -- the kernel cells hold 10 B free.

## 6. Not determined

- Room in each region (no build run); hence whether S6c / S6d fit in place or need helpers sited elsewhere.
- What a Ctrl-STOP during SAVE ,A or MERGE leaves armed (FAT_DEFER bit 2, a held FAT sector).
- How often SAVE ,A crosses with a single byte (A <> 0, k:2622) rather than a window.
- That nothing executes $DE74-$DEB4 under BASIC (by reading only; S6b's dossession / bootkeys runs are the check).
- Whether ram_map.py declares the FCB slots (dynamic addresses); `make ram-map-check` at S6b will say.

## S6a result (2026-11-30, measured -- AE_bfiles_kind2.out / AE_bfiles_kind3.out)
- The CF-3300 writes FCB #0 ($DE90-$DEB4) in SAVE ,A, ASCII LOAD, MERGE, BSAVE and BLOAD, as in tokenised SAVE / LOAD.
- Q1 ANSWERED: SAVE ,A and ASCII LOAD fill block #0's 256 B record buffer ($DB65-$DC64, header $DB5C-$DB63);
  tokenised SAVE writes only the header. The faithful design is channel #0 through the channel engine.

## RULED (Joost 2026-12-01)
- Q1 / Q3: "Channel #0, measure FDC" -- the channel engine on block #0 + FCB #0; count FDC commands on both first.
- Q2: "Yes, match footprint" -- S6f is in.

## S6a FDC count (2026-12-01, AE_fdcchan.out)
CF: SAVE ,A = PRINT# channel (33 R / 28 W), ASCII LOAD = LINE INPUT# (25 R). Ours: channel write 34 R / 64 W, read
54 R (vs CF 25). Channel route => SAVE ,A at about the CF's speed (24 vs 26 s), ASCII LOAD ~1.4x the CF unless
din's read side is fixed first (S6c should take din_fetch's per-record re-read with it, or before it).

## S6b + S6f DONE (2026-12-01)
f0_fill (fat.asm, beside dout_slot0) + dop_fill (kernel.asm, in front of $4E4B), called by every LOAD / SAVE-family
hook; zerobas writes $DE90-$DEB4 in all six (AE_s6b_kind2.out). S6c / S6d now mean: channel #0 through din / dout
(the ruling), not the FWR_* load / store of the table above; S6e (homes) follows them.

## S6c DONE (2026-12-01, a046ebdc4) -- ASCII LOAD / MERGE via din on FCB #0 + block #0 (AE_s6c_*.out)

## S6d DESIGN (2026-12-01, before code) -- SAVE ,A as channel #0's WRITER
- hk_asav: after fat_io_create + f0_fill: IX := FCB #0 (dout_slot0); block #0 +1..2 := the FCB (dout_open's link),
  dout_pos := 0. FAT_DEFER := 4 (D-ASAVEFAT's hold) stays.
- hco_byte: IX := FCB #0; dout_put (raises on a failed record write, never returns); success: scf / ret (claimed).
  The A = 0 window path (hco_blk) is unchanged around it.
- hk_chclose_e (FCH_ACTIVE = 0): IX := FCB #0; a partial record (dout_pos <> 0) -> dout_write(pos); then
  frl_flush (the held FAT out, D-ASAVEEND's order: record, FAT, entry); then the entry from the FCB -- hcc_stamp's
  body (root_pos(+25) -> FWR_DIRSEC / DIROFF, +26 -> FWR_FIRST, close_size_upd) factored out as hcc_entry and
  shared with hk_chclose.
- DISK FULL (diskfull `astamp`: the CF-3300 stamps the entry with what fit): dout_write's failure goes to dwr_fail,
  which raises and leaves the entry. For FCH_ACTIVE = 0 and DISKOP_ERR = 66, dwr_fail first stamps the entry from
  FCB #0 (hcc_entry: the size = the records committed) -- the close-on-error the CF's BASIC does for #0. A failing
  stamp changes the code (not 66) and the second pass raises only: no loop.
- Gone after S6d: fat_io_putbyte's SAVE ,A use, hco_byte's own 66 stamp (FWR_BYTES - FWR_BUFLEN), sdw_end's SAVE ,A
  use (tokenised SAVE keeps sdw_end).
- Cost: SAVE ,A ~5x slower than today (AE_fdcchan.out: channel write 24.3 s vs today's 4.7 s for 10 KB) -- the
  CF's own speed (26.5 s). Gates: diskascii (save_ascii), asavechan, asavedev, diskfull (astamp), savedate,
  diskbasic, programs, catcopy, copy, wcache, test_save_fathold, test_hk_dpbsave, fdcchan (SAVE ,A row).
- Room: hco_byte shrinks (its 66 stamp, ~30 B, leaves the $5FE5 region); hcc_entry + the close / dwr_fail additions
  need ~25-35 B elsewhere -- measure with a build.
