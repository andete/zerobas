<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Clean room, authorship and licence

What zerobas may be made from, who made it, and what you may do with it. The gate for contributions is [CONTRIBUTING.md](../CONTRIBUTING.md).

## Traceability is the whole point

Every constant, address, data table, and algorithm in this repo **must trace to
an allowed source.** This is not a guideline — it is the load-bearing property
that makes the code distributable.

- **[`PROVENANCE.md`](../PROVENANCE.md)** — the provenance index, pointing at one
  log per component ([`basic/`](../basic/PROVENANCE.md), [`tape/`](archive/tape/PROVENANCE.md),
  [`disk/`](../disk/PROVENANCE.md)). Each log has one row per item, marked `sourced`
  (traced to an allowed source) or `quarantined` (no allowed source; stubbed or
  derived, never copied).
- **Inline citations** — every non-obvious value or algorithm in the `.asm`
  files names its source in a comment (e.g. `; spec-bload-r.md §3`,
  `; MSX2 Technical Handbook, cassette I/O`).
- **[`docs/dev-workflow.md`](dev-workflow.md)** — how to add a feature and
  prove it correct: the per-feature checklist, the openMSX validation harness,
  and the tokeniser quirks a new session must know.

**The one test that governs every source.** Documentation may be used only where
it specifies a **published / standard interface the original was built to conform
to** — never where it reveals a reference implementation's *internals*. Internal
behaviour that appears in no published spec is reverse-engineered knowledge of
protected code, and stays forbidden even after it has been copied into a wiki, a
forum post, or an annotated "documentation" file. Each item below lists *what may
be taken from it*; nothing beyond that scope is sourced.

| Allowed source | What may be taken from it — and only this |
|----------------|-------------------------------------------|
| **MSX2 Technical Handbook** (Konamiman's public English translation) | documented BIOS / BDOS / hardware *interfaces*: entry addresses, calling conventions, work-area layouts. Never any reproduced ROM code. |
| **MSX Assembly Page** (`map.grauw.nl`) | the *standard* BIOS-call / system-variable interface it consolidates; corroborate against the TH for anything that looks implementation-internal. |
| **Public MSX-BASIC language & file-format reference** | language syntax / semantics and on-disk / on-tape file-format layouts (the user-visible contract). Never interpreter internals. |
| **Hardware datasheets** (TMS9918, AY-3-8910, i8255, MB8877A — the CF-3300 FDC — and the WD179x/WD2793-compatible reference) | full register / timing / command specs. Gold standard, no restriction. |
| **Open standards** (Microsoft FAT spec, ECMA-107) | FAT12 and 3.5" disk-geometry structures. |
| **National CF-3300 schematic** (open hardware) | FDC wiring / memory-mapped register window — hardware facts only (pin the exact document; see disk/PROVENANCE.md). |
| **C-BIOS** (BSD 2-clause) | system-variable *addresses* and standard-interface *facts* only (it is itself a clean-room BIOS). Do not copy its code/expression without honouring BSD-2. |
| **openMSX** (GPL) | hardware *register addresses / port maps* only — facts, never code (GPL must not enter this BSD-licensed tree). |
| **komkon MSX docs** (`fms.komkon.org`) | published hook / system-variable *address tables* (facts) only — not RE-derived routine-behaviour descriptions. |
| **Nextor Driver Development Guide** | the documented DPB / disk-driver *interface contract* only — never Nextor source code. |
| **Open-sourced third-party MSX software** (demos, homebrew — *low-tier, corroboration only*) | a non-authoritative *worked example* of how a **documented public hardware interface** is exercised, to corroborate a datasheet/oracle — never as primary documentation. Only the author's original work (nothing it lifted from a proprietary ROM); techniques, never copied code; never for BIOS/BASIC/DOS behaviour. See [`docs/allowed-sources.md`](allowed-sources.md). |
| **This project's own black-box oracle** | observed input→output behaviour of a real MSX. The gold standard — *provided it stays black-box*: observe outputs, never read or disassemble a reference ROM or any proprietary binary (BIOS, MSX-BASIC ROM, disk-ROM, MSXDOS.SYS, COMMAND.COM). |

**Forbidden, without exception:** any MSX-BASIC / GW-BASIC / BASIC-80 source or
disassembly; any reference BIOS / BASIC-ROM / disk-ROM disassembly; and the bytes
of any proprietary system binary (reference ROM, MSXDOS.SYS, COMMAND.COM) read as
anything other than an *oracle* — identical inputs in, observed outputs out. The
**MSX Wiki, MSX Resource Center, and other community reverse-engineering
compilations are NOT allowed sources**: where they merely restate a published
interface, cite that published source instead; where they reveal proprietary
internals, they are out. These rules must never be broken by a contributor or by
any tool or model — see [`CONTRIBUTING.md`](../CONTRIBUTING.md), which turns this
firewall into a contribution gate with a clean-room sign-off.

The **full rated, per-document catalogue** — every concrete document graded by
quality (A/B/C) and mapped to the MSX generation(s) it serves, including the
VDP / sound / CPU datasheets for MSX2 / MSX2+ / Turbo-R — lives in
[`docs/allowed-sources.md`](allowed-sources.md).

The behavioural specifications zerobas is built from live beside the code in the
component `docs/` directories (e.g. [`basic/docs/`](../basic/docs)), produced by
driving a real MSX in openMSX as a black box. The broader characterisation corpus
and workbench stay in a private analysis area (see [`PUBLISHING.md`](../PUBLISHING.md)).

## Authorship & AI assistance

This project is **human-authored and human-directed** by Joost Yervante Damad.
The architecture, the clean-room methodology, the oracle-not-answer-key approach,
and every design and staging decision are his; AI coding assistants (Anthropic's
Claude) were used as a **tool** under that direction — drafting, refactoring, and
exploring under review — much like a compiler or an editor's autocomplete, not as
an independent author.

A few consequences worth stating plainly:

- **Ownership.** The work is owned by its human author and licensed under
  [BSD-2-Clause](../LICENSE) (see *License* below). AI assistance confers no third-party
  rights: under Anthropic's terms the output belongs to the user, and Anthropic
  claims no copyright in it.
- **The `Co-Authored-By: Claude` trailer** on some commits is an attribution and
  transparency convention — a record that an AI assisted — **not** a legal
  co-authorship or rights claim.
- **The provenance firewall applies to the AI too.** The
  [clean-room rules](archive/tape/docs/clean-room-policy.md) bind every contributor *and
  every tool or model*: no MSX-BASIC / GW-BASIC / BASIC-80 source, and no
  reference BIOS/BASIC ROM disassembly, is ever read by a human or fed into a
  model. AI context is restricted to the same allowed sources, behavioural specs,
  and black-box oracle observations as a human contributor.

The real protection here is not copyright — much clean-room BIOS code, constrained
to a fixed hardware contract, is thinly protectable regardless of who or what
typed it — but the **provenance discipline** above: the demonstrable absence of
copied expression.

## License

The entire project — **both the code and the documentation** — is released under the
**[BSD 2-Clause License](../LICENSE)**, the same license as C-BIOS: use, copy, modify, and
redistribute for any purpose, provided the copyright notice and the disclaimer travel with
source and binary redistributions.

zerobas was released under the BSD Zero Clause License (0BSD) until 2026-11-22; copies
obtained under it keep that license. The change follows what zerobas has become: a staging
area for C-BIOS, where BIOS fixes, the disk ROM and the BDOS are proven against the reference
machines and then move into C-BIOS. One license on both sides lets that code move either way
as a plain copy.

- **No warranty, no liability.** The work is provided **"AS IS"**, without warranty of
  any kind; **in no event shall the author be liable** for any claim, damages, or other
  liability arising from its use (the full disclaimer is in [`LICENSE`](../LICENSE)).
- **Patents.** The author **asserts no patents** over this work and never will. The
  BSD 2-Clause License is patent-silent; this pledge states the intent plainly — information
  here is meant to be free, and patents only stifle that.
- **One license for code and docs.** A single permissive license keeps the project simple;
  BSD-2-Clause is widely accepted (Debian main among others) and carries the no-warranty
  **and** no-liability disclaimer.

This covers only zerobas's own work. It does **not** relicense anything it merely
interoperates with: **C-BIOS** keeps its own BSD-2-Clause notice and copyright holders, and **openMSX** stays GPL — zerobas
combines with them at runtime only and copies no code from either (see the provenance
firewall above).

The shipped main ROM carries **compiled C-BIOS bytes**, built from [`cbios/`](../cbios/).
C-BIOS's own BSD-2 notice therefore travels with it —
[`LICENSE.C-BIOS`](../LICENSE.C-BIOS).
