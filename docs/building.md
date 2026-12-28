<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Building, running and checking zerobas

To try zerobas you need none of this: [QUICKSTART.md](../QUICKSTART.md) uses the ready-made package.

## Build

The build is cross-platform — it needs only [pasmo](https://pasmo.speccy.org/) (the
assembler C-BIOS uses), `python3`, and `make`. No part of the **deliverable** build
depends on openMSX. (Building it on Linux / Windows is detailed in
[`docs/portability.md`](portability.md).)

Prerequisites:

| OS | Install |
|----|---------|
| **Linux** (Debian/Ubuntu) | `sudo apt-get install pasmo python3 make` (pasmo 0.5.3 or newer; the packaged 0.5.3 and 0.5.5 build identical images) |
| **macOS** | `python3` + `make` from the Xcode CLI tools; install pasmo from [source](https://pasmo.speccy.org/) |
| **Windows** | `python3` from python.org, plus `pasmo` + `make` (via [MSYS2](https://www.msys2.org/), Git Bash, or WSL — the build needs a Unix-style `make`) |

```sh
make            # build/disk.rom
make release    # + the main ROM, build/zerobas-main-eu.rom, and the disk extension
make unit-test  # emulator-free Z80 unit tests (no openMSX, no reference ROMs)
make install-openmsx  # build the openMSX package and copy it into openMSX (see below)
make dist       # just the package: build/dist/ + build/zerobas-openmsx.zip
make machines   # every machine of every generation, for openMSX (see below)
make install    # make + make machines
```

ROMs land in the gitignored `build/`.

## How it runs: next to the BIOS

On a real machine BASIC sits in **slot 0 page 1 (`$4000-$7FFF`), right next to the
BIOS in page 0**, as one ROM of 32 KB. BASIC begins behind the BIOS in page 0 (`BASIC_ORG` in basic/main.asm) and goes on
to `$7FFF`. Disk BASIC is in a **disk ROM** of its own ([`disk/`](../disk/)).
[How the ROMs fit together](concepts/rom-layout.md) has the rest.

The main ROM, `build/zerobas-main-eu.rom`, is zerobas's C-BIOS with BASIC merged in above
it. At the end of its start-up the BIOS calls BASIC, which looks for cartridges and
the disk ROM and then shows its prompt.

The other machines are built the same way: four generations, each for Europe, Japan, Brazil and an international one. They differ in
the BIOS's settings for the country (keyboard, character set, 50 or 60 Hz) and in the sub-ROM of the generation; BASIC's source is
one. [docs/variants.md](variants.md) lists them.

**The openMSX package** is what users get: `make install-openmsx`
(or the `zerobas-openmsx.zip` the CI publishes on the
[nightly release](https://github.com/andete/zerobas/releases/tag/nightly)) puts the 32
machines, four extensions and their ROMs into openMSX's user folder: the four
generations, each for four countries, without and with a disk drive. It ships the ready-made
ROMs (C-BIOS's BSD-2 notice beside them), and the machines are the ones the tests run on,
with ROMs by relative path, so nothing points back into this checkout. `make dist-acceptance`
starts every one of them from an empty openMSX folder. See [QUICKSTART.md](../QUICKSTART.md).

`make machines` installs every machine, built from your working tree: `zerobas_MSX1_EU`, `zerobas_MSX2_EU`, `zerobas_MSX2P_JP`,
`zerobas_MSXTR_JP` and so on, each also with a disk drive (`_DISK`):

```sh
make machines
openmsx -machine zerobas_MSX2_EU                                # boots to the prompt
openmsx -machine zerobas_MSX1_EU_DISK -diska disk/test720.dsk   # + disk
```

These configs embed absolute paths to your openMSX ROMs and this repo, so they're
an install (regenerated per environment), not a portable file — which is why
`make machines` is separate from `make`. Which machines it writes, and why, is
[docs/variants.md](variants.md): the 32 `zerobas_*` ones and the `National_CF-3300_ZEROBASDISK` test rig.

## How it is checked

The probes in [`probes/`](../probes/) start an original machine and zerobas in openMSX, type the same BASIC into
both, and compare the screen, the error and its line, the memory and the video memory. The answers of the original machines are kept in
[`tests/recorded/`](../tests/recorded/), so most checks run without their ROMs, also on GitHub.

```sh
make machines         # build + install the machines the probes use
make gates-fast       # the static tier: bookkeeping, generators, unit tests
make morning          # the morning run: reference machines, local suites, knives
make kwsweep          # every MSX1 keyword's forms, reference vs zerobas
make tiers-md         # regenerate docs/tier-status.md from the measurements
```

A change comes with a check that agrees with the original machine, and with a **knife**: the fix is cut out again, and
exactly those checks have to fail. The original ROMs are never read, only run.

## Layout

```
zerobas/
├── README.md, MISSION.md, PROVENANCE.md, CONTRIBUTING.md, PUBLISHING.md, LICENSE
├── TODO.md                 # every open item, by priority tier
├── Makefile                # `make` -> deliverables; `make machines`; `make gates-fast`
├── basic/                  # the interpreter (relocated into the main ROM image)
│   ├── main.asm            # the image: includes + layout
│   ├── interp.asm          # tokeniser + statement executor
│   ├── expr.asm, float*.asm, str-engine.asm, vars.asm, arrays.asm, ...
│   ├── docs/               # behavioural specs
│   └── PROVENANCE.md
├── disk/                   # the disk-interface ROM (slot 3-1): Disk BASIC, FAT12, BDOS
├── cbios/                  # zerobas's copy of the C-BIOS source (BSD-2), edited in place
├── probes/                 # the black-box oracle harness (openMSX) and its probes
├── tests/                  # emulator-free unit tests (`make unit-test`)
├── tools/                  # build, patching, gate and measurement tools
├── docs/                   # specs, characterisations, tier-status.md
│   ├── keywords/           # one readable page per BASIC keyword — start here
│   └── concepts/           # the editor, numbers, memory, files, tape, disk, MSX-DOS
└── evidence/               # working evidence: probe outputs, knives, experiments
```
