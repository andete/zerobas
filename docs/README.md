<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The documentation

← [zerobas](../README.md)

## To use zerobas

| | |
|---|---|
| [Quickstart](../QUICKSTART.md) | getting it to run in openMSX |
| [Keyword pages](keywords/README.md) | what each word of BASIC does, with an example and every error |
| [Concept pages](concepts/README.md) | what is more than one word: the screen editor, numbers, files, tape, disk, music, kanji |
| [Generations and countries](concepts/generations.md) | where the same program does something else on another MSX |
| [Known differences](known-differences.md) | where zerobas does something else than an original MSX |

## To write programs in machine code

| | |
|---|---|
| [The BIOS, call by call](bios/index.md) | the MSX1's main ROM, measured on original machines in openMSX |
| [What MSX2 and MSX2+ add](msx2/index.md) | their main ROM and sub-ROM |
| [What the turbo R adds](turbor/index.md) | |
| [The disk ROM](../disk/docs/README.md) | its BIOS entries, hooks, BDOS functions and fixed addresses |
| [Adding to BASIC](concepts/extension-hooks.md) | statements of your own |
| [The memory map](concepts/memory-map.md) | where BASIC keeps things |

## To work on zerobas

| | |
|---|---|
| [What it is for](../MISSION.md) and [how to contribute](../CONTRIBUTING.md) | |
| [How the work is done](roadmap.md) | priorities and standing decisions |
| [Building, running and checking](building.md) | what to install, the `make` targets, where things are |
| [Development](dev-workflow.md) | from a change to its proof; [the tools](tools.md), [the test machines](openmsx-harness.md) |
| [Which machines are built](variants.md) and [where BASIC sits in the ROM](basic-placement.md) | |
| [Clean room, authorship and licence](clean-room.md) | the rules every line follows |
| [Which sources may be used](allowed-sources.md) and [where each fact comes from](../PROVENANCE.md) | |
| [How each word stands](tier-status.md) | generated from measurements |
| [How a statement's page is made](spec-method.md) | rules that a test runs on the original machine and on ours |
| [The RAM cells BASIC uses](ram-map.md) and [every cell, read and written by what](ram-atlas.md) | both generated |
| [The number routines](mathpack.md) and [what `GOSUB` and `FOR` keep on the stack](control-stack.md) | how they are built |
| [Addresses inside the ROM that programs call](game-internal-addresses.md) | |
| [Which files come from C-BIOS](cbios-provenance.md) and [what makes the build portable](portability.md) | |

## Working notes

[archive/](archive/README.md) holds the notes from the time something was built or measured. The names say what kind:
`spec-…` a design, `…-characterization` what an original machine did, `decision-…`, `plan-…`, `…-scout-…` what was considered.
They are kept because the code and the evidence refer to them. They are not brought up to date, so where one says something else than
the pages above, the pages above are right.
