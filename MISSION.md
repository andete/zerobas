# zerobas — mission

zerobas exists to do two things, and treats them as **equally important**. This
document is the charter; [`README.md`](README.md) is the entry point,
[`PROVENANCE.md`](PROVENANCE.md) the traceability rules, [`TODO.md`](TODO.md) the
roadmap, and [`docs/allowed-sources.md`](docs/allowed-sources.md) the rated source
catalogue that the discipline below depends on.

## Two co-equal goals

1. **Clean-room implementations.** Reimplement MSX1 system software — the BASIC
   interpreter, the cassette layer, the disk interface — from *published interfaces*
   and this project's own *black-box observation* of real machines alone, **never**
   from disassembly of the original ROMs. The result is freely distributable
   precisely because nothing protected went into it.

2. **Clean-provenance documentation.** In doing the first, produce documentation of
   **how these systems actually work** — and where good documentation does not yet
   exist, **producing it is a first-class goal, not a byproduct**.

Most projects would call the second a side effect. zerobas calls it a deliverable.

## Why the two are one discipline

The firewall that keeps the *code* distributable is exactly what makes the
*documentation* publishable. Datasheet- and oracle-derived facts have clean
provenance, so the artefacts the work throws off — the [`PROVENANCE.md`](PROVENANCE.md)
logs, the differential oracle probes, the behavioural specs
([`docs/archive/tape/docs/spec-cassette.md`](docs/archive/tape/docs/spec-cassette.md)), the characterisation
notes ([`docs/archive/disk/provider-oracle-scope.md`](docs/archive/disk/provider-oracle-scope.md)),
the rated catalogue ([`docs/allowed-sources.md`](docs/allowed-sources.md)), the host
unit-test harness — are themselves safe for the community to build on. Naming
documentation as a goal doesn't add a competing aim; it names the **second yield of
the same work**.

The governing rule that protects both is stated once, in the README: *documentation
may be used only where it specifies a published / standard interface the original was
built to conform to — never where it reveals a reference implementation's internals.*

## Aiming the documentation: value scales inversely with what exists

A useful lens for where the documentation effort is most worth spending:

- **An official datasheet exists** (Z80, V9938, V9990) → our value is *worked,
  validated integration*: how the parts actually behave together on real MSX, edge
  cases, confirmed quirks.
- **Only reverse-engineered compilations exist** → we can produce a
  *cleaner-provenance* reference, derived from allowed sources and the oracle rather
  than from someone else's disassembly.
- **Nothing exists** (e.g. the Konami SCC / SCC+, which has no manufacturer
  datasheet) → a careful black-box characterisation **produces the primary reference
  outright**. Highest value, precisely because the shelf is empty.

Keeping this deliverable from quietly decaying into raw working notes is its own
discipline — what counts as the *product spec* (vs the provenance *notebook*), and a
cheap coverage check that the spec actually exists — in
[`docs/documentation-deliverable.md`](docs/documentation-deliverable.md).

## Source, not sink

Everywhere else, zerobas is *downstream* of documentation: it consumes a datasheet or
oracles a ROM, and the discipline is about not laundering protected work. The empty-shelf
case inverts that. Where no datasheet exists, a clean-room characterisation **produces
primary documentation that doesn't currently exist** — for once zerobas is *upstream*,
a **source, not a sink**. The result (a register + waveform reference, method and
reproducible raw captures — the probe corpus *is* the document) is an A-grade,
clean-provenance artefact and a standalone gift to MSX preservation, valuable
**independently of whether the corresponding code ever ships**.

## Even the walls are deliverables

Not every interface can be reached from an allowed source. The MSX-DOS 1 in-ROM kernel
(`$4030`) cannot be cloned without disassembling proprietary code, so the DOS-boot is
walled (see [`docs/archive/disk/provider-oracle-scope.md`](docs/archive/disk/provider-oracle-scope.md)).
But a **precisely characterised clean-room boundary** — *where*, and *why*, an interface
cannot be cloned from any allowed source — is preservation knowledge in its own right. A
cleanly documented negative result is still a contribution.

## Scope and boundaries

- **MSX1 today.** The components mirror the hardware they replace: `basic/` (BASIC, merged
  into the main ROM above zerobas's C-BIOS, with its sub-ROM in `overflow/`) and `disk/` (a
  disk-interface ROM). The cassette BIOS is C-BIOS's own.
- **BASIC targets faithful, full MSX1 BASIC** — a clean-room reimplementation of the
  real MSX1 MSX-BASIC language, reference-compatible where clean-room-achievable.
  (Phase 1 was *game-loader-scoped* — just enough to boot disk/tape game loader stubs;
  that target is complete and the charter has since been raised to full-language
  faithfulness, pursued in Phase 3.) Cassette and disk are **device-complete** (read
  and write).
- **The firewall is load-bearing, not aspirational.** Every constant, address, table,
  and algorithm must trace to an allowed source or be explicitly quarantined; an
  unexplained magic value blocks release. This is what makes *both* deliverables real.
  Contributions are held to it by [`CONTRIBUTING.md`](CONTRIBUTING.md); the public/private
  boundary that keeps proprietary oracle material out of this repo is
  [`PUBLISHING.md`](PUBLISHING.md).
- **The disk ROM is reference-compatible within the reference's 16 KB.** It must run
  Disk BASIC beside a foreign BASIC (e.g. a VG-8020's) as well as beside zerobas's own, so
  all of Disk BASIC lives in the disk ROM — including `CALL SYSTEM`, which is part of the
  Disk BASIC ↔ main BASIC interface — and room comes from carving, never from a bigger or
  banked ROM.
- **Temporarily out of scope** (out for now, not forever): `CALL CHDRV` and the other
  Disk BASIC v2/v3 additions, beyond the DOS1-class 1.0 interface.
- **Charter raises are explicit.** Two axes lie past MSX1, and they differ in
  *provenance*, which is why they are kept apart:
  - **Later generations (MSX2, MSX2+, Turbo-R) — a *clone* axis, with oracles.** Official
    BASIC shipped for these and real machines exist, so this is today's method with more
    surface: the V9938/V9958 `SCREEN 4–12` modes and blitter, MSX-DOS 2, R800 timing,
    and each generation's extra BASIC verbs. Already in charter: zerobas may serve as a
    staging area for C-BIOS's MSX2 / MSX2+ / Turbo-R **BIOS-call** fixes. BASIC for these
    generations still needs a charter raise.
  - **Extension-cartridge hardware (e.g. the V9990, the Konami SCC / SCC+) — a
    *greenfield* axis, with no oracle.** Additive, own-design BASIC support for hardware
    that never had official BASIC: correctness is defined by our own spec and the
    hardware's documentation (or our own characterisation of it, see above), and the rule
    is *additive-compatible* — new verbs and `SCREEN` numbers above the built-in range,
    standard programs untouched. Third-party BASIC extensions for this hardware exist,
    are proprietary, and are **not** a source. Out of charter until this document says
    otherwise.

## In one line

> zerobas reimplements MSX systems clean-room, and in doing so produces
> clean-provenance documentation of how they work. Both are the deliverable — and
> where good documentation does not yet exist, producing it is the point.
