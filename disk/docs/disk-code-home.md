<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Where the disk code runs, and how main hands over to it

How the disk code came to live in `disk.rom` rather than in the main ROM, and how each move was measured and decided, is in [spec-diskcode-eviction.md](../../docs/archive/spec-diskcode-eviction.md). This page says what the code does now.

Related pages, not repeated here: the reference machine's measured protocol (the `$FE5D` crossing, the open-mode codes, the disk ROM owning the sector loop, its RAM-resident code) is [expansion-protocol.md](expansion-protocol.md) section 8; the channel protocol is [file-channel-protocol.md](file-channel-protocol.md); the kernel ABI is [spec-diskrom-kernel.md](spec-diskrom-kernel.md); the user-level picture is [disk.md](../../docs/concepts/disk.md) and the host side of INIT is [disk-rom-host.md](../../docs/concepts/disk-rom-host.md); addresses are in [ram-map.md](../../docs/ram-map.md).

## 1. The rule

`main.rom` plus `sub.rom` together are zerobas's BASIC ROM; `disk.rom` is its disk ROM. Nothing about where a byte lives may depend on whether it landed in main or in sub.

**Lives in `disk.rom`:** everything that touches the volume. That is mount, root-directory search, the FAT12 chain walk, allocation, the sector loop, the byte loop that sits on the sector cursor, the per-channel FCB state of every open disk file, and the `NAME`, `KILL`, `COPY` and `FILES` bodies. Where the reference does the loop inside its disk ROM, so does zerobas.

**Stays in main (or sub):** what only BASIC can do.

* Evaluating a filespec or any other expression (`fname_expr`, `parse_disk_fcb`, `pdfcb_resume`). A disk handler asks main for an evaluation by call-back; it never evaluates one itself.
* Raising an error. A fault is reported by status (`DISKOP_STATUS`, with the mapped code in `DISKOP_ERR`) and main raises it with `disk_error` / `raise_error`. The whole-statement hooks in section 3 raise through a call-back into BASIC's `ERROR`, which resets the stack and discards the disk ROM's frame.
* The tokeniser and the line loop of `MERGE` and ASCII `LOAD`; the line walk, relink and commit of a tokenised `LOAD`; the `,R` hand-off of `BLOAD`.
* Device and cassette channels, `init_filechan`, and the channel table's readers that serve non-disk channels.
* The presence gate: `chan_gate` / `chan_gate_bare` and `diskslot_test`.

**Why the byte loop is in `disk.rom` and not in main:** a crossing per byte costs far more than the work it carries. Measured on the tokenised `LOAD` (`scratchpad/loadrun_probe.py`), leaving the cursor behind and crossing per byte costs 1.72 times the whole load. So a loop moves to its cursor and the cursor never moves to the loop. The one place zerobas crosses per byte on purpose is the ASCII-program path (section 3), because there the reference crosses per byte too.

**Why a diskless machine needs no second build:** the diskless machine is the same `main.rom` and `sub.rom` with slot 3-1 empty. Every disk hook cell is then a bare `RET`, and the gate turns that into the reference's answer. There is no disk-resident conditional assembly in main. The only disk text left in main is the hook stub at each verb (`ld hl,H_x` / `call chan_gate`) and the status decoding.

## 2. The crossing

### The cells and who claims them

A hook cell is five bytes in RAM. Claimed, it holds `F7 <slot> <lo> <hi> C9` (a CALLF into `disk.rom`); unclaimed it holds a bare `C9`, which returns and crosses nothing. `install_hook` writes the stub; `HOOK_SLOT` holds this ROM's slot byte, taken from A as the first thing `init` does.

`install_basic_hooks` walks `hook_tab` (`disk/kernel-rdblk.asm`). A row is the cell's index in the hook area (cells are 5 bytes apart from `H_DSKO`, `$FDEF`) and its handler; `hookrow` refuses a cell that is off the step or out of range at assembly. The table has 26 rows:

| cells | handler |
|---|---|
| `H_DSKF` `$FE12`, `H_DSKO` `$FDEF`, `H_DSKI` `$FE17` | `hk_dskf`, `hk_dsko`, `hk_dski` |
| `H_MKI` `$FE30`, `H_MKS` `$FE35`, `H_MKD` `$FE3A`, `H_CVI` `$FE3F`, `H_CVS` `$FE44`, `H_CVD` `$FE49` | `hk_mki`, `hk_mkfloat`, `hk_cv` |
| `H_NAME` `$FDF9`, `H_KILL` `$FDFE`, `H_COPY` `$FE08`, `H_FILE` `$FE7B` (FILES and LFILES) | `hk_name`, `hk_kill`, `hk_copy`, `hk_files` |
| `H_LSET` `$FE21`, `H_RSET` `$FE26`, `H_FIELD` `$FE2B` | `hk_lrset` (both), `hk_field` |
| `H_CHOUT` `$FE85`, `H_CHCLOSE` `$FE62`, `H_DGET` `$FE80`, `H_CHIN` `$FE8A` | `hk_chout_e`, `hk_chclose_e`, `hk_dget`, `hk_chin` |
| `H_FOPEN` `$FE5D` | `hk_dpload` (the dispatcher, below) |
| `H_ERRP` `$FEFD`, `H_FORM` `$FFAC`, `H_SYST` `$FDF4` | `hk_errp`, `hk_format_gate`, `hk_system` |
| `HPHYD` `$FFA7`, `H_RUNC` `$FECB` | `DSKIO_ENTRY` (a foreign host reaches DSKIO here), `hrunc_h` |

`H_SYST` is zerobas's own choice of cell (the reference finds `CALL` handlers through the ROM header). `H_FOPEN` is named for its class, not a verb: it is the cell every file-opening operation reaches, as on the reference. `hook-equate-check` holds `basic/sysvars.inc` and `disk/equates.inc` to the same value for each name, because the BASIC side consults a cell and the disk side claims it.

`init` is phase 1 only: slot byte, the HIMEM claim, the hooks. Everything below `init_p2` runs from `H_RUNC`, as a stock disk ROM does it; see [disk-rom-host.md](../../docs/concepts/disk-rom-host.md).

### What crosses at `$FE5D`

On the reference the crossing carries an open mode in `DE` and a per-family pointer in `IX` ([expansion-protocol.md](expansion-protocol.md) section 8.2). zerobas owns both sides of its crossing and does not reproduce that register contract. It carries the operation in a RAM selector:

* `FOPEN_SEL` is the same cell as `DISKOP_OP`. Main writes it, crosses, and reads `DISKOP_STATUS` after. `chan_gate` stores the caller's A into it as the last thing before the jump through the cell, so nothing may marshal through `DISKOP_OP` between the store and the crossing.
* `hk_dpload` dispatches on it. Values: `FOPEN_SEL_LOAD` `$4C`, `_SAVE` `$53`, `_BSAVE` `$42`, `_BLOAD` `$5A`, `_AOPEN` `$41`, `_GETB` `$47`, `_OCHK` `$4F`, `_MAKE` `$4D`, `_APND` `$50`, `_RAND` `$52`, `_INP` `$49`, `_AUTO` `$58`. All lie outside `DISKOP_SEL_*`'s `0..7`, so an idle cell can never read as a verb.
* An unrecognised selector, including an idle `0`, returns CF = 0, "not mine", without touching the drive. Other callers reach `$FE5D` too, and a claim that mounted on every such call would starve them.
* Every exit that answers sets `DISKOP_STATUS`, clears `FOPEN_SEL` (`hdl_answer`) and returns CF = 1. CF is the claimed answer, so a handler cannot also use it for a result; a byte therefore comes back in C and EOF in `DISKOP_STATUS`.
* The selector is not read from the program text. A verb that evaluates its filespec in main has already overwritten `FN_RESUME` by the time the cell is called; a verb that evaluates inside its hook (`FILES`) carries its own selector on the stack across the evaluator.
* Because `FOPEN_SEL` aliases `DISKOP_OP`, which main also uses to marshal into sub-ROM tenants, a caller that runs a tenant between two crossings re-asserts the selector before each (`dsk_agetbyte` does, per byte). A disk handler that calls back into main must do the same after the call-back or take its own cell.

The other cells are entered directly, with no selector:

* **Whole-statement hooks** (`H_KILL`, `H_NAME`, `H_COPY`, `H_FILE`, `H_DSKO`): main calls the cell the way MS-BASIC does, HL = the text past the token, A = its first byte (CHRGTR's). A claimed cell never returns to main: the handler evaluates its arguments by call-back, raises its own errors and leaves through `NEWSTT`. An unclaimed cell is a bare `ret`, and main falls on to `gb_illegal`, Illegal function call. `LFILES` passes A = 1; `FILES` and `LFILES` share `H_FILE` and `hk_files` tells them apart by A. `H_DSKI` is the function form: the handler reads `(drive,sector)` itself and leaves with HL past `)`.
* **Gated calls** (`chan_gate`, `chan_gate_bare`; `DSKF`, `LSET`, `RSET`, `FIELD`, `GET`, `PUT`, `CALL FORMAT` and every `FOPEN_SEL` operation): CF = 1 on return means claimed and, for `chan_gate`, A = `DISKOP_STATUS`; CF = 0 means unclaimed and the gate raises ERR 5. `chan_gate_bare` leaves A and BC untouched in both directions (`GET`/`PUT` carry their op and channel that way) and decodes nothing.
* **Channel byte cells** (`H_CHOUT`, `H_CHIN`, `H_CHCLOSE`): called directly once a disk channel is open, with the operation in A; `H_CHIN` returns A = byte and CF = end.

### What main does around a crossing

Before: confirm a disk exists (`diskslot_test`; `LOAD` falls through to cassette without one, the others take the gate's ERR 5), evaluate and parse the name into `DISK_FCB_NAME`, set the selector. After: `cg_back` re-enables interrupts (CALSLT returns with them off), loads `DISKOP_STATUS` into A, and the caller decodes it.

While the hook runs, page 1 is `disk.rom` and main page 1 is switched out. The handler reaches main in exactly three ways: RAM; the main low region, called by absolute address from the generated `disk/basic-resident-abi.inc`; and `calbak`, one inter-slot call into a main page-1 target (A, HL, DE, BC and CF cross both ways; Z does not). `calbak` re-enables interrupts on return. A call-back that raises is safe: the unwind resets SP from `SAVSTK` and the disk frame is discarded.

Interrupts: the hook arrives with them off. Handlers that do sector work (`hk_dpload`, `hk_dpsave`, `hk_dpbload`, `hk_aopen`, `hk_agetb`, `hk_fmake`, `hk_chin`, `hk_chout`, `hk_files`) execute `ei`, and the driver restores the caller's interrupt state around each sector command, so `TIME`, `PLAY` and the traps keep running during a long load. `hk_kill` and `hk_auto` do not: they are short, and `cg_back` hands interrupts back.

## 3. Where each verb's loop runs

All disk handlers are in `disk/kernel-*.asm`; the FAT bodies they call are in section 4.

**Tokenised `LOAD` and `RUN "file"`.** Main calls `H_FOPEN` with `FOPEN_SEL_LOAD`. `hk_dpload` mounts and finds as two separate calls, so the two carries tell not-found from a mount or I/O fault, then reads the first byte: `$FF` is the tokenised marker. It then reads the program straight to its final address, one DSKIO per full sector, passing only the first and last partial sector through `FAT_DBUF` (`hdl_direct`). Status: 0 loaded, 1 not found, 2 not tokenised, 3 mount or I/O, 4 out of memory (a file past `TXTMAX`, or 64 KB and over, reads nothing). On 0, main runs the line walk (`dpl_walk`, the sub-ROM tenant `lw_tenant` in `sub/loadwalk.asm`), then `load_commit_prog`. On 2, main re-opens the file as ASCII (`ascii_load`). The loop runs with interrupts on and takes no call-backs: it reaches main only through RAM. `CLPTR`, `CLINK`, `TXTBASE` and `TXTMAX` reach the disk side from the generated ABI, so a repack that moves the text ceiling cannot leave the bounds check stale. Disk `AUTOEXEC.BAS` at boot is `FOPEN_SEL_AUTO` (`hk_auto`, a silent presence-and-size probe), then the same load.

**Tokenised `SAVE`.** Main parses in `sub/loadsave.asm` and crosses with `FOPEN_SEL_SAVE`. The engine (`sav_disk_write` and its helpers) runs in `disk.rom`; a failure anywhere unwinds to `hk_dpsave`'s frame (`sv_load_error` restores SP from `DPSAVE_SP`) and answers status 3 with the code in `DISKOP_ERR`. `BSAVE` to disk enters the same prologue and tail with `FOPEN_SEL_BSAVE`.

**`MERGE` and ASCII `LOAD`.** Main keeps the line loop and the tokeniser (`ascii_read_lines`, `mrg_storeline`). It crosses with `FOPEN_SEL_AOPEN` once per file (`hk_aopen`: mount, find, FCB #0 filled, one byte read ahead; status 0 primed, 1 not found, 3 mount or I/O), then with `FOPEN_SEL_GETB` once per byte (`hk_agetb`: the byte in C, EOF in `DISKOP_STATUS`, taken from channel #0's record by the INPUT channel's own reader). `dsk_agetbyte` turns that back into A = byte, CF = end for `ARL_GETBYTE`. The reference crosses per byte on these paths and not on the tokenised ones, and the two verbs share one mechanism there, so they share one selector pair here. `ascii_load` after a tokenised `LOAD` finds a non-`$FF` marker re-opens the same way.

**`SAVE "f",A`.** An OPEN FOR OUTPUT with no live channel (`FOPEN_SEL_MAKE` with `FCH_ACTIVE = 0`, `hk_asav`) makes the file and links channel #0; the listing streams through `H_CHOUT` (a byte, or A = 0 with HL = a window to drain) and ends at `H_CHCLOSE`, which writes the partial record, the directory entry and the FAT.

**`BLOAD` and `BSAVE`.** Measured on the CF-3300: each enters `$FE5D` exactly once, `BLOAD` with the program-verb buffer in `HL` like `LOAD`, `BSAVE` never entering `$FE71`, and neither claims a cell per byte (`scratchpad/bsave_hook_probe.py`, `scratchpad/bsave_hook_run.out`). So each is one crossing. For `BLOAD` the sub-ROM tenant builds `DISK_FCB_NAME` (a bad drive is 62, a bad or wildcard name 56, both raised by main before any read) and answers `BL_STAT = FOPEN_SEL_BLOAD`; `bload_cont` crosses; `hk_dpbload` reads the `$FE` header into `CURPTR`/`ENDPTR`/`EXECPTR`, adds `BL_OFS` to all three (wrapping at 16 bits), and stores the data into RAM or, with `VRAM_FLAG`, through `WRTVRM`. A byte aimed at `$4000-$7FFF` is dropped, because page 1 is `disk.rom`. Status: 0 loaded, 1 error (main prints the pending code, else `load error`), 53 not found, 61 not a BSAVE file; main reads `EXECPTR` afterwards for `,R`. For `BSAVE`, main parses and does the 62 and trailing-junk checks; the engine (`bsv_open` and helpers) writes the 7-byte header and data and answers 0 or 3.

**`NAME`, `KILL`, `COPY`, `FILES`, `LFILES`.** Whole-statement hooks. Each body is entirely in `disk.rom`: `hk_kill` mounts, refuses a file open on any disk channel (64, wildcards included), then loops `fat_delete`; `hk_name` looks the old file up, refuses an open one (64) before a taken new name (65), then stamps the directory entry in place; `hk_copy` swaps names to check both for open files, then `hkc_body` runs the whole sector loop (mount, wildcard source resolved to one pass per match, self-copy refused, destination deleted and created, per-sector read and flush); `hk_files` stashes its selector across the filespec evaluator and `hkf_body` walks the root directory and emits each 8.3 entry to the screen or printer. A disposition code (0 not found, 1 done, 2 mount or I/O with the code pending, 3 Illegal function call, 4 syntax) is decoded by `hkn_done`, which raises through `hk_err_exit` (E := code, `CALBAS` into BASIC's `ERROR`). `NAME` and `COPY` with the connective missing look the source up first (`hk_srcfind`): missing is 53, present is Syntax error or Illegal function call.

**`LSET`, `RSET`, `FIELD`, `MKI$`..`CVD`, `DSKF`, `DSKI$`, `DSKO$`.** The body or the decision to run sits in `disk.rom`; the parse stays BASIC's. `DSKI$` and `DSKO$` read their arguments by `FRMEVL` call-back and move one sector between the buffer `DSKBUF_PTR` names and the disk with this ROM's own DSKIO. `hk_lrset` parses by call-back, one helper per act (target name and type, target descriptor, the `=`, the operand, the string evaluation), and ends in main's `lrset_finish` because the store dispatches a sub-ROM tenant. `hk_field` loops over items through main's `field_item`, so its crossings are 1 + N for N items. Both hooks may raise from a call-back. `LSET` and `RSET` share one body; `LRSET_JUST` records which.

**File channels** (the protocol is in [file-channel-protocol.md](file-channel-protocol.md)). A disk channel is an MSX-DOS FCB, owned by `disk.rom` from OPEN:

* The FCB row is 37 bytes per channel in the RAM the disk ROM claims below HIMEM; `dout_blk` finds the channel's 265-byte BASIC block through `FILTAB`. The record (256 bytes, record size 1) is the block's `+9`; `+6` is the position in it; the file name is at `+1..11`, the size (LOF) at `+16..19`, the first and running cluster at `+26` and `+28..31`, the random record (LOC, the byte offset) at `+33..35`. The FCB changes only at record boundaries.
* The sector buffers hold no channel's data between crossings. Each handler fills what it needs from the row, so main holds no per-channel sector and has no save and restore around a crossing.
* `OPEN`: `FOPEN_SEL_OCHK` (is this name open on any channel: 54), then `_MAKE` (`hk_fmake`, creating or truncating), `_APND` (`hk_fapp`, resuming at the last whole record), `_RAND` (`hk_frnd`), `_INP` (`hk_finp`). A refusal answers status 1 with the code pending in `DISKOP_ERR`; main raises it after the crossing.
* `PRINT#`: `H_CHOUT`, one byte per crossing; the record goes to disk when it fills, at 256 bytes, and a full disk fails the `PRINT#` at the record that does not fit. The directory entry is written at CLOSE.
* `INPUT#`, `LINE INPUT#`, `INPUT$`, `EOF`, `LOF`, `LOC`: `H_CHIN` with the operation in A: 0 next byte under the CR-LF rule, 1 next byte raw, 2 peek (EOF's test), 6 LOF, 8 LOC (any disk mode; the 32-bit value returns in DE:HL). A refill is 256 bytes read through the FCB's own running cluster, with no re-mount and no re-find.
* `CLOSE`: `H_CHCLOSE` for every disk mode, INPUT included, with the mode in A.
* `GET`, `PUT`: `H_DGET` (A = 0 GET, 1 PUT; C = the channel; `FN_RESUME` = the cursor past `#n`); the record number is parsed disk-side and a past-EOF read is raised there. Main has already raised File not open and the channel-mode errors.

Per-byte crossings on the channel hooks are what the reference does at `$FE85` and `$FE8A`.

## 4. The shared FAT bodies

There is one FAT12 engine, assembled once, into `disk.rom`. Its source files live under `basic/`: `fat-prim-body.inc` (sector layer, mount, directory find, chain walk, allocation, wildcard match), `fat-delete-body.inc`, `fatio-body.inc` (the read cursor, `fat_io_find` and `fat_io_getbyte`), `fatiocreate-body.inc` and `fatiow-body.inc` (the write cursor and `fat_io_close`), `fatfits-body.inc`, and the verb engines `sv-diskwr.inc`, `sv-savdisk.inc` and `sv-bsvdisk.inc`. `disk/kernel-hooks.asm`, `kernel-console.asm` and `kernel-basent.asm` include them; `basic/fat.asm` includes two only to keep their symbols and assembles nothing from them. `disk/fat.asm` holds the BDOS half and the pinned MSX-DOS entries, whose layout is fixed by `ds` padding to the entry addresses, and resolves to the same labels. BDOS and Disk BASIC are two callers of the one engine, so the FAT state (the geometry cells, the running cluster, `FAT_FIRSTCLUS`, `FAT_FILESIZE`, the write cursor `FWR_*`) is `disk.rom`'s own and main holds none.

The bodies are written against neutral buffer names, `FAT_DBUF` (the data sector) and `FAT_MBUF` (the FAT and directory metadata sector), and against `FWR_*` for the write cursor. Each context binds them with an `equ` that emits no bytes: `disk/equates.inc` binds `FAT_DBUF` to `SECTOR_BUF` and `FAT_MBUF` to `WBUF`; `basic/sysvars.inc` binds them to `FSECTOR_BUF` and `FWBUF`. A body must never spell `FSECTOR_BUF` or `FWBUF` in code: those names are main's, imported into `disk.rom` through the generated ABI, and a body using one assembles without error while naming a buffer no fill ever targets whenever the two contexts disagree on an address. `make shared-body-check` fails on any such reference in code (comments, `equ` definitions and the binding files are exempt) and also fails on a `.inc` under `basic/`, `sub/` or `disk/` that no source includes.

A body that reaches main does so only through section 2's three routes. `tools/check_tenant_closure.py --disk` (run by `make basic-reloc`) requires every main routine the disk code calls by absolute address to close entirely below `$4000`, because main page 1 is switched out while `disk.rom` runs. The routines, cells and call-back targets disk code may use are the lists in `tools/gen_resident_abi.py`; `make diskrom-abi-check` rebuilds the include and diffs it.

The DSKIO error mapping is part of the body: a DSKIO failure is mapped to an MSX error code and left in `DISKOP_ERR`, because the engine reaches the drive by a local `call dskio` and main's `disk_error` raises whatever is there.

## 5. RAM

Addresses are in [ram-map.md](../../docs/ram-map.md); this section says which cells the crossing and the stream use and why each overlay is safe.

**The crossing.** `DISKOP_OP` (= `FOPEN_SEL`), `DISKOP_STATUS`, `DISKOP_ERR` and `DISK_FCB_NAME` are main's cells, imported into `disk.rom`. `DISKOP_STATUS` is a shared channel: the verb writes it last (`hdl_answer`, `hk_claim_status`) and `cg_back` reads it with nothing running between. The other main cells the disk code reads or writes directly (the program cursor and ceilings, `PRGEND`, `DSV_PTR`, `DSV_END`, `CURPTR`, `ENDPTR`, `EXECPTR`, `BL_OFS`, `VRAM_FLAG`, `COPY_SRC`, `FILES_ENTIDX`, ...) are generated into `disk/basic-resident-abi.inc` so that none is re-declared by hand. Shared cells whose users exclude each other say so where they are declared: `FILES_ENTIDX` sits on `IN_RDLEN` because a directory listing and a file read cannot overlap.

**The stream cursor.** `fat_io_getbyte` keeps its state in RAM, not registers, because every DSKIO is a CALSLT that clobbers them: `FREAD_LEFT` (file bytes undelivered, 4 bytes) and `FREAD_OFF` (the index in `FAT_DBUF`, 2 bytes). They are aliased onto the per-call BDOS RDBLK scratch (the cells between `WRBLK_NEXTCLUS` and `FAT_PARITY`), declared as aliases so they cannot drift from the block they share. This is safe because a tokenised `LOAD` or `BLOAD` reaches the disk through its single hook call and so cannot be inside a BDOS `$27` read, and every other user of the block seeds it before reading it. `disk/disk.asm` asserts the neighbours. They are not main's channel-context cells: a disk-side loader writing those would write into main's channel staging area from another slot.

**The BDOS write block** (`BDOS_WRCLUS` and the others) overlays the RDBLK block under the same per-call rule; `disk.asm` asserts the overlay is exact, that `DIRSEC`/`DIROFF` lie over `DONE`/`DST` only, and that `FREAD_*` stay clear of their neighbours.

**The buffer pair.** `disk.rom`'s `SECTOR_BUF` is main's `FSECTOR_BUF` and its `WBUF` is main's `FWBUF`: one data buffer and one metadata buffer, at the CF-3300's addresses, with the metadata buffer directly below the data buffer and the 3-sector FAT image directly below that. `disk/disk.asm` asserts both equalities, that the data buffer follows the metadata buffer, that the cell block sits above the buffers and below the diskless ceiling, and that the data buffer ends below `P1_BLIT`. Sharing is safe for these reasons:

* No channel's data is held in either buffer between crossings (section 3). A handler fills what it needs inside its crossing.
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
| `make diskascii-acceptance` | `MERGE`, ASCII `LOAD` and ASCII `SAVE`: these cross the slot, so a `disk.rom` edit can break them |
| `make nodisk-acceptance`, `make nodiskverbs-acceptance` | the diskless machine answers what the reference's diskless machine answers, from the unclaimed cell, and the file verbs fall to tape or the right error |
| `make foreignbasic-acceptance` | `disk.rom` under a foreign BASIC claims and answers the hooks |
| `make diskalias-acceptance` | BASIC's cells survive a disk access |
| `make fat-error-acceptance` | a nonexistent name reaches the error disposition and comes back with CF set |
| `make wrblkalt-acceptance`, `make bdos-acceptance` | BDOS block writes on two FCBs held apart; the MSX-DOS surface |
| `make unit-test` (`tests/test_hk_dpbload.py`) | `hk_dpbload` on a modelled FAT12 volume, no emulator: header, offset, `,S`, every status |
