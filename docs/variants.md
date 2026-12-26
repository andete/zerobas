# Variants: what zerobas builds and runs

A *variant* is one machine zerobas builds: which BIOS, which BASIC, which disk ROM, in
which slots. Shipped machines, gated machines and the machines probes run are all variants; names follow from
this definition, not the other way round.

## The dimensions

| Dimension | Values | Built from |
|---|---|---|
| Generation | MSX1, MSX2, MSX2+, turbo R (zerobas's addition to C-BIOS) | [`cbios/`](../cbios/) |
| Region | international, EU, JP, BR (C-BIOS's four) | `cbios/src/main_<gen>[_<region>].asm` |
| BASIC | zerobas's, or none (C-BIOS alone) | [`basic/`](../basic/) merged into the main ROM |
| Small BASIC (a test build, not shipped) | what a loader program uses, in one 16 KB ROM at $4000 (`make loader`) | [`loader/`](../loader/), [`basic/`](../basic/) |
| Disk | none, or zerobas's disk ROM | [`disk/`](../disk/) |

The sub-ROM is not a free dimension: it follows from generation and BASIC (below). C-BIOS's own is one per generation:
`cbios_sub_msx2.rom` (MSX2), `cbios_sub_msx2+.rom`, `cbios_sub_msxtr.rom`, all from [sub.asm](../cbios/src/sub.asm).

## Slot maps

| Slot | MSX1 + zerobas BASIC | MSX2 + zerobas BASIC | MSX1, C-BIOS alone | MSX2, C-BIOS alone | MSX2+, C-BIOS alone | turbo R, C-BIOS alone |
|---|---|---|---|---|---|---|
| 0 | main ROM (C-BIOS + BASIC), logo ROM | main ROM (C-BIOS + BASIC), logo ROM | main ROM, logo ROM | main ROM, logo ROM | main ROM, logo ROM | 0-0: main ROM, logo ROM; 0-2: MSX-MUSIC |
| 3-0 | RAM | C-BIOS sub-ROM | RAM | C-BIOS sub-ROM (extended BIOS) | C-BIOS sub-ROM | RAM (memory mapper) |
| 3-1 | zerobas disk ROM (`_DISK`) | zerobas disk ROM (`_DISK`) | zerobas disk ROM (`_DISK`) | zerobas disk ROM (`_DISK`) | MSX-MUSIC | C-BIOS sub-ROM |
| 3-2 | -- | RAM (memory mapper) | -- | RAM (memory mapper) | RAM (memory mapper) | zerobas disk ROM (`_DISK`) |
| 3-3 | -- | -- | -- | -- | zerobas disk ROM (`_DISK`) | -- |

The turbo R's slots are those of both turbo R models (FS-A1ST, FS-A1GT): Fray and Illusion City do not start with the
MSX2+ slots. The disk ROM takes the first subslot of slot 3 the C-BIOS config leaves free. The machine without a disk keeps
that subslot empty, so `-ext zerobas-disk` can put it there.

## The machines

One table in [tools/install_machines.py](../tools/install_machines.py); `make machines` builds the ROMs (C-BIOS's
from `cbios/`) and installs every row. Probes and gates run these machines only: no machine exists just for a probe.

| Machine(s) | Content | Shipped | Used by |
|---|---|---|---|
| `zerobas_MSX1_EU`, `zerobas_MSX1_EU_DISK` | the product: MSX1 EU + zerobas BASIC, without / with disk | yes ([make_dist.py](../tools/make_dist.py), README) | every BASIC and Disk BASIC gate |
| `zerobas_<GEN>[_<REGION>]`, `..._DISK`, with `MSX1`, `MSX2`, `MSX2P` (the MSX2+) or `MSXTR` (the turbo R); no region is the international one (30) | the same BASIC on each of C-BIOS's other machines, with the statements of its generation and the characters, colours and first screen of [its country](concepts/generations.md) | with the first release | `make country-acceptance`, `programs-*-acceptance`, D-BASICPAR |
| `zerobas_CBIOS_<GEN>[_<REGION>]`, `..._DISK` (24) | C-BIOS staging: C-BIOS alone, each of its 12 main ROMs, without / with zerobas's disk ROM | no | the BIOS-call rows (D-MSX2STAGE, D-MSX2SPEC), the disk ROM on a host without zerobas's BASIC (`nobasic-*-acceptance`, `bdos-nobasic-acceptance`) |
| `zerobas_CBIOS_MSXTR[_<REGION>]`, `..._DISK` (8) | C-BIOS staging for the turbo R: the MSX2+ machine of the same country with the S1990 and its R800, the turbo R's memory (in DRAM mode the last 64 KB of RAM take the place of the main ROM and sub-ROM), the E6 timer, the pause port, the PCM and the FS-A1GT's MSX-MIDI (the FS-A1ST has none). It and the MSX2+ JP machine have the auto-fire slider (Ren-Sha Turbo; openMSX: `set renshaturbo 0` to `100`). Its disk interface stays the WD2793 our disk ROM drives, where a real turbo R has a TC8566AF; no MSX-DOS 2 | no | `make msxtr-acceptance` |
| `National_CF-3300_ZEROBASDISK` | a rig: the CF-3300 reference with its disk ROM swapped for zerobas's | no | disk differentials |
| extension `zerobas-disk` | zerobas's disk ROM as a cartridge (`-ext zerobas-disk`) | no | any machine |
| extension `zerobas-music` | the FM BIOS, its YM2413 and an FM-PAC's 8 KB of SRAM as a cartridge (`-ext zerobas-music`), with [FM music in BASIC](concepts/fm-music.md) | no | `make msxtr-acceptance` |

Every MSX2+ and turbo R has the ROM for `CALL KANJI` ([cbios/src/kanji_driver.asm](../cbios/src/kanji_driver.asm)) in the sub-ROM's slot at `$4000`-`$BFFF`, as the
references do. It has [the ten statements for Japanese strings](concepts/kanji.md); the kanji text screen is not there yet.

The Japanese MSX2 and every MSX2+ and turbo R have a kanji font ROM ([cbios/tools/kanji_font.py](../cbios/tools/kanji_font.py)): the public-domain
Shinonome font with 74 symbols of our own ([the licence](../cbios/src/kanji16-license.txt)). The MSX2 one has JIS level 1, as the
HB-F900; the others levels 1 and 2.

Machine settings:

- The product machines take the PSG model of the VG-8020 reference (`ignorePortDirections` false: R7's
  port-direction bits honoured), which also lets a probe press joystick triggers 1..4 the scriptable way.
- The staging machines copy the hardware of openMSX's bundled C-BIOS config for the same ROM; only the ROM files
  and the disk subslot differ.

References are not variants: openMSX's own configs of the Philips VG-8020 and National CF-3300 (MSX1),
Philips NMS 8250, Sony HB-F900, Panasonic FS-A1WSX (MSX2 / MSX2+), Panasonic FS-A1GT / FS-A1ST (turbo R).
The FS-A1GT is the reference of the turbo R staging machine. No MSX2+ or turbo R was sold outside Japan: ours follow the FS-A1WSX and
the FS-A1GT, and in what the country decides the European MSX2.

## Decisions (Joost 2026-12-21)

1. **BASIC in every variant** (2026-12-26): it comes out in C-BIOS, in all sixteen main ROMs; the ones without go ([the plan](basic-release-plan.md), steps 4a and 4c).
2. **Names**: `zerobas_<GEN>[_<REGION>][_DISK]` for the product (`zerobas_MSX1_EU`, `zerobas_MSX1_EU_DISK`);
   `zerobas_CBIOS_<GEN>[_<REGION>][_DISK]` for C-BIOS staging (`zerobas_CBIOS_MSX2+_JP_DISK`). The `zerobas_`
   prefix keeps them apart from openMSX's bundled `C-BIOS_*` machines.
3. **Every staging variant is installed**: C-BIOS's 12 main ROMs, each without and with the disk ROM.
4. **BASIC is all in the main ROM** since 2026-12-26 ([basic-placement.md](basic-placement.md)).
