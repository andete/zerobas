# D-DISKCARVE, the second re-read pass (2026-12-02) -- the candidate lists

Joost 2026-12-02 ("probably a few more fixes are going to need space in the disk rom" -> both steps, now): four
READ-ONLY reviewers re-read the disk ROM in slices; their reports, summarised here so the unapplied rows survive.
Every row was proposed from the source; each is re-checked against the code before it is applied, one at a time,
with a REAL rebuild (scratchpad/carve_apply.py). Status per row: APPLIED (with the bytes measured), SKIPPED (why),
or open. Region = the next `ds $XXXX - $` pin: freed bytes only help that region.

## Slice D -- basic/fat-prim-body.inc (all in the $75A5 region): ~56 B proposed
| # | site | change | B | status |
|---|---|---|---|---|
| 1 | ff_secloop / fdcr_secloop | shared `dir_ldm` helper (dirrem_z, rs_mbuf, FAT_MBUF, b=16) | 11 | APPLIED +11 (fdcr_full gone with it) |
| 2 | fat_alloc_cluster's start | `ld a,h / or l / jr nz,fac_next / inc hl` | 7 | APPLIED +7 |
| 3 | ff_entloop | name first (nc_ptr leaves HL = entry+11), then the attribute | 6 | APPLIED +6 |
| 4 | fat_write_fat_entry | FAT_PARITY -> push af / pop af | 5 | APPLIED +5 (D-FULLWRITE's room) |
| 5 | slot_rec | `ld de,-FAT_MBUF / add hl,de` inside; callers' `ld de,FAT_MBUF` dropped | 5 | APPLIED +5 |
| 6 | dir_stamp_date / fat_dir_patch | end with HL = entry+26 | 5 | APPLIED +5 (tests/test_img_flush.py's stub now keeps the exit HL) |
| 7 | fat_flush_data_sector's pad loop | count up, carry test | 4 | APPLIED +8 |
| 8 | frs_head | `ld de,-$0FF6 / add hl,de / ret c` | 3 | APPLIED +3 |
| 9 | dc_fail | 69, inc for 2, dec for 0 | 2 | APPLIED +2 |
| 10 | fac_claim | drop `ret c / or a` (fat_write_fat_entry's exits end `or a`) | 2 | APPLIED +2 |
| 11 | ffds_alloc | FWR_CLUS kept on the stack | 2 | APPLIED +2 |
| 12 | fat_mount_bad | move it so `jp nz` -> `jr nz` | 1 | SKIPPED for now (a move for 1 B) |
| 13 | `jp nc, fm_keep` | `jr` (the "does not reach" comment was stale) | 1 | APPLIED +1 |
| 14 | fwe_b's `or a` | Cy already 0 | 1 | APPLIED +1 |
| 15 | il_kept `set 0,(hl)` -> `inc (hl)` | needs bit 0 clear | 1 | SKIPPED (il_kept may be reached with the image valid) |

## Slice B -- disk/kernel.asm to the fat-prim include: ~80 B proposed
| # | site | change | B | region | status |
|---|---|---|---|---|---|
| 1 | hcc_entry | `call` a label on wrblk_fcbstate's identical 13-byte run | 10 | $5C11 | open |
| 2 | wpe_adv loop | reuse wpe_walk (`ld b,h / ld c,l / jr wpe_walk`) | 9 | $75A5 | SKIPPED: tests/test_img_flush.py's later fat_mount runs away with it, passes without it (the exit's BC / DE matter to some path; not traced) |
| 3 | `jp k_4E4B` / `k_4EDE` / `k_5FE5` / `k_607B` | `ret` at the pin (they all end at the shared `ret`) | 8 | 2 each | open |
| 4 | hkf_raise / hdg_raise | `jp` to fat.asm dsl_bcheck's identical `ld ix,raise_error / jp calbak` | 8 | $53A7, $5E10 | open |
| 5 | hsy_err | `jp dwr_raise_a` (a label on dwr's `ld (DISKOP_ERR),a`) | 7 | $5FE5 | open |
| 6 | curdrv / seldsk_drv veneers | inline / retarget | 7 | $55E6 | open |
| 7 | setdta_cache | inline `ld (DOS_DTAPTR),de / ret` | 5 | $5552 | open |
| 8 | wshrink freeloop tail | `jr` to atlast's identical 3 lines | 4 | $75A5 | APPLIED +4 |
| 9..19 | small: dwr_raise_a reuse, hfa_nf, dout_row trampoline, k_55FF inline, dwf_ch `add a,l`, pops tail, two `or a`, `jp c,dwr_fail` -> jr, k_5465 jr | | ~22 | various | open |
| 13 | `jr layout_rebuild` to the next instruction | delete | 2 | $75A5 | APPLIED +2 |

## Slice C -- disk/kernel.asm after the include: ~64 B proposed
| # | site | change | B | region | status |
|---|---|---|---|---|---|
| 1 | fmt_dlg | one print of `dsl_text_2 + 1` (the same byte stream) | 6 | $75A5 | APPLIED +6 |
| 2 | cinl_ctl | restructure the ^C tests | 6 | $75A5 | SKIPPED (D-CTLOUTPUT's ^C hook is there) |
| 3 | dskfmt_body | `ld (ix+FMT_BUF+8),a` | 4 | $75A5 | open |
| 4 | hk_dpload tails | `db $01` skips | 3 | $75A5 | APPLIED +3 |
| 5 | cinl_echo | `jr` to a ce_out label | 2 | $75A5 | APPLIED +2 |
| 6 | hoc_loop | `add a,low FCH_MODES` (+ a page assert) | 2 | $75A5 | APPLIED +2 |
| 7 | hkn_err / hkn_io | reorder, drop a `jr` | 2 | $75A5 | APPLIED +2 |
| 8 | hk_copy | drop push / pop af around hkc_swap | 2 | $75A5 | open |
| 9 | df_nextent | `inc (hl)` | 2 | $75A5 | APPLIED +2 |
| 10, 11 | dskfmt_body / fmt_track | small | 2 | $75A5 | open (#11 is FORMAT setup: careful) |
| 12 | mnt_if | `jp z` -> `jr z` to the final `jp fat_mount` | 1 | $75A5 | APPLIED +1 |
| 13 | wfk_cache / k47b2_walked | share the +28..+31 stores | 10 | $77B8 | open |
| 14..16, 21 | k47b2_seek tail; `jp k_75A5` / `k_77B8` / `k_782B` -> `ret` | | 8 | $77B8, $782B | open |
| 17 | ds_none | move it, 5 `jp` -> `jr` | 5 | $7F7C | open |
| 18..20 | the `k_*: ret` stubs into the shared list; k_47B2 veneer; getalloc tail | | 9 | various | open |

## Slice A -- init / driver / fat / runtime / pageenv: ~103 B proposed
| # | site | change | B | region | status |
|---|---|---|---|---|---|
| 1 | cinl_key | delete; callers `call innoe_body` (same DI / CHGET / EI; B no longer the key) | 14 | $7F7C | open |
| 2 | dskio's page-1 arm | push / pop the destination, `ex de,hl` (P1_BLIT leaves DE + 512) | 11 | $436C | open |
| 3 | br_mainin_tmpl | rrca x2, push / pop af, reorder -- A RAM TEMPLATE: every BR* / WA_SEG / BC_* RAM address after it moves 11 B | 11 | $7F7C | open -- its own slice, ram-map-check + FULL |
| 4 | fopen_fill_body + wzp_seed | a shared `ix_cache` | 9 | $4E4B | open |
| 5..7 | set_ramad | `ld (RAMAD0),hl` x2; push / pop af gate; EXPTBL index | 8 | $41EF | open |
| 8 | dpb_fill's popcount | a shorter loop | 5 | $4E4B | APPLIED +6 (D-FULLWRITE (3)'s room) |
| 9 | rdblk_getbyte's 32-bit decrement | `dec (hl)` loop | 5 | $46BA | open |
| 10 | dsl_bcheck | `jp hdg_raise` | 4 | $46BA | open |
| 11 | hdl_direct | `ld hl,-511 / add hl,bc` | 4 | $7F7C | open |
| 12..21 | bdos_open veneer, f0_fill, wzp_grow inline, dpb_fill / fopen DE loads, fat_dir_start, hkn_stamp, hk_ochk, dta_put, rnd_loc | | ~20 | various | open |

## Spent (2026-12-02): D-FULLWRITE's wrblk_fits
The rows above marked "D-FULLWRITE's room" and after (D 4-7, B 8, C 4-7: +36 B, the $75A5 pad 37 -> 73 B) paid for
wrblk_fits (disk/kernel.asm) and its call (72 B); the pad is 1 B after it. wrblk_full answers HL 0 now (+3 B, the
$46E6 pad 5 -> 2). scripts: scratchpad/carve_fw1.py .. carve_fw4.py@75c35e018, scratchpad/fullwrite_edit.py.

## Spent (2026-12-02): D-FULLWRITE (3)'s frl_fits
A second read-only reviewer pass over the $4C29..$4E4B and $46C8..$46E6 regions; applied (scratchpad/carve_fw5.py,
scratchpad/putfit_edit.py): dpb_fill's shift loop (+6) and sector-size word (+2); fopen_fill_body's record count as
(size + 127) >> 7 (+12); hr_rdmain moved to the $4EDE pad (frees 6 before $46E6). Spent on frl_fits (16 B) and its
two calls (4 + 4). Left there, not applied: dpb_fill's word-store helper (6), lsec_chs's second DSK_MEDIA load (3),
fr_entry's bound against FAT_FIRSTDATA (2), frl_ext's link setup (1), fopen_fill_body's date copy by ldi (1).
