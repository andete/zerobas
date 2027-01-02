# D-FCBSHAPE — the MSX FCB layout for file channels

Status: **design, not started** (2026-09-26); §4 ruled (a) 2026-09-27. TODO item D-FCBSHAPE, TIER 4.
Ruled by Joost 2026-09-16: *"I think this means we need to change to the MSX's
FCB shape."* Filed as TIER 4 on 2026-09-26.

## 1. What is measured

All readings are work-area RAM (PEEK), clean-room legal; probes in `scratchpad/`.

| fact | value | source |
|---|---|---|
| `FRE(0)` charge per `MAXFILES` channel, both references | **267** | D-MAXFRE, `docs/archive/chancost-cf3300-characterization.md` §2 |
| channel stride (`VARPTR(#n+1) − VARPTR(#n)`) | **265** | `varptrn_probe.py`, `fcbstride_probe.py` |
| where the other 2 B live | `FILTAB` (`$F860`) → a table of **MAXFILES + 1** FCB pointers, one per channel **including #0**, directly below the FCB array | `filtab_probe.py` |
| geometry, top-down from `$F380` | FCB #MAXFILES … #1, #0, then the pointer table | `filtab_probe.py` |
| FCB header +0 | the file MODE (2 = OUTPUT) | `fcbfields_probe.py` |
| FCB header +1..+2 | disk file: a POINTER into the disk work area (`$DEB5` on the CF-3300) | `fcbfields_probe.py` |
| FCB header +4 | the DEVICE (`$FD` CRT:, `01` drive A:) | `fcbfields_probe.py` |
| FCB header +6 | the BUFFER POSITION (0 → 2 → 3 on a disk file as bytes are written) | `fcbfields_probe.py` |
| FCB +9.. | the RECORD (256 B) | `fcbfields_probe.py` |
| `OPEN` itself | +11 B, and zerobas already pays the same 11 | D-RESERVE |

## 2. What zerobas does today

A channel block is `[state: FCH_STATESZ 50][record: FCH_RECMAX 256]` = **306 B**,
carved out of the pool below the string floor at `MAXFILES` time (D-FCH §3.2).
Its address is derived in ONE place: sub op 18 (`overflow/strheap.asm`), reached
through `fch_ctx_addr` (`basic/files.asm`). The 50-byte state is **all disk
engine state**: the FAT cluster iterator (`FAT_CURCLUS`/`FAT_CLUSSEC`), file
meta (`FAT_FIRSTCLUS`/`FAT_FILESIZE`), the read stream (`FREAD_*`) and the
write state (`FWR_*`), saved from and restored to the engine globals
(`fch_save_active` / `fch_load_ctx`). Small per-channel values already live in
fixed tables (`FCH_MODES` `$EA00`, `FCH_RECLENS` `$EA10`, `FCH_RECNOS` `$EA40`).
`VARPTR(#n)` is a Syntax error.

The gap: **306 − 267 = 39 B per channel** (585 B at `MAXFILES=15`), and one
missing `VARPTR` form.

## 3. Target

- **Both builds:** a channel block is **265 B** laid out as the reference's —
  mode +0, device +4, position +6, record +9 — and a **`FILTAB` pointer table**
  of MAXFILES + 1 entries sits below the FCB array, with the published `FILTAB`
  cell pointing at it. `MAXFILES=n` then charges 267 B a channel by
  construction, and `VARPTR(#n)` is the FCB's address (its stride agrees; the
  base is machine-specific and cancels, as `varptr_b` does for arrays).
- **The 50 B of disk-engine state leave the block.** The reference's own answer
  is the +1..+2 pointer into the disk ROM's work area.

## 4. The choice for the disk build — RULED (a) by Joost, 2026-09-27

**Ruled: (a), the fixed disk table** — the reference's shape. The disk build
pays ~800 B of boot `FRE(0)`; per channel and per `OPEN` match the reference.
The options as they were put:


The diskless build needs no engine state for its devices (CRT:, LPT:, GRP:,
CAS:), so for it the change is a pure gain of 39 B a channel. The disk build
must put up to (15 + 1) × 50 = **800 B** somewhere:

| option | boot `FRE(0)` (disk build) | per channel | per `OPEN` |
|---|---|---|---|
| (a) a FIXED table in the disk work area, reached by the +1 pointer | −800 B (the disk build leads the CF-3300 by ~635 B today, so it would trail by ~165 B) | 267, as the reference | 11, as the reference |
| (b) allocate the 50 B per disk `OPEN`, from the pool | unchanged | 267 | 11 + 50 = 61 — **diverges** from the reference's 11 |
| (c) size the fixed table by `MAXFILES` at `MAXFILES` time | unchanged at the default | 267 + 50 = 317 — **diverges** | 11 |

(a) is the reference's shape. What it costs is boot `FRE(0)` on the disk build
only, and the disk build is measured against the CF-3300, whose own disk work
area makes the same kind of trade.

## 5. Walls — a carve comes first

Clean build 2026-09-26: **sub page 1 was 0 B free**, main page 1 26 B, main
low region 1 B, sub page 0 41 B. The channel layer lives in all of them, so no
slice below starts before a carve has priced its bytes.

## 6. Slices (after §4 is ruled)

0. **S0 — the block layout moves into ONE ROM (✅ 2026-09-29).** Main's
   `fch_save_active` / `fch_load_ctx` copied the 50 B state span and the 256 B
   record between the engine globals and the block, so the LAYOUT was known in
   main, the region with no bytes. Both bodies now live in the FAT tenant (sub
   page 1: `t_fch_save` / `t_fch_load`, selectors 21/22); main keeps 13 B shims
   that compute the block address and bounce. Behaviour unchanged, main page 1
   **0 → 41 B**, sub page 1 699 → 648 B. S1/S2 now change the layout in the
   tenant plus op 18's stride, not in main. Note the machines share images: the
   DISK and NODISK targets run the SAME main and sub ROMs, so the layout
   cannot differ per build at assembly time — S1 and S2 are one runtime
   design (265 B blocks for all; the disk-engine state reached through the
   +1 pointer only when a disk file is open).
1. **S1 — the layout, diskless first.** 265 B blocks, the `FILTAB` table, the
   header fields kept at their offsets, `VARPTR(#n)`. Diskless rows on the
   NODISK target (the ruled rule: any disk-related work adds rows there).
   Probe: `MAXFILES` 0..4 `FRE(0)` steps, the stride, the header after OPEN.
2. **S2 — the disk engine state** in its chosen home, the +1 pointer written on
   a disk OPEN. Gates: `fat-error`, `diskbasic`, `bdos`, the FIELD/LSET rows.
3. **S3 — the channel-I/O carve** (D-FATPAGE1) is the same layer and should be
   priced together: its ~317 B of byte-level FAT I/O would move sub-side only
   with the LOOP, not the byte routine (0.156 ms per inter-slot call).

## 7. S1+S2 as one design — where the disk-engine table lives (2026-09-29)

**Measured first** ([`evidence/clearmax_run.out`](../../evidence/clearmax_run.out),
`evidence/clearmax_probe.py@75c35e018`; `HIMEM` `$FC4A` and `FRE(0)` at boot, then
`CLEAR 200,<addr>` on a ladder up to `$F380`, one boot per case):

| machine | boot `HIMEM` | boot `FRE(0)` | `CLEAR 200,&HF380` |
|---|---|---|---|
| VG-8020 | `$F380` | 28765 | accepted, `HIMEM` = `$F380` |
| CF-3300 | **`$DE77`** | 23380 | **accepted**, `HIMEM` = `$F380` |
| zerobas, both builds | `$E000` | 24015 | accepted, `HIMEM` = `$F380` — but `strheap_ceiling` clamps the top to `TXTMAX`, so nothing is gained |

🔑 **The reference reserves its disk work area by LOWERING `HIMEM` AT BOOT and
does NOT protect it afterwards.** `CLEAR ,addr` is accepted all the way to
`$F380` on the CF-3300, over the ~5 KB its disk ROM keeps below it. Predicted
"refused above boot HIMEM": MISS on both the CF-3300 and zerobas.

**So S2's table takes the reference's own shape, for 0 main bytes:**
- the disk ROM's init lowers `HIMEM` by the table size (16 × 50 = 800 B, or
  `(MAXF_CEIL+1) × FCH_STATESZ`), exactly as the CF-3300's does;
- the table sits at a CONSTANT address, `TXTMAX − 800`, because every boot
  starts from `HIMEM = TXTMAX`; a disk file's FCB `+1..+2` holds
  `table + ch × FCH_STATESZ`;
- a later `CLEAR ,addr` above it exposes the table, as the reference exposes
  its work area — faithful, and a listing that raises `HIMEM` past boot's is
  already unusual on the CF-3300.
- The diskless machine never lowers `HIMEM`; its devices keep no engine
  state, so it takes the pure 39 B-per-channel gain.

**The slice, all in ONE commit** (both machines run the same images):
1. op 18's stride `FCH_CTXSZ` 306 → 265; the 256 B record at `+9`; `MAXFILES`
   also carves the `FILTAB` table (MAXFILES + 1 words) — sub page 0, 9 B free
   (2026-09-29): **price it first**, a page-0 carve may come before it;
2. `t_fch_save` / `t_fch_load` (sub page 1) copy the 50 B state through the
   `+1` pointer when the channel is a disk file, and the record at `+9`;
3. OPEN writes mode `+0`, device `+4`, the pointer `+1` (disk files), and the
   position `+6` is kept as the reference moves it;
4. disk.rom init: `HIMEM −= 800`;
5. `VARPTR(#n)` = `fch_ctx_addr` (main; 29 B free, 2026-09-29).
**✅ SHIPPED 2026-09-30, items 1, 2 and 4 plus main's boot store** (item 3's
header fields and item 5, `VARPTR(#n)`, are left). One change from the plan: the
2 FILTAB bytes a channel sit ABOVE the blocks, not below, so channel 1's block
stays the table base, which `basic/program.asm`'s store ceiling reads through
op 18. Measured: 267 B a channel on both machines (`chancost-characterize`), and
the disk build's boot FRE(0) exactly 800 B under the diskless build's. TODO
D-FCBSHAPE carries the readings.
**Later the same day:** item 5 shipped as D-VARPTRCH, and D-ENGROW0 stopped
reserving the table's row 0. Rows are indexed by channel number (1..15), so row 0
was never read or written; HIMEM now drops by 15 × 50 = **750 B**, and the table
base stays at `TXTMAX − 800` with row 0 below HIMEM as ordinary RAM. Readings in
TODO D-ENGROW0.
Rows: `MAXFILES` 0..4 `FRE(0)` steps on BOTH targets, the `VARPTR(#n)` stride,
PEEKs of `+0`/`+4`/`+6` after an OPEN, and the disk build's boot `FRE(0)` (it
should trail the CF-3300 by ~165 B, down from leading by 635).
