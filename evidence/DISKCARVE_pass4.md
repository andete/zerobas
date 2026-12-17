<!-- Copyright (c) 2026 Joost Yervante Damad. SPDX-License-Identifier: BSD-2-Clause -->
# D-DISKCARVE, the fourth pass (2026-12-17) -- room for D-FCBDEVNAMES's CON read

# command: python3 tools/disk_rom_map.py

Joost 2026-12-17: "do another carve pass first", then "a higher level view might help: look at what code
does at a higher level, find possible synergies, and then dive down again in the assembly". Three
read-only reviewers mapped one functional area each (file data paths; names / directory / errors;
console / date / format / init) for features that do the same job twice, and measured each change
in a scratch copy. Pads (5 B or more, excluding the FDC window) went from 161 B to about 340 B.

## Applied (commits 70faa8eb1 .. 6f3ff31e0)
| step | change | B |
|---|---|---|
| 1 | bdos_tab: one word per function, indexed (holes answer A 0, B 0) | 16 |
| 1-2 | six small blocks moved into small pads (defragmenting; their jr callers jp) | ~13 net, consolidated into $75A5 / $4E4B |
| 3 | console / date / init synergies: FORMAT's BPB from fat_media's table; one boot call (boot_callc); dos_go for INIT and CALL SYSTEM; the $F368 JPs as p0_env_tab rows; CTRL's HIMEM from DRVCNT; shared CR LF; fdc_xfer loads sector and buffer; cc_basic via calbak; one install_res_print | 133 |
| 4 | file-path synergies: RDBLK's cluster walk is WRBLK's; one 24-bit RR += BC; GET / PUT's multiply is WRBLK's; one alloc-and-link | 96 |

## Measured, NOT applied (the reserve)
| candidate | B | why not yet |
|---|---|---|
| RDRND / WRRND position through SEQREAD's positioner (srd_pos) instead of rrnd_position's walk from the file's start | ~103 | changes behaviour: a WRRND at or past the end whose sector is already in the chain takes WRBLK's route and HOLDS its sector until FCLOSE; FCB +15 becomes 0; fewer FDC reads. Decide by counting the CF-3300's FDC writes for such a WRRND. tests/test_wrrnd_extend.py case 1 pins today's behaviour. |
| all WRRND through WRBLK (on top of the above) | ~55 | the same question, wider |
| SNEXT / FILES / COPY's wildcard walk on fr_entry (one entry-index reader) | ~108 | read through FAT_MBUF instead of FAT_DBUF; probes to run: DIR, FILES with and without a pattern, wildcard REN, COPY *.BAS, a disk error mid-FILES |
| one shared root-directory walker (dw_seek / dw_step / dw_at) for fat_find, fat_dir_create, SNEXT, FILES, COPY-wild, fren_wild | ~103 more | fat_find over a full 112-entry root that misses: 3675 -> 4715 emulated steps (+28%); speed is part of the charter, so only with the KILL / FILES / LOAD timing rows green |
| one FILTAB lookup (ft_blk) for dbk_have, ms_blk, hkk_open_check | ~11 | not yet reviewed here |
| hke_pr equ fmt_pr | 9 | conout_emit_e enables interrupts (INIT's banner) and updates $F237 |
