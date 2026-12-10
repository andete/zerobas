<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Where the disk code runs, and how main hands over to it

How the disk code came to live in `disk.rom` rather than in the main ROM, and how each move was measured and decided, is in [spec-diskcode-eviction.md](../archive/spec-diskcode-eviction.md). This page says what the code does now.

Related pages, not repeated here: the hook convention this ROM answers (entry registers, exits, the file block, the order of the hooks per statement) is [disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md); the reference machine's slot and expansion protocol is [expansion-protocol.md](../archive/disk/expansion-protocol.md); the kernel ABI is [spec-diskrom-kernel.md](../archive/disk/spec-diskrom-kernel.md); the user-level picture is [disk.md](../concepts/disk.md) and the host side of INIT is [disk-rom-host.md](../concepts/disk-rom-host.md); addresses are in [ram-map.md](../ram-map.md).

## 1. The rule

`main.rom` plus `sub.rom` together are zerobas's BASIC ROM; `disk.rom` is its disk ROM. Nothing about where a byte lives may depend on whether it landed in main or in sub.

**Lives in `disk.rom`:** everything that touches the volume. That is mount, root-directory search, the FAT12 chain walk, allocation, the sector loop, the byte loop that sits on the sector cursor, the per-channel FCB state of every open disk file, and the `NAME`, `KILL`, `COPY` and `FILES` bodies. Where the reference does the loop inside its disk ROM, so does zerobas.

**Stays in BASIC:** what only BASIC can do. The disk ROM reaches it through BASIC's published entries (`CALBAS` into `FRMEVL` $4C64, `GETBYT` $521C, `FRMQNT` $542F, `PTRGET` $5EA4, `FRESTR` $67D0, `CHRGTR` $4666, the Math-Pack's `FRCSNG` $2FB2) and leaves through `NEWSTT` $4601 or `ERROR` $406F, as a stock disk ROM does ([disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md), "Addresses BASIC publishes").

* Evaluating a filespec or any other expression: the handler calls `FRMEVL` and friends; it has no evaluator of its own.
* Raising an error: `E` := the code, `ERROR` (`hk_err_exit`), which resets the stack and discards the disk ROM's frame.
* The channel layer every device shares: `OPEN`'s clauses, `PRINT #`'s formatting, `INPUT #`'s item parse, `CLOSE`, the line loop of `MERGE` and ASCII `LOAD`, and the device and cassette channels.

**Why the byte loop is in `disk.rom` and not in BASIC:** a crossing per byte costs far more than the work it carries. Measured on the tokenised `LOAD` (`scratchpad/loadrun_probe.py`), leaving the cursor behind and crossing per byte costs 1.72 times the whole load. So a loop moves to its cursor and the cursor never moves to the loop: `BINL`, `BINS`, `BSAVE` and `BLOAD` move a whole file in one crossing. The per-byte crossings that remain (`FILO`, `INDS`) are BASIC's own, as on the reference.

**Why a diskless machine needs no second build:** the diskless machine is the same `main.rom` and `sub.rom` with slot 3-1 empty. Every disk hook cell is then a bare `RET`, and BASIC's own code gives the reference's answer for an unclaimed cell.

**zerobas's own BASIC.** The disk ROM has one set of handlers, in MS-BASIC's convention, and no private entry for zerobas BASIC (Joost, 2026-12-08: "we cannot have private crossings"). zerobas BASIC is being changed to call the hooks as MS-BASIC does ([spec-main-mschain.md](../spec-main-mschain.md)); until it does, its disk `OPEN`, `SAVE`, `LOAD`, `MERGE`, `BSAVE` and `BLOAD` stop with "Illegal function call". A foreign MS-BASIC (the VG-8020's) runs every disk statement on this ROM: `make foreignbasic-acceptance`.

## 2. The hooks

Moved to the disk ROM's own docs: the cells, `hook_tab` and how a handler is entered and leaves are [How a disk ROM plugs into MSX BASIC](../../disk/docs/overview/basic-hooks.md), "Our implementation". `init` is phase 1 only (slot byte, the HIMEM claim, the hooks); the rest runs from H.RUNC: [Boot and INIT](../../disk/docs/overview/boot-and-init.md).

## 3. Where each statement's work runs

All disk handlers are in `disk/kernel-*.asm` and `disk/fat.asm`; the FAT bodies they call are in section 4. The order in which BASIC calls the hooks for each statement is [disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md), "Sequence per operation".

**`OPEN` and `CLOSE`.** `ms_pard` takes a drive prefix (`A:`), `ms_node` names the device, `ms_nulo` opens the file in the block BASIC chose (E = the mode: 1 input, 2 output, 4 random, 8 append, $80 a tokenised SAVE) and fills the block's header; `ms_nofo` reads `LEN=` for a random file. `ms_ntfl` closes: it writes the partial record, the directory entry and the FAT.

**`PRINT #`, `INPUT #`, `LINE INPUT #`, `INPUT$`, `EOF`, `LOC`, `LOF`.** One byte per `FILO` or `INDS`; the record goes to disk when it fills at 256 bytes, and a full disk fails at the record that does not fit. `INDS` holds the byte after the one it returns at block +3; `ms_baku` puts a byte back there. A refill is 256 bytes read through the FCB's own running cluster, with no re-mount and no re-find.

**`GET`, `PUT`, `FIELD`, `LSET`, `RSET`.** `ms_dget` parses the record number and moves the record between the block's buffer (+9) and the file. `FIELD` points string descriptors into that buffer; `LSET` and `RSET` copy into them.

**Tokenised `LOAD` and `RUN "file"`.** `ms_nulo` reads the first byte: `$FF` marks a tokenised file and sets block +7 to $80, which sends BASIC to `BINL`. `ms_binl` reads the program straight to its final address, one DSKIO per full sector, then closes the file and has BASIC run `:CLEAR` (`LOAD`) or `:RUN` (`LOAD ,R`) as a direct-mode line. An ASCII file goes through `INDS`, byte by byte, into BASIC's own line loop.

**Tokenised `SAVE`.** `ms_bins` writes $FF and the program text in one crossing, then its own `GETP` and `NTFL`. `SAVE ,A` is an output file written through `FILO`.

**`BSAVE` and `BLOAD`.** BASIC has no hook for them. `ms_pard` changes the return word of BASIC's name parse for these two statements and a disk name only, so the parse returns into `disk/kernel-binio.asm`, which reads the arguments (`FRMQNT`) and moves the bytes ([disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md), "BSAVE and BLOAD").

**`NAME`, `KILL`, `COPY`, `FILES`, `LFILES`.** Each body is entirely in `disk.rom`: `hk_kill` mounts, refuses a file open on any channel (64, wildcards included), then loops `fat_delete`; `hk_name` looks the old file up, refuses an open one (64) before a taken new name (65), then stamps the directory entry in place; `hk_copy` checks both names for open files and copies a sector run at a time.

**`DSKF`, `DSKI$`, `DSKO$`.** `DSKI$` and `DSKO$` read their arguments by `FRMEVL` and move one sector between the buffer whose address is at $F351 and the disk with this ROM's own DSKIO.

**`AUTOEXEC.BAS`.** On a foreign BASIC, `hrunc_tail` leaves `RUN` in BASIC's line buffer and jumps into BASIC's direct mode, as the references do; the references write `RUN"AUTOEXEC.BAS` there when the disk has the file ([disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md), "The hand-over at boot"), and this ROM does not yet, so `AUTOEXEC.BAS` does not run at boot (D-FOREIGNCHAN). On zerobas's main ROM, `hrunc_tail` returns to main, whose `autoexec_run` (`basic/cload.asm`) is off until main calls the hooks.

**The FCB row.** Each open disk file has a 37-byte MSX-DOS FCB in the RAM the disk ROM claims below HIMEM; `dout_blk` (`disk/kernel-chanout.asm`) relates it to BASIC's 265-byte block through `FILTAB`. The record (256 bytes) is the block's +9; +6 is the position in it. No channel's data is held in the sector buffers between hook calls: each handler fills what it needs from the row.

## 4. The shared FAT bodies

Moved: [The FAT engine](../../disk/docs/overview/fat-engine.md).

## 5. RAM

Moved: [How the disk code shares its RAM](../../disk/docs/overview/ram-sharing.md). Addresses are in [ram-map.md](../ram-map.md).

## 6. Gates

| gate | what it holds |
|---|---|
| `make shared-body-check` | every body is assembled by some source; no body spells a per-ROM buffer name in code (section 4) |
| `make hook-equate-check` | the two `H_*` blocks agree (section 2) |
| `make diskrom-abi-check` | `disk/basic-resident-abi.inc` matches the current main build, so a low-region move cannot leave disk code calling stale addresses |
| `make basic-reloc` | disk walls, the resident-ABI checks, `check_tenant_closure.py --disk`, dead-code and the free-space figures; run it instead of quoting a wall |
| `make ram-map-check`, `make ram-claim-check` | declared extents and claims, and the cross-ROM overlay table |
| build-time asserts in `disk/disk.asm` and `disk/init.asm` | buffer equalities and order, cell blocks clear of buffers, the overlay and neighbour rules of section 5; a violation is an undefined `db` label |
| `make diskbasic-acceptance` | every disk verb as a differential against the CF-3300 |
| `make nodisk-acceptance`, `make nodiskverbs-acceptance` | the diskless machine answers what the reference's diskless machine answers, from the unclaimed cell, and the file verbs fall to tape or the right error |
| `make foreignbasic-acceptance` | every disk statement under a foreign MS-BASIC (the VG-8020) on this `disk.rom`, against the reference |
| `make diskalias-acceptance` | BASIC's cells survive a disk access |
| `make fat-error-acceptance` | a nonexistent name reaches the error disposition and comes back with CF set |
| `make wrblkalt-acceptance`, `make bdos-acceptance` | BDOS block writes on two FCBs held apart; the MSX-DOS surface |
| `make unit-test` | the disk-side unit tests; `tests/test_hk_dpbload.py` and its users tested the removed `$FE5D` selector and wait on zerobas BASIC's side ([spec-main-mschain.md](../spec-main-mschain.md)) |
