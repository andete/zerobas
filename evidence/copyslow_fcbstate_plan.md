# D-COPYSLOW 2.4b-2 -- an open file's BDOS state from its FCB, per call (DESIGN, no code)

Read-only sweep of our own source (2026-11-29, HEAD 2c3e6aeb8). Nothing was built or run, and no emulator was used.
Line numbers are from the tree at that commit. "Predicted" means I got it by reading and have not run it.
"Not determined" means I did not prove it. Inputs: [D-COPYSLOW.md](../todo/done/D-COPYSLOW.md) (the last ~150 lines),
[copyslow_24b_cells.md](copyslow_24b_cells.md) (its line numbers are stale; the ones below are current), and
[copyslow_overlay_plan.md](copyslow_overlay_plan.md).

## 0. Two corrections to the brief, and four bugs predicted from reading

- **No BDOS writer keeps a partial sector buffered across calls today.** D-SEQMIX (2026-11-14) made SEQWRITE write
  through: every record goes to disk. A mid-sector record first re-reads the sector as written so far, through
  `bsw_mid -> dout_secread` ([kernel.asm:9171](../disk/kernel.asm:9171), comment at :9164-9170). BDOS_WRBUFLEN now
  means "bytes of this sector already on disk".
  - Dirty data does survive between calls in two places only:
    - SAVE ,A's bytes in SECTOR_BUF, across H_CHOUT hook calls (`fip_store`,
      [fatiow-body.inc:68](../basic/fatiow-body.inc:68)). This lives within ONE statement.
    - A PUT's sector held in **WBUF** (RND_HSEC, `frp_overlay` [kernel.asm:4128](../disk/kernel.asm:4128)). This
      lives across statements.
  - Clean data that survives between calls is only SEQREAD's buffered records (BDOS_RECIDX < 4) and ASCII
    LOAD/MERGE's current sector (within one statement).
- **The CLOSE path already works from the FCB alone.** `bdos_close` ([driver.asm:993](../disk/driver.asm:993)),
  then `bcw_own` (it only clears WRMODE), then `close_read` ([kernel.asm:2308](../disk/kernel.asm:2308)), then
  `cr_dir` (:8477), then `wrblk_fcbstate` (+26, +16..19, +25), then `cr_copy1` / `cr_copy2`, then `fat_dir_update`.
  BDOS_WRMODE is the only global it touches.

Four bugs follow from today's globals, predicted from reading and **not run**. Each is a probe row for the steps
in section 5, in the `$F37D` USR-stub shape of [disk_probe_seqmix.py](../probes/disk/disk_probe_seqmix.py).

1. **SEQREAD delivers a buffer some other call has overwritten.** The fast path `srd_same`
   ([pageenv.asm:79](../disk/pageenv.asm:79)) checks only two things: BDOS_SEQREC = this record, and
   FAT_FIRSTCLUS = this FCB's +26. Only `seq_dirty` invalidates it ([kernel.asm:7353](../disk/kernel.asm:7353)),
   called from k47b2_seek and rrnd_position.
   - FSIZE on the same open FCB: `fsize_body` (:4255) runs fat_mount (the boot sector goes into SECTOR_BUF) and
     fat_find (the directory sector goes in; FIRSTCLUS is set to the same file).
   - SFIRST (`sfirst_body` :8878, mount + directory reads into SECTOR_BUF).
   - In both cases the following SEQREAD, at records 1..3 of a sector, takes the fast path and copies directory
     bytes from SECTOR_BUF + RECIDX x 128 (`bsr_partial`, [driver.asm:788](../disk/driver.asm:788)).
2. **In a copy loop (SEQREAD A / SEQWRITE B), the writer's CR is one too high, and every read re-positions.**
   - BDOS_SEQREC is ONE counter for reads and writes. `seq_k_adv` ([kernel.asm:4893](../disk/kernel.asm:4893))
     increments it in both write-backs. After read A (SEQREC 1), write B gives K = 2: B.CR = 2 after one record.
   - The next read A at CR 1 no longer matches, so `rrnd_pos_hl` runs: mount, find, and then a walk that reads
     EVERY data sector from the file's start ([kernel.asm:9449](../disk/kernel.asm:9449) loop).
   - The cost grows with the square of the file length. The data itself stays right (the writer appends at its size).
3. **Two writers created with FMAKE and written alternately corrupt each other.** `seq_load`
   ([driver.asm:913](../disk/driver.asm:913)) reloads only WRFIRST and WRBYTES from the FCB. WRCLUS, WRSECIDX and
   WRBUFLEN are the other writer's.
4. **A BASIC disk operation between two `$F37D` SEQWRITEs clobbers the writer.** DSKF (`fat_count_upto`,
   [fat-prim-body.inc:963](../basic/fat-prim-body.inc:963): FWR_CLUS = a counter, FWR_FIRST = $FFFF), a PRINT# on a
   channel (`dout_write` :2828), and SAVE or COPY all do it. The next mid-sector SEQWRITE then reads and writes at
   (garbage cluster, sector). This is the inventory's hazard 2.

Deriving the state per call (section 2) removes all four by construction.

## 1. Each cell: who writes it, who reads it, and whether the FCB already holds it

k = [disk/kernel.asm](../disk/kernel.asm), d = [driver.asm](../disk/driver.asm), f = [fat.asm](../disk/fat.asm),
pe = [pageenv.asm](../disk/pageenv.asm), rt = [runtime.asm](../disk/runtime.asm),
fpb = [basic/fat-prim-body.inc](../basic/fat-prim-body.inc), fatio / fiow / fiocr / fatfits / fdb = the other
shared bodies. Addresses are from build/disk.sym.

| cell (addr) | writers | readers | recoverable from the FCB at entry? |
|---|---|---|---|
| FAT_CURCLUS $ECB6 (2) | fat_open_at fpb:450, wroe_step k:3216, wroe_have_new k:4638, ws_walk k:8139, ws_at k:8160, k47b2_walked k:8297 | fat_advance fpb:457, frs_head fpb:595/606, rrnd_sector k:1468, **wrseq_writeback k:382**, wroe k:4611/4619, wfk_cache k:8187 | **Yes**, for every BDOS path: it is +28 when +30 = the target's cluster index, otherwise a walk from (+28,+30) or from +26 (`ci_cache` k:8213, the walks in k47b2_seek k:8235 / wrblk_seek k:8106). The read write-back mirrors it to +28 (k:382). Its **persistent** role remains in ASCII LOAD / MERGE (fat_io_getbyte, [fatio-body.inc:69](../basic/fatio-body.inc:69), across FOPEN_SEL_GETB hook calls) until 2.4b-5. |
| FAT_CLUSSEC $ECB8 (1) | fat_open_at fpb:452, wroe k:3218/4640, ws_walk/ws_at k:8141/8162, k47b2_geom k:8271, `inc (hl)` frs_to fpb:580 | frs_head fpb:590/607, rrnd_sector k:1466, wroe k:4613 | **Yes, derived**: (offset >> 9) & (SPC-1), as k47b2_geom computes it (k:8266-8271). No FCB field needed. Same LOAD role as FAT_CURCLUS. |
| FAT_FIRSTCLUS $ECB9 (2) | ff_found fpb:362, fcb_fatst k:9329, wroe_need_extend k:4636, wshrink_empty k:5020, hkc_differ k:2125 | srd_same pe:88 (**the one persistent use**), fat_open fpb:448, wrblk_set_wrfirst f:327, hk_finp f:683, ffb_rcok f:1728, cr_copy1 k:1699, set_first k:3161, wpe_fresh k:4571, wrblk_shrink k:4993, ws_first k:8120, wrblk_fcb_keep k:8177, fdel_one k:9263, fat_delete fdb:35, hkc_differ ldir k:2112 | **Yes**: FCB +26 (fcb_fatst k:9326 loads it). Every other use is per call. |
| FAT_FILESIZE $ECBB (4) | ff_found fpb:363 (ldir), fcb_fatst k:9332/9335, fat_io_create fiocr:60 | ffb k:f1685..1752, cr_copy2 k:1869, hfa_found k:2706, hfr_copy k:3156, fsize_body k:4270, wrblk_size_max k:4935, hka_probe k:6780, mulacc_cmp k:8379, rrnd_pos_hl k:9431, fat_io_find fatio:42; **assert k:2116** (FIRSTCLUS + 2 = FILESIZE, COPY's 6-byte ldir) | **Yes**: +16..19. Already per call everywhere. |
| BDOS_RECIDX $ECCC (1) | ffb_rcok f:1751 (:= 4), bsr_borrow d:835 (++), bdos_seqread_body k:1637 (:= 0 at refill), rrnd_pos_loop k:9459 | bsr_partial d:793, bdos_seqread_body k:1631, wrrnd_body k:9503 | **Yes, derived**: R & 3, where R = EX x 128 + CR. It is persistent today only because of SEQREAD's fast path. What R & 3 cannot tell you is **whether SECTOR_BUF still holds that sector** (section 3). |
| BDOS_BYTESLEFT $ED4F (4) | ffb_rcok f:1753 (copy4), k47b2_geom k:8250-8261, rrnd_pos_hl k:9435-9442; decremented by bsr_nopad d:820, rgb_have d:964, k47b2_nextbyte k:5193 | bdos_seqread_body k:1624/1625, bsr_have d:775 | **Yes, derived**: size (+16..19) - R x 128 (k47b2_geom already computes it per call for RDBLK / INPUT#). |
| BDOS_SEQREC $EDB3 (2) | ffb_rcok f:1759, bdos_create_body k:1661, seq_k_adv k:4896, sd_read k:7359 ($FFFF), srd_pos k:8369 | srd_same pe:80, seq_k_adv k:4894 | **Yes**: it is the FCB's own EX x 128 + CR, which srd_pos already computes (k:8358-8365). It is a cache tag and nothing more, and it is the cause of predicted bug 2. |
| BDOS_WRMODE $ED53 (1) | bdos_open d:652 (:= 0), bdos_create_err f:153 (0), bdos_create_body k:1663 (1), bcw_own k:4063 (0) | bdos_close d:994, seq_dirty k:7354, bdos_seqwrite_body k:9128 | **No FCB field.** The CF-3300's FCB, as the ruling lists it, has no write-open flag. Whether the CF accepts SEQWRITE on an FCB opened with FOPEN: **not determined** (measure, step S4). |
| BDOS_WRCLUS = FWR_CLUS $ED54 (2) | BDOS: bsw_first k:9162, wr_reset k:7702. Shared users: hfa_clus k:2751, dout_write k:2832, fat_fits fatfits:31, fat_count_upto fpb:974 / fcf_used fpb:1055, ffds_setclus fpb:1122 | BDOS: bdos_seqwrite_body k:9141, wrseq_wr_writeback rt:801. Shared users: dwr_keep k:2866, dout_secread k:2906, fat_wclus_x15 k:6015, fcf_* fpb:976/1030/1053, ffds_* fpb:1089/1107/1128 | **Yes**: the cluster that holds sector n = size >> 9, or, if that cluster does not exist yet, the chain's last cluster marked "exhausted". `wrblk_seek` (k:8106) returns exactly that pair (FAT_CURCLUS / FAT_CLUSSEC, the `ws_ok`/`ws_at` exits, k:8125-8164). The write-back mirrors it to +28 (rt:801). |
| BDOS_WRFIRST = FWR_FIRST $ED56 (2) | seq_load d:921 (**already from +26**), wrblk_set_wrfirst f:328, cr_copy1 k:1700, bsw_first k:9161; shared users as above (fat_count_upto writes $FFFF, fpb:972) | bcw_own k:4058, wrseq_wr_writeback rt:818, fat_dir_update fpb:1257, dk_clus k:2882 | **Yes**: +26. Since D-SEQMIX2 it is already per call for the writer. bcw_own's "is this the writer's file?" test is the only persistent read left. |
| BDOS_WRSECIDX = FWR_SECIDX $ED58 (1) | bsw_back k:9193 (`dec`), ffds_setclus fpb:1124, `inc` fpb:1134; shared: dout_write k:2837, hfa_divd k:2736 | bdos_seqwrite_body k:9145, dout_secread k:2907, ffds_* fpb:1093/1129 | **Yes, derived**: = the FAT_CLUSSEC that wrblk_seek returns for n = size >> 9. When size & 511 = 0 at a cluster end, that is SPC, which makes ffds allocate. The channel writer already derives it this way (`dwr_secidx`, [fat.asm:1353](../disk/fat.asm:1353)). |
| BDOS_WRBUFLEN = FWR_BUFLEN $ED59 (2) | bsw_m34_buffer k:9182 / :9187 (`ld (hl),0` at 512); shared: hkc_n k:2145, dwr_len k:2858, fiow:67/85 | bdos_seqwrite_body k:9137, bsw k:9176/9179, hco_byte k:2651, sdw_end k:7724, ffds fpb:1071, fiow:58/112 | **Yes, derived**: size & 511. The 0-vs-512 question from the inventory does not arise: a full sector leaves 0 and SECIDX + 1 (k:9187-9191), and the derivation gives 0 together with wrblk_seek's next sector, which is the same state. |
| BDOS_WRBYTES = FWR_BYTES $ED5B (4) | seq_load / to_wrbytes k:4940 (**already from +16..19**), wrbytes_add_recsize k:7740, wr_reset; shared: hkc_nb k:2153-2157, hco_byte k:2650-2658, fip_store fiow:88 | fcb_size_keep rt:741/744, fat_dir_update fpb:1265, hco_byte, hkc_nb | **Yes**: +16..19. Already per call (D-SEQMIX2). |
| BDOS_DIRSEC / DIROFF = FWR_DIRSEC / DIROFF $ED5F / $ED61 | wfs_geom k:3052/3053 (**from +25**, root_pos k:3059); shared: slot_rec fpb:376/378, new_taken d:231/233, hcc_stamp k:3015/3016 | fmake_fcb_fill k:8040/8041, fat_dir_update fpb:1246/1250, fdir_wrback fpb:1204, close_read k:2319, hkn_stamp d:700-709, hkc_fin k:2168/2174, dout_dirpos k:2471/2472, fdl_marked fdb:42/47 | **Yes**: +25 through root_pos. The BDOS side is already per call. They persist only for SAVE ,A (create, then fat_dir_update at the close). |
| FCH_RECLENS $EE4D (32) | **main** [sub/filestmt.asm:206](../sub/filestmt.asm:206) (OPEN LEN=) | hkf_ch k:1083 (FIELD), frnd_calc k:3322 (GET/PUT) | **Not BDOS state.** It is BASIC's per-channel LEN=, part of the ABI. In zerobas's model the channel FCB's +14 is RS = 1 (dout_open k:2450). Where the CF-3300 keeps LEN=: not determined. It belongs to the main-ROM statement-cell step, not here. |

Write-backs that already exist:

- `wrseq_writeback` k:376: +32 CR, +12 EX (seq_k_adv), +28 := FAT_CURCLUS, +30 := seq_k30(K).
- `wrseq_wr_writeback` rt:792: CR/EX, +28 := WRCLUS, +30 := seq_k30(K), +16..19 := WRBYTES, +26 := WRFIRST, the date
  (fcb_mark_written).
- `wfk_cache` k:8186, `wrblk_fcb_keep` k:8175, `k47b2_walked` k:8294.
- 🔴 For a writer, +30 comes from K (the shared SEQREC), not from the cluster in +28. With predicted bug 2, the
  pair (+28, +30) is therefore **inconsistent**. A later RDBLK or WRBLK on that FCB then walks from the wrong base
  through `ci_cache` (predicted). Step S3 writes +30 from the cluster it actually stores.

## 2. The minimal change per path: derive the state at entry, write it back at exit

The model already exists in the tree. RDBLK (`k47b2_seek`, k:8235) and WRBLK (`wrblk_fcbstate` k:3040 +
`wrblk_seek` k:8106) position themselves per call from the FCB: the byte offset, then BYTESLEFT := size - offset,
then ci = sector / SPC, then a walk from (+28,+30) through `ci_cache`, which reads only FAT sectors and normally
none at all. Each then writes +28/+30 back. SEQREAD and SEQWRITE are the two paths that still keep a private
iterator. The plan moves those two onto the same machinery.

**SEQREAD $14** (`wrseq_rd` d:541):
1. R := EX x 128 + CR. Factor this out of `srd_pos` (k:8358-8365) as `fcb_rec`; `seq_k_adv` uses it too.
2. EOF first: offset O = R x 128 (24 bits). If O >= size (`rnd_cmp`-style 24-bit compare, k:8324), then A = 1 and
   nothing changes. Today's EOF (BYTESLEFT = 0) also leaves the FCB alone; the walk below would otherwise write
   +28/+30 on an EOF read.
3. WRBLK_REC := O, then enter k47b2_seek at a new label `k47b2_at`. k47b2_seek gets reordered at zero bytes: RS
   and `wrblk_off24` first, then the "never mounted" test, then k47b2_geom. SEQREAD enters after `wrblk_off24` and
   gets BYTESLEFT, FAT_CURCLUS/CLUSSEC and +28/+30 := (cluster, ci). Delete `call seq_dirty` (k:8236).
   - k47b2's tail (the BUFPOS prime, `k47b2_mid`'s read) has to become a separate label that only RDBLK calls, so
     that SEQREAD returns after the +30 store: +1..4 B.
4. BDOS_RECIDX := R & 3. Then load the sector at clus_sec(FAT_CURCLUS, FAT_CLUSSEC) **unless the data-buffer tag
   says SECTOR_BUF already holds it** (section 3). After a successful read, set the tag.
5. `bsr_have` delivers as today.
   - Delete bdos_seqread_body's refill branch (k:1631-1638, the RECIDX >= RECPERSEC path).
   - Delete bsr_borrow's `inc RECIDX` (d:833-835). RDRND, its other caller, sets RECIDX itself.
6. Write-back: CR/EX := R + 1. +28/+30 are already written in step 3, and they equal today's values: the cluster
   holding R and its index. `wrseq_writeback` shrinks to that; seq_k30 is no longer called from here.
7. Delete `srd_same` (pe:79), srd_pos's SEQREC store and its `jp rrnd_pos_hl`.
   - SEQREAD no longer re-positions by reading every data sector from the start of the file.

**SEQWRITE $15** (`wrseq_body` f:78 -> `bdos_seqwrite_body` k:9127):
1. Replace `seq_load` (d:913) with: `call wrblk_fcbstate` (mount if never mounted, the per-operation ALLOCHINT
   reset, fcb_fatst, and DIRSEC/DIROFF from +25), then WRFIRST := FIRSTCLUS and WRBYTES := FILESIZE (to_wrbytes).
2. BC := size >> 9, `call wrblk_seek`, then WRCLUS := FAT_CURCLUS, WRSECIDX := FAT_CLUSSEC, WRBUFLEN := size & 511.
   - This covers size = 0 with no special case. ci = 0, and (+28,+30) = (0,0) after FMAKE (`fcb_clear_tail`
     k:8086), so the walk starts from +26 with 0 steps. WRCLUS is then +26, which is 0 right after FMAKE, so
     `bsw_first` allocates as today.
3. Body unchanged: the M34 eager disk-full test, bsw_first, bsw_mid, the write-through.
   - Delete the post-write fix-ups (k:9187-9193: BUFLEN := 0 at 512, `bsw_back`'s `dec SECIDX`). The next call
     re-derives them.
4. Write-back (`wrseq_wr_writeback` rt:792):
   - CR/EX := fcb_rec + 1, this FCB's own (fixes predicted bug 2).
   - +28 := WRCLUS, as today.
   - **+30 := spc_div((size_new - 1) >> 9)**, the index of the cluster just written. It replaces seq_k30(K) and
     keeps (+28,+30) consistent.
   - +16..19 and +26 as today.
5. Where the write goes stays **at the size**, as today. The two rules "at the size" and "at CR/EX" coincide on
   every purely sequential row. They separate after SETRND / RDRND / WRRND on the writer's FCB, or a program that
   sets CR itself. Which one the CF-3300 follows: not determined. File it as its own question; do not fold it into
   this refactor.
6. Edge, not determined: size > 0 with +26 = 0. WRBLK with a count of 0 can grow the size without a chain
   (wrblk_zero_path k:4471). Today that edge reads a stale WRCLUS; after the change it walks from cluster 0. Both
   are wrong, and neither has been measured.

**RDBLK / WRBLK / RDRND / WRRND / WRZER**: already per call from the FCB. The only change is that `call seq_dirty`
leaves k47b2_seek (k:8236) and rrnd_position (k:9385) once SEQREC is gone.

- Not needed for this plan, but worth noting: `rrnd_pos_hl` still runs mount + fat_find on every call, even though
  fcb_fatst then overrides what find found (k:9409-9419). Its seek still reads every data sector from the file's
  start. That is a separate speed item.

**CLOSE $10**: no change, beyond WRMODE (step S4).

**OPEN $0F** (`fopen_fill_body` f:1660): delete the read-iterator seeding at f:1749-1760: `fat_open`, RECIDX := 4,
BYTESLEFT := size, SEQREC := 0. Keep +26/+28 := first and +30 := 0.

**CREATE $16** (`bdos_create_body` k:1640): delete the SEQREC store (k:1661) and `call wr_reset` (k:1653). WRMODE
:= 1 stays until S4.

**Globals that die or become per call:**

| cell | fate |
|---|---|
| BDOS_SEQREC | dead (S3): srd_same, seq_k_adv's counter, sd_read / seq_dirty, and the three seeds |
| BDOS_RECIDX, BDOS_BYTESLEFT | per call: SEQREAD, RDRND / WRRND, RDBLK / INPUT# |
| FAT_FIRSTCLUS + FAT_FILESIZE | per call (srd_same was the last persistent reader) |
| FAT_CURCLUS / CLUSSEC | per call on every BDOS path; still persistent for ASCII LOAD / MERGE until 2.4b-5 |
| BDOS_WR* = FWR_* (11 B) + DIRSEC / DIROFF (4 B) | per call for the BDOS; still persistent for SAVE ,A (one statement) until 2.4b-5 |
| BDOS_WRMODE | step S4 decides |
| BDOS_SRCHIDX $ED6B | not in this list, but also a persistent BDOS cell (SFIRST -> SNEXT); the inventory proposes $F2FE |

Homes among the free kernel cells ($F2E6-$F2EB, $F2FD, $F300-$F303, $F309-$F30C, $F31D-$F322 = 23 B):

- FAT_FIRSTCLUS + FILESIZE (6 B, must stay contiguous: the assert at k:2116) -> **$F31D-$F322**. It is measured
  zero at every CF step and lies outside DSK_STAMP ($F31B) and FDC ($F313-$F31A).
  - I did not take $F2E6-$F2EB: it lies directly below INIT's SP ($F2EC). Whether these cells are live during
    INIT's own disk reads is not determined.
- BDOS_BYTESLEFT (4 B) -> $F309-$F30C (MSXDOS.SYS writes $F304-$F308, not these).
- BDOS_RECIDX (1 B) -> $F2FD.
- What is left: $F2E6-$F2EB and $F300-$F303. No 11-byte run is free, so the FWR block cannot move there unless
  wr_reset's 11-byte fill and its assert (k:7711) are split.

## 3. The buffer question

Today, SEQREAD's fast path trusts SECTOR_BUF whenever SEQREC and FIRSTCLUS match. That trust is unsound (predicted
bug 1). With per-call derivation, a call knows its sector number; it still needs to know whether SECTOR_BUF holds it.

**Option A, re-read every call.** Correct and simple, but SEQREAD then reads one sector per 128-byte record. Reading
the same sector again waits a full revolution (~200 ms at 300 rpm), so that is four revolutions per 512 B. This is a
tier-5 speed regression and is rejected. (`k47b2_mid` already re-reads a mid-sector start on every RDBLK call
(k:8312); a small-record RDBLK loop pays the same. Not measured; a possible later beneficiary of option B.)

**Option B, a data-buffer tag word at the CF's place, $F23F-$F240** (measured as the CF's data-buffer tag,
buftag_probe.py@75c35e018). zerobas has no writer and no declared cell there ([ram-atlas.md:406](../docs/ram-atlas.md:406):
the zerobas columns are empty). Recommended in its narrowest form:

- **Set** only by SEQREAD's own load, to the logical sector, after a successful read.
- **Cleared** at the start of EVERY `dskio` call ([driver.asm:18](../disk/driver.asm:18), placed at dskio_keep after
  the FDC_* stores, where A is dead until `pop af`): `ld a,$FF / ld (DBUF_TAG+1),a`, 5 B. A sector number never
  reaches $FFxx, so a high byte of $FF means "nothing".
  - dskio is the common body of the published $4010 entry ([init.asm:29](../disk/init.asm:29)), of bdos_dskio
    (k:5674, every read_sector / write_sector / RDABS / WRABS) and of the page-1 bounce through SECTOR_BUF (d:44-60).
  - So any disk transfer of any kind invalidates the tag: a read into any buffer, a write of any buffer, a user's
    WRABS or raw DSKIO. That includes a write of the very sector SEQREAD holds, and a mount, which reads the boot
    sector.
- **Checked** only by SEQREAD, before its load: tag = the sector, so no DSKIO.
- **Cleared explicitly** at the one place that changes SECTOR_BUF without any DSKIO in the same operation:
  `bb_mark` (k:3668), which copies the BASIC-entry trampoline into SECTOR_BUF. That is 5 B.
- Every other direct writer of SECTOR_BUF is preceded or followed by a DSKIO in the same operation, so the tag is
  already cleared (by reading, per site; **not exhaustively proven**):
  - fat_media (after reading sector 1);
  - dsm_p1_pre (after the directory read);
  - dta_rec / dta_chunk / ffds pad / dout_write (followed by the write);
  - fip_store (SAVE ,A: its create did a DSKIO, and no BDOS call can run inside the statement);
  - COPY's hkc loop.
  - Re-check this list with a grep of FAT_DBUF / SECTOR_BUF stores at each step.
- **The drive needs no bits in the tag.** DSK_CURDRV changes only in `drv_select` / `dsb_dos` (k:649 / k:5775,
  the disk-swap prompt) and at INIT (i:607, k:206/208). Every change is followed by the mount's boot-sector read,
  which clears the tag (by reading).
  - A disk swapped physically without any zerobas operation leaves the tag stale. Today's fast path has the same
    exposure. Whether the CF checks DSKCHG per SEQREAD: not determined.
- **PUT's dirty WBUF sector (RND_HSEC)** cannot sit behind a tag hit. A PUT into a sector that starts below the size
  reads it first (frp_readold, then a DSKIO, which clears the tag). A sector the PUT fills from spaces (fill_sec)
  starts at or past the size, so SEQREAD never loaded it (k:4100-4113, by reading).
  - Optional, for robustness: clear the tag in frp_overlay, +5 B.
- **SAVE ,A's dirty partial sector, and ASCII LOAD's clean one.** Both live inside one statement. No BDOS call can
  interleave, and neither path consults the tag, so neither needs a flush when the buffer is "stolen".
- **SEQWRITE needs no tag.** It writes through and re-reads mid-sector as today (one read and one write per record,
  unchanged).
- **Value semantics differ from the CF's.** The CF's word follows every data-buffer read, including Disk BASIC's.
  Ours holds a sector only right after a SEQREAD, and $FFxx otherwise. The address matches; the value matches only
  in that case. The RAM atlas records writers, not values, so it would show zerobas writing $F23F at D and B.

Option C, a central rule (dskio sets the tag on a 1-sector read into SECTOR_BUF and clears it otherwise; every
fat_read_file_sector consults it), would also speed up RDBLK, INPUT# and LOAD. It costs about 15-20 B inside dskio,
plus explicit clears at every direct SECTOR_BUF writer that does not end in a write. It is more to prove and gives no
gain to SEQREAD over option B. Defer it.

## 4. The Disk BASIC side that shares these cells

| user | shares | after S2/S3 |
|---|---|---|
| SAVE ,A (hk_asav k:2602 -> H_CHOUT hco_byte k:2635 -> hk_chclose_e -> sdw_end k:7723) | FWR_* block, FWR_DIRSEC/DIROFF, the bytes in SECTOR_BUF, the FAT hold (FAT_DEFER bit 2, FAT_FATSEC) | No conflict with the BDOS any more: the BDOS writer re-derives per call. It is still persistent across hook calls within the statement, so it **keeps its cells until 2.4b-5** moves it to FCB #0 (+16..19 BYTES, +26 FIRST, +28 CLUS, SECIDX / BUFLEN derived; DIRSEC / DIROFF from +25). |
| ASCII LOAD / MERGE (fat_io_find fatio:37, fat_io_getbyte fatio:69; tokenised LOAD hd_* k:7103-7191, rt:623-665) | FREAD_LEFT $ED79, FREAD_OFF $ED81, FAT_CURCLUS/CLUSSEC (persistent across GETB hook calls), SECTOR_BUF's content | Statement-scoped; no BDOS conflict. **Keeps its cells until 2.4b-5** (FCB #0: FREAD_LEFT = size - position, FREAD_OFF = position & 511). |
| INPUT# / LINE INPUT# (din_fill -> k47b2_seek) | BDOS_BYTESLEFT, RDBLK_*, WRBLK_REC, FAT_CURCLUS, its channel FCB +28/+30 | Already per call. The only change is that seq_dirty leaves k47b2_seek. Gate: test_seqin.py, input*-acceptance, inpquote (the reason seq_dirty must not flush, k:7346-7349). |
| DSKF (fat_count_upto fpb:963), SAVE / BSAVE fits (fat_fits fatfits:21), M34's fat_have_free_cluster | FWR_CLUS (counter), FWR_FIRST ($FFFF, cached FAT sector), FAT_BYTEIDX, FAT_WRTMP / 2 | Per call. It no longer clobbers anything once the BDOS writer derives its state. |
| PRINT# / PUT / APPEND (dout_write k:2828, hfa_* k:2704-2751) | FWR_CLUS / FIRST / SECIDX / BUFLEN | Already loaded from the channel row per call. No change. |

**FCB #0 at $DE90-$DEB4 under zerobas BASIC:**

- The slot already exists in the code: `dout_slot0` ([fat.asm:1371](../disk/fat.asm:1371)) = the claim + 25, 37 B
  below slot 1. It is $DE90 on a plain boot; with CTRL held it is $E4A6, since slot 1 is $E4CB (D-COPYSLOW 1b).
  dout_row / dout_blk use it as a base only.
- What zerobas declares there today (build/disk.sym):
  - $DE90-$DEB1 is the tail of **BR2_RAM / BR_CALLF** ($DE74-$DEB1);
  - $DEB2-$DEB4 is **WA_SEG / WA_SEG_ROM** ($DEB2, the $F368 hook bodies).
  - Both are DOS bridges laid by install_dos_env (rt:831) from lay_page0_env: at INIT step 6
    ([init.asm:410](../disk/init.asm:410)) and before CALL SYSTEM's DOS hand-off (k:3973).
- The atlas ([ram-atlas.md:213-216](../docs/ram-atlas.md:213)) shows ZBD basic writing $DE90-$DEF5 at H only. Its
  zerobas column is **stale**: it names BR5_RAM / BR_FRAME in $DE93-$DEF5, but BR5_RAM is $DECD now, after step 2.2.
  The CF basic column shows $DE90 written at H only. The atlas has no LOAD / SAVE scenario, so the CF's B-time use
  of FCB #0 rests on the bfiles_probe MFKIND reading (D-COPYSLOW, line ~487), not on the atlas.
- Is it free under BASIC? Slots 1..6 ($DEB5 onward) already overlay the bridges after WA_SEG under BASIC since
  step 1b, so slot 0 over BR_CALLF's tail and WA_SEG is the same class of reuse. Whether any BASIC-time path
  executes BR_CALLF ($DE74) or WA_SEG ($DEB2) is **not determined** here. The $F331 door's RST 30h reaches the
  BIOS's CALLF with page 0 = BIOS under BASIC (by reading). Prove it at 2.4b-5: run a BASIC session with a SAVE ,A
  / LOAD, and check that nothing executes from $DE74-$DEB4.

## 5. Commit sequence

ROM costs are estimates by hand-assembly. They were not assembled, and the fit per region was not checked. The disk
ROM's holes: `python3 tools/check_disk_walls.py` on the existing build/disk.rom (built 11:31, earlier than HEAD's
12:15 commit) reports 80 B in runs of >= 16 B. The largest is 23 B at $7FE9. Each step must re-measure its regions
(georegions_probe.py@75c35e018-style). Regions touched:

- wrseq_rd / rh_check: d, the $44F4 pin;
- bsr_* / seq_load / bdos_close: the $456F / $461D pins;
- bdos_seqread_body / create / cr_copy1: the $553C pin, 1 B of room;
- wrseq_writeback: the $4FB8 pin;
- k47b2_seek / srd_pos / seq_dirty: the $77B8 pin, 22 B;
- bdos_seqwrite_body: the $7F7C side;
- fopen_fill_body: fat.asm.

Removing code in one region does not pay for growth in another, unless a routine moves. They are reached only by
call / jp, so they can.

| step | change | ROM (est.) | gates |
|---|---|---|---|
| **S1** | DBUF_TAG equ $F23F (disk/equates.inc); the 5-B clear in dskio; the 5-B clear in bb_mark. No reader yet, so behaviour should not change. | +10 B | build; bdos, dossession, diskbasic, p1dta, p1multi (the page-1 bounce), fdcmasked, the disk corpus (SDSNAT1C, frayd1.dsk), `make ram-map-check` (a new cell at $F23F). |
| **S2** | SEQREAD per call (section 2, steps 1-7) plus the tag check and set. OPEN's seeds go. SEQREC stays for the write side for now (seq_k_adv). | about -30 to -50 B: removes srd_same 19, the refill branch ~21, the RECIDX ++ 7, the FOPEN seeds ~23, the srd_pos tail ~9, the +28/seq_k30 part of the write-back ~12; adds WRBLK_REC from R ~12, the EOF pre-test ~8, RECIDX ~6, the tag load ~27, the k47b2 split ~4 | test_bdosbasic, test_p1rdblk, test_rdblk_randrecord, test_seqin, test_rand_extend / straddle, test_rrnd_8bit_limit; bdos-acceptance (BDOSX* FCB snaps), bdosf37d (2 geometries), bdos-cfhost, bdosunop, seqmix (both read shapes), p1dta, dossession, diskbasic, input-acceptance / inpquote (INPUT# shares k47b2), the corpus. **New rows** (probe on both machines first): SEQREAD; FSIZE on the same FCB; SEQREAD (bug 1). SEQREAD; SFIRST; SEQREAD (bug 1). |
| **S3** | SEQWRITE per call: wrblk_fcbstate + wrblk_seek at entry; write-back with its own CR/EX and +30 from the size; bsw's post-fix-ups go. SEQREC, seq_k_adv's counter, sd_read / seq_dirty and its two calls, seq_k30 (if no other user) and create's SEQREC / wr_reset all die. | about +20 B for SEQWRITE (the derivation ~34 + the +30 write-back ~23, minus seq_load ~22 and the fix-ups ~14), minus ~25 B (seq_dirty 11 + 2 calls 6 + seq_k30 10 + create's 6); **net about -5 B** | test_wrseq_position (pins the write-back arithmetic: rewrite it for +30-from-size), test_bdosbasic, test_wrblk_*; bdos-acceptance (BDOSX3 / X4 / X8 register and FCB snaps), seqmix, diskfull (M34's eager onset), **wcache** (wrblk_fcbstate's ALLOCHINT reset can change the FAT scan and the FDC counts), wrblkalt, bdosunop, dossession. **New rows**: a copy loop of SEQREAD A / SEQWRITE B, with B's CR/EX and the time per record (bug 2); two writers created with FMAKE, alternated (bug 3); SEQWRITE; DSKF / PRINT# from BASIC; SEQWRITE (bug 4); SEQWRITE; RDBLK on the same FCB (the +28/+30 consistency). |
| **S4** ✅ 2026-11-30 (measured: the CF accepts it AND writes at the record -- D-COPYSLOW.md) | BDOS_WRMODE. **Measure the CF first**: SEQWRITE after FOPEN (A, and the data), two writers, closing in either order. If the CF accepts it, delete WRMODE, bcw_own, the bdos_close test and the open / create / create_err stores. Otherwise keep it, or find a per-FCB bit (not determined which; none is listed). | -25 to -35 B if deleted | bdosunop (the cold-boot $FF FCLOSE, the reason for `dec a`, d:994), seqmix (seqmix_close2), bdos-acceptance |
| **S5** ✅ 2026-11-30 | Equates only: FAT_FIRSTCLUS + FILESIZE -> $F31D-$F322, BDOS_BYTESLEFT -> $F309-$F30C, BDOS_RECIDX -> $F2FD. Keep the k:2116 assert. Check main's mirror declarations in basic/sysvars.inc first (not checked here). | 0 B (absolute loads keep their size) | `make ram-map-check`, ram-width-allow, the step's whole subject set (S2 + S3 gates), bdos-cfhost (the CF-BIOS host's kernel data in $F2B8+) |
| S6 (= 2.4b-5) | SAVE ,A and ASCII LOAD / MERGE -> FCB #0. Then FAT_CURCLUS/CLUSSEC and the FWR block become per call. | not priced | asave*, diskbasic, test_hk_dpbsave / dpbload, test_save_fathold, fcb0 |

Commit each step separately, with its message in a file (`git commit -F`). The predicted-bug rows go into a probe
**before** S2 and S3, run on the CF-3300 and on zerobas, so each step's diff has a red row to turn green, and so the
predictions get scored.
