<!-- Copyright (c) 2026 Joost Yervante Damad. SPDX-License-Identifier: BSD-2-Clause -->
# D-DISKCARVE, the fifth pass (2026-12-17) -- room in the $607B..$75A5 region

# command: python3 tools/disk_rom_map.py

The region that holds dev_wr and WRBLK had 0 B free after D-DEVPRNOUT. Two consumers wait there:
D-DEVRECCOUNT (a device write's CR / RR and WRBLK's record size, ~25 B) and D-COPYRUNWRITES
(evidence/copyruns/wrrun_parked.patch, ~79 B). This pass spends the fourth pass's measured reserve
(evidence/DISKCARVE_pass4.md) where it lands in that region.

## Applied (commits 17e731a3b, bc3750761, 40ad94a9f, and step 4)
| step | change | $75A5 pad |
|---|---|---|
| 1 | FILES and COPY's wildcard walk step the search cursor through fr_entry, as SNEXT does (srch_top / srch_entry / dsm_bump); df_entptr gone. Also $5C11 1 -> 20, $7FC0 +3 | 0 -> 19 |
| 2a | bios_in to the $50E0 pad, hkf_io to the $509F pad (scratch defragment, one rebuild per move) | 19 -> 33 |
| 2b | ft_blk: one FILTAB lookup for dbk_have, ms_blk, hkk_open_check ($5C11 20 -> 16) | 33 -> 37 |

| 3 | RDRND / WRRND on SEQREAD's positioner (srd_pos), WRRND's sector held (commit 40ad94a9f; evidence/WRRND_fdc.out: the CF-3300 holds it too). Frees 84 B below the FDC window | 37 |
| 4 | ms_bins (40 B) and bdd_retry (38 B) moved below the FDC window | 37 -> 113 |

The $7FC0 pad was over-counted until step 4: tools/disk_rom_map.py measured the zero run before $7FC0, which takes
in the 64 dead bytes of the FDC window ($7F80..$7FBF). Real figures: 13 B before step 3, 97 after (40ad94a9f's
message says 77 -> 161). A first step 4 moved four blocks (152 B) and the wall check refused the image (59 bytes in
the window); ms_pard and hk_errp went back. The map now measures that pad from $7F80: 16 B are left there.

Rejected on review: the defragment also moved bcs_old to the $77B8 pad. bcs_old lies inside br6_tmpl ..
br6_end, which is copied to page-3 RAM: the RAM copy's jump would have landed in the ROM. Put back.
The placer (tools/placer.py --plan) found +14 B net, none of it in this region; not applied.

Checks after each step: unit-test, diskbasic, bdos, dossession, copy (incl. the wildcard rows), filesnl,
filesbare, catcopy, eofcas, asavechan, diskascii, dosbasic, lstout, namecase, the FILES / FILES-wildcard /
KILL-wildcard probes, and a disk ejected when FILES asks for the second root sector: ERR 70 after the
first 16 names, as on the CF-3300.

## Left in the reserve
| candidate | B | region | why not yet |
|---|---|---|---|
| one root-directory walker for fat_find / fat_dir_create / fren_wild | ~103 | several | +28% steps on a full root's miss |
| hke_pr equ fmt_pr | 9 | $47D1..$4E4B | interrupts and $F237 differ |

## Spent since
D-DEVRECCOUNT took 62 B of the $75A5 pad (113 -> 51), not the ~25 B estimated: besides WRBLK's record size,
each of the four device writes moves the record fields its own way (evidence/DEVREC_fcb.out). D-COPYRUNWRITES
(~79 B) no longer fits there.
