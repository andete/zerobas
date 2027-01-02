# Portability — building & testing zerobas beyond macOS

zerobas is developed on macOS. This document records what makes it portable to
**Linux** and **Windows**, and the state of each piece. The work here is host-tooling
only — **the `.asm` sources, the provenance logs, and the clean-room firewall are
untouched.**

## Status

| Area | Linux | macOS | Windows |
|------|:-----:|:-----:|:-------:|
| Build the ROMs (`make build/basic.rom disk`) | ✅ | ✅ | ✅¹ |
| Build the patches (`make` / `make patches`) | ✅ | ✅ | ✅¹ |
| Emulator-free unit tests (`make unit-test`) | ✅ | ✅ | ✅¹ |
| Install openMSX machines (`make machines`) | ✅ | ✅ | ✅¹ |
| openMSX oracle probes (`probes/`) | ✅ | ✅ | ✅¹ |
| Automated CI | ✅ | by hand² | ✅ |

¹ Windows needs a Unix-style `make` + `pasmo` on `PATH` (MSYS2 / Git Bash / WSL).
  No code blocks Windows — there is no shell-script or hardcoded-path dependency.
² Built locally by the author on every change; the CI job is started by hand. See *CI* below.

## What the build actually needs

The **deliverable build** needs only `pasmo` + `python3` + `make` (+ a `/bin/sh`-style
shell for `make`'s recipes). All Python tooling is pure standard library and uses
`os.path.join`, so path separators are already correct on Windows. **No part of the
deliverable build needs openMSX** — that is only for `make machines` and the probes,
and those need *your own* reference ROMs, which are never shipped.

The **unit tests** (`make unit-test`, [`../tests/`](../tests/README.md)) are the
portable regression gate: an embedded Z80 core runs the assembled ROM directly, with
**no emulator and no reference ROMs**. They need only pasmo + python3.

## What was fixed (and how)

The original blockers were hardcoded macOS paths and a `/bin/sh` dependency.

1. **One place for host paths — [`../tools/openmsx_paths.py`](../tools/openmsx_paths.py).**
   Cross-platform discovery of the openMSX share dir, user dir, the `openmsx` binary,
   and the stock C-BIOS ROM — with Linux, macOS, **and Windows** candidates. The
   macOS-only candidate lists that used to be copied across several scripts are gone.

2. **The patch build is now Python, not shell —
   [`../tools/build_main.py`](../tools/build_main.py).** It replaces the two
   `build-patches.sh` scripts (deleted), so the patch build runs with no shell on any
   OS. Verified to reproduce all four committed `.ips/.bps` patches byte-for-byte. The
   `Makefile`s call it directly; pass `STOCK=<rom>` or let it auto-detect.

3. **The machine installer
   ([`../tools/install_machines.py`](../tools/install_machines.py))** now
   imports the shared discovery, gaining Windows `share`/user-dir support.

4. **The openMSX probes are PATH-first.** Every probe now resolves the emulator via
   `$OPENMSX` → `PATH` (`shutil.which`) → platform fallback, instead of hardcoding
   `/opt/homebrew/bin/openmsx`. So `openmsx` on `PATH` just works everywhere.

## CI

**While the repo is private, CI is manual-trigger only** (`workflow_dispatch`) — it
never runs automatically on push/PR, because private-repo Actions minutes are metered
and the Windows runner bills at 2×. You dispatch it when you actually want to verify a
target (Actions tab → *Run workflow*, or `gh workflow run ci.yml -f target=windows`),
picking `both`, `linux`, or `windows`. **When the repo goes public**, standard-runner
minutes become free — uncomment the `push` / `pull_request` block in the workflow to
get automatic CI on every change (the job `if:` conditions already fall through to
"always run" on those events).

[`../.github/workflows/ci.yml`](../.github/workflows/ci.yml) builds and tests in
jobs that run side by side:

- **`linux`** (ubuntu-latest) — builds the ROMs and the released files and runs `make unit-test`.
- **`static`** — the checks that need no emulator.
- **`recorded-a`**, **`recorded-b`** and **`recorded-c`** — the tests that run zerobas in openMSX and compare it with the recorded answers of the originals, in
  three parts that take about the same time. [tests/suites.txt](../tests/suites.txt) says which test is in which part.
- **`windows`** (windows-latest) — runs inside **MSYS2**, so the existing Unix-style
  Makefile (`mkdir -p`, `cp`, `rm`, `python3`) works unchanged. pasmo has no Windows
  package, so the job builds it from source (`./configure && make`) in the same
  environment — but that build is **cached** (keyed on the pasmo version) and the slow
  MSYS2 full-system update is **skipped**, so a typical run only pays for it once. The
  repo-wide [`../.gitattributes`](../.gitattributes) forces LF line endings so the
  runner's `autocrlf=true` cannot corrupt the Makefile or the tracked binary patches.

No job builds the `.ips/.bps` patches (they need a stock C-BIOS ROM, not a pure
build input) or starts an original machine (that needs your own reference ROMs).

**The macOS job runs only when started by hand**: `gh workflow run ci.yml -f target=macos`. It
builds from a clean checkout with Apple's own `make` and pasmo 0.5.5 from source, for a release or a
change to the build itself. It is not part of every push because GitHub often has no macOS
runner free within 15 minutes, and then marks the whole run as failed.

> **First-run note.** The Windows job exercises a toolchain (MSYS2 + a from-source
> pasmo) that cannot be validated without a Windows runner, so its first runs on
> GitHub may need a round or two of adjustment — that is exactly the proof-of-build
> signal it exists to provide.

## Known non-blockers

- The `Makefile` recipes use `mkdir -p`, `cp`, and `rm -rf`. These are fine under the Unix-style `make` Windows uses (MSYS2 / Git Bash /
  WSL). Making the Makefile cmd.exe-native is out of scope.
- `pasmo` itself has no Windows package; users build it from source or fetch a binary.
  Documented in the README build table.
