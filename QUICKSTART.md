<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Quickstart — run zerobas in openMSX

zerobas is where the MSX BASIC of [C-BIOS](https://cbios.github.io) is made, for MSX1, MSX2, MSX2+ and turbo R. C-BIOS's releases have it, and openMSX comes
with C-BIOS. This page is for trying what is newer than that. It runs in the [openMSX](https://openmsx.org/) emulator and needs no other ROMs.

## 1. Get openMSX

Install openMSX from [openmsx.org](https://openmsx.org/) (on Debian / Ubuntu:
`sudo apt-get install openmsx`). **Start it once** and close it: that creates
its user folder — `~/.openMSX` on Linux and macOS, `Documents\openMSX` on
Windows.

## 2. Get zerobas — download it

Download **`zerobas-openmsx.zip`** from the
[nightly release](https://github.com/andete/zerobas/releases/tag/nightly) and
unpack it. Copy its folder `share` into openMSX's user folder, merging it with
the `share` folder already there.

That adds 36 machines, four extensions and their ROMs, and changes nothing else.

The nightly is rebuilt from every change to zerobas. It is checked by the unit
tests on GitHub, and against recorded answers of the original machines. The comparison with those machines
themselves runs on the developers' computers, because it needs their system ROMs.

<details>
<summary>Or build it yourself</summary>

You need `make`, `python3`, the [pasmo](https://pasmo.speccy.org/) Z80 assembler
(0.5.3 or newer) and openMSX.

| OS | |
|----|---|
| **Debian / Ubuntu** | `sudo apt-get install make python3 pasmo openmsx` |
| **macOS** | `make` and `python3` come with the Xcode command-line tools; pasmo built from [source](https://pasmo.speccy.org/) |
| **Windows** | `python3` from python.org; `make` and `pasmo` through [MSYS2](https://www.msys2.org/), Git Bash or WSL |

Optional: `make pasmo-fork` builds zerobas's [pasmo fork](https://github.com/andete/pasmo) (pasmo 0.5.5
with stricter errors, same syntax) at the commit zerobas pins; the build then uses it instead of the
pasmo on your PATH. It needs `git` and a C++ compiler.

```sh
git clone https://github.com/andete/zerobas.git
cd zerobas
make
make install-openmsx
```

`make install-openmsx` builds the same folder as the download (in
`build/dist/`, and `build/zerobas-openmsx.zip`) and copies it into openMSX's
user folder. If openMSX keeps that folder somewhere else:
`python3 tools/make_dist.py --install --user <folder>`.

</details>

## 3. Run it

Start openMSX and choose a zerobas machine in its **Machine** menu:

| Machine | What it is |
|---|---|
| **zerobas_MSX1_EU** | an MSX1 |
| **zerobas_MSX2_EU** | an MSX2 |
| **zerobas_MSX2P_JP** | an MSX2+ |
| **zerobas_MSXTR_JP** | an MSX turbo R |

The end of the name is the country: `_EU` Europe, `_JP` Japan, `_BR` Brazil, and
no country for the international machine. Every generation has all four, and MSX1 and MSX2 also
have an Arabic one, `_AR`.

With `_DISK` behind it (`zerobas_MSX2_EU_DISK`) the machine has a disk drive:
insert a disk image as drive A from the **Media** menu (`test720.dsk`, in the
download and in `disk/` after a build, has a few files on it). An MSX1 with a
drive asks for the date first: press Enter. The extensions put a disk drive, two drives, MSX-DOS 2 or FM music in another machine.

From a terminal the same is:

```sh
openmsx -machine zerobas_MSX1_EU
```

```sh
openmsx -machine zerobas_MSX1_EU_DISK -diska test720.dsk
```

At the `Ok` prompt, try:

```basic
10 FOR I=1 TO 5
20 PRINT I*I;
30 NEXT
RUN
```

and, on the disk machine, `FILES` to list the disk.

## 4. What to expect, and where to report

zerobas aims to behave exactly like an original MSX of the same generation: a Philips VG-8020 for MSX1, a
National CF-3300 for its Disk BASIC, and others for MSX2, MSX2+ and turbo R. What each word of BASIC does is in
[docs/keywords/](docs/keywords/README.md); how the machine works underneath is in
[docs/concepts/](docs/concepts/README.md). What differs is in
[Known differences](docs/known-differences.md).

Found something that differs from a real MSX? Open an issue at
<https://github.com/andete/zerobas/issues> with the BASIC you typed, what zerobas
showed, and — if you know it — what a real MSX shows.

## Going further

- `make unit-test` — the emulator-free unit tests; no openMSX needed.
- The full check compares zerobas with the reference machines running in
  openMSX, which needs your own copies of their system ROMs. See
  [How it is checked](docs/building.md#how-it-is-checked).
