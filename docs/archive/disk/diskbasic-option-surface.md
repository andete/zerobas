<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Disk-BASIC & BDOS option-surface audit

> **History (2026-12-09).** A 2026-07-08 sweep of zerobas BASIC's own parsers. The disk channel's options are now parsed by BASIC around MS-BASIC's hooks and by the disk ROM's handlers; several labels named below are gone. The current design is [disk-basic-hooks.md](disk-basic-hooks.md) (the hooks this ROM answers, measured on the reference) and [disk-code-home.md](../../disk/disk-code-home.md) (where each statement's work runs).

**What this is.** A standing sweep of *every* Disk-BASIC verb and BDOS function against
its documented option/parameter surface, to answer one question the per-verb scoreboard
([diskbasic-verb-coverage.md](diskbasic-verb-coverage.md)) does **not**: *for each verb we
implement, do we handle every optional flag / parameter / mode the verb is documented to
accept, or did we implement the bare form and silently drop the variants?*

**Why it exists.** The ASCII program-save gap (`SAVE"…",A`, closed 2026-07-07,
[spec-ascii-saveload.md](../../../basic/docs/spec-ascii-saveload.md)) was exactly this class
of miss: the *verb* was green on the scoreboard while an *option* of it was unimplemented.
A per-verb ✅ cannot catch a per-*option* gap. This doc is the option-level counterpart.

**Genre.** Scoreboard / notebook (the coverage matrix + gap tiers). The distilled
behavioural contract for the verbs themselves is [spec-diskbasic-verbs.md](spec-diskbasic-verbs.md);
the closure specs for the gaps found here are
[spec-diskbasic-option-closure.md](spec-diskbasic-option-closure.md).

**Clean-room basis.** The "documented options" column is the *published user-syntax* of MSX
BASIC (MSX Technical Handbook / MSX-BASIC reference) — user-facing grammar, not ROM code.
The "implemented" column is read from our own `basic/*.asm`. No reference/stock ROM was read
or disassembled ([no-reference-rom-disasm](../../../README.md)).

---

## 0. Method & scope

- **Reference (the "should"):** the published optional-argument grammar of each verb.
- **Implemented (the "is"):** the argument parser in `basic/*.asm`, read statically
  (2026-07-08 sweep; two parallel readers over the loader verbs and the channel/file verbs).
- **In scope:** the disk-BASIC verb surface (the same set the scoreboard tracks) + the
  MSX-DOS-1 BDOS function surface. Cassette (`CAS:`) forms are noted where a *disk* verb
  shares the parser, but the tape stack owns them.
- **Not a bug list of general BASIC.** A few gaps below (keyboard `INPUT$(n)`, console
  `INPUT`, `CRT:`/`GRP:` device channels) straddle plain BASIC; they are recorded but
  flagged as cross-cutting, not disk-specific.

---

## 1. BDOS — the contract surface (function-complete; one real field-level gap)

BDOS functions have no *syntax* options, but "function present" ≠ "contract complete". The
real surface per function is **input registers → the ~37-byte in-memory FCB + the DTA
buffer → output registers, FCB write-backs, and DOS work-area cells (`$F100–$F3FF`)**. A
field-level pass over all of `$00`–`$30` (2026-07-08, two auditors: console/misc-register
+ work-area, and file/FCB-field) checked each contract element against our handlers and
against what the `bdos-acceptance` differential actually *exercises*.

**Result:** the `$00`–`$30` surface is function-complete and differential-verified on
driven paths — but the pass found **one genuine, undocumented, unexercised incompleteness**,
a cluster of documented/intentional simplifications, and several **stale scoreboard rows**
(the code is *more* complete than the doc claims). The differential is strong (it catches
register/FCB/work-area divergence on any path the exercisers drive — that is how FSIZE,
WRBLK, the RDRND wrong-record P1, and the LOGIN/`$F347` seed bug were all caught), but it
is only as wide as the exercisers, and the gap below sits on a path none of them drive.

### 1.1 Genuine gap — RESOLVED 2026-07-08 (Item 5a landed)

- **`$15` WRSEQ — no CR/EX FCB position write-back.** M33 added `wrseq_writeback` (advance
  FCB `+32` CR / `+12` EX / cluster ptr per sequential record) but wired it to the **read**
  branch only; the **write** branch was a bare `jp bdos_seqwrite` with no advance. Stock
  advances the FCB on sequential *writes* too. Our own write sessions were byte-correct (the
  internal write-iterator tracks position), so the *file* was right — but the caller-visible
  FCB position went stale. **Observable path:** a program that does `WRSEQ` records then `$24`
  SETRND (which reads `+12`/`+32` to compute RR) got a wrong random position. This was the
  exact class M33 closed for RDSEQ, left open for WRSEQ — a real asymmetry, not a design
  choice. **Fixed:** the register-transparent write-side twin `wrseq_wr_writeback`
  ([kernel.asm](../../../disk/kernel.asm), commit 932f5e8) advances +12/+16..19/+26,27/+28,29/+30/+32
  from the write-iterator cells after every written record; **byte-identical to the CF-3300
  oracle** (differential BDOSX8, `make bdos-acceptance` 12/12) with a fast emulator-free twin
  ([test_wrseq_position.py](../../../tests/test_wrseq_position.py), `make unit-test`). Closure
  spec: [spec-diskbasic-option-closure.md](spec-diskbasic-option-closure.md) Item 5.

### 1.2 Under-tracked limitation — RESOLVED 2026-07-08 (document-and-gate, Q5.2)

- **`$21`/`$22` RDRND/WRRND — 8-bit random record + fixed 128-byte record.**
  `rrnd_position` reads only `+33` (r0), ignoring `+34`/`+35` ([kernel-dirsearch.asm `rrnd_position`](../../../disk/kernel.asm)),
  and the transfer is a hardcoded 128 bytes, ignoring the `+14..15` record-size field.
  A file > 256 records (> 32 KB) or a non-128 record size random-accesses the wrong
  location. In-code acknowledged ("0..255; see scope note") but, unlike `$26`/`$27` which
  were widened to full 24-bit RR + real RS, this tier never was. Record size `+14..15` is
  likewise ignored across `$14`/`$15`/`$21`/`$22` (only `$23`/`$26`/`$27` honor it). Low
  practical impact (128-byte records are the norm).
  **Resolution (Item 5 sibling, spec Q5.2):** **document-and-gate**, not widen — 128-byte
  records addressing up to a 32640-byte file are the MSX-DOS-1 floppy norm, and widening is
  unverified surface (add it only if a real > 32 KB random-file need appears). Now a
  signed-off boundary in §1.3 below, PINNED by the negative-bound gate
  [test_rrnd_8bit_limit.py](../../../tests/test_rrnd_8bit_limit.py) (`make unit-test`): it
  proves r1/r2 and `+14/15` are FULLY ignored (a read with them set nonzero still delivers
  record r0 at a 128-byte stride), so a future *half*-widening that silently drifts the
  boundary fails the gate.
  **SUPERSEDED 2026-11-22 (D-RRND256):** the sign-off's premise -- that widening was
  unverified surface -- fell when both reference machines read records 44 and 300 back as
  written (probes/bios/spec/xrrnd1.asm; [BLOCKS.md](../../bdos/BLOCKS.md) rule
  R-BK-PAST255) while ours read record RR mod 256. r0 **and r1** now position the record;
  r2 and `+14/15` are still ignored, and the same test now pins that narrower boundary
  (r1=7 reads past EOF; r2=9 is still ignored).

### 1.3 Documented / intentional simplifications (correct as-is)

| fn | simplification | why it's fine |
|---|---|---|
| `$24` SETRND | ours computes the *correct* CP/M position; **stock is a broken `RR:=1` stub** | intentional signed-off divergence (m32 char §4) — ours is right where stock is broken |
| `$26` WRBLK shrink | frees the tail + EOF-marks and sets the FCB's size, the entry left to FCLOSE (FCLOSE-consistent) vs stock's FAT-corrupting bug (its FCLOSE answers `$FF` and never writes the chain) | signed off; ours correct where stock breaks -- **since D-WRBLKTRUNC (2026-11-10)**: before it, ours left the FCB's OLD size and FCLOSE wrote it back over the shortened chain (TODO.md, found by D-DOSLADDER's D7) |
| `$27` RDBLK (boot path) | `bdos_rdblk` streams from record 0 | boot loaders always pass RR=0 → provable no-op (M31 Q2) |
| `$2D` STIME | ignores D/E (sec/hundredths) + no range-validate (`A` always 0) | clockless MSX1; documented residual |
| `$2E` VERIFY | flag stored, write-effect not coupled | **faithful** — black-box shows stock also no-ops |
| GTIME/GDATE | return constants; STIME/SDATE don't round-trip | clockless target |
| FOPEN/FMAKE/FCLOSE | dirent date not stamped (`+25` dirloc not written) | allowlisted cosmetic |
| `$05` LSTOUT | printer no-op on C-BIOS (delegates to `$00A5` LPTOUT stub) | two-interface delegation; real when C-BIOS grows LPTOUT |
| `$21`/`$22` RDRND/WRRND | 16-bit random record (r0/r1 since D-RRND256, 2026-11-22; it was r0 only; `+35` ignored) + fixed 128-byte record (`+14/15` ignored) | signed-off boundary (Q5.2) — 128-B records / 32640-B files are the floppy norm; **gated** against silent drift by [test_rrnd_8bit_limit.py](../../../tests/test_rrnd_8bit_limit.py) |

### 1.4 Stale scoreboard/spec rows (code is MORE complete than the doc — corrected this pass)

- `$02` CONOUT — TAB-expansion + `$F237` column bookkeeping **is** implemented
  (`conout_tab`/`conout_emit_e`, M22b sl2); scoreboard said "deferred". → corrected.
- `$05` LSTOUT — dispatch `$5465` **is** wired to `lstout_body`; scoreboard + spec §6.6
  said "un-wired". → corrected.
- `$27` RDBLK (user path) — `k47b2_body` **reads FCB+33..35 and positions to record RR**
  (M31 faithful); scoreboard still showed "⚠ stream-from-0". → corrected.
- `$24` SETRND — scoreboard showed a plain ✅; it is the *intentional correct-divergence*
  above. → annotated.

The rest of this doc is the BASIC verb surface.

---

## 2. Option-coverage matrix (BASIC verbs)

Legend — **✅** fully handled · **◐** partial · **✗** absent · **⚠** absent *and fails
silently* (worse than a clean error — a user gets wrong/ignored behaviour, not a syntax
error). "Ref" = the documented option. Evidence is `file:line` in `basic/`.

### Program loaders

| Verb | Documented option surface | Status | Evidence / note |
|---|---|:--:|---|
| `SAVE` | `"[dev:]name"[,A]` | ✅ | `,A` ASCII done ([basic/save.asm@28588c4:245](../../../basic/save.asm)); `SAVE"CAS:",A` rejected (tape ASCII = follow-on) |
| `LOAD` | `"[dev:]name"[,R]` | ◐ | `,R` disk ✅; **`,R` ignored on the `CAS:` branch** ([basic/cload.asm@28588c4:98](../../../basic/cload.asm)); ASCII/tokenised autodetect ✅ |
| `RUN"f"` | `"[dev:]name"[,R]` | ◐ | runs implicitly; no `CAS:`; trailing `,R` is a no-op |
| `MERGE` | `"[dev:]name"` (ASCII) | ◐ | disk ASCII ✅; **no `CAS:` merge**; tokenised-file merge unsupported |
| `BLOAD` | `"[dev:]name"[,R][,S][,offset]` | ✅ | `,S` VRAM ✅ (WRTVRM sink, [bload.asm](../../../basic/bload.asm)); `,R` ✅; `CAS:` ✅; unrecognized flag → trappable Syntax error; **`,offset` ✅ (D-BLOADOFS, 2026-10-07)**: added to start, end AND exec, 16-bit wrap, an ADDRESS (-32768..65535), parsed before the file is opened -- disk measured on the CF-3300 (`probes/disk/disk_probe_bloadofs.py`); the cassette face is coded but UNMEASURED |
| `BSAVE` | `"[dev:]name",start,end[,exec] \| ,start,end,S` | ✅ | `start,end[,exec]` ✅; `,S` VRAM ✅ (RDVRM source, [save.asm](../../../basic/save.asm)); stray 4th token → clean `load error` (2026-07-08); `CAS:` ✅ (`,S` VRAM-to-tape rejected — disk-only this pass) |

### Sequential / channel I/O

| Verb | Documented option surface | Status | Evidence / note |
|---|---|:--:|---|
| `OPEN` | `"dev:name" [FOR INPUT\|OUTPUT\|APPEND] AS [#]n [LEN=r]` | ◐ | modes ✅ ([basic/files.asm@4ef6064:206](../../../basic/files.asm)); **`LEN=r` ◐** (2026-07-08, Item 3; **re-scoped 2026-08-19**) — sector-tiling sizes (power of two 1..256; `oo_parse_reclen`, per-channel `FCH_RECLENS`); byte-identical to CF-3300 **for a TILING record** ([disk_probe_openlen.py](../../../probes/disk/disk_probe_openlen.py), which drives **LEN=128 and nothing else**). 🔴 **THE `non-tiling → Syntax error` HALF IS A DIVERGENCE, NOT A MATCH, AND THE BYTE-IDENTITY CLAIM NEVER COVERED IT**: measured 2026-08-19 (D-RECLEN, row `r.len100`), `OPEN"TS.DAT"AS #1 LEN=100` reads `OK` on the CF-3300 and **`Syntax error`** here. The claim rested on a corpus that contained no non-tiling case — see `TODO.md`; **device channels `CAS:`/`CRT:`/`LPT:`/`GRP:`/`COM:` still ABSENT** (routed to the plain-BASIC axis, Q3.0) |
| `CLOSE` | `[[#]n[,[#]m]…]` | ✅ | bare (all) ✅, single ✅, **comma list ✅** (2026-07-08, Item 4; `dc_listloop`, [files.asm](../../../basic/files.asm)); [disk_probe_closelist.py](../../../probes/disk/disk_probe_closelist.py) |
| `PRINT#` | `#n[,\|;][USING …;]items` | ✅ | incl. `PRINT#n,USING` ([print.asm `exp_hash_go`](../../../basic/print.asm)); `TAB()`/`SPC()` not in item loop |
| `INPUT#` | `#n, var[,var…]` | ◐ | one **string** var only; **numeric ✗ (Phase-3)** ([files.asm `inp_readvar`](../../../basic/files.asm)); no var list |
| `LINE INPUT#` | `#n, strvar$` | ✅ | single string var (matches doc); shares `input_common` |
| `INPUT$` | `(n[,[#]f])` | ◐ | file form ✅; **keyboard `INPUT$(n)` ✗** ([strvar.asm `str_inputd`](../../../basic/strvar.asm)) |

### Random-access record I/O

| Verb | Documented option surface | Status | Evidence / note |
|---|---|:--:|---|
| `FIELD` | `[#]n, w AS v$[,w AS v$…]` | ✅ | multi-field list ✅ ([basic/field.asm@4c2831f:292](../../../basic/field.asm)) |
| `GET#`/`PUT#` | `[#]n[,recno]` | ◐ | optional record-number ✅; **recno capped at 255** (high byte forced 0, [disk/kernel-basent.asm `fat_rand_put`](../../../disk/kernel.asm)) |
| `LSET`/`RSET`, `MK*$`/`CV*` | (no options) | ✅ | — |

### Directory / management / functions

| Verb | Documented option surface | Status | Evidence / note |
|---|---|:--:|---|
| `FILES` | `["filespec"]` | ✅ | **8.3 `*`/`?` wildcard filespec ✅** (2026-07-08, Item 4; per-entry `name_cmp` filter, [files.asm](../../../basic/files.asm)); bare FILES lists all; byte-identical to CF-3300 ([disk_probe_files_wildcard.py](../../../probes/disk/disk_probe_files_wildcard.py)) |
| `KILL` | `"filespec"` (wildcard) | ✅ | **8.3 `*`/`?` wildcard ✅** (2026-07-08, Item 4; loop `fat_delete` over matches, File-not-found if none); byte-identical to CF-3300 ([disk_probe_kill_wildcard.py](../../../probes/disk/disk_probe_kill_wildcard.py)) |
| `NAME` | `"old" AS "new"` | ◐ | works; **no "new exists" collision guard** ([basic/files.asm@28588c4:731](../../../basic/files.asm)) — see §4 doc-fix |
| `MAXFILES` | `= n` (1..15) | ◐ | **capped at 2** ([basic/program.asm `ex_maxfiles`](../../../basic/program.asm)) |
| `CALL FORMAT` | `CALL FORMAT` (interactive) | ✅ | arg ignored; interactive menu (see §4 doc-fix) |
| `EOF`/`LOF`/`DSKF` | `(n)` / `(d)` | ✅ | `DSKF` drive arg required-but-ignored (single drive) |

### Tape verbs sharing a disk parser (tape stack owns these)

| Verb | Gap |
|---|---|
| `CSAVE` | no speed arg (`CSAVE"f",1\|2`) |
| `CLOAD` | name ignored; no `CLOAD?` verify |

---

## 3. Findings, tiered

**Tier 1 — real, in-genre, and previously undocumented (highest value).**

- **VRAM save/load (`BSAVE"…",…,S` + `BLOAD"…",S`)** — the classic screen-dump idiom
  (`BSAVE"S.SC2",BASE(…),…,S` / `BLOAD"S.SC2",S`). One coherent feature spanning both
  verbs. This is the option-level analogue of the ASCII-save miss. **Also a latent
  correctness trap:** `BSAVE"f",0,100,S` today evaluates `S` as an exec expression and
  saves RAM with a garbage exec — silently wrong, not an error.
- **Silent-parse hygiene** — `BLOAD`/`LOAD` accept and *ignore* any unrecognized comma-flag
  ([basic/bload.asm@28588c4:375](../../../basic/bload.asm)); `BSAVE` mis-eats `S`. Violates
  "honest at the walls" — a typo or an unimplemented flag should be a clean `Syntax error`,
  not a silent no-op. Cheap; same parse sites as the VRAM work.

**Tier 2 — real but larger / partial-scope.**

- **OPEN device-name channels** (`CRT:`/`LPT:`/`GRP:`/`COM:`, and `CAS:` for OPEN) — no
  device-dispatch site exists at all. Overlaps general BASIC + the tape/printer stacks.
- **OPEN random `LEN=`** — record length hard-wired to 256; `LEN=128` won't parse.
- ~~**BLOAD `offset`** — load address comes solely from the file header; no relocation param.~~ ✅ D-BLOADOFS (2026-10-07).

**Tier 3 — quality-of-life.**

- `FILES` / `KILL` wildcard filespec matching.
- `CLOSE` channel-list form.
- `INPUT#` / `LINE INPUT#` multi-variable lists.
- `MAXFILES` range (2 → up to 15); `GET`/`PUT` record numbers > 255.

**Cross-cutting (straddles general BASIC, not disk-specific):** numeric `INPUT#`
(already tracked Phase-3), keyboard `INPUT$(n)`, console `INPUT`.

**Already honestly out-of-scope (documented, not silent):** `LOC`, `DSKI$`, `DSKO$`
(direct-sector, Phase-3); the CLOSE / LINE INPUT# thin *verification* cells.

---

## 4. Doc-accuracy discrepancies this sweep caught

1. **`NAME` "shares the M35 refusal".** [spec-diskbasic-verbs.md](spec-diskbasic-verbs.md)
   §1 states the `NAME` verb rejects a rename collision. It does **not**: the handler
   overwrites the dir entry with no "new exists" check ([basic/files.asm@28588c4:731](../../../basic/files.asm),
   its own comment: *"no 'new already exists' check (own design)"*). The M35 collision
   refusal + `test_fren_collision` are on the **BDOS `$17` FREN** path (MSX-DOS / `.COM`),
   which the BASIC verb does not route through. → spec corrected.
2. **`CALL FORMAT` "no prompts".** The [format.asm](../../../basic/format.asm) header comment
   says the format path shows no prompts, but `do_format` reads an interactive
   `1=360k 2=720k?` menu ([format.asm `do_format`](../../../basic/format.asm)). → comment corrected.

---

## 5. Disposition

Per [spec-before-implementation](../../../README.md): the gaps above are captured here (the
sweep) and specced for sign-off in
[spec-diskbasic-option-closure.md](spec-diskbasic-option-closure.md) **before** any code.
Closure order recommended: Tier 1 (VRAM `,S` + silent-parse hygiene, one work item on the
shared parse sites) → Tier 2 → Tier 3. Each closed option must land a gate cell in
`make diskbasic-acceptance` so an option can no longer silently regress — the same lesson
the ASCII-save arc and the scoreboard's F2 finding already taught.

## Provenance

Sweep performed 2026-07-08 by static read of `basic/*.asm` (parser acceptance) cross-checked
against published MSX-BASIC user-syntax. No reference ROM read. Companion documents:
[spec-diskbasic-verbs.md](spec-diskbasic-verbs.md) (verb behaviour),
[diskbasic-verb-coverage.md](diskbasic-verb-coverage.md) (per-verb scoreboard),
[tier2-bdos-coverage.md](tier2-bdos-coverage.md) (BDOS function scoreboard).
