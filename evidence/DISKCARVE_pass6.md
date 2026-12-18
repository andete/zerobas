<!-- Copyright (c) 2026 Joost Yervante Damad. SPDX-License-Identifier: BSD-2-Clause -->
# D-DISKCARVE, the sixth pass (2026-12-18) -- room for D-COPYRUNWRITES in the $607B..$75A5 region

# command: python3 tools/disk_rom_map.py

The $75A5 pad had 51 B after D-DEVRECCOUNT; D-COPYRUNWRITES (evidence/copyruns/wrrun_parked.patch) needs ~79 B
there. As in pass 4, three read-only reviewers mapped one functional area each (file data paths; the Disk BASIC
side; init / console / FDC / FORMAT) for jobs the ROM does twice, and measured each change in a scratch copy.

## Applied
| step | change | $75A5 pad |
|---|---|---|
| A | fcb_rs: one record-size reader (WRBLK, RDBLK, device WRBLK); rr_rec: CR / EX from RR and +14 := 0 (RDRND / WRRND / WRZER and the device writes); WRBLK's next-sector step is frs_head; wrblk_shrink and frnd_locate divide with spc_div (div_hl_bc gone); din_fill's RR add is rr_add_bc (commit 3b99ef5ec) | 51 -> 79 |
| B | drv_pfx: one `X:` drive-prefix parser (fb_parse, ms_pard); skip_as: one `AS` parser (NAME, FIELD); fcb16_de / fs_copy: one FCB size store; conout_emit_e exits through dirioin_done; dxe_wrap entered past its push; RAMAD0..3 by word stores; fdc_seekrdy for the write path and Write Track | 79 -> 114 |

Other pads gained too (total in pads 201 -> about 290 B).

Checks: unit-test; bdos, wrblkalt, p1dta, seqmix, recbig, recauto, input, lof, loc, seqwmode, dout, copy, catcopy,
eofcas, asavechan, namecase, nameord, namspc, fldwidth, fldary, namegate, bsavevar, blds, bloadofs, nodev, dskio,
nodisk, dskfmt, fmtdos, wprotect, ctlout, strout, bufinctl, initslot, dossession and diskbasic acceptance.

## Measured, not applied
| candidate | B | why not |
|---|---|---|
| fat_mount's geometry cells from dpb_geo, dpb_fill reading the BPB in FAT_MBUF | 10 ($75A5) | six unit tests failed (test_getdpb among them): GETDPB can run when FAT_MBUF no longer holds the BPB |
| one root-entry iterator for SNEXT / FILES / COPY-wildcard (srch_nx) | 31 ($75A5 +22) | a bare FILES runs name_cmp per entry (~18 ms over a full root) and leaves DISK_FCB_NAME / FAT_NAMEPTR changed |
| APPEND's resume through ws_hl | 16 ($5183) | writes FAT_CURCLUS / FAT_CLUSSEC / WRBLK_RECSEC; differs on a corrupt short chain |
| msn_app's size through fs_copy | 9 ($5183) | +19 gets the size's byte 3 |
| hfr_add: one inter-slot frame-size pick | 8 | ~25 T-states more per channel-hook return (PRINT # per byte) |
| rdblk_getbyte through bl_sub_a | 8 ($46BA) | ~40 T-states more per byte read |
| calbak equ hkd_calbas; FRMQNT through hkd_num | 9, 8 | IY / interrupt state after the call change |
| fcb_recinc for the three "CR / EX := R + 1" | 5 | costs $75A5 3 B where it fits |
