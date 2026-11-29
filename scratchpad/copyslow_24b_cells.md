# D-COPYSLOW step 2.4b -- the disk ROM's cells in $EB95-$EF94, per kind

Read-only analysis of our own source (2026-11-28). Nothing was built or run. The cell list comes from
`build/disk.sym` (87 names in $EB95-$EF94) and the declarations in `disk/equates.inc`, `disk/init.asm`,
`disk/kernel.asm:632` (DK_FCB_DRV) and `disk/basic-resident-abi.inc`. The readers and writers come from
grepping `disk/{init,pageenv,driver,fat,kernel,runtime}.asm` plus the ten shared bodies the disk ROM
includes: `basic/tokpay-body.inc` (driver.asm:482), `sv-bsvdisk.inc` (kernel:786), `fatfits-body.inc`
(kernel:3700), `fat-prim-body.inc`, `fat-delete-body.inc`, `fatio-body.inc`, `fatiocreate-body.inc`,
`fatiow-body.inc`, `sv-diskwr.inc` and `sv-savdisk.inc` (kernel:6111-6149). For the ABI cells, main's
own users were grepped in basic/, sub/ and sub2/.

The search script is in the session scratchpad (xref.py), not in the repo. Its R/W tag is a pattern match
on `ld (X),r` / `ld r,(X)`. Cells written through `ld hl,X` + ldir/`(hl)` were checked by reading the code.

**Lifetime terms:** PER-CALL means set and then used inside one BDOS call, one hook/statement, or one
DSKIO. PERSISTENT means it must survive between two named calls. MOUNT means fat_mount writes it and
later calls read it. **"Not determined"** means I did not prove it.

**The finding that matters most for homes:** the FCB already mirrors most of the iterator state.
- `wrseq_writeback` (kernel.asm:367) writes FAT_CURCLUS to FCB +28, the cluster index to +30, and K to
  +32 CR / +12 EX.
- `wrseq_wr_writeback` (runtime.asm:795) writes BDOS_WRCLUS to +28, BDOS_WRFIRST to +26 and
  BDOS_WRBYTES to +16..19.
- `wrblk_fcb_keep` / `wfk_cache` (kernel.asm:8131) and `k47b2_walked` (kernel.asm:8256) write +28/+30.
- `srd_pos` (kernel.asm:8317) and `rrnd_pos_hl` (kernel.asm:9348) can already rebuild the read iterator
  from the FCB alone.

So the "persistent" iterator cells are **caches of FCB fields**, plus one thing the FCB lacks: *which
sector SECTOR_BUF holds*.

## Table

| cell | addr | width | readers / writers (routine, file:line) | lifetime + evidence | proposed home | hazard |
|---|---|---|---|---|---|---|
| **Mount geometry** | | | | | | |
| FAT_SECPERCLUS | $ECAD | 1 | W fat_mount (fat-prim-body:218). R ~25 sites: clus_sec k:2886, seq_k30 f:1344, dwr_secidx f:1360, getdpb f:1562, spc_div k:8159, wrblk_seek k:8068, k47b2_geom k:8227, frnd_locate k:8373, fat_fits fatfits:35, frs_head fpb:591 ... | MOUNT, and it doubles as the "mounted" sentinel. wrblk_fcbstate k:3009 and k47b2_seek k:8196 skip fat_mount when it is non-zero, so a value from an earlier call's mount is read. | DPB +6 (cluster mask = SPC-1; getdpb f:1580 already stores it that way) | 🔴 The sentinel cannot move as-is: with SPC = 1 the DPB +6 mask is **0**, which reads as "never mounted". It needs another test, e.g. DPB +1 media or +2..3 sector size. |
| FAT_FATSTART | $ECAE | 2 | W fat_mount fpb:222. R fat_locate k:7066, gdpb f:1585, fcf_loop fpb:987 | MOUNT (as above) | DPB +8..9 | -- |
| FAT_FIRSTROOT | $ECB0 | 2 | W fm_fatacc fpb:234. R fat_dir_start f:468, fat_rootsecs f:479, root_pos k:3036, dir_index k:8029, dsm_shr k:8868, fre_shr f:1798, gdpb f:1633 | MOUNT | DPB +17..18 | -- |
| FAT_TOTCLUS | $ECB2 | 2 | W fm_divdone fpb:275. R fat_total_clusters k:1413 | MOUNT | DPB +14..15 (= TOTCLUS-1: getdpb f:1608 `dec de`) | ±1 encoding |
| FAT_FIRSTDATA | $ECB4 | 2 | W fm_fatacc fpb:248. R clus_sec/cs_mul k:2891, fat_rootsecs f:478, gdpb f:1604 | MOUNT | DPB +12..13 | -- |
| FAT_NUMFATS | $ED67 | 1 | W fat_mount fpb:225. R fat_write_buf_allfats f:442, gdpb f:1592 | MOUNT | DPB +10 | -- |
| FAT_SECPERFAT | $ED68 | 2 | W fat_mount fpb:228. R fwba_loop f:454 (word), gdpb f:1627 (low byte) | MOUNT | DPB +16 | ⚠️ The DPB field is **1 byte**; fwba_loop reads a word. |
| **FAT engine / file iterator** | | | | | | |
| FAT_CURCLUS | $ECB6 | 2 | W fat_open_at fpb:450, wroe_step k:3184, wroe_have_new k:4606, ws_walk k:8098, ws_at k:8119, k47b2_walked k:8256. R fat_advance fpb:457, frs_head fpb:595/606, rrnd_sector k:1459, wrseq_writeback k:373, wrblk_read_or_extend k:4579/4587, wfk_cache k:8146 | **Four meanings, one cell.** (a) BDOS SEQREAD: PERSISTENT SEQREAD -> SEQREAD (srd_same pageenv:80 trusts it when SEQREC and FIRSTCLUS match). (b) ASCII LOAD/MERGE: PERSISTENT across FOPEN_SEL_GETB hook calls (fat_io_getbyte fatio:71 -> fat_read_file_sector). (c) RDBLK / RDRND / WRRND / WRBLK / INPUT# din_fill: PER-CALL, positioned from the FCB each call (k47b2_seek k:8196, rrnd_pos_hl). (d) COPY, LOAD: PER-CALL. | (a)(c) user FCB **+28** "last cluster" + **+30** its index. The writebacks already do this, so the cell becomes a register / per-call scratch. (b) FCB #0 +28 / +30. | 🔴 Shared between the BDOS and Disk BASIC paths. Only seq_dirty (k:7322) invalidates (a), and only k47b2_seek calls it; ASCII LOAD's fat_advance does not. |
| FAT_CLUSSEC | $ECB8 | 1 | W fat_open_at fpb:452, wroe_step k:3186, wroe_have_new k:4608, ws_walk/ws_at k:8100/8121, k47b2_geom k:8230; `inc (hl)` frs_to fpb:580. R frs_head fpb:590/607, rrnd_sector k:1457, wrblk_read_or_extend k:4581 | Same as FAT_CURCLUS ((a)/(b) persistent, (c)/(d) per-call) | Derived: (position >> 9) & (SPC-1) from FCB +33..35 / CR·EX (k47b2_geom k:8227 already computes it that way). No field. | Same as FAT_CURCLUS |
| FAT_FIRSTCLUS | $ECB9 | 2 | W ff_found fpb:362, fcb_fatst k:9288, wroe_need_extend k:4604, wshrink_empty k:4988, hkc_differ k:2093 (ldir). R fat_open fpb:448, srd_same pageenv:88, hk_finp f:683, wrblk_set_wrfirst f:327, ffb_rcok f:1723, cr_copy1 k:1690, set_first k:3129, wpe_fresh k:4539, wrblk_shrink k:4961, ws_first k:8079, wrblk_fcb_keep k:8136, fdel_one k:9222, fat_delete fdb:35 | PER-CALL everywhere (find/fcb_fatst then use), **except** as the SEQREAD iterator's identity tag in srd_same: PERSISTENT SEQREAD -> SEQREAD | FCB +26 (fcb_fatst already loads it from there) | The srd_same tag goes away once the iterator lives in the FCB |
| FAT_FILESIZE | $ECBB | 4 | W ff_found fpb:363 (ldir), fcb_fatst k:9291/9294, fat_io_create fiocr:60. R fopen_fill_body f:1680, fsize_body k:4238, hfa_found k:2674, rrnd_pos_hl k:9390, mulacc_cmp k:8338, hkc_differ k:2080 (ldir), fat_io_find fatio:42 (ldir), hfr_copy k:3124, hka_probe k:6748, wrblk_size_max k:4903 | PER-CALL. Each reader follows a find / fcb_fatst / create in the same call; no cross-call reader was found. | User FCB +16..19 (or FCB #0 for LOAD/SAVE); as scratch, $F2DC working entry | -- |
| FAT_PARITY | $ECBF | 1 | W fat_locate k:7051. R fnc_combine fpb:519, fwe_have fpb:805, fwe_b1_store fpb:873 | PER-CALL (inside one FAT-entry access: fat_locate, then the read/write of that entry) | Kernel cell (e.g. $F2C5.. or $F30x) or a register | -- |
| FAT_BYTEIDX | $ECC0 | 2 | W fat_locate k:7058/7061, fat_count_upto fpb:964. R fat_b01 fpb:541/547, fwe_have fpb:800, fwe_byte1 fpb:828, fcf_free fpb:1048 | PER-CALL. **Two meanings:** entry byte index, and fat_count_upto's stop limit | Kernel cell | Meaning differs by caller (count limit) |
| FAT_FATSEC | $ECC2 | 2 | W rd_fatsec k:751, fat_next_cluster fpb:471. R fac_cacheinit f:362, fat_write_fat_entry_hot f:409, fat_write_buf_allfats f:444, fnc_straddle fpb:507, fac_straddle fpb:759, fwe_byte1 fpb:859 | It tags which FAT sector WBUF holds. PER-CALL normally. **PERSISTENT during SAVE ,A**: hk_asav (k:2570) sets the FAT hold (FAT_DEFER=4), and hk_chout_e (k:2578, one H_CHOUT hook call per byte) keeps the held sector until hk_chclose_e (k:2642) -> sdw_end (k:7690). | The CF's dir/FAT-buffer tag. **NO HOME by the four kinds.** It is buffer state, not FCB state; candidates are FCB #0 spare bytes or a kernel cell (not determined) | Buffer tag across hook calls |
| FAT_B0 | $ECC4 | 1 | W fat_b01 fpb:544, fcf_have fpb:1015. R fnc_even fpb:529 (word with B1), fcf_haveb1 fpb:1032 | PER-CALL | Register / kernel cell | Read as a WORD with FAT_B1 (fnc_even): the two must stay adjacent |
| FAT_B1 | $ECC5 | 1 | `ld hl,FAT_B1` fnc_combine fpb:517 (written through (hl)) | PER-CALL | Together with FAT_B0 | Same |
| FAT_NAMEPTR | $ECC6 | 2 | W fat_find fpb:305, fat_dir_create fpb:1148, snext_body k:8846. R nc_ptr fpb:386, fdcr_useslot fpb:1188, dsm_entloop k:8914 | PER-CALL. SNEXT rewrites it every call (k:8846). | Register / kernel cell. The *name* it points at belongs at $F2B8 (working name). | -- |
| FAT_DIRSEC | $ECC8 | 2 | W fat_dir_start f:469, dir_nextsec f:1335, fre_shr f:1805, fren_wild k:4768, dsm_shr k:8870. R ff_secloop fpb:310, slot_rec fpb:377, fdcr_secloop fpb:1153, hkm_sec k:2191, fw_q1 k:4831, df_secloop k:6873, fcb_dirloc k:8016, dsm_secloop k:8882, fdel_relocate k:9246 | PER-CALL (every scan starts with fat_dir_start / dsm_shr / fre_shr) | Kernel cell, working entry $F2DC.. | -- |
| FAT_DIRREM | $ECCA | 2 | W fat_dir_start f:471, dir_nextsec f:1338, dsm_shr k:8878. R dirrem_z k:3144, dir_nextsec f:1336 | PER-CALL | Kernel cell | -- |
| FAT_WRTMP | $ED63 | 2 | W fat_write_fat_entry_hot f:405, fat_alloc_cluster fpb:661, fat_write_fat_entry fpb:795, fat_count_upto fpb:968, fat_have_free_cluster k:5238. R fac_loop fpb:683, fwe_have fpb:804, fwe_b1_store fpb:872, fcf_loop fpb:977, fhfc_loop k:5243 | PER-CALL. Meanings: value to write / total cluster count | Kernel cell | Meaning differs by caller |
| FAT_WRTMP2 | $ED65 | 2 | W fat_alloc_cluster fpb:664, fac_loop fpb:705, fac_straddle fpb:761, fat_count_upto fpb:970, fcf_free fpb:1047, getalloc_body k:8776, fat_have_free_cluster k:5240, fac_cached_entry rt:40. R fac_loop fpb:695, fcf_free/fcf_done fpb:1045/1058, fac_cached_entry rt:34 | PER-CALL. Meanings: scan's cached sector / free count | Kernel cell | Meaning differs by caller |
| FAT_ALLOCHINT | $ED9A | 2 | W fm_divdone fpb:291 (:=2), wfs_geom k:3016 (:=2), fac_found fpb:733. R fat_alloc_cluster fpb:681, wroe_step k:3179 | PER-OPERATION: reset by every mount and by wrblk_fcbstate. Whether *every* allocating path passes one of the two resets is not determined (e.g. a PUT's frnd_locate extension). | Kernel cell **$F302-$F303** (the CF's candidate, drvswap_probe) | Step 3 decides whether a hint stays |
| FAT_DEFER | $EDB9 | 1 | W fm_divdone fpb:277 (:=0), fat_write_buf_allfats f:441, frl_defer/frl_flush k:340/346, fwe_finish fpb:914, fdh_rehold pageenv:149, hk_asav k:2574 (:=4), sav_disk_write svsav:46 (:=4), hk_dpload k:6296 (**word store** with FAT_FCACHE), hdl_answer k:6329. R the same plus fac_cacheinit/fac_flushdirty f:359/365, fat_next_cluster fpb:486 | Bit 0/1 (defer / dirty): PER-CALL (frl_xdone/frl_xfail flush on exit, k:327-334). Bit 2 (FAT hold): PER-CALL for tokenised SAVE (one call), **PERSISTENT for SAVE ,A** (hk_asav -> hk_chout_e* -> hk_chclose_e). Bit 7 (LOAD's FAT cache): PER-CALL (hk_dpload .. hdl_answer, one hook call). | Bits 2/0/1 go with FAT_FATSEC (buffer state, **NO HOME by kind**; FCB #0 at best for SAVE ,A). Bit 7: per-call scratch. | Dual-declared in basic/sysvars.inc:3409. hk_dpload's `ld (FAT_DEFER),hl` writes FAT_DEFER+FAT_FCACHE together, so they **must stay adjacent** (or the store splits). |
| FAT_FCACHE | $EDBA | 1 | W hk_dpload k:6296 (high byte of the word), fat_next_cluster fpb:497. R fat_next_cluster fpb:493 | PER-CALL (one tokenised LOAD hook call; only read while FAT_DEFER bit 7 is set) | Per-call scratch / FCB #0 (LOAD) | Adjacency (above); dual-declared basic/sysvars.inc:3412 |
| RND_HSEC | $EDBB | 2 | W rh_init k:199 (INIT), frp_overlay k:4096, rh_flush k:7182. R rh_check d:562 (first act of every read_sector), rh_flush k:7166 | **PERSISTENT** from a random-file PUT (frp_overlay) until the next read_sector or flush, across BASIC statements. INIT zeroes it. | **NO HOME by kind.** It is the data buffer's "held dirty sector" tag, not a field of any FCB. Step 3 may remove it. | 🔴 rh_check runs on **every** read_sector, BDOS path included, so a BDOS read after a BASIC PUT sees it. It must also stay out of DSK_STAMP's bytes (equates.inc:566 note). |
| DSK_STAMP | $EDBD | 2 | W fdc_pp_nos d:168 (every sector command). R dskchg_body k:59 | **PERSISTENT**: last sector command (any caller) -> the next DSKCHG | **NO HOME** (drvswap_probe: no CF timestamp cell in the per-command spans). It needs a cell outside the buffers; the measured-idle $F31B-$F322 (rest of $F313-$F322) is a candidate, not checked. | Dual-declared basic/sysvars.inc:3413 |
| **BDOS sequential state** | | | | | | |
| BDOS_RECIDX | $ECCC | 1 | W ffb_rcok f:1746, bsr_borrow d:835, bdos_seqread_body k:1628, rrnd_pos_loop k:9418. R bsr_partial d:793, bsr_borrow d:833, bdos_seqread_body k:1622, wrrnd_body k:9462 | PERSISTENT SEQREAD -> SEQREAD (record within SECTOR_BUF; RECPERSEC = refill). PER-CALL in RDRND/WRRND. | Derived: CR & 3 (FCB +32). No field. The "SECTOR_BUF holds that sector" fact it encodes needs a buffer tag (see hazards). | Same buffer-tag hazard |
| BDOS_DTA | $ECCD | 2 | W dta_init d:638, bdos_setdta_body k:213, dta_from_dos rt:877, wrblk_room k:4400. R bsr_partial d:799, dta_chunk k:3061 | PER-CALL: every user path reseeds it from DOS_DTAPTR ($F23D) first (wrseq_body f:80, srd_pos k:8318, wrblk k:4314, k47b2_body k:5036, rrnd_pos_hl k:9356) | **None needed**: read $F23D (DOS_DTAPTR, the CF's own cell) directly. As a running pointer inside WRBLK (wrblk_room) it is per-call scratch. | -- |
| BDOS_BYTESLEFT | $ED4F | 4 | W ffb_rcok f:1748 (ldir), k47b2_geom k:8209-8220, rrnd_pos_hl k:9394-9401; decremented via `ld hl,X` bsr_have d:775, bsr_nopad d:820, rgb_have d:964, k47b2_nextbyte k:5161. R bdos_seqread_body k:1615 | PERSISTENT SEQREAD -> SEQREAD. PER-CALL in RDBLK/RDRND/INPUT# (k47b2_geom recomputes it from FCB +16..19). | Derived: FCB +16..19 minus position. No field. | Shared BDOS / BASIC (din_fill -> k47b2_seek) |
| BDOS_SEQREC | $EDB3 | 2 | W ffb_rcok f:1754, bdos_create_body k:1652, seq_k_adv k:4864, sd_read k:7327 (:=$FFFF), srd_pos k:8328. R srd_same pageenv:80, seq_k_adv k:4862 | PERSISTENT FOPEN/FMAKE -> SEQREAD/SEQWRITE (the single iterator's position tag; $FFFF = invalid) | **None needed** once the cursor is FCB +28/+30. The record is FCB EX·128+CR, which srd_pos already reads. | Shared by read and write (k:1645 comment) |
| BDOS_WRMODE | $ED53 | 1 | W bdos_open d:652 (:=0), bdos_create_err f:153, bdos_create_body k:1654 (:=1), bcw_own k:4031 (:=0). R bdos_close d:994, seq_dirty k:7322, bdos_seqwrite_body k:9087 | PERSISTENT FMAKE -> SEQWRITE ... FCLOSE. One global for one writer. | **Not determined.** It is an open file's state, but I found no CF FCB field for "open for write" in the brief; FCB +24's bit 40h (fcb_mark_written) is a different flag. Candidate: derive from the FCB, or a kernel cell. | Read by k47b2_seek's seq_dirty on BASIC's own reads (k:7316 comment: it can read 1 while a BASIC output file is open) |
| BDOS_WRCLUS = FWR_CLUS | $ED54 | 2 | BDOS: W bsw_first k:9121, wr_reset k:7670; R bdos_seqwrite_body k:9100, wrseq_wr_writeback rt:801. FWR: W dout_write k:2800, hfa_clus k:2719, fat_fits fatfits:31, fat_count_upto fpb:974, fcf_used fpb:1055, ffds_setclus fpb:1122; R dwr_keep k:2834, dout_secread k:2874, fat_wclus_x15 k:5983, fcf_loop/fcf_haveb1/fcf_used fpb:976/1030/1053, ffds_nopad/alloc/haveclus fpb:1089/1107/1128 | **Meaning differs by caller.** BDOS SEQWRITE: PERSISTENT SEQWRITE -> SEQWRITE (seq_load d:913 reloads only WRFIRST/WRBYTES). Channel PRINT#/PUT: PER-CALL (dout_write loads it from the row, dk_clus writes it back). SAVE ,A: PERSISTENT across H_CHOUT calls. Tokenised SAVE / BSAVE / COPY: PER-CALL. fat_count_upto (DSKF, SAVE/BSAVE fits): PER-CALL *cluster counter*. | User FCB +28 (BDOS; wrseq_wr_writeback already mirrors it); the channel row's DOUT_CLUS (already); FCB #0 +28 (SAVE ,A) | 🔴 A per-call user (channel write, DSKF count) can **clobber** a BDOS writer that is still open, and only WRFIRST/WRBYTES are reloaded. Reachable from BASIC + $F37D: not determined. |
| BDOS_WRFIRST = FWR_FIRST | $ED56 | 2 | BDOS: W seq_load d:921, wrblk_set_wrfirst f:328, cr_copy1 k:1691, bsw_first k:9120; R bcw_own k:4026, wrseq_wr_writeback rt:818. FWR: W dout_write k:2803, hcc_stamp k:2987, fat_fits fatfits:32, fat_count_upto fpb:972 (:=$FFFF, the *cached FAT sector*), fcf_loop fpb:995, ffds_first fpb:1120; R dk_clus k:2850, fcf_loop/fcf_have fpb:989/1020, fat_dir_update fpb:1257 | BDOS: PER-CALL since D-SEQMIX2 (seq_load reloads it from FCB +26), but bcw_own (FCLOSE) compares it against the *writer's* value, so it is PERSISTENT FMAKE -> FCLOSE for that test. Channels / SAVE / COPY as for WRCLUS. fat_count_upto: different meaning. | User FCB +26; FCB #0 +26 (SAVE ,A) | bcw_own's "is this the writer's file" depends on the global; meaning differs (count) |
| BDOS_WRSECIDX = FWR_SECIDX | $ED58 | 1 | W dout_write k:2805, hfa_divd k:2704, ffds_setclus fpb:1124; `ld hl,X` bsw_back k:9152, ffds_haveclus fpb:1134. R bdos_seqwrite_body k:9104, dout_secread k:2875, ffds_nopad/haveclus fpb:1093/1129 | As WRCLUS (BDOS persistent; channel per-call; SAVE ,A persistent) | Derived: (size >> 9) & (SPC-1) from +16..19 (dwr_secidx f:1360 already derives it for channels) | Same clobber hazard |
| BDOS_WRBUFLEN = FWR_BUFLEN | $ED59 | 2 | W bsw_m34_buffer k:9141, hkc_n k:2113, dwr_len k:2826, fat_io_putbyte/fip_store fiow:67/85; R bdos_seqwrite_body k:9096, bsw_m34 k:9135/9138, hco_byte k:2619, sdw_end k:7692, fat_flush_data_sector fpb:1071, fat_io_putbyte/close fiow:58/112 | BDOS SEQWRITE: PERSISTENT (the sector is on disk already, D-SEQMIX). SAVE ,A: PERSISTENT across H_CHOUT (the **data bytes themselves** sit in SECTOR_BUF between calls). Others: PER-CALL. | Derived: size mod 512 (+16..19). ⚠️ 0 vs 512 is ambiguous at a sector boundary: not determined which the writer needs. | SAVE ,A keeps SECTOR_BUF *content* across hook calls |
| BDOS_WRBYTES = FWR_BYTES | $ED5B | 4 | W to_wrbytes k:4908 (`ld de,X`), wrbytes_add_recsize k:7708, wr_reset, hkc_nb k:2123, hco_byte k:2622/2626, fip_store fiow:88; R fcb_size_keep rt:741/744, hco_byte k:2618, hkc_nb k:2121, fat_dir_update fpb:1265 | BDOS: PER-CALL (seq_load reloads from +16..19). SAVE ,A: PERSISTENT across H_CHOUT. Others PER-CALL. | User FCB +16..19; FCB #0 +16..19 | -- |
| BDOS_DIRSEC = FWR_DIRSEC | $ED5F | 2 | W wfs_geom k:3020, slot_rec fpb:378, new_taken d:233, hcc_stamp k:2983. R new_taken d:225, hkn_stamp d:700/709, hkc_fin k:2142, dout_dirpos k:2439, fmake_fcb_fill k:7999, fdir_wrback fpb:1204, fat_dir_update fpb:1246, fdl_marked fdb:42 | PER-CALL for BDOS (wfs_geom recomputes it from FCB +25) and for statements. **PERSISTENT for SAVE ,A** (create at hk_asav -> fat_dir_update at the close) | FCB +25 root index via root_pos (k:3029); FCB #0 +25 for SAVE ,A | -- |
| BDOS_DIROFF = FWR_DIROFF | $ED61 | 2 | W wfs_geom k:3021, slot_rec fpb:376, new_taken d:231, hcc_stamp k:2984. R new_taken d:227, hkn_stamp d:704, hkc_fin k:2136, close_read k:2287, dout_dirpos k:2440, fmake_fcb_fill k:8000, fat_dir_update fpb:1250, fdl_marked fdb:47 | As DIRSEC | As DIRSEC | -- |
| BDOS_SRCHIDX | $ED6B | 2 | W sfirst_body k:8839, dsm_bump f:116. R dsm_bump f:114, dirscan_match k:8859, dsm_secloop k:8886 | **PERSISTENT SFIRST -> SNEXT** (snext_body re-mounts and re-scans from it) | Kernel working entry root index **$F2FE** (= $F2DC+34; drvswap_probe) | Inside the $F2DC-$F2FF span proposed for per-call scratch: reserve $F2FE-$F2FF |
| **Boot / DSKIO** | | | | | | |
| BOOT_SV_A8 | $ED6D | 1 | W page0_ram_in i:448. R page0_ram_out i:496 | PER-CALL: bracket pairs i:409/434 (boot bridge) and k:3940/3946 (CALL SYSTEM) | Stack (push across the bracket) or a kernel cell. Whether the bracketed code keeps SP balanced (BOOT_ENTRY / dos_handoff_keep) is not determined, so take a kernel cell if not. | k:3945 dos_handoff_keep "does not come back" on a DOS disk |
| BOOT_SV_SEC | $ED6E | 1 | W page0_ram_in i:459. R page0_ram_out i:494 | PER-CALL (same) | Same | Same |
| P1_DEST | $ED85 | 2 | W dskio_next d:48, blit1 d:845 (1 B, as a *source byte*), dsm_p1_pre k:1151. R dskio_next d:55/59, dsm_p1_post k:1164; `ld hl,P1_DEST` blit1 d:846 | PER-CALL. Three meanings: DSKIO's page-1 bounce target, blit1's 1-byte source buffer, SFIRST's saved real DTA | A page-3 kernel cell. **Not the stack** (P1_BLIT remaps page 1, and a caller's SP may be in page 1). | DSKIO bounce + dsm fill: dsm_p1_pre -> post assumes "no dskio runs during the fill" (k:1145 comment, not verified here) |
| **RDBLK (k_47B2) per call** | | | | | | |
| RDBLK_REQ (lo half of FREAD_LEFT) | $ED79 | 2 | W rdblk_rs d:859. R k47b2_xfer_rec k:5070 | PER-CALL (one RDBLK) | Kernel cell / register | Overlaid by FREAD_LEFT (below) |
| RDBLK_RECSIZE (hi half of FREAD_LEFT) | $ED7B | 2 | W rrs_st d:871, din_fill f:962. R k47b2_geom k:8202, k47b2_xfer_rec/eofcheck k:5073/5091 | PER-CALL (RDBLK, and INPUT#'s din_fill) | Kernel cell | Overlaid by FREAD_LEFT+2 |
| RDBLK_DONE | $ED7D | 2 | W k47b2_body k:5055, recdone k:5112. R k:5069/5110/5132 | PER-CALL | Kernel cell | -- |
| RDBLK_CNT | $ED7F | 2 | W k47b2_geom k:8232 (ci parked), k47b2_xfer_rec k:5074, dta_put_cnt k:5996. R k47b2_from_first/walked k:8237/8257, byteloop k:5076, eofcheck k:5090, padloop k:5096, dta_put_cnt k:5994 | PER-CALL (two meanings: ci, then bytes left in the record) | Kernel cell | Meaning differs |
| RDBLK_BUFPOS = FREAD_OFF | $ED81 | 2 | RDBLK: W k47b2_walked/mid k:8269/8276, rgb_have d:955; R rdblk_getbyte d:946. FREAD: W fat_io_find fatio:49, fat_io_getbyte/fig_have fatio:87/97, hd_end k:7082; R fatio:79/90/95, hdl_walk k:7093, hw_scan k:7141, hw_eof k:7159 | RDBLK/INPUT#: PER-CALL. **ASCII LOAD/MERGE: PERSISTENT across FOPEN_SEL_GETB hook calls.** Tokenised LOAD: PER-CALL. | RDBLK: kernel cell. FREAD_OFF: FCB #0 (position mod 512, derived from +33..35) | 🔴 init.asm:241-256's justification ("only the DOS-boot path calls $27 ... never collides with BASIC") **is now false**: INPUT# (din_fill) and BASIC reads go through k47b2_seek. Time-disjoint per statement in practice, not proven. |
| FREAD_LEFT | $ED79 | 4 | W hd_rest rt:644, hd_full rt:665, fat_io_find fatio:43 (ldir), fig_have fatio:99 (dec). R fat_io_getbyte fatio:71/72, hdl_direct rt:623-635, hd_full rt:659, hd_last k:7071/7080 | ASCII LOAD/MERGE: PERSISTENT across GETB calls. Tokenised LOAD: PER-CALL. | FCB #0: size (+16..19) minus position; no field of its own | Overlays RDBLK_REQ **and** RDBLK_RECSIZE |
| RDBLK_DST | $ED83 | 2 | W k47b2_body k:5037, dp_done d:469. R dta_put d:453 | PER-CALL | Kernel cell | -- |
| RDBLK_RRSTART | $ED9C | 3 | W k47b2_body k:5029 (ldir). R k47b2_return k:5133-5139 | PER-CALL | Kernel cell, or re-read from FCB +33..35 at return (the FCB is not written until the return) | -- |
| **WRBLK per call** | | | | | | |
| WRBLK_REC (+RECSEC = COPY_STAMP) | $ED87 | 3 | W wrblk_off24 pageenv:155/157, wrblk_rs_ok k:4327/4329, wrblk_room k:4407. R wrblk_loop k:4374/4381, wrblk_room k:4405, k47b2_geom k:8207/8223, k47b2_walked k:8262. COPY_STAMP: W hkc_differ k:2078 (copy4), R hkc_fin k:2140 | PER-CALL (WRBLK; RDBLK/INPUT#'s k47b2_seek). COPY_STAMP: PER-CALL (one COPY statement, hkc_differ -> hkc_fin) | Kernel cell (overlay kept) | COPY_STAMP spans $ED87-$ED8A = WRBLK_REC + WRBLK_RECSEC. The overlay is safe only while COPY reaches no wrblk_off24 / k47b2 / wrblk_seek (I saw none; not proven). |
| WRBLK_RECSEC | $ED8A | 1 | W wrblk_seek k:8071. R ws_mul k:8107, ws_at k:8120 | PER-CALL | Kernel cell | COPY_STAMP's 4th byte |
| WRBLK_RS = DPSAVE_SP | $ED8B | 2 | W wrblk_huge k:3536, k47b2_geom k:8203. R wrblk_rs_ok k:4347, wmr_core k:4640. DPSAVE_SP: W hkds_run k:484 (`ld (X),sp`), R sv_load_error k:6194 (`ld sp,(X)`) | PER-CALL (WRBLK, RDBLK, INPUT#). DPSAVE_SP: PER-CALL (one tokenised SAVE) | Kernel cell. DPSAVE_SP must stay RAM (an SP save). | Meaning differs (SP vs record size) |
| WRBLK_CNT | $ED8D | 2 | W wm16_no k:4365, wrblk_off_nc k:4415. R wrblk_loop k:4370/4388, wrblk_off_nc k:4412 | PER-CALL | Kernel cell | -- |
| WRBLK_REQ | $ED8F | 2 | W wrblk_body k:4299. R wrblk_rs_ok k:4331, wrblk_loop_done k:4421, wrblk_fin_req k:4469, wrblk_full f:146 | PER-CALL | Kernel cell / stack | -- |
| WRBLK_PREVCLUS | $ED91 | 2 | W wrblk_read_or_extend k:4580. R wroe_need_extend k:4600, wroe_ext d:416 | PER-CALL | Kernel cell | -- |
| WRBLK_KEEPCNT | $ED93 | 2 | W/R wrblk_shrink/wshrink_walk k:4960-4968 | PER-CALL | Kernel cell / register | -- |
| WRBLK_NEXTCLUS | $ED95 | 2 | W/R wshrink_atlast/freeloop k:4978-5004 | PER-CALL | Kernel cell | -- |
| WRBLK_CURVALID | $ED97 | 1 | W wm16_no k:4368 (:=0), wpe_fresh k:4532 (:=1). R wrblk_position_sec k:4497, wrblk_fcb_keep k:8142 | PER-CALL, **except** the zero-count path, which reaches wrblk_fcb_keep before the clear (already filed: [D-WRBLK0STALE](../todo/open/D-WRBLK0STALE.md)) | Kernel cell | That stale read |
| WRBLK_CURSEC | $ED98 | 2 | W rdrnd_ex k:3568, wrblk_position_sec k:4513, wpe_fresh k:4530. R wrblk_position_sec k:4503, wfk_cache k:8149 | PER-CALL (WRBLK; RDRND sets it and immediately jumps to wfk_cache) | Kernel cell | Same stale path |
| WRBLK_MULACC | $ECA1 (= WBUF+500) | 4 | W wrblk_mul_rr_rs k:450/451. R wrblk_shrink k:4940/4943, mulacc_cmp k:8337; `ld hl,X` wrblk_size_max k:4901, wrblk_shrink k:4928 | PER-CALL | It is WBUF-relative, so it moves with WBUF to $EB95+500 automatically | 🔴 It lives **inside the FAT/dir buffer**: any FAT/dir read into WBUF between the multiply and its readers overwrites it. Whether wrblk_shrink reads the FAT first is not determined. |
| **Disk BASIC statement cells (declared in basic/sysvars.inc; disk reaches them through basic-resident-abi.inc)** | | | | | | |
| FCH_RECLENS | $EE4D | 32 (16×2) | W **main** sub2/filestmt.asm:206 (OPEN). R hkf_ch k:1074 (FIELD), frnd_calc k:3290 (GET/PUT) | **PERSISTENT OPEN -> CLOSE** per channel | Each channel row's FCB **+14** record size. Not determined whether hk_frnd already writes the row's +14. | 🔴 ABI: main writes it, so moving it changes main |
| GP_SRC | $EE77 | 2 | W frnd_calc k:3298, frg_pass f:645, frp_overlay k:4089. R frg_pass f:643, frp_overlay k:4087 | PER-CALL (one GET/PUT) | Kernel cell | ABI-declared (main does not use it) |
| GP_LEFT | $EE79 | 2 | W frnd_calc k:3296, fpl_split rt:768. R rnd_step k:4129, frnd_pass_len rt:761 | PER-CALL | Kernel cell | Same |
| GP_RECNO | $EE7D | 4 | W rnp_store f:200/201. Address uses rnd_loc d:902 (ldir -> row +33), hdg_next/hdg_have k:3215-3225 | PER-CALL (GET/PUT statement; rnd_loc copies it into the row's +33) | Kernel cell, or directly the row's FCB +33..36 (where it ends up) | Same |
| FLD_CUROFF | $EEC3 | 2 | W hkf_ch k:1085, hkf_item k:1110. R hkf_item k:1105 | PER-CALL (one FIELD statement). It survives a `calbak` into main's field_item between write and read (k:1103). | Kernel cell (main's field_item must not touch it) | ABI; crosses a call-back into main |
| LRSET_JUST | $EEC6 | 1 | W hk_lrset k:940. R **sub/lrsetst.asm:107** | PER-CALL (one LSET/RSET); read by the sub ROM | Register is impossible (it crosses ROMs); kernel cell if sub's copy follows | 🔴 Shared with the sub ROM. Whether both run in one build is not determined. |
| COPY_SRC | $EEEE | 11 | W hk_copy k:6641 (ldir_11), hkc_swap k:6691. R hkc_body/hkc_fill/hkc_differ/hkc_resolve/hkm_hit k:2040-2238, hkc_noto k:6673 | PER-CALL (one COPY statement; D-COPYLOCAL made it local) | Kernel cell. ⚠️ $F2B8 (working name) is proposed for DISK_FCB_NAME, and COPY needs **both names at once**, so COPY_SRC needs $F2DC (working entry) or elsewhere. | ABI-declared only |
| COPY_CLUS | $EEF9 | 2 | W hkc_differ k:2081 (ldir 6 with LEFT). R hkc_differ k:2092 | PER-CALL | Kernel cell; must stay **adjacent to COPY_LEFT** (assert k:2084) | Adjacency assert |
| COPY_LEFT | $EEFB | 4 | W hkc_differ (ldir), hkc_n k:2117/2119. R hkc_loop k:2096-2114 | PER-CALL | Same | Same |
| DK_FCB_DRV (= DISK_FCB+0 = DISK_FCB_DRV) | $EF48 | 1 | W set_ramad i:610 (INIT :=0), hkd_drv k:1012, hkp_drv k:2524, hk_dskf k:5508, hkf_sel k:6811; **main** parse_disk_fcb. R fat_geom_read k:226 (**every mount**), **main** sub/fatprim.asm:103 | **PERSISTENT**: INIT / the last BASIC statement that named a drive -> **every later mount, BDOS ones included** | $F2B8 (the CF working name's lead byte), with DISK_FCB_NAME | 🔴 A BDOS mount ($F37D, or MSX-DOS after CALL SYSTEM) uses **BASIC's last-named drive**, not the FCB's drive byte. Meaning differs between paths (not measured). |
| DISK_FCB_NAME | $EF49 | 11 | W **main** parse_disk_fcb; hkc_swap k:6690, hkc_fill k:2053. R ff_name fpb:303, fat_io_create fiocr:64, hoc_dout d:392, hkn_stamp d:707, dout_open k:2409, auto_find k:6765, df_entloop k:6896, hkc_* | PER-CALL (parsed each statement) | **$F2B8-$F2C3** (working name) | 🔴 ABI: main writes it (basic/files.asm, save.asm, cload.asm, bload.asm, sub/fcbname.asm, sub/bload.asm, sub2/loadsave.asm, sub2/filestmt.asm) |
| DSV_PTR | $EF59 | 2 | W disk_putword svbsv:45, sav_disk_write svsav:53, sav_data svsav:68. R disk_putword svbsv:48, sav_data svsav:58/61 | PER-CALL (one SAVE / BSAVE) | FCB #0 (LOAD/SAVE kind), or a kernel cell | ABI-declared |
| DSV_END | $EF5B | 2 | W **main** sub2/loadsave.asm:424 (BSAVE), sav_disk_write svsav:56. R bsv_open svbsv:65/82, bsv_data_put svbsv:105, sav_data svsav:62 | PER-CALL, but a **main -> disk parameter** for BSAVE | FCB #0, at an ABI-published address | 🔴 ABI parameter written by main |
| FMT_RESULT | $EF62 | 1 | W hk_format k:3792. R **main** basic/format.asm:150 | PER-CALL: a **disk -> main return value** | A register (A) or DISKOP_STATUS ($FCAE, the existing tenant -> main channel). Not one of the four kinds. | 🔴 ABI; main reads it after the hook returns |
| FILES_ENTIDX | $EF63 | 1 | W df_secloop k:6877, df_nextent k:6906. R df_nextent k:6904, df_entptr pageenv:249 | PER-CALL (one FILES / LFILES) | Kernel cell / register | ABI-declared |
| DRV_TRAMP | $ED9F | 20 | (skipped: step 2.5 removes it) | -- | -- | -- |

(f = disk/fat.asm, k = disk/kernel.asm, d = disk/driver.asm, i = disk/init.asm, rt = disk/runtime.asm,
fpb = basic/fat-prim-body.inc, fdb = fat-delete-body, fatio = fatio-body, fiocr = fatiocreate-body,
fiow = fatiow-body, svsav = sv-savdisk, svbsv = sv-bsvdisk.)

## Per-kind summary (76 rows / 87 names; DRV_TRAMP skipped)

- **Mount geometry -> DPB at $F195: 7 cells** (SECPERCLUS, FATSTART, FIRSTROOT, TOTCLUS, FIRSTDATA,
  NUMFATS, SECPERFAT). getdpb (f:1520-1640) is already the exact mapping. Two catches: the
  "mounted" sentinel, and SECPERFAT is a word in our cells but a byte in the DPB.
- **An open file's state -> the user's FCB: 12 cells.** All of them are caches of fields the writebacks
  already mirror, so they become derived or per-call:
  - +26: FAT_FIRSTCLUS's tag use, BDOS_WRFIRST.
  - +28/+30: FAT_CURCLUS, BDOS_WRCLUS.
  - +16..19: BDOS_WRBYTES.
  - Derived from CR/EX or the size: FAT_CLUSSEC, BDOS_RECIDX, BDOS_BYTESLEFT, BDOS_SEQREC,
    BDOS_WRSECIDX, BDOS_WRBUFLEN.
  - +14: FCH_RECLENS.
  - BDOS_WRMODE: no FCB field identified (not determined).
- **LOAD / SAVE -> FCB #0 at $DE90: the persistent part is SAVE ,A and ASCII LOAD/MERGE only.**
  - SAVE ,A: FWR_CLUS/FIRST/SECIDX/BUFLEN/BYTES/DIRSEC/DIROFF (the BDOS_WR* aliases).
  - ASCII LOAD/MERGE: FREAD_OFF, FREAD_LEFT, plus FAT_CURCLUS/CLUSSEC in their (b) role.
  - DSV_PTR/END and DPSAVE_SP are per-call. DSV_END is a main -> disk parameter.
  - **Not determined:** what zerobas keeps at $DE90-$DEB4 under BASIC today. The DOS-host bridges
    start at INT_H_HIRAM $DDAE and WA_SEG sits near $DEB2 at A>. docs/ram-atlas.md has to be checked
    before claiming the slot.
- **Per-call scratch -> registers / stack / kernel cells: about 45 cells.**
  - FAT engine (PARITY, BYTEIDX, B0/B1, NAMEPTR, DIRSEC, DIRREM, WRTMP, WRTMP2, FILESIZE): 9 rows.
  - RDBLK_*: 7 rows.
  - WRBLK_*: 10 rows, plus MULACC, which rides in WBUF.
  - BOOT_SV_* (2), P1_DEST (1), BDOS_DTA (drop: read $F23D), FAT_ALLOCHINT (-> $F302-$F303).
  - Disk BASIC: GP_SRC/LEFT/RECNO, FLD_CUROFF, LRSET_JUST, COPY_SRC/CLUS/LEFT, FILES_ENTIDX,
    DISK_FCB(+DRV).
  - FAT_FCACHE and FAT_DEFER's bit 7.
- **Byte budget, estimated (not proven).** The per-call cells add up to roughly 100 B: about 60 disk-side
  and about 42 statement-side. The kernel spans hold 58 B: $F2B8-$F2C4 = 13, $F2DC-$F2FF = 36,
  $F302-$F30C minus $F306/$F308 = 9. Of those, $F2FE-$F2FF (SRCHIDX) and $F302-$F303 (ALLOCHINT) are
  spoken for. This fits only with the existing time-division overlays (RDBLK vs WRBLK vs COPY vs GET/PUT,
  as FREAD/RDBLK, COPY_STAMP/WRBLK_REC and DPSAVE_SP/WRBLK_RS already are), plus registers or the stack
  for the cells that cannot meet.
  - Peak co-live set: FAT engine (~19 B) + WRBLK (~19 B) + P1_DEST (2) + DISK_FCB (12).
  - COPY: FAT engine + DISK_FCB + COPY_SRC (11) + COPY_CLUS/LEFT/STAMP (10).
- **NO HOME by the four kinds: 5.**
  - FAT_FATSEC and FAT_DEFER bits 0-2: the dir/FAT buffer's sector tag and dirty/hold state, persistent
    across SAVE ,A hook calls.
  - RND_HSEC: the data buffer's held-PUT-sector tag, persistent across statements.
  - DSK_STAMP: no CF cell (measured). Candidate: the idle tail of $F313-$F322, not checked.
  - FMT_RESULT: a return value; use A / DISKOP_STATUS.
  - BDOS_WRMODE: not determined (see above).

## Hazards

1. **The ABI cells (main reads or writes them).**
   - FCH_RECLENS (written by main at OPEN).
   - DISK_FCB / DISK_FCB_NAME / DISK_FCB_DRV (main's parse_disk_fcb writes them; main and sub read them).
   - DSV_END (main writes it, BSAVE).
   - FMT_RESULT (main reads it).
   - LRSET_JUST (sub/lrsetst.asm reads it).
   - FAT_DEFER / FAT_FCACHE / DSK_STAMP are **declared twice**: in disk/equates.inc and in
     basic/sysvars.inc:3409-3413.

   Moving any of them changes basic/sysvars.inc, so all three ROMs are affected and the generated ABI
   changes with them.
2. **Cells used by both the BDOS and Disk BASIC paths, with different meanings.**
   - FAT_CURCLUS/CLUSSEC: four roles.
   - BDOS_WR* = FWR_*: a BDOS writer is persistent while the channel / SAVE / COPY users are per-call,
     and fat_count_upto re-uses FWR_CLUS/FIRST as a counter and a cached-sector tag.
   - BDOS_BYTESLEFT and RDBLK_*: BASIC's INPUT# goes through k47b2_seek.
   - DK_FCB_DRV: every mount reads BASIC's last-named drive.
   - RND_HSEC: rh_check runs on every read_sector.

   A per-call user can clobber a still-open BDOS writer's WRCLUS/SECIDX/BUFLEN; only WRFIRST/WRBYTES
   are reloaded (seq_load d:913). Moving that state into the FCB removes this rather than relocating it.
3. **Buffer content and tags survive between calls, and the FCB does not hold them.**
   - SEQREAD's RECIDX < 4 path delivers from SECTOR_BUF without a read.
   - SAVE ,A keeps a partial sector in SECTOR_BUF and a held FAT sector in WBUF across H_CHOUT calls.
   - A PUT leaves an unwritten sector (RND_HSEC).

   Each needs a "which sector of which drive is in buffer X" tag that survives the call. Where the
   CF-3300 keeps its buffer tags has not been measured; it is likely among $F2B8-$F30C or the DPB area.
   This is the one structural gap.
4. **Kernel cells versus MSX-DOS.** zerobas's ROM writes only $F306 (fat.asm:1881/1892, kernel.asm:1497)
   and $F30D-$F30E in $F2B8-$F30E. The D-COPYSLOW MSX-DOS sweep saw $F304-$F308 written in a zerobas
   DOS session, so something outside our ROM writes them (MSXDOS.SYS / COMMAND.COM). Put only per-call
   cells there, never cells that must survive between BDOS calls, and treat $F304, $F305 and $F307 like
   $F306 / $F308 until measured.
5. **Across a DSKIO.** Our own DSKIO uses none of $F2B8-$F30C (no references in disk/), so per-call cells
   that span read_sector / write_sector are safe there.
   - Exceptions: P1_DEST *is* DSKIO's own cell, and DSK_STAMP is written by every sector command.
   - FDC_* moved to $F313-$F31A in step 2.3. Any DSK_STAMP home in $F31B-$F322 must not reach into
     them.
6. **Overlays that rest on time-division, with one justification now stale.**
   - FREAD_LEFT/OFF on RDBLK_REQ/RECSIZE/BUFPOS: init.asm:241's "never collides with BASIC" is false
     since INPUT# uses k47b2_seek.
   - COPY_STAMP on WRBLK_REC+RECSEC.
   - DPSAVE_SP on WRBLK_RS.
   - WRBLK_MULACC inside WBUF.

   Keep them disjoint by statement, or split them when they move. Also keep the adjacency asserts:
   FAT_B0/B1 (word read), FAT_DEFER/FCACHE (word store), FAT_FIRSTCLUS->FILESIZE and COPY_CLUS->LEFT
   (ldir 6, k:2084), BDOS_WRCLUS..WRBYTES (11-byte fill, k:7679).
7. **The SPC = 1 sentinel.** If FAT_SECPERCLUS becomes DPB +6 (mask = SPC-1), the "mounted" test in
   wrblk_fcbstate / k47b2_seek reads 0 on a 1-sector-per-cluster disk and re-mounts on every call. That
   is slow but correct, unless the test is changed.
8. **Main-only cells in the same span, which also block the buffers** (not the disk ROM's, listed for
   completeness from build/basic-reloc.sym): LRSET_W $EEC7, LRSET_DEST $EEC8 (basic/field.asm, sub/lrsetst.asm),
   SCAN_PRIM/SLOT/INIT/IY $EF42-$EF47 (basic/islands.asm, subrom-boot.asm). STRENG_SPARE $ECFC and
   BASIC_WS_CEIL $EDFD are NOT-A-CELL markers.
