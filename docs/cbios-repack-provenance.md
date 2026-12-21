<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# C-BIOS in zerobas — provenance of the merged main ROM

zerobas's main ROM (`build/zerobas-main-eu.rom`) is C-BIOS with zerobas's relocated BASIC merged in above
it. Since 2026-12-21 (Joost: the build change before the MSX2 work, D-CBIOSVENDOR) zerobas holds **its own
copy of the C-BIOS source** in [`../cbios/`](../cbios/), based on an upstream release
([`../cbios/UPSTREAM`](../cbios/UPSTREAM): C-BIOS 0.35, `fde59b7`) and edited in place
([`../cbios-repack/README.md`](../cbios-repack/README.md) lists the edits).

## What the firewall is about

zerobas's clean-room rule concerns the **reference** implementation it reimplements: the Microsoft / ASCII
MSX BASIC, BIOS and disk ROMs, MSXDOS.SYS and COMMAND.COM. None of their bytes or code enters this repo
([`../PROVENANCE.md`](../PROVENANCE.md), [`clean-room-audit.md`](clean-room-audit.md)).

C-BIOS is **not** that reference. It is a peer clean-room BIOS under BSD-2-Clause, graded B in
[`allowed-sources.md`](allowed-sources.md), and zerobas is its staging area: BIOS fixes are made here, then
C-BIOS takes them. Holding its source does not cross the firewall:

- **Licence.** C-BIOS's BSD-2-Clause notice is [`../cbios-repack/LICENSE.C-BIOS`](../cbios-repack/LICENSE.C-BIOS)
  and ships with every package that carries the compiled ROM (tools/make_dist.py copies it). The copy keeps
  C-BIOS's own file headers and copyright holders; zerobas's edits are BSD-2-Clause too.
- **What C-BIOS's source may be used for.** Building it, editing it, and naming its labels (the merge reads
  C-BIOS's symbol table: basic/cbios-abi.inc, tools/build_mainrom.py PATCH_SPEC). It is never a source of
  knowledge about the reference's internals: every BIOS behaviour zerobas fixes is measured black-box against
  the reference machines first, as for any other zerobas code.
- **Not copied:** `src/disk/` of upstream C-BIOS is C-BIOS's copy of zerobas's own disk ROM; zerobas builds that
  from [`../disk/`](../disk/).

## Before 2026-12-21

Until then the rule was decision D1: no C-BIOS bytes in the repo. zerobas kept its C-BIOS edits as patch
files applied to the user's C-BIOS checkout at a pinned commit, and shipped the merged ROM as an IPS / BPS patch
against a pristine C-BIOS ROM, with a proof that the patch payload carried only zerobas's bytes or `$00`. That
write-up, the patch files and the patch pair are in this repository's git history.
