# cbios-repack — zerobas's edits to C-BIOS, and C-BIOS's licence

zerobas holds its own copy of the C-BIOS source in [`../cbios/`](../cbios/) (BSD-2-Clause:
[`LICENSE.C-BIOS`](LICENSE.C-BIOS), which travels with the compiled main ROM). The copy is based on the upstream
commit [`../cbios/UPSTREAM`](../cbios/UPSTREAM) names and edited in place;
[`tools/build_repacked_cbios.py`](../tools/build_repacked_cbios.py) builds it and pins the result's sha1.

## Base and pins

- Base: C-BIOS **0.35**, `fde59b7` (2026-12-20), without `src/disk/` (C-BIOS's copy of zerobas's own disk ROM).
  Until 2026-12-21 the edits were patch files applied to a C-BIOS checkout at `c0c0b31`; their history is in git.
- Built (`cbios_main_msx1_eu.rom` / `cbios_logo_msx1.rom`): the sha1s pinned in `tools/build_repacked_cbios.py`.

**Giving an edit back:** `git diff` of `cbios/` against the base commit's tree (in a C-BIOS checkout:
`git diff fde59b7 -- . ':!src/disk'` against this directory) is the change set; an inbox item explains each one.
**Following C-BIOS:** apply `git diff <base>..<new>` from C-BIOS with `git apply -3 --directory=cbios`, rebuild,
gate, move the base line in `cbios/UPSTREAM`.

## The edits

Each is in `cbios/` now; the names are the patch files they were until 2026-12-21.

The edits that only make room for the merged BASIC (1, 2, 3, 5, 6) sit behind the `MERGED_BASIC` build switch
(cbios/src/main.asm). zerobas builds the two variants that define it, `main_msx1_eu_basic` and `logo_msx1_basic`
(`make -C cbios merged`); every other ROM C-BIOS's Makefile builds from `cbios/` has the switch off, and is C-BIOS
0.35 plus the fixes below (9, 10, 11) and two moves that change no behaviour (INLIN's `"? "` prompt follows the
`$269A` slot; the logo ROM search is a subroutine, `logo_find`). Checked 2026-12-21: with those fixes and moves taken
out again, the switch-off ROMs are byte-identical to 0.35's.

| # | Edit (was the patch) | Effect |
|---|---|---|
| 1 | `eu-drop-statements.patch` | Drops the cartridge statements (`CALL ...`; `include "statements.asm"`): zerobas's BASIC is the only BASIC. |
| 2 | `eu-drop-dead-strings.patch` | `str_basic` / `str_nocart` (173 B after the font) never print on the merged machine -- the boot scan reaches zerobas's BASIC first -- so they alias `str_error_prompt` and BASIC starts 173 B lower. |
| 3 | `dead-bodies-main.patch` | Cuts what the merged ROM never reaches (zerobas `evidence/cbios_reach.py`): the bodies zerobas overlays -- SYNCHR / CHRGTR / GETYPR / OUTDO (BASIC's own text contracts), ISCNTC / CKCNTC, ISFLIO, CALBAS (they need BASIC) -- each jump-table slot a `ret`; the US GRAPH / CODE scan tables nothing reads (192 B); the debug hex printers. 200 B after the font, the rest widens the pads the islands use. |
| 4 | `callf-frame.patch` | **Upstream since C-BIOS 0.34/0.35, retired here.** D-CALSLTSTACK (2026-12-03): CALSLT / CALLF leave the references' frame under the called routine -- 3 words for a target in a slot that is not expanded (no secondary state, no `calslt_restore`: `clprim` returns to the caller), 7 for an expanded one (two pad words) -- measured black box on the VG-8020 and CF-3300 (zerobas `evidence/xcallf.py`). A Disk BASIC hook handler under MS-BASIC leaves by counting them. Offered to C-BIOS. |
| 5 | `banner-in-logo.patch` | The boot banner (`str_proginfo`: version, character set, interrupt frequency, keyboard; 103 B) moves to the logo ROM, which has 14 KB free: `logo_info` at `$BF80` prints it, and the main ROM CALSLTs it when `logo_find` sees the logo ROM (no logo ROM, no banner). BASIC starts 98 B lower (`$2B4F`). The logo ROM is therefore built here and shipped with the main ROM. MSX1 only; the MSX2 builds keep the banner in the main ROM. |
| 6 | `dadd-slot.patch` | MS-BASIC's double-precision add is at `$269A`, inside INLIN, and a disk ROM calls it there (the NMS 1200's LOF / LOC). INLIN's `"? "` prompt moves after it, so a 3-byte `ret` stub (`dadd_slot`) lands on `$269A` after a 2-byte pad; zerobas overlays it with a jump (basic/islands.asm). MSX1 only: on MSX2 the code before it already runs past `$269A` (the pad would be negative and pasmo writes an empty ROM). |
| 7 | `traps-bios.patch` | **Upstream since C-BIOS 0.34/0.35, retired here.** BASIC's interrupt traps the reference's way, in `keyint` where C-BIOS had `TODO: Check sprite collision, Update INTCNT`: SPRITE (entry 11) in every frame STATFL has the collision bit, INTERVAL (entry 17) when INTCNT runs out (INTCNT counts every frame and starts over from INTVAL), STRIG 0-4 (entries 12-16) on a trigger's press edge in TRGFLG, each through `trap_event`, the rule `put_key_fnk` already had (bit 0 set -> bit 2; bit 1 also clear -> ONGSBF := 1), which the KEY trap now shares. Measured on the VG-8020, work-area RAM only (zerobas evidence/AE_trapref.out .. AE_trapref3.out). BASIC then writes no hook: H.TIMI stays free for extensions. +63 B before the font pad. |
| 8 | `chget-cursor.patch` | **Upstream since C-BIOS 0.34/0.35, retired here.** CHGET shows the cursor while it waits when CSRSW = 0, and not when CSRSW = 1, as the National CF-3300 does (zerobas evidence/DOSCURSOR_*.out: MSX-DOS's prompts, and BASIC's `DEFUSR=159` / `USR` with CSRSW 0 and 1; work area and VRAM only). The wait moves into `chget_key` at the end of the pad before `$0D01`, which the islands leave free; CHGET itself gets 11 B shorter. The cursor is chput's own (`chput_draw_cursor` / `chput_undraw_cursor`: its show / hide past the CSRSW = 1 test). |
| 9 | `chkram-keep.patch` | The boot's RAM probe (`chkram`) gives every byte it tests its own value back: it stores the byte's complement (every bit must flip), compares, and stores the complement again. C-BIOS's left `$F0` at the start of every RAM page; the National CF-3300 and Philips VG-8020 leave RAM as it powered up (zerobas evidence/CHKRAMKEEP_run.out, work-area RAM only). A disk boot loader that runs up through the empty RAM below its code (Fdd21.dsk: each `$FF` is RST `$38`) hit the `$F0` at `$8100`, a RET P, and reset. 3 B shorter. |
| 10 | `phydio-keep-hl.patch` | PHYDIO (`$0144`) saves HL around its `H.PHYD` call and returns it as entered, as the National CF-3300 and Philips VG-8020 do. Their disk ROM's DSKIO, called directly at `$4010`, returns HL at the last sector it attempted (the buffer + 512 x (sectors attempted - 1)); PHYDIO hands back the caller's HL (zerobas docs/disk/DSKIO.md R-DI-HL, docs/bios/PHYDIO.md). 2 B longer. |
| 11 | (edit, no patch) `gtpad-touch` | GTPAD's touch read (A = 0 / 4) senses pin 1 with CS high, then reads three conversions, setting SI before each so the channel follows the reference sequence (discard, X, Y), and bounds the end-of-conversion wait. C-BIOS's version (two leading conversions, then X/Y pairs repeated until two agreed; why it failed was not isolated): in a windowed openMSX with a mouse as the pad, the position froze at the first touch and PAD(0) stayed -1 after the pen lifted, where the VG-8020 follows the moves and returns 0 (zerobas evidence/rigfw_window_touchpad_vg_1221.out, _zb_1221.out before, _zb_fix.out after). 11 B shorter. |

The merge also labels C-BIOS's padding up to the font (`pad_font`, src/main.asm): BASIC's island 1 starts there
(`CBIOS_PAD_FONT`, basic/cbios-abi.inc), so a C-BIOS whose code before the font grows moves the island with it.

zerobas overlays a few more bytes at merge time (tools/build_mainrom.py PATCH_SPEC, guarded by C-BIOS's own
labels): the RST $08 / $10 / $18 / $28 vectors and ISCNTC / CKCNTC / ISFLIO / OUTDLP / CALBAS / SETC's slots point at
zerobas's bodies, `dadd_slot` ($269A) jumps to zerobas's DADD, and CHPUT's TTYPOS store (chput+27) keeps BASIC's
0-based column.
