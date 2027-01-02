<!-- Copyright (c) 2026 Joost Yervante Damad -->
<!-- SPDX-License-Identifier: BSD-2-Clause -->

# probes/ — the openMSX oracle harness

This is the **reproduction half** of zerobas's [dual mission](../MISSION.md): the
emulator-driven probes that establish, against original machines in openMSX, that
zerobas does what an MSX does — and that capture,
as observed facts, behaviour no public source documents.

Where [`tests/`](../tests) is the fast, emulator-free regression layer (a Z80
core in-process; `make unit-test`), `probes/` is the **heavy oracle layer**: it
boots openMSX, drives a routine through its *public entry points only*, and reads
back registers / memory / VRAM / disk sectors. A reference machine is used **only
as a black box** — identical inputs in, observed outputs out. No probe reads,
dumps, or disassembles any reference ROM. This is the clean-room discipline of
[CONTRIBUTING.md](../CONTRIBUTING.md) made executable.

## Layout

A test is in the folder of its subject. [tests/suites.txt](../tests/suites.txt) lists the tests that run regularly, what each one checks and how
to start it.

| Folder | Subject |
|-----|----------|
| [`basic/`](basic) | The statements and functions of BASIC, the editor and the screen |
| [`disk/`](disk) | Disk BASIC, the disk ROM's calls and MSX-DOS |
| [`dos2/`](dos2) | The MSX-DOS 2 kernel and its Disk BASIC |
| [`tape/`](tape) | The cassette: the BIOS calls, and programs and files on tape |
| [`kanji/`](kanji) | The kanji mode: the screens, typing, the printer |
| [`bios/`](bios) | The calls of the BIOS, the sub-ROM, FM music and the turbo R; `bios/spec/` has the rules that the pages in docs/ state |
| [`start/`](start) | What happens between power-on and the prompt |
| [`cartridge/`](cartridge) | What a cartridge gets from BASIC: the hooks, and the calls at fixed addresses |
| [`programs/`](programs) | Whole programs, and the random tests |
| [`sessions/`](sessions) | Typed sessions that the other tests use |
| [`lib/`](lib) | What they share: starting openMSX, typing, reading the screen, the recorded answers |

What an original machine answered is in [`tests/recorded/`](../tests/recorded) and [`evidence/`](../evidence).

Each probe is self-contained: it locates `lib/` and its sibling probes relative
to its own path, so it runs from anywhere with no `PYTHONPATH` set-up.

## Prerequisites

1. **openMSX** on your `PATH` (or `$OPENMSX`, or `--omsx <path>`).
2. **Build artifacts** — `make all` (produces `build/zerobas-main-eu.rom`, `build/disk.rom`)
   and `make test-dsk` (produces `disk/test720.dsk`, a reproducible FAT12 image).
3. **openMSX machines** — `make machines` installs the zerobas machines
   (`zerobas_MSX1_EU`, `…_BASIC_DISK`, and a region-universal `…_TAPE`) plus the
   CF-3300 provider oracle. (`make machines` omits the oracle test machine.)
   The acceptance gates use `zerobas_MSX1_EU_DISK` from `make machines`.
4. **Reference ROMs — you supply them.** The differential probes compare against
   proprietary reference machines (`Philips_VG_8020`, `National_CF-3300`) and, for
   the BDOS probes, a real MSX-DOS 1 disk. These ROMs/disks are **never shipped
   here** (see [PUBLISHING.md](../PUBLISHING.md)); install your own legally-obtained
   copies into openMSX. Tape corpora (`.cas` / `.wav`) are likewise yours to
   supply via `--corpus` / `$MSX_TAPE_CORPUS` and `--wav-dir` / `$MSX_TAPE_WAVS`.

## No window and no sound

Somebody is working on the computer that runs the tests, so a test opens no window and makes no sound. Two things see to that:

- The script says `set renderer none`.
- Every openMSX is started through `omsx_preflight.guarded(...)` (or through `lib/msxrun.py`, which uses it). It gives openMSX no video device and no
  sound device, whatever the script says or leaves out. `tools/check_probe_preflight.py` refuses a script that starts openMSX in another way.

Leave out `set sound_driver null`: it makes a long run about a third slower on a Mac and adds nothing. The emulated sound chips work the same without a sound
device, so `lib/psgtrace.py` and recording to a cassette don't need one. A test that is meant to be seen or heard sets `SDL_VIDEO_DRIVER` or
`SDL_AUDIO_DRIVER` itself; ask first, it takes over somebody's screen.

## One openMSX for many cases

`omsx_repl.run_cases` gives every case a machine as it is just after switching on, but not an openMSX of its own: for zerobas machines it goes back
to a saved state in one that is already running (`lib/station.py`), which costs 2 to 4 ms instead of 80. A case with a cartridge, a tape, held keys or
its own Tcl still gets its own openMSX, and so do the original machines. `ZEROBAS_STATION=0` starts one for every case; use it when a case behaves
strangely. `make station-check` tests that nothing of one case is left for the next.

When you compare two runs of zerobas, set `ZEROBAS_REFCACHE=refs`. Without it the second run gets the stored answers of the first.

## Running

```sh
# headline differential oracles
python3 probes/disk/disk_probe_dskio.py  --dsk disk/test720.dsk      # DSKIO == CF-3300
python3 probes/basic/basic_probe_print.py \
        --zb-machine zerobas_MSX1_EU_DISK                      # PRINT == VG-8020
python3 probes/tape/bios_probe_tapwrite.py --out /tmp/tapwrite.rom    # build a cassette-write cart

# end-to-end BDOS $05 LSTOUT on the C-BIOS target (through the tape LPTOUT $00A5)
python3 probes/disk/disk_probe_lstout_cbios.py                       # prints "LP!" via a logger

# every probe takes --help
python3 probes/disk/disk_probe_bdos.py --help
```

### Driving the REPL — `lib/omsx_repl.py`

A probe that types BASIC at the `Ok`/`ZB` prompt and scrapes the result from
VRAM should deliver its lines through **`omsx_repl.run_case(machine, mode,
lines)`**, NOT openMSX `type`. `type` drives the keyboard *matrix* on a fixed
emulated-time schedule, which is timing-fragile (a leading key can double, an
Enter can be swallowed mid-type). `omsx_repl` instead injects each line into the
BIOS type-ahead buffer (`KEYBUF $FBF0` + `GETPNT`/`PUTPNT`, published MSX2-TH
contract, no disasm) so the ROM tokenises it with no matrix scan — deterministic.

- `run_case(machine, "direct", [line])` — one direct-mode REPL line. A line past
  the 40-byte KEYBUF cap is chunked transparently (no length limit up to ~255).
- `run_case(machine, "stored", body_lines)` — run a program: the body statements
  are numbered `10`/`20`/… and `RUN`; use `as_stored(":"-joined line)` to split.
- `result_span` / `screen_tail` / `result_span_after_echo` — the reusable
  `[…]`-bracket value + error-tail extractors (machine-agnostic re `Ok` vs `ZB`;
  the prompt strings live in one place, `omsx_repl.PROMPTS`).

**Batched delivery is now the default for a whole matrix** (since `5cde8a8` fixed
`NEW`/`CLEAR` to reset variables + DEFtbl on zerobas's build — `omsx_repl.py
--selftest <machine>` reports `batching AVAILABLE`). A gate that boots openMSX
once per case pays the ~0.4 s boot ×N; batching amortises it to one boot for the
whole matrix (~20× on the float gate). Two entry points build the pattern:

- `run_cases(machine, specs, *, batch=True, reset=("CLS",))` — deliver a list of
  `(mode, lines)` in ONE boot, `reset` injected before each case. Pick the reset
  per matrix: `("CLS",)` when no case assigns a variable (screen-clean suffices);
  `("NEW","CLS")` when cases set typed vars / DEF defaults that must not leak.
  `batch=False` restores boot-per-case (power-on-fresh, `reset` ignored).
- `run_differential(ref, zb, specs, compare, *, isolate=…)` — the differential
  driver: delivers to both machines batched, judges each case with `compare`, and
  **self-heals** — any disagreeing case is re-run boot-per-case (authoritative),
  so results equal a full boot-per-case run while clean cases keep batch speed.
  This tames batching's one hazard: a case that *wedges* the interpreter (a
  tokeniser-derail literal like `1e10#` spins the machine so no `reset` recovers
  it, poisoning every follower in that shared boot). Declare known wedgers in
  `isolate` to keep them out of the batch; the self-heal catches undeclared ones.
- `--boot-per-case` on each converted probe forces `batch=False` end-to-end — the
  isolation escape hatch when a batched case looks wrong.

🔴 **DELIVERY IS VERIFIED, NOT ASSUMED** (D-DELIVER,
[`docs/archive/spec-probe-delivery.md`](../docs/archive/spec-probe-delivery.md)). Batching's
*other* hazard is that a case can silently lose a whole program line to an
alignment race — measured **1 in 30 at the default `step`** on the zerobas
machine, **0 in 30** on the reference — and the loss reads as plausible
semantics on both sides. So every `mode="stored"` case now reports the
line-number chain the machine actually held, just before its `RUN`;
`run_cases` announces a mismatch on stderr and re-runs that case boot-per-case,
and `run_batch` (which *is* that path) raises `APPARATUS FAILURE`. Opt out with
`verify_delivery=False` only if a probe deliberately drives line entry to
refusal. ⚠️ **`direct` mode is NOT covered** — there is no stored program to
interrogate; the per-probe echo guards are the instrument there.

The `basic_probe_float_{fmt,arith,vars}` probes use `run_differential`; copy them
as the template. `floatlit` and other breakpoint-synced probes (`--bp`, e.g. the
crunch/tokenise probes) are not flaky, use `omsx_run.py`, and stay boot-per-case
(they freeze the CPU at a landmark, so they can't share a boot — see
`docs/archive/spec-acceptance-batching.md` for the plan to batch them).

`make probe` runs one probe per component as a smoke check (needs steps 1–4 above).

`make bdos-acceptance` replays the whole BDOS surface: it (re)builds the
BDOSX/BDOSX2/BDOSX3/BDOSX0 exercisers and asserts each still converges
0-byte-identical to the stock oracle (`docs/archive/disk/tier2-bdos-coverage.md`). This is
the **standing regression gate** that turns the one-shot M19–M26 differentials into
"proven every release". Same oracle prerequisites as `make probe`; scope it with
`disk_bdos_acceptance.py --only BDOSX3`, or run it with `--list` to print
the replay plan without booting openMSX.

> **Disk-image safety.** openMSX can write back to a mounted `.dsk`. Probes that
> may write copy `disk/test720.dsk` to `/tmp` first; if you invoke one directly in
> write mode, point `--dsk` at a throwaway copy, never the committed image.

## Source of truth

zerobas is the **authoritative home** for these probes going forward. They are
own-authored ([BSD-2-Clause](../LICENSE)) and carry no reference-ROM bytes — develop new
zerobas probes here, in public, not in a private workbench. Proprietary oracle
material stays out of the tree by policy ([PUBLISHING.md](../PUBLISHING.md)).
