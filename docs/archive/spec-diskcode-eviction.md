<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Spec — evicting the disk code from the main ROM

> Archived: the history of the move. The current design is [docs/archive/disk/disk-code-home.md](disk/disk-code-home.md).

**Status: written 2026-09-17; five verbs moved under it (D-MKINT, D-CVMOVE,
D-DSKFMOVE, D-LRSETMOVE, D-FIELDMOVE). RE-FRAMED 2026-09-18 by the ruling in
§0.0, which replaces the denominator this spec was originally organised around.**
Ruled by Joost, 2026-09-17: *"There should probably be hardly any disk code left
in the main Rom."*

## 0.0 🏗️ THE GOVERNING EQUIVALENCE (Joost, 2026-09-18)

> *"Lets consider main + sub our replacement of reference main; the end result
> should be similar to the reference both for with disk and without disk."*

**`main.rom` + `sub.rom` TOGETHER are our replacement for the reference's BASIC
ROM. `disk.rom` is our replacement for its disk ROM.** The sub ROM is an
artefact of our size budget, not an architectural tier: nothing about a byte's
placement may depend on which of the two it landed in.

Three consequences, and they settle questions this spec previously left open:

**(1) THE CONSTRAINT REACHES `sub.rom`.** This spec used to ask whether "no disk
code in main" stopped at main or propagated. Under the equivalence it is not a
question: disk *implementation* in `sub.rom` is exactly as misplaced as disk
implementation in main. The disk-only tenants in `sub.rom` page 1 — **2.2–3.7 KB,
measured 2026-09-18, see §0.2** —
the FAT primitive engine above all — are there because `sub.rom` was the only
ROM with room in the D-DISKABI era (2026-07-19), which is a HISTORICAL
placement, not a designed one. They are in scope.

**(2) THERE IS NO DISKLESS BUILD, AND THERE MUST NOT BE ONE.** The reference
ships ONE BASIC ROM that works both with and without a disk ROM; the disk ROM's
presence is the only thing that differs. A `DISK_RESIDENT` conditional-assembly
switch producing a second main would therefore be LESS faithful, not more — and
it was recommended to Joost on 2026-09-18 before this ruling and is now
withdrawn. **The build arrangement we already have is the correct one**: the
same `main.rom` + `sub.rom` in both machines, with slot 3-1 empty for
`C-BIOS_MSX1_EU_REPACK_NODISK`. What is wrong is the CONTENT, not the build.

**(3) THE DISKLESS TARGET STOPS BEING A SEPARATE OBLIGATION.** Once every disk
implementation is behind a hook, a diskless machine behaves like the reference
for free: the cells are unclaimed, `chan_gate` raises ERR 5, and that is the
whole of it. §9's obligation becomes a CONSEQUENCE of the architecture rather
than a thing each slice must remember.
⚠️ **WHAT STAYS IN MAIN ON A DISKLESS MACHINE IS THE HOOK STUB ITSELF.** The
reference's diskless main ROM still crunches `MKS$` and answers ERR 5
(docs/archive/spec-basic-nodisk.md §1), so ~10 B per verb of `ld hl,H_x` +
`call chan_gate` is FAITHFUL main-ROM BASIC. "No disk code" means no disk
IMPLEMENTATION; it has never meant no disk SURFACE.

🎯 **AND THE TARGET BECOMES CHECKABLE.** "Hardly any disk code" is a judgement;
*"no disk-implementation symbol is reachable in main+sub"* is an invariant a
gate can hold. That is a better end state than any byte count in §1, and
designing that gate is part of this work rather than a follow-up to it.

## 0.2 🟢 WHAT sub.rom's DISK CODE ACTUALLY COSTS — MEASURED 2026-09-18 (D-SUBDISK)

§0.0 put `sub.rom`'s disk-only tenants in scope and priced them at "~4.8 KB".
That was HAND CLASSIFICATION of label spans — my reading, never a tool's — and it
was the last unmeasured quantity this plan rested on. Main's half was already
derived (`carve_scout.py --census`: 2408 B total, 250 SHARED, 2158 PRIVATE).

`evidence/subdisk_census.py@75c35e018` computes it as a closure DIFFERENTIAL over
`check_dead_code.Spans`, which already resolves fall-through and shared-tail
edges: seed the disk-only tenants, subtract what every other tenant reaches, and
what remains is alive ONLY because of the disk.

| | bytes | spans | meaning |
|---|---|---|---|
| **LOW** | **2178 B** | 133 | minus every other tenant, INCLUDING `bload`/`save` — a strict lower bound |
| **HIGH** | **3708 B** | 221 | minus the unmixed only, i.e. `bload`/`save`'s disk arms leave too, which they would |

🔴 **IT IS A BRACKET AND NOT A NUMBER ON PURPOSE.** `bload_tenant` and
`save_tenant` serve TAPE AND DISK. Counting them as disk over-states; excluding
them subtracts the FAT code their disk arms need, which under-states. Picking one
and calling it "the" figure is precisely the hand classification this replaces.

**So sub.rom's disk cost is 2.2–3.7 KB, and the ~4.8 KB was high by 30–120 %.**

⚠️ **THE SIZE MODEL HAD A TRAP, AND A SANITY CHECK IS WHAT FOUND IT.**
`Spans.size()` is label-to-NEXT-LABEL, so it includes PADDING: summed over all of
`sub.rom` it gives 62611 B for a 32768 B ROM — **1.91×** — because a few spans sit
before the page-boundary pads (`sub_p1_ping` alone measures 16203 B). The first
cut of this measurement reported an "upper bound" of **34705 B, more than the ROM
holds**, and that impossibility is the only reason the flaw surfaced at all.
Those spans are now excluded by name, the exclusion is PRINTED rather than
silent, and `--selftest` asserts the over-count still exists — if the whole-ROM
ratio ever looks plausible, the pads have moved and the exclusion list is stale.

## 0.1 🏗️ ONE FAT12 ENGINE (Joost, 2026-09-18)

> *"we'd obviously don't want two FAT12 engines; if needed we need to
> parametrize where it has its buf"*

Costing the move surfaced that `disk.rom` already carries its own FAT12 engine
for BDOS/MSX-DOS, so BASIC's engine arriving there would make two. **That is
ruled out.** One engine serves both.

🟢 **THE TWO CONTROL BLOCKS ARE ALREADY BYTE-IDENTICAL IN LAYOUT** (read
2026-09-18 from `disk/equates.inc SECTOR_BUF, FAT_NAMEPTR` and `basic/sysvars.inc@7c29803:2831-2866`).
Same fields, same order, same offsets — `+0` SECPERCLUS, `+1` FATSTART, `+3`
FIRSTROOT, `+5` ROOTSECS, `+7` FIRSTDATA, `+9` CURCLUS, `+B` CLUSSEC, `+C`
FIRSTCLUS, `+E` FILESIZE, continuing identically through `FAT_DIRREM`. Only the
BASE differs: `$E4A0` (disk) against `$E9C0` (BASIC). **So parametrising the
base is a base change, not a rewrite** — the expensive-sounding half of this is
already done and nobody noticed.

🔴 **CORRECTED 2026-09-18 (D-FATENG): BOTH ENGINES HAVE TWO BUFFERS.** This
paragraph claimed the disk-side engine had ONE `SECTOR_BUF` and that the split
was BASIC's alone. It has `SECTOR_BUF` (`$E2A0`, 512 B) **and `WBUF` (`$E560`,
512 B)** — `disk/equates.inc SECTOR_BUF, WBUF` — exactly mirroring BASIC's `FSECTOR_BUF`
(`$E5C0`) / `FWBUF` (`$E7C0`). The data/metadata split is the SAME STRUCTURE on
both sides; only the base addresses differ. That makes unification easier than
this section assumed, not harder, and it is why §0.1a's measurement of the
reference matters for the SHAPE rather than for whether we keep two buffers.

🔬 **SO THE FIRST MEASUREMENT IS JOOST'S OWN QUESTION, AND IT IS BLACK-BOX.**
*"unless bdos actually uses the same buf as disk basic — on the reference"*
(2026-09-18). If the reference's BDOS and Disk BASIC share one sector buffer,
there is nothing to parametrise at all and OUR two-buffer split is the thing to
reconsider. **This is observable without a disassembly**: run a Disk BASIC file
operation on the CF-3300, read the candidate RAM window through the DEBUGGER,
then run a BDOS call and read the same window — if both disturb the same bytes
they share. RAM is data; reading it is the same line D-CFARCH and the hook
census already work on. ⚠️ Needs a negative control (a window neither touches)
and a positive one (a window Disk BASIC demonstrably writes), or an agreement
proves nothing *a case that agrees can agree for the wrong reason*.
### 0.1a 🟢 MEASURED 2026-09-18 (D-FATBUF): THE REFERENCE KEEPS THEM SEPARATE

`evidence/fatbuf_probe.py@3934b4f4d`, on the National CF-3300. The probe builds its own
FAT12 disk so it knows every sector's bytes, reads a file across a cluster
boundary — forcing a chain walk with file data live — and then searches
`$8000-$FFFF` for the payload and the FAT sector in 64-byte windows.

**After the walk, FOUR regions are resident at once:**

| region | size | holds |
|---|---|---|
| `$DD77-$DE76` | 256 B | file data |
| `$E595-$E794` | 512 B | FAT sector |
| `$ED95-$EF94` | 512 B | file data |
| `$EF95-$F194` | 512 B | FAT sector |

🎯 **FILE DATA AND FAT METADATA ARE LIVE SIMULTANEOUSLY, AT DISTINCT ADDRESSES**
— and the second pair is ADJACENT: 512 B of file data at `$ED95` immediately
followed by 512 B of FAT at `$EF95`. That is the shape of a deliberate
two-buffer arrangement, not of one buffer re-read.

**So zerobas' `FSECTOR_BUF`/`FWBUF` split is NOT our invention after all.** The
choreography `basic/field.asm` documents — the record survives a chain walk
because metadata goes elsewhere — is what the reference does too. §0.1's worry
that we had invented a divergence is answered: we had not.

**What this does to the one-engine plan (§0.1):** the engine does NOT have to
collapse to a single buffer to match the reference. It has to be able to address
TWO. The parameter §0.1 asks for is therefore real, and the two control blocks
being byte-identical in layout (only the base differs) is what makes it cheap.

⚠️ **WHAT IT DOES NOT SETTLE, AND JOOST'S QUESTION WAS NARROWER THAN THIS.** He
asked whether *BDOS* shares *Disk BASIC's* buffer. This measures file-data
against FAT-metadata WITHIN Disk BASIC's own file I/O. The two extra regions
(`$DD77`, `$E595`) are unattributed — a second drive's buffers, a BDOS set, or a
cache; the probe reads WHICH BYTES ARE RESIDENT, never which routine wrote them.
Attributing them is a separate measurement and is not claimed here.
⚠️ The 256 B region is the size `LOC(1)` counts in (it reported 256 and 768),
which is consistent with a per-channel record buffer — noted as an observation,
not a conclusion.

🔴 **THE INSTRUMENT TOOK EIGHT CORRECTIONS AND EVERY FAILURE LOOKED PLAUSIBLE.**
Recorded in the probe's own docstring because the class matters more than this
result: a diff against an idle control (boot already fills the buffer), a 30-byte
directory entry that shifted the whole image, a FAT too flat to locate, a
contiguity assumption broken by scattered clusters, the CF-3300's boot date
prompt eating every line, Tcl substituting `$` out of `A$=INPUT$(...)`, a witness
that matched the screen ECHO of the line printing it, and windows sampled at 512
B against a machine that buffers in 256. **None raised an error; each produced a
clean-looking table.** The run that finally answered did so only because the
probe refuses instead of reporting — and the fix that ended it was to stop
hand-rolling injection and drive `probes/lib/omsx_repl.py`, which had already
solved all five typing defects years of this tree ago.

This is the continuation of
[spec-diskbasic-hook-rearchitecture.md](disk/spec-diskbasic-hook-rearchitecture.md),
which settled the MECHANISM (a verb's hook points at a disk-ROM body) and took it
through phases 0–3. **That document is the mechanism; this one is the
DENOMINATOR.** It does not restate the slot model, the ABI measurement or the
phase-3 blocker; it says how much disk code is in main, what shape it is, what
each piece costs to move, and in what order.

---

## 0. The one-line target — as re-stated by §0.0

Main+sub keep the **parse**, the **error raise** and the **hook surface**.
`disk.rom` gets the **work**. Nothing that only a disk can do should occupy a
byte of main+sub.
⚠️ This section read *"a byte of main page 1"* until 2026-09-18; §0.0 is why
that was too narrow in two directions at once — it excluded `sub.rom`, and it
excluded main's low region.

---

## 1. The denominator, measured 2026-09-17 — AND SUPERSEDED

🔴 **READ §0.0 FIRST. THIS SECTION IS KEPT FOR ITS MEASUREMENT, NOT FOR ITS
FRAMING.** Under the governing equivalence the denominator is not "disk code in
main page 1" but "disk IMPLEMENTATION anywhere in main+sub", which is a larger
set and a differently-shaped one. The figures below are still the best reading
of the six files they cover; they are simply not the whole subject any more.

🔴 **AND THE CENSUS UNDER-COUNTS ITS OWN SUBJECT, THREE WAYS** (found 2026-09-18
by an independent review of this spec, each verified against the tree):

1. **`basic/fatiow-body.inc` IS MISSING FROM THE FILE LIST** although
   `basic/fat.asm@7c29803:341` includes it (`fat_io_putbyte` / `fat_io_close`). A census
   whose own subject includes a file it does not list is not a denominator.
2. **`basic/files.asm` IS NOT "DISK CODE AND NOTHING ELSE".** Roughly half of
   its 1459 B is device-generic or tape code — the `LPT:`/`CRT:`/`CAS:` channel
   arms, `merge_cas`, `read_into_strscr` (whose external callers are the CONSOLE
   `INPUT`), `fname_expr`, `ex_maxfiles`, `init_filechan`, the `fch_check*`
   readers that serve EOF/LOF/LOC for every device. The sentence "six files that
   are disk code and nothing else" overclaims by about a third of the largest
   file.
3. **THE FAT LAYER IS NOT THE BULK AND NEVER WAS.** Measured 2026-09-18 from
   `build/basic-reloc.sym`: `fat.asm` + `fatio-body.inc` + `fatiocreate-body.inc`
   is ~315 B, ~394 B with the omitted `fatiow-body.inc`. That is ~16 % of the
   set. The bulk is `files.asm` (1459 B) and `field.asm` (634 B). **§6 ordered
   "the FAT layer" as the big step twice, and it was never the big step** — §6.1
   half-caught this in the course of getting the blocker wrong.

`tools/carve_scout.py --census` over the six files as originally listed —
`basic/fat.asm`, `basic/files.asm`, `basic/field.asm`,
`basic/fatio-body.inc`, `basic/fatiocreate-body.inc`, `basic/randio-body.inc`:

```
215 labels defined, 181 in page 1
**2394 B leaves page 1** if they move
  SHARED (called from outside -- must stay, or become call-backs):  250 B  (22 entries)
  PRIVATE (moves with the verb):                                   2144 B  (159 labels)
```

**Against 69 B free in main page 1 and 32 B in the low region (2026-09-17.)**
So this one direction is worth roughly thirty times everything carving has
produced in this tree, and it is the reason no other budget question needs
answering first.

⚠️ **THE BOUNDARY IS THOSE SIX FILES AND NOT A BYTE MORE.** `basic/save.asm`,
`basic/cload.asm` and the `BLOAD`/`LOAD`/`RUN` loaders are **tape AND disk** —
they dispatch on the device, so they are not disk code that can leave. Whether
their disk arms can be split out is a SEPARATE question and is not priced here.
Quoting 2394 B as "the disk code in main" without that sentence would be
overclaiming by omission.

## 2. What the destination looks like — and it is not 8415 flat bytes

```
disk free (0x00 runs >= 16 B) = 8415 B in 32 runs  (2026-09-17)
  $6ACC-$75A4  2777 B   next pin $75A5
  $5602-$5FE4  2531 B   next pin $5FE5
  $50E3-$53A6   708 B   next pin $53A7
  $75A8-$77B7   528 B   next pin $77B8
  $4EE1-$4FB7   215 B   next pin $4FB8
  $7F35-$7FD0   156 B   next pin $7FD1
```

🔴 **THE SPACE IS FRAGMENTED BY PINNED KERNEL ADDRESSES**, so "8415 B free" is
not a budget a 2144 B body can be dropped into. **2144 B fits the largest hole
(2777 B) with 633 B to spare, and nothing else does.** Any plan that assumes
flat space is wrong; a plan that lands the bulk in `$6ACC` and the leaves in the
smaller runs is the shape that fits. **Re-read `make basic-reloc`'s disk section
before every move** — the runs shift as bodies land, exactly as main's wall does.

## 3. The mechanism, corrected

The hook re-architecture spec has this; the correction below does not, because it
was made after that document was written and **its absence misled a whole slice
of work on 2026-09-17**.

* **Main → disk** is the hook: `ld hl,<cell>` + `call chan_gate`. Unclaimed → ERR
  5, trappable, which is what a diskless machine must answer.
* **Disk → main, page 0** is a plain `call`: `disk.rom` is a PAGE-1 ROM, so while
  it is mapped, page 0 still holds slot 0 and main's **low region is callable by
  absolute address**. Declared in `gen_resident_abi.py`'s CODE list, which is
  ceiling-checked to be below `__MEAS_LOW_END`.
* **Disk → main, page 1** is `calbak` — `ld iy,(EXPTBL-1) / jp CALSLT` — with the
  target in `IX`. 🔴 **IT EXISTS, AT NINETEEN CALL SITES**, reaching six page-1
  targets declared in the CALLBACK list. Its ABI is **measured two-sided**
  (D-XSLOTABI): HL/DE/BC/A cross both ways intact, and CF crosses too.
* **RAM** crosses freely: the work area is mapped throughout. Declared in the RAM
  list.

⚠️ **I TOLD JOOST THIS CALL "HAS NEVER BEEN MADE IN THIS TREE" AND THAT ITS PRICE
GATED THE CHANNEL VERBS. BOTH WERE FALSE**, and I filed the second into TODO
before checking. The source was stale prose: `gen_resident_abi.py`'s own
paragraph said its CALLBACK list was *"Empty today, and that is a statement, not
an oversight"* while the list held six names. **A PLAN BUILT ON A DOCUMENT'S
PROSE INSTEAD OF ITS DATA IS A PLAN BUILT ON WHAT WAS TRUE ONCE.**

## 4. The defect this fixes, which is not a byte count

🔴 **EVERY GATE-ONLY HOOK IS A PRESENCE TEST, AND MAIN REDOES THE WORK AFTER IT.**
Measured on `CVI`/`CVS`/`CVD` (D-CVMOVE): after the hook returned *claimed*, main
ran the entire conversion regardless — so a foreign disk ROM that claimed `H_CVI`
and computed the answer had it **overwritten on the way out**. The same shape
held for `DSKF` and holds for every cell still pointing at `hk_present`.

🎯 So each remaining verb is the **same fix**, not a fresh design: move the work
behind the hook, leave the parse and the raise in main. That is why §6's order is
a queue rather than a research programme.

## 5. Eight rules, each one paid for on 2026-09-17

1. 🔴 **`STRSCR` IS NOT A MARSHALLING BUFFER.** It is where `MKI$`/`MKS$`/`MKD$`
   stage their result, so `CVI(MKI$(258))` hands a body a string whose body IS
   `STRSCR+1`. Staging a pointer there wrote over the value being converted:
   **12 of 32 rows DIFF**, and the 20 that stayed green were the arguments that
   are not staged strings. **A ROUND TRIP IS WHERE A SHARED SCRATCH BUFFER
   ALIASES ITSELF** — and a round trip is the case these verbs exist for.
2. 🎯 **BEFORE MARSHALLING ANYTHING, ASK WHETHER IT IS ALREADY IN RAM OR ALREADY
   BELOW `$4000`.** For the CV trio it was both: the descriptor was in `STRPTR`
   and `pu_deref_body` was at `$28C1`, so the body deref'd it itself and the
   marshalling I wrote first was pure risk.
3. 🟢 **A TRIVIAL PAGE-1 HELPER SHOULD VANISH, NOT MOVE.** `flt_int_result` only
   set `FACTYP := 2`; the body does that inline and a page-1 address stopped
   being a dependency of a routine that runs in another slot. Only a substantial
   helper forces the promote-or-call-back decision.
4. ⚠️ **A REGISTER GUARD MOVES WITH THE WORK IT GUARDS.** `DSKF`'s count used to
   run main-side under its own `push iy`; it runs inside the handler now, so the
   guard had to span the GATE instead. That survives a build and dies in a probe.
5. ⚠️ **AN ARGUMENT IN A REGISTER MUST CROSS IN RAM.** `chan_gate` clobbers `DE`
   building its own return address — the first cut of D-DSKFDRV checked `DE`
   after the gate, tested `cg_back`, and made every `DSKF` answer `Bad drive
   name`, with the TIER 3 row passing because it expects a refusal.
6. 🟢 **ERROR ORDER IS OFTEN FREE.** Moving the checks above the gate is
   unobservable when both paths raise the same error — for the CV trio the
   too-short check and the unclaimed gate both raise ERR 5. **Say which two
   errors coincide**, do not assume they do.
7. ⚠️ **A NEW SECTION HEADER NEEDS A CITATION.** `make basic-reloc` refuses one
   without it. Cite the section that establishes the verb as the disk ROM's, and
   the measurement the body rests on.
8. 🔴 **THE MEASUREMENT MOVES WITH THE CODE IT GUARDS.** `DSKF`'s `drive <= 2`
   bound and the four-points-above / two-below reading that fixed it now live
   beside the check in `disk/kernel.asm`. A bound whose evidence stays behind in
   another ROM is a bound nobody can re-derive.

## 6. The order, and why it is this one

Each step is one slice: move, build, verb probe, knife, `kwsweep`, full battery,
one commit.

| # | what | state |
|---|---|---|
| 1 | `MKI$` | ✅ D-MKINT — the exemption was marshalling, not implementation; +13 B |
| 2 | `CVI` `CVS` `CVD` | ✅ D-CVMOVE — +14 B main, −38 B disk; 0/32 DIFF |
| 3 | `DSKF` | ✅ D-DSKFMOVE — +4 B main, −37 B disk; identical on all six drive points |
| 4 | `LSET` `RSET` | ✅ D-LRSETMOVE — +9 B main, −47 B disk; fldwidth 49/49 |
| 5 | `FIELD` | ✅ D-FIELDMOVE — **−23 B main, −18 B disk**; §7.6 |
| 6+ | everything below | ➡️ **RE-ORDERED BY §6.2 (2026-09-18)** |

### 6.1 🛑 THE FAT LAYER CANNOT LEAVE UNTIL THE LOADERS DO — measured 2026-09-17, AND WRONG

🔴 **THIS SECTION'S CALL-SITE LIST IS WRONG AND ITS BLOCKER IS MIS-NAMED.**
Corrected 2026-09-18; the original is kept below because the reasoning it
contains about hot-path cost is sound and only its INPUT was bad.

**(a) Three of the six "files outside" are not in main at all.**
`basic/bload-body.inc`, `basic/fat-prim-body.inc` and `basic/fat-delete-body.inc`
are `include`d only from `sub/*.asm` (`sub/bload.asm dev_cas`, `sub/fatprim.asm@7c29803:250`,
`sub/fatprim.asm@7c29803:251`); `basic/main.asm` includes none of them. Their call sites
bind SUB-LOCALLY and pin nothing in main. The main-side count is **13 sites in
five files**, not 25 in six.

**(b) The list omits the caller that actually does the pinning.**
`basic/input.asm arl_set_src` — `arl_set_src` — installs `fat_io_getbyte` into the
`ARL_GETBYTE` RAM vector (`basic/sysvars.inc ARL_GETBYTE`), and `arl_getbyte`
(`basic/files.asm arl_getbyte`) jumps through that vector **once per byte** from three
loops (`ascii_read_lines`, `read_into_strscr`, `sidr_lp`).

**(c) 🔴 AND THE COUNT HAS NOW BEEN WRONG FOUR TIMES, SO IT IS A TOOL.**
`evidence/fatdep_census.py@75c35e018` derives it from the transitive `include` closure of
`basic/main.asm` — what the main ROM actually assembles — and carries a selftest
proving the closure walks nested includes and excludes a sub-only file. Run it;
do not quote this paragraph.

| reading | figure | what was wrong |
|---|---|---|
| §6.1 as written, 2026-09-17 | 25 in six files | three of the six are `include`d only by `sub/` |
| the correction, 2026-09-18 | 13 in five | dropped `basic/files.asm` (7 sites); relayed, not re-derived |
| a hand grep, same day | 20 in five | its entry list omitted `fat_io_append` |
| **the tool** | **21 in five** | derived, with a selftest |

**And the split is what matters, not the total:**

| class | count | what it means |
|---|---|---|
| **VECTOR** | **3** | `ld hl,fat_io_getbyte` stored into `ARL_GETBYTE` — `cload.asm cas_ascii_drive`, `files.asm init_filechan`, `input.asm arl_set_src`. Dispatched ONCE PER BYTE. **This is the pin.** |
| CALL | 18 | ordinary `call`/`jp`; moves with its verb or becomes a call-back |

⚠️ **AND THE FRAMING WAS WRONG TOO, WHICH IS WHY THIS LOOKED UNMOVABLE.** These
are not TAPE code depending on FAT. They are SHARED loaders that dispatch on
DEVICE, whose disk arm calls FAT — and the dispatch is three instructions:
`arl_set_src` chooses between `fat_io_getbyte` and `cas_in_getbyte`. Reading
them as a tape/disk entanglement is what produced "the FAT layer is pinned in
main".

🟢 **AND §6.2a DISSOLVES THE PIN.** The vector can hold a main-side trampoline
that crosses to `disk.rom`: one inter-slot call per byte, measured on 2026-09-18
at 0.859 ms/byte against the reference's 4.297 — **0.20×**. The per-byte vector
is exactly the case step 7 was run for, and it lands on the side that says the
crossing is affordable. What remains for steps 11/12 is placement, not price.

🎯 **SO THE BLOCKER IS NOT A CALL COUNT. IT IS A RAM VECTOR.** A page-1 address
in ANOTHER SLOT is not callable through `ARL_GETBYTE`, and that — not the number
of `call` sites — is why the byte cursors are resident. This is a sharper
statement and a more tractable one: a static call site can become a call-back,
but a per-byte indirect vector cannot become an inter-slot one at any acceptable
price. **The fix is to move the LOOP to where the cursor is, not the cursor to
where the loop is** — which is precisely what `sub/bload.asm` already does for
BLOAD, so the pattern is proven in-tree rather than proposed.

⚠️ **THE ORIGINAL TEXT FOLLOWS, FOR ITS COST REASONING ONLY. Its file list and
its "25 call sites" are superseded by (a) and (b) above.**

#### 6.1-orig (superseded 2026-09-18)

This spec listed the FAT layer as "the bulk" and put it at step 5. **That order
is wrong, and the census is what hid it**: `--census` reports a label as SHARED
by counting callers *outside the six files*, but it does not say WHO, so
"250 B shared" read as a small frontier when part of it is a hard pin.

**Six files outside the six call the FAT I/O layer directly:**

```
basic/bload-body.inc        fat_io_getbyte x8, fat_mount x1
basic/cload.asm             fat_io_open x2, fat_io_getbyte x4, fat_find x2, fat_mount x1
basic/fat-delete-body.inc   fat_find x1, fat_mount x1
basic/fat-prim-body.inc     fat_mount x1
basic/print.asm             fat_io_putbyte x1
basic/sv-diskwr.inc         fat_io_create x1, fat_io_close x1, fat_io_putbyte x1
```

🔴 **THESE ARE THE TAPE/DISK SHARED LOADERS — the exact code §1 and §11 declined
to price.** `LOAD`/`RUN`/`BLOAD`/`SAVE`/`PRINT#` dispatch on the DEVICE, so they
are not disk code that can leave; and while they stream bytes through
`fat_io_getbyte`, the layer they stream through cannot leave either. Moving it
regardless would turn 25 plain `call`s into 25 inter-slot calls on the hot path
of every disk load — at 0.156 ms each (D-XSLOTPRICE) on a machine already ~3×
slower than the reference.

🎯 **SO THE REAL STEP 5 IS A QUESTION, NOT A MOVE:** can each loader's disk arm
be split from its tape arm, so the arm and the layer move together? That is the
prerequisite, it is unpriced, and it is where the next measurement belongs —
**not** in starting a move that ends 25 calls deep in the wrong slot.
⚠️ Until it is answered, the FAT layer is **pinned in main**, and the honest
figure for what can leave today is **§1's 2394 B MINUS the FAT layer and its
frontier**, which this spec does not yet break out.

🎯 **THE SMALL VERBS FIRST IS NOT TIMIDITY.** Each one pays for the next by
freeing main page 1 — 22 B this morning, 69 B now — and each proves one more of
§5's rules against a real probe before the bulk move depends on it.

### 6.2 ➡️ THE ORDER UNDER THE GOVERNING EQUIVALENCE (2026-09-18)

Steps 1–5 were the right work and stay done. What follows them is re-ordered,
because §0.0 changed the subject and §6.1(b) changed the blocker.

**The rule that orders the rest: MOVE A LOOP TO ITS CURSOR, NEVER A CURSOR TO
ITS LOOP.** §6.1(b) is why. Every remaining step is an instance of it.

| # | what | gate on it |
|---|---|---|
| 6 | 🔬 **MEASURE: does the reference's BDOS share Disk BASIC's sector buffer?** | §0.1 — decides whether there is a parameter at all. **Nothing moves before this.** |
| 7 | 🔬 **MEASURE: does the reference cross slots per BYTE for sequential file I/O?** | §6.3 — decides whether loop duplication is required or is wasted bytes |
| 8 | the FAT engine to `disk.rom`, ONE copy, base parametrised per §0.1 | needs 6; needs a scratch build to prove the fragmented fit |
| 9 | the tokenised `LOAD` loop (`dpl_*`) **+ the stream cursor `fat_io_getbyte`** — 🔴 not "already disk-only" (§6.5) and 🛑 not sufficient alone (§6.6) | ✅ **MEASURED §6.2c**, ✅ **SCOPED §6.5**, ✅ **PORTED §6.6g**, 🏗️ **UNBLOCKED §6.6m: `H_FOPEN` ($FE5D) + a selector, ruled by Joost** |
| 10 | `OPEN`/`CLOSE` disk arms + the channel write-back manager | needs 8; 🏗️ **UNBLOCKED by §6.6m — same cell, another selector value; no longer "blocked the same way", it is the same work again** |
| 11 | `INPUT#` / `INPUT$` loop copies beside their cursor | needs 7 |
| 12 | `PRINT#` — the one consumer with no loop of its own to move | needs 7; see §6.3 |
| 13 | the `sub.rom` disk-only tenants (**2178–3708 B, §0.2**): `fatprim`, `dirverb`, `fcbname`, and BLOAD's / SAVE's disk arms | in scope only because of §0.0 |
| 14 | 🛡️ **the gate**: no disk-implementation symbol reachable in main+sub | §0.0's checkable end state |

⚠️ **STEP 13 IS WHY THIS DOES NOT FIT IN ONE PASS.** main's ~2.2 KB plus
`sub.rom`'s 2.2–3.7 KB is **4.4–5.9 KB** against `disk.rom`'s 8314 B free — but that free
space is **32 runs, largest 2712 B** (`tools/check_disk_walls.py`, 2026-09-18).
Staging is forced by fragmentation, not chosen for caution. **Every step
re-reads the walls before it starts; none of them may quote a figure from here.**

### 6.2a 🟢 STEP 7 MEASURED 2026-09-18 (D-SEQIO) — AND IT INVERTS §6.3 FOR TWO OF THE STEPS

`evidence/seqio_stopwatch.py@a5bdd1314`, both machines, stored-mode programs timed with
`TIME`. ⚠️ `TIME` counts VDP interrupts — **60 Hz on the Japanese CF-3300, 50 Hz
on our EU repack** — so the headline is NORMALISED against a calibration loop
each machine runs itself, in which the tick rate cancels.

| machine | cal (1000 it) | loop (512 it) | io (512 B) | per byte, cal units | per byte, ms |
|---|---|---|---|---|---|
| CF-3300 (60 Hz) | 97 | 92 | 224 | **2.66** | 4.297 |
| zerobas (50 Hz) | 249 | 244 | 262 | **0.14** | 0.703 |

🔴 **THE REFERENCE SPENDS 2.66 EMPTY-LOOP-ITERATIONS PER BYTE OF SEQUENTIAL
INPUT; WE SPEND 0.14** — normalised, so machine speed is not the cause. We are
**20× faster per byte** on a tree that is otherwise 2.5–3.8× SLOWER at
interpretation (D-SPEEDPROF). Whatever the reference does per byte is expensive:
4.3 ms is ~27× a single inter-slot crossing at D-XSLOTPRICE's 0.156 ms.

**Adding one crossing per byte to our path gives 0.859 ms/byte — still 0.20× the
reference.** So for the BASIC-visible byte verbs, a per-byte crossing is not the
catastrophe §6.3 assumed; it disappears into interpretation that is already
there.

🔴 **BUT IT SETTLES STEPS 11 AND 12 ONLY, AND NOT STEP 9.** `INPUT#`, `INPUT$`
and `PRINT#` pay a whole BASIC statement's worth of interpretation per byte, and
that is what a crossing would hide behind — it is the case this probe measures.
**The tokenised `LOAD` loop runs INSIDE the ROM with no interpreter overhead per
byte, so a crossing there is pure addition against nothing.** Its cost is not
measured here and must not be inferred from this table.

➡️ **CONSEQUENCES FOR THE ORDER:** step 11's loop duplication is **not forced**
— `INPUT#`/`INPUT$` may keep their cursor across the seam. Step 12's `PRINT#`
may cross per byte without being a regression, which removes the dilemma §6.3
left it in. Step 9 keeps its loop-to-the-cursor requirement until measured.

⚠️ **THE CONTROL'S BIAS POINTS THE SAFE WAY**: `loop` subtracts a string
ASSIGNMENT from a string-valued FUNCTION call, so a little call overhead stays
inside the I/O figure, making file I/O look DEARER than it is. That inflates
both sides and cannot manufacture the 19× normalised gap.

### 6.2b ⛔ STEP 9 IS STILL UNMEASURED, AND THE OBVIOUS METHOD DOES NOT WORK (2026-09-18)

§6.2a settled steps 11 and 12 and explicitly left step 9 open: the tokenised
`LOAD` loop runs INSIDE the ROM with no per-byte interpreter overhead for a
crossing to hide behind. `evidence/loadtime_probe.py@3934b4f4d` was built to close it and
**cannot**.

**Why.** The two clock reads sit either side of the `LOAD` in separate injected
lines, so the second fires on the HARNESS'S TIMETABLE, not when the work
finishes. On the CF-3300:

| | `ctl` | `load` | both equal |
|---|---|---|---|
| step = 14 s | 1678 jiffies | 1606 | the 28 s injection gap |
| step = 3 s | 360 jiffies | 307 | the 6 s injection gap |

Every configuration measures the gap; the load vanishes inside it and the
difference is jitter — **negative**, which is what the probe's `load > ctl`
control caught. Shortening `step` below the load does not rescue it: a 7.6 KB
load completes in **under 3 seconds**, already below the step the injector needs
(at 3 s the calibration case broke, its loop still running at capture).

🟢 **THE ONE FIGURE IT DID ESTABLISH, as an upper bound:** a 7603-byte tokenised
`LOAD` is **under 3 s on the CF-3300** — under ~0.39 ms/byte and plausibly far
less. That is the same order as D-XSLOTPRICE's 0.156 ms crossing, which is
precisely why step 9 cannot be decided by assertion.

➡️ **THE METHOD THAT WOULD WORK**: `LOAD"P.BAS",R` with the marker as the loaded
program's FIRST line, so the second clock read is triggered by the WORK and no
injection gap intervenes. It needs a genuinely tokenised marker line — obtained
by having the machine `SAVE` one once and padding it with the probe's REM
generator, **not** by guessing MSX token bytes.

➡️ **SUPERSEDED THE SAME DAY BY §6.2c**, which built exactly the instrument
this paragraph specified and got an answer. The diagnosis above is kept because
it is the reason the second attempt was shaped the way it was.

### 6.2c 🟢 STEP 9 MEASURED 2026-09-18 (D-LOADRUN) — §6.3 STANDS, AND IT IS NOW A NUMBER

`evidence/loadrun_probe.py@3934b4f4d` is the instrument §6.2b specified. Two changes make
the clock honest:

  * **`LOAD"x",R`**, with the marker as the loaded program's FIRST line — so the
    second clock read is triggered BY THE WORK and the injection gap that
    defeated `loadtime_probe` cannot intervene. The capture may fire arbitrarily
    late; the reading is TIME AS PRINTED.
  * **`TIME`, not a variable.** `evidence/loadtime_probe.py@3934b4f4d`'s own docstring
    concluded *"`LOAD"x",R` does not help — it clears variables too"* (that
    sentence is in the PROBE, not in §6.2b), and it was the sentence to attack: `TIME`
    is a SYSTEM cell, not a BASIC variable, so `TIME=0` before the load survives
    into the loaded program. **This is measured, not assumed** — see the
    composition control below.

Three programs, identical but for REM padding, so every FIXED cost cancels:

| machine | S (1055 B) | M (7208 B) | L (14369 B) | **ms/byte** |
|---|---|---|---|---|
| CF-3300 (60 Hz) | 51 | 62 | 81 | **0.0376** |
| zerobas (50 Hz) | 16 | 83 | 161 | **0.2178** |

🔴 **FINDING 1 — THE ANSWER TO STEP 9.** One inter-slot crossing per byte is
0.156 ms (D-XSLOTPRICE), so cursor-out-loop-left-behind costs
**0.2178 → 0.3738 ms/byte = 1.72×** our current LOAD. On a 16 KB program that is
**3.57 s → 6.12 s**. §6.3's arithmetic was exactly right (+2.6 s on 16 KB); what
it could not know was the baseline that gets added to. **§6.3 THEREFORE STANDS
FOR STEP 9 — MOVE THE LOOP, NOT THE CURSOR — AND IT NOW STANDS ON A
MEASUREMENT.** The margin is also now known and bounded: if the fit ever forces
the other arrangement, the price is 1.72×, not infinity.

🔴 **FINDING 2 — AND IT IS NOT THE EVICTION'S BUSINESS: WE ARE 5.8× SLOWER THAN
THE REFERENCE PER BYTE OF TOKENISED `LOAD`** (0.2178 vs 0.0376 ms, wall clock).
**That is not the general interpretation gap.** The probe's own delay control
prices this machine at **3.0×** the reference on a bare `FOR..NEXT` (148 jiffies
@ 60 Hz = 2.47 s against 375 @ 50 Hz = 7.50 s), consistent with D-SPEEDPROF —
and `dpl_*` is ROM code, not interpretation, so the remaining ~2× is ours.
Filed as a residual in `TODO.md`; nothing else in the tree would have found it.

🟢 **FINDING 3 — TWO DIFFERENT SHAPES, WHICH IS WHY THE DIFFERENTIAL DESIGN
EARNED ITSELF.** The reference spends **0.85 s** before the first payload byte
and we spend **0.32 s**; then it spends 1/6 of our per-byte cost. An absolute
timing of one load would have blended those two facts into a single misleading
ratio in whichever direction the chosen file size happened to point.

⚠️ **CONTROLS — each one voids the reading if it fails, and all passed:**
  * **TIME SURVIVES THE LOAD**, measured: a delay case times a bare `FOR` loop,
    a fourth case runs the same loop AND THEN loads. They must COMPOSE —
    CF-3300 199 predicted / 201 measured, zerobas 391 / 393;
  * **LINEARITY**, because a two-point differential assumes a shape it cannot
    see — a FAT walk that re-read a sector per cluster would be superlinear and
    a slope from the endpoints would look clean while understating big loads.
    The mid-size point is predicted **64.9 / measured 62** (CF-3300) and
    **83.0 / measured 83** (zerobas);
  * **the identity witness** — each program prints its own number after the
    timed line, so a failed open leaving the previous program resident cannot
    pass as a difference;
  * the large load must exceed the small one; the marker must appear at all; and
    the seed program must read back with the line numbers it was typed with.

⚠️ **REPRODUCIBLE TO THE JIFFY, AND THE ONE CHANGE BETWEEN RUNS WAS EXPLAINED.**
Adding the mid-size program to the image moved `L.BAS` two jiffies later on BOTH
machines (79→81, 159→161) while `S.BAS` did not move at all — `M.BAS` is
allocated ahead of it, so `L.BAS` starts further into the disk. That is a layout
effect the instrument is sharp enough to see, not noise.

🔬 **A FREE FINDING ON THE WAY, AND §6.2b's RULE EARNED ITSELF ON FIRST USE.**
§6.2b forbade guessing MSX token bytes, so the probe has the machine `SAVE` the
lines and reads them back out of the image. `loadtime_probe.py` had built its REM
lines as `$8F` + text; **the machine emits `$8F $20` + text** — it keeps the space
after `REM`. Both forms load, so nothing was broken, but the hand-built one was
not what the machine produces. 🟢 And both machines tokenised all five seed
lines **identically**.

### 6.3 🔴 THE ONE ARRANGEMENT THAT IS ALREADY DEAD — NARROWED BY §6.2a

🟢 **NARROWED 2026-09-18 BY §6.2a: THIS IS NOW TRUE OF STEP 9 ONLY** — and
✅ **CONFIRMED FOR STEP 9 THE SAME DAY BY §6.2c**, which measured the baseline
this paragraph was reasoning about: the crossing costs **1.72×** our current
LOAD, so the conclusion below is right and is no longer an assertion. For the
BASIC-visible byte verbs the measurement says a per-byte crossing costs 0.20× the
reference, so the paragraph below applies to the tokenised `LOAD` loop — where
there is no interpreter overhead per byte to absorb it — and not to
`INPUT#`/`INPUT$`/`PRINT#`.

**Cursors out, loops left behind** — the shape the original §6 step 5 described —
costs **one inter-slot call per byte**. At 0.156 ms (D-XSLOTPRICE) a 16 KB
tokenised `LOAD` gains ~2.6 s, on a machine already ~3× slower than the
reference. It is not a trade-off to weigh; it is ruled out, and step 7 exists to
establish whether the reference itself pays a per-byte crossing (in which case
`PRINT#`'s per-byte case in step 12 is ON-PAR rather than a defect, and steps 11
and 12 shrink).

## 6.4 🔬 STEP 8 ANALYSED 2026-09-18 (D-FATENG) — THE FIT PASSES, AND A CONSTRAINT THE SPEC NEVER NAMED

**The two engines are ONE engine, diverged.** `disk/fat.asm` (1390 lines) and
`basic/fat-prim-body.inc` (1302 lines) share **53 labels**. Comparing their code
with comments stripped:

| | identical routines |
|---|---|
| as written | **24 / 53** |
| after aliasing the buffer pairs (`SECTOR_BUF`↔`FSECTOR_BUF`, `WBUF`↔`FWBUF`, and the two write-state cells) | **35 / 53** |

So the residual difference is dominated by exactly the thing Joost named — where
the buffers are. The symbols appearing in differing lines, ranked: `FWBUF` 16,
`WBUF` 15, `FSECTOR_BUF` 15, `SECTOR_BUF` 13, then the write-state pairs
(`FWR_SECIDX`/`BDOS_WRSECIDX`, `FWR_CLUS`/`BDOS_WRCLUS`).

🟢 **THE FIT GATE PASSES.** `disk.rom` free space is 8350 B in 32 runs and the
largest usable hole is **2712 B at `$6B0D`** (`tools/check_disk_walls.py`,
2026-09-18). The BASIC engine is ~1725 B as assembled in `sub.rom`, so it fits
with ~987 B to spare. ⚠️ Arithmetic only — a scratch build is still what proves
placement, and this section does not claim otherwise.

🔴 **AND THE CONSTRAINT NOTHING IN THIS SPEC HAD NAMED: `disk/fat.asm` CARRIES
24 HARD ADDRESS PINS.** They are the M26 BDOS canonical entries — MSX-DOS calls
them by absolute address — anchored with `ds $XXXX - $, $00` padding through the
file (`k_46BA`, `k_4720`, `k_477D`, `k_4788`, `k_4793`, `k_47BE`, …;
`docs/archive/disk/tier2-m26-spec.md`). **The file's layout is frozen**, so a shared body
cannot simply be dropped into it and nothing may be relocated across a pin.

**What still differs after aliasing** (18 routines) is not noise; it is real:
* `read_sector` — BASIC's CALSLTs out to whatever disk ROM holds the slot;
  disk's calls its own local DSKIO. **In a unified engine living in `disk.rom`
  this SIMPLIFIES to the local one** and the inter-slot call disappears.
* `nc_loop` / `fat_find` — BASIC's carries WILDCARD matching, which `FILES`
  needs and BDOS does not.
* the routines interleaved with the M26 pins, which differ by padding.

### 6.4a 🙋 THE FORK — FOR JOOST, NOT FOR ME

One engine in one ROM cannot take an ASSEMBLY-time buffer parameter: that would
instantiate it twice, which is the two-engine outcome he ruled out. So the base
must be supplied another way, and there are two ways:

**(a) SHARE ONE BUFFER PAIR — no parameter at all.** 🟢 Measured 2026-09-18: the
BASIC path never enters BDOS. Every mention of `bdos_entry` under `basic/` is a
comment saying the loader drives DSKIO `$4010` *instead* (`basic/fat.asm@3edc7c9:10`,
`basic/sv-diskwr.inc@3edc7c9:14`, `basic/fat-prim-body.inc@3edc7c9:52`). The two paths do not
interleave, so they could use the same pair. ⚠️ It must be BASIC's addresses
that win: disk's `SECTOR_BUF $E2A0` overlaps BASIC's `STRSCR` (`$E26D`+255), so
BASIC cannot move to disk's. That makes it a **BDOS RAM remap**, gated by
`bdos-acceptance`, and **whether any BDOS cell is pinned by COMMAND.COM
compatibility is still undetermined.** Cost: zero bytes, zero cycles, unknown risk.

**(b) A RUNTIME POINTER — `ld hl,(DBUF)` where the code says `ld hl,SECTOR_BUF`.**
Each engine carries ~70 buffer references, of which ~24 (disk) / ~34 (BASIC) are
plain `ld rr,BUF` loads and ~15 / ~12 are `BUF+offset` forms. A plain
`ld hl,(nn)` is the SAME 3 bytes as `ld hl,nn` and costs 6 extra T-states; the
offset forms are the dear ones (a load plus an `add`). Rough size: **~60–100 B**
and a small cycle cost on every buffer access. No RAM remap, no
`bdos-acceptance` exposure.

**Recommendation: (b).** It is the literal reading of Joost's *"parametrize
where it has its buf"*, it costs bytes we have in `disk.rom` rather than risk we
cannot size, and it leaves the M26 pins untouched. (a) is strictly better if the
remap is safe — but "if" is exactly what nobody has measured, and a RAM remap
that breaks COMMAND.COM would be found by `bdos-acceptance` late and expensively.

⛔ **NOT STARTED. 1725 B of code interleaved with 24 absolute-address pins is
not a slice to begin on a guess about which parametrisation is wanted.**

## 6.5 🔴 STEP 9's SCOPE, DERIVED 2026-09-18 (D-DPLDEP) — AND THE NAME `dpl_` LIES

§6.2c settled WHY step 9 moves the loop. `dpldep_census.py` settles
WHAT, from the transitive `include` closure of `basic/main.asm`, and the first
thing it establishes is that **`dpl_` is not a device prefix**. `basic/cload.asm`
says so in its own header — *"🔴 dpl_err IS SHARED WITH THE WHOLE CASSETTE PATH
(do_tape_prog above, nine `jp c,dpl_err` sites)"* — so a move of "everything
spelled `dpl_*`" would put a CASSETTE tail in `disk.rom`, where a diskless build
cannot reach it at all. *a shared tail is not a decision*: the unit of decision
is the CALL SITE, never the symbol.

| symbol | in-edges | from | step 9 |
|---|---|---|---|
| `dpl_line` | 2 | DISK (incl. **fallthrough** from `disk_prog_load`) | 🟢 moves |
| `dpl_body` | 2 | DISK | 🟢 moves |
| `dpl_eof` | 4 | DISK | 🟢 moves |
| `dpl_get_store` | 3 | DISK | 🟢 moves |
| `dpl_oom_pop` | 2 | DISK | 🟢 moves |
| `dpl_nf` | 1 | DISK | 🟢 moves |
| `dpl_err` | **12** | **9 TAPE**, 3 DISK | 🔴 **STAYS** (or is duplicated) |
| `dpl_oom` | 2 | **1 TAPE**, 1 DISK | 🔴 **STAYS** (or is duplicated) |
| `dpl_link_err` | **0** | — | ⚠️ `equ ctp_link_err`, and **DEAD** |
| `dpl_err_pop` | **0** | — | ⚠️ `equ ctp_err_pop`, and **DEAD** |
| `dpl_done` | 4 | DISK | `equ load_commit_prog` — main's commit tail |

🟢 **WHAT THE MOVE BUYS, AS A RATIO.** After it, the loop's per-byte call
`fat_io_getbyte` is LOCAL to `disk.rom` (Option 2 put the engine there), so the
only crossings left are once-per-load call-backs: `load_commit_prog` on
completion, and `load_error` / `df_or_loaderr` / `new_prog` / `print_msg` on
failure. **One crossing per LOAD instead of one per BYTE** — 0.156 ms against the
2.24 s that 14369 crossings would cost on the large program §6.2c timed. That is
the whole of §6.3, expressed as the arrangement rather than the prohibition.

🔴 **AND TWO TAILS DO NOT GO.** `dpl_err` and `dpl_oom` are reached from the
cassette path and must stay in main, or be duplicated in `disk.rom`. Duplication
is the wrong default: both are once-per-FAILURE paths, so a call-back costs
nothing anyone can measure, and a second copy is bytes plus a second thing to
keep correct. **The moved loop should call back to them.**

⚠️ **THE TOOL CORRECTED ITS OWN AUTHOR TWICE, and both were in the rows rather
than the total:**
  1. **Fallthrough is an in-edge.** The first cut scanned `call`/`jp`/`jr` only
     and reported `dpl_line` with ONE in-edge — its own back-edge — which reads
     as a nearly-dead routine. It is the ENTRY POINT of the tokenised load,
     reached by fallthrough from `disk_prog_load`. *dupspan slice*.
  2. **A directive is not an instruction.** Adding fallthrough then produced
     FIVE edges, of which **three were false**: `dpl_done equ load_commit_prog`
     has no colon, so it read as a non-terminating code line and every label
     after an `equ` looked fallen-into. Two genuine edges remain.

➡️ **AND §6.5 IS NOT THE WHOLE SCOPE** — §6.6 re-scoped it the same day: the
six bodies above cannot travel without `fat_io_getbyte`, which is not in
`disk.rom`. Read §6.6 before acting on this section.

🔴 **A RESIDUAL THIS TURNED UP, FILED IN `TODO.md`:** `dpl_link_err` and
`dpl_err_pop` have **zero references** — D-TRUNCLOAD replaced their call sites
with `jr c,dpl_eof` and left the `equ`s behind. Worse, D-NGRAM13's 12-line
justification above `dpl_get_store` still argues about where *"the `jp
c,dpl_err_pop`"* should sit, and that instruction no longer exists anywhere.
*a fix falsifies the justification beside it* — no gate reads prose, and
`check_dead_code` does not follow `equ` aliases.

## 6.6 🛑 STEP 9 IS BLOCKED AS SCOPED — THE CURSOR IS NOT WHERE §6.5 ASSUMED (D-DPLFIT, 2026-09-18)

§6.5 scoped the move and §6.2c priced it. Attempting it turned up one blocker
that had already been lifted and one that had not. **Do not move `dpl_*` on
§6.5 alone.**

### 6.6a 🟢 THE BLOCKER THAT WAS ALREADY LIFTED

Every call-back target step 9 needs is in **main PAGE 1** — `load_commit_prog`
$67F1, `load_error` $664A, `df_or_loaderr` $6C8E, `new_prog` $75CE, `print_msg`
$776F — which `disk.rom` cannot reach by an ordinary `call`. The standing note
that *"zerobas has NEVER made a disk→BASIC inter-slot call"* is **STALE**:
`calbak` (`disk/driver.asm calbak`) is exactly that call, and it has ~20 live sites
since D-FIELDMOVE. Verified rather than assumed — `hk_field` reaches
`field_prologue` at **$7265, main page 1**. So the mechanism exists and is
shipping.

### 6.6b 🔴 THE BLOCKER THAT IS REAL: THE STREAM CURSOR IS NOT IN `disk.rom`

`python3 dpldep_census.py --move` walks `disk/disk.asm`'s include
closure and answers, per out-edge, whether the move makes it free:

| out-edge | in `disk.rom`? | frequency |
|---|---|---|
| `fat_io_getbyte` | 🔴 **no** | **PER BYTE** |
| `load_commit_prog` | 🔴 no | once per load |
| `load_error`, `df_or_loaderr`, `new_prog`, `print_msg` | 🔴 no | once per failure |

🔴 **Option 2 moved the PRIMITIVE layer, not the STREAM layer.**
`fat_io_getbyte` is defined in `basic/fatio-body.inc`, which `disk/disk.asm` does
not include; only `basic/fat-prim-body.inc` travelled. **So moving `dpl_*` alone
would convert a local call into an inter-slot call PER BYTE** — precisely the
arrangement §6.3 forbids and §6.2c priced at 1.72×. The move as scoped does not
remove the crossing; it CREATES it.

➡️ **THEREFORE STEP 9 IS THE LOOP *PLUS* THE STREAM CURSOR, OR IT IS NOTHING.**
The shape is Option 2's and needs no new ruling: **one source, two ROMs** —
`fatio-body.inc` included by `disk/disk.asm` as well, exactly as
`fat-prim-body.inc` already is.

### 6.6c ⚠️ AND A TRAP UNDERNEATH IT THAT ASSEMBLES CLEAN

`fat_io_getbyte` reads its sector buffer **by hardcoded name**
(`ld de, FSECTOR_BUF`), and the two ROMs do not agree on where that is:

| | |
|---|---|
| `FSECTOR_BUF` (`basic/sysvars.inc FSECTOR_BUF`) | **$E5C0** |
| `SECTOR_BUF` (`disk/equates.inc SECTOR_BUF`) | **$E2A0** |
| what `fat_read_file_sector` fills | `FAT_DBUF` — *aliased per ROM* |

🔴 **`disk/basic-resident-abi.inc FSECTOR_BUF` ALSO binds `FSECTOR_BUF equ 0E5C0H`**, so
a naive port would **assemble without a single error** and read a buffer nobody
filled. This is the same class as Option 2's `FSECTOR_BUF` alias collision, one
layer up, and the fix is the same: the ported body must use the neutral
`FAT_DBUF` name, never `FSECTOR_BUF`.

### 6.6d 🟢 WHAT STAYS IN MAIN, AND WHY IT IS NOT A SECOND ENGINE

The `ARL_GETBYTE` RAM vector keeps main's copy: `basic/input.asm arl_set_src` and
`basic/files.asm init_filechan` store `fat_io_getbyte` into it for the ASCII path, and
**a RAM vector cannot hold a foreign-slot address** — D-FATDEP named this the
pin. The tokenised loop calls the cursor DIRECTLY, so the two paths can be served
by two assemblies of ONE source. That is Joost's 2026-09-18 ruling applied, not
bypassed: what is forbidden is two FAT engines, not one engine assembled twice.

⚠️ **THE TOOL CORRECTED ITSELF HERE TOO, AND THE GUARD IS WHY.** `--move`'s
first real run REFUSED: the include resolver had two rules (relative to the
including file, relative to the root) and pasmo uses a **third** — the Makefile
runs `pasmo -I disk` FROM THE REPO ROOT, so `disk/kernel.asm@f271bb9:2295`'s
`include "basic/fat-prim-body.inc"` resolves against the CWD. Without the strict
arm the shared FAT body would have been dropped silently and **every FAT
primitive would have been reported as needing a call-back** — a plausible table
from an input the tool misread. S9–S11 hold that shut, S11 against the real tree.

### 6.6e 🔴 AND THE FAT STATE IS PER-ROM, SO STEP 9 MOVES THE *STREAM*, NOT THE LOOP (2026-09-19)

§6.6b said the cursor must travel with the loop. Checking what the cursor needs
turned up the constraint underneath that:

| cell | main | `disk.rom` |
|---|---|---|
| `FAT_CURCLUS` | $E9C9 | **$E4A9** |
| `FAT_FIRSTCLUS` | $E9CC | **$E4AC** |
| `FAT_FILESIZE` | $E9CE | **$E4AE** |
| `FAT_BYTEIDX` | $E9D6 | **$E4B3** |

🔴 **The two assemblies of the engine keep two INDEPENDENT state blocks**, so a
file opened by main's `fat_io_open` cannot be read by `disk.rom`'s
`fat_io_getbyte`: the disk-side cursor would walk a cluster chain nobody had
primed. **Step 9 is therefore the tokenised LOAD stream END TO END — open, marker
peek and loop — not the loop and not even the loop plus the cursor.**

➡️ **THE SHAPE THAT FOLLOWS**, and it is smaller than it sounds because
`disk_prog_load` has only three callers (`do_load`, `do_run`, the autoexec arm):

| stays in main | crosses once | moves to `disk.rom` |
|---|---|---|
| `diskslot_test`; the `CLPTR`/`CLINK` seed (RAM, both ROMs see it) | the hook call, once per load | `fat_io_open`, the `$FF` marker peek, and the six §6.5 bodies |
| the ASCII branch — `ascii_load` **already re-opens from offset 0**, so it simply opens main-side as it does today | `load_commit_prog` on completion; `load_error`/`df_or_loaderr` on failure | |

So the hook returns one of three answers — *not found*, *not tokenised (ASCII)*,
*loaded* — and main keeps every path that is not the tokenised one.

⚠️ **IT NEEDS 6 BYTES OF NEW DISK-SIDE RAM**: `FREAD_OFF` (2 B) and `FREAD_LEFT`
(4 B), which `disk/equates.inc` does not define. 🔴 **RAM HAS NO GATE** — walk
`tools/ram_map.py` and then ASK THE MACHINE with `ramfree_probe.py`;
**a delta between two names is not free space** *deffn ramhunt slice*.
⚠️ **AND DO NOT REUSE `BDOS_BYTESLEFT` ($E542)** merely because it holds the same
quantity: it is BDOS's cell, and D-FATBUF (§0.1a) measured the reference keeping
the BDOS and Disk-BASIC buffer sets SEPARATE. Sharing it would undo the one thing
§0.1 established by measurement.

🟢 **ONE PIECE OF THIS HAS LANDED, AND IT IS PROVABLY NEUTRAL.**
`basic/fatio-body.inc` now names its buffer `FAT_DBUF` instead of `FSECTOR_BUF`,
which disarms §6.6c's trap BEFORE the port rather than during it. In the main
build the two names are the same cell, so **all three ROMs came out
byte-identical** (`63c42493`, `7333f7f6`, `fe6084a1`, before and after) — the
control that makes a rename of this kind safe to land on its own, and the reason
this change needs no knife re-stamp.

### 6.6f 🔴 THE 6 BYTES ARE NOT BORROWABLE, AND THE MOVE DE-ENTANGLES SOMETHING (2026-09-19)

§6.6e said the port needs `FREAD_OFF` (2 B) and `FREAD_LEFT` (4 B) disk-side.
The obvious economy — bind them to main's `$E9E6`/`$E9E8`, which no disk source
claims — is **wrong, and for a reason worth writing down.**

🔴 **THOSE TWO CELLS ARE INSIDE THE PER-CHANNEL CONTEXT BLOCK.**
`basic/sysvars.inc` §"Phase 2" puts `FCH_STATE0..+FCH_STATESZ` at
**$E9C9..$E9FA**, and names its contents: the read iterator, the file meta, *"the
read stream (`FREAD_OFF`/`FREAD_LEFT`)"* and the whole write state.
`fch_save_active`/`fch_load_ctx` copy that span in and out on every channel
switch. A disk-side loader writing `$E9E6` would be writing into main's channel
staging area from another slot.

🟢 **AND THE SAME FACT IS AN ARGUMENT *FOR* THE MOVE.** Main's FAT state block
IS the per-channel context block, so **today a tokenised `LOAD` clobbers channel
state although `LOAD` is not a channel**. Running the load on `disk.rom`'s own
state ($E4A9..) takes it out of that span entirely. Step 9 is therefore a
separation-of-state improvement as well as a speed one — which §6.2c's timing
could not see.

⚠️ **SO THE 6 BYTES MUST COME FROM disk.rom's OWN RAM, AND IT IS FULL.** Every
documented region is packed, checked name by name rather than by delta:

| region | verdict |
|---|---|
| `$E4A0..$E4C1` (the disk FAT state) | packed; `$E4C2..$E541` is basic-core's `DISK_DTA` |
| `$E7E8..$E7FF` | the *"free tail"* its own comment names — **spent**, `RDBLK_RRSTART` took `$E7FD-$E7FF` |
| `$E77C..$E7E7` | `WA_SEG` hook bodies, `CONOUT_CHAR`, `PG_SV_A8`, the 48-byte interrupt stack, `INT_SP_SAVE`, `CONIN_BUF` |
| `$E560..$E75F` | `WBUF`, 512 B |

⚠️ **TWO THINGS THAT LOOKED LIKE DEFECTS AND ARE NOT** — checked, because a
map is a reading:
  * `BOOT_SV_A8`/`BOOT_SV_SEC` ($E760/$E761, `disk/init.asm`) sit on top of
    `RRND_RECSEC`/`RRND_CLUSSEC` (`disk/equates.inc`). Deliberate: the BOOT_SV
    pair is *"transient, used only during INIT's boot bridge"*. The disk ROM
    already practises documented time-division reuse.
  * `tools/ram_map.py` reports *"95 B $E761..$E7C0 RRND_CLUSSEC"*.
    `RRND_CLUSSEC` is **one byte**. That is the delta-is-not-size artefact the
    sweep's own header warns about — and it is why this section walked the
    declarations instead. 🔴 The sweep also reads only `.inc` files, so it never
    sees `disk/init.asm`'s ~20 declarations at all.

➡️ **TWO WAYS TO GET THE 6 BYTES, AND THE SECOND IS PROBABLY RIGHT:**
  1. **A RAM hunt** — fill a candidate window, exercise every subsystem, read it
     back (`evidence/ramfree_probe.py@3934b4f4d` is the template). Honest, and a probe of
     its own.
  2. **Time-division reuse of BDOS's per-call scratch**, e.g. `RDBLK_BUFPOS`
     ($E774, *"byte offset into SECTOR_BUF (word, 0..512)"* — literally
     `FREAD_OFF`'s semantics) and a `RDBLK_*` word pair. Every one of those cells
     is documented *"per-call lifetime only"* and *"dead during the DOS phase"*,
     and this is the ROM's own established discipline (see `BOOT_SV_*` above).
     ⚠️ **IT RESTS ON ONE CLAIM THAT MUST BE STATED, NOT ASSUMED: a BASIC `LOAD`
     and a BDOS random-block read cannot overlap.** That is not the same claim as
     §0.1a's, which was about BUFFERS that persist across operations, not
     per-call scratch — but it needs saying out loud before it is relied on.

### 6.6g 🟢 THE STREAM LAYER IS IN `disk.rom` (D-DPLPORT, 2026-09-19)

Step 9's first half is built. `basic/fatio-body.inc` — `fat_io_open` and
`fat_io_getbyte` — is now assembled into `disk.rom` as well, the same **one
source, two ROMs** shape Option 2 used for the primitive body.

| | |
|---|---|
| the 6 bytes of cursor state | `FREAD_OFF` → `RDBLK_BUFPOS`, `FREAD_LEFT` → `RDBLK_REQ` (`disk/init.asm`) |
| `disk.rom` free, 2026-09-19 | **8324 B in 29 runs**, from 8435 B — the gate's figure fell **111 B** |

⚠️ **THAT 111 IS NOT THE LAYER'S SIZE, AND D-BYTEREC MEASURED THE DIFFERENCE.**
The spans sum to 109 B; the gate's free-space figure fell 111 B; neither is the
other's check. Built both sides in worktrees and diffed the images:
`-111 = -103` (net `0x00` bytes) `- 8` (zeros that fell below the scan's 16 B
run threshold), and `-103 = -113` (zeros overwritten) `+ 10` (code bytes that
happen to BE `0x00` and are still counted free). The commit RELOCATED code as
well as adding it — 454 bytes differ across the image — so a span sum and a
free-space delta are not comparable here at all. The free-space figure
UNDER-counts by ignoring sub-16-byte runs and OVER-counts by reading `0x00`
inside code as free; both biases are small and both are now named.
| knife pin | re-stamped (`--all`, `--allfn`); full `kwsweep` green; **no tier row moved** |

🟢 **AND THE PREMISE NOW HOLDS, MECHANICALLY:**
`dpldep_census.py --move` flipped from
*"`fat_io_getbyte` IS NOT IN disk.rom's CLOSURE"* to
*"🟢 `fat_io_getbyte` IS LOCAL TO disk.rom"*. The five remaining out-edges are
all once-per-load or once-per-failure call-backs.

⚠️ **THE 6 BYTES COST NOTHING BECAUSE THEY ARE TIME-DIVIDED, AND THE INVARIANT
WAS ALREADY WRITTEN.** §6.6f found no free disk-side RAM, so the cursor state
aliases BDOS's Random-Block-Read scratch. That is not a new assumption: the
`RDBLK_*` block's own comment already says *"Only the DOS-boot path (on a
real-BIOS host) calls $27, so this never collides with the zerobas-BASIC host
buffers (which use the standard DSKIO path, not `bdos_entry`)."* A tokenised
`LOAD` is a zerobas-BASIC host operation reaching the disk through DSKIO, so it
cannot be inside a `$27` call. Same discipline as `BOOT_SV_*` over `RRND_*`.

🔴 **WHAT IS NOT DONE, STATED PLAINLY: NOTHING CALLS IT YET.** The hook
(`fat_io_open` + the `$FF` peek + the six §6.5 bodies, per §6.6e) is the second
half, and until it lands these two routines are 111 B of correct, unreferenced
code in `disk.rom`.

🔴 **AND NO GATE NOTICED THAT** — `tools/check_dead_code.py`'s *"BOTH builds"*
means **main and sub**; `disk.rom` is swept by nothing. Filed in `TODO.md`
(APPARATUS, 🤖). Discovered by walking into it, which is the only reason this
section can say it out loud instead of it being found months from now.

### 6.6h 🛑 THE HOOK HAS NO CELL: STEP 9's SECOND HALF NEEDS A MEASUREMENT FIRST (2026-09-19)

The hook was designed and then not written, because the one thing it cannot be
given is an address. **`LOAD` has no identified hook cell.** `disk/equates.inc`
names sixteen (`H_DSKF`, `H_MKI`…`H_CVD`, `H_NAME`, `H_KILL`, `H_DSKO`, `H_DSKI`,
`H_COPY`, `H_ERRP`, `H_LSET`, `H_RSET`, `H_FIELD`, `H_FILE`) and **none of them
is LOAD's**, while D-CFARCH's census counted **35** cells the reference's disk ROM
claims. Joost's standing ruling puts a disk command's body behind its hook, and
inventing the address is not an option: the clean-room line lets a cell be read
for its SLOT and IDIOM, not guessed at.

🟢 **THE DESIGN IS SETTLED AND COSTS NOTHING TO KEEP** — it is waiting only on
that address, and it came out simpler than §6.6e sketched:

| | |
|---|---|
| the hook returns | `CF=1` (claimed) and **A = a code**: 0 loaded · 1 not found · 2 not tokenised · 3 mount/I-O · 4 out of memory |
| **call-backs needed** | **NONE.** Main dispatches on A — `load_commit_prog`, `dpl_err`, `dpl_oom`, `ascii_load` all stay on main's side of the single hook call |
| main keeps | `diskslot_test`, the `CLPTR`/`CLINK` seed, and every non-tokenised path |

🟢 **AND `fat_io_find` ALREADY SOLVES THE PART THAT LOOKED HARD.** Distinguishing
*not found* from a mount/I-O fault normally needs `DISKOP_OP`, which the disk side
never writes — but `basic/fatio-body.inc` already carries a zero-byte label for
exactly this, and says so: *"D-BLNF: that is how the BLOAD tenant tells NOT FOUND
from a mount/I-O fault without a `DISKOP_OP` it never writes."* `hk_dpload` calls
`fat_mount` then `fat_io_find` and reads the two carries separately. 🟢 That also
**removes** a hazard rather than adding one: `dpl_nf`'s current header warns at
length that `df_or_loaderr` reads a `DISKOP_OP` that is stale unless the carry
came straight out of a main-side `fat_io_open`. Under the code contract nothing
reads that cell on this path at all.

➡️ **WHAT THE MEASUREMENT IS.** `evidence/hookid_probe.py@3934b4f4d` has the method and
its three controls (poke nothing → must not move; poke a NAMED cell → must flip
its verb; poke that same named cell → a DIFFERENT verb must NOT flip). Two things
must change before it can answer this one:
  * its `UNNAMED` list is the **old 27-cell census**; D-CFARCH corrected the
    count to 35, so the candidate set must be re-derived, not reused;
  * 🔴 **the subject destroys the instrument.** `LOAD` replaces the program that
    would print the answer. The readable case is `LOAD"<missing>"`, which raises
    **before** touching the program — but that must be *established*, not
    assumed, and it means the witness is an `ERR` trap rather than a marker the
    loaded program prints.

⛔ ~~**UNTIL THAT CELL IS NAMED, THE 111 B PORTED IN §6.6g STAY UNREFERENCED.**~~
🟢 **LIFTED BY §6.6m (Joost, 2026-09-19): the cell is `$FE5D`, named `H_FOPEN`,
and the selector comes from the program text on the `hk_files` pattern.** The
design in the table above is unchanged by the ruling — it was only ever waiting
for an address.

### 6.6i 🔧 THE INSTRUMENT FOR §6.6h EXISTS; THE RUN IS UNFINISHED (D-LOADHOOK, 2026-09-19)

`evidence/hookid_load.py@3934b4f4d` is built: the `POKE <cell>,201` method
`hookid_probe.py` used to answer `FIELD`, `LSET` and `RSET`, aimed at `LOAD`. It
does **not** yet have the answer, and what it has instead is worth keeping.

🟢 **IT DERIVES BOTH SIDES OF THE CANDIDATE SET RATHER THAN QUOTING THEM.** The
named cells are PARSED from `disk/equates.inc` — and that immediately corrected a
number this spec had been repeating: **17 named cells, not 16.** The claimed set
is read through the DEBUGGER, never the screen (D-CFARCH's 27-vs-35 lesson).

🔴 **ITS FIRST RUN REFUSED, AND THE REFUSAL WAS RIGHT.** The census returned
**zero** claimed cells and the probe stopped rather than concluding *"LOAD is not
hooked"* — an empty match set is not a finding
*an instrument can fail the way the thing it replaced failed*. Three separate
mistakes in my own scan, all in the four lines of Tcl:
  * **no boot wait.** The Tcl runs at machine CREATION; the disk ROM's INIT
    writes the hook table during boot, so the scan read a table of zeros.
    `cf3300_arch_probe.py` wraps its scan in `after time 40` for exactly this.
  * **`peek` instead of `debug read memory`.**
  * 🔴 **a stride of 5.** A cell is five bytes, but nothing promises the table
    starts aligned at `$FD9A` — stepping 5 tests one phase in five and silently
    misses the other four. Fixed to step by 1, as the working census does.

⛔ **THE RE-RUN THEN HUNG** — alive ~20 minutes past the census with **no
emulator process running** and no output. Not diagnosed. The most likely cause is
mine: two openMSX instances were competing (a stale `cf3300_arch_probe` run plus
this one) and I `kill -9`'d both mid-flight, which can leave the boot-per-case
harness waiting on something that will never arrive. **A clean re-run on an idle
machine is the next step, and it must be started from a tree with no other
emulator in flight.**

⚠️ **WHAT THE PROBE ALREADY GETS RIGHT, so the next run is not a fresh design:**
  * `LOAD"<missing>"` as the case, because `LOAD` REPLACES the running program —
    the same reason `hookid_probe.py` records MERGE as unmeasurable. Round 0
    ESTABLISHES that it raises ERR 53 with the program intact and refuses if not.
  * all three controls kept: poke nothing · poke a NAMED cell and flip ITS verb
    · poke that same cell and check a DIFFERENT verb does NOT move.
  * 🔴 **silence is scored as a CHANGE, not as an apparatus failure.** If
    un-claiming the cell drops `LOAD` onto the cassette path the machine may wait
    for tape forever; that is a reading, and its `--selftest` has the negative
    control proving silence cannot be parsed as the baseline.

### 6.6j 🔴 MEASURED: `LOAD` HAS NO HOOK CELL OF ITS OWN (D-LOADHOOK, 2026-09-19)

`evidence/hookid_load.py@3934b4f4d` ran end to end. All three controls passed — the
baseline raises ERR 53 with the program intact, un-claiming a NAMED cell flips
its own verb to ERR 5, and that same poke leaves the LOAD case at 53. Of **18**
candidate cells (35 claimed, read through the debugger, minus the **17** named in
`disk/equates.inc`), exactly two move `LOAD"NOSUCH.BAS"`:

| cell | `LOAD"missing"` | `OPEN"missing"` |
|---|---|---|
| `$FE5D` | 51 | **51** |
| `$FEB7` | OK (nothing happened) | **OK** |
| the other 16 | 53 | — |

🔴 **AND THE SEPARATING CASE DID NOT SEPARATE THEM.** `OPEN"NOSUCH"FOR INPUT
AS#1` raises ERR 53 for the same reason and goes through the same filename parse,
so a cell that is LOAD's own should move LOAD and leave OPEN alone. **Both cells
move both verbs, identically.** Neither is LOAD-specific: they are shared
infrastructure every disk FILE verb passes through.

⛔ **SO THERE IS NO `H_LOAD` TO INSTALL `hk_dpload` AT**, and §6.6h's plan cannot
proceed as written. This is a measurement, not a search that ran out of patience:
the candidate set was derived from the full 35-cell census and every one of the
18 was asked on its own machine.

🔴 **BUT THE HEADING OVERSTATES WHAT THE RUN CAN SUPPORT — NARROWED BY §6.6l.**
What is measured is *no candidate ON LOAD's OPEN PATH is LOAD-specific*. The
readable case is `LOAD"NOSUCH.BAS"` precisely BECAUSE it fails at the directory
search (§6.6i), so the run never reaches the DATA phase — and the data phase is
where step 9's loop lives. Cells named for that phase read "unchanged" whether
they are LOAD's or not. Read the table as a bound, not as a census of LOAD.

🔴 **IT ALSO FALSIFIES AN ASSUMPTION THE EVICTION HAS BEEN CARRYING.** Joost's
standing ruling is that a disk command's implementation belongs in `disk.rom`
behind ITS hook. That has held for every verb so far — `KILL`, `NAME`, `COPY`,
`FILES`, `LSET`/`RSET`, `FIELD` — each with a cell of its own. **`LOAD` is the
first verb measured NOT to have one.** What the ruling means for a verb that
shares its entry is a question for Joost, not one to answer by picking a cell.

➡️ **WHAT THE READINGS SUGGEST, offered as a question and not a conclusion:**
`$FEB7` un-claimed makes both verbs do NOTHING silently, which is what an entry
point looks like; `$FE5D` un-claimed leaves both raising ERR 51, which is what a
routine they both CALL looks like. If `disk.rom` is to serve the tokenised
loader, the shape would be a dispatch inside a shared cell — the way `hk_lrset`
already serves both `LSET` and `RSET` from one body via `LRSET_JUST`. ⚠️ That is
a hypothesis about the REFERENCE's architecture and needs its own measurement
before any code rests on it.

🟢 **THE PROBE IS SOUND AND ITS DIAGNOSES ARE WORTH KEEPING** — three
apparatus faults were caught by its own guards on the way here, each of which
would otherwise have produced a confident wrong answer: an empty census that
refused rather than reporting "LOAD is not hooked"; a baseline of ERR 70 (no disk
in the drive) that refused rather than measuring against the shared DSKIO layer;
and an openMSX invocation missing `set renderer none`, which blocks before the
machine starts and hangs forever. The last one now has a 180 s timeout, so a hang
names itself instead of being diagnosed by `ps`.

### 6.6k 🛑 STEP 10 IS BLOCKED THE SAME WAY, ESTABLISHED IN ONE CHECK (2026-09-19)

Step 10 moves `OPEN`/`CLOSE`'s disk arms behind their hook. **There is no
`H_OPEN` and no `H_CLOSE`** — `disk/equates.inc` names seventeen cells and
neither is among them. ~~and `$FE5D` is referenced nowhere in the tree~~
🔴 **THAT CLAUSE WAS FALSE AND IS RETRACTED — see §6.6l.** `$FE5D` is named in
four places, one of them a MEASURED TABLE nine days older than §6.6j
(`spec-diskbasic-hook-rearchitecture.md` §D-CHANHOOK, 2026-09-15). The grep
behind it asked for `H_OPEN`/`H_CLOSE` and I let its emptiness stand for a
conclusion about a different symbol. §6.6j
already measured the rest: the two cells that move `OPEN"NOSUCH"` are the two
that move `LOAD"NOSUCH.BAS"`, identically. So step 10 needs the same ruling step
9 does, and for the same reason.

⚠️ **THIS TOOK ONE GREP, NOT SIX TICKS**, which is the point of recording it.
Step 9's arc found one further constraint per tick for five ticks before any code
moved. The check that would have short-circuited it — *does this verb have a
named hook cell?* — costs nothing and now runs first.

### 6.6l 🔴 §6.6j AND §6.6k REVIEWED AND NARROWED (D-LOADREV, 2026-09-19)

An adversarial review of the two sections above — asked for holes, not for
agreement — found three, and the first is a plain error of mine. Its working is
`evidence/loadhook_analysis.md`; every claim below was re-verified against the
tree before being recorded here.

🔴 **(1) `$FE5D` WAS ALREADY IDENTIFIED, NINE DAYS BEFORE §6.6j MEASURED LOAD
ONTO IT.** `docs/archive/disk/spec-diskbasic-hook-rearchitecture.md` (D-CHANHOOK,
2026-09-15) carries a measured table: of twenty unidentified cells, `$FE5D` is
the ONLY one that moves `OPEN"NOSUCH.DAT"FOR INPUT AS#1` **and** the only one
that moves `MERGE"NOSUCH.BAS"`, both ERR 70 -> ERR 51. `evidence/
LOOP-RESTART.md@3e58af1f3` states it outright: *"`$FE5D` is recovered (it is the cell BOTH
`OPEN` and `MERGE` arrive through)"*. So §6.6j did not discover an unexplained
cell — it added a THIRD verb, `LOAD`, to a shared cell the tree had already
named. That is a stronger result than the one recorded, and it was available
without any new measurement.
⚠️ **THE MECHANISM OF THE ERROR IS WORTH MORE THAN THE ERROR.** §6.6k grepped
for `H_OPEN`/`H_CLOSE`, found nothing, and wrote *"`$FE5D` is referenced nowhere
in the tree"* — a claim about a DIFFERENT SYMBOL than the one searched. An empty
grep is evidence about the string you typed and about nothing else.

🔴 **(2) THE INSTRUMENT IS BLIND TO THE PHASE STEP 9 ACTUALLY MOVES.**
`LOAD"NOSUCH.BAS"` is the readable case BECAUSE it raises before touching the
program (§6.6i) — it fails in the directory search. Step 9 moves the tokenised
DATA loop, which runs only after a successful open. Every candidate whose public
name belongs to the data phase therefore reads "unchanged" for a reason that has
nothing to do with whether it is LOAD's: `$FE80`, `$FE85`, `$FE8A`, `$FE99`,
`$FE9E`, `$FEA3`, `$FEAD` (`docs/archive/spec-basic-nodisk.md`). **Seven of the eighteen
rows are uninformative, and they are the seven nearest the subject.**
⚠️ Smaller, same family: `$FEBC` never entered the candidate list because the
census requires the `F7 … C9` idiom (`evidence/hookid_load.py@3934b4f4d`), and
`docs/archive/spec-basic-nodisk.md` flags that cell as an unexplained loose end.

🟢 **(3) AND LOAD IS NOT AN ANOMALY, WHICH CHANGES THE QUESTION.** The CF-3300
leaves `H.MERG`, `H.SAVE` and `H.LOPD` UNCLAIMED (`docs/archive/spec-basic-nodisk.md`).
No per-verb cell for the program-file verbs is the reference's PATTERN, not a
quirk of `LOAD` — so steps 10, 11 and 12 meet the same wall, and §6.6k's "step 10
is blocked the same way" is the second instance of a rule rather than a
coincidence.

🙋 **SO THE RULING JOOST IS ASKED FOR IS SHARPER THAN §6.6j PUT IT.** Not *"what
do we do about a verb with no hook"* but: **does "every disk command behind ITS
hook" mean a cell of its own, or the cell the reference actually uses?** If the
latter, the shape is `$FE5D` plus a verb selector, and the pattern to copy is
`hk_files` — ONE cell, verb read from the token in program text (`disk/
kernel.asm`) — **not** `hk_lrset`, which is two cells sharing one body and is
what §6.6j reached for. ⚠️ One consequence the cost table must carry: on a
diskless machine `LOAD` has to fall through to CASSETTE, not raise ERR 5 the way
`chan_gate` does, so that surface needs a variant.

🔬 **THE DISTINGUISHING EXPERIMENT, SPECIFIED AND NOT RUN.** Breakpoint-COUNT
each claimed cell across `LOAD"S.BAS",R` vs `LOAD"L.BAS",R` (the 1055 B and
14369 B images §6.2c already built), handler doing `incr` + `cont` only — no
step, no read at the target, no register capture, so the clean-room line
(`expansion-protocol.md` §2) is not approached. Controls: `H_FILE` must count on
`FILES` and zero on `LOAD`; a cell known to scale with sectors must be SEEN to
scale, or a null result means only that the counter is blind. Outcomes: one cell
counts once and nothing scales -> shared entry with the loop inside; something
scales per sector -> stream primitives, which is a different port; per BYTE is
already excluded by §6.2c's arithmetic, since the reference cannot afford a
crossing per byte at the rate it achieves.

⚠️ **DOC DEBT THE REVIEW TURNED UP.** §6.6g prices the port at **111 B** and
`tools/deadcode-allow.txt` at **109 B**. They measure different things — a
free-space DELTA against a sum of SPANS — and the 2 B between them is
unreconciled; one check settles it and neither figure should be quoted until it
does.

### 6.6m 🏗️ RULED BY JOOST, 2026-09-19: `$FE5D` + A SELECTOR

> *"the reference is the better oracle then me, so go with FE5D + selector"*

**This settles the question §6.6l sharpened, and it settles it for the CLASS, not
for `LOAD` alone.** "Every disk command behind ITS hook" means **the cell the
reference actually uses**, not a cell of its own per verb. Where the reference
routes several verbs through one cell, so do we, and the verb is recovered from a
SELECTOR.

Three consequences, and they unblock steps 9 through 12 together:

**(1) `$FE5D` GETS A NAME FOR ITS CLASS, NOT FOR A VERB.** D-CHANHOOK already
refused to call it "OPEN's hook" — *"it is the cell both FILE-OPENING verbs route
through"* (`spec-diskbasic-hook-rearchitecture.md`) — and §6.6j added `LOAD` as
the third. It is `H_FOPEN` in `disk/equates.inc`: the cell every file-OPENING
verb arrives at. Naming it `H_LOAD` would be the narrower-than-its-class mistake
that spec already declined once.

**(2) THE PATTERN IS `hk_files`, NOT `hk_lrset`.** `hk_lrset` is TWO cells
sharing one body, with `LRSET_JUST` telling them apart — it does not solve this
problem, because here there is one cell and several verbs. `hk_files` is the
shape that does: ONE cell and a selector.
⚠️ **BUT THE SELECTOR'S SOURCE IS NOT `hk_files`'s — CORRECTED IN §6.6n.** This
paragraph first said the verb is read from the PROGRAM TEXT, the way `hk_files`
reads the token before `FN_RESUME`. That is wrong for `LOAD`, and the reason is
structural rather than incidental.

**(3) STEPS 10–12 INHERIT THE ANSWER.** §6.6l established that no per-verb cell
for the program-file verbs is the reference's PATTERN — the CF-3300 leaves
`H.MERG`, `H.SAVE` and `H.LOPD` unclaimed. Under this ruling that stops being a
blocker for each of them in turn: they route to `H_FOPEN` and add selector
values. Step 10 is no longer "blocked the same way"; it is the same work again.

⚠️ **ONE THING THE RULING DOES NOT DECIDE, AND IT IS WRITTEN DOWN RATHER THAN
ASSUMED AWAY.** §6.6j's readings suggest `$FE5D` behaves like a routine the
verbs CALL (un-claimed, all three still raise ERR 51) rather than like a verb
entry (`$FEB7`, un-claimed, makes them do nothing). If that is so, mirroring the
reference at `$FE5D` matches its CELL but not necessarily its internal SHAPE.
🟢 **That does not threaten correctness**, because zerobas owns both sides of
this interface: our main stub calls the cell and our `disk.rom` claims it and
dispatches. It bears only on how faithfully our architecture mirrors the
reference's, which is a question §6.6l's counting experiment can still answer
later, and it costs nothing to leave open.

⚠️ **AND THE DISKLESS PATH IS NOT `chan_gate`.** Every verb behind a hook so far
answers ERR 5 when the cell is unclaimed, which is what the reference's diskless
main does for `FILES`/`KILL`/`NAME`. `LOAD` is different: with no disk ROM,
`LOAD"X"` must fall through to CASSETTE. So this hook needs a gate that REPORTS
rather than RAISES, and main keeps its existing `diskslot_test` and cassette
arms behind it.

### 6.6n 🔴 THE SELECTOR CROSSES IN RAM, NOT IN THE PROGRAM TEXT (D-DPLMOVE, 2026-09-19)

§6.6m said the pattern is `hk_files` and meant it twice over: one cell with a
selector (right) and the selector read from the program text (wrong). The
correction is worth more than the fix, because it names WHEN each shape applies.

🎯 **`hk_files` CAN READ THE TOKEN BECAUSE ITS FILESPEC IS EVALUATED INSIDE THE
HOOK.** `ex_files` stages `FN_RESUME` just past the verb's own token and calls
the cell immediately; the byte in front of that cursor is therefore still
`FILES_TOKEN` or `LFILES_TOKEN`, and the evaluator runs later, on the disk side,
which is why `hk_files` pushes the selector across it on the stack.

🔴 **`LOAD` EVALUATES ITS FILENAME IN MAIN, BEFORE THE HOOK EXISTS IN THE
PICTURE.** `do_load` calls `fname_dev`, dispatches `CAS:` versus disk, and only
then reaches `disk_prog_load`. By that point `FN_RESUME` has been overwritten
with the EXPRESSION's resume point — `basic/cload.asm` reads it exactly that way
twice, for the `,R` tail — so the byte in front of it is the closing quote of the
filename, not the verb's token. Re-staging it would mean stashing the token's
address across the evaluator, which is two bytes of RAM to avoid one.

🟢 **SO THE SELECTOR CROSSES IN RAM, AND IT ALIASES `DISKOP_OP`.** That is this
tree's own idiom rather than a shortcut: `basic/sysvars.inc` already binds
`DEFT_STATUS` and `LE_STATUS` onto `DISKOP_STATUS` for mutually-exclusive
consumers. `FOPEN_SEL equ DISKOP_OP`, and the exclusion is ARGUED where the
binding is, not assumed: `DISKOP_OP` is main → SUB-ROM TENANT, while between
main writing the selector and `disk.rom` reading it there is one inter-slot call
and no tenant dispatch — the hook body needs no call-backs (§6.6h) and
`disk.rom`'s FAT engine reaches the drive through DSKIO directly. ⚠️ Written
down with it: an arm that ever DOES call back into main must re-assert the
selector afterwards, or take its own cell.

🟢 **AND IT COST NOTHING, WHICH IS WHY THE CELL WAS WORTH FINDING.** The last
free byte below the channel-context table is `DISKOP_OP` itself — the five-byte
gap at `$E9FB..$E9FF` that `basic/sysvars.inc` advertises is fully spent — so a
new cell would have had to displace something. `tools/ram_map.py`
(D-RAMMAP, the same day) is what made that readable at a glance instead of by
hand.

➡️ **THE GENERALISATION, for steps 10–12.** A verb whose argument is evaluated
INSIDE its hook can carry the selector in the program text; a verb whose argument
is evaluated BEFORE the hook must carry it in RAM. `OPEN`, `MERGE` and `SAVE` all
evaluate their filespec in main, so all three take the RAM route and add a value
to `FOPEN_SEL` — selector 1, 2 and 3 are reserved for them, and an unrecognised
selector already returns `CF=0`, so each arm is a local edit to one `ret nz`.

### 6.6p 🛑 `$FE5D` CANNOT BE CLAIMED, AND IT IS NOT A VERB ENTRY (D-DPLMOVE, 2026-09-19)

Step 9 was implemented under §6.6m and **backed out at the battery**. The code is
right; the CELL is not. Three measurements, each one falsifying the step before
it.

🔴 **(1) CLAIMING `$FE5D` BREAKS THE STOP TRAP.** `stop-trap-acceptance`'s
`E_rearm_under_held_key_refires` asks that the STOP trap re-fire while the key is
held: zerobas re-fires **3×** with the cell unclaimed and **1×** with it claimed,
against a threshold of 2. Three runs each way, and the pre-change ROMs pass in a
separate worktree, so this is not a flake and not pre-existing.

🔴 **(2) IT IS THE CLAIM, NOT OUR HANDLER.** With `hk_dpload` reduced to an
immediate `ret` — the cell claimed, the body doing nothing at all — the row still
fails, twice. So no amount of fixing the handler helps: a `F7 <slot> <lo> <hi>
C9` stub at `$FE5D` is by itself enough.
⚠️ The MECHANISM is not established. Nothing in C-BIOS calls `$FE5D` (it defines
the name and never references it) and neither does our main outside the call this
step added. Recorded as an open question rather than guessed at — the decision
below does not depend on it.

🔴 **(3) AND THE NAME SAYS WHY THE IDENTIFICATION WAS NEVER SAFE.** `$FE5D` is
**`H.NULO`**, which C-BIOS's public hook table documents as *"called for an
operation for file-buffer 0, in DISKBASIC"* — and `docs/archive/spec-basic-nodisk.md`
ALREADY carried that name. It is a shared SUBSYSTEM cell, not a verb entry.
`LOAD`, `OPEN` and `MERGE` all operate on file buffer 0, so un-claiming it
disturbs all three — which is exactly the reading D-CHANHOOK and §6.6j took as
evidence that they *share an entry*. A cell every one of the subjects uses cannot
separate them; the POKE sweeps were measuring the subsystem
(*readout blind to its own subject* again, in a new dress).
⚠️ **§6.6l's "no per-verb cell for the program-file verbs" ALSO needs narrowing.**
The same table names `H.MERG $FE67`, `H.SAVE $FE6C`, `H.BINS $FE71` and
`H.BINL $FE76` — MERGE, SAVE, BSAVE and BLOAD each have a cell **of their own**.
What the CF-3300 does is leave several of them UNCLAIMED, which is a different
fact from their not existing, and §6.6l conflated the two.

🙋 **SO THE RULING'S PREMISE IS REOPENED, AND ONLY JOOST CAN CLOSE IT.** §6.6m
answered *"a cell of its own, or the cell the reference uses?"* with the latter,
on the understanding that `$FE5D` was that cell. It is not: it is a subsystem
hook we cannot claim without breaking an unrelated, measured behaviour. The
ruling's PRINCIPLE is untouched — mirror the reference — but the cell it was
applied to was mis-identified by me, twice, and the spec said so in a file I had
read.

🟢 **WHAT IS KEPT, ALL OF IT INERT.** The loop, the stream layer, the selector,
`chan_probe`'s design and the ABI additions are built and correct; only the
`hook_tab` row is backed out, which is a one-line change to restore. The main-ROM
side is reverted, so `LOAD` behaves exactly as it did before this step and main's
page-1 budget is unchanged. `disk.rom` carries 16 allowlisted-dead spans whose
entry states its own retirement condition, as D-DPLPORT's did.

🟢 **AND ONE REAL FIX SURVIVES ON ITS OWN MERITS.** `basic/fat-prim-body.inc`
used to gate the DSKIO error mapping out of `disk.rom` entirely, so that ROM
mapped no DSKIO failure to an MSX ERR code and wrote no `DISKOP_ERR`. It did not
matter while every disk-ROM verb reached the drive by calling BACK into main's
engine — but it is a latent defect for any verb that does not, which is the whole
direction of this eviction. The mapping is now shared by both arms.

### 6.6q 🛑 A HOOK BODY THAT USES `disk.rom`'s OWN FAT ENGINE RUNS WHILE BASIC IS LIVE — AND ITS BUFFER ALIASES MAIN'S RAM (D-RAMABI, 2026-09-19)

Found while carrying widths into the generated ABI, and it is independent of
§6.6p's cell question — it will still be true whichever cell Joost picks.

🔴 **THE PREMISE THAT IS GOING STALE.** `disk/equates.inc` and
`tools/ram_map.py` both rest on the same argument for why `disk.rom`
may alias main's workspace: *the standalone disk ROM only ever runs while
booting or driving MSX-DOS, NEVER while the BASIC interpreter is live.* That was
true when it was written. The hook re-architecture makes it false by
construction: `hk_kill`, `hk_files`, `hk_copy`, `hk_lrset`, `hk_field`,
`hk_dskf` and `hk_errp` all execute **during** a BASIC statement.

🔴 ~~**IT HAS NOT BITTEN YET, AND THE REASON IS WORTH KNOWING.**~~ **IT BITES,
MEASURED 2026-09-22 (D-ALIASBITE).** The analysis below is kept because it is
correct and it is what made the prediction; only its conclusion is inverted. It
said every hook body reaches the drive by `calbak`ing into MAIN's engine, which
fills main's own `FSECTOR_BUF` ($E5C0), so none of them touches `disk.rom`'s
`SECTOR_BUF` and the aliasing is real but unreachable. **Step 13's four
local-mount slices ended that**, and `evidence/aliasscope_probe.py@a5bdd1314` now counts
`disk.rom` writing **416 bytes** of its `WBUF` into main's `FSECTOR_BUF` for one
`KILL`, and **832 + 192** for one `NAME`, while a BASIC channel is open on it.

⚠️ **AND THE HAZARD IS THE MIRROR OF THE ONE THIS SECTION NAMES.** §6.6q watches
disk's `SECTOR_BUF` ($E2A0) landing on main's *cells*; what was measured is
disk's `WBUF` ($E560) landing on main's *data buffer*. Same architecture, other
direction — so a fix aimed only at `SECTOR_BUF` would leave the measured half
standing.

🟢 **WHAT SURVIVES INTACT IS THE SECTION'S ACTUAL SUBJECT.** Its premise — *the
standalone disk ROM only ever runs while booting or driving MSX-DOS, never while
the BASIC interpreter is live* — is exactly what went false, and this section
called that two days before it was measured.

🔴 **BUT IT IS NOT THE CAUSE OF THE TIER 1 DEFECT, AND THAT MATTERS FOR ANY FIX
SITED HERE.** The truncation D-ALIASBITE reports reproduces IDENTICALLY at
`174bf887`, before any local mount existed: main's own engine already reuses
`FSECTOR_BUF` for every file operation. Retiring this aliasing is worth doing
and would not close that item.

🔴 **STEP 9 IS EXACTLY THE CASE THAT BREAKS IT.** `hk_dpload`'s whole point
(§6.2c) is that `fat_io_getbyte` resolves LOCALLY, so it fills `FAT_DBUF`, which
in a disk build is `SECTOR_BUF equ $E2A0` — 512 bytes running to `$E49F`. Main
has live cells inside that window: `SH_START $E375`, `SH_ERR $E37E`,
`MIDS_DEST $E3E6`, `GFX_PXL $E3ED`, `GFX_CS_M2 $E3F6`, `GFX_SSIZE $E41B`, and
the string-heap/temp-pool region around them.

⚠️ **LOAD MIGHT SURVIVE IT BY ACCIDENT; STEPS 10–12 WILL NOT.** `LOAD` replaces
the program and clears variables, so a trampled string heap may not be
observable — which is the worst kind of safe, because it hides the defect.
`OPEN`/`INPUT#`/`PRINT#` run MID-PROGRAM against live strings and live graphics
state, and step 10 is the same work again by §6.6m's own argument.

➡️ **WHAT THIS ADDS TO THE STEP-9 DECISION,** whichever cell it lands on: the
disk-side stream needs a buffer that does NOT alias main's live workspace, or a
save/restore around it, or the crossing §6.2c priced. That is a THIRD option
beside §6.6p's two, and it is a measurement nobody has taken: `disk.rom` had
free space at the last reading, so a private buffer may simply be affordable.

> 📘 **§§6.6r–§6.6aa ARE THE WORKING RECORD, WRITTEN AS THE MEASUREMENTS WERE
> MADE, AND SEVERAL CORRECT EARLIER ONES.** The consolidated, retraction-checked
> description of how `LOAD` works on the reference is
> **`docs/archive/disk/expansion-protocol.md` §8** — read that first, and come here for
> the instrument, the controls and the history of each claim.

### 6.6r 🟢 MEASURED AT LAST: `LOAD` **DOES** HAVE CELLS OF ITS OWN, AND THE REFERENCE'S LOOP IS **PER SECTOR** (D-HOOKCOUNT, 2026-09-19)

`evidence/hookcount_probe.py@3934b4f4d`. Two independent runs, every figure identical,
all three controls passing. This answers both open questions and it corrects
§6.6j, §6.6l and §6.6p — in the direction of *more* was knowable, not less.

🔴 **WHY EVERY EARLIER ATTEMPT FAILED, AND IT WAS THE METHOD.** `hookid_load.py`
UN-CLAIMS a cell and watches what breaks. That is a NEGATIVE probe: it reports
that something changed, never what the cell is for. Its witness is an ERROR
MESSAGE, which travels through the subsystem being broken — so `H.NULO`, which
every file-buffer-0 operation uses, moved for `LOAD`, `OPEN` and `MERGE` alike.
And because `LOAD` destroys the program that would print the answer, it could
only ever use `LOAD"<missing>"`, which dies in the directory search and never
reaches the data phase at all.
🎯 **COUNTING ENTRIES INSTEAD OF BREAKING THINGS FIXES BOTH.** A breakpoint
counter does not live in the guest, so a SUCCESSFUL load of a real file is
readable; and shared infrastructure versus a dedicated entry, indistinguishable
under un-claiming, are completely different under counting.

🟢 **(1) `LOAD` ENTERS FIVE CELLS THAT `OPEN` DOES NOT.**

| cell | `FILES` | `LOAD` small | `LOAD` large | `OPEN…FOR INPUT` |
|---|---|---|---|---|
| `$FE5D` (H.NULO) | 0 | **+1** | **+1** | **+1** |
| `$FE67` | 0 | **+1** | **+1** | 0 |
| `$FE76` | 0 | **+1** | **+1** | 0 |
| `$FED0` / `$FED5` / `$FEDA` | 0 | **+1** | **+1** | 0 |
| `$FE7B` (H_FILE, control) | **+1** | 0 | 0 | 0 |

`$FE5D` behaves exactly as §6.6p measured — shared, once each, by both verbs. But
**five cells move for `LOAD` and not for `OPEN`**, which is precisely the
question §6.6j declared unanswerable. It was unanswerable *by that instrument*.
⚠️ Suggestive, and labelled as inference rather than measurement: C-BIOS's table
calls `$FE67` H.MERG and `$FE76` H.BINL, and `LOAD` enters both while entering
NEITHER `H.SAVE $FE6C` nor `H.BINS $FE71`. A shared READ path across
LOAD/MERGE/BLOAD with the write verbs excluded explains that exactly — and means
those one-line names are narrower than the cells' real class, the same lesson
D-CHANHOOK drew about `$FE5D`.

🔴 **(2) AND THE ARCHITECTURE IS PER-SECTOR, WHICH CONTRADICTS STEP 9's DESIGN.**
`$FFCF` and `$FFD4` SCALE with program size: **+8** for the 1055 B image, **+34**
for the 14369 B one. The arithmetic is exact — 1055 B is 3 data sectors, 14369 B
is 29, a difference of **26**, and the counts differ by **26**. The residual +5
is mount traffic (boot sector, FAT, directory). It is not time-driven: `H.TIMI
$FD9F` is flat across every case, so emulated time is constant.

**So the reference crosses a hook boundary ONCE PER SECTOR during `LOAD`.**
⚠️ ~~Its sector loop is driven from OUTSIDE the hook.~~ 🔴 **THAT SENTENCE WAS AN
OVER-READING AND IS RETRACTED.** A count of 1 at the verb cell and 29 at the
sector cell is consistent with BOTH shapes: a loop inside the `$FE67` handler
calling the sector service 29 times, and a loop in main calling it 29 times
directly. Counts cannot separate them, and nothing else here does either.
✅ **ANSWERED SINCE, BY §6.6u:** the caller's return address settles it — the
loop is INSIDE the disk ROM. The retraction was right and the original hunch was
too; what was missing was an instrument that could tell them apart.
🟢 **WHAT IS DETERMINED IS STILL THE THING THAT MATTERS:** a per-SECTOR hook
boundary EXISTS in the reference, and a per-BYTE one does not. So a per-sector
design is faithful and affordable — option C of D-LOADREV's analysis, priced
there at ~29 crossings ≈ 4.5 ms against a 3.57 s load — exactly as §6.2c's
arithmetic predicted. Whether the loop above that boundary sits in main or in
`disk.rom` is OURS to choose, not something this measurement dictates.

🔴 **THE FOLLOWING PARAGRAPH IS WITHDRAWN BY §6.6u.** Its premise is that MAIN
keeps the loop and the disk side is a one-sector-at-a-time service. Measured, the
reference does the opposite, so the hazard is back — and it is the price of the
faithful shape, not an argument against it. The analysis is kept because the
conditional it states is still true: IF main kept the loop, §6.6q would go away.
🟢 ~~**AND IT LARGELY DISSOLVES §6.6q.**~~ A per-sector service hands main one sector
at a time, so the disk side never holds a 512-byte buffer aliased over main's
live workspace for the duration of a load. The hazard does not need solving; the
design that created it was the wrong design.

⚠️ **WHAT IS STILL NOT KNOWN, AND THE CLEAN-ROOM LINE IS WHY.** What any of these
cells DO internally. This probe set breakpoints on addresses in the PUBLISHED
hook table ($FD9A..$FFE7 — MSX2 TH, and C-BIOS's `$C9`-fill confirms the span),
counted entries, and never peeked a cell, followed `<lo> <hi>`, single-stepped,
or captured a register. `$FFCF`/`$FFD4` sit past the last hook C-BIOS's own table
documents, so they are named here BY BEHAVIOUR — "entered once per sector during
a load" — and not by a label this project has any business asserting.

🙋 **WHAT IS NOW JOOST'S TO DECIDE** is a better-posed question than §6.6p's:
step 9 should mirror the reference's PER-SECTOR service rather than move the
whole loop. That is a different slice from the one that was built — main keeps
the tokenised loop, `disk.rom` gains a sector-read entry — and the 16 parked
spans are the wrong shape for it.

### 6.6s 🟢 ROUNDS 2 AND 3: THE PREDICTION HELD, AND `$FE67` IS THE SHARED ENTRY (D-HOOKCOUNT, 2026-09-19)

🟢 **THE PER-SECTOR CLAIM SURVIVED A FALSIFIABLE PREDICTION.** Stated before the
run: if `$FFCF`/`$FFD4` are per-sector, the MID image must land ON the line the
other two define — 15 sectors plus the 5-call mount overhead the small image
established, so **exactly +20**. It read **+20**. Three points, one line:
8 / 20 / 34 hits for 3 / 15 / 29 sectors. Two points can be fitted by anything.

🟢 **AND THE PUBLIC NAMES ARE NOW VALIDATED RATHER THAN ASSUMED.** `SAVE` moves
`$FE6C` (C-BIOS: H.SAVE) and `$FE71` (H.BINS) and nothing else does; `FILES`
moves `$FE7B` (H_FILE). Two independent confirmations that the documented table
lines up with what the counter attributes — so `LOAD` entering `$FE67` is a fact
about the machine, not a mislabelling.

🟢 **`$FFCF`/`$FFD4` IS THE GENERIC SECTOR SERVICE, BOTH DIRECTIONS.** A `SAVE`
of the same program adds **+27** on top of the identical load. Writes pay per
sector through the same cell, so it is the sector-level entry every disk
operation reaches — which is what a per-sector step 9 would be calling.

🔴 **RETRACTED BY §6.6v — `$FE67` IS UNCLAIMED, SO IT IS NOT AN ENTRY AT ALL.**
Reading the cell's bytes shows a bare `C9`: main calls it and it returns. The
counts below are real and the INFERENCE from them is not, because a hook nobody
claimed and a real crossing are both "entered once". Joost's `$FE5D` stands.
🔴 ~~**`$FE67` IS A SHARED VERB ENTRY, AND IT IS THE ONE JOOST'S RULING DESCRIBES.**~~

| cell | `LOAD` | `MERGE` | `BLOAD` | `SAVE` | `OPEN` |
|---|---|---|---|---|---|
| `$FE67` (H.MERG) | **+1** | **+1** | 0 | 0 | 0 |
| `$FE76` (H.BINL) | **+1** | 0 | 0 | 0 | 0 |
| `$FE6C` (H.SAVE) | 0 | 0 | 0 | **+1** | 0 |
| `$FE5D` (H.NULO) | **+1** | **+1** | **+1** | **+1** | **+1** |

`LOAD` and `MERGE` share `$FE67`; nothing else touches it. `$FE5D` is entered by
every file verb, as §6.6p said. **So "one cell, several verbs, a selector" — the
shape Joost ruled for in §6.6m — is exactly right, and I applied it to the wrong
address.** `$FE67` is the cell that shape belongs at.

🔴 **THE NEXT PARAGRAPH'S INFERENCE IS CORRECTED BY §6.6u: ORDER IS NOT NESTING.**
`$FE5D`'s caller is measured to be MAIN page 1, so it is a main-side step in the
same statement, NOT something the disk-side handler calls. The CONCLUSION —
`$FE67` is the verb entry — survives, on §6.6u's evidence rather than on this.
🎯 **AND THE ORDERING SETTLES ENTRY-VERSUS-CALLEE**, which §6.6j could only
guess: during a `LOAD`, `$FE67` is entered at sequence 17129 and `$FE5D` at
17131 — **the LOAD-only cell comes FIRST, then the shared file-buffer-0
machinery.** That is the signature of `$FE67` being the verb entry and `$FE5D`
something it calls, confirming §6.6j's hunch by measurement rather than by
intuition. `$FE76` follows ~100 events later, after the data phase.

🟢 **RESOLVED (D-BLOADARM, 2026-09-19): THE ZERO IS REAL, AND THE NAME IS NOT.**
Round 3's BSAVE fixture carried an all-zero payload, so `BLOAD` entering `$FE76`
zero times could equally mean *that cell is not BLOAD's* or *the fixture is
malformed and the verb died after the open* — opposite conclusions from one
number. The payload is now `$A5` (distinguishable from unwritten RAM and from
`$FF`) and the case READS IT BACK behind a `CHR$`-built marker, so the typed line
cannot be mistaken for the result. It reads **165**: the fixture is valid and
`BLOAD` SUCCEEDED.
**So `$FE76` is entered by `LOAD` and NOT by `BLOAD`**, even though C-BIOS's
table calls it `H.BINL`, *"called when doing a BLOAD command for disks"*. `BLOAD`
enters only the shared file-buffer-0 set (`$FE5D`, `$FE4E`, `$FE62`, `$FEB2`,
`$FEB7`) and has no dedicated cell among these four.

🔑 **WHICH SETTLES HOW MUCH THE PUBLISHED NAMES ARE WORTH, MEASURED AT FOUR
POINTS RATHER THAN ASSUMED:**

| cell | C-BIOS name | what the counter says |
|---|---|---|
| `$FE6C` | H.SAVE | ✅ borne out — only `SAVE` enters it |
| `$FE7B` | H_FILE | ✅ borne out — only `FILES` enters it |
| `$FE67` | H.MERG | ⚠️ PARTLY — `MERGE` does enter it, and so does `LOAD` |
| `$FE76` | H.BINL | ⚠️ REFINED by §6.6v — it marks the BINARY-FORMAT program path: tokenised `LOAD` enters it, ASCII `LOAD` does not, and neither does `BLOAD` |

➡️ **A documented name identifies A verb that uses the cell — not the only verb,
and in one case not the verb at all.** That is the "a name narrower than its
class" lesson D-CHANHOOK drew about `$FE5D`, now measured across four cells and
found to fail in BOTH directions. Use the names to generate hypotheses; use the
counter to settle them.

⛔ **AND NOTHING SHOULD BE INSTALLED AT `$FE67` UNTIL IT IS TESTED THE WAY
`$FE5D` WAS.** Claiming `$FE5D` broke `stop-trap-acceptance` in a way no
reasoning predicted (§6.6p) and only a full battery caught. `$FE67` must earn the
same clearance before any byte rests on it.

### 6.6t 🔴 IT WAS NEVER THE CELL: OUR DISK ROM CANNOT INSTALL AN 18th HOOK (D-FE67CLEAR, 2026-09-19)

> 🟢 **ITS CONCLUSION IS WITHDRAWN BY §6.6af (2026-09-20).** The analysis
> below is kept intact — inverted, not deleted — because it is what made the
> right next move findable. Its own closing advice, *doubt the row first*,
> was taken and was correct: `E_rearm_under_held_key_refires` reads RED on
> the UNMODIFIED ROM at 15 of 20 timing configurations, so it cannot carry
> the claim in this heading. **An 18th hook is not known to be a problem.**

Joost asked for the `$FE67` clearance test before choosing a shape. `$FE67`
failed it — and chasing that failure overturned §6.6p.

**THE CLEARANCE RESULT.** Claim `$FE67` with a handler that is a bare `ret`,
nothing calling it, and run the full battery: **131/132, red on
`stop-trap-acceptance`** — the same row, the same values as `$FE5D`
(`E_rearm_under_held_key_refires`, `flag` 1 against a threshold of 2).

🔴 **SO THE CAUSE IS NOT THE CELL, AND §6.6p's EXPLANATION IS RETRACTED.** That
section concluded `$FE5D` could not be claimed *because it is `H.NULO`, a
file-buffer-0 subsystem cell*. That reasoning was wrong. Three cells now fail
identically — `$FE5D`, `$FE67`, and **`$FDB3`, which no verb in the D-HOOKCOUNT
run ever enters**. A cell nothing touches breaks the same row the same way.

🎯 **IT IS THE COUNT, AND TWO SWAP TESTS PIN IT.** `hook_tab` installs
**seventeen** hooks. With an eighteenth installed the row fails; with seventeen
it passes **regardless of which seventeen**:

| build | installed | `flag` |
|---|---|---|
| baseline | 17 | **3** ✅ |
| `hk_clearance` present but its table row zeroed | 17 | **3** ✅ |
| + `$FDB3` / `$FE5D` / `$FE67` installed | 18 | **1** ❌ |
| + `$FDB3` installed, `H_MKI` row removed | 17 | **3** ✅ |
| + `$FDB3` installed, `H_DSKO` row removed instead | 17 | **3** ✅ |

The code-presence control matters as much as the swaps: `hk_clearance`'s bytes
in the ROM with the table row zeroed passes, so it is neither the image size nor
the layout shift. Only the INSTALLATION of an eighteenth stub does it.

⚠️ **THE MECHANISM IS NOT ESTABLISHED, AND IS NOT GUESSED AT HERE.** The hook
area is not corrupted: dumping `$FD9A..$FFE7` after boot and diffing baseline
against +1 shows only the new stub's own five bytes, plus four `<lo>` target
bytes of `H_NAME`/`H_KILL`/`H_COPY`/`H_FILE` shifted by exactly +5 because their
handlers moved down the ROM. The table walk is correct. Why a eighteenth
installed hook costs the STOP trap two of its three re-fires is open.

🔴 **AND THEN THE "CEILING" ITSELF FAILED TO SURVIVE A MECHANISM CHECK — SO IT
IS PARKED, NOT BELIEVED.** Counting hook ENTRIES on OUR machine while running the
failing row's own program, 16-hook build against 18-hook build:

| cell | 16 hooks | 18 hooks |
|---|---|---|
| `$FD9A` / `$FD9F` (the 60 Hz interrupt pair) | 12981 | **12981** |
| `$FDA4` | 375 | **375** |
| `$FDC2` | 153 | **153** |
| `$FDB3` (the 18th hook itself) | 0 | **0** |

**Nothing ever enters the extra hook, and every cell that IS entered has an
identical count.** Same work, same interrupt total, same run length. The only
mechanical story — that a claimed cell costs a full inter-slot call where an
unclaimed one costs a bare `RET` — is therefore dead, and no other mechanism is
in hand.

⛔ **SO "OUR DISK ROM CANNOT INSTALL AN 18th HOOK" IS NOT A FINDING AND MUST NOT
BE TREATED AS ONE.** What exists is a CORRELATION, consistent across nine builds
(five red at 18 installed, four green at 16 or 17, the set of cells irrelevant)
with NO mechanism and with the machine demonstrably doing identical work. A
correlation that survives every discriminating test but explains nothing is far
more likely to be a property of the MEASUREMENT than of a Z80.
➡️ The honest next step, whenever someone returns to it, is to doubt
`E_rearm_under_held_key_refires` before doubting the hardware: it scores 3
against a threshold of 2 where the reference scores 122, so it is a
one-step-from-red metric, and what it counts is re-fires inside a fixed window.
Establish what makes IT move before attributing anything to hook installation.

🟡 **WHAT SURVIVES, AND IT IS THE PART THAT MATTERS FOR STEP 9:** claiming a
cell — ANY of three tried — reproducibly turns that row red, and the code-only
control (handler assembled in, table row zeroed) stays green. Whatever the cause,
installing a new hook currently trips an acceptance row, and that is a real
obstacle to step 9 at ANY address. `$FE67` remains the measured shared
`LOAD`+`MERGE` entry (§6.6s) and is still the right cell for Joost's §6.6m shape.
➡️ And the cheap way round is unchanged and now looks better than chasing this:
**step 9 need not ADD a row at all** — sharing an existing one leaves the
installed set untouched and sidesteps the whole question.

### 6.6u 🟢 MEASURED: MAIN HANDS `LOAD` OVER ONCE AND THE DISK ROM OWNS THE WHOLE SECTOR LOOP (D-LOADPROTO, 2026-09-19)

🏗️ **JOOST, 2026-09-19:** *"as long as we don't fully know how e.g. `LOAD`
works on the reference, we can't implement it properly."* That reframes step 9
from a shape Joost has to RULE on into a shape that can be MEASURED, and this is
the measurement. `evidence/loadproto_probe.py@75c35e018`, three identical runs.

🎯 **THE METHOD, AND IT IS ONE STEP PAST D-HOOKCOUNT.** At a breakpoint on a
hook cell the Z80 has not yet executed the cell's first byte, so the word at
`(SP)` is the return address into WHOEVER CALLED THE HOOK. Classify that address
by its page and that page's selected slot and the caller's ROM falls out:
`$0000-$3FFF` slot 0 = main page 0, `$4000-$7FFF` slot 0 = main page 1,
`$4000-$7FFF` slot 3-1 = the disk ROM. 🔴 **The slot is what makes this work at
all** — `$4000-$7FFF` is main page 1 AND the disk ROM, so an address alone
cannot tell them apart, and the probe's selftest carries that exact pair as a
negative control.

🔴 **FOUR CONTROLS, ALL GREEN IN EVERY RUN.**

| | control | result |
|---|---|---|
| K1 | `H.TIMI $FD9F`'s caller is known a priori to be the BIOS interrupt handler in **main page 0** | classified MAIN-P0, 2244/2244 |
| K2 | the arming window must cover the WHOLE verb: each sector cell's delta must equal D-HOOKCOUNT's | **8 each** (3-sector image), **34 each** (29-sector image) |
| K3 | the `quiet` case types no verb, so `$FE67` never fires and the trace must be EMPTY | 0 events |
| K4 | the disk ROM must actually be observed selected into page 1 | slot 3-1 seen |

🟢 **(1) THE SECTOR LOOP RUNS INSIDE THE DISK ROM.** Every entry to the
per-sector service has its caller in the **disk ROM**, at both sizes:

| image | data sectors | sector-service entries | callers |
|---|---|---|---|
| S (1055 B) | 3 | 16 | **DISK 16 / MAIN 0** |
| L (14369 B) | 29 | 68 | **DISK 68 / MAIN 0** |

Three data sectors and twenty-nine give the same verdict, so this is the shape of
the loop and not an artefact of a file that fits somewhere special. **This is the
sentence §6.6r had to RETRACT, now settled by measurement rather than by
preference:** a count of 1 at the verb cell and 29 at the sector cell was
consistent with a loop in main and with a loop in the disk ROM; the caller region
separates them, and it is the disk ROM.

🟢 **(2) AND A SECOND, INDEPENDENT LINE AGREES.** All 16 (and all 68) sector
entries sit at a stack depth BELOW the verb entry's. Caller region and stack
depth are different quantities and could have disagreed; they do not.

🔴 **(3) THE HEADLINE IS A NEGATIVE: THE DISK ROM IS NEVER SEEN CALLING BACK
INTO MAIN AT EITHER PUBLIC INTER-SLOT ENTRY DURING A LOAD.** ⚠️ §6.6v shows this
must be read exactly as scoped — it bounds the two public entries, not every
route back into main, and a ROM can page slots itself with `out ($a8)`. Both public inter-slot entries were trapped for the whole verb
— `$0030` (RST 30h / CALLF) and `$001C` (CALSLT). The disk side makes **8**
outward calls through CALSLT and **every one of them targets its own slot**;
there is no disk→main crossing at either entry, at either file size. The 8 do
not scale with sectors (8 at 3 sectors, 8 at 29), so they are mount traffic, not
per-sector work.

🔴 **CORRECTED BY §6.6v: THE CELL NAMED IN THE NEXT PARAGRAPH IS WRONG.**
`$FE67` holds a bare `C9` — main calls it and it returns, and nothing crosses
there. The HANDOVER SHAPE below is right and the ADDRESS is not: the crossing is
at `$FE5D`, which is claimed and which every file verb enters. An entry count
cannot tell an offered extension point from a crossing, which is why this section
picked the wrong cell.
➡️ **SO THE REFERENCE'S `LOAD` PROTOCOL IS ONE HANDOVER, NOT A CONVERSATION:**
main (page 1) calls ~~`$FE67`~~ **`$FE5D`** once, control crosses to the disk ROM,
and the disk ROM runs mount, directory search and the entire sector loop on its
own side before returning. Main is not driving the transfer.

🔴 **(4) WHICH CORRECTS §6.6s, AND THE ERROR WAS READING ORDER AS NESTING.**
§6.6s took `$FE67` at sequence 17129 and `$FE5D` at 17131 as "the LOAD-only cell
comes first, then the shared machinery ... the signature of `$FE67` being the
verb entry and `$FE5D` something it calls." **`$FE5D`'s caller is MAIN page 1**,
as is `$FE76`'s. They are main-side steps in the same statement, not callees of
the disk-side handler. Ordering constrains nothing about who calls whom; only the
return address does. 🎯 The conclusion `$FE67` IS the verb entry survives — it
is the cell main calls, and the crossing happens there — but it survives on this
evidence, not on §6.6s's.

🔴 **AND THIS PUTS §6.6q BACK.** §6.6r retired the buffer-aliasing hazard on the
grounds that "a per-sector service hands main one sector at a time, so the disk
side never holds a 512-byte buffer aliased over main's live workspace for the
duration of a load." That relief was premised on MAIN keeping the loop. The
reference does the opposite, so a faithful step 9 **does** hold disk-side buffer
state across the whole transfer while a BASIC statement is live, and
`SECTOR_BUF $E2A0..$E49F` still overlaps `SH_START $E375`, `SH_ERR $E37E`,
`MIDS_DEST $E3E6`, `GFX_PXL $E3ED`, `GFX_CS_M2 $E3F6`, `GFX_SSIZE $E41B` and the
string heap. **The hazard is not dissolved; it is the price of the faithful
shape**, and it has to be solved rather than designed around.

🙋 **WHAT THIS DOES AND DOES NOT DECIDE FOR STEP 9.** It removes the A-vs-B
question from Joost's plate: the reference is **B** — one cell, the whole loop
below it. It does NOT clear the obstacle §6.6t parks: claiming a new hook cell
still reddens `stop-trap-acceptance`, so the "share an existing row" route stays
the cheap way in. And it does not price the move.

⚠️ **WHAT IS STILL NOT KNOWN.** The register contract at the crossing — what
main puts in which register before calling `$FE67`, and what it expects back.
That is the next thing a faithful implementation needs and the next thing this
instrument can be pointed at. Also unmeasured: whether `SAVE` and `MERGE` have
the same shape, and whether the 8 mount-time CALSLTs are DSKIO or something else.

🔴 **CLEAN ROOM.** Registers, one word of RAM (the stack top) and the
slot-select state only — the same surface `docs/archive/disk/expansion-protocol.md` §7
already operates on ("reading the live Z80 register file / system work areas").
No ROM byte was read, no hook cell's `<lo> <hi>` was followed, nothing was
single-stepped into ROM, nothing was disassembled. The report prints REGIONS and
counts and deliberately never prints a reference-internal address.

### 6.6v 🔴 AN ENTERED CELL IS NOT A CROSSING — `$FE67` IS A BARE `RET`, AND JOOST'S `$FE5D` RULING WAS RIGHT AFTER ALL (D-CROSSABI, 2026-09-19)

`evidence/crossabi_probe.py@75c35e018`, seven cases, two runs agreeing on every control
and every shape. It set out to measure the REGISTER CONTRACT at §6.6u's crossing
and found there is no crossing at that cell.

🔴 **THE PRECONDITION FAILED, AND THE FAILURE IS THE RESULT.** A claimed hook
cell holds `F7 <slot> <lo> <hi> C9`; an unclaimed one holds a bare `C9`. Reading
the five bytes of every published slot after boot (§2 permits exactly this — slot
and idiom, nothing followed) gives **35 of 118 slots CLAIMED**, identical across
all seven cases:

| cell | | state |
|---|---|---|
| `$FD9F` | H.TIMI | CLAIMED |
| `$FFA7` | HPHYD | CLAIMED |
| `$FDEF` | HDSKO | CLAIMED |
| **`$FE5D`** | **H.NULO** | **CLAIMED** |
| **`$FE76`** | **H.BINL** | **CLAIMED** |
| `$FE67` | §6.6u's "verb entry" | 🔴 **unclaimed — bare `RET`** |
| `$FE6C` | H.SAVE | 🔴 **unclaimed — bare `RET`** |
| `$FFCF` / `$FFD4` | the per-sector service | 🔴 **unclaimed — bare `RET`** |

🎯 **SO AN ENTRY COUNT CANNOT LOCATE A CROSSING, AND THAT IS THE LESSON.**
BASIC calls its hook cells unconditionally to offer an extension the chance to
act. An offered cell nobody took and a real inter-slot handover are **both
"entered once"** under a breakpoint counter. Every cell D-HOOKCOUNT ranked, and
every conclusion §6.6s and §6.6u drew about WHICH cell matters, rests on a
measurement that is blind to the distinction. Four of them are no-ops.

🟢 **A SECOND WITNESS AGREES, AND IT IS NOT DERIVED FROM THE BYTES.** Trapping
both ends of each cell — offset 0 and the trailing `C9` at offset 4, both RAM
addresses in the published table — gives an asymmetry that follows from the claim
state without being read off it:

| cell | entries / exits | reading |
|---|---|---|
| `$FE5D` | 1 / 1 in all six verb cases | a call-and-return crossing |
| `$FE76` | 1 / 0 (tokenised `LOAD` only) | entered, never returns through the cell |
| `$FE67` | 1 / 0 | its `C9` at offset 0 returns before offset 4 is reached |
| `$FE6C` | 1 / 0 | the same |

🔑 **WHICH RESTORES JOOST'S §6.6m RULING AND RETRACTS MY CORRECTION OF IT.** He
ruled *"the reference is the better oracle then me, so go with FE5D + selector"*.
§6.6s moved that to `$FE67` on the strength of an entry count. **`$FE5D` is the
claimed cell, it is the one every file verb enters, and it is the only one that
pairs.** One cell, several verbs, therefore necessarily a selector — exactly the
shape he ruled for, at the address he named. The cell has now moved twice and the
reason it moved wrongly is this section's first paragraph.

⚠️ **`$FE76` IS ABOUT THE FORMAT, NOT THE VERB — WHICH PARTLY REHABILITATES A
NAME §6.6s MARKED REFUTED.** It is entered by `LOAD` of a TOKENISED file and NOT
by `LOAD` of an ASCII file (the probe loads the same bytes under two names, and a
third file in ASCII form, so this is separated rather than inferred), not by
`MERGE`, not by `SAVE`, not by `BLOAD`. "H.BINL — binary load" describes the
BINARY-FORMAT program path, which is a better fit than either "BLOAD's cell" or
"refuted".

🟢 **AND ONE REGISTER IS IDENTIFIED BY CONTENT.** At `$FE76`, `IY` points at
the file name in padded 8.3 directory form — the dump reads `S       BAS` and
`L       BAS` and tracks the file being loaded. Identified by what is THERE, not
by matching a work-area name this tree does not have a table for.

✅ **ANSWERED BY §6.6w:** the selector is not in RAM and not a verb — `DE`
carries an open MODE (`1` input, `2` output, `$80` for `SAVE`) and `HL` the file
buffer. `LOAD`, `MERGE` and `BLOAD` are indistinguishable at this cell.
🔴 **BUT `$FE5D` CARRIES NO PER-FILE ARGUMENT IN THE REGISTERS.** `AF`, `BC`,
`DE`, `HL`, `IX` and `IY` at its entry are **invariant across all four loads** —
including between two files with the SAME BYTES and different names, and between
a 3-sector and a 29-sector file. `HL` points at a fixed structure whose contents
are identical case to case. **So the selector and the arguments travel in RAM,
not in the register file**, and finding them is the next measurement.

🔴 **THE PARAGRAPH BELOW IS RETRACTED BY §6.6aa.** `$FE76` is NOT entered
between `$FE5D`'s entry and its exit — that ordering came from this probe
printing `ins + outs`, i.e. every entry before every exit by CATEGORY, and I read
it as a time order. A timestamped run puts `$FE76` after the crossing closes, and
the `$A8` trace shows page 1 going MAIN → DISK → MAIN with no excursion. There is
no hand-back to explain. The scoping advice in it is still correct and is kept.
⚠️ **AND §6.6u'S CROSSING-DIRECTION BULLET MUST BE READ AS WRITTEN.** It says no
disk-side call into main was observed *at either public inter-slot entry*, and
that remains true. It is not the same as "no return into main happens": `$FE76`
is entered, with `MAIN-P1` on top of stack, BETWEEN `$FE5D`'s entry and its exit.
Two readings fit — the disk side returned control to main by a route that is not
`$0030` or `$001C` (a ROM can page slots itself with `out ($a8)`), or `$FE76` is
reached by a `jp` so its top-of-stack is a caller's caller, the limit D-LOADPROTO
named up front. 🔼 **The discriminator is cheap and unrun:** watch `$A8` writes
inside the window, the idiom `evidence/cf_trace.py@3934b4f4d` already carries.

🟢 **WHAT §6.6u KEEPS.** Its central finding does not depend on claim state:
every per-sector entry's CALLER is in the disk ROM, at 3 data sectors and at 29,
so the disk ROM owns the sector loop and step 9's shape is still the whole-loop
move. What changes is WHERE main hands over — `$FE5D`, not `$FE67` — and that the
per-sector cells are the disk ROM's own unclaimed extension points rather than a
boundary anything crosses.

🔴 **CLEAN ROOM.** Registers, RAM (hook cells, the stack top, and whatever a
register points at) and slot-select state. No ROM byte read, no hook target
followed, nothing single-stepped into ROM, nothing disassembled; a register
holding a reference-internal address is reported as a PAGE, and the probe refuses
to name a slot it did not sample.

### 6.6w 🔑 THE CROSSING CARRIES AN OPEN **MODE**, NOT A VERB SELECTOR (D-SELECTOR, 2026-09-19)

§6.6v left one question: the registers at `$FE5D` are invariant across four
loads, so what tells the disk side which operation it is serving? Two
measurements answer it — `evidence/selector_probe.py@3934b4f4d` (a RAM differential at
the crossing) and an extension to `evidence/crossabi_probe.py@75c35e018` (the register
comparison §6.6v never made).

🔴 **FIRST, A CANDIDATE THAT LOOKED PERFECT AND IS NOT THE ANSWER.** Dumping
`$E000..$FFFF` at the `$FE5D` breakpoint across cases and subtracting —
verb-dependent MINUS name-dependent MINUS size-dependent — leaves three runs. Two
are the typed input line, identified by CONTENT (they spell `LOAD"`, `MERGE`,
`SAVE"`, `OPEN"`). The third is a single byte at **`$F41F`**:

| verb | `$F41F` | our own `basic/sysvars.inc` |
|---|---|---|
| `LOAD` | `$B5` | `LOAD_TOKEN equ $B5` |
| `MERGE` | `$B6` | `MERGE_TOKEN equ $B6` |
| `SAVE` | `$BA` | `SAVE_TOKEN equ $BA` |
| `OPEN` | `$B0` | `OPEN_TOKEN equ $B0` |

It is the statement's BASIC token, and our equates — oracle-sourced from a
VG-8020 by crunching keywords, a different machine by a different method — agree
at all four points. A one-byte code, perfectly verb-dependent, file-independent,
live at the instant of the crossing. **And it is not what the disk side reads.**
A `read_mem` watchpoint on it reports **13 reads, every one with PC in MAIN
(3 in page 0, 10 in page 1), and ZERO inside the `$FE5D` window** — identical in
`LOAD` and `MERGE`. It is main's own record of the statement it is executing.
🎯 **This is the check §6.6t's parked correlation did not have.** A byte that
tracks the verb across four values with independent confirmation of its meaning
is exactly the kind of evidence that gets shipped as a finding. Asking *who reads
it* cost one run and refuted it.

➡️ **AND WITHIN THAT BAND THERE IS NO OTHER CANDIDATE.** Verb-dependent,
file-independent, and not the input line — the set is that one byte. So the
selector is not in the work area the disk side could consult.

🔑 **SECOND: IT IS IN `DE`, AND IT IS A MODE RATHER THAN A VERB.** §6.6v compared
registers across four cases that were all LOADs, so it could only ever answer
"does a register carry the FILE". Asked across VERBS, `DE` separates them:

| case | `DE` |
|---|---|
| `LOAD` | `$0001` |
| `MERGE` | `$0001` |
| `BLOAD` | `$0001` |
| `OPEN … FOR INPUT` | `$0001` |
| `OPEN … FOR OUTPUT` | `$0002` |
| `SAVE` | `$0080` |

🔬 **A PREDICTION WAS STATED BEFORE THE RUN AND IT SCORED HALF.** Fitted to the
first three points, the hypothesis was *"`DE` carries read-versus-write"*, which
predicts `BLOAD` = `$0001`, `OPEN FOR INPUT` = `$0001` and **`OPEN FOR OUTPUT` =
`$0080`**. The read half HELD across three new points. ❌ **The write half is
REFUTED:** `OPEN FOR OUTPUT` reads `$0002`, not `SAVE`'s `$0080`. `DE` is an
open-MODE code — `1` for input, `2` for output, `$80` for `SAVE` — which is
exactly what a cell named *"an operation for file-buffer 0"* would take.

🟢 **`HL` IS THE BUFFER.** `$DC65` for every program verb and `$DD6E` for
`OPEN`'s channel — machine RAM addresses, so they are quotable. `AF` is invariant
across every verb; `BC`, `IX` and `IY` vary without an interpretation this
measurement can support, and are left unclaimed rather than guessed.

🔴 **WHICH QUALIFIES §6.6m'S SHAPE, THE DAY AFTER §6.6v RESTORED IT.** Joost
ruled for *"one cell, several verbs, a selector"*. The cell is right and the
selector is not there: **`LOAD`, `MERGE` and `BLOAD` are INDISTINGUISHABLE at the
crossing** — same cell, same `DE`, same `HL`. The reference does not pass a verb.
It opens file buffer 0 in a MODE, and the verb-level difference is carried by
WHICH OTHER CLAIMED CELL is entered (`$FE76` for the tokenised-program path,
§6.6v) and by what main does around the call.
➡️ **For step 9 that is cheaper than a selector, not dearer:** the shared entry
needs a mode byte, not a verb dispatch, and the per-verb work stays where it
already is.

⚠️ **WHAT IS STILL OPEN.** `$0080` for `SAVE` against `$0002` for `OPEN FOR
OUTPUT` is unexplained — two writes, two codes. And `BC`/`IX`/`IY` are unread.
Neither blocks the shape.

🔴 **CLEAN ROOM.** RAM and registers at a breakpoint on a RAM address in the
published hook table. No ROM byte read, no hook target followed, nothing
single-stepped into ROM, nothing disassembled. A register value is printed only
when it cannot be a reference-internal address — a scalar below `$0100`, or a
pointer into RAM; anything in page 0 or 1 is reported as differing and no more.

### 6.6x 🟢 THE INPUT SURFACE IS 38 CELLS, AND 36 OF THEM ARE SHARED BY READ AND WRITE (D-DISKREAD, 2026-09-19)

§6.6w measured what main HANDS the disk side at `$FE5D`. This measures what the
disk side FETCHES for itself once control has crossed — the other half of the
input contract, and the surface a faithful `disk.rom` would have to read the same
way. `evidence/diskreads_probe.py@3934b4f4d`.

🎯 **THE METHOD.** A `read_mem` watchpoint over `$F380..$FFFF`, armed between
the `$FE5D` entry breakpoint and its exit at cell+4, recording each read's
address and the REGION its reader's PC falls in, then keeping the reads whose
reader is the DISK ROM. Addresses are deduplicated, so the result is a SET with a
hit count rather than a transcript.

🔴 **SEVEN CONTROLS, ALL GREEN.** The watchpoint fires (15.0 M times in the
band, so silence would have been a fault and not a finding); reads occur both
inside the window (3436) and outside (15.0 M), so the "during the crossing"
qualifier is earned; the reader classifier produces three distinct regions, so no
row is a tautology; **SP at the crossing is OUTSIDE the band**, so these are
work-area reads and not push/pop traffic wearing a work-area address; the log
ceiling was NOT reached, so the set is complete rather than a prefix; the quiet
case produces nothing; and **two runs of one case give an identical hit map**, so
a cell present in one verb and absent in another is a difference between the
VERBS.

🟢 **THE ANSWER: 38 DISTINCT CELLS FOR `LOAD`, 36 FOR `SAVE`, 36 OF THEM
SHARED.** `LOAD` adds exactly two (`$F5BE` and `$FCAE`, one read each) and `SAVE`
adds none. Both verbs make **480** disk-side reads in the band.

| cells | `LOAD` | `SAVE` | what the bytes say |
|---|---|---|---|
| `$F568..$F574` (13 B) | ×25 | ×25 | identical in both verbs and both files — **not** the argument |
| `$F864..$F870` (13 B) | ×48 | ×46 | 🔑 **the file name**: `..S       BAS` / `..T       BAS` |
| `$F85F..$F861` (3 B) | ×3 | ×3 | — |
| `$FB21..$FB22`, `$FB29` | ×63, ×45 | ×63, ×45 | read repeatedly through the transfer |
| `$FCC4`, `$FCC8` | ×96 each | ×97 each | the hottest pair |
| `$FD73..$FD74` | ×102 | ×104 | a word, read repeatedly |
| `$F5BE`, `$FCAE` | ×1 each | — | the only `LOAD`-only cells |

🔑 **AND TWO INDEPENDENT MEASUREMENTS MEET.** §6.6w recorded `BC = $F871` at the
crossing for `LOAD`, `MERGE` and `SAVE` — **exactly one past the end of the
`$F864..$F870` name block** this probe finds the disk side reading. Neither
measurement knew about the other: one compared registers across verbs, the other
watched memory reads and rendered their contents. The name is identified by what
is THERE, not by a work-area label this tree has no table for.

⚠️ **`$F568..$F574` IS NOT THE ARGUMENT, THOUGH IT LOOKS LIKE A NAME FIELD.**
Its 13 bytes are IDENTICAL for `LOAD"S.BAS"` and `SAVE"T.BAS"`, so whatever it
holds does not track the file. It is read 25 times either way and is left
uninterpreted rather than guessed — the same discipline `$F41F` earned in §6.6w.

⚠️ **SCOPE, STATED SO THE NUMBER IS NOT OVER-READ.** This is the SHARED WORK
AREA only. The disk ROM's own private RAM below `$F380` is excluded BY DESIGN:
that is its internal state, not the interface. "38 cells" is the size of the
boundary, not of everything the disk side touches.

🔎 **AND A NOTE FOR §6.6v'S OPEN QUESTION.** Inside the window the readers are
DISK (480), RAM (876 — the inter-slot stubs) and **MAIN-P0 (2080)**, with **no
MAIN-P1 reads at all**. Main page-0 code running during the crossing is fully
explained by the 60 Hz interrupt handler, which lives there — so "main code runs
inside the window" is NOT by itself evidence that the disk side handed control
back. The `$A8` discriminator is still the thing that would settle it.

🔴 **CLEAN ROOM.** RAM addresses, RAM contents and the slot-select state, at a
breakpoint on a RAM address in the published hook table. No ROM byte read, no
hook target followed, nothing single-stepped into ROM, nothing disassembled. PC
is never printed — only the region it falls in.

### 6.6y 🟢 THE RETURN DIRECTION — AND PART OF THE PROTOCOL RUNS FROM RAM (D-DISKWRITE, 2026-09-19)

§6.6w measured what main hands over, §6.6x what the disk side fetches. This is the
return direction, asked as two deliberately redundant questions:
**(a)** what does the disk ROM WRITE during the crossing, and **(b)** what has
CHANGED by the time main gets control back. `evidence/diskwrites_probe.py@3934b4f4d`.

🔴 **THEY ARE NOT THE SAME SET, AND THAT IS THE POINT.** A cell the disk side
writes and then restores appears in (a) and not in (b). A cell changed by a
writer in another region appears in (b) and not in (a). Reporting one alone would
silently pick a side.

| | `LOAD` | `SAVE` |
|---|---|---|
| (a) cells the DISK ROM wrote | **22** (22 writes — each cell exactly once) | **16** (16 writes) |
| (b) cells CHANGED across the crossing | **34** | **11** |
| in both | 13 | 9 |
| written by DISK, unchanged on return | 9 | 7 |
| changed, not written by DISK | 21 | 2 |

🔑 **AND IT RESOLVES THE BLOCK §6.6x DELIBERATELY LEFT UNNAMED.**
`$F568..$F574` was read 25 times during the crossing with contents identical
across verbs AND files, so §6.6x refused to call it the argument. It is an
**OUTPUT**: the disk side writes all 13 bytes, and across the crossing it goes
from stale (`".` …) to **`.S       BAS`** for `LOAD"S.BAS"` and **`.T       BAS`**
for `SAVE"T.BAS"`. It was read so often because it is written and then re-read.
🎯 **So the two 13-byte blocks are an input/output PAIR:** main supplies the name
at `$F864..$F870` (§6.6x, with `BC = $F871` one past it) and the disk side
publishes a resolved copy at `$F568..$F574`. Both are drive byte + 8.3 name + one
trailing byte.

🔴 **AND PART OF THE PROTOCOL EXECUTES FROM RAM.** The classifier reports three
writer regions inside the window — DISK, MAIN-P0 and **RAM** — and RAM is not
incidental: `$F5B3..$F5BD` (eleven of the twelve bytes of a THIRD copy of the
name, which reads `.S       BAS` on return) plus `$F5C2`, `$F5C4` and
`$F5CA..$F5CD` are written by code whose PC is in pages 2-3. The disk ROM itself
wrote only `$F5B2`, the byte before them. ⚠️ **What that RAM-resident code IS is
not measured and is not guessed here** — only that it is neither the disk ROM
page nor main ROM. It matters for step 9 because a faithful implementation may
need RAM-resident code of its own, and nothing in this project's design has
assumed that.

🟢 **THE INTERRUPT ACCOUNTS FOR THE REST, AND IT WAS PREDICTED.** `$FC9E` and
`$FCA2` change in BOTH verbs and are written only from MAIN page 0 — `$FC9E` is
the documented JIFFY timer, and §6.6x had already noted that main page-0 activity
during the window is explained by the 60 Hz handler living there. A prediction
made in the previous section, borne out here without being fitted to it.

🔴 **EIGHT CONTROLS, ALL GREEN — AND ONE OF THEM IS THE INSTRUMENT'S OWN
HONESTY.** 🆕 **K17: every cell whose content changed has a recorded writer —
zero orphans, in both verbs.** If a cell had changed with no writer logged, the
watchpoint would have a blind spot, half (a) would be incomplete, and every "the
disk side does not write this" reading would be unfounded. It is the control that
licenses the (a)-versus-(b) comparison at all. The others are carried from
D-DISKREAD: the watchpoint fires (327 k writes in the band), writes occur inside
(1267) and outside (326 k) the window, three distinct writer regions, SP outside
the band, the ceiling not reached, the quiet case empty, and **two runs of one
case agreeing in BOTH halves**.

⚠️ **SCOPE, as in §6.6x.** The SHARED work area `$F380..$FFFF` only. The disk
ROM's private RAM below `$F380` is excluded by design — internal state, not
interface.

🔴 **CLEAN ROOM.** RAM addresses, RAM contents and the slot-select state, at
breakpoints on RAM addresses in the published hook table. No ROM byte read, no
hook target followed, nothing single-stepped into ROM, nothing disassembled. PC
is never printed — only the region it falls in.

### 6.6z 🔑 THE RAM-RESIDENT CODE IS LOCATED, SIZED AND DATED — THE DISK ROM INSTALLS IT AT BOOT (D-RAMCODE, 2026-09-19)

§6.6y found that part of the crossing executes from RAM and deliberately did not
guess what it was. `evidence/ramcode_probe.py@75c35e018` locates it.

🎯 **AN EXECUTION DETECTOR, NOT A DATA-ACCESS ONE.** `openmsx-probing-toolbox.md`
§1 records that a `read_mem` watchpoint fires on the Z80 OPCODE FETCH as well as
on data reads, and that PC at that moment is the executing instruction. So
`wp_last_address == PC` selects FETCHES and rejects data reads. The earlier
probes recorded PC at data accesses, which only ever sampled instructions that
happened to touch the watched band; this samples execution itself.

🔴 **TWO CONTROLS WITH KNOWN ANSWERS ARE WHAT MAKE THE REST READABLE.** `$FE5D`
holds `F7` and every probe in this arc has watched it execute — it IS in the
executed set. `$F864..$F870` is the name block the disk side READS and never runs
(§6.6x) — it is ABSENT. One would catch a detector that misses fetches, the other
one that passes data reads. Plus: the quiet case executes nothing, two runs give
an identical set, and the ceiling was not reached.

🟢 **FIVE CLUSTERS OF RAM CODE, ALL BELOW `$F380`.**

| range | span | distinct | fetches | |
|---|---|---|---|---|
| `$F1D9..$F1E1` | 9 B | 5 | **582** | the hottest |
| `$F1F4` | 1 B | 1 | 2 | |
| `$F255..$F2A3` | **79 B** | 18 | 45 | the largest |
| `$F365..$F36B` | 7 B | 4 | 196 | |
| `$F38C..$F399` | 14 B | 10 | 520 | 🔑 matches the stub `evidence/cf_trace.py@3934b4f4d` found empirically and labelled CLPRIM |

Plus execution inside the published hook table itself, which is expected and is
its own confirmation: `$FD9A..$FDA3` (the interrupt pair), `$FE5D` once, and
`$FFCF..$FFD4`. ⚠️ Clusters bridge gaps of up to 16 B — operands are fetched as
data and a `jr` skips forward, so a strict run would shatter one routine into
fragments. The spans are therefore an upper bound on extent, not a measured
routine size.

🔑 **AND THIS IS WHY THE EARLIER PROBES COULD NOT SEE IT.** §6.6x and §6.6y watch
`$F380..$FFFF`. Every one of these clusters is BELOW that. They reported a writer
whose region was RAM and could not say where it lived, because the region was all
they sampled.

🔴 **WHO INSTALLS THE 79-BYTE BLOCK, AND WHEN.** Watching writes to
`$F255..$F2A3` from reset:

| writer | writes | first | last |
|---|---|---|---|
| MAIN-P0 | 158 | t=0.3723 | t=0.3737 |
| MAIN-P1 | 3 | t=1.1911 | t=1.1924 |
| **DISK** | **158** | **t=3.7983** | **t=3.8034** |

79 distinct cells in ONE contiguous run, and 158 = 2 × 79 — each side writes the
whole block twice. 🎯 **The crossing itself is at t=164.0254 and the LAST write to
the range is at t=3.8034 — 160 emulated seconds earlier.** So the block is
installed once, during boot, and is **not** rebuilt per call. That timing is
measured rather than inferred: the probe logs the crossing's own timestamp
precisely so "t=3.8 looks like boot" did not have to be an assumption.

➡️ **WHAT THIS OBLIGES STEP 9 TO.** The reference's disk ROM writes **79 bytes of
RAM-resident code at boot**, and code in that block runs during a file operation.
No design in this project has assumed RAM-resident code at all. It is not a large
number, but it is a NEW KIND of cost — RAM, not ROM — and `wall-assertion-check`
covers ROM only, so nothing would have caught its absence.

⚠️ **WHAT IS NOT MEASURED.** The other four clusters' installers and install
times; whether any of the five is shared with non-disk BIOS function; and what
any of this code DOES.

🔴 **CLEAN ROOM, AND THE LINE IS TIGHTER HERE THAN ANYWHERE ELSE IN THIS ARC.**
Code sitting in RAM is reference ROM content that has merely been RELOCATED, so
reading its bytes would be reading the reference. This section reports an address
RANGE, a SIZE, the REGION of each writer and the emulated TIME. Not one byte of
that code was read, disassembled or single-stepped.

### 6.6aa 🔴 THE OPEN QUESTION WAS AN ARTEFACT OF MY OWN PRINT ORDER (D-SLOTSW, 2026-09-19)

§6.6v left one thing open and §6.6x/§6.6y carried it forward: *"`$FE76` is entered
with `MAIN-P1` on top of stack BETWEEN `$FE5D`'s entry and its exit"*, with two
candidate explanations — a return into main by a non-public route, or a `jp` so
the top-of-stack is a caller's caller. **Neither is needed. `$FE76` is not inside
the window at all.**

🔴 **WHERE THE CLAIM CAME FROM.** `evidence/crossabi_probe.py@75c35e018` printed its
events as `ins + outs` — every ENTRY before every EXIT, whatever the machine
actually did. I read a control-flow ordering out of a list I had myself
concatenated by category. The probe never measured that ordering and never
claimed to.

🟢 **WHAT A TIMESTAMPED RUN SHOWS.** `evidence/slotswitch_probe.py@75c35e018` logs in
true time order: the crossing opens, the crossing shuts, and **`$FE76` is entered
at t=165.1181 with the window already SHUT**, page 1 selected to MAIN. An
ordinary main-side step after the crossing returns — nothing to explain.

🔑 **AND AN INDEPENDENT INSTRUMENT AGREES.** Watching writes to port `$A8`
inside the window, the page-1 selection changes exactly three times:
**`0-0` → `3-1` → `0-0`** — MAIN, then the DISK ROM, then MAIN again. **Zero
`DISK → elsewhere → DISK` excursions.** The disk ROM is paged in once, stays for
the whole crossing, and is paged out at the end. Nothing hands control to main
ROM page 1 mid-crossing, by any route, public or not.
The `$A8` writers inside the window are MAIN-P0 (208) and RAM (104) — the
interrupt handler and the inter-slot trampolines, both of which switch slots and
restore them, which is why they do not register as excursions.

🔴 **FOUR CONTROLS, INCLUDING A KNOWN-ANSWER PAIR.** At the crossing's entry
page 1 must read MAIN — §6.6v measured main page 1 as the caller — and it does;
page 1 must be selected to the disk ROM somewhere inside the window, because
§6.6u measured the disk ROM running the sector loop there — and it is. One arm
would catch a decode that is wrong in each direction. The quiet case records
nothing, and two runs give an identical sequence.
⚠️ The first run failed the MAIN arm because openMSX renders a NON-EXPANDED
slot's secondary as the literal `X` and the readout said `0-X`. The control was
right and the formatter was wrong — a fact already recorded once in this arc and
re-broken here.

⚠️ **WHAT THIS DOES NOT SAY.** `$A8` traffic proves which ROM is VISIBLE, not who
is executing; an inter-slot trampoline switches slots too. The verdict is stated
in terms of page-1 visibility, which is what was measured.

➡️ **SO §6.6v'S OPEN ITEM IS CLOSED AND THE ANSWER IS "NO HAND-BACK".** The
crossing is one handover, control stays on the disk side for its whole duration,
and `$FE76` is a main-side step that follows it. §6.6u's "no disk→main crossing at
either public inter-slot entry" needed no widening after all — but it stays
scoped as written, because visibility and execution are different claims.

### 6.6ab 🔑 `DE` IS THE MSX OPEN-MODE CODE, AND `$0080` BELONGS TO EXACTLY ONE VERB (D-MODECODE, 2026-09-19)

§8.9 left open why `SAVE` passes `$0080` where `OPEN…FOR OUTPUT` passes `$0002` —
two writes, two codes. Ten verbs through `evidence/crossabi_probe.py@75c35e018` settle the
first half and sharpen the second.

🔴 **A PREDICTION WAS STATED BEFORE THE RUN AND SCORED 1 OF 3.** §8 had already
shown that FORMAT is carried by WHICH CELL is entered (`$FE76`, the binary-format
program path), so the prediction was that `DE` is a mode code and ASCII-ness is
carried elsewhere:

| case | predicted | measured | |
|---|---|---|---|
| `OPEN…FOR APPEND` | `$0008` | **`$0008`** | ✅ hit |
| `BSAVE` | `$0080` | **`$0002`** | ❌ miss |
| `SAVE"…",A` | `$0080` | **`$0002`** | ❌ miss |

🟢 **THE HIT COMPLETES A SET.** Adding random access (`OPEN "f" AS #n`, which has
no `FOR` clause) gives **all four classic MSX open-mode codes**, measured:

| `DE` | mode | verbs that pass it |
|---|---|---|
| `$0001` | INPUT | `LOAD`, `MERGE`, `BLOAD`, `OPEN…FOR INPUT` |
| `$0002` | OUTPUT | `OPEN…FOR OUTPUT`, **`BSAVE`**, **`SAVE"…",A`** |
| `$0004` | RANDOM | `OPEN "f" AS #n` |
| `$0008` | APPEND | `OPEN…FOR APPEND` |
| `$0080` | — | **tokenised `SAVE`, and nothing else** |

🔴 **AND THE MISSES ARE WHAT PRODUCED THE RIGHT MODEL, AGAIN.** `$0080` is NOT
"a write" — three other writes use `$0002`. It is NOT "binary" — `BSAVE` writes a
binary image through plain OUTPUT. It is NOT "not-ASCII" in any general sense —
`BLOAD` reads binary through plain INPUT. Among ten operations it is used by
**exactly one**: the tokenised program `SAVE`. Bit 7, disjoint from the low mode
bits, for the single operation that does not open an ordinary channel.
⚠️ **WHAT `$0080` MEANS IS NOT DETERMINED BY THESE TEN POINTS** and is not named
here. What IS determined is the shape: a four-value mode code plus one out-of-band
value, and the out-of-band one is the tokenised save.

🟢 **TWO MORE REGISTERS FIRM UP ON THE WIDER SET.** `HL` partitions cleanly and
now across ten verbs rather than six: **`$DC65` for every program verb**
(`LOAD`/`MERGE`/`SAVE`/`SAVE,A`/`BLOAD`/`BSAVE`) and **`$DD6E` for every `OPEN`
channel** (INPUT/OUTPUT/APPEND/RANDOM). And `BC` is identified for one verb by
correspondence with an input I chose: for `BSAVE"X.BIN",&HD000,&HD00F` it reads
**`$D000`** — the start address as typed. For the name-taking program verbs it is
`$F871`, one past the name block (§6.6x). `AF` remains invariant across every
verb; `IX` is still uninterpreted.

🔴 **AND ONE CASE FAILED FIRST, WHICH IS WHY THE PROBE NOW SHOWS ITS SCREEN.**
`OPEN…FOR APPEND` on a file that does not exist is an error, and the erroring run
reported `$FE5D` entered and never returning through the cell — **exactly the
signature of a genuine one-way handover** (§6.6v's `$FE76`). Seeding `Z2.DAT` onto
the image made it pair, which confirms the cause by construction. The probe now
prints enough of each case's screen that a failure is visible rather than
inferred, and flags any case whose screen contains an error word. Without that,
a failed case contributes a register row that looks exactly like data.

### 6.6ac 🔑 FOUR OF THE FIVE RAM CLUSTERS ARE THE DISK ROM'S; THE FIFTH IS THE BIOS'S (D-RAMCODE round 2, 2026-09-19)

§6.6z traced the installer of the 79-byte block and left the other four
unmeasured (§8.9). `evidence/ramcode_probe.py@75c35e018` phase 2 now watches **all five
ranges under ONE boot** — so the install times are directly comparable rather than
read off five timelines that only happen to start alike — and the run is repeated.

| cluster | span | writers, in time order | disk-installed? |
|---|---|---|---|
| `$F1D9..$F1E1` | 9 B | MAIN-P0 ×18 @0.380 · **DISK ×18** @3.797–6.911 | ✅ |
| `$F1F4` | 1 B | MAIN-P0 ×2 @0.380 · **DISK ×2** @3.797–6.911 | ✅ |
| `$F255..$F2A3` | **79 B** | MAIN-P0 ×158 @0.372 · MAIN-P1 ×3 @1.191 · **DISK ×158** @3.798 | ✅ |
| `$F365..$F36B` | 7 B | MAIN-P0 ×14 @0.368 · **DISK ×20** @3.802–14.003 | ✅ |
| `$F38C..$F399` | 14 B | MAIN-P0 ×42 @0.368–0.619 · MAIN-P1 ×14 @1.189 | ❌ **no DISK writer at all** |

🔑 **AND THE ONE THE DISK ROM DOES NOT WRITE IS EXACTLY THE ONE INDEPENDENTLY
IDENTIFIED AS BIOS INFRASTRUCTURE.** §6.6z noted that `$F38C..$F399` matches the
stub `evidence/cf_trace.py@3934b4f4d` located empirically and labelled CLPRIM — the
inter-slot call primitive. Two measurements that knew nothing of each other agree:
one found the range by matching an old probe's note, the other found it by being
the only cluster with no disk-side writer.

➡️ **SO THE DISK ROM'S RAM OBLIGATION IS FOUR CLUSTERS AND ~96 B OF SPAN**
(9 + 1 + 79 + 7), not the ~110 B across five that §6.6z's list implied. The 14-byte
inter-slot stub is the BIOS's and a faithful `disk.rom` inherits nothing for it.

🟢 **EVERY CLUSTER IS INSTALLED BEFORE THE CROSSING AND NONE IS REBUILT PER
CALL.** The crossing is at t=164.0254; the latest write to any cluster is
t=14.0034. ⚠️ Two clusters are written more than once during boot — `$F1D9` and
`$F1F4` up to t≈6.91, `$F365` up to t≈14.00 — so "installed at INIT" is too
narrow: the disk side touches them again later in the boot sequence. What is
measured is that all of it precedes the first file operation by a wide margin.

🔴 **CONTROLS.** Two runs agree on every cluster's writers and counts. A
per-cluster POSITIVE arm refuses to read an unwritten range as "never installed"
— it would be a watchpoint that did not fire, and these must not print the same
way (silence is not evidence). The crossing's own timestamp is logged, so
"before the crossing" is a comparison and not an assumption about when typing
starts.

🔴 **CLEAN ROOM.** Ranges, sizes, writer regions and emulated times only. Not
one byte of any cluster was read, disassembled or single-stepped — code sitting in
RAM is relocated reference content, and reading it would be reading the reference.

### 6.6ad 🔑 `IX` IS A VERB-FAMILY SELECTOR, AND IT QUALIFIES §8.2 (D-IXFAM, 2026-09-20)

`IX` was the last unnamed item in §8.9. It had printed `differs` in every case,
which says only that its value sits in page 0 or 1. **"Differs across the set" was
the wrong question.** Grouping the ten verbs by EQUAL VALUE — which prints no
address and is therefore safe for a page-1 register — asks the decisive one.

🟢 **`IX` TAKES EXACTLY THREE VALUES, ALL IN PAGE 1, AND THEY PARTITION THE VERBS
BY FAMILY:**

| class | verbs |
|---|---|
| BASIC-program file | `LOAD`, `MERGE`, `SAVE`, `SAVE"…",A` |
| `OPEN` channel | `OPEN…INPUT` / `OUTPUT` / `APPEND` / `RANDOM` |
| binary image | `BLOAD`, `BSAVE` |

Invariant across files (the four-load arm already showed that), identical across
two runs, and page 1 at that instant is MAIN (§6.6aa measured the page-1 selection
as `0-0` at the crossing's entry). **So `IX` is a main-ROM page-1 pointer chosen by
verb family.** ⚠️ What it points AT is inside the reference's ROM and was not
read; "a per-family vector" is the obvious reading and is NOT asserted here.

🔴 **AND THIS QUALIFIES §8.2's "THERE IS NO VERB SELECTOR".** That sentence rests
on `LOAD`, `MERGE` and `BLOAD` arriving with the same cell, the same `DE` and the
same `HL` — all three still true. But two registers DO separate `BLOAD` from
`LOAD`/`MERGE`:

| register | classes over the ten verbs | separates `BLOAD`? |
|---|---|---|
| `HL` | 2 — program-file vs channel | ❌ shares with `LOAD`/`MERGE` |
| `DE` | 5 — the open-mode codes (§6.6ab) | ❌ shares (`$0001`) |
| **`IX`** | **3 — by family** | ✅ binary image is its own class |
| **`BC`** | **4** | ✅ `$0000` for `BLOAD`, the start address for `BSAVE` |

➡️ **The precise statement is narrower and stronger than §8.2's:** **no measured
register separates `LOAD` from `MERGE`** — they are identical in `AF`, `BC`, `DE`,
`HL`, `IX` and `IY`. `BLOAD` is NOT in that position; it is separated by family in
`IX` and individually in `BC`. What the crossing lacks is a verb code, not all
discrimination.

🔑 **AND THE THREE REGISTERS AGREE ON ONE STRUCTURE, AT THREE RESOLUTIONS.** `HL`
splits program-file from channel (which buffer); `IX` splits program-file from
channel from binary image (which family); `BC` splits the same way and then
separates the binary pair, carrying `BSAVE`'s start address as typed (§6.6ab).
Three registers, one nested partition, measured independently.

⚠️ **`IY` STAYS UNNAMED.** It groups `{BLOAD, every OPEN}` against
`{LOAD, MERGE, SAVE, SAVE,A}` with `BSAVE` alone — a third partition that matches
neither of the others and that nothing in these ten points explains.

🔴 **CLEAN ROOM.** The partition is printed as verb groupings and page numbers.
No page-0 or page-1 address was printed, no target was followed, nothing was read
from ROM. That is what made a page-1 register reportable at all.

✅ **§8.9 IS NOW EMPTY** and the measurement arc is complete.

### 6.6ae 🔑 A SECOND VENDOR: §8 IS THE MSX STANDARD, NOT A NATIONAL QUIRK (D-2VENDOR, 2026-09-20)

Everything in `expansion-protocol.md` §8 was measured on ONE disk ROM — the
National CF-3300 — and §6.7's ruling commits us to copying it. Joost supplied the
**Philips NMS 1200** ROM (*"2DD Micro Floppydisk Drive"*, 720K like our media),
which runs on a stock **VG-8020**: a real machine combination, and a genuinely
independent implementation. The same probes, the same cases and the same readers
were pointed at it.

🔴 **A PREDICTION WAS STATED BEFORE THE RUNS AND SCORED 2 OF 4.**

| prediction | measured | |
|---|---|---|
| the crossing cell matches | `$FE5D`, claimed, 1 in / 1 out on both | ✅ |
| the open-mode codes match | byte-identical, every verb | ✅ |
| the claimed-cell COUNT differs | **identical: 35 of 118, the SAME cells** | ❌ |
| the RAM-cluster ADDRESSES differ | **identical addresses and spans** | ❌ |

🎯 **Both misses run the same way: I underestimated how standardised this is.**

🟢 **WHAT IS IDENTICAL, VENDOR TO VENDOR.** The claimed set — 35 cells, National
only: none, Philips only: none. The crossing at `$FE5D`, pairing entry with exit
in all thirteen cases. `DE`'s open-mode codes (`$0001`/`$0002`/`$0004`/`$0008`
and `$0080` for tokenised `SAVE` alone). `BC`'s four-class partition including
`$F871` one past the name block and `BSAVE`'s start address. `IX`'s three-class
family partition, `IY`'s. And the five RAM-code clusters, at the same addresses
with the same spans.

🔴 **WHAT DIFFERS — EXACTLY ONE THING, AND IT MATTERS FOR IMPLEMENTATION.** `HL`,
the file buffer, reads `$DC65`/`$DD6E` on the National and **`$DC67`/`$DD70` on
the Philips** — a constant **+2**, with the same two-class partition either side.
⚠️ **So those addresses are per-machine, not constants, and §8.2 stated them as if
they were.** A faithful implementation must take the buffer pointer from `HL`
rather than hardcode a value; that is now corrected in §8.2.

⚠️ **TWO READINGS OF THE SAMENESS, AND THIS MEASUREMENT CHOOSES NEITHER.** Two
independent vendors putting RAM code at identical addresses is consistent with
the MSX standard fixing that layout, and equally with both deriving from one
Microsoft/ASCII reference implementation. For our purposes the consequence is the
same — it is the standard behaviour rather than one maker's choice — and the cause
is not measured.

➡️ **WHAT IT CHANGES FOR THE RULING.** *"We do as the reference does"* is on much
firmer ground: **the reference** turns out to mean MSX, not National. And §6.7's
row 8 gets heavier rather than lighter — RAM-resident code at those addresses is
not a CF-3300 implementation detail we could decline to copy; two independent
disk ROMs do the same thing in the same place.

🔴 **CONTROLS ON A VENDOR NEVER MEASURED BEFORE.** There is no honest a-priori
answer for an unmeasured machine, so the census carries a **structural two-sided
check** — a reader stuck on `F7` claims every slot, one stuck on `C9` claims none,
and both produce a plausible table. `$FFA7` (HPHYD) is the one cell §2 lets us
demand in advance. The execution detector kept its known-answer pair (`$FE5D`
must appear, the read-only name block must not), both green on the new machine,
and two runs give an identical executed set.
⚠️ One arm was found INERT and is labelled as such rather than counted: the
"no slots read" check is subsumed by "nothing is claimed" for verdict purposes,
and a mutation deleting it stays green. It is kept for its message only.

🔴 **CLEAN ROOM.** Claim states (§2: slot and idiom), registers, work-area RAM,
ranges and regions. No ROM byte read on either machine, no target followed,
nothing disassembled, and not one byte of the RAM-resident code read on either.

### 6.6af 🟢 THE 18th-HOOK OBSTACLE IS DISSOLVED — THE ROW IS A PHASE METRIC AND ITS GREEN WAS LUCK (D-REARMSENS, 2026-09-20)

§6.6t parked a correlation with no mechanism and said exactly what to do about
it: *"doubt `E_rearm_under_held_key_refires` before doubting the hardware …
establish what makes IT move before attributing anything to hook installation."*
That was done. **Every arm below runs the SHIPPED ROM — no hook is installed, no
byte of `hook_tab` changes, nothing is rebuilt.**
([`evidence/rearmsens_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rearmsens_probe.py))

🎯 **THE ROW READS RED ON THE UNMODIFIED BUILD AT 15 OF 20 TIMING
CONFIGURATIONS.** Shift the instant the key goes down, or shift the emulator's
boot delay, by a few milliseconds — nothing else — and the count collapses:

| knob (ROM untouched) | values |
|---|---|
| key-down at 0.300 … 0.340 s, 5 ms steps | **3**, 1, 2, 2, 1, 1, 1, 2, 1 |
| key-down at 0.34 / 0.38 / 0.42 / 0.46 s | 1, 1, 2, 1 |
| boot delay 6.000 … 6.040 s, 5 ms steps (press schedule untouched) | **3**, 1, 1, 1, 1, 1, 1, 1, 1 |

**Only the gate's own configuration is green.** The boot-offset arm is the
sharpest: of nine offsets spanning 40 ms, `boot=6.0` — the value
`basic_probe_stop_trap.run` defaults to — is the only one that scores above the
threshold, and every other offset reads 1.

🔴 **AND IT IS NOT A FLAKE, WHICH MATTERS AS MUCH.** Six identical runs at the
gate's own schedule all read 3; three runs with the row's literal 200 s hold all
read 3; every phase point read the same value on repeat. The metric is perfectly
DETERMINISTIC and pinned to the schedule — so §6.6t's nine builds were measuring
something real, just not hooks. The correlation and the determinism were never in
conflict.

🟢 **THE CONTROLS, AND THE REFERENCE IS THE ONE THAT SETTLES IT.** The same fine
sweep on the VG-8020 reads **122, 122, 122, 122, 122, 122, 122, 122, 121** — a
±1 wobble on 122, 0.8 %. So the instrument reads a large, phase-STABLE number
where one exists, and the fragility is zerobas's, not the probe's. The negative
control (same program, trap disarmed) reads 0 twice while still gating
`ran`/`done`, so the counter can produce a zero.

➡️ **SO THE OBSTACLE TO STEP 9 IS REMOVED — BY DISQUALIFICATION, NOT BY
EXPLANATION.** What an 18th installed hook does to the machine's sub-frame phase
is still not established, and this section does not guess at it. ⚠️ **§6.6ag
narrows it the same day:** installed and swept, the two builds read IDENTICALLY
at 8 of 9 key-down phases and differ only at the gate's own — so the effect is
confined to a knife-edge point, not spread across the phase space. It does not have
to: a row whose green depends on one schedule value, and which the unmodified ROM
fails at three quarters of nearby ones, cannot carry the claim *"our disk ROM
cannot install an 18th hook."* **That claim is withdrawn.** §6.6t's evidence —
identical hook-entry counts, identical interrupt totals, identical work, reds and
greens independent of which cells — always fitted "the measurement moved" better
than "the Z80 did"; it now has the direct demonstration it lacked.

🔴 **AND DOUBTING THE ROW FOUND SOMETHING WORSE THAN A FRAGILE GATE: A REAL
DIVERGENCE IT HAS BEEN HIDING.** The row asserts a PROPERTY — *flag ≥ 2*, i.e.
"a handler that re-arms itself under a held key fires again **at all**". At every
timing configuration but a handful, zerobas answers **1**: it fires once and
never again, while the reference fires 122 at every phase. **zerobas does not
implement the property the row exists to pin**, and the row has been green since
it was written because its fixed schedule happens to land on a phase worth two
extra fires. The count does not scale with how long the program runs either
(`FOR I=1TO` 1500 / 3000 / 6000 / 12000 → 2, 2, 3, 3), which is what an
edge-latched model predicts and a per-scan model does not — consistent with
zerobas latching Ctrl-STOP into PENDING (the T2 STRIG model adopted when
STOPGRACE was removed) against the reference re-latching on every keyboard scan.
Filed as its own TODO item; it is a BASIC-fidelity defect, not a disk one, and it
must not be "fixed" by loosening the threshold.

⚠️ **WHAT THIS DOES NOT LICENSE.** The gate is still GREEN and is left untouched
here: rewriting it is a design step (what should it assert, given the property is
absent?) and belongs with the divergence, not with this measurement. Until then,
**no step-9 work may cite `E_rearm_under_held_key_refires` as evidence in either
direction** — neither as an obstacle nor as a clearance.

### 6.6ag 🔬 THE 18th HOOK WAS INSTALLED AND RUN AGAINST A FULL BATTERY — ONE ROW, ONE POINT (D-REARMSENS round 2, 2026-09-20)

§6.6af withdrew the obstacle by disqualifying the row. The obvious next question
is whether that licenses the install, so the install was done: `dw H_FOPEN,
hk_dpload` back in `hook_tab`, the 16 D-DPLMOVE lines deleted from
`tools/deadcode-allow.txt`, a clean build, and `make gates-full`. **It is
reverted again — but for a different reason, and the difference is the finding.**

🟢 **THE DEAD-CODE CANARY WORKED EXACTLY AS ITS OWN NOTE PROMISED.** Those 16
entries each said *"DELETE THESE LINES when the hook lands: the gate will then
report them as no-longer-dead, which is the canary working."* With the row in,
**15 of the 16 went live** and exactly **one** stayed dead — `fat_io_open`, and
for a reason that was already written one line above it: `hk_dpload` calls
`fat_mount` and `fat_io_find` SEPARATELY, because their two carries are what tell
`file not found` from a mount/I-O fault (D-BLNF), which is the whole reason
`fatio-body.inc` carries the zero-byte `fat_io_find` label. The combined entry
`fat_io_open` is main's. That one entry is now allowlisted with the HONEST
reason instead of the retracted §6.6p one.

🔬 **THE BATTERY: 129/132, AND ONLY ONE RED IS REAL.**

| red | what it is |
|---|---|
| `stop-trap-acceptance` | the predicted casualty — `E_rearm_under_held_key_refires` |
| `selftest-check` | `tier_table.py --selftest` |
| `tiers-md-check` | `tier_table.py` |

The last two are ONE cause and it is bookkeeping, not behaviour: a ROM change
invalidates the knife pin, and `tier_table.py` **refuses** until
`kwknife.py --all` and `--allfn` are re-run — it names the old and new ROM hashes
and says so. Everything else — all 89 emulator targets, `diskbasic`, `bdos`,
`fat-*`, `nodisk` — passed with an 18th hook installed.

🎯 **AND THE SYMMETRIC MEASUREMENT IS SHARPER THAN §6.6af's, SO IT NARROWS IT.**
The same 5 ms key-down sweep, run against BOTH builds:

| key-down | 17 hooks | 18 hooks |
|---|---|---|
| 0.300 s | **3** | **1** |
| 0.305 | 1 | 1 |
| 0.310 | 2 | 2 |
| 0.315 | 2 | 2 |
| 0.320 / 0.325 / 0.330 | 1 | 1 |
| 0.335 | 2 | 2 |
| 0.340 | 1 | 1 |

**The profiles are identical at 8 of the 9 points.** They differ at exactly one —
`0.300`, which is the schedule the gate uses. The boot-offset sweep says the same
thing from the other side: the 18-hook build reads 1 at all nine offsets
including `6.000`, where the 17-hook build reads 3 and 1 everywhere else.

➡️ **SO THE PICTURE IS NOT "THE PHASE SHIFTED" — IT IS "THE GATE SITS ON A
SPIKE".** `0.300` is a singular point where the 17-hook build produces two extra
fires its own neighbours do not; an 18th hook flattens that one point and changes
nothing else anywhere measured. §6.6af's conclusion stands and is strengthened —
the row cannot carry a claim about hooks — but its open question is now narrowed:
whatever the 18th hook perturbs, its effect is confined to a knife-edge, not
spread across the phase space. **Note also that the 18-hook build still PASSES
the row at three of nine phases (0.310, 0.315, 0.335).** There is no build here
that is robustly green and none that is robustly red.

🔴 **WHICH IS WHY THE ROW IS NOW THE BLOCKER, AND IT IS ORDINARY WORK.** It has
no robust green to return to, on either build, because the property it asserts is
not implemented: zerobas answers **1** — it does not re-fire under a held key at
all — where the reference answers 122 at every phase. Fix that divergence and the
row stops balancing on a spike; then the `hook_tab` row goes back in as the
one-line change it is. **The obstacle to step 9 is no longer a mystery about
hooks; it is a known defect in the STOP trap with a measured oracle.**

⚠️ **THE COST OF THE ROW, FOR WHOEVER LANDS IT:** 4 B of `hook_tab` and the
5-byte RAM stub `install_hook` writes. Measured with the row installed on
2026-09-20, `disk.rom` had **8113 B** free in 29 runs — re-run
`make basic-reloc`, never quote that figure.

### 6.6ah 🟢 THE LAST OBSTACLE TO STEP 9 IS FIXED (D-STOPRELATCH, 2026-09-20)

§6.6ag left step 9 waiting on one thing: `stop-trap-acceptance`'s
`E_rearm_under_held_key_refires` had no robust green on EITHER build, because
the property it asserts was not implemented. It is implemented now.

🔴 **THE REFERENCE'S RULE WAS NOT WHAT THE SPEC SAID.**
`docs/archive/spec-traps-t1-stop-reslice.md` attributed its 122 fires to the handler's
`STOP OFF:STOP ON` re-arm. Measured across three programs and three key-down
phases, **the re-arm is irrelevant** — a handler that only increments a byte and
`RETURN`s re-fires **121** times. The rule is: while the entry is `ON` and the
key is down, the trap fires once per frame (the INTFLG model), and the handler's
own time cost reduces the count, which is what separates per-frame from
per-statement.

🟢 **THE FIX IS 12 B IN `event_poll`** — release the STOP entry's edge shadow
once per frame, **when the state is exactly `ON`**, which excludes `SERVICING`
and so leaves every D-STOPEDGE case untouched by construction. Full reasoning in
the traps spec; main page 1 went 55 B → 43 B free (measured 2026-09-20, re-run
`make basic-reloc`).

🎯 **AND THE GATE STOPPED BALANCING ON A SPIKE.** Case E was red at 15 of 20
timing configurations and green only at the schedule the harness defaults to
(§6.6af). It is now **green at 20 of 20** — every phase in a 5 ms sweep and every
boot offset — with a 127× margin. That is the difference between fixing a metric
and loosening one, and it is why §6.6af's ⛔ against a threshold tweak mattered.

➡️ **SO STEP 9 IS UNBLOCKED, AND THE NEXT MOVE IS MECHANICAL:** restore
`dw H_FOPEN, hk_dpload` in `hook_tab`, delete the 16 D-DPLMOVE lines from
`tools/deadcode-allow.txt` (15 go live; re-add `fat_io_open` with the D-BLNF
reason), re-run the knives, and run the battery. §6.6ag measured every part of
that except the row it was waiting on.

### 6.6ai 🟢 STEP 9's HOOK IS INSTALLED — `$FE5D` IS CLAIMED (2026-09-20)

`dw H_FOPEN, hk_dpload` is in `hook_tab`. Nine months of this section's
numbering were spent on three explanations for why it could not be, each
retracted by the next:

| § | the claimed obstacle | how it ended |
|---|---|---|
| 6.6p | the CELL — `$FE5D` is `H.NULO`, a file-buffer-0 subsystem cell | retracted by §6.6t: two other cells fail identically, one of them entered by no verb at all |
| 6.6t | the hook COUNT — *"our disk ROM cannot install an 18th"* | withdrawn by §6.6af: the row carrying it reads RED on the UNMODIFIED ROM at 15 of 20 timing configurations |
| 6.6af/ag | the ROW had no robust green on either build | **real**, and fixed by §6.6ah — a held Ctrl-STOP now re-fires, and the row is green at 20 of 20 with a 127× margin |

🟢 **THE DEAD-CODE CANARY CLOSED THE LOOP.** The 16 D-DPLMOVE entries in
`tools/deadcode-allow.txt` each said *"delete these lines when the hook lands."*
They are deleted: **15 went live**, and the one that did not — `fat_io_open` —
is allowlisted with its own reason, the same one the `sub` entry above it
already carried (`hk_dpload` calls `fat_mount` and `fat_io_find` separately, so
the two carries can tell `file not found` from a mount/I-O fault — D-BLNF).
§6.6ag predicted exactly this split and it reproduced.

⚠️ **MAIN DOES NOT CALL IT YET, AND THAT IS A DELIBERATE INTERMEDIATE STATE.**
The main-ROM side — write `FOPEN_SEL`, call the cell, decode `DISKOP_STATUS` —
is the next slice. Until then the row is inert on this machine: nothing enters
`$FE5D` (C-BIOS defines the name and never references it), so `LOAD` behaves
exactly as before. **It is safe even if something does enter it**, because
`FOPEN_SEL_LOAD` is `$4C`, outside `DISKOP_SEL_*`'s whole 0..7 range — an
arriving call with the cell merely idle takes `hk_dpload`'s `ret nz` and answers
`CF=0`, *not mine*, without touching the drive. That is §6.6p's own footnote,
and it is what makes landing the row ahead of its caller a safe step rather than
a half-wired one.

🔬 **RE-PINNED, AND THE PIN SAYS THE CHANGE IS LOCAL.** A ROM change invalidates
the knife pin, so `kwknife.py --all` and `--allfn` were re-run. The diff is the
fingerprint and the timestamp — **all 2500+ rows byte-identical**, twice in one
day (§6.6ah's main-ROM change too). Neither moved any keyword's connectedness.

> 🔴 **ITS REMEDY IS REFUTED BY §6.6ak, THREE HOURS LATER AND ON THE SAME DAY.**
> The section below proposes aliasing `disk.rom`'s FAT buffers onto main's
> `FSECTOR_BUF`/`FWBUF`. **Do not do that.** Main's two FAT buffers are already
> occupied by `disk.rom`'s OWN critical state — the inter-slot register save
> set, `CALSLT_HL`, `P1_DEST`, the `RDBLK_*` block and the 20-byte `DRV_TRAMP`
> trampoline. A 512 B sector buffer sited there would overwrite the machinery
> the crossing itself runs on. The HAZARD and the refutation of §6.6q's private
> buffer both stand; only the proposed fix is withdrawn. Read §6.6ak.

### 6.6aj 🔑 §6.6q's BUFFER HAZARD IS PRICED — AND THE EXPENSIVE REMEDY IT ASSUMED IS NOT NEEDED (D-FATBUFALIAS, 2026-09-20)

§6.6ai landed the hook; **the main-ROM side cannot be wired to it until this is
closed.** §6.6q named the hazard and called the fix *"a measurement nobody has
taken"*. Taken here.

🔴 **THE HAZARD, RESTATED PRECISELY.** `hk_dpload` resolves `fat_io_getbyte`
LOCALLY — that is the whole point of §6.2c — so it fills `disk.rom`'s
`FAT_DBUF`, which that ROM binds to `SECTOR_BUF $E2A0..$E49F`. Main has live
cells inside that window (`SH_START $E375`, `SH_ERR $E37E`, `MIDS_DEST $E3E6`,
`GFX_PXL $E3ED`, `GFX_CS_M2 $E3F6`, `GFX_SSIZE $E41B`, plus the string heap and
temp pool). `LOAD` clears variables, so a trampled heap may hide — but nothing
resets the GRAPHICS cells, so `SCREEN 2` then `LOAD"X.BAS"` is observable.

🔴 **THE REMEDY §6.6q ASSUMED IS NOT AFFORDABLE.** It suggested a PRIVATE buffer
— *"`disk.rom` had free space at the last reading, so a private buffer may
simply be affordable"* — which conflates ROM free space with RAM. Walked with
`tools/ram_map.py` on 2026-09-20, main's `$E000..$F380` window has
**no 512 B contiguous unattributed run at all**: the largest two are **192 B**
(`$E900..$E9C0` and `$E700..$E7C0`), then 102, 96, 50, 48, 36, 28. ⚠️ And those
are UPPER bounds — the sweep's own caveat is that a cell addressed only as an
offset in code carries no `equ` and is invisible to it. A private 512 B data
buffer plus a private 512 B metadata buffer is out of the question.

🟢 **AND THE CHEAP REMEDY IS SITTING THERE ALREADY: ALIAS MAIN'S OWN FAT PAIR.**
Main declares exactly the pair `disk.rom` needs, and binds the shared body's
names to them:

| | main (`basic/sysvars.inc`) | `disk.rom` (`disk/equates.inc`) |
|---|---|---|
| data / sector | `FSECTOR_BUF $E5C0..$E7BF` | `SECTOR_BUF $E2A0..$E49F` |
| FAT / dir metadata | `FWBUF $E7C0..$E9BF` | `WBUF $E560..$E75F` |

**Main's pair is idle by construction whenever `disk.rom`'s engine runs.** Under
MSX-DOS the interpreter is not live at all; through `hk_dpload` main has handed
over and its own engine is not running, and that body takes NO call-backs
(§6.6h, re-asserted at `FOPEN_SEL`). It is the same argument the tree already
accepts for `CAL_BUF2 $E800`, which lives *inside* `FWBUF` because *"a cassette
ASCII load does no disk I/O, so FWBUF is as dead as it gets"*. Aliasing onto
main's FAT pair swaps an overlap with LIVE graphics and string state for an
overlap with two buffers that are dead by the same reasoning.

🎯 **WHICH RETIRES A COST `disk/equates.inc` HAD BUDGETED FOR EXACTLY THIS STEP.**
That file says a RUNTIME POINTER *"becomes necessary only when `disk.rom`'s
engine serves both BDOS **and** Disk BASIC — two contexts inside ONE assembly,
**which an equate cannot express**. That is steps 9-12"*. Measured, the premise
fails: the two contexts do not need DIFFERENT buffers, because neither ever runs
while the other's owner is live. One pair serves both, and an equate expresses
it. **`DBUF_PTR`/`MBUF_PTR` need not come back.** The saving is not
hypothetical: the shared bodies spell their buffers at ASSEMBLY time in **42
`FAT_DBUF` and 39 `FAT_MBUF` sites** (`basic/fat-prim-body.inc`,
`basic/fatio-body.inc`), byte-identical across three ROMs. An equate costs zero
bytes at every one of them; a runtime pointer pays at each, in main too.

⚠️ **IT IS STILL NOT A TWO-LINE CHANGE, AND HERE IS THE FIRST CONFLICT.** All 67
`SECTOR_BUF` and 12 `WBUF` references in `disk/` are SYMBOLIC, so the two `equ`s
move everything — but the target window is not empty. `disk/init.asm` already
declares **`RDBLK_BUFPOS equ $E774`, which is inside main's `FSECTOR_BUF`**. A
full two-way overlap check is the prerequisite, and 🔴 **RAM HAS NO GATE** —
`wall-assertion-check` and `check_disk_walls.py` cover ROM only. So that check
has to be BUILT, not eyeballed; it is the first task of the next slice, not an
afterthought to it.

➡️ **THE SHAPE, FOR WHOEVER TAKES IT:** (1) build the two-way RAM overlap gate
across `basic/sysvars.inc`, `disk/equates.inc` and `disk/init.asm`; (2) relocate
the `disk.rom` cells it finds inside `$E5C0..$E9BF`; (3) rebind `FAT_DBUF`/
`FAT_MBUF`; (4) then wire main's `disk_prog_load` to the hook. Step (1) is worth
having whatever happens to (3) — it is the missing gate the whole RAM layout has
been running without.

### 6.6ak 🔴 I PROPOSED A REMEDY WITHOUT WALKING THE TARGET, AND THE MAP KILLED IT (D-RAMOVERLAP, 2026-09-20)

§6.6aj checked ONE cell in the window it proposed to move into (`RDBLK_BUFPOS
$E774`), called it *"the first conflict"*, and recommended the move anyway. A
full two-way walk — `ram_map.py`'s per-component maps, cross-multiplied —
says the window is not sparsely occupied. It is **`disk.rom`'s own workspace.**

| window | MAIN cells inside | DISK cells inside |
|---|---|---|
| disk `SECTOR_BUF` `$E2A0..$E49F` | 21 cells, **27 B declared** | **none** |
| disk `WBUF` `$E560..$E75F` | `CAL_BUF` 256 B | 3 cells |
| main `FSECTOR_BUF` `$E5C0..$E7BF` | `CAL_BUF` 256 B | **14 cells** — `R30_AF/BC/DE/HL`, `CALSLT_HL`, `P1_DEST`, `RDBLK_CNT/DONE/DST/RECSIZE/BUFPOS`, `WRBLK_MUL*` |
| main `FWBUF` `$E7C0..$E9BF` | `CAL_BUF2` 256 B | **14 cells** — `DRV_TRAMP` (20 B), `DBUF_PTR`, `MBUF_PTR`, `BDOS_SEQREC`, `CONIN_BUF`, the `WRBLK_*` block |

🎯 **`R30_*` IS THE INTER-SLOT REGISTER SAVE AND `DRV_TRAMP` IS THE DRIVER
TRAMPOLINE.** Siting a 512-byte sector buffer over them would destroy the
crossing while the crossing is running — and `DBUF_PTR`/`MBUF_PTR`, the very
pointers the move is supposed to retarget, live inside the target too. **§6.6aj's
remedy is withdrawn.**

🔴 **AND THE REPLACEMENT NUMBER IS A FLOOR, WHICH IS THE PART TO BE CAREFUL
WITH.** Disk's `SECTOR_BUF` window contains only **27 B of declared main cells
across 21 names** and **no disk cells at all** — which makes "move those 21 cells
out and the hazard is gone" look like a 27-byte fix. It is not, and the tool's
own standing caveat is why: **17 further main cells in that same window declare
NO width**, and two of them are named as bulk storage — **`TEMPPOOL $E381`** and
**`GFX_PSTK`/`GFX_DBUF`/`GFX_VBUF` `$E3F2`** (the PAINT stack and the graphics
work buffer), alongside `SH_*`, `MIDS_DEST`, `GFX_CS_M2`, `GFX_SDESC`,
`GFX_SSIZE`. A pool and a stack are exactly the cells whose real extent a
declared-width map cannot see. **27 B must not be quoted as the cost of
anything.**

➡️ **SO THE NEXT TASK IS SMALLER AND MORE USEFUL THAN THE ONE §6.6aj NAMED:
DECLARE THE 17 MISSING WIDTHS.** It is comment-only, it costs no bytes, it makes
the RAM map honest for every future slice — and only after it can the three
remaining options be priced against each other at all:
> (a) relocate the main cells out of disk's `SECTOR_BUF` window;
> (b) save/restore the occupied bytes around the hook;
> (c) bring back the `DBUF_PTR`/`MBUF_PTR` runtime pointer after all.

⚠️ **A NOTE FOR THE GATE THIS WAS SUPPOSED TO BUILD.** `ram_map.py`
DEMOTES a declared width when it overruns the next declared address in the SAME
component — correct for free-space reporting, and exactly wrong for a
cross-component overlap check, because the biggest buffers are demoted precisely
because they are deliberately shared. A gate reading `Map.width` alone would have
been **blind to the `WBUF`-over-`FSECTOR_BUF` overlap §6.6q named** — the one case
it exists to catch. It must read `Map.overrun` too. Found while writing it, not
after *a coverage row whose geometry cannot reach the case*.

### 6.6al 🔴 THE 17 WIDTHS WERE NEVER MISSING — AND THE WINDOW IS 9.5× MORE OCCUPIED THAN §6.6ak SAID (D-RAMWIDTH, 2026-09-20)

§6.6ak set the next task as *"declare the 17 missing widths"*. They were already
declared. **The parser was reading the wrong line.**

`declared_width` only ever saw the comment on the `equ` LINE ITSELF, and this
tree wraps:

```
SH_SRC   equ  SH_LEN + 1   ; SNAPSHOT arg: source descriptor
                           ; address (2 B)
```

The width is on the continuation. Seventeen main cells inside disk's
`SECTOR_BUF` window read as width-UNDECLARED for that reason alone — every one
of them carrying `(1 B)` or `(2 B)` one line down, written by whoever declared
the cell. `ram_map.py` now reads a declaration's FULL comment block, and
stops at the first line that is not a comment so a loose paragraph between two
cells can never donate a number.

🔬 **TWO-SIDED, AND THE CONTROL REPRODUCES THE OLD ANSWER EXACTLY.** Main's
width coverage goes **292 → 313 addresses (70% → 75%)**, and `--no-joint`
re-reads 292. Arm A10 pins the mechanism on a fixture, pins that the
declaration line alone still has no width, pins that joining STOPS at the next
declaration, and pins `SH_SRC $E36F` two-sidedly on the real corpus. 26 arms
green.

🎯 **AND THE NUMBER §6.6ak WARNED ABOUT MOVED BY 9.5×:**

| disk `SECTOR_BUF` `$E2A0..$E49F` | before | after |
|---|---|---|
| main cells with a declared width | 21 | **34** |
| **bytes occupied** | **27 B** | **257 B** of 512 |
| main cells still width-less | 17 | **5** |

`STRSCR $E26D +256` alone — a string scratch buffer — reaches 205 bytes into the
window. §6.6ak said *"27 B must not be quoted as the cost of anything"*; that was
right, and the reason it was right is now measured rather than suspected.

🔴 **AND WITH THE TWO BULK CELLS RESOLVED BY HAND, THE WINDOW IS FULL.** Joost
asked whether the PAINT span stack is ours or the reference's (it is ours — see
below), which forced its size into this arithmetic: `GFX_PSTK` is
`GFX_PSTK_CAP * GFX_PSTK_ENTSZ` = **120 × 3 = 360 B** at `$E3F2..$E559`, and
`TEMPPOOL` is `TEMPBASE - TEMPPOOL` = **96 B** at `$E381..$E3E0`. Neither carries
a parseable width, both are derivable from constants beside them:

| disk `SECTOR_BUF` `$E2A0..$E49F` (512 B) | occupied |
|---|---|
| counted by the map | 257 B |
| + the PAINT span stack | 414 B |
| + the temp-descriptor pool | **510 B — 99 %, two bytes free** |

🛑 **WHICH KILLS OPTION (a).** §6.6ak offered *"relocate the main cells out of
disk's `SECTOR_BUF` window"* as the first of three. At 27 B that was a morning's
work. At **257 B and rising** — five cells are still unsized, including
`TEMPPOOL` (96 B, derivable as `TEMPBASE - TEMPPOOL = TEMPD*3`) and
`GFX_PSTK`/`GFX_DBUF`/`GFX_VBUF`, the PAINT stack and graphics work buffer — it
is relocating most of a 512 B window into a map that §6.6aj already measured as
having **no 512 B contiguous free run anywhere**. Option (a) is dead.

🎯 **AND JOOST NAMED A THIRD, WHICH IS BIGGER THAN BOTH.** *"If we'd use the
plain stack we wouldn't need a dedicated region."* The reference's PAINT span
stack **grows down from `STKTOP`** — measured and signed off in
`docs/spec-basic-graphics-g5.md` D3 — and we shipped a fixed 120-entry array
anyway. Moving it (and `TEMPPOOL`, which is the same shape) onto the real stack
frees **~456 B of the 510**, fixes an ungated two-way divergence at the capacity
edge, and retires the very aliasing argument §6.6q invalidates. Filed in
`TODO.md` as his call — it re-architects a shipped, well-gated feature.

➡️ **AND THE TWO NARROWER OPTIONS, IF THAT ONE IS DECLINED:**
> **(b) SAVE/RESTORE** the occupied bytes around the hook. Now countable rather
> than guessed — but it needs somewhere to save 257+ B TO, which is the same
> shortage, unless the save set can be narrowed to what `LOAD` actually cares
> about (it clears variables, so the string cells may not need preserving; the
> graphics cells do).
> **(c) THE `DBUF_PTR`/`MBUF_PTR` RUNTIME POINTER**, which `disk/equates.inc`
> budgeted for exactly this step and §6.6aj wrongly retired. It still has to
> point at something, so it does not by itself answer where the 512 B lives —
> but it is what lets the BDOS and Disk-BASIC arms answer differently.

⚠️ **AND THE STANDING LESSON, PAID TWICE IN ONE DAY:** §6.6ak's floor was honest
about being a floor and still understated the answer by an order of magnitude.
**A width-declared map measures what its parser can read, not what the source
says** — check the parser against the source before pricing anything on its
output *an instrument can fail the way the thing it replaced failed*.

### 6.6am 🟢 STEP 9 IS DONE — `LOAD` RUNS IN `disk.rom` (D-DPLWIRE, 2026-09-20)

Main hands the whole of `LOAD` across the slot. `disk_prog_load` is now
`diskslot_test`, three lines, and a decode:

```
        ld   a,FOPEN_SEL_LOAD      ; $4C -- which verb is asking
        ld   (FOPEN_SEL),a
        ld   hl,H_FOPEN            ; $FE5D, the cell the REFERENCE uses
        call chan_gate             ; unclaimed -> ERR 5; claimed -> it ran
        ld   a,(DISKOP_STATUS)     ; 0 loaded / 1 not found / 2 ASCII /
                                   ; 3 mount-I/O / 4 out of memory
```

Mount, directory search, FAT walk and the entire byte loop are `hk_dpload`'s.
Main evaluates the filespec, says which verb is asking, and commits the program
that comes back — which is what §8 measured the reference doing.

💰 **120 B OF MAIN PAGE 1 RETURNED, AND THE GATE FOUND THEM.** `dpl_line`,
`dpl_body`, `dpl_get_store`, `dpl_eof`, `dpl_oom_pop` and `dpl_nf` went
unreachable the moment the call landed; `check_dead_code` named all six with
their sizes rather than leaving me to guess. Main page 1 **43 B → 154 B free**
(2026-09-20; re-run `make basic-reloc`).

🔴 **`dpl_nf` WENT WITH THEM, AND ITS OWN HEADER IS WHY.** It read `DISKOP_OP`
through `df_or_loaderr`, and said in as many words that this is safe *"ONLY for
an arm where `DISKOP_OP` is provably FRESH"*. `DISKOP_OP` now carries the
SELECTOR, so that arm no longer exists and reading it as a FAT primitive code
would be exactly the stale-cell bug the header warned about — the one
`castail-acceptance` caught the first time. Not-found is `DISKOP_STATUS = 1`
now, decoded straight to `df_notfound`.

🟢 **`gates-full` 132/132 plus all eight battery-excluded targets**, including
`diskbasic`, `runtail`, `truncload`, `castail`, `fat-error` and `nodisk`.

⚠️ **AND WHAT THIS DOES *NOT* SHOW.** §6.6q's buffer hazard did not bite — but
no suite runs `PAINT` and then `LOAD` in one program, which is the case that
would exercise it. §6.6al measured disk's `SECTOR_BUF` window at 510 B of 512
occupied by main cells; the reason `LOAD` survives is that every one of them is
per-statement scratch for statements that cannot be running during a `LOAD`.
**That reasoning does not carry to steps 10-12**: `OPEN`/`INPUT#`/`PRINT#` run
mid-program against live string and graphics state, which is what §6.6q said
from the start. The hazard is unretired and is the first thing step 10 must
answer.

➡️ **NEXT: steps 10-12** (`OPEN`, `MERGE`, `SAVE`) are a selector value each on
this side and an arm each in `hk_dpload` — plus that buffer question.

### 6.6an 🔴 STEPS 10-12 ARE THREE DIFFERENT PROBLEMS, NOT ONE SHAPE — MY OWN CLAIM RETRACTED (2026-09-20)

§6.6n's generalisation — *"selector 1, 2 and 3 are reserved for them … each arm
is a local edit to one `ret nz`"* — and every restatement of it since, including
§6.6am's *"a selector value each and an arm each"*, are **about the SELECTOR
MECHANISM only**. I repeated them as if they described the whole work. They do
not. Read against the actual code, each of the three has a different blocker and
none is a local edit.

🛑 **STEP 10 `OPEN` — BLOCKED ON RAM, MEASURED TODAY.** A channel holds its
sector between statements, so a disk-side loop needs a buffer that survives
arbitrary BASIC in between. There is none: §6.6al measured disk's `SECTOR_BUF`
window at **510 B of 512** occupied, and main's FAT buffers cannot host it
either — `disk.rom`'s OWN machinery already overlaps that window (`R30_*`, the
inter-slot register save; `P1_BLIT`; `PG_SV_A8`; `WA_SEG`; the `RDBLK_*` block).
⚠️ And the map's *"unattributed runs"* are **not** free space: the 102 B run at
`$E15A` holds five `basic` cells that simply declare no width. The tool says so
in its own header and I nearly priced against it anyway.

🛑 **STEP 11 `MERGE` — BLOCKED ON SHAPE, AND THE REFERENCE'S IS UNMEASURED.**
> 🟢 **SUPERSEDED BY §6.6ap (2026-09-21): measured, and the blocker is gone.**
> The reference's disk side never owns `MERGE`'s line loop, so the per-line
> call-back this paragraph rules out is not needed. The rest of the paragraph
> stands as the reasoning that was correct about OUR code.
`ex_merge` is `fat_io_open` + `ascii_read_lines`: every line must be TOKENISED,
which is main's job (it reaches the sub-ROM tokeniser). A disk-side loop would
have to call BACK into main per line — which `FOPEN_SEL`'s own note forbids
without re-asserting the selector, because the cell aliases `DISKOP_OP`. So
`MERGE` cannot simply follow `LOAD`, and **§8.9 already lists the answer as not
measured**: *"whether `SAVE` and `MERGE` share the whole shape, or only the
crossing."* §8.2's finding that `LOAD` and `MERGE` are indistinguishable at the
crossing is about the REGISTERS, not about what happens after it.

🟡 **STEP 12 `SAVE` — NOT BLOCKED, BUT NOT A CARVE EITHER.** It is a
single-statement whole-file operation like `LOAD`, so no buffer must survive the
crossing. But its body is **already evicted**: `do_save` ends `jp sv_tenant`,
which calls `SUBROM_IDX_SAVE` — the tokenised save runs in the SUB-ROM, not in
main page 1. So the move is sub → disk, a port of the write path rather than a
main-page-1 carve, and its value is FAITHFULNESS, not bytes: today a machine
with a foreign disk ROM still saves through OUR engine, because `do_save` reaches
no hook at all. That is §0.0's point (3) unmet for `SAVE`.

➡️ **SO THE ORDER IS `SAVE` FIRST** — the only one of the three whose blocker is
work rather than a missing answer — **and `OPEN` last**, behind either the RAM
lever (PAINT's 360 B span stack, filed) or a design that keeps the sector buffer
per-crossing and the per-channel state small.

### 6.6ao 🟢 STEP 12 IS DONE — `SAVE` RUNS IN `disk.rom`, AND THE BUG WAS ONE UNCONVERTED SYMBOL (D-SAVEPORT, 2026-09-20)

> ✅ **RESOLVED AND MERGED.** The section below is the diagnosis as it was made,
> ending in the root cause. `gates-full` **132/132** plus all eight
> battery-excluded targets, with the port in.
>
> 🎯 **THE CAUSE: `basic/fatiow-body.inc` buffered each byte with
> `ld de, FSECTOR_BUF` where the read side says `FAT_DBUF`.** D-FATENG converted
> the shared FAT bodies to the neutral per-ROM names precisely so a third ROM
> could bind them to its own cells, and `fatio-body.inc` carries a 🔴 paragraph
> stating the rule for the READ side. **Its WRITE twin was missed.** In main and
> sub the two names are ONE address (`FAT_DBUF equ FSECTOR_BUF`), so the mistake
> assembled clean and was invisible for as long as it existed. In `disk.rom`
> `FSECTOR_BUF` resolves through the generated ABI to MAIN's `$E5C0` while
> `FAT_DBUF` is `SECTOR_BUF $E2A0` — so every byte landed in main's buffer and
> `fat_flush_data_sector` wrote the untouched one, which still held the boot
> sector `fat_mount` had just read.
>
> ⚠️ **IT IS A CLASS, NOT AN INCIDENT.** A shared body that spells one ROM's cell
> name assembles cleanly in every ROM where that name happens to alias the right
> address. **Only a ROM that binds them differently can see it** — so the defect
> was latent from the day `disk.rom` first included a write body, and there was
> no such ROM until this step.

### 6.6ao (the diagnosis, as it was made)

The `SAVE` port assembles, links and sizes correctly, and it **fails at
runtime**. Backed out to keep the tree green; everything below is what it cost
and what it found.

🟢 **WHAT WAS BUILT, AND IT IS THE RIGHT SHAPE.** Four shared bodies added to
`disk.rom` byte-identically — `fatiocreate-body.inc`, `fatiow-body.inc`,
`sv-diskwr.inc`, `sv-savdisk.inc` — beside the `fat-prim-body.inc` it already
had, so `fat_mount` / `fat_dir_create` / `fat_flush_data_sector` are in-page
calls exactly as they are in the sub-ROM tenant. `hk_dpload` became a two-arm
dispatcher with `FOPEN_SEL_SAVE = $53`; a disk-local `sv_load_error` records
status 3 the way the sub tenant records `SV_STAT`; `do_save`'s
`ld a,SV_OP_SAV_DISK / jp sv_tenant` became the same `chan_gate` sequence step 9
uses; and the sub-ROM's `SV_OP_SAV_DISK` arm and include were removed, so the
body lived in exactly one ROM. Four cells (`PRGEND`, `DSV_PTR`, `DSV_END`,
`DISKSLOT_OK`) were published through the generated ABI so the shared source
stayed verbatim in all three builds. Measured 2026-09-20: **sub page 1 87 B →
145 B free**, main page 1 154 B → 140 B (the call sequence), `disk.rom` 8113 B →
7888 B.

🔴 **AND IT FAILS `runtail-acceptance`'s POSITIVE CONTROL.** `run-hit` reads
`load error`, and `load-plain` / `load-short` then list nothing — the `SAVE`
wrote no usable file. So `sv_load_error` ran with `DISKOP_ERR = 0`: a **logical
carry** out of `fat_io_create` / `fat_dir_create` / the flush, not a mapped DSKIO
failure. ⚠️ Not staleness — reproduced after `make clean` with the prerequisites
corrected.

🔴 **THAT HYPOTHESIS WAS WRONG, AND IT IS RETRACTED THE SAME DAY.** It said the
driver's page-1 bounce (`P1_DEST` / `P1_BLIT`) was the suspect. Read: that path
is in the **READ** loop only, and it fires on a page-1 **DESTINATION** — our
buffer is `SECTOR_BUF`, in page 3. It cannot be involved. The write loop
(`dskio_write`) mirrors the read loop with no bounce at all.

🔬 **THE REAL SIGNATURE, AND IT IS FOUR BYTES.** `runtail-acceptance` only says
*"load error"*; `diskbasic-acceptance`'s SAVE/BSAVE row is finer and names it:

```
SAVE"A:SV.BAS"  ->  NEW  ->  RUN"A:SV.BAS"
  got 00 00 00 00 98 20 0c 02 d0 2c 0f 7b 00 00 00
  exp 0e 80 0a 00 98 20 0c 02 d0 2c 0f 7b 00 00 00
```

**Exactly the first four bytes are zero** — the first line's link word (`$800e`)
and its line number (10). Everything from offset 4 on is byte-correct, so:

* nothing is SHIFTED — the byte count and the stream are right;
* the `$FF` marker WAS written, or the loader would have taken the ASCII path;
* the failure is the first four `disk_putbyte` calls after the marker, which
  read `$8001..$8004` and wrote zeros.

🟢 **AND WHAT IT RULES OUT.** Not a stale ROM (reproduced after `make clean` with
the prerequisites corrected). Not the write engine in general — **`BSAVE` passes
on the same build**, through the sub-ROM tenant, and every `LOAD` / `BLOAD` /
`RUN"file"` row passes through step 9's own hook. So both the FAT write path and
the crossing work; what fails is confined to the first four program bytes read
from inside `hk_dpsave`.

🟢 **AND READING THE ARTIFACT FINISHED IT.** The probe writes a real `.dsk`, so
the root directory answers directly: `SV.BAS` is **16 bytes — the RIGHT size** —
and its data cluster holds `eb fe 90 5a 45 52 4f 42 41 53 20 …`, i.e.
`EB FE 90 "ZEROBAS "`, **the boot sector**. Beside it on the same disk the
known-good fixture `PROG.BAS` holds `ff 0e 80 0a 00 98 …`, which is what `SV`
should have been. A right-sized file containing the boot sector says the byte
count was correct and the buffer was never written — which named the symbol.

🎯 **THE LESSON, PAID TWICE IN ONE SLICE.** `runtail-acceptance` said *"load
error"*, a funnel. `diskbasic-acceptance`'s row printed the BYTES. The disk
image answered the rest. **Reach for the row that reads the artifact before
theorising about the mechanism** — I wrote that down after the first half of
this bug and then still spent a round guessing at mechanisms.

🟢 **TWO GATES FOUND REAL BLIND SPOTS, AND THAT IS THE PART THAT LANDS.**
* `tools/check_shared_bodies.py` scanned `("basic", "sub")` only, so a shared
  body included **only** by `disk.rom` read as *"included by NOTHING"* — the
  exact false positive its own header warns a bad glob produces. It stayed
  invisible because every shared body `disk.rom` includes was ALSO included by
  the sub-ROM, until `sv-savdisk.inc` moved out of it. **Fixed; `disk` is in
  `DIRS` now**, and that fix is kept.
* `rom-parts-check` correctly refused the four new includes until they were
  `$(DISK_ROM)` prerequisites — *"an edit to any of them will NOT trigger a
  rebuild, and the ROM will go quietly stale"*. It reverted with the port, but
  it did its job first time.

➡️ **TO RESUME:** the branch is one `git revert` away in
[`e458032b..`](../../TODO.md)'s successor; re-apply the six edits above, then
start at the driver's page-1 handling for a WRITE issued while page 1 holds
`disk.rom`.

### 6.6ap 🟡 STEP 11's *SHAPE* BLOCKER IS DISSOLVED — THE REFERENCE NEVER OWNS `MERGE`'s LINE LOOP (D-MERGESHAPE, 2026-09-21)

> 🔴 **THE HEADING SAID "STEP 11's BLOCKER IS DISSOLVED" AND THAT WAS TOO
> BROAD — corrected by §6.6aq the same day.** The per-line CALL-BACK objection
> is dissolved and stays dissolved. A second blocker, which §6.6an assigned to
> step 10 alone, applies here too: the shape below needs `disk.rom`'s sector
> buffer to survive main running between byte reads, and it does not. §6.6aq
> measures the damage at SEVEN addresses. Everything else in this section
> stands as measured.

§6.6an filed step 11 as **blocked on shape**: `MERGE` must TOKENISE each line,
tokenising is main's job, a disk-side loop would need a call-back into main per
line, and `FOPEN_SEL`'s aliasing onto `DISKOP_OP` forbids that. The paragraph
ended on the honest reason it could go no further — *"§8.9 already lists the
answer as not measured"*. **It is measured now, and the blocker was a premise the
reference does not hold.**

🔑 **THE REFERENCE'S DISK SIDE NEVER OWNS `MERGE`'s LINE LOOP, so it never needs
a per-line call-back either.** `expansion-protocol.md` §8.6a is the finding;
the two sentences that matter here:

* **The crossing `$FE5D` is entered exactly ONCE** for a 2-line `MERGE` and once
  for a 100-line one. It is the OPEN, not the loop.
* **The transfer above it is per BYTE, through `$FE8A`** — 53 entries for a 53 B
  file, 1125 for a 1125 B file — and `$FE8A` is CLAIMED on both reference
  vendors, so each of those entries is a genuine inter-slot crossing. The cells
  that scale per LINE sit in a band neither vendor claims: bare `ret`s, main's
  own machinery, crossing nothing.

➡️ **SO THE SHAPE STEP 11 NEEDS IS THE ONE WE ALREADY HAVE, WITH THE SEAM MOVED.**
`ex_merge` is `fat_io_open` + `ascii_read_lines` and `ascii_load` is the same
pair; both keep the line loop and the tokeniser in main. That is what the
reference does. The port is therefore:

1. `ex_merge` and `ascii_load` reach the crossing for the **OPEN only** — another
   `FOPEN_SEL` value beside `FOPEN_SEL_LOAD` / `FOPEN_SEL_SAVE`;
2. the per-byte cursor becomes a service in `disk.rom` that main calls once per
   byte, which is what `$FE8A`/`$FE85` are on the reference;
3. `ascii_read_lines` and the tokeniser **do not move**.

🔴 **AND THE COST IS THE ONE §6.2a ALREADY PRICED AND RULED ACCEPTABLE.** A
crossing per byte is 0.156 ms (D-XSLOTPRICE) against the reference's own 4.3 ms
per byte on sequential I/O — and now it is not a design choice we would be making
alone: the reference pays a claimed-cell crossing per byte on exactly these
paths. §6.3's dilemma does not arise for `MERGE`.

⚠️ **WHAT IS STILL NOT SETTLED, AND MUST NOT BE READ IN.** Counts give the
GRANULARITY of the seam, not which side runs the loop — the over-reading §6.6r
had to retract. What is established is that the boundary is crossed once per
file at `$FE5D` and once per byte at a claimed cell, and that no claimed cell is
entered per LINE. That is enough to rule out "the disk side owns the line loop
and calls back per line"; it is not a proof of who holds the loop counter.

🎯 **AND ONE PREDICATE OF MINE WAS MIS-SPECIFIED, WHICH IS ITS OWN LESSON.** P4
predicted *"tokenised `SAVE` crosses once"* and was scored against the arm's raw
delta — but the arm must LOAD a program before it can save one, so `$FE5D` read
+2 and the prediction printed MISS. The claim was right; the quantity named was
an ARM, not an OPERATION. Subtracting the arm that performs only that load leaves
+1, and the probe now scores it that way. **Name the operation, not the run.**

🔴 **A CONTROL WENT RED ON A FACT THAT HAD LEGITIMATELY MOVED.**
`evidence/hookcensus_probe.py@75c35e018` asserted `$FE5D` is UNCLAIMED on zerobas, on the
strength of a sentence in `disk/kernel.asm`. Step 9 claimed it. The arm was
re-pointed at `$FE67` — bare in `hook_tab` and bare on the National — and the
lesson is the standing one: **an a-priori answer rots exactly like a wall
figure**, and a control that names one has to be re-read whenever the tree moves
under it.

### 6.6aq 🔴 STEP 11 IS NOT UNBLOCKED — THE SHAPE OBJECTION IS GONE AND A RAM ONE IS LEFT, WORTH 7 BYTES (D-MERGEWIN, 2026-09-21)

🔴 **§6.6ap's HEADLINE OVERSTATED ITS OWN FINDING, AND THIS IS THE CORRECTION.**
What §6.6ap dissolved is §6.6an's *stated* blocker — the per-line call-back —
and that stays dissolved: the reference's disk side never owns `MERGE`'s line
loop, so nothing has to call back. What §6.6ap did not ask is what the shape it
recommends **costs us**, and the answer is a second blocker that §6.6an assigned
to step 10 alone.

🎯 **THE REFERENCE NEVER HAS THIS PROBLEM; WE DO, AND IT IS OUR OWN DOING.**
`disk.rom` borrows main's RAM for its buffers — `SECTOR_BUF`/`FAT_DBUF` is
`$E2A0..$E49F` and `WBUF`/`FAT_MBUF` is `$E560..$E75F`, and §6.6al measured 510
of the first 512 bytes as occupied by MAIN cells. **A seam finer than
once-per-file requires those buffers to survive main running in between.** Step
9 is safe precisely because main does not run during it.

🔬 **MEASURED ON OUR OWN MACHINE** (`evidence/mergewin_probe.py@a5bdd1314`; every
address is ours, from `build/basic-reloc.sym`, and no reference ROM is
involved). A `write_mem` watchpoint over both buffer windows, armed at
`mrg_storeline` and disarmed at the next `arl_getbyte` — the bracket is exactly
*"main is running between two byte reads"* — with a third breakpoint at
`arl_ok` closing it for good at the end of the read.

🔴 **DIRTY. SEVEN ADDRESSES, IN THREE RUNS:**

| run | cells | writes over 40 lines |
|---|---|---|
| `$E36D..$E36E` | `SH_OP`, `SH_LEN` | 82 |
| `$E371..$E372` | `SH_PTR` | 82 |
| `$E37E..$E380` | `SH_ERR`, `TEMPTOP` | 123 |

All seven are inside `SECTOR_BUF`. `WBUF`'s window was not touched.

🔑 **AND THE SURFACE IS THE ROUTINE'S, NOT THE FIXTURE'S.** The same run over a
`--rich` fixture — quoted string literals, multi-statement bodies and `REM`
tails, **2224 B against 464 B**, with the `TOKBUF` control firing 1898 times
against 258 — writes **the same seven addresses the same 287 times**. Line
content does not widen it. These are `mrg_storeline`'s own fixed cells: the
string engine's block-move arguments it inserts program text with, plus the
temp-pool top.

➡️ **SO THE LEVER IS 7 BYTES, NOT 510, AND THAT IS A DIFFERENT KIND OF ITEM.**
§6.6al killed option (a) — *"relocate the main cells out of disk's `SECTOR_BUF`
window"* — because the window holds 257 B of counted cells and 510 B once
`GFX_PSTK` and `TEMPPOOL` are resolved by hand. **That arithmetic is about the
WHOLE window; step 11 only needs the cells this ONE path writes.** Moving the
`SH_*` argument block and `TEMPTOP` out is ~20 B of relocation, against
unattributed runs of 192 B and 80 B elsewhere in the map.
⚠️ **AND THE MAP'S "UNATTRIBUTED RUNS" ARE NOT FREE SPACE** — §6.6an nearly
priced against one that held five undeclared `basic` cells. A target run must be
verified before it is spent, not read off the map.

⚠️ **WHAT THIS DOES NOT RETIRE.** §6.6q's hazard in general is untouched: this
measures ONE path (`MERGE` / ASCII `LOAD`'s line loop) against ONE pair of
windows. `PAINT` then `LOAD` is still ungated, and `GFX_PSTK` still sits in the
same window.

🎯 **A CONTROL I ADDED MID-RUN CONFIRMED RATHER THAN CORRECTED, AND THAT IS
WORTH RECORDING TOO.** Round 1's bracket had a leak: it opened at
`mrg_storeline` and closed at the NEXT `arl_getbyte`, and after the last line
there is no next one — so `win` stayed set through the `RUN` that proves the
merge worked, and `RUN`'s own string traffic was inside the bracket. The
`arl_ok` breakpoint closes it. **The answer did not move: 287 writes, the same
seven addresses.** A control that confirms is not a wasted control; without it
the number would have been unreadable.

### 6.6ar 🟢 THE WINDOW IS CLEAN — 20 B RELOCATED, AND EVERY "UNATTRIBUTED RUN" IN THE MAP WAS OCCUPIED (D-RAMFREE, 2026-09-21)

§6.6aq measured step 11's real blocker at seven addresses inside `disk.rom`'s
`SECTOR_BUF` window and priced the remedy at ~20 B of relocation. **Done, and
the probe that found the problem is the acceptance test that closes it.**

| | before | after |
|---|---|---|
| `SH_OP..SH_ERR` (18 B) | `$E36D..$E37E` | **`$E20D..$E21E`** |
| `TEMPTOP` (2 B) | `$E37F..$E380` | **`$E238..$E239`** |
| writes into either disk window, between byte reads | **287**, 7 addresses | **0** |
| the `TOKBUF` control, same run | 258 | **258** |
| ditto, `--rich` fixture | 1898 | **1898** |

🔑 **TWO-SIDED WITH EVERYTHING ELSE HELD FIXED.** The bracket armed the same 41
times, the byte reads numbered the same 467 (2227 rich), and the control fired
the identical 258 and 1898. The only number that moved is the subject.

🔴 **`TEMPPOOL` IS NOW ANCHORED ABSOLUTELY, ON PURPOSE.** It used to be
`TEMPTOP + 2`, so moving `TEMPTOP` would have dragged the 96 B pool, `TEMPBASE`,
`ISRCH_*`, `STRENG_SPARE` and `MIDS_DEST` — 122 B — straight into the GFX block
at `$E3E5`. Only the cells the ASCII line path WRITES had to leave; the chain
below them is pinned where it was.

🎯 **AND THE REAL FINDING IS ABOUT THE MAP, NOT THE BYTES.**
`tools/ram_map.py` offered **22 unattributed runs**. Every one of
**20 B or more was occupied**, and not one of them could be ruled out from the
map — each needed a sentence of prose somewhere else in `basic/sysvars.inc`:

| the map offered | what is actually there | where that is written |
|---|---|---|
| 192 B `$E900`, 192 B `$E700` | `FWBUF` / `FSECTOR_BUF` bodies | a sentence inside `CAL_BUF2`'s comment |
| 80 B `$EA42` | `FCH_RECNOS` (32 B) then 50 B that really IS free | 🔴 **I got this one wrong — see §6.6as** |
| 36 B `$EE40` | unclaimed, which is not the same as free | 🔴 **ditto** |
| 28 B `$E4FD` | `GFX_DFSTK`'s body | `4*GFX_DFCAP`, one line above it |
| 48 B `$E238..$E268` | `STRTAB` from `$E240` on | a `; FREE-RAM` note that grants only 8 B |
| 20 B `$E3FE` | inside the `SECTOR_BUF` window anyway | — |

**The two runs this slice spent are the only two the file itself calls
`FREE-RAM` in words** — the retired `TRAPSTK` (`$E20D..$E21E`, and the 18 B
block fits it to the byte, ending one below `TRAPPEND`) and the 8 B below
`STRTAB`, of which 6 B remain.

🙋 **SO THE STANDING ITEM IS NOT "FIND MORE RAM", IT IS "HAVE A RAM MAP".**
Joost, 2026-09-21: *"Don't you have a single RAM map?"* — no, and that is the
defect this slice paid for. A cell's WIDTH lives in a prose comment rather than
in its declaration; the sweeper is a parser over that prose, it sits in
`scratchpad/`, and **RAM has no gate at all** (`wall-assertion-check` is ROM
only). Filed in `TODO.md`: promote the sweeper to `tools/`, make the width
declaration mandatory and machine-readable, generate ONE map across
`basic/sysvars.inc` + `disk/equates.inc` + `sub/`, and gate it so every byte is
attributed or explicitly declared free. The ~105 cells with no trusted width are
the work.

⚠️ **TWO CONSECUTIVE IDENTICAL APPARATUS FAILURES LOOKED DETERMINISTIC AND WERE
NOT.** The first two post-relocation runs both died with the same mis-echo
(`SCREEN 0` delivered as ` 0`), which reads exactly like a regression the change
caused. `diskbasic-acceptance` on that same ROM answered 34/34, the third run
was clean, and the fourth (`--rich`) too. **A repeated apparatus failure is
still an apparatus failure — reach for a gate that exercises the same machine
before believing the probe.**

### 6.6as 🟢 THERE IS A RAM MAP NOW, AND IT GATES ITSELF — AND TWO OF §6.6ar's ATTRIBUTIONS WERE MINE AND WRONG (D-RAMGATE, 2026-09-21)

🙋 **JOOST ASKED FOR THIS, IN THESE WORDS:** *"I'm a bit worried that it takes
you so much time to figure out ram usage. Don't you have a single RAM map?"*
The answer was no. It is now `tools/ram_map.py` + `make ram-map-check`.

🔴 **FIRST, THE CORRECTION, BECAUSE IT IS THE SAME CLASS THE SLICE IS ABOUT.**
§6.6ar's table attributed two of the four false runs — `$EA42` (80 B) and
`$EE40` (36 B) — to *"the `FCH_CTX` array, which ends at `$EE64`"*. **I read
that off `FLD_TAB`'s comment and it describes a STATIC table this tree
retired.** `LINEBUF $EB00` and `TOKBUF $EC00` sit inside the span it claims, so
it cannot have been true, and its own arithmetic (`2*562`) never matched
`FCH_CEIL = 15`. What is really there: `$EA42` is `FCH_RECNOS` (32 B) followed
by **50 B that the source itself declares free and `make ramfree-acceptance`
has measured**, and `$EE40..$EE63` is simply UNCLAIMED, which is not the same
thing. The stale comment is fixed at its source. **I wrote a note about
trusting prose and then trusted prose in the same note.**

🔑 **THE MAP'S WORST BLINDNESS WAS NOT A MISSING WIDTH, IT WAS A DELETED ONE.**
An explicit `$LO..$HI` range was being DEMOTED whenever another cell sat inside
it — and this tree puts cells inside buffers on purpose (`CAL_BUF $E600` lives
in `FSECTOR_BUF $E5C0..$E7BF`, `CAL_BUF2 $E800` in `FWBUF $E7C0..$E9BF`). So
the three biggest buffers in the map carried **no trusted extent at all**, and
every byte inside them was reported as unattributed. **A range is a claim about
a SPAN, not about the next name**; it is now exempt, and `runs()` is
containment-aware, so a gap inside a declared buffer is attributed to it.

| the map said (§6.6ar) | the map says now |
|---|---|
| 192 B free at `$E900` | inside `FWBUF` — gone |
| 192 B free at `$E700` | inside `FSECTOR_BUF` — gone |
| 80 B free at `$EA42` | **50 B**, after `FCH_RECNOS`'s real 32 B |
| 28 B free at `$E4FD` | `GFX_DFSTK`'s own body — gone |

🔴 **AND TWO OF THOSE WERE WIDTHS THE PARSER READ WRONG, WHICH NO RATCHET CAN
CATCH.** `FCH_RECNOS ; 32 B … (word, 1-based …)` read as **2**, because the
map's R2 rule deliberately lets `word` beat a byte count — right for a POINTER
to an N-byte thing, wrong here. `GFX_DFSTK ; … (4 B each)` read as **4** where
the array is 32. Both declarations now lead with the total. **A width that is
present and wrong is worse than one that is absent**, and the only defence is
that a run is a candidate to go and read.

🔑 **THE GATE IS A RATCHET IN THIS TREE'S OWN ALLOWLIST IDIOM.**
`tools/ram-width-allow.txt` pins every cell whose extent is not
machine-readable, keyed by **NAME, never by address** — `SH_OP..SH_ERR` moved
18 bytes on 2026-09-21 and an address pin would have gone red on a correct
change. A cell that appears unpinned is an error; **a pin that no longer
matches is equally an error**, so the list may SHRINK and may never grow.
⚠️ **IT DOES NOT GATE THE RUNS, ON PURPOSE.** `tools/check_ram_claims.py`'s own
header warned that *"promoting the sweeper to a gate on deltas alone would have
encoded exactly the error the filing warned about"* — that is still true. This
gates the PRECONDITION for one day being able to.

🔑 **AND IT PRINTS THE CROSS-ROM OVERLAY TABLE, WHICH IS THE QUESTION §6.6aq
WAS.** Seven declared spans of ≥64 B host another component's cells; the line
that matters reads **`disk FAT_DBUF/SECTOR_BUF $E2A0..$E49F hosts 25 cell(s) of
the other map`**. A per-component map cannot say that, and it is the whole
reason steps 10 and 11 were expensive.

⚠️ **THE FIXTURE STOPPED RIDING THE CORPUS, AND THAT IS ALSO A LESSON.** The
planted selftest arms used to plant in *"the map's own largest gap"*. The
moment `runs()` learned about containment, that gap moved inside `TOKBUF`'s
span and three arms went red **on a corpus change rather than on a defect** —
the second time this fixture has been wrong while the walk was right. The
plants now own a window (`$D000..$D800`) that an arm asserts is empty of real
cells in both components. **43 arms green.**

➡️ **RESIDUAL, FILED:** 137 pinned cells whose width lives only in prose. Each
removal is a real improvement to the map and the gate makes them one-way.

### 6.6at 🟢 STEP 11 IS DONE — `MERGE` AND ASCII `LOAD` RUN THROUGH THE CROSSING (D-MERGEPORT, 2026-09-21)

Main opens the file and reads every byte of it **through `$FE5D`**. The line
loop and the tokeniser stay in main, which is not a concession: §8.6a measured
that the reference's disk side never owns `MERGE`'s line loop either.

| | selector | what the disk side does |
|---|---|---|
| `FOPEN_SEL_AOPEN` `$41` | once per file | `fat_mount`, then `fat_io_find` — separately, so their two carries still tell `File not found` from a mount/I-O fault — leaving the stream primed |
| `FOPEN_SEL_GETB` `$47` | **once per byte** | `fat_io_getbyte`; the byte comes back in `C`, EOF in `DISKOP_STATUS` |

🔑 **ONE SELECTOR PAIR FOR BOTH VERBS, BECAUSE THE REFERENCE HAS ONE MECHANISM.**
`MERGE` and ASCII `LOAD` enter an identical 47-cell set there. The selector
names the OPERATION, not the verb — and `ascii_load`'s re-open, which used to be
main's own `fat_io_open` rewinding to offset 0, is now the disk side being asked
to open the file again. Same semantics, other side of the seam.

🔴 **THE BYTE COMES BACK IN `C` BECAUSE `chan_gate` OWNS `CF`.** The gate uses
carry as the CLAIMED/unclaimed answer (`or a` / `jp (hl)` / `cg_back: ret c`), so
a handler cannot also return a disposition in it. `BC` crosses intact both ways,
`DISKOP_STATUS` carries EOF, and main's `dsk_agetbyte` reassembles the
`A = byte, CF = EOF` contract the other `ARL_GETBYTE` sources already honour.

🔴 **THE SELECTOR IS RE-ASSERTED ON EVERY SINGLE CROSSING, AND IT HAS TO BE.**
`FOPEN_SEL` aliases `DISKOP_OP`, and between two byte reads main runs
`mrg_storeline`, which reaches the SUB-ROM tokeniser and its own marshalling
through that cell. `disk/equates.inc` wrote that rule down when the alias was
argued; this is the first arm it applies to.

🔴 **AND IT BIT SOMEWHERE ELSE — `A SHARED TAIL IS A LABEL, NOT A DECISION`.**
`mrg_ioerr` used to `jp df_or_loaderr`, which chooses between ERR 53 and a DSKIO
code **by reading `DISKOP_OP`**. After the crossing that cell holds `$41`, so
every missing file would have reported a disk error. `ex_merge` now decodes
`DISKOP_STATUS`, which the disk side already answered.

💰 **IT COSTS MAIN BYTES; IT DOES NOT SAVE THEM, AND THAT WAS EXPECTED.** Main
page 1 went **140 B → 75 B free** and `disk.rom` **7888 B → 7842 B**
(2026-09-21). `OPEN…FOR INPUT` still needs main's `fat_io_*`, so nothing could be
deleted — the value is §0.0's point (3), the same argument §6.6an made for
`SAVE`: a machine with a foreign disk ROM now merges through ITS engine.

🔬 **VERIFIED, AND THE WINDOW PROBE IS NOW A LIVE SAFETY PROPERTY.**
`disk_probe_merge` reads `123`, `disk_probe_load_ascii` `35`, `disk_probe_save_ascii`
`42` — every one differential against the CF-3300 and identical.
`diskbasic-acceptance` 34/34. And `mergewin_probe.py` reads **CLEAN on both
fixtures with its `TOKBUF` control still firing 258 / 1898** — which since this
commit is not a hypothetical: the disk side's sector buffer really does hold the
stream while main tokenises.

🔴 **BUT `diskbasic-acceptance` HAS NO `MERGE` ROW, AND ITS 34/34 SAYS NOTHING
ABOUT THIS SLICE.** The three probes that do cover it were ARCHIVED — excused in
`tools/probe-reach-allow.txt` as *"re-provable when the code changes"*, which is
exactly what was done here. ⚠️ **The excuse's premise had changed**: this path
now crosses the slot, so a `disk.rom` edit could break it with no gate saying so.

> 🟢 **CLOSED THE SAME DAY (D-DISKASCII, 2026-09-21).** `make
> diskascii-acceptance` runs all three against the repack machine as CF-3300
> differentials and is collected in the battery; the three allowlist lines are
> gone.
> 🔴 **BUT THE REASON GIVEN ABOVE IS WRONG, AND IT IS MINE (corrected
> 2026-09-21).** *"`diskbasic-acceptance` has no `MERGE` row"* is FALSE:
> `probes/disk/diskbasic_acceptance.py` runs `disk_probe_merge.py` as its
> `MERGE` row (line 79), `disk_probe_save_ascii.py` as `SAVE(ASCII)` and
> `disk_probe_load_ascii.py` as `LOAD(ASCII)`. I grepped the BUILD LOG for the
> word and read six lines of make noise as "no row", instead of reading the row
> list the suite prints — while quoting *"check every verb's rows BY NAME"* as
> the lesson being applied.
> 🎯 **THE OUTCOME WAS STILL RIGHT, FOR A DIFFERENT REASON:**
> `diskbasic-acceptance` is one of the EIGHT BATTERY-EXCLUDED targets, so those
> three rows ran only when someone ran it by hand. `diskascii-acceptance` is in
> the battery, so it is genuinely new coverage — of the *frequency*, not of the
> *verbs*. And the reach allowlist was right all along: `check_probe_reach`
> scans the Makefile, and a probe SPAWNED BY ANOTHER PROBE is invisible to it
> *a static gate cannot see a computed path*. It runs **all three even when one is red** — `make` would stop at the
> first, and one failure hiding the other two is how a denominator goes missing.
> A negative control (`DISK_DSK=/nonexistent`) confirms all three are attempted
> and the target still exits non-zero.
> 🔴 **AND THE FIRST CUT WAS INVISIBLE TO THE GATE THAT CHECKS REACHABILITY.**
> It looped over bare names and built `probes/disk/$p.py` at runtime;
> `check_probe_reach.py` scans the Makefile TEXTUALLY for `probes/.../name.py`,
> so it still reported all three as unreached. **The target worked and the gate
> could not see it.** The paths are spelled out in the loop list now. A path a
> gate would have to EXECUTE the Makefile to learn is a path that gate does not
> know about.

➡️ **THAT LEAVES STEP 10 `OPEN`**, still behind the RAM lever Joost has filed,
and step 13's bulk.

### 6.6av 🔑 STEP 13 IS NOT "MOVE 1895 B OF TENANT" — THE PORTED VERBS STILL MAKE A THREE-ROM ROUND TRIP (D-DIRVERBTRIP, 2026-09-21)

§6.2's table describes step 13 as *"the `sub.rom` disk-only tenants (2178–3708 B,
§0.2): `fatprim`, `dirverb`, `fcbname`, and BLOAD's / SAVE's disk arms"*, and
`evidence/subdisk_census.py@75c35e018` brackets the cost at **1895 B LOW / 3689 B HIGH**.
Both are about SIZE. Reading the code first says the interesting quantity is
somewhere else.

🔴 **THE FIVE VERBS ALREADY IN `disk.rom` STILL CROSS THREE ROM BOUNDARIES.**
`hk_kill`, `hk_name`, `hk_copy` and the `FILES`/`LFILES` pair each do
`ld ix,dirverb_op / call calbak` — **back into main**, which does
`ld ix,…SUBROM_IDX_DIRVERB / jp subrom_call` — **on into the sub-ROM**, where the
tenant does the FAT work in MAIN's buffers. `hk_name` additionally calls back to
`main_fat_mount` and `main_fat_find`. So a `NAME` is
`main → disk.rom → main → sub.rom`, five times over the verb.

🎯 **AND THE REASON IS HISTORY, NOT DESIGN: THEY WERE PORTED BEFORE `disk.rom`
HAD A FAT ENGINE.** Phase 3 moved those bodies in 2026-09-15; steps 9, 11 and 12
gave `disk.rom` its own `fat_mount`, `fat_find`, `read_sector`,
`fatprim_write_sector`, `FAT_DBUF` and `FWR_DIRSEC`/`FWR_DIROFF` afterwards. The
call-backs are now removable, and **that** is what step 13 is: not relocating a
tenant, but deleting the round trip that keeps it alive. `dirverb_tenant` falls
out at the end rather than being carried across.

⚠️ **SIX OF THE EIGHT OPS ARE REACHED FROM `disk.rom`; TWO ARE NOT.**
`DISKOP_SEL_DSKO` and `DISKOP_SEL_DSKI` are called from MAIN
(`basic/str-engine.asm`), so the tenant does not empty out completely and the
slice must not assume it does.

🛑 **THE BLOCKER IS §6.6q's, AT A NEW ADDRESS, AND `docs/ram-map.md` FOUND IT IN
SECONDS.** `disk.rom`'s `FWR_DIRSEC` is **`$E552`** and main's is **`$E9F7`** —
different cells. So a local `fat_find` records the directory entry in `$E552`,
and the stamp must read it back **after main has run `fname_expr` for the NEW
name — arbitrary BASIC expression evaluation — through a call-back.** The map
says what is underneath: `$E542..$E555` is main's `GFX_D*` DRAW block.
⚠️ A string expression will not run `DRAW`, so this is unlikely rather than
impossible — and "unlikely" is the standard this project has twice paid for
accepting. It is the same question step 10 asks: **what of `disk.rom`'s state
survives main running in between?**

➡️ **THE DESIGN THAT AVOIDS THE QUESTION ENTIRELY — order, not RAM.** Nothing
needs to survive a call-back if no call-back happens in the window:

1. `fname_expr` + `pdfcb_resume` for the OLD name (call-backs);
2. stash the OLD 11-byte 8.3 name in `disk.rom`;
3. parse `AS`; `fname_expr` + `parse_disk_fcb` for the NEW name (call-backs);
4. stash the NEW name, restore the OLD into `DISK_FCB_NAME`;
5. **local `fat_mount`, local `fat_find`, restore the NEW name, local stamp —
   with NO call-back anywhere in this run.**

That is correct by construction rather than by measurement, costs ~30 B in
`disk.rom`, and removes three call-backs from `NAME` alone. `KILL`, `COPY` and
`FILES` are the same shape with fewer names to juggle.

🔬 **AND IT HAS AN ACCEPTANCE TEST ALREADY**: `diskbasic-acceptance` has rows for
`KILL`, `NAME` and `FILES` by name, `copy-acceptance` carries COPY's eight
byte-for-byte rows, and `lptverb-acceptance` carries LFILES's.

💰 **WALLS, 2026-09-21, CLEAN TREE:** main page 1 75 B free, low region 32 B, sub
page 0 434 B, sub page 1 145 B, `disk.rom` 7842 B in 29 runs with the **largest
usable hole 2531 B at `$5602`**. The census's LOW bracket (1895 B) fits that hole;
the HIGH one (3689 B) does not. **Staging is forced by fragmentation**, exactly as
§6.2 said — but the first slice here is ~30 B, not 1895.

### 6.6aw 🟢 `NAME`'s DIR STAMP RUNS IN `disk.rom` — ONE ROUND TRIP DELETED (D-NAMESTAMP, 2026-09-21)

§6.6av's first slice, implemented. `hk_name`'s
`ld a,DISKOP_SEL_NAME_STAMP / ld ix,dirverb_op / call calbak` was a call-back
into MAIN that marshalled on to `sub.rom`'s `dirverb_tenant` — **two boundary
crossings for thirteen instructions**. `hkn_stamp` does it here.

| | before | after |
|---|---|---|
| `NAME`'s stamp | `disk.rom → main → sub.rom` | **local** |
| `sub.rom` page 1 free | 145 B | **188 B** |
| `disk.rom` free | 7842 B | 7814 B |
| main | unchanged | unchanged |

`tnt_name_stamp` is **deleted** — with the stamp local, nothing reached
`DISKOP_SEL_NAME_STAMP` from either ROM, and the dispatcher's bare fall-through
into it is now an explicit `jp dv_err` so an unrecognised op takes the error tail
instead of running whatever happens to follow.

🔴 **TWO NAMES IN THIRTEEN INSTRUCTIONS WOULD EACH HAVE BEEN A SILENT WRONG
ANSWER.** `disk.rom` declares `FWR_DIRSEC`/`FWR_DIROFF` **itself**, at
`$E552`/`$E554` — its own FAT's scratch, a DIFFERENT address from main's
`$E9F7`/`$E9F9` that `main_fat_find` writes. And the sub-ROM body being replaced
spells `FSECTOR_BUF`, which in THIS ROM is main's buffer at `$E5C0`, not ours at
`$E2A0`. Either spelling assembles cleanly; the first writes a valid sector at
the wrong offset and the second reads the wrong buffer. **Both are the class that
cost step 12 a day (§6.6ao)**, and the defence is the same: the entry location
arrives as a GENERATED alias, `main_FWR_DIRSEC=FWR_DIRSEC`, exactly as
`main_fat_mount`/`main_fat_find` already do, and the buffer is spelled
`FAT_DBUF`.

⚠️ **§6.6av's ORDERING PROBLEM IS NOT SOLVED — IT IS SIDESTEPPED, AND ONLY FOR
THIS SLICE.** Making `fat_mount`/`fat_find` local as well still requires their
result to survive main running `fname_expr` through a call-back, and §6.6av's
reordering fix would change the ORDER in which `NAME` evaluates and errors —
which `nameord-acceptance` exists to pin. So the mount and find stay as
call-backs, main's `$E9F7` stays the hand-off, and nothing new has to survive
anything. **Read that as the remaining work, not as a solved problem.**

✅ **DONE 2026-10-19 (D-ROMSIZE step 1), AND NOT BY THE REORDERING.** `hk_name`
mounts and finds with `disk.rom`'s own `fat_mount` / `fat_find` and the stamp
reads `disk.rom`'s own `FWR_DIRSEC` / `FWR_DIROFF` (`BDOS_DIRSEC` /
`BDOS_DIROFF`, `$E91C` / `$E91E`); `main_fat_mount`, `main_fat_find`,
`main_FWR_DIRSEC` and `main_FWR_DIROFF` left the generated ABI, and main's two
FAT shims went with their last other caller (AUTOEXEC.BAS's probe, now
`hk_auto`). The ORDER of evaluation and errors is unchanged, so
`nameord-acceptance` has nothing new to pin. §6.6av's blocker was an ADDRESS:
`$E552` sat in main's `GFX_D*` block. D-FATFLOOR moved this ROM's FAT cells to
`$E86A..$E9AB`, and `docs/ram-map.md` shows no main cell there, so the position
survives the `fname_expr` / `parse_disk_fcb` call-backs for the NEW name the way
`COPY`'s source state already does. ⚠️ What that rests on, checked by reading
rather than measured: of the expression-level disk paths main can run inside
that call-back (`INPUT$`, `EOF`, `LOF`, `LOC`, `DSKF`, `DSKI$`), none calls
`fat_find` or writes `FWR_DIRSEC` / `FWR_DIROFF` (`din_fill`'s `k47b2_seek`
mounts only when the geometry is unset; `hk_dskf` mounts and counts). A
`USR` routine can of course write anything.

🔬 **VERIFIED BY NAME:** `diskbasic-acceptance` 34/34 with its `NAME` row PASS,
`nameord-acceptance` and `namegate-acceptance` green, and `nodiskerr-acceptance`
13 rows / 0 divergences — including the face that broke here before,
`NAME … AS …` at an empty drive answering `Disk offline` rather than
`Syntax error`.

➡️ **`KILL`, `COPY` and `FILES` are the same shape**, each with fewer names to
juggle and the same `dirverb_op` call-back to delete.

### 6.6ax 🔴 FIVE MORE SHARED BODIES STILL SPELLED THE PER-ROM BUFFER NAME — AND NOW A GATE SAYS SO (D-NEUTRALSWEEP, 2026-09-21)

The `KILL` slice was next after §6.6aw, and it stopped one step in.
`fat_delete` is **not in `disk.rom`** — it lives in its own shared body,
`basic/fat-delete-body.inc`, which `disk.rom` does not include. Reading that
body before including it is what found this.

🔴 **IT SPELLS `FSECTOR_BUF` THREE TIMES IN CODE.** That is §6.6ao's defect
exactly — the one that cost step 12 a day — sitting one `include` away. And the
sweep it prompted says it is not one file:

| shared body | per-ROM names in CODE |
|---|---|
| `basic/fat-delete-body.inc` | 3 |
| `basic/fiawalked-body.inc` | 2 |
| `basic/fld-fill-body.inc` | 2 |
| `basic/format-body.inc` | 9 |
| `basic/randio-body.inc` | **15** |

**Thirty-one references, none of which has ever bitten**, because no ROM that
binds `FSECTOR_BUF` and `FAT_DBUF` to different addresses includes any of them
yet. Every one was one `include` away from a silent wrong buffer.

🔬 **ALL THIRTY-ONE ARE CONVERTED, AND THE PROOF IS THAT NOTHING MOVED.** In main
and sub the two names are one address, so a pure rename must leave the images
untouched — and it did: `zerobas-main-eu.rom` and `sub.rom` both came out
**byte-identical**. That is the control that separates "renamed" from "changed".

🛡️ **AND THE RULE IS A GATE NOW, NOT A MEMORY.** `make shared-body-check` gained
a second rule: **a shared body may not spell `FSECTOR_BUF` or `FWBUF` in code**,
and it names the neutral spelling to use. Three exemptions, each deliberate:
* **comments** — `fatio-body.inc` and `fatiow-body.inc` state the rule in prose
  and must go on naming the wrong name to do it;
* **`equ` definitions** — `basic/sysvars.inc` is where the names are BOUND;
* **the declaration files themselves**, including the generated ABI, whose job is
  to bind or import them.

Ten selftest arms, each with its negative control, and the plant is a real FILE
rather than a string: an arm that only exercised the regex would pass while the
file walk was blind, which is the shape that let the original defect through six
bodies.

⚠️ **AND THE GATE'S OWN SELFTEST TRIPPED ANOTHER GATE**, which is worth the line:
its planted body needs a temp directory, so `tools/check_temp_root.py` refused
the build until `probe_tmp` was imported at MODULE level. A function-local import
reads as *"reaches no chokepoint"* — a static scanner cannot see a runtime one
*a static gate cannot see a computed path*, the same class as yesterday's
Makefile loop.

➡️ **`KILL` IS NOW UNBLOCKED** and is the next slice: `basic/fat-delete-body.inc`
is neutral, every callee it needs (`fat_next_cluster`, `fat_write_fat_entry`,
`fatprim_write_sector`, `read_sector`, `fat_find`, `fat_mount`) is already in
`disk.rom`, and `hk_kill` needs no call-back in its window at all — the name is
in `DISK_FCB_NAME` before the mount, and the delete loop follows it directly. So
§6.6av's ordering question does not even arise for `KILL`.

### 6.6ay 🟢 `KILL`'s DELETE LOOP RUNS IN `disk.rom` — THE SECOND ROUND TRIP DELETED (D-KILLLOCAL, 2026-09-21)

§6.6ax left this one `include` away and it stayed that cheap. `disk/kernel.asm`
assembles `basic/fat-delete-body.inc` beside the primitive body it already had,
and `hk_kill`'s tail — `ld a,DISKOP_SEL_KILL / ld ix,dirverb_op / call calbak` —
becomes the tenant's own loop, running on this ROM's `fat_mount` and
`fat_delete`.

**What that call-back actually cost.** One `KILL` crossed
`main → disk.rom → main → sub.rom` and back: `hk_kill` called BACK into main
just so main could `subrom_call` on to `dirverb_tenant`, whose body then ran
sub-local FAT primitives that `disk.rom` has had since steps 9/11/12. The verb's
work never needed either of the two middle hops. `tnt_kill` is deleted, and with
it the `or a / jp z,tnt_kill` that opened the dirverb dispatcher — selector 0
now falls to `dv_err` with every other unrecognised op, as selector 1 already did
(§6.6aw). **`fat_delete` stays in `sub.rom`: `tnt_copy` still calls it.**

🎯 **NOTHING HAD TO SURVIVE A CALL-BACK, WHICH IS WHY THIS SLICE IS NOT
§6.6av's PROBLEM.** `NAME` had to keep `fat_find`'s result alive across main
evaluating a second filename expression; `KILL` has ONE name, it is in
`DISK_FCB_NAME` before the mount, and the loop follows the two parse call-backs
directly. So the mount and the find are local here without any of the ordering
argument `nameord-acceptance` exists to pin. **That is a property of `KILL`, not
a general result — §6.6av stays open.**

🔴 **`DISKOP_STATUS` IS WRITTEN ONCE, LAST — AND THE OLD CODE'S PRE-SET WAS
SAFE ONLY BY ACCIDENT.** `hk_kill` used to store 2 before the call-back, on the
stated reasoning that *"whether CF survives CALSLT is NOT among the things
D-XSLOTABI measured"*, and let the tenant overwrite it. That worked because the
tenant wrote the cell itself on every path it took. It is the same pattern that
made `NAME` answer `Syntax error` at an empty drive (`hkn_done`), where main's
`fat_mount` shim marshalled its own disposition through the shared cell in
between. With the loop local there is no in-between, and the pre-set is gone
rather than kept: the disposition is now decided in `A` and stored once.

⚠️ **ONE CONFLATION MOVES WITH THE CODE AND IS NOT FIXED BY MOVING IT.** A DSKIO
failure INSIDE `fat_delete`, after the mount and before anything was deleted,
still returns `C = 0` and reads as *"nothing matched"* — ERR 53 rather than an
I-O error. That is `fat_delete`'s own contract (one CF bit for three outcomes)
and separating it is the primitive-layer change D-DSKMSG declined to make. The
mount is split out ahead of the loop exactly as the tenant split it, which is
what keeps a disk-offline `KILL` answering `Disk offline`.

🔴 **`DISKOP_ERR` NEEDED NO NEW LINE, AND THAT IS A READING, NOT A GUESS.**
`dirverb_tenant` clears it on entry, so deleting the tenant from `KILL`'s path
could have left main's `disk_error` raising a stale code. It does not:
`basic/fat-prim-body.inc`'s `dc_result` writes the cell on BOTH arms — 0 on a
clean transfer, the mapped ERR code on a failure — and §6.6o put that mapping
outside the `IF DISK_BUILD` gate precisely so `disk.rom`'s local DSKIO path keeps
it. The tenant's `xor a` was belt-and-braces over a primitive that already
maintained the cell.

⚠️ **WHAT THIS DOES NOT BUY: A MAIN BYTE.** Both halves were already outside
main page 1 — the body in `sub.rom`, the caller in `disk.rom`. The gain is the
round trip and the second copy's reachability, the same currency §6.6aw was paid
in. Read the walls after the slice, do not predict them from it.

🔴 **AND `COPY` IS *NOT* "THE SAME SHAPE WITH FEWER NAMES" — SCOUTED AFTER
THE SLICE, AND THE HEADLINE §6.6aw AND §6.6ax BOTH CARRIED IS WRONG FOR IT.**
The good half first: every routine `tnt_copy` calls — `fat_mount`, `fat_find`,
`fat_delete`, `fat_dir_create`, `fat_open`, `fat_read_file_sector`,
`fat_flush_data_sector`, `fat_dir_update` — is in `basic/fat-prim-body.inc`,
which `disk.rom` already includes, and every cell its write cursor uses
(`FWR_SECIDX`/`FWR_CLUS`/`FWR_FIRST`/`FWR_BYTES`/`FWR_BUFLEN`, `FAT_FILESIZE`)
is ALREADY declared disk-local in `disk/equates.inc`. No new code has to move.

⚠️ **WHAT IS MISSING IS RAM, AND §6.6av'S QUESTION COMES BACK WITH IT.**
`COPY_SRC` (11 B), `COPY_CLUS` (2 B) and `COPY_LEFT` (4 B) are MAIN sysvars with
no disk-local twin. And `COPY_SRC` is not scratch: the whole reason
`DISKOP_SEL_COPYSTASH` exists is that `DISK_FCB_NAME` is the only 8.3 buffer, so
the SOURCE name must survive main evaluating the DESTINATION expression through
`fname_expr` — the very thing `KILL` avoided by having one name. **11 of those
17 bytes must live where main's expression evaluator cannot reach them**, which
is a disk-local RAM claim, not a scratch pick. `COPY_CLUS`/`COPY_LEFT` are live
only inside the copy loop, where no call-back happens, so those 6 bytes are free
to go anywhere.

🎯 **THE PRIZE IS BIGGER THAN `KILL`'s, THOUGH:** with `COPY_SRC` local the
stash becomes an `ldir` in this ROM and **BOTH** `dirverb_op` call-backs go, so
`hk_copy` loses the tenant entirely rather than one of two crossings. Acceptance
is `copy-acceptance`'s eight byte-for-byte rows.

### 6.6az 🟢 `COPY` LOSES ITS TENANT ENTIRELY — AND THE 17 BYTES COST NOTHING (D-COPYLOCAL, 2026-09-21)

§6.6ay's scout priced this at 17 B of disk-local RAM and a claim that would have
to be argued. **It was neither, and the reason is worth more than the saving.**

🎯 **THOSE THREE CELLS HAVE EXACTLY ONE CONSUMER IN THE WHOLE TREE — THE BODY
BEING MOVED.** `COPY_SRC`/`COPY_CLUS`/`COPY_LEFT` are declared in
`basic/sysvars.inc` at `$E080..$E090`, and grepping for them finds `sub/dirverb.asm`
and nothing else: main declares them and never touches them. So `disk.rom` does
not need a twin at a different address — it uses **the same address for the same
thing**, published through `tools/gen_resident_abi.py` UNALIASED, exactly as
`DISK_FCB_NAME` already is. The declaration stays in one file and arrives
generated, so it cannot drift.

⚠️ **AND THAT IS ALSO WHY `COPY_SRC` SURVIVES `fname_expr`, WHICH WAS THE REAL
QUESTION.** The scout was right that the eleven bytes must live where main's
expression evaluator cannot reach them — the whole reason
`DISKOP_SEL_COPYSTASH` existed. A main sysvar reserved for `COPY` alone IS such
a cell, by construction, and no argument is needed. A disk-local scratch pick
would have had to make one, against §6.6al's measurement that disk's
`SECTOR_BUF` window is 510/512 occupied by main cells.

💬 **IT ALSO ANSWERS JOOST'S QUESTION IN MINIATURE, AND ONLY IN MINIATURE.** He
asked whether main and `disk.rom` should use the same address for the same
thing. Here they do, at no cost — but only because these cells have one consumer
and no existing disk-side twin. The cells his question is really about
(`SECTOR_BUF` vs `FSECTOR_BUF`, `WBUF` vs `FWBUF`) have TWO live consumers each
and 416 B of accidental overlap; **nothing here settles those, and this section
is not a precedent for them.**

**What moved.** `hk_copy` made TWO `dirverb_op` crossings, one to stash eleven
bytes and one to run the copy, each going back into MAIN so main could marshal on
to `sub.rom`. The stash is an `ldir` here; the body is `hkc_body`, the tenant's
code verbatim less its `DISKOP_STATUS` store. Every routine it calls was already
in this assembly and every write-cursor cell it uses (`FWR_SECIDX`, `FWR_CLUS`,
`FWR_FIRST`, `FWR_BYTES`, `FWR_BUFLEN`, `FAT_FILESIZE`) was already disk-local.
`tnt_copystash` and `tnt_copy` are deleted with their two dispatcher arms.

🔴 **`hkc_body` RETURNS ITS DISPOSITION IN `A` RATHER THAN STORING IT**, and
that is the §6.6aw rule applied rather than restated: the tenant wrote
`DISKOP_STATUS` itself, `hkc_done` writes it too, and two writers on a channel
main's FAT primitives also marshal through is what made `NAME` answer
`Syntax error` at an empty drive.

💬 **`FAT_DBUF`, NOT `FSECTOR_BUF`.** The sub-ROM body's comments named the
per-ROM spelling three times. The primitives themselves are neutral since
§6.6ax, so only the prose was wrong — but it is the prose a copy-paste would have
believed.

🔬 **VERIFIED BY NAME:** `copy-acceptance` 8 rows / 0 divergences, differential
against the CF-3300 and byte-for-byte on content — including `c.big` at
2048 bytes, which is the multi-sector loop, and `c.self` / `c.wild` / `c.nodest`,
the three ERR 5 refusals.

➡️ **`FILES`/`LFILES` IS WHAT IS LEFT**, and it is NOT the same shape either:
`tnt_files` emits through `CHPUT`/`LPTOUT` and spells `FSECTOR_BUF` in CODE at
two sites. Scout it before pricing it.

### 6.6ba 🟢 `FILES`/`LFILES` FOLLOWS, AND STEP 13'S LAST ROUND TRIP IS GONE (D-FILESLOCAL, 2026-09-21)

The fourth and last of the ported disk verbs. `tnt_files` and its four helpers
(`df_entptr`, `df_emit`, `df_crlf`, `df_out`) move into `disk/kernel.asm` as
`hkf_body`, and `hk_files`' `ld ix,dirverb_op / call calbak` becomes a local
call. **`dirverb_tenant` now serves TWO ops instead of eight.**

🔬 **THE SCOUT FIRST, BECAUSE THIS ARC HAS PAID TWICE FOR SKIPPING IT.** Four
questions, four answers, all by grep before a line was written:
* `FAT_FIRSTROOT`, `FAT_ROOTSECS`, `FAT_DIRSEC`, `FAT_DIRREM` — **already
  disk-local** in `disk/equates.inc`; `name_cmp`, `fat_mount`, `read_sector` are
  in `fat-prim-body.inc`, already included; `FILES_HASPAT` is **already in the
  generated ABI** and `hk_files` already writes it.
* `FILES_ENTIDX` — main's, one consumer. ⚠️ **AND IT IS AN ALIASED CELL:**
  `basic/sysvars.inc` puts `IN_RDLEN` on the same address (`$E0FC`) with the
  stated argument that a listing and a file read are mutually exclusive.
  Publishing the address UNCHANGED keeps that argument intact; a disk-local twin
  would have created a second cell and quietly retired an exclusion nobody
  re-derived.
* `CSRX`/`LINLEN` — MSX **standard work-area** cells, re-declared in
  `disk/equates.inc` under the same rule `EXPTBL` is already under: a published
  constant cannot drift. `LPTPOS` is ours, so it goes through the ABI.
* `CHPUT`/`LPTOUT` — **reachable by a plain `call`**, and the proof was already
  in the tree: `calbak` does `jp CALSLT` to `$001C`, a page-0 BIOS entry, on
  every existing hook call-back. Page 0 holds the main ROM while BASIC runs.
  🔴 **DO NOT READ THIS ROM'S MSX-DOS SIDE AS A PRECEDENT** — `lstout_body`
  pages the BIOS in by hand (`pg0_mainrom_in`) because THERE page 0 is RAM. Two
  environments, one ROM; the DOS one nearly cost this slice a page-mapping dance
  it does not need.

🔴 **A PREDICTION WAS STATED BEFORE THE RUN AND IT MISSED.** `hk_kill`'s header
names the case that re-opens D-XSLOTPRICE 0c's interrupt finding: *"a phase-3
body that does long work in THIS ROM rather than inside a call-back."* `FILES` is
that body — a whole root-directory walk plus a `CHPUT` per character — and this
ROM's `read_sector` is a plain local `call dskio` where the tenant's crossed by
CALSLT, which hands interrupts back. **I predicted the clock would freeze and
that an `ei` on entry would be needed.** Measured either side of the move with
`evidence/filesei_probe.py@75c35e018`: a bare `FILES` over `disk/test720.dsk` advanced
`TIME` by **4 frames BEFORE and 4 frames AFTER**. No `ei` is shipped, on the same
rule `hk_kill` settled: a byte whose measured effect is zero should not be.

🎯 **AND "4 = 4" ONLY MEANS SOMETHING BECAUSE THE INSTRUMENT CARRIES ITS OWN
CONTROLS** — *no change* is also exactly what a dead fence prints. Measured in the
same run: an empty window reads **1** (the floor: two `TIME` samples with only a
`PRINT` between them), `FOR I=1 TO 60` reads **15**, `FOR I=1 TO 240` reads
**59**. The fence sits at its floor across nothing, grows with the work and
scales linearly. A frozen verb would read the floor; `FILES` reads 4 in both
builds. ⚠️ **The BEFORE build is the subject's own positive control**: its
sector reads crossed by CALSLT, so its reading IS this verb's interrupts-on
figure, and the AFTER build matches it.

⚠️ **THE PROBE'S FIRST CUT REFUSED, AND THAT WAS THE RIGHT ANSWER.** Its control
loops were sized by guess (500 and 2000); the second never finished inside the
capture window, so two of three fences printed. It exited 2 rather than reporting
the two it had. The loops are sized off the first reading now, and the counts are
VARIABLES — the first cut hard-coded them twice, in the program and in the print
label, so resizing left the label naming inputs the run had not used.

🔴 **`hkf_body` USES `DISKOP_STATUS` AS WORKING STATE, AND THAT IS NOT THE
§6.6aw VIOLATION IT LOOKS LIKE.** The once-and-last rule exists because main's
FAT primitives marshal their own disposition through the same cell, so a SECOND
writer can land between yours. No call-back happens after `hkf_run`, so no shim
runs and the cell is exclusively ours for the walk — and `df_end` must READ it
back to know whether anything was emitted (D-DFEND's conditional `LPTPOS` store).
The seed and the `df_do_emit` store therefore stay.

💬 **THE TENANT'S FILE HEADER WAS REWRITTEN, NOT PATCHED.** It described *"the
disk I/O bodies of the directory verbs KILL and NAME"*; all five have left, and
what remains is `DSKO$`/`DSKI$` — raw sectors, not directory verbs. It also had
an ORPHANED `; --- NAME "old" AS "new" ---` block sitting above `dv_err`, left by
§6.6aw. ➡️ **Filed, not done:** the tenant, its file, `dirverb_op` and
`SUBROM_IDX_DIRVERB` still carry the directory-verb name. Renaming them crosses
the sub-ROM index, the resident ABI and main's veneer, so the name is DOCUMENTED
rather than half-changed.

💰 **sub page 1 439 B → 706 B free**, `disk.rom` 7528 → 7279 B, main unchanged
(2026-09-21, clean tree). Across step 13's four slices sub page 1 went
**145 → 706 B**.

🔬 **VERIFIED BY NAME:** `diskbasic-acceptance` 34/34 with its `FILES` row, and
`lptverb-acceptance`'s 46 rows — which is where `LFILES` actually lives;
`diskbasic-acceptance` has no `LFILES` row and never did.

➡️ **WHAT IS LEFT OF STEP 13 IS NOTHING** — `DSKO$` and `DSKI$` are called from
MAIN, not from a hook, so they have no round trip to delete. The residual is the
RENAME above, and it is cosmetic.

## 6.7 🔍 GAP ANALYSIS — zerobas AGAINST THE MEASURED PROTOCOL (D-HOOKCENSUS, 2026-09-19)

> 🏗️ **RULED BY JOOST, 2026-09-20: *"I think the answer to Two is obvious: we do
> as the reference does."*** The gap table below was put in front of him to
> decide, and this is the decision. **The FAT12 engine and the loader's sector
> loop move OUT of main and INTO `disk.rom`**, so that mount, directory search,
> FAT walk and transfer all live where the reference keeps them, reached through
> one claimed cell. Rows 2, 5 and 6 of the table are no longer open questions;
> they are the work.
>
> ➡️ **This supersedes the "clean middle path"** of
> `docs/archive/disk/spec-diskbasic-relocation.md`, whose rejected alternative — *"move
> all disk-BASIC incl. `fat.asm`, ~5 KB, drop the interop"* — is now the chosen
> one. That spec's own escalation rule said reversing its decision must go to the
> user; it went, and this is the answer.
>
> ⚠️ **WHAT THE RULING DOES NOT BY ITSELF SETTLE.** "As the reference does" is
> about WHO OWNS WHAT, not about copying every implementation detail. The
> reference installs ~96 B of RAM-resident code at boot (§6.6ac); whether a
> faithful `disk.rom` needs its own equivalent is a separate question this ruling
> does not answer, and row 8 stays open until it is measured against a real
> design rather than assumed either way.
>
> 🔴 **AND THE FIRST STEP IS BLOCKED BY SOMETHING ELSE NOW — A KNOWN DEFECT,
> NOT A MYSTERY (§6.6ag).** The row was installed and run against a full battery
> the same day: 129/132, with the only behavioural red being
> `stop-trap-acceptance` and the other two a stale knife pin. That row has no
> robust green on EITHER build, because the property it asserts is not
> implemented. **Fixing that divergence is the unblock, and it is ordinary
> BASIC-fidelity work with a measured oracle.**
>
> 🟢 **AND THE THING THAT USED TO BLOCK IT NO LONGER DOES (§6.6af,
> 2026-09-20).** The move needs `$FE5D` claimed, and §6.6t recorded that claiming
> ANY new hook cell reddens `stop-trap-acceptance`'s
> `E_rearm_under_held_key_refires`. Its own advice was to doubt the ROW first;
> doing so showed the row reads RED on the UNMODIFIED ROM at 15 of 20 timing
> configurations and green only at the schedule the gate happens to use. **The
> obstacle is withdrawn, and no step-9 work may cite that row in either
> direction.** What it did expose is a real BASIC divergence — zerobas does not
> re-fire under a held Ctrl-STOP at all — filed separately.
>
> 🟢 **AND IT CUTS THE RIGHT WAY FOR THE DISKLESS COMBO** (Joost, same day: a
> VG-8020 plus a Philips NMS disk cartridge is a valid machine, and diskless
> zerobas plus that cartridge should work the same). With no disk implementation
> left in main+sub, a foreign cartridge's own Disk BASIC claims the hooks and
> runs — which is §0.0's point (3), reached for free rather than defended.

`docs/archive/disk/expansion-protocol.md` §8 describes how `LOAD` works on the reference.
This is the other half: **what zerobas does, and whether the difference matters.**
Reference-side values are cited to §8; our side is either measured on our own
machine or cited to our source. ⚠️ **The table proposed no redesign** — it was
written to put the shape in front of Joost, and the ruling above is what came
back.

🔴 **AND THE HEADLINE IS THAT THE TWO ARCHITECTURES ARE INVERTED — BY AN EARLIER
DECISION, NOT BY OVERSIGHT.** The reference puts mount, directory, FAT and the
sector loop in its disk ROM and calls it once. zerobas puts the FAT12 engine and
the loop in MAIN (`basic/fat.asm`, `basic/cload.asm`) and uses the disk ROM as a
**pure sector transport** reached by `CALSLT $4010` (DSKIO). That is exactly the
committed **Depth-A** plan of `expansion-protocol.md` §4b/§5, chosen so our loader
can drive a FOREIGN disk ROM. Step 9 is the proposal to invert it back.

### The hook census, measured on BOTH machines the same way

`evidence/hookcensus_probe.py@75c35e018` reads the first byte of all 118 published slots
after boot and classifies `F7` (claimed) against `C9` (bare). Run on the
reference and on `C-BIOS_MSX1_EU_BASIC_DISK`, which wires our own `build/disk.rom`
(verified by hash, not assumed).

🔑 **The reference claims 35; we claim 18; and OUR 18 ARE A STRICT SUBSET.**
There is not one cell we claim that the reference leaves bare. The 17 it claims
and we do not are `$FD9F`, `$FE4E`, `$FE58`, **`$FE5D`**, `$FE62`, `$FE71`,
`$FE76`, `$FE80`, `$FE85`, `$FE8A`, `$FE99`, `$FE9E`, `$FEA3`, `$FEAD`, `$FEB2`,
`$FEB7`, `$FFAC`.

🔎 **AND THE CENSUS FOUND SOMETHING READING THE TABLE COULD NOT.** `hook_tab`
has 17 rows but 18 cells are installed: `$FFA7` (HPHYD) is written directly by
`disk/init.asm`, outside the table, for the PROVIDER direction so a foreign host
reaches our DSKIO. Benign and documented — but it is why the census was taken
instead of counting table rows. A table is an intention; a census is the machine.

*Controls: a two-sided known-answer pair on EACH machine — on the reference
`$FD9F` must be claimed (§2 observed its stub) and `$FE67` must not (§6.6v); on
ours `$FE7B` must be claimed and `$FE5D` must not (`disk/kernel.asm` records that
row as built and BACKED OUT). One arm alone would miss a reader wrong in the
other direction.*

### The gap table

| # | element | REFERENCE (§8) | ZEROBAS | MATTERS? | why |
|---|---|---|---|---|---|
| 1 | hook cells claimed | 35 of 118 | **18**, a strict subset of the reference's | 🟢 **NOT A GAP** | nothing we claim is claimed by nobody else; the sets are nested, not divergent |
| 2 | the file-verb crossing | `$FE5D`, claimed, once per operation (§8.2) | **not claimed at all** — `H_FOPEN` was built and backed out | 🔴 **BLOCKING** | the reference's shape has no other entry point; §6.6t's parked correlation currently reddens a row on any new claim |
| 3 | what crosses | an open MODE in `DE`, buffer in `HL`, name block via `BC` (§8.2) | per-sector DSKIO calls: drive/sector/count/buffer per MSX2 TH §5 | 🟡 **COSTS TIME** | one crossing per operation versus one per sector; §6.2c priced the arithmetic |
| 4 | verb selector | none — `LOAD`/`MERGE`/`BLOAD` indistinguishable (§8.2) | one claimed cell PER VERB | 🟢 **NOT A GAP, and cheaper than planned** | §6.6m's "selector" turns out to be unnecessary: a mode byte suffices |
| 5 | who owns the loop | the disk ROM, mount through sector transfer (§8.3) | **main** — `basic/cload.asm` `disk_prog_load`, `basic/fat.asm` | 🔴 **BLOCKING** | this IS step 9; D-DPLMOVE built the move and backed it out |
| 6 | who owns FAT/directory | the disk ROM | **main** (`basic/fat.asm`, loader-side engine over DSKIO) | 🟡 **COSTS BYTES** | the Depth-A choice — 🔴 but see the correction below: its stated justification is already assessed as theoretical |
| 7 | shared work-area contract | ~38 cells read, 22 written; two 13-byte name blocks (§8.4) | private: `DISKOP_OP`, `DISKOP_ERR`, `FAT_DBUF` and friends | 🟢 **NOT A GAP today** | we own both sides, so the contract is ours to pick; it matters only for the PROVIDER direction |
| 8 | RAM-resident code | **four** clusters the disk ROM installs, **~96 B of span** (§6.6ac); a fifth is the BIOS's inter-slot stub | **3 bytes** — `$F37D` gets `JP bdos_entry` at INIT (`disk/init.asm`) | 🟡 **COSTS BYTES IF WE INVERT** | we are not at zero, but ours is a dispatch vector for a foreign host, not logic that runs during our own load |
| 9 | hand-back during a transfer | none; page 1 goes `0-0` → `3-1` → `0-0` (§8.3) | n/a — main never leaves, so there is nothing to hand back | 🟢 **NOT A GAP** | a consequence of row 5, not an independent difference |

### What this changes about step 9

🟢 **Two things got CHEAPER.** Row 4: no verb selector is needed, so §6.6m's
shape costs a mode byte rather than a dispatch. Row 1: our claimed set is already
a subset of the reference's, so adopting `$FE5D` widens it in the direction the
reference already went rather than inventing a cell.

🔴 **Two things are confirmed BLOCKING, and they are the same slice.** Rows 2
and 5 are one change: claim `$FE5D`, move the loop below it. Row 2 is blocked by
§6.6t's parked correlation on `stop-trap-acceptance`; row 5 is the slice
D-DPLMOVE built and backed out.

⚠️ **And one thing is a genuine NEW cost nobody had priced (row 8).** RAM-resident
code is a different budget from ROM, and `wall-assertion-check` covers ROM only —
so its absence could never have been caught by a gate. We are not at zero (the
`$F37D` vector exists), but nothing in our design runs from RAM during a load.

### 🔴 CORRECTION (Joost, 2026-09-19): THE INTEROP COUNTERWEIGHT IS ALREADY DEAD

This section first justified row 6 as *"what keeps a foreign disk ROM drivable"*
and closed by calling the inversion a trade between two live directions. **Joost:
*"I thought we already let go of driving a disk ROM without basic…"*, and the
record is on his side.** `docs/archive/disk/spec-diskbasic-hook-rearchitecture.md` §Phase 4
already settled it, quoting him on 2026-09-15:

> *"in practice I'd think any external cartridge providing a disk also provides
> disk basic"* — and earlier, *"this seems a theoretical situation"*.

and concluding that with a foreign cartridge present **its** Disk BASIC claims the
hooks and runs, whichever ROM our FAT sits in — ordinary MSX behaviour, not a loss.
**So "interop with a DSKIO-only disk ROM" describes hardware that does not exist
and is NOT a reason to keep the FAT in BASIC.** That spec further records that
`basic/fat.asm@5aacc09:11`'s *"disk-ROM-INDEPENDENT"* and the relocation spec's *"the
NECESSARY PRICE of the universal sector interface"* **rest on it and are
overstated**, with the correction **filed and awaiting Joost**.

🎯 **I cited those two documents' stated rationale without checking whether it
had been superseded** — and it had been, four days earlier, by the person I then
described as owing a decision on it. That is the same failure this arc keeps
paying for: treating a document's justification as current because it is written
down.

➡️ **WHAT IT CHANGES.** The inversion has **no interop counterweight**. What
still bears on where the FAT lives is the CHARTER, and only for our own primary
deployment, where our disk ROM is the one present: *we reimplement MSX1 BASIC, so
we implement its disk verbs* — the FAT is in BASIC because we wrote the verbs, not
because of interop. So rows 2 and 5 are not a trade against a second direction;
they are an ordinary cost/benefit against §6.6t's blocking correlation and the
size of the move.

⚠️ **WHAT THIS SECTION STILL DOES NOT DO.** It does not propose the inversion or
price it in bytes. And the filed correction to `basic/fat.asm@5aacc09:11` and the
relocation spec is still open — this section does not close it, it only stops
re-importing the claim they overstate.

### 6.6bb 🔬 STEP 10's INTERFACE, MEASURED — THE CHANNEL VERBS CROSS AT EIGHT CLAIMED CELLS, PER BYTE FOR THE DATA (D-CHANHOOK, 2026-10-01)

§6.2's open list said the hook cells for `PRINT#` / `INPUT#` / `CLOSE` were never
measured; only `$FE5D` was. Two probes now measure them.
- **The counter.** [`evidence/chanhook_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/chanhook_probe.py)
  → [`chanhook_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/chanhook_run.out) uses D-HOOKCOUNT's
  instrument: an entry counter on every published slot, nothing read, nothing
  followed. The `quiet` baseline fired and `FILES` moved `H_FILE` only.
- **The classifier.** [`evidence/hookclaim_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/hookclaim_probe.py)
  → [`hookclaim_run.out`](../../evidence/hookclaim_run.out) reads ONLY the first
  byte of each slot: `F7` claimed, `C9` a bare `ret`.
- Every case paired a small (40 B, 1 sector) with a large (4000 B, 8 sectors)
  transfer, so per-byte, per-sector and per-operation counts separate.

| cell | small → large | shape | CF-3300 | zerobas |
|---|---|---|---|---|
| `$FE5D` (H.NULO) | 1 → 1, every OPEN | per OPEN | CLAIMED | CLAIMED |
| `$FE58`, `$FE62`, `$FEB2`, `$FEB7` | 1 → 1 | per OPEN/CLOSE | CLAIMED | `ret` |
| `$FE4E` | 2 → 41 | per channel STATEMENT | CLAIMED | `ret` |
| **`$FE85`** | **40 → 4000** (`PRINT#`) | **per BYTE out** | CLAIMED | `ret` |
| **`$FE8A`** | **40 → 4000** (`INPUT$`) | **per BYTE in** | CLAIMED | `ret` |
| `$FE9E`, `$FEA3` | EOF / LOF only | per call | CLAIMED | `ret` |
| `$FFCF`/`$FFD4` | read 6 → 13, write 23 → 37 | per SECTOR | `ret` | — |

🔮 Predicted before the run: OPEN once at `$FE5D`, a claimed cell per byte for
`PRINT#` and for `INPUT$` (MERGE's `$FE8A`, §6.6ap), and a per-sector cell moving
~+7. All hit, except the WRITE side's sector count: +14 for 7 more sectors, two
entries a sector.
🎯 **WHAT IT PINS FOR STEP 10.** The reference's main ROM hands every channel
operation to the disk ROM at a claimed cell: the open and close, each statement,
each BYTE, EOF and LOF. The sector loop behind the byte cells never crosses back
(`$FFCF` is a bare `ret` there, a per-sector notification). Of those eight cells
zerobas claims one. So step 10 is not "move OPEN". It is **the byte I/O behind
`$FE85`/`$FE8A`, with the channel's sector state living on the disk side**, which is
§6.6an's RAM question with a measured shape. The per-byte crossing is ON-PAR by
§6.2c (0.20× the reference's own per-byte cost).
⚠️ The cell NAMES are not asserted here. Only counts and first bytes were read;
§6.6v's lesson (a name identifies A verb that uses a cell, not the only one) holds.
⚠️ The claimed-slot totals match §6.6v's census: CF-3300 **35**, zerobas **19**.
Every cell zerobas claims, the CF-3300 claims too.

### 6.6bc 📐 A STEP-10 DESIGN THAT DISSOLVES §6.6an's RAM BLOCKER — THE CHANNEL IS A BDOS FCB, AND ITS BUFFER IS THE BASIC FCB's RECORD (proposal, 2026-10-01)

§6.6an blocked step 10 on RAM: *"a channel holds its sector between
statements, and there is nowhere to put it"*. That premise assumed OUR shape, a
live 512 B sector per channel. The reference's shape, assembled from measured
facts, does not need one.

**MEASURED** (each with its reading):
1. A BASIC FCB is 265 B: 9 header + a 256 B RECORD at +9. Header +0 is the mode,
   +4 the device, **+6 the buffer position** (`00 → 02 → 03` after `"AB"`,
   `"ABC"`). D-FCBSHAPE step 1, `fcbfields_run.out`.
2. Its +1..+2 is a POINTER into the disk work area (`$DEB5` on the CF-3300).
   The per-channel blocks there stride **37 B** (`$DEB6` → `$DEDB`), and hold the
   typed 8.3 name. D-DUPOPEN's scan, `fcbname_stride.out`.
3. The data crosses the hook PER BYTE (`$FE85` out, `$FE8A` in). The sector
   work is on the disk side and never crosses back. §6.6bb.

**INFERRED, TO BE MEASURED BEFORE IT IS BUILT ON.** 37 B is the size of a
CP/M-style BDOS FCB (name, extent, record fields). The reading is that the disk
ROM keeps one BDOS FCB per channel and moves the 256 B record with BDOS block
I/O: the byte hooks fill or drain the record at +6, and a full or empty record
costs one block transfer. That would put the 512 B sector cache in the DISK
ROM's work area, used only INSIDE a crossing. Nothing needs to survive between
statements except the record, which the FCB already holds.

🎯 **WHY THIS FITS zerobas NOW, AND DID NOT IN SEPTEMBER:**
- D-FCBSHAPE S1+S2 gave every channel the 265 B block, with the record at +9.
- `disk.rom` already carries a BDOS FCB layer from the BDOS-parity work:
  `bdos_create`, `bdos_seqwrite`, `fopen_fill_body`, block read/write
  (`wrblk_body`, `rdrnd`/`wrrnd`).
- So the per-channel disk state becomes a 37 B BDOS FCB in `DSK_ENGTAB` (today
  a 50 B row of OUR engine globals). The byte I/O is `disk.rom` claiming
  `$FE85`/`$FE8A`.

**WHAT FALLS OUT, IF THE INFERENCE HOLDS:**
- (a) **RAM:** 15 × (50 − 37) = **195 B** of disk-machine reserve returns.
  The disk build would then LEAD the CF-3300's boot FRE instead of trailing by
  76 B.
- (b) **The s.case rule is free:** the verbatim name lives in the BDOS FCB, as
  the reference's does, which is the home Joost's 09-27 ruling expected. That
  would answer the pending 165 B question for free.
- (c) **Main bytes:** main's disk-channel byte path (the `fat_io_*` shims,
  `fch_select`'s save/load for disk channels, the write-back flush), the FAT
  tenant's channel half and the seqio tenant's disk half go. D-CHANHOOK's crude
  count puts ~800 B of main code on disk-channel paths (`files.asm` ~600,
  `field.asm` ~180), before callees.
- (d) **`VARPTR(#n)`'s header** (+0 mode, +6 position) becomes real, closing
  D-FCBSHAPE's LEFT list.

**SLICES, each shippable alone and each measured first:**
- **S10.0** — measure the inference: after OPEN on the CF-3300, does the 37 B
  block change at record boundaries (every 256 bytes) or per byte? That is a
  PEEK of work-area RAM, which is permitted. The answer decides the rest.
- **S10.1** — `PRINT#` to a disk channel: `disk.rom` claims `$FE85`, fills the
  record at +6, and on 256 writes the block through its BDOS layer. CLOSE
  flushes.
- **S10.2** — `INPUT#`/`INPUT$`/`LINE INPUT#`: `disk.rom` claims `$FE8A` and
  drains the record, refilling by block. The seqio rules (Ctrl-Z soft end,
  CR-LF, the numeric-item peek) move with it. **D-INPQUOTE2's peek falls into
  this slice.**
- **S10.3** — OPEN/CLOSE/EOF/LOF through their claimed cells. The engine row
  becomes the BDOS FCB, and the old globals' swap retires.
- **S10.4** — RANDOM (`GET`/`PUT`/`FIELD`): the record already IS the FIELD
  buffer, so the block read/write is the whole of it.

⚠️ **THE DISKLESS MACHINE is untouched.** Device and cassette channels never
cross; they stay main's, as on the reference, whose main ROM owns
`CRT:`/`LPT:`/`CAS:`. That is why the byte hooks, not main's verbs, are the
seam.

✅ **S10.0 ANSWERED (2026-10-01) — BLOCK I/O, AS INFERRED. THE DESIGN HOLDS.**
With a real RUN→capture budget (`run_gap`), both directions read cleanly
([`fcbblock_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fcbblock_run.out),
[`fcbblock_read.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fcbblock_read.out)).
- **Write:** header +6 cycles 0..255 per byte. The 37 B FCB changes ONLY when a
  record FILLS (at 256 and at 512): the file size (+16..+19) goes 256 → 512,
  the random record (+33..+36) advances by 256, and the cluster fields
  (+24..+29) are set on the first flush.
- **Read:** the FCB changes only when the NEXT record is fetched (at 257 and
  513). The random record reads 512, then 600: the file's end, after a short
  last block.
- The record-size field (+14..+15) is 1, so the FCB counts BYTES, and one
  transfer moves a 256 B record. That is MSX-DOS block I/O on a record-size-1
  FCB. Nothing in the FCB moves per byte.
📐 **SLICE ORDER CORRECTED (2026-10-01, from reading the code, not measured):**
- **S10.1 cannot be "PRINT# alone".** Main's `fat_io_putbyte` buffers into
  `FAT_DBUF` under main's own `FWR_*` engine globals. Those exist only because
  MAIN's OPEN created the file, so the byte path cannot move unless the
  per-channel state is the disk side's FROM OPEN.
- `disk.rom`'s BDOS layer is the natural home, but today it is **single-file
  by its own header** (`disk/driver.asm`, `bdos_entry`):
  - one file open at a time;
  - the position lives in the global FAT iterator;
  - the FCB's extent, record and cluster fields are a documented divergence,
    never written.
- The reference keeps exactly those fields live per channel. S10.0 saw +16..19
  (size), +24..29 (clusters) and +33..36 (random record) move at each record
  boundary.
- **So the order is:**
  1. **S10.A** — make the BDOS engine FCB-STATEFUL: position and cluster
     fields in the FCB, not in globals, and several FCBs open at once. Gate:
     `bdos-acceptance` must stay byte-exact against the stock oracle, and its
     FCB-field allowlist SHRINKS as the fields become real.
  2. **S10.B** — the vertical slice: OPEN FOR OUTPUT (FMAKE on the channel's
     FCB in `DSK_ENGTAB`), PRINT# (the record at +9, `+6` the position, WRBLK
     of 256 at a full record), CLOSE (the partial record, then FCLOSE).
  3. **S10.C** — the input side: OPEN FOR INPUT, `INPUT#`/`INPUT$`/`EOF`/`LOF`
     on RDBLK. D-INPQUOTE2's peek belongs here.
  4. **S10.D** — RANDOM. ✅ Built 2026-10-15, ahead of S10.C: OPEN RANDOM,
     GET / PUT and CLOSE run in disk.rom (`hk_frnd`, `hk_dget` on H.DGET
     `$FE80`, `hk_chclose`), and the `, recno` parse moved with them -- the
     CF-3300 enters H.DGET with the record still unevaluated. TODO.md
     D-ROMSIZE ("S10.D BUILT") is the current record.
  5. **S10.E** — retire main's engine globals and the FAT tenant's channel
     half. 🟡 **Channel half BUILT 2026-10-19** (drafted in a worktree: build,
     pins and unit tests only, the emulator suites not yet run): LOF and LOC of
     a disk channel, every mode, are answered by `disk.rom` from the channel's
     FCB row through `H_CHIN` ops 6 / 8 (`din_lofloc`, `disk/fat.asm`; the
     reference's `$FE9E` / `$FE99`, kept on one cell like S10.C's EOF), out in
     DE:HL. With main's LOF / LOC mirror (`FAT_FILESIZE` / `FWR_BYTES`, kept by
     `dout_mirror` and the sub-ROM's `t_fch_load`) gone, so is the channel
     switch it was the last job of: `fch_save_active`, `fch_load_ctx`,
     `fch_claim`, `chan_gate`'s flush arm, `chan_restore` / `chan_restore_st`,
     fatprim row 22 (now `fp_stash_ok`), and `hk_claim_status`'s
     FCH_ACTIVE-zeroing dodge. `fch_select` is `FCH_ACTIVE := ch` plus the
     `FCH_MODE` mirror; `FCH_ACTIVE` keeps its cross-ROM meaning (0 = SAVE ,A
     / BSAVE's stream, `fch_park`). RANDOM's LOC stays main's `FCH_RECNOS[ch]`
     int, as before. TODO.md D-ROMSIZE carries the record. LEFT: main's own FAT
     scratch (the `FCH_STATE0` span) serves BLOAD / BSAVE's tenant and
     `autoexec_run`, which are not channels -- the BSAVE-to-disk item's.
     (2026-10-19: `autoexec_run` and BSAVE have left it -- the note below and
     §6.6bd; the span now serves BLOAD's sub-ROM tenant alone. Later that day
     BLOAD's disk load left too, §6.6be: no code names the span.)
     🟡 **2026-10-19, the next pieces (drafted in a worktree, build / pins /
     unit tests only):** AUTOEXEC.BAS's boot probe is `disk.rom`'s `hk_auto`
     (H_FOPEN, `FOPEN_SEL_AUTO` = `$58`: stage the name, mount, find, the size
     test; main keeps the gate and the load + RUN), so `autoexec_run` no longer
     touches main's FAT scratch; `NAME` finds with `disk.rom`'s own FAT (§6.6aw's
     ✅ note); main's `fat_mount` / `fat_find` shims and fatprim rows 2 / 3 are
     retired. `fch_select` is now `FCH_ACTIVE := ch`, A = the mode: its
     `FCH_MODE` store and the three re-reads after it went, with OPEN's failure
     clears and CLOSE's / cold start's -- `FCH_MODE` is OPEN's provisional cell
     only, written before every read.
- S10.A is the prerequisite and can be built and gated on its own, with no
  BASIC-visible change.
- 🔴 **AND THE "SINGLE-FILE" PREMISE ABOVE WAS HALF WRONG, CORRECTED THE SAME
  NIGHT.** The one-file header is `disk/driver.asm`'s MINI layer, the read-only
  subset BLOAD uses. The kernel's CANONICAL FCB entries are a different layer:
  WRBLK `$47BE`, RDRND `$4788`, WRRND `$4793` and WRABS `$4720` are what
  `bdos-acceptance` drives byte-exact against the stock ROM. They keep NO state
  between calls. `wrblk_body` re-mounts, finds the directory entry by the FCB's
  own name and positions from the FCB's random record and record size every
  call; its M29 cursor lives only within one invocation. Its FCB fields already
  match stock except +20/21 (date), +24 and +25 (the allowlist). So those
  entries are multi-file by construction, at the price of a directory lookup per
  call: per 256 B record under S10.0's shape, which is on-par territory.
  ➡️ **S10.A SHRINKS to a proof, not a rewrite:** a BDOSX case that alternates
  WRBLK and RDBLK-style calls on TWO FCBs, held byte-exact against stock. Then
  check which create/close/RDBLK entries the BASIC slices need exist at
  canonical depth or only in the mini layer (`bdos_rdblk` lives in driver.asm).
- 🔴 **AND THE PROOF FAILED ON OURS, FOR A REASON THAT IS NOT ALTERNATION
  (2026-10-01, D-WRBLKRS, [`disk_probe_wrblk_alt.py`](../../probes/disk/disk_probe_wrblk_alt.py)).**
  The CF-3300 writes both files exactly. Ours allocates a 32-cluster chain for
  ALT1's first 256 B and crawls. `wrblk_body`'s per-record loop positions as if
  every record were 128 B, whatever the FCB's record size, and RS = 1 is the
  shape step 10 needs. **S10.A's first deliverable is that fix.** The
  alternation proof is its acceptance test.
  ✅ **FIXED THE SAME NIGHT** (TODO D-WRBLKRS): WRBLK is a byte transfer, one
  sector a step. The alternation proof passes on both machines, and it is now
  the gate `wrblkalt-acceptance`. **S10.A is DONE for the write side.** The read
  side (RDBLK) is checked before S10.C.
  ✅ **S10.A IS DONE IN BOTH DIRECTIONS (2026-10-01/02).** Each item is in TODO,
  and each is a `wrblkalt-acceptance` arm unless noted:
  - **Read side:** RDBLK read the LAST-found file (D-RDBLKMULTI), and so did
    RDRND/WRRND (D-RDRNDMULTI); both now find the FCB's own file.
  - **Speed:** block I/O re-walked the file from its head every call. Reads
    are now 3.1× the CF-3300 (D-RDBLKSEEK, was 147×) and writes 8.7×
    (D-WRBLKSEEK (a), was 59×), both positioned from the FCB's running
    cluster (+26/+28/+30) as stock does.
  - **The FCB fields stock keeps are now live on ours:** +16 size, +26/+28/+30
    clusters, FMAKE/FOPEN's +20..+25 (date, 40h, directory index), and a
    write's date and +24 clear (D-WRBLKSEEK (b), D-FOPENRC, D-CLOSESTAMP).
    **`bdos-acceptance`'s FCB date/devid/dirloc allowlist is GONE**, not
    shrunk: 17 entries, none fired once those landed.
  - **Dates** follow the CF-3300 (Joost 2026-10-01, "Stamp as 3300"): the DOS
    date at `$F33B` (D-DOSDATE), carried into BASIC (D-DOSDATEBASIC).
  - What S10.B inherits on the price side: each RDBLK/WRBLK still re-mounts
    and re-finds, D-BLKIOPERCALL, TIER 5.
  ➡️ **NEXT: S10.B**, OPEN FOR OUTPUT / PRINT# / CLOSE on a channel FCB in
  `DSK_ENGTAB`.

📐 **S10.B DESIGN INPUT (2026-10-02), MEASURED**
**1. Our path today** (a read-only map of the code): every disk-channel byte
stays in MAIN.
- `pch_disk` → `fat_io_putbyte` buffers into `FSECTOR_BUF` under main's 50 B
  engine globals; the sub-ROM FAT tenant is called once per 512 B.
- CLOSE: `fdcc_disk` → `fat_io_close`.
- `$FE5D` (OPEN's same-file check) is the ONLY disk-ROM crossing.
- ~550 B of main code is disk-channel-only, but it is SHARED with `SAVE",A"`,
  so S10.B alone retires little; main's savings come at S10.E.

**2. The CF-3300's hook contract**
([`hookregs_run.out`](../../evidence/hookregs_run.out), registers and
RAM data only), for `OPEN FOR OUTPUT : PRINT#1,"AB" : CLOSE`:

| Hook | Entered | On entry |
|---|---|---|
| `$FEB2`, `$FEB7`, `$FE58`, `$FE5D` | OPEN | |
| `$FE4E` | once per channel statement | |
| **`$FE85`** | once per byte (A, B, CR, LF) | HL = the channel's BASIC FCB (`$DD6E`); the byte is **A of an AF pushed just before the call** (the stack: return address, then AF = `4103`/`4202`/`0D6A`/`0A6A`); BC and D are the PRINT item's cursor and remaining count |
| **`$FE62`** | CLOSE | HL = the BASIC FCB |

**3. Plan, byte-neutral or better in main:**
- `pch_disk`'s `ld a,c / call fat_io_putbyte` (4 B) becomes a call to
  `$FE85` with HL = the FCB. Our ABI passes the byte in A; mirroring stock's
  pushed AF would cost 2 more main bytes -- a divergence to record unless
  priced in.
- `fdcc_disk`'s two calls become one `$FE62` call (saves bytes).
- `oo_create`'s `fat_io_create` becomes a `$FE5D` selector (FMAKE on the
  channel's FCB).
- **`disk.rom` claims `$FE85`**: it fills the record at FCB+9 at position
  +6, and on a full 256 B record WRBLKs it through the channel's 37 B BDOS
  FCB in `DSK_ENGTAB`.
- **`$FE62`**: the partial record, then FCLOSE.
- **D-DISKFULL folds in here:** WRBLK's failure becomes ERR 66 raised from
  the hook, the CF-3300's own place for it.
- Open questions for the build: what `$FEB2`/`$FEB7`/`$FE58` carry at OPEN,
  and whether the channel's 50 B engine row can shrink to the 37 B FCB while
  INPUT channels (S10.C) still use main's engine.

🛠 **S10.B BUILD PLAN (2026-10-02; read from the code, not built)**
1. **APPEND rides along.** `oo_storemode` stores APPEND as mode 2, so its
   PRINT# goes through `$FE85` too. Its open is FOPEN with the random record
   = the file size; WRBLK is byte-granular, so the first record lands exactly
   at the old end.
2. **The record block's address.** Main computes it with `fch_ctx_addr` →
   sub tenant op 18 (`sh_chan_addr`: `strheap_chantab` + (ch−1) × 265). The
   disk ROM cannot call that, and copying the heap arithmetic would duplicate
   it. Two choices:
   - (a) main loads HL = the block at `$FE85`, as stock does (+3 B in
     `pch_disk`);
   - (b) OPEN stores it in the channel's `DSK_ENGTAB` row, read back by the
     handlers (a few B in `oo_create`).
   (b) costs once per OPEN, not per byte; (a) matches stock's contract.
3. **Channel switching.** `t_fch_save`/`t_fch_load` (sub/fatprim.asm) copy
   main's 50 B engine globals into the row and `FSECTOR_BUF` into block+9 for
   every DISK mode. For a mode-2 channel on the new path they must do
   NEITHER: the row now holds the BDOS FCB, and the record IS block+9. (A sub
   change; sub p1 was 352 B free on 2026-10-02.)
4. **Mode-2 readers of main's globals.** LOF (and anything else on an output
   channel) would read stale `FWR_*`. Find every reader first; on the new path
   LOF = FCB +16 + the position.
5. **Main bytes.** `pch_disk` is byte-neutral (3 B call for 3 B); `fdcc_disk`
   saves ~2 B; `oo_create`/`oo_append` grow by the selector plus (2b). With
   D-DISKFULL's raise, the net is a few bytes POSITIVE against 2 B free on
   2026-10-02: **a small carve first** (`probes/basic/kwknife.py` and the n-gram
   tools find them).
   ✅ **Done the same day, and D-DISKFULL did NOT wait for S10.B:** the D-TAILIX
   carve gave 15 B, and D-DISKFULL (TIER 3) shipped on today's main path for
   9 of them net (8 B left). So S10.B starts from a path that already raises 66
   and keeps a failed CLOSE's channel open; it must keep both, and
   `diskfull-acceptance`'s PRINT# pin (I = 24 vs the CF-3300's 12) is the row
   it is expected to move.
6. **Gates.** `diskbasic-acceptance` (34 verbs against the CF-3300), the
   `fat-error` rows, a NEW multi-record probe (several 256 B records, two
   channels alternating, APPEND), and D-DISKFULL's two probes.

📏 **S10.B DESIGN INPUT 2 (2026-10-03): LOF AND LOC ON AN OUTPUT CHANNEL**
([`loflive_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/loflive_probe.py) →
[`loflive_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/loflive_run.out)). After 0, 10, 300 and
600 bytes of `PRINT#`, then the file reopened for input:
- CF-3300 `LOF`/`LOC`: **0/0, 0/0, 256/256, 512/512**, then 601. Both read
  the bytes committed in WHOLE 256 B records (the FCB's size), and the final
  601 is the CLOSE's Ctrl-Z.
- Ours: **0 throughout**, then 601. Main's engine resets `FAT_FILESIZE` at
  create and never moves it.
- Predicted: LOF hit, LOC missed (I guessed a record count; it is bytes).
➡️ It folds into S10.B at ZERO main bytes. `ev_ff_lof` (and LOC, which joins
it for a sequential channel) reads `FAT_FILESIZE` after `fch_select`. So the
sub-ROM's `t_fch_load`, which must stop copying the 50 B engine row for a
mode-2 channel anyway (point 3), copies the row FCB's +16..19 into
`FAT_FILESIZE` instead. WRBLK keeps +16 at the committed size, record by
record.

📏 **S10.B DESIGN INPUT 3 (2026-10-06): `CLEAR` CLOSES EVERY FILE ON THE CF-3300**
([`clearopen_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/clearopen_probe.py) →
[`clearopen_run.out`](../../evidence/clearopen_run.out)). An accepted CLEAR
(`CLEAR 500`, `CLEAR 200,&HE000`, bare) closes the channel: the next `PRINT#`
is 59 and the file holds its bytes plus Ctrl-Z; a rejected one (ERR 5/7)
leaves it open. Ours kept it open -- fixed as D-CLEARCLOSE (`basic/clear.asm`
`clr_files`, gate `clearclose-acceptance`). So a disk-side cache of a channel's
block address cannot be left pointing at a block a `CLEAR n` moved: the block
table's base is derived from POOLSIZE and HIMEM, and no channel survives the
CLEAR that changes them. (MAXFILES also closes everything first.)

✅ **S10.B INCREMENT 1 SHIPPED (2026-10-06): OPEN FOR OUTPUT / PRINT# / CLOSE.**
The design above, with one change from its first build. That build wrote each
record with `wrblk_body`: LOF/LOC and the full-disk PRINT# point (I = 12)
matched the CF-3300, but the canonical BDOS block write re-mounts, re-finds
and rewrites the directory on every record -- 17 DSKIO calls for a one-record
OPEN/PRINT#/CLOSE against the old engine's 7 -- and with the driver holding
DI through each sector op, keys typed during the CLOSE were lost
([`s10b_wip_measure.out`](../../evidence/s10b_wip_measure.out); D-FDCDI
filed). It was parked, and the shipped writer is main's own engine as this ROM
assembles it (`fat_flush_data_sector`) with the write cursor -- first cluster,
cluster, sector, directory position -- in the row's spare bytes (row +40..48,
past the FCB, the cached block address and the flags), the directory written
once at CLOSE: 12 DSKIO calls, 4200 B in 14.2 emulated s against the CF-3300's
11.8, no keys lost; gate `dout-acceptance`
([`s10b_ship_measure.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/s10b_ship_measure.out)).
Increment 2 (same day): APPEND on the same writer -- `hk_fapp` resumes the FCB at
the last whole record (its random record, +33, the size rounded down; the
record re-loaded; a trailing Ctrl-Z stepped back onto). Records go to the random
record, and LOF (the FCB's size) and LOC (its random record) differ on APPEND as
on the CF-3300 ([`applof_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/applof_run.out)). Mode 2 is
no longer stored; main's `fat_io_append` is gone.

🔬 **S10.B RAM SAFETY, READ 2026-10-03.** Calling `wrblk_body` (and FMAKE's
and the close's bodies) from a PRINT# hook in the middle of a BASIC statement
needs their scratch to be safe there:
- The FAT cells ($E4A0..$E4C1) sit in a gap main does not use.
- `BDOS_BYTESLEFT` and its neighbours overlap only main's DRAW scratch
  (`GFX_D*`), which is dead outside a DRAW statement.
- The sector buffers are the merged pair (D-BUFMERGE).
- `wrblk_body` takes its FCB from DE (into IX), so `$DA40` is a calling
  convention, not a fixed cell.
- The channel being written is mode 2, and selecting it has already saved
  whatever channel was active, so `FSECTOR_BUF` is free for the record write.

🔴 **D-CFWSTALL WAS MINE, AND IT IS THE DOCUMENTED CLASS.** `run_cases` captures
`step` seconds after RUN, and `cap_gap` never moves it. omsx_repl's docstring
says *"a capture taken too early looks like a defect, not like a timeout"*
(D-TWOFILE's five wrong diagnoses). I raised `cap_gap` twice and then
bisected a "stall" through string space and FOR loops. The loops only made
the program slower than the 4 s window.

📏 **S10.0, FIRST READING (2026-10-01, [`evidence/fcbblock_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fcbblock_probe.py)
→ [`fcbblock_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fcbblock_run.out)) — HALF ANSWERED.**
- After OPEN and 0, 1 and 255 bytes of `PRINT#1,...;`, header **+6 reads 0, 1,
  255** (the buffer position, per byte).
- **The 37 B block does not change at all** over those bytes, so it is not
  updated per byte.
- Its bytes match the public MSX-DOS FCB layout: a drive byte, then the 11
  characters of the typed name (`S0      TXT`), then block and record-size
  fields. The inference survives its first test.
- 🔴 **The record-boundary half is unanswered: the CF-3300 goes silent at the
  256th byte**, the first record write, at a 40 s and at a 150 s capture alike,
  with no error on screen. Tonight's D-EOFMODE first fixture stalled the same way
  on a write-then-reopen. That is a harness question (filed as D-CFWSTALL), and
  S10.1 must not be built until the boundary is read.
- **The read side, same night (`--read`, [`fcbblock_read.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fcbblock_read.out)):**
  +6 reads 0, 0, 254, 255 after 0, 1, 255, 256 bytes of `INPUT$`, so it lags
  one byte on reads. The 37 B block is again unchanged through 256 bytes, and
  the program again goes silent at the NEXT record (byte 257).
  ⚠️ That run's first cut died of my own `Out of string space` (CLEAR 400), so
  a silent screen was checked by dumping it.
  🔴 **This contradicts a simple story.** D-CHANHOOK's `readL` read 4000 B
  across records on the same machine and the same image builder, and
  completed. So D-CFWSTALL is about THIS program or harness: the PEEK/HEX$
  loop between transfers, or the capture timing. It is not "the CF-3300
  cannot cross a record".

### 6.6bd 🟢 `BSAVE` TO DISK RUNS IN `disk.rom`; THE SUB-ROM's FAT ENGINE IS BLOAD's ALONE (D-ROMSIZE step 1, 2026-10-19)

Drafted in a worktree: build, pins and unit tests only; the emulator suites are
the integrator's.

**The measurement it rests on** (CF-3300, 2026-10-15,
[`bsave_hook_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bsave_hook_probe.py) ->
[`bsave_hook_run.out`](../../evidence/bsave_hook_run.out)): `BSAVE` enters
`$FE5D` exactly once, never `$FE71`, and no claimed cell per byte; the exec and
`,S` forms enter like the plain one; a bad drive is 62 BEFORE `$FE5D`, no disk 70
after it; junk after the arguments is `Syntax error` with NO file written.

**The shape -- step 12's, one selector more.**
- Main (`basic/save.asm` `do_bsave`) keeps the parse: the name (62 for a bad
  drive, in `parse_disk_fcb`), start, end, exec / `,S`, and now the end of the
  statement BEFORE the crossing (`mxf_require_end`). Until this slice the junk
  was found AFTER the write -- the file existed, then the line raised 2.
- It parks the channel (`fch_park`, kept from D-ASAVECHAN) and crosses H_FOPEN
  with `FOPEN_SEL_BSAVE` = `$42` through tokenised SAVE's tail (`sv_cross`:
  `fopen_cross`, the status decode, `exec_stmt`).
- `disk.rom`'s `hk_dpload` sends `$42` to `hk_dpbsave` (`disk/kernel.asm`, in
  the hole after the pinned `$50E0` entry), which enters `hk_dpsave`'s prologue
  at `hkds_go` with HL = `bsv_open`; `hkds_run` now ends `jp (hl)`. The engine is
  `basic/sv-bsvdisk.inc`, VERBATIM, plus `disk_putword` (moved there from
  `sv-diskwr.inc`'s `IF SUB_BUILD`), over `disk.rom`'s own `fat_io_create` /
  `fat_io_putbyte` / `fat_io_close` / `fat_fits`. CURPTR, EXECPTR and VRAM_FLAG
  join the generated ABI (DSV_END, DSV_PTR, DISKSLOT_OK were there for SAVE).
- Status 0 / 3, the code in DISKOP_ERR: 70, 66 (the D-DISKFULLSTAMP refusal:
  header + Ctrl-Z, size 8), 68 -- `tests/test_hk_dpbsave.py`.

**Two engine differences come with disk.rom's arms of the shared FAT body**, and
neither changes a measured row: the directory date is the DOS date (`DATE_DAYS`,
0821h from boot -- the value the tenant stamped -- until a DOS date is set), and
a disk filling MID-stream takes `ffds_undefer`, not the tenant's
D-ASAVEFULLSTAMP stamp (BSAVE refuses an image that cannot fit before its data,
so the fit verdict, not that arm, answers 66).

**What it freed, `make basic-reloc`:** main page 1 525 -> 530 B (BSAVE's arm -1 B
sharing SAVE's tail, `sv_tenant`'s disk decode -4 B -- the tenant can only answer
0 or 19 now -- refilled in front of `$6CF3` with `oo_fail_bfn`, 5 B from past
`$73E5`); sub page 1 1251 -> 3085 B; `disk.rom` 2851 -> 2711 B free.

**And the sub-ROM's second FAT engine, surveyed after the move:**
- `sub/save.asm` is the two TAPE engines only: `sv-bsvdisk.inc`, `sv-diskwr.inc`,
  `fatiocreate-body.inc`, `fatiow-body.inc` left the sub build, and with them
  `sv_load_error` and the tenant's SV_OP 0 dispatch.
- `fp_table` (`sub/fatprim.asm`): main's ONLY sender is `fatprim_op` <-
  `fatprim_bounce` <- OPEN's header stamp (`oo_hdr_tail`, row 23); `disk.rom` and
  sub2 never call the tenant. Rows 0..14 and 18 are `jp fp_stash_ok`; the twelve
  `t_*` wrappers and `fp_stash_err` are deleted. Row 18's tenant
  (`sub/fiawalk.asm` + `basic/fiawalked-body.inc`) had had no sender since S10.B
  moved APPEND; both files are deleted. `fatfits-body.inc` and
  `fat-delete-body.inc` left the sub build.
- `basic/fat-prim-body.inc`: the dead-code gate then found its WRITE half
  unreachable in sub (888 B); `fatprim_write_sector`, `fat_read_fat_sector` ..
  `fat_total_clusters` and `fat_count_free` .. `fat_dir_update` are `IF
  DISK_BUILD`, and the `IF SUB_BUILD` arms inside them (the sub's own
  `fat_write_fat_entry_hot` / `fat_write_buf_allfats`, `ffds_full`, the fixed
  date) are gone. `disk.rom` was byte-identical across that step.
- **What keeps the rest alive is BLOAD from disk.** `sub/bload.asm`'s disk path
  (`basic/bload-body.inc` over `basic/fatio-body.inc`) calls `read_sector`,
  `fat_mount`, `fat_find` / `name_cmp`, `fat_open` / `fat_next_cluster` /
  `fat_read_file_sector`, `fat_dir_start` / `fat_rootsecs` locally. That is the
  last disk verb on the sub-ROM's engine; moving it (H_FOPEN, a BLOAD selector,
  `disk.rom` already has `fatio-body.inc` and LOAD's loop) would retire
  `fat-prim-body.inc` from the sub build altogether. ✅ Done the same day: §6.6be.

### 6.6be 🟢 `BLOAD` FROM DISK RUNS IN `disk.rom`; THE SUB-ROM HAS NO FAT ENGINE LEFT (D-ROMSIZE step 1, 2026-10-19)

Drafted in a worktree: build, pins and unit tests only; the emulator suites are
the integrator's.

**The measurement it rests on** is already in this document: `BLOAD` enters
`$FE5D` with `DE` = `$0001` (INPUT) and `HL` = the program-verb buffer, exactly as
`LOAD` and `MERGE` do (§6.6ab, §8.2); it does not enter `$FE76` (§6.6v's table);
and there is no claimed cell per byte. So the whole disk load is one crossing.

**The shape -- BSAVE's (§6.6bd), with the sub-ROM tenant kept for the tape.**
- Main (`basic/bload.asm` `do_bload`) is unchanged up to the tenant call: the
  name expression, the whole tail (`pcr_bload`: `,R` / `,S` / `,offset`, parsed
  BEFORE the lookup as D-BLOADOFS measured), `fch_park`, the tape buffer. Then
  `ld a,(BL_STAT) / cp FOPEN_SEL_BLOAD / call z,fopen_cross` -- 5 B -- and the
  same three-way decode (0 hand-off, 1 `disk_error`, else `raise_error`), now fed
  by DISKOP_STATUS for a disk file. The `,R` hand-off (`load_handoff` / `lh_back`,
  the `$6CF3` pin's continuation, D-BLOADRTAIL, D-VARTABADOPT / D-HFOXOOM) is
  untouched.
- The sub-ROM tenant (`sub/bload.asm` over `basic/bload-body.inc`) keeps the
  device dispatch, the diskless 56 and the tape load. For a disk name it builds
  `DISK_FCB_NAME` and answers `BL_STAT` = `FOPEN_SEL_BLOAD` = `$5A` (90: not an
  MSX error code, so never one the tenant files). Its `pdf_baddrive` /
  `pdf_badname` file 62 / 56 and `isd_disk` then loads nothing.
- `disk.rom`'s `hk_dpload` sends `$5A` to `hk_dpbload` (`disk/kernel.asm`, in the
  hole after `hk_dpbsave`): `ei` (D-LOADDI), `DISKOP_ERR` := 0, `fat_mount` (fail
  -> 1, with 70 pending on an empty drive), `fat_io_find` (fail -> 53), the `$FE`
  marker (else 61), the six header bytes into CURPTR / ENDPTR / EXECPTR, `BL_OFS`
  added to all three, the data into RAM or through WRTVRM (`,S`), EOF before the
  end -> 1. Out through `hdl_answer` (DISKOP_STATUS, FOPEN_SEL disarmed, CF = 1).
  ENDPTR and BL_OFS join the generated ABI; WRTVRM joins `disk/equates.inc`.
- **Page 1 is `disk.rom` while the hook runs.** The tenant stored with the
  sub-ROM there, so a byte aimed at `$4000-$7FFF` went nowhere; here it would
  reach `disk.rom`'s slot, FDC window included. `hk_dpbload` drops it -- the same
  observable as before (`tests/test_hk_dpbload.py` row "page 1").

**Behaviour changes, all read from the source, none measured on the reference:**
- `BLOAD "Q:X"` / a malformed name: 62 / 56 RAISED, nothing loaded. Before, the
  tenant's rejects were `bl_load_error`, which RETURNED into `isd_disk`, which
  fell on into the load with `DISK_FCB_NAME` as the previous verb left it (or
  half-built): 53, or a load of THAT file followed by a printed `load error`.
  62 / 56 are what OPEN / KILL / SAVE / FILES / RUN (and BSAVE before `$FE5D`)
  answer on the CF-3300; BLOAD's own face is unmeasured.
- A foreign disk ROM that does not claim `$FE5D` now answers ERR 5 (as LOAD /
  SAVE / BSAVE already did); the tenant read any standard DSKIO.
- The read cursor is `disk.rom`'s FREAD_* (on RDBLK scratch) and its FAT scratch,
  not main's `$EE06..` span; a BLOAD whose range covers either RAM now behaves
  differently mid-load (it did before, with the other cells).

**What it freed, `make basic-reloc`:** main page 1 530 -> 525 B (the 5 B decode;
`dev_cas`, 5 B of data, moved from `basic/bload.asm` to past `$73E5` so nothing in
front of `$6CF3` changed size: `pin_plan --check` 6/6, waste 4 of 4); main low 156
unchanged; sub page 0 184 unchanged; sub page 1 3085 -> 3953 B (+868: the disk
loop, `bl_notfound` / `bl_badmode`, `fatio-body.inc` and the read half of
`fat-prim-body.inc`); `disk.rom` 2711 -> 2586 B free (`hk_dpbload` 120 B + the
5 B dispatch arm), largest hole 574 B at `$5169` -> 454 B at `$51E1`.

**And the shared FAT bodies:** `basic/fat-prim-body.inc` and
`basic/fatio-body.inc` have ONE home, `disk.rom`; the former's `IF DISK_BUILD` /
`IF SUB_BUILD` gates (the sub's cross-slot `dskio_calslt` with D-BLDI's EI
restore, its `fat_dir_start` / `fat_rootsecs`) are deleted -- `disk.rom` was
byte-identical across that step. `sub/fatprim.asm` keeps row 23 (`t_fch_hdr`)
and the retired rows. `tests/test_wildcard.py`'s `name_cmp` half drives
`disk.rom`'s copy now. Main's own FAT scratch span (`FCH_STATE0`, `$EE06..`) is
named by no code in main or sub any more -- a TIER 4 RAM lead, not reclaimed.

**Read, not changed:** the TAPE path adds `BL_OFS` twice when the load ends
(`load_done` falls into `bl_apply_ofs`), so a tape `BLOAD"CAS:X",R,ofs` hands
`,R` exec + 2 x ofs. The disk path never did.

## 7. The channel trio, and the wall that is not one

`LSET`/`RSET`/`FIELD` need the channel engine: `fch_check` `$7080`,
`fch_mode_class` `$502B`, `fld_lookup` `$73B8`, `var_str_type` `$47A6`,
`req_letter` `$4093` — every one in page 1. **That is what D-VERBCLASS's "STAY
155 B" was measuring.**

🔴 **AND IT IS NOT A WALL, BECAUSE §3'S CORRECTION REMOVES IT.** Those are
call-back targets, and adding one is a single declaration in
`gen_resident_abi.py`'s CALLBACK list — which is exactly how `fat_count_free`
went in for `DSKF`. D-VERBCLASS priced a constraint from the SUB ROM's rule
("no main-page-1 escape"), and `disk.rom` is not bound by it.

### 7.1 🎚️ RULED BY JOOST 2026-09-17: THE FULL MOVE, AND SPEED WAITS

The trio is **PARSE-DOMINATED, and its work has already left main**:
`lrset_store` is a sub-ROM page-0 tenant, so the justified copy went long ago.
What `basic/field.asm`'s 576 B private actually holds is BASIC parsing —
`LSET A$="X"` is `req_letter` → `var_str_type` → `tgt_parse_fld` → `skip_eq` →
`req_operand` → `str_eval`, and `FIELD#1,20 AS N$` is an `eval` for the channel
plus an `eval` and a name resolution per field pair.

So moving the bodies faithfully — the reference's architecture, where the handler
calls back into BASIC for every expression (D-CFARCH: `FILES 5` is ERR 13, not
ERR 2) — costs roughly **five to six call-backs per statement, ~0.8–0.9 ms** at
D-XSLOTPRICE's 0.156 ms, on the verbs whose whole purpose is writing records in a
loop. Two options were put to Joost:

* **A. the full move** — up to 576 B of page 1, at that per-statement cost;
* **B. partial** — move only the non-parse work, keep the parse main-side: no
  speed cost, but the store is already gone so the byte win is small.

🎚️ **HE RULED A, VERBATIM: *"A, lets worry about speed when we reach the next
tiers"*.** That is consistent with the tier ladder — TIER 1 is the happy path
working, TIER 2 reasonable time, TIER 4 on-par speed — and with the charter:
faithful full MSX1 BASIC, which is what the reference's own architecture is.
### 7.2 🟢 THE BASELINE, TAKEN 2026-09-17 — AND IT OVERTURNS §7.1's FRAMING

[`evidence/lrset_stopwatch.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/lrset_stopwatch.py), N=200,
empty loop subtracted, seconds of emulated time **per statement**:

| | CF-3300 | zerobas | |
|---|---|---|---|
| `LSET A$="X"` | 0.002593 | **0.001469** | we are 1.77× FASTER |
| `RSET A$="X"` | 0.002594 | **0.001496** | 1.73× faster |
| `FIELD#1,16 AS A$` | 0.005451 | **0.003049** | 1.79× faster |

🎯 **THE REFERENCE'S FIGURE *IS* THE PRICE OF THE ARCHITECTURE WE ARE MOVING
TO.** The CF-3300 runs these three in its DISK ROM, with the call-backs this
move adds; we run them in main with plain calls. So its column is not a target
to beat — it is what an in-disk-ROM implementation of these verbs costs, measured
on the machine that has one.

🔴 **AND THAT MAKES §7.1's OPTION A CHEAPER THAN IT WAS PRESENTED.** The estimate
put to Joost was "5–6 call-backs ≈ 0.8–0.9 ms per statement", which sounded like
a large hit — because it was compared against a statement time NOBODY HAD
MEASURED. `LSET` is 1.47 ms, so +0.8 ms is **+55%**, landing at ~2.3 ms against
the CF-3300's 2.59: still slightly FASTER than the reference. An estimate quoted
without its denominator is not half a measurement, it is a different claim.

### 7.2a 🟢 AFTER THE MOVE (D-LRSETMOVE, same day) — and the reverse direction is measured at last

| per statement | before | after | CF-3300 |
|---|---|---|---|
| `LSET A$="X"` | 0.001469 | **0.001978** | 0.002593 |
| `RSET A$="X"` | 0.001496 | **0.002023** | 0.002594 |
| `FIELD#1,16 AS A$` | 0.003049 | 0.003049 — **unchanged** | 0.005451 |

🟢 **STILL 1.31× FASTER THAN THE REFERENCE**, with three call-backs where it has
its own. And `FIELD` unchanged is the CONTROL: it had not moved, so a figure that
had shifted would have said the instrument drifted between runs rather than that
the verb did.

🎯 **+0.509 ms OVER THREE CROSSINGS = 0.170 ms PER CALL-BACK, disk→main.**
D-XSLOTPRICE measured 0.156 ms **main→disk**, and §7.1 flagged the reverse as
ASSUMED to match. It is ~9% dearer, which is now a reading rather than a guess —
and the prediction built on the old figure (+0.47 ms) came in 8% low, which is
the right direction to be wrong in but not a reason to keep estimating.

⚠️ The instrument's own first run returned NO MARKS on both machines, which is
what a watchpoint that never armed looks like AND what a program that raised
before its first POKE looks like. It was the second: the probe mounted no disk,
so `OPEN` failed at line 10. **A `control` row that needs no disk and no channel
is what separated them**, and it is row one of that probe for good.

⚠️ **AND THE COST MUST BE MEASURED, NOT CARRIED AS AN ESTIMATE.** 0.156 ms is
D-XSLOTPRICE's **main→disk** figure; the reverse direction is ASSUMED to match
and has not been measured. Time `LSET` in a loop before and after, and record the
reading — a per-statement price that only ever existed as an estimate is the kind
of figure a later slice quotes as if it had been taken.

### 7.3 The trio, sized and cut into slices (2026-09-17)

`ex_lset`..`lrset_notfld` is **`$7325`–`$739E` = 122 B**; the rest of
`field.asm`'s 576 B private is `FIELD` and the field-table machinery. So the trio
is **two or three slices, not one**, and this is the riskiest work in this spec:
a well-tested verb (`fldwidth-acceptance`, D-LRVAR) with subtle error ordering.

**What travels with the body** (defined in `field.asm`, private): `tgt_parse_fld`,
`fld_find`.
**What becomes a call-back** (page 1, defined elsewhere): `req_letter`,
`var_str_type`, `skip_eq`, `req_operand`, `str_eval`, `tgt_desc_fix`,
`fch_select`, and `lrset_store` — which stays main-side deliberately, because it
dispatches a SUB-ROM tenant and a disk→sub CALSLT is an unproven nesting this
slice should not invent.
**What is already reachable**: `pu_deref_body` (`$28C1`, low region, declared).

🟢 **A CALL-BACK MAY RAISE, AND THE TREE ALREADY RELIES ON IT.** `hk_files` calls
`fname_expr` with the note *"an EXPRESSION; may RAISE (ERR 13)"*. It is safe
because the target runs in MAIN with main page 1 mapped, so `raise_error`'s
`ld sp,(SAVSTK)` unwinds a stack whose disk-ROM frame is simply discarded — the
handler never resumes, which is the correct outcome for an error. **So
`req_operand`'s ERR 24 and `str_eval`'s ERR 13 do not need a status protocol**;
only decisions the body itself makes (`type_mismatch_error` on a non-`$` target)
do, and `DISKOP_STATUS` is that channel.

⚠️ **THE CURSOR IS THE THING TO GET RIGHT.** Every parse call-back takes and
returns `HL`, and D-XSLOTABI says `HL` crosses both ways — but the body holds the
cursor across `fld_find` and the `=` scan with two `push hl`/`pop hl` pairs
today. Those pairs are inside the handler after the move, and a push that
straddles a `calbak` is a push that straddles a CALSLT.

**Order:** (1) `LSET`/`RSET`, 122 B, proves the seam and the cursor threading;
(2) `FIELD`, whose field-list loop needs an `eval` call-back per `n AS name$`
pair; (3) the field-table machinery, which by then has no main-side callers left.

⚠️ **WHAT IS STILL OPEN IS PHASE 3'S QUESTION, NOT THIS ONE**: `OPEN`, `CLOSE`,
`INPUT`, `LINE INPUT`, `MERGE` and `MAXFILES` **have no hook cell we have
identified**, and the pattern is *point the verb's hook at a disk-ROM body*. With
no cell to point there is nothing to do. That is an ORACLE measurement — the
`hookid_chan.py@75c35e018` POKE sweep over the unidentified cells of the 35-cell census,
with its two controls — and it gates step 6, not steps 4 and 5.

## 7.4 🏗️ TWO RULES FOR WHERE A BODY BELONGS (Joost, 2026-09-17)

**R1 — THE CALL-BACK COUNT IS A MEASURE OF MISPLACEMENT, *AFTER* DUPLICATION.**

Joost, on seeing the trio's ten: *"if we need many callbacks from disk back to
main rom that might mean there's a design flaw?"* — and he is right, with one
correction he supplied himself: *"we have plenty of space in the disk rom...
small utilities can exist as duplicate there."* So the count that diagnoses
anything is the count **after the small helpers are duplicated**.

| body | call-backs |
|---|---|
| `MKI$`, `CVI`/`CVS`/`CVD` | 0 |
| `DSKF` | 1 |
| `KILL`, `NAME`, `FILES`, `COPY` | 1–2 (the filename expression) |
| `LSET`/`RSET` **before** duplication | ~10 |
| `LSET`/`RSET` **after** | ~2 (`str_eval`, `lrset_store`) |

🎯 **ONE OR TWO IS NATURAL; MANY MEANS THE BODY IS IN THE WRONG ROM.** The
underlying question is *does this verb need the DISK, or only the disk ROM's
EXISTENCE?* — but the count is the measurable form of it, and it must be taken
after R2 is applied or it measures the wrong thing. **My first reading of the
trio's ten concluded "misplaced, do not move" and was WRONG for exactly that
reason.**

⚠️ **DUPLICATION MEANS ONE SOURCE ASSEMBLED TWICE, NEVER A COPY.** This tree
already shares **18** `*-body.inc` files between main and `sub/`/`disk/`
(`fatio-body.inc`, `fat-prim-body.inc`, `bload-body.inc`, `fcbname-body.inc`…),
and `make shared-body-check` exists for the failure a real copy would invite:
*"a dead COPY of a live routine is worse than dead code, because it reads as the
live one while being free to drift from it."*
⚠️ **AND A HELPER IS ONLY DUPLICABLE IF ITS CLOSURE IS.** That is checkable, not
a judgement: `tools/check_tenant_closure.py` already computes exactly this for
the sub-ROM tenants. A helper whose closure stays in RAM and the low region can
be duplicated; one that reaches the evaluator cannot — which is why `str_eval`
is irreducible and the reference calls back for expressions too (D-CFEVAL).

**R1a — BEFORE CONCLUDING MISPLACEMENT, BUNDLE.** Ten call-backs is often one
step asked ten times. `LSET`'s target parse is `req_letter` + `var_str_type` +
the `$` check + `tgt_parse_fld` — **four call-backs for one logical act**, and
its RHS parse is another four. A single main-side entry per act — *parse the
target, give me the key*; *parse the RHS, give me the descriptor* — turns ten
into **three** (target, RHS, store).

🎯 **AND BUNDLING BEATS DUPLICATION WHERE BOTH APPLY.** A bundle costs a few
bytes of new main-side code and removes the fine-grained crossings outright; a
duplicate costs disk-ROM bytes and adds a second copy to keep honest. Reach for
the bundle first; duplicate what is left and genuinely local.
⚠️ **A BUNDLE IS ALSO WHAT THE REFERENCE MUST BE DOING.** Its disk ROM asks
BASIC to *evaluate an expression* once, not to *skip a space*, *test a letter*
and *look up a variable* in three crossings — which is consistent with the
CF-3300 being 1.8× slower than us rather than ten times.

⚠️ **AND IT CHANGES THE SLICE PLAN IN §7.5**: with bundling, slice 1 lands at ~3
call-backs (~0.47 ms, `LSET` ≈ 1.94 ms) and stays FASTER than the CF-3300's
2.59 ms, so the seam slice never ships a state slower than the reference and
slice 2 becomes optional rather than corrective.

**R2 — DUPLICATE THE HOT PATH, CALL BACK FOR THE ERRORS.**

A duplicate **cannot raise**: `raise_error` is main page 1. A call-back **can**,
and the tree already relies on it (`hk_files` calls `fname_expr` with *"an
EXPRESSION; may RAISE (ERR 13)"*) — it is safe because the target runs in MAIN
with main page 1 mapped, so the unwind discards the disk-ROM frame and the
handler never resumes, which is the correct outcome for an error.

🎯 So a verb's error tail becomes a call-back on a path that runs approximately
never, while the per-statement path stays local. **That is also what protects the
speed**: §7.2 measured the trio at 1.8× FASTER than the CF-3300 precisely because
it makes those call-backs and we do not; under R1+R2 we keep most of that margin
instead of trading all of it for placement.

### 7.5 So the trio is TWO slices, not one

1. **Seam first, with call-backs for everything.** The risk in this verb is the
   CURSOR THREADING and the ERROR ORDERING, not the helper placement — isolate
   it. Expect the +55%; it is temporary and Joost has ruled speed waits.
2. **Then duplication**, replacing call-backs with shared `-body.inc` includes
   one at a time, each a mechanical change against a seam already proven.

### 7.6 🔴 FIELD COST BYTES IN BOTH ROMS, AND R1 DID NOT SEE IT COMING (D-FIELDMOVE, 2026-09-18)

`FIELD` is the third and last member of the trio, and it is the first move in
this spec that makes **both** ROMs smaller-off. Measured from a clean tree on
2026-09-18:

| | main page 1 | main low region | `disk.rom` |
|---|---|---|---|
| before (`3997a9cc`) | 78 B free | 32 B free | 8368 B free |
| after | 55 B free | 32 B free | 8350 B free |

Main page 1 lost 23 B and `disk.rom` spent 18 B. Nothing was bought with those
41 bytes except the thing the slice is for: a ROM that claims `H_FIELD` now
*runs*, where before main consulted the cell and then did the statement itself.

**R1 (§7.4) does not diagnose this verb, and that is a defect in R1.** R1 reads
the CALL-BACK COUNT as the measure of misplacement. `FIELD` has TWO call-back
targets — fewer than `LSET`/`RSET`'s three — so R1 scores it *better placed*
than the verb that actually moved something. It is not. The right axis is the
**ratio of BODY to HAND-OFF**:

| verb | body in `disk.rom` | statement left in main | call-back targets |
|---|---|---|---|
| `DSKF` | the free-cluster count | the drive argument | 1 |
| `LSET`/`RSET` | ~25 B, the field-entry walk | ~97 B of parse | 3 |
| `FIELD` | ~15 B, a loop | ~300 B of parse, classify and table write | 2 |

So R1 stands as written — a HIGH count still means misplacement — but its
converse is false, and this row is the proof: **a LOW call-back count can mean
there was never a body to move.** Read the two together or neither.

⚠️ **AND THE CROSSINGS SCALE WITH THE ITEM COUNT HERE, WHICH NO EARLIER MOVE
DID.** `field_item` parses one `w AS v$`, adds it, checks the ERR 50 bound and
returns CF=1 when a comma follows, so a FIELD of N items costs 1 + N crossings
against `LSET`'s fixed 3. At the 0.170 ms measured in §7.2a, a four-field
`FIELD` pays ~0.85 ms. That is a projection from a measured per-crossing price,
NOT a measurement of `FIELD` — the stopwatch row for it is 3.049 ms pre-move
(§7.2a's control) and has not been re-taken.

🎯 **WHY IT IS STILL CORRECT.** The defect §4 names is not a byte count and was
never going to be paid for in bytes. `FIELD`'s substance is a parse, a channel
classify and a write into `FLD_TAB` — and `FLD_TAB` is MAIN's table by rule R2,
which is why `FLD_ENTSZ`/`FLD_TABEND` still appear in exactly one file. A verb
can be entirely main-shaped and still have to be *decided* in the disk ROM.

## 8. What must stay in main, and why

The 250 B frontier is not a residue to be minimised; it is the **interface**.

* **The parse.** `fname_expr`, `pdfcb_resume`, `parse_disk_fcb` — already
  call-back targets, because a filespec is a BASIC expression and only main can
  evaluate one. The reference does the same across slots (D-CFEVAL/D-CFARCH:
  `FILES 5` is ERR 13, not ERR 2).
* **The raise.** `raise_error` is page 1 and a handler must not raise across the
  call: a body returns a status and main raises. `DISKOP_STATUS` is that channel.
* **The channel table's readers.** `fch_check`/`fch_select` serve `EOF`, `LOC`,
  `LOF` — verbs that are not disk-only.
* **`init_filechan`** (30 B) runs at cold boot, before any hook is claimed.

## 9. The diskless obligation — which §0.0 turns into a consequence

`C-BIOS_MSX1_EU_REPACK_NODISK` is an official target. **Every body that moves
must leave the diskless build answering what the reference answers**, which is
ERR 5 from the hook being unclaimed — not the channel's own error, and not
silence.

🎯 **AND UNDER §0.0 THIS STOPS BEING A SEPARATE THING TO REMEMBER.** The diskless
target is the SAME `main.rom` + `sub.rom` in a machine with slot 3-1 empty —
which is exactly the reference's own arrangement, one BASIC ROM serving both
machines. So once a body is behind its hook, the diskless answer is not
something the slice must arrange: it is what an unclaimed cell already does.
The obligation below is therefore a CHECK that the move was complete, not a
second feature to build.
⛔ **AND IT IS WHY THERE MUST BE NO DISKLESS BUILD.** A `DISK_RESIDENT`
conditional-assembly switch would produce a second main that no longer contains
the unclaimed-hook paths — which would delete the only witness that those paths
answer ERR 5 correctly in the DISK build. The same-ROM diskless machine is both
the faithful arrangement and the instrument.

⚠️ **D-NODISKGAP IS THE WARNING**: `ex_lfiles` once entered PAST its gate, so a
diskless `LFILES` answered differently from a diskless `FILES`. **A body that
moves must leave exactly ONE entry, and it must be the gate.**
`make nodisk-acceptance` scores it, and its `PINNED` set is a record of
divergence — removing an entry from it is what fixing one looks like.

## 10. How each step is verified

* the verb's own oracle probe **at the byte level** — `kwsweep`'s rows are often
  `LEN`- or value-based and would pass a wrong byte ORDER (`mksd_probe.py@75c35e018` reads
  bytes back with `ASC`, which is what caught §5.1);
* `make kwsweep` — SUPPORTED must not move for a behaviour-preserving change;
* both knife arms re-stamped, ROM hash included;
* `make nodisk-acceptance` for §9;
* the full battery **plus the eight battery-excluded targets**, which include
  `diskbasic-acceptance`, `bdos-acceptance` and `fat-error-acceptance` — the
  three that actually exercise a disk.

## 11. What this spec does NOT claim

* It does not claim the census in §1 is the denominator. Under §0.0 the subject
  is disk IMPLEMENTATION in main+sub; §1 measures six files in main, one of
  which is half device-generic and one of whose includes it omits.
* It does not claim any byte figure in §1 or §6.2 is tool-derived. The
  per-cluster splits are HAND CLASSIFICATION from label spans. The only honest
  measurement of "disk code in main+sub" is the reachability gate at step 14,
  which does not exist yet.
* **It does not answer where the FAT engine's buffer parameter comes from, and
  §0.1 says why: the question of whether the reference even HAS two buffers is
  unmeasured.** A parametrisation chosen before step 6 would be a design built
  on an assumption about hardware nobody has read.
* It does not know the hook cells for `LOAD` / `SAVE` / `PRINT#` / `INPUT#` /
  `CLOSE`. Only `$FE5D` is measured, and it flips `OPEN` and `MERGE` TOGETHER
  (spec-diskbasic-hook-rearchitecture.md §403). Steps 9–12 each need their cell
  identified first, and the published names are not contracts we can read
  without a disassembly — so ours will be own-design behind measured cells.
* It does not claim a handler that runs a whole `LOAD` is safe as written: it
  must `ei` on entry and `di` on exit (the `bload_tenant` precedent), or TIME,
  PLAY and the traps freeze for the load's duration.
* It does not assume the order in §6.2 survives contact. Each step re-reads the
  walls before it starts.
* 🔴 **It does not claim to be right this time.** This spec has now been wrong
  about the FAT layer THREE times: once on the order (step 5 as "the bulk"),
  once on the blocker (§6.1's file list), and once on the subject (§0.0). All
  three were caught by someone re-deriving from the tree rather than reading
  this document. Do that again before building on it.
