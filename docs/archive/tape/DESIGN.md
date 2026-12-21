# zerobas-tape

A **clean-room reimplementation of the page-0 MSX BIOS routines C-BIOS leaves
unimplemented**, shipped as a tiny **patch** against a stock C-BIOS v0.29 ROM. Its
core is the **seven cassette entry points** (`$00E1`–`$00F3`) and the work-area
state they touch — the read and write signal paths C-BIOS ships as stubs — plus a
small set of **select BIOS completions** beyond cassette (see **Scope** below):
**`LPTOUT` (`$00A5`)**, the printer-output routine, and **`GTPAD` (`$00DB`)** /
**`GTPDL` (`$00DE`)**, the touch-panel and paddle readers (input-devices arc I2).

## Scope — what belongs in this patch

The component began as, and is still named for, the cassette fix; its identity has
broadened to *"the page-0 BIOS routines C-BIOS stubs that zerobas needs, supplied
via one IPS overlay."* A routine is admitted here only if **all** hold:

1. it is a **missing/stubbed C-BIOS page-0 BIOS entry point** (a standard `$00xx`
   jump-table vector), so filling it in must live in the BIOS to serve *any* caller
   (real BASIC, DOS, zerobas), not just one component;
2. it is **small** — too small to justify its own component (Makefile / provenance /
   installer wiring);
3. it fits the **spare page-0 fill** the patch already owns.

Cassette, `LPTOUT`, and `GTPAD`/`GTPDL` qualify (C-BIOS ships the latter two as
debug-print stubs); `AUXIN`/`AUXOUT` (`$00A3`/`$00A6`) are the obvious future
candidates. Interpreter/cartridge features do **not** — those stay in
`basic.rom` / `disk.rom`. (This deliberately supersedes the earlier "tape = cassette
only" scoping; a separate component for a ~20-byte routine was rejected as overhead.)

zerobas-tape is a **component of the zerobas project** (`tape/`). zerobas combines
it with C-BIOS only *at apply-time*, as a binary patch applied to the user's own
ROM. C-BIOS has since taken these routines into its own source tree (`src/tape.asm`)
under zerobas's BSD-2 licence, so the cassette code's provenance is C-BIOS's as well.
What stands behind it is how it was written: from public documentation, datasheets,
C-BIOS's own sources and black-box measurement of a real machine, as recorded in
[`PROVENANCE.md`](PROVENANCE.md).

## The gap it fills

C-BIOS ships tape **stubs**, not a tape subsystem. Against a real Philips VG-8020 as
oracle: `STMOTR` (motor relay) and the session-terminate calls work, but
`TAPION`/`TAPIN` (read) block forever and `TAPOON`/`TAPOUT` (write) are no-ops.
zerobas-tape implements that missing signal layer: FSK leader detection with
auto-baud, byte framing, and the write waveform, at both 1200 and 2400 baud.

## Traceability is the whole point

Every constant, address, and algorithm in this repo **must trace to an allowed
source.** This is not a guideline — it is the load-bearing property that makes the
code distributable.

- **[`PROVENANCE.md`](PROVENANCE.md)** — the provenance log: one row per item, each
  marked `sourced` (traced to an allowed source or this project's own black-box
  oracle observation) or `quarantined` (no copied source; derived from the
  documented format + CPU clock, justified by oracle round-trip, never lifted from
  a reference ROM).
- **Inline citations** — non-obvious values in [`tape.asm`](https://github.com/andete/zerobas/blob/b9fe47e1a6c2/tape/tape.asm) name
  their basis in a comment (e.g. `; CAS-in is PSG R14 bit 7`, the FSK derivation).

**Allowed sources:** the MSX2 Technical Handbook, the MSX Assembly Page
(`map.grauw.nl`), hardware datasheets (AY-3-8910 PSG / i8255 PPI), C-BIOS sources
(BSD 2-clause, for entry-point and work-area addresses, and the single v0.29 ROM
layout fact `FREE_ORG`), and this project's own black-box **oracle observations**.

**Forbidden, without exception:** any reference MSX BIOS disassembly or commented
listing — including the cassette routines of any reference ROM (e.g. the VG-8020
used as the oracle). A reference ROM is only ever an *oracle*: identical inputs in,
observed bytes/edges out.

The behavioural specifications zerobas-tape is built from live in [`docs/`](docs/)
here, produced by driving a real MSX (and openMSX) as a black box.

## Build

Requires [pasmo](https://pasmo.speccy.org/) and `python3`:

```sh
make                        # -> zerobas-tape-msx1.ips + .bps
```

`pasmo` assembles `tape.asm` to just the bytes the patch adds, then
`tools/rom_patch.py forge` slices the three changed regions out (LPTOUT vector at
`0xA5`, cassette vectors at `0xE2`, code from `0x9EE` to the `tape_end` label).
**No C-BIOS is compiled.** A stock C-BIOS v0.29 ROM is the patch *target*, not a
build input — it is used only to stamp the BPS source/target CRC32 and verify the
result (apply → `c3da57a6…`); the build auto-detects openMSX's bundled copy, or pass
one: `make STOCK=/path/to.rom`.

## What the patch changes (3 regions)

The routines are assembled into **unused** page-0 ROM, so adding them displaces no
stock C-BIOS code. The patch touches exactly three places:

- `0x00A5–0x00A7` (3 B) — the **`LPTOUT` (`$00A5`)** jump vector, repointed to our
  printer routine. `$00A5` is a standard BIOS jump-table entry (`C3 xx xx`) in every
  C-BIOS main ROM, so overwriting its target byte is safe (asserted at build time).
- `0x00E2–0x00F5` (20 B) — the targets of **all seven** cassette jump vectors
  (TAPION, TAPIN, TAPIOF, TAPOON, TAPOUT, TAPOOF, STMOTR), repointed to the new code.
  STMOTR (`$00F3`) now dispatches to *our own* motor routine, so the patch relies on
  no stock-C-BIOS code at all — only on the spare ROM being free.
- `0x9EE–tape_end` — our routine bodies (cassette + `LPTOUT`), over former `0x00`
  fill.

Everything else is byte-identical to stock, including C-BIOS's original cassette
stubs (`0x16B2`), which are left untouched. The code lives entirely in the first
16 KB (`< 0x4000`), because the second 16 KB is paged out for BASIC/cartridges; a
`ds $4000 - tape_end` guard in the source enforces this. `tools/build_patches.py`
verifies the `$00A5`/`$00E1` vectors and the `$09EE..tape_end` fill are as expected
in **all 12** C-BIOS main ROMs before forging, so the one IPS stays universal.

| | |
|---|---|
| Target ROM | C-BIOS **v0.29** `cbios_main_msx1_eu.rom`, sha1 `baf2e9c69252fd9b350b488d89c71887b9d05eec` (openMSX's bundled `C-BIOS_MSX1`) |
| Result ROM | tape+LPTOUT-enabled, sha1 `c3da57a65af8b16802c3e3a005fc7f1606de05e4` |
| Changed | in 3 regions (LPTOUT vector + cassette vectors + routine bodies) |

## Apply it

```sh
python3 tools/rom_patch.py apply cbios_main_msx1_eu.rom \
    zerobas-tape-msx1.bps  cbios_main_msx1_eu_tape.rom
```

Standard patchers work too (`flips`, `Lunar IPS`, emulators' patch-on-load). **BPS**
embeds CRC32 of source and target, so a wrong base ROM fails cleanly — prefer it.
**IPS** is universally supported but carries no checksum: apply it only to the
`baf2e9c6…` ROM and verify the result is `c3da57a6…`. openMSX can apply the IPS at
load time via a `<patches><ips>` element on the ROM.

### Applies to every C-BIOS ROM (own motor routine)

The patch carries its own `STMOTR` (it toggles i8255 PPI Port C bit 4 via the same
BSR control port `$AB` the write path uses for `CASW`), so it no longer depends on
the stock motor routine's address. Its **only** remaining ROM-specific fact is
`FREE_ORG = $09EE` — the spare `0x00` fill it lands in (until 2026-07-11 this was
$3A72; retargeted to the all-variant gap-1 fill when the float-pack F2 slice grew
the merged-ROM BASIC window over the old block — D5 revision,
docs/spec-cbios-repack-tooling.md §6).

That fact holds in **all 12** C-BIOS main ROMs openMSX ships — every MSX1, MSX2, and
MSX2+ variant: each has `$09EE..tape_end` as `0x00` fill, `$00E1 = $C3` (the cassette
jump table), and `$00A5 = $C3` (the LPTOUT vector — its target differs per variant,
`JP $14D9` on MSX1 / `JP $158D` on MSX2/2+, but it is always a `C3` vector we
overwrite). So the *same* IPS bytes apply, byte-safely, to all of them, and the
repointed dispatch (incl. `$00F3 → $09EE` and `$00A5 → lptout`) is live in each.
`tools/build_patches.py` asserts these invariants across every C-BIOS main ROM it
finds before forging, so a future C-BIOS layout change can't silently break the
universal IPS. (The **BPS** stays EU-specific — its CRC32 is keyed to `baf2e9c6…` —
so use the IPS for the others, or `tools/install-openmsx-machine.py`, which patches
each on load.)

The cassette signal path itself is CPU-clock-derived (the same 3.58 MHz Z80
everywhere) and uses only standard work-area sysvars, so it behaves identically across
generations. The full two-block write/read **round-trip is validated on MSX1, MSX2,
and MSX2+** (EU and JP), at both 1200 and 2400 baud, via the companion repo's openMSX
probe harness — a write cart records CAS-out to a `.wav`, a read cart reads it back,
and the bytes match.

## Status

Write path (`TAPOON`/`TAPOUT`/`TAPOOF`) and read path (`TAPION` leader-detect +
auto-baud, `TAPIN` start-bit hunt + half-period classification) are implemented and
**close the loop**: a full BSAVE-style file (header block + data block) round-trips
through the byte-level entry points at **both 1200 and 2400 baud**, including
mid-tape `TAPION` re-lock. The write baud is **read from the live work area**, not a
private flag: `TAPOON` inspects the active signal-length word (`$F406`, which the
system's `SCREEN ,,,baud` sets) and honours whatever baud was chosen, defaulting to
1200 for a blank/unrecognised table (see `PROVENANCE.md`). Validated byte-for-byte
against genuine analog 2400-baud captures (Hero, Beam Rider, Hyper Sports, Road Fighter).
Remaining: an independent host `.cas` codec cross-check and a wider
degradation-tolerance envelope.

## Validation

The openMSX probe harness lives here in this repo, under
[`probes/`](../../../probes) (`probes/tape/bios_probe_tap*.py`); only the proprietary
oracle WAV captures stay local-only. The probes boot a stock C-BIOS ROM with this
patch applied on load and exercise the routines — a write cart records CAS-out to a
`.wav`, a read cart reads it back, and the bytes must match. See
[`docs/dev-setup.md`](docs/dev-setup.md).

## Note on C-BIOS

C-BIOS (https://github.com/cbios/cbios, BSD 2-clause) is the open MSX BIOS this
patch targets. zerobas-tape carries **no** stock-C-BIOS code: the patch's only
substantive region is our clean-room code written over `0x00` fill, and the other
is seven vector addresses. The original stubs stay byte-for-byte in place, and — now
that we ship our own motor routine — the patch calls into no stock C-BIOS code at all.
