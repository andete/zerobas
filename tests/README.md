# Host-side unit tests (no emulator)

Fast, emulator-free unit tests for zerobas ROM routines. They execute the **real
assembled Z80 machine code** against a flat 64 KB memory using a small embedded
Z80 core — no openMSX, no machine ROM, no VDP/PSG/slots/timing. Each test runs in
tens of milliseconds (including a full `pasmo` assemble) and is deterministic, so
this is the fast regression layer beneath the differential openMSX probes in
[`probes/`](../probes).

## Run

```sh
make unit-test            # from the repo root
# or individually:
python3 tests/test_getdpb.py
python3 tests/test_tokenise.py
```

No dependencies beyond Python 3 and `pasmo` (already required to build).

## Coverage

```sh
make coverage             # or: python3 tests/coverage.py
```

`tests/coverage.py` monkeypatches the Z80 core's `step()` to log every executed
opcode address (no change to `z80.py`), runs the tests in-process per ROM group,
and reports **two** metrics:

1. **Block entry** (≈ basic-block) — for each label-delimited region, whether
   any test entered it. Finer than routine coverage, coarser than line.
2. **Instruction / line** — exact executed-instructions / total. Numerator is
   the logged executed addresses; the denominator comes from a small Z80
   instruction-length decoder in `coverage.py` (re-synced at every label, so a
   data byte can't desync it). This also lists **partially-covered** blocks —
   the untaken branch/error paths that block entry can't see.

   `exec_stmt` used to be this section's example, at `4/79`: every test called
   handlers directly, so the statement-dispatch switch itself was never
   executed. D-KW-2 replaced that switch with a table, and
   [`test_stmt_dispatch.py`](test_stmt_dispatch.py) now drives **every** entry
   through it on both builds — so a hole that had been sitting in plain sight in
   this paragraph is closed. Worth reading as a reminder that a partially-covered
   block in this report is a real gap, not report noise.

Constants (UPPERCASE) and named data tables are excluded so they don't
masquerade as un-executed code. Routines behind real disk/FDC/cassette I/O show
as uncovered because they're Tier-3 (openMSX-probe territory), not host-testable.

## How it works

- **`z80.py`** — an embeddable Z80 CPU core (instructions + flags only). Any
  opcode a tested routine reaches is implemented; an unimplemented one raises with
  the PC and byte, so a new test that hits a gap fails loudly and names the opcode
  to add. Swappable for a full core behind the same interface.
- **`msxtest.py`** — the harness. Loads a ROM + the `pasmo` symbol file into
  memory, lets a test `call()` any internal routine **by label**, `trap()`s BIOS
  or in-ROM dependency entry points (each becomes a Python callback), runs to the
  routine's `RET`, and exposes registers + memory for assertions.

A BIOS call (`CHPUT`, `RDVRM`, `DSKIO`, …) or an I/O-bound dependency
(`fat_mount`, …) becomes a Python stub that models the *documented contract*
(MSX2 TH / MSX Assembly Page / datasheet — no disassembly). The test asserts the
routine honours its side; the stub supplies the other side.

## Coverage

| Test | Tier | Stubs | Asserts against (oracle) |
|------|------|-------|--------------------------|
| `test_tokenise.py` | 1 (pure) | none | the token format (constants from the symbol file) |
| `test_expr.py` | 1 + 2 | `RDVRM`, `io_in` (VPEEK/INP) | pure math; MSX-BASIC `TRUE=-1`; the documented div-by-zero contract |
| `test_vars.py` | 1 (pure) | none | the documented 2-char keying / no-alias design; round-trip |
| `test_strvar.py` | 1 + 2 | `CHPUT` | the `[len][bytes]` descriptor layout; ASCII; the CHPUT contract |
| `test_print.py` | 2 | `CHPUT` | base-10 conversion + the documented PRINT-integer framing; CR/LF |
| `test_list.py` | 2 | `CHPUT` | LIST gives back what tokenise made of a line (self-justifying) |
| `test_screen.py` | 2 | `CHGMOD`/`CHGCLR`/`CLS`/`ERAFNK`/`DSPFNK` | the BIOS-call contracts + the colour sysvars |
| `test_vdpio.py` | 2 | `WRTVRM`, `io_out` | WRTVRM(HL,A) / OUT(port,val) against the fed operands |
| `test_poke.py` | 1 (pure) | none | `mem[addr]=val`; the error-path ERR number |
| `test_usr.py` | 2 | the USR target address | the USRTAB vector store; `ev_usr` calls it with `HL=arg` |
| `test_program.py` | 1 (pure) | `CHPUT`/`BREAKX` (neutralised) | the documented line-link layout; insert/replace/delete/relink |
| `test_tape.py` | 1 + 2 | PSG/PPI ports (`io_in`/`io_out`) | the documented FSK frame + STMOTR/PPI/PSG contracts; `tapin` decodes a synthetic waveform |
| `test_getdpb.py` | 2/3 (dep-mock) | `fat_mount`, `fat_total_clusters` | the 18-byte DPB, byte-for-byte vs the National CF-3300 oracle |
| `test_printusing.py` | 1 + 2 | `eval`, `str_eval`, `CHPUT` | the documented PRINT USING `#`/`!`/`&`/`\..\` field semantics; base-10 digits |

`test_getdpb.py` shows the dependency-mock technique: GETDPB reads the disk
through the FDC, so its two I/O dependencies are trapped and replaced by
callbacks that leave exactly the scratch a real 720 KB mount would — then
GETDPB's own field assembly runs for real and is checked against the oracle.
`test_printusing.py` reuses it for the format engine: `eval`/`str_eval` are
trapped to inject one value, so the leaf field-formatters (`pu_fmt_int`,
`pu_do_number`, `pu_do_string`) run for real against CHPUT capture.

Every expected value is justified by an independent oracle (math, the documented
MSX-BASIC / BIOS contract, a round-trip property, or a symbol-file constant) and
cited in the test — not copied from the ROM's own output. FAT/FDC sector I/O is
genuinely Tier-3 (it needs a disk-controller model) and stays in the openMSX
probes; `test_getdpb.py` already covers the DPB-builder slice of it. So for the
Phase-2 disk verbs the split is: the **in-RAM** logic is unit-tested here — the
crunch (`test_tokenise.py`, incl. the CALL device-name verbatim rule), the PRINT USING engine (`test_printusing.py`)
— while the **sector-moving** halves (GET/PUT's `fat_rand_*`, CALL FORMAT's
filesystem writes) stay openMSX-only (`disk_probe_getput.py`,
`disk_probe_format.py`).

## Scope and limits

- **Establishing truth vs locking it in.** These tests *lock in* behaviour the
  differential probes already established as oracle-true; they can't *discover*
  truth (no reference machine here). Workflow: differential probe (openMSX, slow)
  proves a routine matches real hardware → freeze the bytes → unit test guards
  them fast. Complementary layers, not a replacement.
- **Contract, not BIOS.** A stubbed BIOS validates *zerobas's* side of the call.
  Faithfulness of the stub to the real entry point is the test author's
  responsibility (cite the source, as the code does).
- **Good fits:** the tokeniser, expression evaluator, `LIST`, line-link
  editor, FAT12 math, the DPB builder, PRINT formatting (capture the CHPUT
  stream). **Poor fits (leave in openMSX):** FDC register timing, inter-slot
  CALLF, VDP/interrupt behaviour, the combined-machine integration.

## Adding a test that starts openMSX

These tests are not in this folder: they are the scripts in [`probes/`](../probes). [suites.txt](suites.txt) lists them all. An entry has a
name, where it runs, what it needs and what it checks, and below that its commands:

```
abort-acceptance  a  # An error that no handler catches ends the program, STOP and CONT included
    probes/basic/basic_probe_abort_depth.py --gate --zb-machine zerobas_MSX1_EU_DISK
```

`make abort-acceptance` runs it. The `a` puts it in the first of GitHub's three parts, where it runs at every push. The other words
are explained at the top of the file.

## Adding a test

Drop a new `tests/test_<thing>.py` in place — `tests/run.py` (what `make
unit-test` calls) auto-discovers every `test_*.py`, so there's no runner or
Makefile to edit. Each file assembles its own ROM to `/tmp` and exits 0 on pass.

1. Build to a scratch path and load it: `Machine("/tmp/x.rom", "/tmp/x.sym", rom_base=...)`.
   (Tests assemble to `/tmp` so they never touch committed ROMs.) `rom_base` has no
   default: it is where the image's first byte goes -- $4000 for the disk ROM, the BASIC image base for BASIC (an image carrying islands is
   placed so it ends at $7FFF), and a page-0 patch such as `tape/tape.asm@b9fe47e1a` its lowest
   `org`, e.g. `rom_base=0x00E1`. The pasmo symbols are absolute, so they line up.
2. `m.trap("some_bios_or_dependency", callback)` for anything that does I/O.
3. `cpu = m.call("routine", hl=…, de=…)`, then assert on `m.mem[...]` / `cpu.*`.
4. Build expected values from `m.sym[...]` named constants where possible, so the
   test can't drift from `sysvars.inc`.

### Tier-2 helpers (BIOS-stub tests)

The harness has shortcuts for the common console/BIOS patterns:

- `out = m.capture_chput()` — traps `CHPUT` and accumulates every emitted byte;
  read `out` after the call. For `PRINT`/`LIST`/string output.
- `log = m.record("CHGMOD")` — traps a BIOS entry and logs a register snapshot
  per call (`[{'a':…, 'hl':…}, …]`) without modelling an effect. For calls whose
  contract is "invoked with these args" (`CHGMOD`, `WRTVRM`, `CHGCLR`, …).
- `log = m.record_out()` — captures every `OUT (port, val)` (for the `OUT`
  statement). The core also has `cpu.io_in` for `IN`/`INP`.
