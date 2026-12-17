<!-- Copyright (c) 2026 Joost Yervante Damad. SPDX-License-Identifier: BSD-2-Clause -->
# D-DISKCARVE, the fifth pass (2026-12-17) -- room in the $607B..$75A5 region

# command: python3 tools/disk_rom_map.py

The region that holds dev_wr and WRBLK had 0 B free after D-DEVPRNOUT. Two consumers wait there:
D-DEVRECCOUNT (a device write's CR / RR and WRBLK's record size, ~25 B) and D-COPYRUNWRITES
(evidence/copyruns/wrrun_parked.patch, ~79 B). This pass spends the fourth pass's measured reserve
(evidence/DISKCARVE_pass4.md) where it lands in that region.

## Applied (commits 17e731a3b, bc3750761)
| step | change | $75A5 pad |
|---|---|---|
| 1 | FILES and COPY's wildcard walk step the search cursor through fr_entry, as SNEXT does (srch_top / srch_entry / dsm_bump); df_entptr gone. Also $5C11 1 -> 20, $7FC0 +3 | 0 -> 19 |
| 2a | bios_in to the $50E0 pad, hkf_io to the $509F pad (scratch defragment, one rebuild per move) | 19 -> 33 |
| 2b | ft_blk: one FILTAB lookup for dbk_have, ms_blk, hkk_open_check ($5C11 20 -> 16) | 33 -> 37 |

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
| RDRND / WRRND through SEQREAD's positioner (srd_pos) | ~103 | $607B..$75A5 | changes behaviour (a WRRND inside the chain holds its sector until FCLOSE; FCB +15 0); settle by counting the CF-3300's FDC writes |
| all WRRND through WRBLK | ~55 | the same | the same question |
| one root-directory walker for fat_find / fat_dir_create / fren_wild | ~103 | several | +28% steps on a full root's miss |
| hke_pr equ fmt_pr | 9 | $47D1..$4E4B | interrupts and $F237 differ |
