# D-DISKCARVE, the third re-read pass (2026-12-16) -- room for D-FCBDEVNAMES

Joost 2026-12-16 ("go ahead with carving room for D-FCBDEVNAMES"): the device names in the FCB calls need
an estimated 180-200 B in the disk ROM, where the pads held 164 B, the largest usable run under 30 B. Four
READ-ONLY reviewers re-read the disk ROM in slices; their rows are summarised here so the unapplied ones
survive. Each row was re-checked against the source, then applied alone with a REAL rebuild
(evidence/carve_apply.py@75c35e018: the edit is kept only when the image builds and a pad grows). Region = the next
`ds $XXXX - $` pin: freed bytes only help that region.

Result: 118 B, the pads 164 -> 282 B (`python3 tools/disk_rom_map.py`): $7FC0 76 (64 of it the FDC window),
$75A5 35, $5FE5 24, $4E4B 21, $5C11 18, $53A7 17, the rest in pads under 16 B.

## Slice A -- init, pageenv, driver, fat: 24 B applied
| # | site | change | B | status |
|---|---|---|---|---|
| 1 | fat.asm fdc_xfer / fdc_lostwin | lost-window retry inlined after `ld b,a`; WP arm `xor a / jr fwn_e`; one exit | 14 | APPLIED $4E4B |
| 2 | fat.asm fx_chk | inlined into fopen_fill_body (its one caller) | 4 | APPLIED |
| 3 | fat.asm FOPEN date / time | one ldi2 pair through push hl / push ix | 2 | APPLIED |
| 4 | fat.asm fbp_baddrv | `jr fbf_raise` onto fbf_bad's `jp hk_err_exit` | 1 | APPLIED |
| 5 | fat.asm rnd_parse | DE first; one `jp hdg_raise` for 13 and 6 | 2 | APPLIED |
| 6 | init.asm EXPTBL index | `add a,low EXPTBL` (the table does not cross a page) | 1 | APPLIED |
| 7 | pageenv ldi | changes BC on exit | ~2 | open (medium) |

## Slice B -- fat-prim-body.inc, kernel, kernel-console, kernel-date: 44 B applied
| # | site | change | B | status |
|---|---|---|---|---|
| 1 | console ms_lset tail | LSET / RSET share one blank loop (mls_bl); same write order | 12 | APPLIED $53A7 |
| 2 | date hkc_fin | `call fdir_wrback` (same registers as write_sector) | 7 | APPLIED $5C11 |
| 3 | kernel write_sector | `jp fatprim_write_sector` (the label keeps its own address: tests trap it) | 5 | APPLIED $4FB8 |
| 4 | date hkc_n | `sbc / add` keeps HL = left | 5 | APPLIED |
| 5 | date `jp c,hkc_io` x3 | `jr c,hkc_iojp` onto the one kept | 3 | APPLIED |
| 6 | fat-prim fm_div | `ld b,0` dropped: the djnz left B = 0 | 2 | APPLIED |
| 7 | fat-prim ffds | HL = FWR_CLUS on both ways into ffds_alloc | 2 | APPLIED |
| 8 | console login_body | `ld b,0` dropped (B = 0 on both ways) | 2 | APPLIED |
| 9 | kernel mpd_scan | shared pops, `ret z` | 2 | APPLIED $504E |
| 10 | fat-prim il_bad | `jr nz` onto a taken `jr nz,fat_mount_bad` | 1 | APPLIED |
| 11 | console msn_nowild | one `jp z,fbf_bad` | 1 | APPLIED |
| 12 | kernel ms_loc | `db $01` over ms_lof's load (BC dead) | 1 | APPLIED |
| 13 | console field overflow | `jr c,hdg_raise` (reach only after #1) | 1 | APPLIED |
| 14 | fat-prim frs_head | `sbc hl,de` + clus_sec_m2 entry | 1 | open (both IF arms to check) |
| 14b | fat-prim frs_head | drop `ld a,(FAT_CLUSSEC)` | 3 | open: tests/test_fat_read_file_sector.py's fat_advance mocks must return A = 0 |

## Slice C -- chanout, chanrand, basent, wrblk, rdblk, hooks: 24 B applied
| # | site | change | B | status |
|---|---|---|---|---|
| 1 | basent fcb_size_keep | `jp copy4` (BC / DE / F dead at both callers) | 5 | APPLIED $5FE5 |
| 2 | wrblk | `ld de,(WRBLK_RS)` dropped: wrblk_huge keeps DE | 4 | APPLIED $75A5 |
| 3 | rdblk dsb_named | A kept in H, not on the stack | 3 | APPLIED |
| 4 | chanrand SDATE / GDATE | shared yr_len | 3 | APPLIED $5E10 |
| 5 | chanout / chanrand | shared rlen_cell | net 3 | open |
| 6 | basent | `jr nz,hsy_syn` x2 | 2 | APPLIED |
| 7 | basent basent_body | one `ld h,'B'` | 2 | APPLIED |
| 8 | basent bld_lp | `jr c,bld_end` onto the closing jp | 1 | APPLIED |
| 9 | rdblk k47b2_ok | `db $01` (k47b2_return sets BC) | 1 | APPLIED |
| 10 | chanout dop_link | three `inc hl` from st_de's HL | 1 | APPLIED |
| 11 | chanout wrblk_fcbstate | `or a` dropped: hl_x32 of an index < 16 cannot carry | 1 | APPLIED |
| 12 | chanrand dbuf_drop | through A (AF dead at every caller) | 1 | APPLIED |

## Slice D -- filecmd, dskfmt, errtext, binio, dirsearch, runtime: 26 B applied
| # | site | change | B | status |
|---|---|---|---|---|
| 1 | dskfmt cc_erase / runtime cinl_bsp | one cinl_erase1 (fmt_pr's CF = 0 ends the ^U loop) | net 7 | APPLIED |
| 2 | errtext mpd_no | the jump goes to fbp_baddrv (the same body) | 5 | APPLIED $77B8 |
| 3 | binio bsv_go | BSV_ARG := 0 through DE | 3 | APPLIED |
| 4 | filecmd hkn decode | `cp 2` and the flags | 2 | open (low-medium: remaps the codes) |
| 5 | errtext dir_index | `sub c` on the low byte (HL dead) | 2 | APPLIED |
| 6 | filecmd hkn_open | `db $01` over hkn_exists's load | 1 | APPLIED |
| 7 | filecmd | `jr hkc_done` | 1 | APPLIED |
| 8 | runtime ms_blk | one `jp hk_err_exit` | 1 | APPLIED |
| 9 | dirsearch wrrnd_ext | A back from L, not the stack | 1 | APPLIED |
| 10 | runtime frl_cache | `call set_c28` with HL = 0 | 1 | APPLIED |
| 11 | runtime conin_line_body | max and count in one word store | 1 | APPLIED |
| 12 | runtime ce_col | cec_dec falls through cec_inc (-2 +1) | 1 | APPLIED |
| 13 | runtime cec_done | `jp dbf_out` | 1 | APPLIED |
| 14 | runtime dirioin_done | `jp dbf_out` | 1 | APPLIED |

Also `tools/ngram_sweep.py --dirs disk` (the main ROM's repeated-sequence sweep over the disk sources): only
2-4 B candidates, none taken.
