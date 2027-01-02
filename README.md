# zerobas

**Where new parts of [C-BIOS](https://cbios.github.io), the free MSX BIOS, are written, tested and documented before they go into it.**
At the moment that is MSX BASIC, for MSX1, MSX2, MSX2+ and turbo R. The disk ROM, the cassette routines and many BIOS calls went the same way.

- **A staging area.** What works here moves to C-BIOS at one of its releases. If you want a free BIOS for your emulator, use C-BIOS;
  come here for what is not in [a release of it](https://github.com/cbios/cbios/releases) yet. BASIC and the disk ROMs are in C-BIOS already.
- **A testing ground for documentation.** How the original system software behaves is found out by testing it, never by reading its code,
  and written down for anyone to use.

## Try it

1. Download `zerobas-openmsx.zip` from the [nightly release](https://github.com/andete/zerobas/releases/tag/nightly).
2. Unzip it into openMSX's user folder.
3. Pick a machine, for example *zerobas_MSX2_EU*.

You need no other ROMs. [QUICKSTART.md](QUICKSTART.md) has the details and a first program.

## What works

| | |
|---|---|
| **BASIC** | the whole language of each generation: numbers, strings, graphics, sprites, sound, `ON ... GOSUB` traps, error handling |
| **MSX2 and up** | their screen modes and statements; FM music and kanji on MSX2+ and turbo R |
| **Storage** | cassette, Disk BASIC and MSX-DOS, version 1 and version 2 |
| **Machines** | four generations; European, Japanese, Brazilian and international; with and without a disk drive |

The differences from the original machines are on one page: [known differences](docs/known-differences.md). They were found by running both in openMSX, not on real hardware.

## Read more

| You want to know | Page |
|---|---|
| what a BASIC keyword does, with an example and its errors | [keyword pages](docs/keywords/README.md) |
| how the editor, numbers, memory, files, tape or disk work | [concept pages](docs/concepts/README.md) |
| everything else that is documented | [all documentation](docs/README.md) |
| how to build it, and how it is tested | [building](docs/building.md) |
| how to help | [CONTRIBUTING.md](CONTRIBUTING.md), [TODO.md](TODO.md) |
| why the documentation counts as much as the code | [MISSION.md](MISSION.md) |

## Clean room

The code and source of the original ROMs are never read, by people or by tools. Every fact comes from a published interface or from what an
original ROM answers in openMSX, and says which. [The rules, the allowed sources and the use of AI](docs/clean-room.md).

## License

[BSD 2-Clause](LICENSE), for code and documentation, as C-BIOS, whose source is in [`cbios/`](cbios/) under
[its own notice](LICENSE.C-BIOS). No patents are claimed. [More about the licence](docs/clean-room.md#license).
