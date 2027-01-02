# Variants: what zerobas builds and runs

A *variant* is one machine zerobas builds: which BIOS, which BASIC, which disk ROM, in
which slots. Shipped machines, gated machines and the machines probes run are all variants; names follow from
this definition, not the other way round.

## The dimensions

| Dimension | Values | Built from |
|---|---|---|
| Generation | MSX1, MSX2, MSX2+, turbo R (zerobas's addition to C-BIOS) | [`cbios/`](../cbios/) |
| Region | international, EU, JP, BR (C-BIOS's four) | `cbios/src/main_<gen>[_<region>].asm` |
| Arabic | MSX1 and MSX2 only: the EU machine with the Arabic ROM, region `AR` in the names | [`cbios/src/arabic.asm`](../cbios/src/arabic.asm) |
| Disk | none, or zerobas's disk ROM | [`disk/`](../disk/) |

The sub-ROM is not a free dimension: it follows from the generation. There is one for each:
`cbios_sub_msx2.rom` (MSX2), `cbios_sub_msx2+.rom`, `cbios_sub_msxtr.rom`, all from [sub.asm](../cbios/src/sub.asm).

## Slot maps

| Slot | MSX1 | MSX2 | MSX2+ | turbo R |
|---|---|---|---|---|
| 0 | main ROM (C-BIOS + BASIC), logo ROM | main ROM, logo ROM | 0-0: main ROM, logo ROM; 0-3: kanji dictionary | 0-0: main ROM, logo ROM; 0-2: MSX-MUSIC; 0-3: kanji dictionary |
| 3-0 | RAM (plain slot 3 without a disk drive) | sub-ROM | sub-ROM, `CALL KANJI` | RAM (memory mapper) |
| 3-1 | zerobas disk ROM (`_DISK`) | zerobas disk ROM (`_DISK`) | MSX-MUSIC | sub-ROM, `CALL KANJI` |
| 3-2 | -- | RAM (memory mapper) | RAM (memory mapper) | zerobas MSX-DOS 2 ROM (`_DISK`) |
| 3-3 | -- | -- | zerobas disk ROM (`_DISK`) | zerobas disk ROM (`_DISK`) |

The turbo R's slots are those of both turbo R models (FS-A1ST, FS-A1GT): Fray and Illusion City do not start with the
MSX2+ slots. The disk ROM takes the first subslot of slot 3 the C-BIOS config leaves free. An MSX1 without a disk drive
has no sub-slots: its RAM is plain slot 3, as on the VG-8020 and on C-BIOS's own MSX1. Programs that put their stack at the very top of memory need
that, as `$FFFF` is the sub-slot register of an expanded slot. `-ext zerobas-disk` puts the disk ROM in a cartridge slot.

The Arabic machines have sub-slots in slot 0: the main ROM and logo ROM in 0-0, the Arabic ROM in 0-1.

## The machines

One table in [tools/install_machines.py](../tools/install_machines.py); `make machines` builds the ROMs (C-BIOS's
from `cbios/`) and installs every row. Probes and gates run these machines only: no machine exists just for a probe.

| Machine(s) | Content | Shipped | Used by |
|---|---|---|---|
| `zerobas_MSX1_EU`, `zerobas_MSX1_EU_DISK` | the product: MSX1 EU + zerobas BASIC, without / with disk | yes ([make_dist.py](../tools/make_dist.py)) | every BASIC and Disk BASIC gate |
| `zerobas_<GEN>[_<REGION>]`, `..._DISK`, with `MSX1`, `MSX2`, `MSX2P` (the MSX2+) or `MSXTR` (the turbo R); no region is the international one (30) | the same BASIC on each of C-BIOS's other machines, with the statements of its generation and the characters, colours and first screen of [its country](concepts/generations.md) | yes | `make country-acceptance`, `programs-*-acceptance`, D-BASICPAR |
| `zerobas_MSX1_AR`, `zerobas_MSX2_AR`, `..._DISK` | the EU machine with the Arabic ROM: [Arabic letters, text from right to left, a second alphabet on the keyboard](concepts/arabic-msx.md) | yes | `probes/bios/arabictext_probe.py --check` |
| `National_CF-3300_ZEROBASDISK` | a rig: the CF-3300 reference with its disk ROM swapped for zerobas's | no | disk differentials |
| extensions `zerobas-disk`, `zerobas-disk-2drives` | zerobas's disk ROM as a cartridge, with one drive or two | yes | any machine |
| extension `zerobas-dos2` | zerobas's [MSX-DOS 2 kernel](../disk2/docs/README.md) as a cartridge (`-ext zerobas-dos2`) for an MSX2 or later with a disk drive and 128 KB; the turbo R machines have it built in | yes | `make dos2-check` |
| extension `zerobas-music` | the FM BIOS, its YM2413 and an FM-PAC's 8 KB of SRAM as a cartridge (`-ext zerobas-music`), with [FM music in BASIC](concepts/fm-music.md) | yes | `make msxtr-acceptance` |

Every MSX2+ and turbo R has the ROM for `CALL KANJI` ([cbios/src/kanji_driver.asm](../cbios/src/kanji_driver.asm)) in the sub-ROM's slot at `$4000`-`$BFFF`, as the
references do: [the kanji text screen and the ten statements for Japanese strings](concepts/kanji.md).
The dictionary for [typing kanji](concepts/kanji.md#typing-kanji) has a ROM of 512 KB in slot 0-3, with 8 KB of battery memory, in banks of 8 KB (openMSX: `ASCII8SRAM8`).

The Japanese MSX2 and every MSX2+ and turbo R have a kanji font ROM ([cbios/tools/kanji_font.py](../cbios/tools/kanji_font.py)): the public-domain
Shinonome font with 74 symbols of our own ([the licence](../cbios/src/kanji16-license.txt)). The MSX2 one has JIS level 1, as the
HB-F900; the others levels 1 and 2.

The turbo R machines are the MSX2+ machine of the same country with the S1990 and its R800, the turbo R's memory (in DRAM mode the last
64 KB of RAM take the place of the main ROM and sub-ROM), the E6 timer, the pause port, the PCM and the FS-A1GT's MSX-MIDI (the FS-A1ST
has none). They and the Japanese MSX2+ have the auto-fire slider (Ren-Sha Turbo; openMSX: `set renshaturbo 0` to `100`). Their disk
interface stays the WD2793 our disk ROM drives, where a real turbo R has a TC8566AF.

Machine settings:

- `zerobas_MSX1_EU` and `zerobas_MSX1_EU_DISK` take the PSG model of the VG-8020 reference (`ignorePortDirections` false: R7's
  port-direction bits honoured), which also lets a probe press joystick triggers 1..4 the scriptable way.
- The others copy the hardware of C-BIOS's own machine file for the same ROM (`cbios/configs/openMSX/`); only the ROM files
  and the disk subslot differ.

References are not variants: openMSX's own configs of the Philips VG-8020 and National CF-3300 (MSX1),
Philips NMS 8250, Sony HB-F900, Panasonic FS-A1WSX (MSX2 / MSX2+), Panasonic FS-A1GT / FS-A1ST (turbo R).
The FS-A1GT is the reference of the turbo R machines. No MSX2+ or turbo R was sold outside Japan: ours follow the FS-A1WSX and
the FS-A1GT, and in what the country decides the European MSX2.

## Choices

- BASIC is in every variant, all of it in the main ROM ([where](basic-placement.md)).
- Every variant exists without and with the disk ROM.
- The prefix `zerobas_` keeps the machines apart from the `C-BIOS_*` ones that come with openMSX.
