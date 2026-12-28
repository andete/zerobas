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
| [The plan for the first release of BASIC](basic-release-plan.md) | what is done and what is not |
| [The release notes](release-notes.md) | what C-BIOS with BASIC brings |
| [How the work is done](roadmap.md) | priorities and standing decisions |
| [Building, running and checking](building.md) | what to install, the `make` targets, where things are |
| [Development](dev-workflow.md) | from a change to its proof; [the tools](tools.md), [the test machines](openmsx-harness.md) |
| [Which machines are built](variants.md) and [where BASIC sits in the ROM](basic-placement.md) | |
| [Clean room, authorship and licence](clean-room.md) | the rules every line follows |
| [Which sources may be used](allowed-sources.md) and [where each fact comes from](../PROVENANCE.md) | |
| [How each word stands](tier-status.md) | generated from measurements |

## Working notes

Everything else in this folder is a note from the time something was built or measured. The names say what kind:
`spec-…` a design, `…-characterization` what an original machine did, `decision-…`, `plan-…`, `…-scout-…` what was considered.
They are kept because the code and the evidence refer to them. They are not brought up to date, so where one says something else than
the pages above, the pages above are right. Older ones are in [archive/](archive/).
