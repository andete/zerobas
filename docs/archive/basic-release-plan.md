<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The first release of BASIC: plan

> Done: C-BIOS has had BASIC since 0.37.

Agreed with Joost on 2026-12-26. BASIC fits in the main ROM beside C-BIOS's BIOS on MSX1, MSX2, MSX2+ and turbo R
([sizes and places](../basic-placement.md)), so making it smaller is no longer a goal. The goal is a release.

## What the release is

- **It comes out in C-BIOS**, and from there in openMSX. Few people try a separate beta, so there is none; zerobas gets a tag at
  the version that is handed over.
- **All four generations**, without a special mark on the turbo R.
- **The code is frozen**: only repairs and the work below. Code is made smaller only where a repair needs the room.
- **The documentation is part of the release**, not something beside it.

## It is ready when

1. The keyword list (about 1,000 checks) and the 52 test programs give the reference's answers on all four generations. Every remaining
   difference is on one page, with its reason.
2. The differences between the generations are measured on the references and written down, on the keyword's page and on one page of their own.
3. The tape and disk collections do no worse than on 2026-12-24.
4. No statement is slower than on the reference, or it is on the page of differences.
5. Someone who downloads it can start it, and find out what a statement does, from the first page of the documentation.

## The work, in order

| | Step | Ready when |
|---|---|---|
| 1 | **MSX1 again after the rewrite**: tapes, disks, speed. **Tapes done 2026-12-27**: of 1,076 tapes 1,053 are where the VG-8020 is after the same time; the others jump into the original ROM or differ in timing, and one text file loaded from tape goes further here than there. **Disks done 2026-12-27**, after step 5b: 145 disks beside a real MSX1 ([results](../../evidence/diskcorpus_20261227.out)) and a real MSX2 ([results](../../evidence/diskcorpus_msx2_20261227.out)), no known fault of zerobas left in them. **Speed done 2026-12-27**: [30 statements](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/speedrest_probe.out) are faster than on the real machine on all four generations, strings on the turbo R's R800 too; [disk statements](../../evidence/diskstmtspeed_probe.out) are as fast or faster too | the comparisons are in `evidence/`, regressions are repaired |
| 2 | **MSX2, MSX2+, turbo R**: keyword list and programs beside the HB-F700P (BASIC 2.0), NMS 8250 (2.1), FS-A1WSX and FS-A1GT; what each generation changes | the lists run for each machine and are recorded, so that GitHub runs them too |
| 3 | **Known differences**: `FRE(0)` in nine cases inside `POINT`, `VARPTR`, `TAB`, `SPC`, `POKE`, `DIM`, `KEY` and `CLEAR` | repaired |
| 4 | **Turbo R**: `CALL PAUSE`, `CALL PCMPLAY`, `CALL PCMREC` in C-BIOS's music ROM | the same answers as the FS-A1GT |
| 4a | **Every C-BIOS machine gets BASIC**: international, European, Japanese and Brazilian, on MSX1, MSX2, MSX2+ and turbo R, 16 main ROMs. New for C-BIOS: the turbo R's three outside Japan. **Built** ([the machines](../variants.md)): the programs and `make country-acceptance` run on each | each starts, runs the 52 programs, and answers by the rule below; the kanji font is in the machine files of every MSX2+ and turbo R |
| 4b | **Cartridges with BASIC in the machine**: C-BIOS's users mostly start games. The cartridge checks and the BIOS suites on the ROMs with BASIC. **Looked at on every generation**: of 843 cartridges one runs on the VG-8020 and stops on our European MSX1: it needs a Japanese machine's `PRINT USING`, and runs on our Japanese one. What else was marked worse crashes, hangs or stays black on a real machine of that generation too, jumps into the original ROM ([Professional Mahjong, Ski Command](../game-internal-addresses.md)), or runs or stops by the moment it starts, on the real one too (Mirai; J.P. Winkle on the turbo R: 7 of 45 moments on the FS-A1GT, 6 to 9 on ours). **Once more after the DOS 2 merge, 2026-12-27**, now beside the real machines: one fault of ours, repaired. An interrupt during a sub-ROM routine took 8 bytes more stack than needed, and Gakuen Monogatari has code right below its stack | nothing starts worse than with today's C-BIOS |
| 4c | **The builds without BASIC go**: done 2026-12-27. One build per machine; the ROMs did not change by a byte, and C-BIOS's own Makefile builds them with `basic/` in `src/basic/`. The small loader BASIC went with them; its programs are now `make startprogs-acceptance` | done |
| 5 | **Kanji statements**: `PUT KANJI` on MSX2 and up, and the ten statements for Japanese strings on MSX2+ and turbo R ([the page](../concepts/kanji.md)). The kanji text screen, `CALL KANJI` (Joost, 2026-12-26). **All done** | the answers of the references |
| 5a | **FM music in BASIC** (D-FMBASIC): `CALL MUSIC`, `PLAY #2` and about ten more statements, on every MSX2+ and turbo R, and on an MSX1 or MSX2 with the cartridge. **Done**: [the page](../concepts/fm-music.md) | the same answers as the FS-A1WSX, or listed as a known difference |
| 5b | **MSX-DOS 2 with Disk BASIC 2, built in on the turbo R** (Joost, 2026-12-26: in this release). In main since 2026-12-27: a ROM of its own beside `disk.rom`, also usable as a cartridge on MSX2 and MSX2+. Step 10 of [its plan](dos2-kernel-plan.md), several disk interfaces and two real drives, came the same day | done: ASCII's MSXDOS2.SYS and COMMAND2.COM start, the disk statements equal the FS-A1GT's, DOS 1 mode works; and on the other machines `disk.rom` does what it did |
| 6 | **The published addresses of the math routines** ([D-BASICPUB](../../todo/open/D-BASICPUB.md), 67): count which we have as a routine already, and what the rest costs. **Counted 2026-12-27**: 8 are at their address; the other 59 cost about 300 bytes, and none of 843 cartridges and 130 disks calls one in its first minute. Not in this release (Joost, 2026-12-27) | decided |
| 7 | **Decisions looked at again**: every place where zerobas differs on purpose, everything put off, the rare edges. Started: six rare edges closed as kept (2026-12-27) | each one is kept, repaired or closed |
| 8 | **Documentation** for its readers. Quick start: the right machine name, all generations. README: how to run it first, today's scope, speed and gaps. An index of `docs/` that leads to every set of pages and says which notes are only working notes. New pages: differences between generations, known differences, `CALL`, `ATTR$`, the screens of MSX2 and up. Texts about things that are gone corrected | read through as each kind of reader |
| 9 | **The package**: the start-up text below and the prompt `Ok` (done 2026-12-27); ROM names: C-BIOS's own, and all 32 machines in the openMSX package (done 2026-12-27, `make dist-acceptance`); [release notes](release-notes.md) | agreed with Joost |
| 10 | **Hand-over to C-BIOS**: one patch on its 0.36, made by [cbios_handover.py](../../tools/cbios_handover.py). Rehearsed 2026-12-27: every ROM is ours byte for byte, and all 28 machines and the four cartridges start from C-BIOS's own package ([dist_probe.py](../../probes/basic/dist_probe.py)). The disk ROMs have their last changes since 2026-12-27, rehearsed again with those. Handed over 2026-12-27 from one tag for BIOS, BASIC and disk ROMs together, `cbios-handover-1`, which replaces the separate disk ROM tags. C-BIOS released it as 0.37 on 2026-12-27. `cbios-handover-2` (2026-12-28), on 0.37, repairs disk files with number 7 and higher, which could damage the disk in B:; C-BIOS released it as 0.38 the same day. `cbios-handover-3` (2026-12-31), on 0.38, has the repairs since then; C-BIOS released it as 0.39 the same day | done |

Steps 1 and 2 come first because they tell how much work the rest is.

## Kanji, by generation

Kanji belongs to the generation, not to the country (Joost, 2026-12-26). The real MSX2+ and turbo R were only sold in Japan, so there is no
European one to follow, and their software expects kanji.

| | MSX2, Japan | MSX2, elsewhere | MSX2+ and turbo R, every country |
|---|---|---|---|
| Kanji font ROM | yes | no, as on the NMS 8250 | yes: to be added to C-BIOS's machine files outside Japan |
| `KNJPRT` and `PUT KANJI` | yes | yes; without the font a solid block | yes |
| `CALL KLEN`, `KMID`, `AKCNV` and the other seven for strings | no: `Syntax error`, as on the HB-F1XD | no: `Syntax error` | yes |
| Kanji text mode, `CALL KANJI` | no: `Syntax error`, as on the HB-F1XD | no: `Syntax error`, as on the NMS 8250 and the HB-F700P | yes |

`KNJPRT` and `PUT KANJI` are in every sub-ROM.

## Not for this release

Work-area bytes that differ without a program noticing. Register values left behind by BIOS and disk calls that no program is known to read.

## Chosen by Joost, 2026-12-26

- **All variants have BASIC**; the ROMs without it make no sense any more.
- **MSX2+ and turbo R outside Japan**: no such machine was sold that we know of, so each half follows a machine that was. What depends on the
  hardware follows the FS-A1WSX or the FS-A1GT; what depends on the country follows the NMS 8250. What could go either way (the first
  screen, its width, the function keys' texts) is listed as our choice on [Generations and countries](../concepts/generations.md).
- The start-up text is in the originals' layout, with the licence where they have the copyright line. The version follows the machine: 1.0, 2.0, 3.0, 4.0.

  ```
  C-BIOS BASIC version 1.0
  Free software, BSD licence
  23430 Bytes free
  ```

- **MSX2: two references.** MSX BASIC 2.0 (the Sony HB-F700P) and 2.1 (the Philips NMS 8250), and a choice for each difference between them. The
  RAM disk follows 2.0: 2.1's is larger, but refuses small sizes that 2.0 takes ([The RAM disk](../concepts/ram-disk.md)).
- The logo slides in on the MSX2+ (even lines from the left, odd ones from the right) and on the turbo R (as a wave), with the V9958's
  horizontal scroll, as on the FS-A1WSX and FS-A1GT; picture and movement are our own (built 2026-12-27).
- The prompt is `Ok` (built 2026-12-27, with the start-up text); before, it was `ZB`, to show that this is not the original. The first line
  does that now. Disk BASIC's line, in the disk ROM, reads `Disk BASIC version 1.0`.
- `EXP` of a large negative number gives `Overflow` where the references do (built on 2026-12-26; the NMS 8250 and the FS-A1WSX answer as the VG-8020).
