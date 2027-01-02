<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Study: an assembler with a linker, or stay on pasmo?

Status: **decided 2026-12-07: stay on pasmo, build the placer.** Joost asked for "a short pro - con study of using
an assembler with linker vs sticking to pasmo" and, on reading it: "yes, go with the recommendation". The strict
check was done (`make asm-strict-check`); since 2026-12-21 zerobas's pasmo fork makes those failures errors
(`make pasmo-fork`, `--no-overwrite`). D-SPACETOOL step 2 is next.

## The problem

pasmo has no linker. A routine's address is set by where its source sits in the include order. Our ROMs have
pinned entry addresses (72 in the disk ROM), so the source follows ROM address order. One topic is then spread
over several files: the RANDOM engine sits in five of the 13 kernel files. Moving code between the holes around
the pins is a large share of the work ([D-SPACETOOL](../../todo/open/D-SPACETOOL.md)).

**A linker alone does not fix this.** A linker joins object files, but someone still has to say where each
section goes. What we need is a *placer*: something that packs movable code into the holes between fixed
addresses. Of the usual Z80 toolchains, only WLA-DX does that by itself.

## The candidates (from their documentation; none is installed here, none was tried)

| Tool | Places code around pins? | Syntax distance from pasmo |
|---|---|---|
| WLA-DX (`wla-z80` + `wlalink`) | **yes**: FORCE sections at fixed addresses, FREE sections packed into the gaps | large: `.DB` / `.ORGA` / `.SECTION`, a memory map declared up front |
| z88dk `z80asm` | no: sections and libraries, but each section gets its own `ORG` by hand | small (`DEFB`, `DEFS`, Zilog mnemonics) |
| SDCC `sdasz80` + `sdld` | no: areas placed with `-b area=addr` by hand | large (`.area`, `.db`, `#n` immediates) |
| sjasmplus | no linker; adds `ASSERT`, modules, local labels | small; C-BIOS already lists sjasm as an option |
| pasmo + our own placer ([D-SPACETOOL](../../todo/open/D-SPACETOOL.md) design A) | yes, once built: it writes `org` addresses into a committed `layout.inc` | none |

## For switching

- **Source by topic.** With a placer, a file holds one topic. [D-KERNELTOPIC](../../todo/open/D-KERNELTOPIC.md)
  would come free, and so would the [D-FILESIZE](../../todo/open/D-FILESIZE.md) splits.
- **No hand moves.** Freeing a byte anywhere makes it usable everywhere. Today a fix can touch five files to make
  room.
- **Loud failures.** Overflow and overlap become link errors. pasmo accepts all of these with exit code 0:
  - overlapping `org`s;
  - a negative `ds`;
  - an empty image;
  - under 0.5.3, an `equ` of a later label, which assembles as 0.

  Each needed a check of our own, and those checks are part of why the gates are heavy.
- **Separate assembly and map files.** These come with every candidate.

## Against switching

- **Translation size.** The product source is about 89,000 lines: basic 46k, disk 15k, sub 27k, tape 1k. The
  probes add about 86,000 more. WLA-DX, the only candidate that places code by itself, has the largest syntax
  distance.
- **The tool layer is built on pasmo's output.** About 280 Python files mention a `.sym` file: tests, tools,
  probes and scratchpad scripts. `space_profile.py` and two others read pasmo's `-d` trace. Every audit, the
  dead-code check and the knives would have to be rebased.
- **C-BIOS.** C-BIOS builds with pasmo (`Z80_ASSEMBLER?=pasmo`), and what we port upstream must be plain source
  they can take. On another assembler, every port becomes a translation.
- **CI and users.** CI deliberately builds with the distribution's pasmo 0.5.3 (D-PASMO053), and the
  quickstart needs only pasmo and python3. Whether WLA-DX is packaged on the same distributions is not checked.
- **Byte-identical proof is lost once.** The first build on a new toolchain can be checked against today's ROMs
  byte for byte. After the first repack it cannot, so the knives and gates carry the proof from then on.
- **It does not create bytes.** The disk ROM has 65 B free (D-SPACETOOL step 1, 2026-12-05; re-run before quoting
  it). A placer saves labour, not room.

## Recommendation

**Stay on pasmo and build the placer** (D-SPACETOOL design A). It gives the main benefit, topic-ordered source
with no hand moves, and keeps:
- C-BIOS compatibility;
- the CI and quickstart story;
- every `.sym` and trace tool.

Two smaller steps are worth taking either way:
- **A strict check over pasmo's trace.** It would turn overlapping `org`s and a negative `ds` into hard errors,
  about 20 lines.
- **D-SPACETOOL step 2 first.** It measures what packing would gain before anyone builds a placer.

**When to revisit:** if step 2 shows that a placer over pasmo cannot work, for example if `jr` reach or
fall-through constraints defeat the fixpoint. Then the cheap test is WLA-DX on the disk ROM alone: reach a
byte-identical image and count what had to change. That runs only on Joost's word.
