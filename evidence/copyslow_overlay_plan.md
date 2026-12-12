# D-COPYSLOW 2.4b -- the disk ROM's per-call cells into the CF-3300's kernel working cells (address plan)

I read our own source only, on 2026-11-29 at HEAD `da41ac5ae`. I did not build or run anything. Current addresses
come from [build/disk.sym](../build/disk.sym), which was built at 10:16 today, after the FAT-cache parking. They
were cross-checked against the declarations in [disk/equates.inc](../disk/equates.inc) and
[disk/init.asm](../disk/init.asm:223). Line numbers are current. The line numbers in
[copyslow_24b_cells.md](copyslow_24b_cells.md) have drifted by 30 to 40 lines in `kernel.asm`.

The "who writes it" facts come from [docs/ram-atlas.md](../docs/ram-atlas.md:438). It was regenerated at 10:19
today, after the FDC/DSK_STAMP moves.

Abbreviations: k = disk/kernel.asm, d = disk/driver.asm, f = disk/fat.asm, i = disk/init.asm, pe =
disk/pageenv.asm, rt = disk/runtime.asm, fpb = basic/fat-prim-body.inc.

## 0. Answer first

- **The disk-ROM-only per-call set is 51 B, not ~100 B.** The ~100 B figure in the inventory includes the Disk
  BASIC statement cells: GP_*, FLD_CUROFF, COPY_SRC/CLUS/LEFT, FILES_ENTIDX, DSV_*, FMT_RESULT, LRSET_JUST and
  DISK_FCB. All of those are in [disk/basic-resident-abi.inc](../disk/basic-resident-abi.inc) and
  `basic/sysvars.inc`, so this brief excludes them.
- **The 51 B fit in the 74 B with no new overlay (Plan A).**
- **One overlay is proven safe and frees 10 B (Plan B, recommended).** WRBLK's five private words share the
  RDBLK block.
- **A second overlay is optional and frees 2 B more.** BDOS_DTA would be the same cell as RDBLK_DST.
- Plan B uses 41 B and leaves **31 B free (33 B with the optional overlay), plus 2 B reserved** for the
  statement cells in the main-ROM commits that follow.
- **Not moved in this step:**
  - FAT_FILESIZE. The assert at [k:2116](../disk/kernel.asm:2116) and the ldir at k:2112 tie it to
    FAT_FIRSTCLUS, which is excluded.
  - FREAD_LEFT / FREAD_OFF. They are persistent and are excluded. They must become literals at their current
    addresses so they do not travel with RDBLK.
- **Two cells must not share an address until [D-WRBLK0STALE](../todo/open/D-WRBLK0STALE.md) is fixed:**
  WRBLK_CURVALID and WRBLK_CURSEC. They are read before they are written on the zero-count WRBLK path.

## 1. The target bytes: who else writes them (measured)

| span | B | zerobas columns (ZBND / ZBD dos / ZBD basic) | use in this plan |
|---|---:|---|---|
| $F2C4-$F2D9 | 22 | never written, at any moment | the RDBLK / WRBLK block |
| $F2DA-$F2DF | 6 | `b:S` / `b:R` only: written at boot, before any cartridge INIT | the RDBLK block's tail, then free |
| $F2E0-$F2EB | 12 | never written | free |
| $F2EC-$F2F7 | 12 | `b:R` only: written at boot | the cells live at INIT / boot / DSKIO |
| $F2F8-$F2FD | 6 | never written | same |
| $F2FE-$F2FF | 2 | never written | **reserved**: the inventory's home for BDOS_SRCHIDX (CF working FCB +34); persistent, so not this step |
| $F300-$F303 | 4 | never written | free |
| $F309-$F30C | 4 | never written | free |
| $F31C-$F322 | 7 | $F31C is DSK_STAMP's high byte (the atlas row $F314-$F31C); $F31D-$F322 are never written | $F31C is **taken** (DSK_STAMP = $F31B, 2 B). Free: $F31D-$F322 (6 B). The brief's "$F31C-$F322" is off by one. |

- Our own ROM writes nothing in $F2C4-$F303 or $F309-$F30C. A grep for literal and symbolic addresses found
  only $F306 (f:1886/1897, k:1506) and $F30D-$F30E (rt:543-567), all outside the target spans.
- MSXDOS.SYS writes only $F304-$F308 (D-COPYSLOW, measured).
- §8.65 of [provider-oracle-scope.md](docs/archive/disk/provider-oracle-scope.md:2296) found that MSXDOS.SYS reads none
  of $F2B8+ on our machine.

**Stack hazard.** [k:3708](../disk/kernel.asm:3708) records that the BIOS enters INIT with SP = $F2EC
([initstate.out](initstate.out), our machine), so any stack at INIT or boot grows down into $F2C4-$F2EB.

- **Measured on zerobas:** that stack writes only $F2DA-$F2EB, and only at the boot moment `b`, before the disk
  ROM runs. The BASENT restart's `ld sp,$F2EC` leaves no write in the `dos` run's later moments.
- **None of the candidate cells is live in INIT.** INIT's getdpb / fat_mount touch none of them (fpb:207-300 and
  dpb_*). The DOS boot runs at H.RUNC ([i:205](../disk/init.asm:205), "returns to the H.RUNC caller").
- **Not determined:** SP at H.RUNC on a non-zerobas BIOS host, such as the CF-BIOS host.

As a free precaution, every cell that is live across the boot bracket, DSKIO or the FAT engine goes **above**
$F2EC. Only RDBLK / WRBLK (BDOS calls and Disk BASIC statements) go below.

## 2. Conflict analysis per cell

Two cells conflict when some code path holds live values in both at once. Callees count.

### 2a. FAT engine transients -- one group, each cell unique, no edge out of the group can be removed

| cell | width | live range (write -> last read) | evidence |
|---|---|---|---|
| FAT_PARITY | 1 | fat_locate -> the read/write of that one entry; **across a FAT sector read** | W k:7083; R fpb:519 (fnc_combine, after `read_sector` fpb:501 and the straddle read fpb:506-510), fpb:805, fpb:873 |
| FAT_BYTEIDX | 2 | fat_locate -> fat_b01 / fwe_*. Second meaning: fat_count_upto's stop limit (fpb:964 -> fcf_free fpb:1048), live across the count's FAT reads | W k:7090/7093, fpb:964; R fpb:541/547/800/828/1048 |
| FAT_B0 | 1 | fat_b01 -> fnc_even's word load. In the count: fcf_have -> fcf_haveb1, **across the straddle read** rs_mbuf | W fpb:544, fpb:1015; R fpb:529 (word with B1), fpb:1032 |
| FAT_B1 | 1 | fnc_combine `ld hl,FAT_B1` / `(hl)` -> `rrd`, `dec hl`, `rrd` -> fnc_even's `ld hl,(FAT_B0)` | fpb:517-529. **B1 = B0 + 1 is required**, and no assert exists today |
| FAT_NAMEPTR | 2 | fat_find -> nc_ptr (one scan); fat_dir_create -> fdcr_useslot; snext_body -> dsm_entloop. Live across the directory-sector reads | W fpb:305, fpb:1148, k:8887; R fpb:386, fpb:1188, k:8955 |
| FAT_DIRSEC | 2 | fat_dir_start / dsm_shr / fre_shr / fren_wild -> each scan's last reader (slot_rec, fcb_dirloc, fdel_relocate, hkm_sec, fw_q1, df_secloop) | W f:469/1335/1810, k:4800/8911; R fpb:310/377/1153, f:1333/1806, k:2223/4863/6905/8057/8923/9287 |
| FAT_DIRREM | 2 | fat_dir_start / dsm_shr -> dir_nextsec / dirrem_z | W f:471/1338, k:8919; R f:1336, k:3176 |

- **Group edges:** RDBLK (k47b2_walk calls fat_next_cluster at k:8290; k47b2_mid calls fat_read_file_sector at
  k:8314), WRBLK (wrblk_seek calls fat_next_cluster at k:8131; wroe_ext calls fat_alloc_cluster at d:414), P1_DEST
  (DSKIO runs inside every FAT read), BDOS_DTA (live across the WRBLK loop), BOOT_SV (see 2d), COPY_STAMP and
  DPSAVE_SP (COPY and SAVE drive the FAT engine).
- Intra-group sharing, for example NAMEPTR vs BYTEIDX, was **not determined**. It is not needed, so it is not
  proposed.

### 2b. RDBLK (BDOS $27, k47b2_body) and INPUT# (din_fill)

| cell | width | live range | evidence |
|---|---|---|---|
| RDBLK_REQ | 2 | rdblk_rs (step 2) -> k47b2_xfer_rec, every record | W d:859; R k:5102 |
| RDBLK_RECSIZE | 2 | rdblk_rs or din_fill -> k47b2_geom, xfer_rec, eofcheck | W d:871, f:962; R k:8243/5105/5123 |
| RDBLK_DONE | 2 | k:5087 -> k47b2_return | W k:5087/5144; R k:5101/5142/5164 |
| RDBLK_CNT | 2 | k47b2_geom (ci) -> walked; then xfer_rec -> dta_put_cnt | W k:8273/5106/6028; R k:8278/8298/5108/5122/5128/6026 |
| RDBLK_BUFPOS | 2 | k47b2_seek primes it (k:8310 / 8317) -> rdblk_getbyte, every byte | W k:8310/8317, d:955; R d:946 |
| RDBLK_DST | 2 | k:5069 -> dta_put, every byte | W k:5069, d:469; R d:453 |
| RDBLK_RRSTART | 3 | ldir k:5061-5063 (step 4) -> k47b2_return k:5165-5171 | -- |

- Each cell is written before its first read within the call: rdblk_rs comes first, seek primes BUFPOS, and both
  `ret c` exits of the seek skip the byte loop.
- **None is persistent.**
- Callers of k47b2_body: the BDOS table k:1288, the veneer k:8526, and wrzer at k:4770. That last one runs
  *after* its wrblk_body loop has returned (k:4744-4770).
- The only caller of k47b2_seek besides k47b2_body is din_fill (f:963). din_fill is reached only from din_fetch
  (pe:111, INPUT# / EOF).
- **Edges:** FAT group, P1_DEST (blit1 d:845 per byte, DSKIO), the shared seek cells (2c), and BDOS_BYTESLEFT
  (excluded).
- **No edge to the WRBLK-private cells** (2c), because no path nests one inside the other.

### 2c. WRBLK (BDOS $26, wrblk_body), split into shared and private cells

**Shared seek cells.** These are live in WRBLK, RDBLK and INPUT#, so they are never overlaid with anything in
2b or 2c:

| cell | width | live range | evidence |
|---|---|---|---|
| WRBLK_REC | 3 | WRBLK: k:4359 -> the loop (k:4406/4413/4437-4441). RDBLK / INPUT#: wrblk_off24 (pe:155/157, from k:8245) -> k47b2_walked k:8303 | k47b2_geom reads it at k:8248/8264 |
| WRBLK_RECSEC | 1 | wrblk_seek k:8112 -> ws_mul / ws_at k:8148/8161 | it is also COPY_STAMP's 4th byte (below) |
| WRBLK_RS | 2 | wrblk_huge k:3568 or k47b2_geom k:8244 -> wrblk_rs_ok k:4379 and wmr_core k:4672 (via wrblk_off24 / wrblk_mul_rr_rs) | -- |
| COPY_STAMP (alias, 4 B = REC + RECSEC) | 4 | hkc_differ k:2110 -> hkc_fin k:2172 | -- |
| DPSAVE_SP (alias = RS) | 2 | hkds_run k:493 (`ld (X),sp`) -> sv_load_error k:6226 | -- |

Why the two existing aliases are safe:

- **COPY_STAMP:** every call between k:2110 and k:2172 is fat_find, copy4, fat_delete, fat_dir_create,
  wr_reset, fat_open, fat_read_file_sector, fat_flush_data_sector, fat_dir_update or write_sector. None of them
  is wrblk_off24, wrblk_rs_ok, wrblk_room or wrblk_seek, which are the only writers of REC / RECSEC (xref).
- **DPSAVE_SP:** the only writers of RS are wrblk_huge (inside wrblk_body) and k47b2_geom (from k47b2_body and
  din_fill). Neither is reachable from tokenised SAVE or BSAVE.

**Private cells.** These are written and read only inside wrblk_body's own subtree, plus rdrnd_ex for CURSEC:

| cell | width | live range | evidence | read before write? |
|---|---|---|---|---|
| WRBLK_REQ | 2 | k:4331 (first instruction) -> wrblk_rs_ok / loop_done / fin_req / wrblk_full | R k:4363/4453/4501, f:146 | no |
| WRBLK_CNT | 2 | wm16_no k:4397 -> loop | k:4402/4420/4444/4447 | no |
| WRBLK_PREVCLUS | 2 | wrblk_read_or_extend_sector k:4612 -> wroe_need_extend k:4632, wroe_ext d:416 | -- | no |
| WRBLK_KEEPCNT | 2 | wrblk_shrink k:4992 -> wshrink_walk k:4995/5000 | -- | no |
| WRBLK_NEXTCLUS | 2 | wshrink_atlast k:5010 -> k:5015; freeloop k:5032 -> k:5036 | -- | no |
| WRBLK_CURVALID | 1 | wm16_no k:4400 :=0, wpe_fresh k:4564 :=1 -> wrblk_position_sec k:4529, wrblk_fcb_keep k:8183 | -- | 🔴 **YES**: the zero-count path k:4365 `jp z, wrblk_zero_path` reaches wrblk_fcb_keep (k:4494 -> k:8183) without clearing it |
| WRBLK_CURSEC | 2 | rdrnd_ex k:3600 -> wfk_cache k:8190 (jp k:3601, immediate); WRBLK k:4545/4562 -> k:4535/8190 | -- | 🔴 **YES**, on the same stale path (k:8190 when CURVALID is stale 1) |

- The callers of wrblk_body are the BDOS veneer f:398, the table k:1340, wrzer's loop k:4752 and wrrnd_ext
  k:9554. None of them sits inside an RDBLK or INPUT#, and wrblk_body calls neither k47b2_body nor din_fill.
- In the one routine that runs both (wrzer, k:4733-4775), the wrblk_body calls finish before the k47b2_body
  call. After k47b2_body, only wrrnd_ok / rrnd_finish run, and they read no WRBLK-private cell. The only readers
  of WRBLK_REQ are inside wrblk_body (xref).
- **So {REQ, CNT, PREVCLUS, KEEPCNT, NEXTCLUS} have no edge to any RDBLK cell. They may share the RDBLK block.**
- **CURVALID and CURSEC may not share with anything yet.** On today's zero-count path they carry the previous
  WRBLK's or RDRND's value. Overlaying them would replace that with the last RDBLK's bytes, which changes FCB
  +28..+31 on a zero-count WRBLK.

### 2d. The rest

- **P1_DEST (2).** Three uses:
  - DSKIO's page-1 bounce, d:48 -> d:55/59, inside one sector's iteration.
  - blit1's one-byte source, d:845-846, instantaneous.
  - SFIRST / SNEXT's saved real DTA, k:1160 -> k:1173. Only `ldir_11` runs between them (k:8971-9027), so the
    comment at k:1145, "no dskio runs during the fill", **holds**.

  It is live across every DSKIO, which runs under the FAT group, RDBLK, WRBLK and the boot bracket, so it is
  **unique**. It must be in page 3: P1_BLIT reads it with page 1 remapped.
- **BOOT_SV_A8 / BOOT_SV_SEC (1 + 1).** page0_ram_in (i:448/459) -> page0_ram_out (i:494/496). The bracket sits
  around foreign code: the boot sector at $C01E, via dos_handoff i:433 and dos_handoff_keep k:3977 (CALL SYSTEM,
  k:3972-3978).
  - Whether that code issues BDOS calls or DSKIO before it returns on a data disk is **not determined**, so it
    is treated as conflicting with everything.
  - Whether SP is balanced across the bracket, which would allow the stack instead, is **not determined** either
    (the inventory says the same).
  - **Unique.** No adjacency is needed: the two are separate byte stores.
- **BDOS_DTA (2).** Every reader is preceded by a reseed in the same call:
  - bsr_partial d:799, reached through srd_pos -> dta_from_dos (k:8359) or rrnd_pos_hl -> dta_from_dos (k:9397).
  - dta_chunk k:3093, reached through wrblk_body's dta_from_dos k:4346, wrseq_body f:80, or wrrnd's rrnd_position.

  The stores at INIT (dta_init d:638) and SETDTA (k:222) are therefore never read by the engine.
  [tests/test_bdosbasic.py:58](../tests/test_bdosbasic.py:58) *does* read the SETDTA store, by symbol.

  Edges: FAT group, P1_DEST and WRBLK, because wrblk_room k:4432 keeps it live across the loop's wr_sbuf. Inside
  RDBLK it is only written: dta_from_dos at k:5068, immediately followed by `ld (RDBLK_DST),hl` with the same
  value at k:5069. **So BDOS_DTA = RDBLK_DST is a safe overlay.** Nothing that runs between a BDOS_DTA write and
  its read writes RDBLK_DST, and dta_put is reached only from k47b2's transfer.

## 3. Assignment (Plan B, recommended)

| cell | width | new address | shares with | why safe |
|---|---|---|---|---|
| WRBLK_REC | 3 | $F2C4-$F2C6 | COPY_STAMP bytes 0-2 (existing) | 2c |
| WRBLK_RECSEC | 1 | $F2C7 | COPY_STAMP byte 3 (existing) | 2c. **REC + 3 = RECSEC must hold** |
| WRBLK_RS | 2 | $F2C8-$F2C9 | DPSAVE_SP (existing) | 2c |
| WRBLK_CURVALID | 1 | $F2CA | -- (unique until D-WRBLK0STALE) | 2c 🔴 |
| WRBLK_CURSEC | 2 | $F2CB-$F2CC | -- (unique until D-WRBLK0STALE) | 2c 🔴 |
| RDBLK_REQ | 2 | $F2CD-$F2CE | **WRBLK_REQ** | no path nests RDBLK and WRBLK (2b/2c); both written first in their call |
| RDBLK_RECSIZE | 2 | $F2CF-$F2D0 | **WRBLK_CNT** | same |
| RDBLK_DONE | 2 | $F2D1-$F2D2 | **WRBLK_PREVCLUS** | same |
| RDBLK_CNT | 2 | $F2D3-$F2D4 | **WRBLK_KEEPCNT** | same |
| RDBLK_BUFPOS | 2 | $F2D5-$F2D6 | **WRBLK_NEXTCLUS** | same |
| RDBLK_DST | 2 | $F2D7-$F2D8 | (option: **BDOS_DTA**) | 2d |
| RDBLK_RRSTART | 3 | $F2D9-$F2DB | -- | 2b |
| FAT_PARITY | 1 | $F2EC | -- | 2a |
| FAT_BYTEIDX | 2 | $F2ED-$F2EE | -- | 2a |
| FAT_B0 | 1 | $F2EF | -- | 2a |
| FAT_B1 | 1 | $F2F0 | -- | 2a. **B0 + 1 = B1 must hold** |
| FAT_NAMEPTR | 2 | $F2F1-$F2F2 | -- | 2a |
| FAT_DIRSEC | 2 | $F2F3-$F2F4 | -- | 2a |
| FAT_DIRREM | 2 | $F2F5-$F2F6 | -- | 2a |
| P1_DEST | 2 | $F2F7-$F2F8 | -- | 2d |
| BOOT_SV_A8 | 1 | $F2F9 | -- | 2d |
| BOOT_SV_SEC | 1 | $F2FA | -- | 2d |
| BDOS_DTA | 2 | $F2FB-$F2FC (or the alias of RDBLK_DST) | -- / RDBLK_DST | 2d |

**Plan A, with no new overlay.** Same table, except WRBLK_REQ, CNT, PREVCLUS, KEEPCNT and NEXTCLUS get their own
words at $F2DC-$F2E5. It uses 51 B.

**Free after Plan B:** $F2DC-$F2EB (16 B), $F2FD (1 B), $F300-$F303 (4 B), $F309-$F30C (4 B) and $F31D-$F322
(6 B), which is 31 B. With BDOS_DTA aliased, $F2FB-$F2FD opens up as well, which is 33 B. $F2FE-$F2FF stay
reserved.

- No word straddles an excluded byte: every word lies inside one span, and none touches $F304-$F308 or $F313-$F31C.
- Every word sits inside $F2C4-$F2FD.
- Nothing ends at $F2FF / $F300.

**How to write it.** Write the overlaid WRBLK names as `equ RDBLK_x` aliases, not literals, so that the pair
cannot drift. That is the FREAD idiom ([i:258](../disk/init.asm:258)). Each cell's own comment must carry a
machine-readable width, `(n B)`, for `make ram-map-check`.

## 4. What does not move, and the options

| cell | why it does not move here | option |
|---|---|---|
| FAT_FILESIZE (4) | `IF (FAT_FILESIZE - FAT_FIRSTCLUS - 2)` [k:2116](../disk/kernel.asm:2116), and the 6-byte ldir FIRSTCLUS -> COPY_CLUS at k:2112. FIRSTCLUS is excluded (persistent, as the SEQREAD tag at pe:88) | Move it together with FAT_FIRSTCLUS in the FCB commit, or keep it at $ECBB. The free $F2DC-$F2EB would hold both (6 B) if FIRSTCLUS ever becomes per-call |
| FREAD_LEFT (4) / FREAD_OFF (2) | Persistent across FOPEN_SEL_GETB hook calls (ASCII LOAD / MERGE). Today they are `equ RDBLK_REQ` / `equ RDBLK_BUFPOS` (i:258-259), so moving RDBLK would carry them along | **Make them literals: FREAD_LEFT $ED79, FREAD_OFF $ED81** (unchanged addresses). This also retires the stale "never collides with BASIC" justification at i:241-256, because the overlay is gone. They go to FCB #0 later. No code mixes the two names (xref: fatio-body and hd_* use FREAD_*; k47b2 and din_fill use RDBLK_*) |
| WRBLK_MULACC (4) | Inside WBUF (WBUF + 500) | Moves with WBUF in plan step (3) |
| BDOS_DTA | -- | It fits, so keep it. **Alternatively drop it**: read DOS_DTAPTR ($F23D) at the two readers d:799 and k:3093. That is a code change. WRBLK's running copy (k:4432) would then need a register or another cell, and test_bdosbasic.py:58 would have to change |
| The statement cells (GP_*, FLD_CUROFF, COPY_SRC/CLUS/LEFT, FILES_ENTIDX, DSV_*, FMT_RESULT, LRSET_JUST, DISK_FCB, about 46 B) | ABI / sysvars: excluded | The 31-33 B left over hold them only with their own per-statement overlays: COPY, GET/PUT, FIELD, FILES and SAVE are never live together. COPY alone is about 17 B and also needs DISK_FCB. Not analysed here |

**Registers or stack:**

- Nothing in the disk-only set *needs* them now.
- The candidates if room is short later are BOOT_SV_* (push across the bracket, only if SP balance is proven) and
  WRBLK_KEEPCNT / NEXTCLUS (the shrink loop calls fat_next_cluster, which clobbers A/BC/DE, so a push/pop is
  needed).
- P1_DEST must **not** go on the stack (inventory: page 1 is remapped, and SP may be in page 1).

## 5. Constraints the implementation must keep, and sites to re-check

**Adjacency and asserts.**

1. **FAT_B1 = FAT_B0 + 1.** Required by fnc_combine fpb:517-529 (`dec hl` + `rrd`, then `ld hl,(FAT_B0)`).
   There is no assert today. Add `IF FAT_B1 - FAT_B0 - 1` next to fnc_combine or in disk.asm.
2. **WRBLK_RECSEC = WRBLK_REC + 3.** COPY_STAMP is `equ WRBLK_REC` and is copy4-written (k:2110), so it spans 4 B.
   There is no assert today. Add `IF WRBLK_RECSEC - WRBLK_REC - 3`, or keep COPY_STAMP clear of anything else that
   is live in COPY.
3. **The overlay pairs.** Write them as aliases, `WRBLK_REQ equ RDBLK_REQ` and so on. They must be equal width (2
   B each).
4. **WRBLK_CURVALID / WRBLK_CURSEC stay unshared** until [D-WRBLK0STALE](../todo/open/D-WRBLK0STALE.md) is fixed.
   - The candidate fix is to move `xor a / ld (WRBLK_CURVALID),a` (k:4399-4400) ahead of the zero-count branch at
     k:4365. Its behaviour against the CF-3300 has not been measured.
   - Moving the cells also changes their **power-on value**. Today it is whatever $ED97 held; at $F2CA it is
     whatever the power-on clear left. The zerobas atlas rows show no write after boot, and **whether the power-on
     clear covers $F2CA is not determined**. That matters only for the first zero-count WRBLK after reset.
5. **Unchanged asserts.** k:2116 still holds because FIRSTCLUS and FILESIZE do not move. k:7711 (BDOS_WR*) is
   not touched. disk.asm:79 (FAT_SECPERCLUS above WBUF) is unaffected.
6. **FREAD literals** (section 4). They need their own `(4 B)` / `(2 B)` widths. Delete the
   `disk FREAD_LEFT/RDBLK_REQ disputed` line from [tools/ram-width-allow.txt](../tools/ram-width-allow.txt:28): the
   ratchet fails on a line that no longer matches anything.

**Code sites to re-check.**

7. **Every RDBLK site** (2b), and din_fill f:950-980 for the INPUT# subset (RECSIZE, CNT, BUFPOS, REC, RS).
8. **wrzer (k:4733-4775) and wrrnd_ext (k:9535-9560).** These are the only places where WRBLK and RDBLK run in
   one BDOS call. Confirm that no WRBLK-private cell is read after the k47b2_body call.
9. **hk_copy (k:2095-2180)** for COPY_STAMP, and **hkds_run / sv_load_error (k:493 / k:6226)** for DPSAVE_SP.
10. **P1_BLIT callers that take P1_DEST as a source address** (blit1 d:846): the cell must stay in page 3.
11. **Probes and tests:** tests/test_p1rdblk.py (pokes RDBLK_DST by symbol), test_bdosbasic.py (reads BDOS_DTA),
    test_wrblk_fsize.py (pokes WRBLK_RS), test_wrblk_cursor.py and test_wrblk_extend.py. All resolve addresses
    through the symbol file, so they follow the move, but re-run them. Re-check that no probe or tool uses literal
    addresses for these cells: I grepped `probes/`, `tools/` and `tests/` for the old addresses and found none.
12. **Stale prose** to hand to D-COPYSLOWCLEAN:
    - i:233-269 and the P1_BLIT comment at i:787 ("RDBLK_DST ($E776-$E777)").
    - init.asm:241-256 (the FREAD justification).
    - The "kernel cell" columns in copyslow_24b_cells.md.

**Gates to run** (in a worktree):

- Subject suites: test_p1rdblk, test_wrblk_*, test_bdosbasic, test_seqin, test_rand_*, test_getdpb.
- bdos-acceptance, bdos-cfhost-acceptance (CF-BIOS host: the unmeasured SP case), dossession, diskbasic, p1dta,
  p1multi, dskib, the frayd1 / SDSNAT1C corpus, and `make ram-map-check`.
- Main and sub ROMs should be byte-identical: no ABI cell moves.
