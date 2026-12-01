# D-COPYSLOW S6e / step 2 B3 -- RAM homes for the now per-call FWR_* / DIRSEC-DIROFF / FREAD_* cells (overlay sweep)

I read our own source only (HEAD `ca695c704`, after S6d). I did not build, run an emulator or read any ROM.
Addresses are from build/disk.sym (built 08:59 today, before S6c / S6d). S6c / S6d moved no equate, so the
addresses still hold. Line numbers are current. The method is [copyslow_overlay_plan.md](copyslow_overlay_plan.md):
two cells conflict when some call path holds live values in both at once, callees included.
k = [disk/kernel.asm](../disk/kernel.asm), d = driver.asm, f = fat.asm, rt = runtime.asm, i = init.asm,
fpb = [basic/fat-prim-body.inc](../basic/fat-prim-body.inc), fio = fatio-body.inc, fiow = fatiow-body.inc,
fits = fatfits-body.inc.

## 0. Answer first

- **All three groups are now per call.** No value is carried from one hook call or BDOS call to a later one
  (section 1).
- **FAT_DEFER's SAVE ,A hold does not need FWR_*.** frl_flush (k:381-386) reads only FAT_DEFER and writes the
  held FAT sector. Every crossing reloads FWR_CLUS / FIRST / SECIDX from FCB #0 (dout_write k:2840-2849) and
  stores them back (dwr_keep k:2877-2896).
- **🔴 A NEW CONSTRAINT: FWR_DIRSEC / DIROFF are live across din_fill in OPEN FOR INPUT.** The path is
  hk_finp f:665 -> hk_openfind -> ff_name -> slot_rec (W fpb:376-378). Then din_open f:668 -> din_peek ->
  din_fill, which writes RDBLK_RECSIZE (f:969), RDBLK_BUFPOS (k:8295 / 8302) and RDBLK_CNT (k:8341). Then
  hfm_ok k:2522 -> dout_dirpos reads DIRSEC / DIROFF (k:2489-2490). The same pair is also live from ff_name
  to f0_fill (rt:999) in LOAD / BLOAD / ASCII LOAD, across fat_io_find's FREAD_* writes (fio:43-49).
  So:
  - DIRSEC / DIROFF may not share with RECSIZE, CNT, BUFPOS or FREAD_*.
  - The rest of the FWR block may share with any RDBLK cell.
- **Placement (recommended):**
  - The FWR block plus DIRSEC / DIROFF (15 B) go onto the RDBLK block ($F2CD-$F2DB, 15 B). The RDBLK cells
    are reordered inside it.
  - FREAD_* (6 B) go into the free $F2E6-$F2EB. That needs no overlay.
  - $F303 (1 B) is then the only free byte left. Alternative B (section 2) keeps $F2E6-$F2EB free instead.
- **🔴 `make ram-map-check` constrains the layout.** Aliased names at one address must agree on their width,
  and a width that runs past the next name is demoted to "overruns" (tools/ram_map.py:470-476, :501). The
  allow-list may never grow. Two cells therefore need an explicit `$LO..$HI` range, the only form that wins
  a dispute and is never demoted (ram_map.py:239, :470, :501). The FWR and RDBLK widths cannot form the same
  partition (2,2,1,2,4,2,2 against 2,2,2,2,2,2,3), so two ranges is the minimum.

## 1. Per call: every reader and writer, by entry

**FWR block = BDOS_WR* $ED54-$ED5E (11 B, wr_reset fills it as one run, assert k:7735), plus DIRSEC / DIROFF
$ED5F-$ED62.** The only referencing files are disk/*.asm and the bodies above. Main, sub, sub2 and
basic-resident-abi.inc reference none of them (grep). In each row below, the first access in the call is a
write.

| entry (call) | seeds | readers in the same call |
|---|---|---|
| BDOS CREATE bdos_create_body k:1678 | fat_dir_create -> slot_rec (DIR) | fmake_fcb_fill k:8080 |
| BDOS CLOSE close_read k:2338 (d:1012) | cr_chkdir k:7688 -> cr_dir -> wfs_geom k:3084 (DIR), cr_copy1 k:1721, cr_copy2 to_wrbytes k:1900 | close_read k:2349, fat_dir_update fpb:1246-1265 |
| BDOS SEQWRITE wrseq_body f:80 (tab k:1327) | wrblk_fcbstate k:9206, swr_pos d:938-940, bsw_first k:9243, swr_grow k:1760 | bsw_* k:9223-9271, ffds fpb:1071-1134, wrseq_wr_writeback rt:801, fcb_size_keep rt:741 |
| BDOS WRBLK wrblk_body (tab k:1375, k_47BE f:400, wrzer k:4788, wrrnd_ext k:9639) | wfs_geom (DIR), wrblk_set_wrfirst f:330, wrblk_size_max / to_wrbytes k:4950-4965 (on every exit to fcb_size_keep: k:4498, k:4515-4530) | wrblk_fcb_keep k:8216 -> fcb_size_keep |
| BDOS RDRND / WRRND rrnd_pos_hl k:9495 | fat_find (DIR, a dead write) | -- |
| COPY hkc_differ k:2136-2204 | fat_find, fat_dir_create, wr_reset k:2153 | hkc_n / nb / fl / fin |
| OPEN FOR OUTPUT / APPEND / INPUT | hk_openfind f:57 -> ff_name (DIR); hfa_divd k:2748, hfa_clus k:2763 | dout_dirpos k:2522, dout_secread k:2918 |
| PRINT# / PUT / CLOSE hk_chclose k:3037, SAVE ,A hk_chout_e / hk_chclose_e k:2647-2700 | dout_write k:2844-2870 from the FCB; hcc_entry k:3054-3058 from +25 / +26 | ffds, dwr_keep, close_size_upd rt:733 |
| SAVE ,A open hk_asav k:2618 | fat_io_create -> wr_reset + slot_rec | f0_fill -> dout_dirpos rt:999 |
| tokenised SAVE / BSAVE (disk_write_begin sv-diskwr:35) | fat_io_create; fat_fits re-zeroes CLUS / FIRST after its count (fits:28-32) | fat_io_putbyte fiow:58-88, sdw_end k:7748 |
| DSKF hk_dskf k:5566 | fat_count_upto fpb:972-974 (CLUS / FIRST used as count scratch) | fcf_* fpb:976-1055, fat_wclus_x15 k:6040 |
| NAME hkn_a k:6584-6604, KILL fat_delete | ff_name (DIR); new_taken d:233-235 | hkn_stamp d:712-721, fdl_marked fat-delete:42-47 |

- **SAVE ,A (S6d).** hco_byte (k:2655-2660) no longer touches FWR_*. dout_write (k:2840) reloads them on
  every crossing.
- **No cross-call survivor is left.** FAT_FATSEC / FAT_DEFER / FAT_ALLOCHINT carry the hold, as before (fcb0
  plan, correction 3).
- **Stale prose.** basic/sysvars.inc:3539-3540 says DSKI$ / DSKO$ use "sector FWR_DIRSEC". The disk ROM's
  DSKI$ / DSKO$ code (k:1040-1090) reads none. It is prose only.

**FREAD_LEFT $ED79 (4) / FREAD_OFF $ED81 (2)**, literals at i:258-259.

- **Writer:** fat_io_find fio:37-49 only. Its callers are hk_dpbload k:866, hk_aopen k:3793 and hk_dpload
  k:6340.
- **Readers:** fat_io_getbyte fio:69-99 (BLOAD k:870-902, LOAD's marker k:6358), hdl_direct / hd_rest /
  hd_full rt:622-665, and hd_last / hd_end / hdl_walk / hw_* k:7129-7217. All of them run inside hk_dpload
  or hk_dpbload, one call each.
- **hk_aopen** writes them and never reads them: since S6c it reads through din (k:3796-3798, a0_getb
  k:8037). An ASCII file met by LOAD goes back to main, which re-opens it through hk_aopen.
- **Result:** per call, inside LOAD and BLOAD only.

## 2. Free RAM and the placement

Today's occupancy of $F2C4-$F322, from disk.sym and [ram-atlas.md](../docs/ram-atlas.md:410):

| span | cells |
|---|---|
| $F2C4-$F2CC | WRBLK_REC / RECSEC / RS / CURVALID / CURSEC |
| $F2CD-$F2DB | RDBLK block: REQ, RECSIZE, DONE, CNT, BUFPOS, DST, RRSTART(3) |
| $F2DC-$F2E5 | WRBLK private: REQ, CNT, PREVCLUS, KEEPCNT, NEXTCLUS |
| **$F2E6-$F2EB** | **free** (6 B, atlas: no zerobas writer, ram-atlas.md:424) |
| $F2EC-$F2F6 | the FAT group |
| $F2F7-$F2FF | P1_DEST, BOOT_SV_*, BDOS_DTA, RECIDX, SRCHIDX |
| $F300-$F302 | FAT_CURCLUS / CLUSSEC |
| **$F303** | **free** (1 B) |
| $F304-$F308 | MSXDOS.SYS (D:R) |
| $F309-$F30C | BYTESLEFT |
| $F30D-$F30E | date config (rt:543-567) |
| $F30F-$F312 | written by I / H, undeclared (not used here) |
| $F313-$F31C | FDC / DSK_STAMP |
| $F31D-$F322 | FIRSTCLUS / FILESIZE |

21 B need homes and 7 B are free, so 14 B must overlay.

**Which hosts can take FWR_*:**

- Excluded: WRBLK private (WRBLK writes WRBYTES / WRFIRST / DIR), the FAT group (ffds drives the FAT
  engine), P1_DEST / BOOT_SV (DSKIO, the boot bracket), BDOS_DTA (WRBLK) and RECIDX (WRRND -> wrrnd_ext ->
  wrblk_body).
- **The RDBLK block qualifies.** Its writers are only k47b2_body (k:5080-5196, rdblk_rs d:870-882, dta_put
  d:455-471, dta_put_cnt k:6051) and din_fill f:969 -> k47b2_seek (k:8281-8366). srd_pos k:8428 (SEQREAD)
  also reaches k47b2_at.
- None of those reaches an FWR reference (the label xref in section 1).
- No FWR-live window calls them:
  - COPY, SAVE, PRINT#, CLOSE, APPEND, DSKF, NAME and KILL call no din / k47b2.
  - WRBLK and SEQWRITE use wrblk_seek / ci_cache, not k47b2_at.
  - wrzer (k:4780-4815) calls k47b2_body only after its last wrblk_body. Only wrrnd_ok / rrnd_finish follow,
    and they read no FWR cell.
- The one live crossing is section 0's: DIR across din_fill. That fixes DIR onto cells din_fill never
  writes: DONE, DST, REQ or RRSTART.

**Recommended layout (Plan A).** The FWR block order is unchanged, so k:7735 still holds.

| addr | RDBLK cell | FWR cell | width rule for ram_map |
|---|---|---|---|
| $F2CD-$F2CE | RDBLK_RECSIZE | BDOS_WRCLUS | both (word) |
| $F2CF-$F2D0 | RDBLK_CNT | BDOS_WRFIRST | both (word) |
| $F2D1 | RDBLK_RRSTART ($F2D1..$F2D3) | BDOS_WRSECIDX (1 B) | **range on RRSTART** |
| $F2D2-$F2D3 | (in RRSTART) | BDOS_WRBUFLEN (word) | word, next start $F2D4 |
| $F2D4-$F2D5 | RDBLK_BUFPOS (word) | BDOS_WRBYTES ($F2D4..$F2D7) | **range on WRBYTES** |
| $F2D6-$F2D7 | RDBLK_REQ (word) | (in WRBYTES) | word |
| $F2D8-$F2D9 | RDBLK_DONE | BDOS_DIRSEC | both (word) |
| $F2DA-$F2DB | RDBLK_DST | BDOS_DIROFF | both (word) |
| $F2E6-$F2E9 | -- | FREAD_LEFT (4-byte LE) | free |
| $F2EA-$F2EB | -- | FREAD_OFF (word) | free |

**Why each sharing is safe:**

- CLUS / FIRST / SECIDX / BUFLEN / BYTES share din-written cells (RECSIZE, CNT, BUFPOS). That is safe because
  no FWR-block-live window contains din_fill or k47b2: the block is live only in writers, which never read
  through din.
- DIRSEC / DIROFF sit on DONE / DST, which are written only inside k47b2_body (k:5094, k:5112 / 5169, dp_done
  d:471). k47b2_body never calls fat_find / slot_rec, and nothing reads DIR after it in wrzer.
- Every cell in the table is written before it is read within its call (section 1; copyslow_overlay_plan.md
  2b for RDBLK). So no reset value is lost.

**Alternative B (keeps $F2E6-$F2EB free).**

- FREAD_OFF `equ WRBLK_PREVCLUS` ($F2E0, word = word), and FREAD_LEFT at $F2E2 with the range
  ($F2E2..$F2E5) over KEEPCNT / NEXTCLUS.
- Why it is safe:
  - wrblk_body is reached only from BDOS: tab k:1375, k_47BE f:400, wrzer k:4788 and wrrnd_ext k:9639. No
    hook calls k_47BE (grep of basic/, sub/).
  - FREAD lives only inside hk_dpload / hk_dpbload, which call no BDOS body.
- Cost: one more range and one more overlay proof.

**Never:**

- FREAD onto DIRSEC / DIROFF: live across fat_io_find (section 0).
- DIR onto RECSIZE / CNT / BUFPOS (hk_finp).
- The optional BDOS_DTA = RDBLK_DST alias of the overlay plan: DIROFF and BDOS_DTA are co-live in WRBLK.
  This layout forecloses that option.

**How to write it (equates only):**

- Write the overlaid names as aliases (`BDOS_WRCLUS equ RDBLK_RECSIZE`, `BDOS_WRFIRST equ RDBLK_CNT`,
  `BDOS_WRSECIDX equ RDBLK_RRSTART`, `BDOS_WRBUFLEN equ RDBLK_RRSTART + 1`, `BDOS_WRBYTES equ RDBLK_BUFPOS`,
  `BDOS_DIRSEC equ RDBLK_DONE`, `BDOS_DIROFF equ RDBLK_DST`). The FWR_* aliases stay as they are.
- `IF` asserts, each erroring when nonzero:
  1. k:7735, unchanged: the 11 B run.
  2. `RDBLK_REQ - RDBLK_BUFPOS - 2`: WRBYTES' upper word is REQ, so the range really covers both.
  3. `RDBLK_BUFPOS - RDBLK_RRSTART - 3`: the block stays packed.
  4. `RDBLK_DST + 2 - WRBLK_REQ`: the block ends where the WRBLK private block starts.
  5. `FREAD_LEFT - WRBLK_NEXTCLUS - 2` and `FAT_PARITY - FREAD_OFF - 2`: FREAD exactly fills the free hole.
  6. Comment it next to (2): DIRSEC / DIROFF must alias DONE / DST, never RECSIZE / CNT / BUFPOS (hk_finp).
- **Range comments.** RANGE.search takes the FIRST `$xxxx..$xxxx` in the comment and requires lo == the
  address (ram_map.py:239). Delete the stale `$E76C..$E76F` from FREAD_LEFT's comment (i:259-260), and put no
  other range ahead of the cell's own.
- Rewrite the stale "ALIASED ONTO THE RDBLK SCRATCH" block (i:237-257).

## 3. Hazards between the phases of one call

- **INIT / boot stack.** INIT enters with SP $F2EC ([initstate.out](initstate.out):1). BASENT re-enters with
  `ld sp,$F2EC` (k:3740), so that stack grows down into the new cells.
  - None of them is live in INIT or before H.RUNC: INIT runs fat_mount / getdpb and no find, create, write or
    load.
  - The atlas shows zerobas writing $F2DA-$F2DF only at boot (b:S / b:R, ram-atlas.md:418-421) and nothing
    at $F2E2-$F2EB at any moment (:424). Per-call cells need no boot value.
  - The cells are live only under BASIC statements (H.RUNC / BASIC stack $F048-$F09F, as given) or under
    BDOS. They are no more exposed than the RDBLK / WRBLK cells already there.
- **Interrupts.** int_h_hiram (rt:366-494) references none of these cells. Under BASIC, htimi_guard skips
  main's timer work while page 1 is not main (k:2404), so a user H.TIMI does not run inside a disk hook.
- **MSX-DOS.** MSXDOS.SYS writes only $F304-$F308 in $F2B8-$F30C (atlas D:R, ram-atlas.md:438-440). In
  $F2C4-$F2FF the D columns show only D:D (the disk ROM).
- **The $F37D door and traps.** A BASIC program reaches BDOS only between statements. ON-traps fire at
  statement boundaries, so no hook call is ever nested inside another.
- **BLOAD to a target in $F2xx** would overwrite FREAD / FAT cells mid-load. That is a user error and was
  true before as well.
- **The DOS boot bracket (BOOT_SV, foreign code at $C01E).** None of the new cells is read across it.

## 4. Not determined

- **H.RUNC's SP on a non-zerobas BIOS host** (bdos-cfhost), as in the overlay plan. If that stack reaches
  below $F2EC while LOAD or BLOAD runs (AUTOEXEC.BAS), FREAD and the RDBLK / FWR cells sit under it.
- **ram_map.py was not run.** The two-range reading (a range wins at its address and is not demoted; its
  tenants still need their own widths) comes from reading :239 / :470-476 / :501 / :556-563.
- **The INIT moment.** The atlas shows no I-moment zerobas write in $F2C4-$F2EB, although INIT starts at SP
  $F2EC. This is not reconciled.
- **Re-entrancy under MSX-DOS.** A TSR's H.TIMI or a DISKVE / abort handler could issue a file BDOS call in
  the middle of a call. The overlay widens what such a call would clobber; it already breaks every per-call
  cell today.
- **What Ctrl-STOP leaves armed** (FAT_DEFER bit 2) during SAVE ,A / MERGE. That is pre-existing and does not
  involve FWR_*.
- **Gates to run:** ram-map-check, diskrom-abi-check, walls, then the subject sets of S6c / S6d plus test_p1rdblk,
  test_rdblk_*, test_input (din), test_fat_dir_create, test_wrseq_position, test_seqin, test_rand_straddle,
  test_hk_auto_name, test_wrblk_*, bdos, bdos-cfhost, bdosf37d, dossession, seqwmode, p1dta, p1multi.
