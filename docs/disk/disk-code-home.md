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

### The cells and who claims them

A hook cell is five bytes in RAM. Claimed, it holds `F7 <slot> <lo> <hi> C9` (a CALLF into `disk.rom`); unclaimed it holds a bare `C9`. `install_hook` writes the stub; `HOOK_SLOT` holds this ROM's slot byte, taken from A as the first thing `init` does.

`install_basic_hooks` walks `hook_tab` (`disk/kernel-rdblk.asm`). A row is the cell's index in the hook area (cells are 5 bytes apart from `H_DSKO`, `$FDEF`) and its handler; `hookrow` refuses a cell that is off the step or out of range at assembly. The table has 35 rows:

| cells | handler |
|---|---|
| `H_NAME` `$FDF9`, `H_KILL` `$FDFE`, `H_COPY` `$FE08`, `H_FILE` `$FE7B` (FILES and LFILES) | `hk_name`, `hk_kill`, `hk_copy`, `hk_files` |
| `H_DSKF` `$FE12`, `H_DSKO` `$FDEF`, `H_DSKI` `$FE17` | `hk_dskf`, `hk_dsko`, `hk_dski` |
| `H_MKI` `$FE30`, `H_MKS` `$FE35`, `H_MKD` `$FE3A`, `H_CVI` `$FE3F`, `H_CVS` `$FE44`, `H_CVD` `$FE49` | `ms_mki`, `ms_mks`, `ms_mkd`, `ms_cvi`, `ms_cvs`, `ms_cvd` |
| `H_LSET` `$FE21`, `H_RSET` `$FE26`, `H_FIELD` `$FE2B`, `H_DGET` `$FE80` (GET and PUT) | `ms_lset`, `ms_rset`, `ms_fiel`, `ms_dget` |
| `H_PARD` `$FEB2`, `H_NODE` `$FEB7`, `H_NOFO` `$FE58`, `H_NULO` `$FE5D`, `H_GETP` `$FE4E`, `H_NTFL` `$FE62` | `ms_pard`, `ms_node`, `ms_nofo`, `ms_nulo`, `ms_getp`, `ms_ntfl` |
| `H_FILO` `$FE85`, `H_INDS` `$FE8A`, `H_BAKU` `$FEAD`, `H_EOF` `$FEA3`, `H_LOC` `$FE99`, `H_LOF` `$FE9E` | `ms_filo`, `ms_inds`, `ms_baku`, `ms_eof`, `ms_loc`, `ms_lof` |
| `H_BINS` `$FE71`, `H_BINL` `$FE76` | `ms_bins`, `ms_binl` |
| `H_ERRP` `$FEFD`, `H_FORM` `$FFAC` | `hk_errp`, `hk_format_gate` |
| `HPHYD` `$FFA7`, `H_RUNC` `$FECB` | `DSKIO_ENTRY` (a foreign host reaches DSKIO here), `hrunc_h` |

`SETF`, `SAVD`, `MERG` and `SAVE` are called by BASIC in the file statements but claimed by no disk ROM measured; this one leaves them too. `CALL` names reach this ROM through the expansion-ROM STATEMENT entry ($4004, the name in PROCNM), as on the reference. `hook-equate-check` holds `basic/sysvars.inc` and `disk/equates.inc` to the same value for each name.

`init` is phase 1 only: slot byte, the HIMEM claim, the hooks. Everything below `init_p2` runs from `H_RUNC`, as a stock disk ROM does it; see [disk-rom-host.md](../concepts/disk-rom-host.md).

### How a handler is entered and leaves

Every handler is entered and leaves as [disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md) measures it on the reference; this page does not repeat the tables. In short:

* **Statement hooks** (`NAME`, `KILL`, `COPY`, `FILES`, `DSKO$`, `FIELD`, `LSET`, `RSET`, `FORMAT`): HL = the text past the token. The handler parses by `CALBAS` into BASIC, and leaves through `NEWSTT` (statement done) or `ERROR` (`hk_err_exit`).
* **Function hooks** (`DSKF`, `DSKI$`, `MKI$`..`CVD`): the result in DAC / VALTYP, the call frame dropped, page 1 back on BASIC.
* **Channel hooks**: HL = the file block, PTRFIL = the block. A handler that answers drops the words BASIC pushed before the call (`ch_drop`, `ch_drophl`, `ch_dropall` with IY = the bytes; `chd_top` finds them under the inter-slot frame, 6 bytes or 14 from an expanded slot) and returns past BASIC's own device code.

While a handler runs, page 1 is `disk.rom`. It reaches BASIC through RAM, through `CALBAS` to the published entries, and, for two calls that are not BASIC's (the startup screen in `hrunc_h` and `CHGET`), through `calbak` (`disk/kernel-console.asm`).

Interrupts: the hook arrives with them off. Handlers that do sector work execute `ei`, and the driver restores the caller's interrupt state around each sector command, so `TIME`, `PLAY` and the traps keep running during a long load.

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

There is one FAT12 engine, assembled once, into `disk.rom`. Its source files live under `basic/`: `fat-prim-body.inc` (sector layer, mount, directory find, chain walk, allocation, wildcard match), `fat-delete-body.inc`, `fatio-body.inc` (the read cursor, `fat_io_find` and `fat_io_getbyte`), included by `disk/kernel-hooks.asm`. The write cursor (`FWR_*`) and the verb engines (`ms_bins`, the `FILO` record writer, `ms_ntfl`) are disk source (`disk/kernel-chanout.asm`, `kernel-hooks.asm`, `kernel-basent.asm`). `disk/fat.asm` holds the BDOS half and the pinned MSX-DOS entries, whose layout is fixed by `ds` padding to the entry addresses, and resolves to the same labels. BDOS and Disk BASIC are two callers of the one engine, so the FAT state (the geometry cells, the running cluster, `FAT_FIRSTCLUS`, `FAT_FILESIZE`, the write cursor `FWR_*`) is `disk.rom`'s own and main holds none.

The bodies are written against neutral buffer names, `FAT_DBUF` (the data sector) and `FAT_MBUF` (the FAT and directory metadata sector), and against `FWR_*` for the write cursor. Each context binds them with an `equ` that emits no bytes: `disk/equates.inc` binds `FAT_DBUF` to `SECTOR_BUF` and `FAT_MBUF` to `WBUF`; `basic/sysvars.inc` binds them to `FSECTOR_BUF` and `FWBUF`. A body must never spell `FSECTOR_BUF` or `FWBUF` in code: those names are main's, imported into `disk.rom` through the generated ABI, and a body using one assembles without error while naming a buffer no fill ever targets whenever the two contexts disagree on an address. `make shared-body-check` fails on any such reference in code (comments, `equ` definitions and the binding files are exempt) and also fails on a `.inc` under `basic/`, `sub/` or `disk/` that no source includes.

A body that reaches main does so only through the routes in section 2. `tools/check_tenant_closure.py --disk` (run by `make basic-reloc`) requires every main routine the disk code calls by absolute address to close entirely below `$4000`, because main page 1 is switched out while `disk.rom` runs. The routines, cells and call-back targets disk code may use are the lists in `tools/gen_resident_abi.py`; `make diskrom-abi-check` rebuilds the include and diffs it.

The DSKIO error mapping is part of the body: a DSKIO failure is mapped to an MSX error code and left in `DISKOP_ERR`, because the engine reaches the drive by a local `call dskio`; the handler then leaves through `ERROR` with that code.

## 5. RAM

Addresses are in [ram-map.md](../ram-map.md); this section says which cells the handlers and the stream use and why each overlay is safe.

**Cells shared with main.** `DISKOP_ERR` (the code a failure is raised with) and `DISK_FCB_NAME` (the 8.3 name block) are main's cells, imported into `disk.rom`; the other main cells the disk code reads or writes directly are generated into `disk/basic-resident-abi.inc`, so that none is re-declared by hand. Shared cells whose users exclude each other say so where they are declared: `FILES_ENTIDX` sits on `IN_RDLEN` because a directory listing and a file read cannot overlap.

**The stream cursor.** `fat_io_getbyte` keeps its state in RAM, not registers, because every DSKIO is a CALSLT that clobbers them: `FREAD_LEFT` (file bytes undelivered, 4 bytes) and `FREAD_OFF` (the index in `FAT_DBUF`, 2 bytes). They are aliased onto the per-call BDOS RDBLK scratch (the cells between `WRBLK_NEXTCLUS` and `FAT_PARITY`), declared as aliases so they cannot drift from the block they share. This is safe because a tokenised `LOAD` or `BLOAD` reaches the disk through a single hook call and so cannot be inside a BDOS `$27` read, and every other user of the block seeds it before reading it. `disk/disk.asm` asserts the neighbours. They are not main's channel-context cells: a disk-side loader writing those would write into main's channel staging area from another slot.

**The BDOS write block** (`BDOS_WRCLUS` and the others) overlays the RDBLK block under the same per-call rule; `disk.asm` asserts the overlay is exact, that `DIRSEC`/`DIROFF` lie over `DONE`/`DST` only, and that `FREAD_*` stay clear of their neighbours.

**The buffer pair.** `disk.rom`'s `SECTOR_BUF` is main's `FSECTOR_BUF` and its `WBUF` is main's `FWBUF`: one data buffer and one metadata buffer, at the CF-3300's addresses, with the metadata buffer directly below the data buffer and the 3-sector FAT image directly below that. `disk/disk.asm` asserts both equalities, that the data buffer follows the metadata buffer, that the cell block sits above the buffers and below the diskless ceiling, and that the data buffer ends below `P1_BLIT`. Sharing is safe for these reasons:

* No channel's data is held in either buffer between hook calls (section 3). A handler fills what it needs inside its call.
* The one exception is a random-file `PUT`, which may leave its last sector unwritten in `FAT_MBUF`, tagged by `RND_HSEC`. Every engine sector read first checks the tag (`rh_check`): it serves the held sector from the buffer or writes it out, so no other read overwrites it unwritten.
* The cassette buffers lie inside the two disk buffers, and a cassette load does no disk I/O. `ram-map.md` marks every such overlay in its `inside` column.
* Outside the contract: BDOS (`$F37D`) and `PHYDIO` called from a user's machine code while a BASIC file is open.

The raw-sector buffer behind `DSKI$` / `DSKO$` is a different one: `DSKBUF_PTR` points at `FWBUF`, never at `FSECTOR_BUF`, so a raw sector verb cannot overwrite an open channel's staged data.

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
