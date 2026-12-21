# cbios-repack — tracked patches that repack C-BIOS to free page-0 space

Part of the C-BIOS repack arc ([`../docs/spec-cbios-repack-tooling.md`](../docs/spec-cbios-repack-tooling.md)).
C-BIOS's licence, which applies to the C-BIOS code these patches edit and to the
compiled result shipped in `dist/` (`.ips` / `.bps`): [`LICENSE.C-BIOS`](LICENSE.C-BIOS).

These are **our own BSD-2-Clause patches** against a pinned C-BIOS source tag — they describe
edits to BSD-2-clause C-BIOS source, so **no C-BIOS bytes live in this repo** (decision
D1). The build applies a patch to the user's `~/projects/cbios` checkout, rebuilds, and
diffs the result vs pristine stock to emit the shipping IPS. A patch is a description of
a diff, not a merge — the provenance firewall holds. The full firewall argument for
the merged main-ROM deliverable (source side + output side, with the empirical proof
against the shipped IPS) is [`../docs/cbios-repack-provenance.md`](../docs/cbios-repack-provenance.md).

## Pinned base

- Checkout: `~/projects/cbios`, commit **`c0c0b31`** on `prepare-0.33` ("DSPFNK and ERAFNK: keep HL in SCREEN 2"; C-BIOS
  keeps that branch fast-forward only). Rebased 2026-11-22 (D-CBIOS032) from tag `v0.31` onto fff98e8, and
  2026-11-23 (D-CBIOSC0C0) onto c0c0b31.
- Stock `cbios_main_msx1_eu.rom` sha1 `e21fc321623187ee101feaa57b9dd5206b9e1f44`
- Repacked (the ten patches below, in order): sha1 `39f4ba3b75aef63c53c309361dc70ade12414a93`; the logo ROM built
  with it (`cbios_logo_msx1.rom`, shipped in place of the stock one): sha1 `41bb59ac438ee04b84fbba1d4d374f0c9be85085`
  (tools/build_repacked_cbios.py pins both)

🔁 **Rebased on C-BIOS fff98e8 (2026-11-22, D-CBIOS032).** C-BIOS 0.32 and its `prepare-0.33` branch took over what
zerobas had carried as patches: the tape, the function-key line, the INLIN editor, the music player, CHRGTR,
the fixes zerobas proved against the VG-8020 (CLRSPR, PUTQ, TUPC / TDOWNC, the boot key flush) and the
function-key trap -- and, as c0c0b31 (2026-11-23), the last four fixes zerobas carried: the slot in A at a ROM's
INIT, DSPFNK clearing GRPHED (in SCREEN 0 / 1 only, as the VG-8020 and NMS 8250), INLIN's A = $0D after Enter, and
DSPFNK / ERAFNK keeping HL in SCREEN 2. Every behaviour patch is therefore RETIRED -- C-BIOS's own body passes the spec page
(zerobas `tools/cbios_review.py`; evidence/AE_cbios_review_d23.out, AE_cbiosd23_vs_zerobas.out). The 39-row
v0.31 table, with each patch's reasoning and measurements, is in this file's git history (before 2026-11-22).

## Patches

Applied **in order** by [`tools/build_repacked_cbios.py`](../tools/build_repacked_cbios.py).

| # | Patch | Effect |
|---|---|---|
| 1 | `eu-drop-statements.patch` | Drops the cartridge statements (`CALL ...`; `include "statements.asm"`): zerobas's BASIC is the only BASIC. |
| 2 | `eu-drop-dead-strings.patch` | `str_basic` / `str_nocart` (173 B after the font) never print on the merged machine -- the boot scan reaches zerobas's BASIC first -- so they alias `str_error_prompt` and BASIC starts 173 B lower. |
| 3 | `dead-bodies-main.patch` | Cuts what the merged ROM never reaches (zerobas `evidence/cbios_reach.py`): the bodies zerobas overlays -- SYNCHR / CHRGTR / GETYPR / OUTDO (BASIC's own text contracts), ISCNTC / CKCNTC, ISFLIO, CALBAS (they need BASIC) -- each jump-table slot a `ret`; the US GRAPH / CODE scan tables nothing reads (192 B); the debug hex printers. 200 B after the font, the rest widens the pads the islands use. |
| 4 | `callf-frame.patch` | D-CALSLTSTACK (2026-12-03): CALSLT / CALLF leave the references' frame under the called routine -- 3 words for a target in a slot that is not expanded (no secondary state, no `calslt_restore`: `clprim` returns to the caller), 7 for an expanded one (two pad words) -- measured black box on the VG-8020 and CF-3300 (zerobas `evidence/xcallf.py`). A Disk BASIC hook handler under MS-BASIC leaves by counting them. Offered to C-BIOS. |
| 5 | `banner-in-logo.patch` | The boot banner (`str_proginfo`: version, character set, interrupt frequency, keyboard; 103 B) moves to the logo ROM, which has 14 KB free: `logo_info` at `$BF80` prints it, and the main ROM CALSLTs it when `logo_find` sees the logo ROM (no logo ROM, no banner). BASIC starts 98 B lower (`$2B4F`). The logo ROM is therefore built here and shipped with the main ROM. MSX1 only; the MSX2 builds keep the banner in the main ROM. |
| 6 | `dadd-slot.patch` | MS-BASIC's double-precision add is at `$269A`, inside INLIN, and a disk ROM calls it there (the NMS 1200's LOF / LOC). INLIN's `"? "` prompt moves after it, so a 3-byte `ret` stub (`dadd_slot`) lands on `$269A` after a 2-byte pad; zerobas overlays it with a jump (basic/islands.asm). |
| 7 | `traps-bios.patch` | BASIC's interrupt traps the reference's way, in `keyint` where C-BIOS had `TODO: Check sprite collision, Update INTCNT`: SPRITE (entry 11) in every frame STATFL has the collision bit, INTERVAL (entry 17) when INTCNT runs out (INTCNT counts every frame and starts over from INTVAL), STRIG 0-4 (entries 12-16) on a trigger's press edge in TRGFLG, each through `trap_event`, the rule `put_key_fnk` already had (bit 0 set -> bit 2; bit 1 also clear -> ONGSBF := 1), which the KEY trap now shares. Measured on the VG-8020, work-area RAM only (zerobas evidence/AE_trapref.out .. AE_trapref3.out). BASIC then writes no hook: H.TIMI stays free for extensions. +63 B before the font pad. |
| 8 | `chget-cursor.patch` | CHGET shows the cursor while it waits when CSRSW = 0, and not when CSRSW = 1, as the National CF-3300 does (zerobas evidence/DOSCURSOR_*.out: MSX-DOS's prompts, and BASIC's `DEFUSR=159` / `USR` with CSRSW 0 and 1; work area and VRAM only). The wait moves into `chget_key` at the end of the pad before `$0D01`, which the islands leave free; CHGET itself gets 11 B shorter. The cursor is chput's own (`chput_draw_cursor` / `chput_undraw_cursor`: its show / hide past the CSRSW = 1 test). |
| 9 | `chkram-keep.patch` | The boot's RAM probe (`chkram`) gives every byte it tests its own value back: it stores the byte's complement (every bit must flip), compares, and stores the complement again. C-BIOS's left `$F0` at the start of every RAM page; the National CF-3300 and Philips VG-8020 leave RAM as it powered up (zerobas evidence/CHKRAMKEEP_run.out, work-area RAM only). A disk boot loader that runs up through the empty RAM below its code (Fdd21.dsk: each `$FF` is RST `$38`) hit the `$F0` at `$8100`, a RET P, and reset. 3 B shorter. |
| 10 | `phydio-keep-hl.patch` | PHYDIO (`$0144`) saves HL around its `H.PHYD` call and returns it as entered, as the National CF-3300 and Philips VG-8020 do. Their disk ROM's DSKIO, called directly at `$4010`, returns HL at the last sector it attempted (the buffer + 512 x (sectors attempted - 1)); PHYDIO hands back the caller's HL (zerobas docs/disk/DSKIO.md R-DI-HL, docs/bios/PHYDIO.md). 2 B longer. |

zerobas overlays a few more bytes at merge time (tools/build_mainrom.py PATCH_SPEC, guarded by C-BIOS's own
labels): the RST $08 / $10 / $18 / $28 vectors and ISCNTC / CKCNTC / ISFLIO / OUTDLP / CALBAS / SETC's slots point at
zerobas's bodies, `dadd_slot` ($269A) jumps to zerobas's DADD, and CHPUT's TTYPOS store (chput+27) keeps BASIC's
0-based column.

## Reproduce

```sh
git -C ~/projects/cbios worktree add /tmp/cbios-repro c0c0b31
cd /tmp/cbios-repro
for p in eu-drop-statements eu-drop-dead-strings dead-bodies-main callf-frame banner-in-logo dadd-slot traps-bios chget-cursor chkram-keep phydio-keep-hl; do
  git apply /path/to/zerobas/cbios-repack/$p.patch
done
make derived/bin/cbios_main_msx1_eu.rom derived/bin/cbios_logo_msx1.rom
shasum derived/bin/cbios_main_msx1_eu.rom derived/bin/cbios_logo_msx1.rom   # -> 39f4ba3b75..., 41bb59ac43...
```
