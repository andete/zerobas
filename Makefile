# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

# zerobas — build every deliverable.
#
# Requires pasmo (the assembler C-BIOS uses) and python3. Build from the repo
# root so the `include` paths in basic/main.asm resolve.
#
# `make` (the default `all` goal) builds everything that needs NO EXTERNAL CHECKOUT:
#   - build/zerobas-main-eu.rom, build/disk.rom        (the main ROM and the disk-interface ROM)
#
# THE SHIPPED BASIC IS build/zerobas-main-eu.rom -- the merged main ROM: one assembly of zerobas's C-BIOS
# (cbios/, its own copy of the C-BIOS source, cbios/UPSTREAM) with BASIC from BASIC_ORG up to $7FFF. MSX1 EU
# only for now (docs/variants.md). `make dist` packages it for openMSX. Everything builds from this tree.
#
# `make machines` is separate because openMSX machine configs are not portable
# files — they embed absolute paths to your openMSX ROMs and this repo — so they
# are an INSTALL into your openMSX user dir, not a build output. `make install`
# does `all` then `machines`.

# 🔴 A REFUSAL THAT LEAVES THE BAD ARTIFACT ON DISK IS DEFEATED BY RUNNING `make`
# TWICE. Without this, a recipe step that fails AFTER its target file exists (the
# pad_rom.py assert behind every $(PASMO) line is exactly that shape) leaves the
# broken ROM in build/ with a fresh mtime -- so the next `make` reports it
# "up to date", never re-runs the step that refused, and the whole gate chain
# proceeds on it. Measured twice, D-ROMJUDGE 2026-08-05
# (docs/archive/spec-rom-gate-judge.md §6.3): a truncated ROM took
# `make basic-reloc` to rc 0 with every gate OK, and a 0-byte one -- the artifact
# D-P0BASE's empty-input refusal exists to stop -- survived its own refusal the
# same way. GNU make deletes the target of a failed recipe only when asked.
.DELETE_ON_ERROR:

# Build artifacts (ROMs) go under build/ -- a gitignored scratch dir -- so a
# stale copy never lingers in the repo root where tools/probes pick it up.
BUILD := build

# zerobas-dos's disk image, fetched by its pin (the rule is further on; named here because a target's list reads it at once)
ZEROBAS_DOS_DSK := build/zerobas-dos-720k.dsk

# pasmo: zerobas's pinned pasmo fork once `make pasmo-fork` has built it (tools/pasmo_fork.py: the
# commit tools/pasmo-fork.pin names, cached per commit outside the tree), else the stock `pasmo` on PATH.
# PASMO=... on the command line or in the environment overrides both.
PASMO_FORK_PIN := $(shell cat tools/pasmo-fork.pin 2>/dev/null)
PASMO_FORK := $(wildcard $(or $(XDG_CACHE_HOME),$(HOME)/.cache)/zerobas/pasmo-$(PASMO_FORK_PIN)/pasmo)
PASMO ?= $(if $(PASMO_FORK),$(PASMO_FORK),pasmo)
# Extra flags for every ROM's assembly. With the fork, --no-overwrite: an address emitted twice
# is an error (an `org` over earlier bytes); the fork also refuses a `ds` that goes negative. Those
# checks are the fork's, so the gates build with it (CI's static job). Stock pasmo has no such flag.
PASMOFLAGS ?= $(if $(PASMO_FORK),--no-overwrite,)
# pasmo 0.5.3 or newer: the version every Linux distribution packages (Debian /
# Ubuntu 0.5.3-7). D-PASMO053 (2026-10-11): the sources had grown IFNDEF guards and
# a `--equ` override that 0.5.3 rejects ("Macro name expected" -- a tester's build);
# they are gone, and the images assemble BYTE-IDENTICAL under 0.5.3 and 0.5.5.
# Keep it that way: no IFDEF / IFNDEF (`IF DEFINED x` is 0.5.3's), no `--equ` -- CI's Linux job assembles with
# the distribution's 0.5.3. Checked here, at parse time, so a too-old pasmo gets a
# sentence, not a line number. Silent when pasmo is absent or its banner does not
# parse: then the first assembler call fails on its own.
PASMO_MIN := 0.5.3
PASMO_VERSION := $(shell $(PASMO) 2>&1 | sed -n 's/^Pasmo v\. *\([0-9][0-9.]*\).*/\1/p' | head -n1)
ifneq ($(PASMO_VERSION),)
ifneq ($(PASMO_MIN),$(firstword $(sort $(PASMO_MIN) $(PASMO_VERSION))))
$(error pasmo $(PASMO_VERSION) is too old: zerobas needs pasmo $(PASMO_MIN) or newer -- see QUICKSTART.md)
endif
endif
SRC   := basic/main.asm
# 🔴 EVERY basic/ SOURCE main.asm INCLUDES BELONGS HERE, AND NINE DID NOT (D-DEPS,
# 2026-09-11). `basic/deffn.asm` was missing, so an edit to it alone rebuilt
# NOTHING: the carve that retired `fn_deep` reported page-1 free UNCHANGED and
# the image byte-identical, which is what a build that did not happen looks like.
# The slice that came before it was saved only by also touching `sysvars.inc`,
# which IS listed -- luck, not a rule. Checked after the fix: a forced rebuild of
# the committed sources reproduces the committed patch bytes exactly, so nothing
# shipped stale; `make deps-check` now proves the list instead of trusting it.
DEPS  := basic/interp.asm basic/initext.asm basic/title.asm basic/repl.asm \
         basic/basicrom.asm \
         basic/vars.asm basic/strvar.asm basic/str-engine.asm basic/strmake.asm basic/strjoin.asm basic/strstore.asm basic/strspace.asm basic/expr.asm basic/poke.asm basic/catalias.asm basic/vdpio.asm \
         basic/clear.asm basic/usr.asm basic/time.asm basic/print.asm basic/screen.asm basic/screenmsx1.asm basic/key.asm basic/list.asm \
         basic/fat.asm basic/tape.asm basic/tapefile.asm basic/tapehead.asm basic/tapename.asm basic/tapewbyte.asm basic/csave.asm basic/cload.asm basic/files.asm \
         basic/field.asm basic/format.asm basic/extdev.asm basic/printusing.asm basic/program.asm basic/float.asm \
         basic/float-arith.asm basic/dacmath.asm basic/math-steps.asm basic/math-trig.asm basic/math-atn.asm basic/math-log.asm basic/math-exp.asm basic/math-pow.asm basic/math-rnd.asm basic/math-consts.inc basic/math-coeffs.inc basic/biosfnk.asm basic/input.asm \
         basic/arrays.asm basic/soundstmt.asm basic/play.asm basic/mcl.asm basic/graphics.asm basic/circle.asm basic/line.asm basic/linefill.asm basic/lineseg.asm basic/paint.asm basic/traps.asm \
         basic/read.asm basic/data.asm basic/fileitem.asm basic/onerror.asm basic/locate.asm basic/swap.asm basic/errtext.asm basic/trapstmt.asm basic/varfind.asm basic/varwalk.inc \
         basic/tokenise.asm basic/keyword.asm basic/number.asm basic/kwpack.inc basic/linestore.asm basic/linerange.asm \
         basic/linerefs.asm basic/renum.asm basic/auto.asm basic/numtext.asm basic/numwrite.asm \
         basic/fat-prim-body.inc basic/fat-delete-body.inc \
         basic/deffn.asm \
         basic/island-0160.asm basic/island-0b18.asm basic/island-0f36.asm basic/island-1502.asm basic/island-font.asm \
         basic/kwtable.inc basic/pubent-frcsng.inc basic/pubent-math.inc basic/pubent-getbyt.inc basic/pubent-coord.inc basic/drawentry.asm basic/pubent-ptrget.inc basic/fileopen.inc basic/filename.asm basic/filestmt.asm basic/mschan-in.inc basic/mschan-len.inc basic/nisrc.inc \
         basic/sysvars.inc cbios/src/hardware.asm cbios/src/systemvars.asm cbios/src/hooks.asm basic/aliases-early.inc

# zerobas-disk: a standalone 16 KB disk-interface ROM (not an IPS patch). Lives
# in internal slot 3-1; built with the same pasmo + pad_rom flow as the BASIC image.
DISK_SRC := disk/disk.asm
# disk.asm is an orchestrator that `include`s these parts (assembled with -I disk);
# listed as prerequisites so a change to any part triggers a rebuild.
# D-FATENG Option 2 (Joost, 2026-09-18): disk.rom assembles the SHARED FAT body
# too -- one engine, one source, two ROMs. It must be a prerequisite or an edit to
# it leaves disk.rom quietly stale; `rom-parts-check` refused exactly that.
DISK_PARTS := disk/equates.inc disk/init.asm disk/pageenv.asm disk/driver.asm \
              disk/fat.asm \
              disk/kernel.asm disk/kernel-console.asm disk/kernel-date.asm disk/kernel-chanout.asm \
              disk/kernel-chanrand.asm disk/kernel-basent.asm disk/kernel-wrblk.asm disk/kernel-rdblk.asm \
              disk/kernel-hooks.asm disk/kernel-append.asm disk/kernel-filecmd.asm disk/kernel-dskfmt.asm disk/kernel-errtext.asm disk/kernel-binio.asm \
              disk/kernel-dirsearch.asm disk/kernel-sysstmt.asm disk/guest.asm disk/far.asm \
              disk/runtime.asm \
              basic/fat-prim-body.inc basic/fat-delete-body.inc
# A bare `make` builds `all`, wherever that rule sits: it moved below the (since
# retired) SUB2_ROM's definition (2026-10-13), and the first rule in the file would
# otherwise win.
.DEFAULT_GOAL := all
DISK_ROM := $(BUILD)/disk.rom
# D-DISKDEAD: disk.rom needs a symbol table like the other two builds, because
# the dead-code sweep reports a span's ADDRESS and SIZE from it. Without one the
# disk arm could still say WHAT is dead but not WHERE or HOW BIG, which is the
# half that decides whether anyone acts on it.
DISK_SYM := $(BUILD)/disk.sym

# Default goal: the two ROMs, built with pasmo + python3 from this tree alone.
# 🔴 `all` IS DECLARED BELOW, NOT HERE: make expands a rule's
# prerequisites when it READS the rule. When SUB2_ROM was defined 33 lines later,
# `all` depended on an EMPTY name and a fresh `make` never built sub2.rom --
# every gate built it through other targets, so nothing saw it until the CI's
# nightly job ran `make all` on a clean runner (2026-10-13). Keep `all` below every
# variable it names.

$(BUILD):
	mkdir -p $(BUILD)

$(DISK_ROM): $(DISK_SRC) $(DISK_PARTS) disk/basic-resident-abi.inc | $(BUILD)
	$(PASMO) $(PASMOFLAGS) -I disk --bin $(DISK_SRC) $(DISK_ROM) $(DISK_SYM) > $(BUILD)/disk.asmlog 2>&1 || { cat $(BUILD)/disk.asmlog; exit 1; }
	@python3 tools/asm_warnings.py --show disk $(BUILD)/disk.asmlog
	python3 tools/pad_rom.py $(DISK_ROM) 16384

disk: $(DISK_ROM)

# --- the DOS 2 kernel, a ROM of its own (docs/archive/dos2-kernel-plan.md); not part of `all` ---
DOS2_ROM := $(BUILD)/dos2.rom
$(DOS2_ROM): $(wildcard disk2/*.asm disk2/*.inc) disk2/build.py | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 disk2/build.py $(DOS2_ROM)
# the turbo R's own, which does as its kernel 2.31
DOS2TR_ROM := $(BUILD)/dos2_msxtr.rom
$(DOS2TR_ROM): $(wildcard disk2/*.asm disk2/*.inc) disk2/build.py | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 disk2/build.py --kernel 231 $(DOS2TR_ROM)

.PHONY: dos2 dos2-check dos2-check-fcb dos2-check-fcb-f37a dos2-check-format dos2-check-ramdisk dos2-check-devices dos2-check-console dos2-check-sessions dos2-check-f37a dos2-check-files dos2-check-files-sony dos2-check-kanji dos2-check-drv dos2-check-order dos2-check-2p dos2-check-tr dos2-check-turbor dos2-check-map dos2-check-primary dos2-check-moved dos2-check-larger dos2-check-zb dos2-check-second dos2-check-basic dos2-check-basic-zb dos2-check-original dos2-check-startdrive dos2-check-eight dos2-check-entries dos2-check-motor dos2-check-dos1
dos2: $(DOS2_ROM) $(DOS2TR_ROM)

# Our kernel against the recorded answers of kernel 2.20: the calls on devices on three machines, files and
# directories on two machines with a disk drive, when the driver is asked for a change, the mapper routines on one.
# The file parts run three emulators at a time themselves, so no -j here.
dos2-check: dos2-check-fcb dos2-check-badfat dos2-check-fcb-f37a dos2-check-format dos2-check-ramdisk dos2-check-devices dos2-check-console dos2-check-sessions dos2-check-f37a dos2-check-files dos2-check-files-sony dos2-check-kanji dos2-check-drv dos2-check-order dos2-check-2p dos2-check-tr dos2-check-turbor dos2-check-map dos2-check-primary dos2-check-moved dos2-check-larger dos2-check-zb dos2-check-second dos2-check-basic dos2-check-basic-zb dos2-check-original dos2-check-startdrive dos2-check-eight dos2-check-entries dos2-check-motor dos2-check-dos1
	@echo "dos2-check: every part agrees with kernel 2.20"
# Disk BASIC 2 on a disk whose FAT cannot be read in one place
dos2-check-badfat: $(DOS2_ROM) machines
	python3 probes/dos2/dos2badfat.py --check
dos2-check-fcb: $(DOS2_ROM)
	python3 probes/dos2/dos2fcb.py --rom $(DOS2_ROM)
dos2-check-fcb-f37a: $(DOS2_ROM)
	python3 probes/dos2/dos2fcb.py --f37a --rom $(DOS2_ROM)
dos2-check-format: $(DOS2_ROM)
	python3 probes/dos2/dos2fmt.py --rom $(DOS2_ROM)
dos2-check-ramdisk: $(DOS2_ROM)
	python3 probes/dos2/dos2ram.py --rom $(DOS2_ROM)
dos2-check-devices: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --devices --rom $(DOS2_ROM)
dos2-check-console: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --console --rom $(DOS2_ROM)
# MSX-DOS 2 itself; skipped without zerobas-dos and a system disk of one's own ($DOS2DISK)
dos2-check-sessions: $(DOS2_ROM)
	python3 probes/dos2/dos2sessions.py verify ready --rom $(DOS2_ROM)
dos2-check-f37a: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --f37a --rom $(DOS2_ROM)
dos2-check-files: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --sets --rom $(DOS2_ROM)
dos2-check-files-sony: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --sets --rom $(DOS2_ROM) --machine Sony_HB-F700P
dos2-check-kanji: $(DOS2_ROM) machines
	python3 probes/dos2/dos2kanji.py --rom $(DOS2_ROM)
dos2-check-drv: $(DOS2_ROM)
	python3 probes/dos2/dos2drv.py --rom $(DOS2_ROM)
dos2-check-order: $(DOS2_ROM)
	python3 probes/dos2/dos2order.py --rom $(DOS2_ROM)
dos2-check-2p: $(DOS2_ROM)
	python3 probes/dos2/dos2calls.py --devices --rom $(DOS2_ROM) --machine zerobas_MSX2P_JP
dos2-check-tr: $(DOS2_ROM) machines
	python3 probes/dos2/dos2calls.py --devices --rom $(DOS2_ROM) --machine zerobas_MSXTR_JP
	python3 probes/dos2/dos2calls.py --machine zerobas_MSXTR_JP_DISK --against 231
	python3 probes/dos2/dos2map.py --turbor
	python3 evidence/dos231_probe.py --check
	python3 evidence/dos2basend_probe.py --check zerobas_MSXTR_JP_DISK
dos2-check-turbor: machines
	python3 evidence/dos2k_boot_probe.py --turbor
	python3 evidence/trbasiccpu.py --check zerobas_MSXTR_JP_DISK
	python3 evidence/trbasiccpu.py --drivers zerobas_MSXTR_JP_DISK
	python3 evidence/trbasiccpu.py --second zerobas_MSXTR_JP_DISK
dos2-check-map: $(DOS2_ROM)
	python3 probes/dos2/dos2map.py --rom $(DOS2_ROM)
dos2-check-primary: $(DOS2_ROM)
	python3 probes/dos2/dos2primary.py --rom $(DOS2_ROM)

# the same sessions with ASCII's own system files
dos2-check-original: $(DOS2_ROM)
	python3 probes/dos2/dos2sessions.py verify ready --original --rom $(DOS2_ROM)
# and with a memory cartridge: of 64 KB, where the BIOS has page 3 in the cartridge and the kernel goes to the 128 KB inside, and
# of 512 KB, where the primary mapper is in a slot without secondary slots
dos2-check-moved: $(DOS2_ROM)
	python3 probes/dos2/dos2sessions.py verify ready --ext ram64k --rom $(DOS2_ROM)
dos2-check-larger: $(DOS2_ROM)
	python3 probes/dos2/dos2sessions.py verify ready --ext ram512k --rom $(DOS2_ROM)
# Disk BASIC 2, on MS-BASIC 2.1
dos2-check-basic: $(DOS2_ROM)
	python3 probes/dos2/dos2basic.py --rom $(DOS2_ROM)
# and on zerobas's own BASIC: the sessions that do not show free memory, FORMAT's menu or the drive's own errors
dos2-check-basic-zb: $(DOS2_ROM)
	python3 probes/dos2/dos2basic.py --rom $(DOS2_ROM) --machine zerobas_MSX2_EU --ext zerobas-disk files dirs calls program seqfile random killname copy errors full rootfull devices autoexec autoexec2 fields pathlen killname2 copy2 bufuse columns graphic twodisks twodisks2 twodisks3 linenums contabs devnames convert nodrive shortbin
# disk.rom as the second disk ROM: our kernel on it, and beside kernel 2.20 against the HB-F700P's own disk ROM
dos2-check-zb: $(DOS2_ROM) machines
	python3 probes/dos2/dos2calls.py --sets --rom $(DOS2_ROM) --machine zerobas_MSX2_EU_DISK
	python3 probes/dos2/dos2fmt.py --rom $(DOS2_ROM) --machine zerobas_MSX2_EU_DISK
	python3 evidence/dos2pages_probe.py --check
	python3 probes/programs/random_msxdos2.py --check
	python3 probes/programs/random_msxdos2.py --swap --check
	python3 probes/programs/random_msxdos2.py --turbor --check
	PASMO="$(PASMO)" python3 evidence/dos2screen_probe.py --check
	PASMO="$(PASMO)" python3 evidence/dos2errflush_probe.py --check
	python3 probes/programs/random_baddos.py --dos2 --check
	python3 probes/programs/random_baddos.py --dos2 --two --check
	python3 probes/programs/random_baddos.py --turbor --check
	python3 evidence/dos2verify_probe.py --check
	python3 evidence/dos2basend_probe.py --check zerobas_MSX2_EU+zerobas-dos2+zerobas-disk
# two more disk ROMs behind the kernel's
dos2-check-startdrive: $(DOS2_ROM)
	python3 probes/dos2/dos2startdrive.py --rom $(DOS2_ROM)
# the fixed addresses that MSX-DOS 1 calls, and its words for a break
dos2-check-entries: $(DOS2_ROM)
	python3 probes/dos2/dos2entries.py --rom $(DOS2_ROM)
	python3 probes/dos2/dos2break.py --rom $(DOS2_ROM)
# MSX-DOS 1 itself, on kernel 2.20 and on ours: short sessions, then the long one of `make dossession-acceptance`
dos2-check-dos1: $(DOS2_ROM)
	python3 probes/dos2/dos2dos1.py --rom $(DOS2_ROM)
	DOSSESSION_REF_MACHINE="Philips_NMS_8250 -ext msxdos2" DOSSESSION_ZB_MACHINE="Philips_NMS_8250 -cart $(DOS2_ROM) -romtype MSXDOS2" python3 -u probes/disk/disk_probe_dossession.py
# up to six disk interfaces, by way of two slot expanders
dos2-check-eight: $(DOS2_ROM)
	python3 probes/dos2/dos2eight.py --rom $(DOS2_ROM)
dos2-check-second: machines disk/empty720.dsk
	python3 probes/dos2/dos2second.py

# --- disk-standalone-check: disk.rom builds from disk/ + the COMMITTED ABI include alone (C-BIOS step 2) ---
# tools/disk_standalone_check.py copies only these sources into an empty directory, assembles with pasmo (no make,
# no build/, no main-ROM symbols) and requires the image byte-identical to $(DISK_ROM). A port (C-BIOS) builds it
# the same way: `pasmo -I disk --bin disk/disk.asm disk.rom` from a tree holding these files.
disk-standalone-check: $(DISK_ROM)
	PASMO=$(PASMO) python3 tools/disk_standalone_check.py $(DISK_ROM) $(DISK_SRC) $(DISK_PARTS) disk/basic-resident-abi.inc

all: $(MAIN_ROM) $(DISK_ROM)

# --- BASIC's part of the main ROM --------------------------------------------------
# The chain is one way: $(DISK_ROM) includes a file of RAM addresses made from $(RELOC_SYM), which comes from
# $(MAIN_ROM), so $(MAIN_ROM) must never depend on it (a build-graph cycle).
# The phony `basic-reloc` checks both and is no one's prerequisite.
RELOC_ROM := $(BUILD)/basic-reloc.rom
RELOC_SYM := $(BUILD)/basic-reloc.sym
# The merged main ROM (tools/build_main.py).
MAIN_ROM   := $(BUILD)/zerobas-main-eu.rom
# BASIC's part of the merged main ROM, for the layout tools: build_main.py writes both files
# (and build/main.asmlog) with $(MAIN_ROM). No-op followers, the pattern GNU make 3.81 needs.
$(RELOC_SYM): $(MAIN_ROM)
	@python3 tools/asm_warnings.py --show main $(BUILD)/main.asmlog
$(RELOC_ROM): $(MAIN_ROM)
	@: # written by tools/build_main.py

# --- the disk ROM's RAM addresses and constants ---------------------------------------
# BASIC's work-area cells and a few constants the disk ROM uses, made from the main ROM's symbol file, so a cell that moves
# cannot leave disk.rom writing the old address. No code address is in it (tools/check_dead_code.py).
disk/basic-resident-abi.inc: $(RELOC_SYM) tools/gen_resident_abi.py
	python3 tools/gen_resident_abi.py $(RELOC_SYM) disk/basic-resident-abi.inc

diskrom-abi-check: disk/basic-resident-abi.inc $(RELOC_SYM)
	python3 tools/gen_resident_abi.py --check $(RELOC_SYM) disk/basic-resident-abi.inc

# The disk ROM calls the main ROM from page 1, so nothing there may lead into page 1.
diskrom-reach-check: machines
	python3 tools/check_diskrom_reach.py

# --- The math functions' constants ----------------------------------------------
# Our own fits (tools/gen_math_coeffs.py). The rule keeps a change of the generator from leaving old constants in the ROM.
basic/math-consts.inc: tools/gen_math_coeffs.py
	python3 tools/gen_math_coeffs.py --emit
basic/math-coeffs.inc: basic/math-consts.inc ;

# --- every file a ROM INCLUDES must be a prerequisite of that ROM -----------
rom-parts-check:
	python3 tools/check_rom_parts.py

# The layout of the merged main ROM and the walls of both ROMs: BASIC's part of the main ROM
# ($(RELOC_ROM) / $(RELOC_SYM), cut from the merged build by tools/build_main.py) has no "A" at
# $4000 and stays inside its region; the island plan, the disk ROM's free room, the kwtable
# copies and the disk ROM's include agree with the build.
basic-reloc: $(RELOC_SYM) $(RELOC_ROM) $(DISK_ROM)
	python3 tools/check_reloc.py $(RELOC_ROM) $(RELOC_SYM)
	python3 tools/pin_plan.py --holes --rom $(RELOC_ROM)
	python3 tools/check_disk_walls.py $(DISK_ROM)
	python3 tools/gen_resident_abi.py --check $(RELOC_SYM) disk/basic-resident-abi.inc
	python3 tools/check_dead_code.py $(RELOC_SYM) $(DISK_SYM)
	python3 tools/check_cbios_dead.py
	python3 tools/audit_citations.py
	python3 tools/check_citation_paths.py

# Transitive dead-code sweep, BOTH builds (docs/archive/spec-deadcode-gate.md). A step of
# `basic-reloc` above, since unreachable code is exactly the finding that goes
# unread when it is only advisory: the carve the ROM REGION STRUCTURE REVIEW took
# had been printing in pasmo's warning noise for months (and pasmo could only see
# two thirds of it -- `Var never used` is per-symbol, so it cannot see a routine
# reached only from OTHER dead code).
#
# ⚠️ IT HANGS OFF THE `basic-reloc` PHONY TARGET, NEVER OFF THE $(RELOC_SYM) FILE
# RULE. It needs BOTH .sym files, and $(DISK_ROM) already depends on $(RELOC_SYM)
# through disk/basic-resident-abi.inc -- so making $(RELOC_SYM) depend back on
# $(DISK_SYM) would close the build-graph cycle this Makefile is shaped to avoid
# (see the $(RELOC_ROM) rule's note above).
#
# `make deadcode` is the same sweep in --report mode: it prints the allowlisted
# spans too and always exits 0, for use while writing a routine ahead of its
# caller. tools/deadcode-allow.txt is the escape valve -- and a CONTROL, not a
# suppression list: the gate asserts every entry is still detected as dead, which
# is the only warning available for this tool going blind and reporting a clean
# tree while measuring nothing.
deadcode: $(RELOC_SYM) $(DISK_ROM)
	python3 tools/check_dead_code.py --report $(RELOC_SYM) $(DISK_SYM)

# --- D-ALIASGATE: an `equ` emits no bytes, so `deadcode` above cannot see an
# unreferenced ALIAS of a code label. This is that arm. Source-only: no ROM, no
# symbol table, no build dependency.
dead-alias-check:
	python3 tools/check_dead_aliases.py --selftest
	python3 tools/check_dead_aliases.py

# --- D-PASMO053: pasmo 0.5.3 (what Debian / Ubuntu ship) assembles a use of an
# `equ` whose value is not known in pass 1 -- an alias of a LATER label -- as 0,
# silently, when the use stands above the equ line (0.5.5 gets it right). This
# walks each build in assembly order and refuses such a use. Source-only.
alias-order-check:
	python3 tools/check_alias_order.py --selftest
	python3 tools/check_alias_order.py

# --- D-FILESIZE (Joost 2026-10-23): no tracked file over 1 MiB outside
# tools/large-files-allow.txt. 0b417fb3 pushed a 21 MB probe log to the public repo
# with every gate green; the pre-commit hook (tools/git-hooks/pre-commit, enabled by
# `git config core.hooksPath tools/git-hooks`) runs the same check on the staged set.
# The same script holds the 1,000-line rule for source files (tools/long-files-allow.txt).
size-check:
	python3 tools/check_file_sizes.py --selftest
	python3 tools/check_file_sizes.py

# --- Layout invariant (D-LAYOUTINV) -------------------------------------------
# The property a LAYOUT PASS is allowed to preserve: every routine keeps its
# ORDERED INSTRUCTION SEQUENCE, and only its address and the FORM of its branches
# may move. Strictly stronger than "the battery is green" -- a battery samples
# behaviour, this asserts the code is the same code.
#
# 🔴 DELIBERATELY IN NO RUN. It is vacuous without a
# recorded baseline, and the baseline is meaningful only for the duration of a
# pass: ordinary work CHANGES routine bodies, which is exactly what this refuses.
# Collected, it would be red on every normal commit and would teach its readers
# to ignore it. Record before a pass, check after each step, delete when done.
layout-invariant:
	python3 tools/check_layout_invariant.py

layout-invariant-record:
	python3 tools/check_layout_invariant.py --record

layout-invariant-selftest:
	python3 tools/check_layout_invariant.py --selftest

# --- Redundant-load sweep (D-LOADSWEEP) ---------------------------------------
# The gate D-RETLN asked for on 2026-08-02 and did not get: it carved 160 dead
# bytes of one shape (`call skip_spaces` / `ld a,(hl)`, where the callee already
# returns with A = (hl)) and filed the SHAPE, noting "a redundant-load sweep is a
# two-line matcher". Seventeen days later D-EVSPDUP found the identical idiom at
# `ev_sp` BY HAND while scouting 5 B for something else, carved 72 B from
# expr.asm, and left NINE MORE SITES in two other files -- which this sweep found
# on its first run, for a further 27 B. That is why it FAILS rather than reports.
#
# It PROVES only the tight-skip-loop shape (`ld a,(PTR) / cp / ret cc / inc PTR /
# jr back`) and flags everything else as a CANDIDATE for a human to read; it
# resolves each site to its ENCLOSING LABEL's region rather than to its file,
# because str-engine.asm spans both and pricing it by file got 18 B of low region
# wrong. Needs $(RELOC_SYM) for that resolution -- it degrades to "region
# UNRESOLVED" without one rather than guessing.
redundant-load-check: $(RELOC_SYM)
	python3 tools/redundant_load_sweep.py

# --- D-PERFPIN: the standing ASYMMETRIC performance check ---------------------
# Joost's policy is "faster or comparable is not a worry; significantly SLOWER
# is", and the PAINT item proposed a standing check for it. 🔴 BUT "slower than
# both references" cannot be the gate: PAINT is 2x slower today and that is a
# filed, open on-par-speed item, so such a gate would be RED on arrival and teach
# nobody anything. This fires on DRIFT AGAINST A PIN instead -- it cannot go red
# for being slow, only for getting SLOWER -- and the reference columns are
# reported for context. It exists because the drift ALREADY happened unnoticed:
# the flood went 29.742824 (2026-08-25) -> 30.922748, +4.0%, with nothing
# watching. ~13 s; the mark stopwatch is exact and repeats bit-identically, which
# is what makes a 3% margin legitimate rather than optimistic.
perf-pin-check: machines
	python3 tools/check_perf_pins.py

# --- D-RAMCLAIM: a RAM free-space claim may not contain a NAME ----------------
# RAM figures in comments rot silently -- sysvars.inc advertised "376 B spare" where
# 10 were, for three slices, and the ASSEMBLER caught it rather than any reading.
# 🎯 The class bit again the day this was written: D-CTLPOOL added
# `CTLLIM equ $E056` and left a neighbour claiming `$E056..$E080 is FREE`.
# ⚠️ A CLAIM IS DECLARED (`; FREE-RAM $A..$B`), NOT PROSE-MATCHED. The first cut
# matched prose and reported 7 violations of which most were its own misreading
# -- a cell's own extent read as a claim, a layout table's "FREE" describing the
# named cell, a comment QUOTING a claim it had already corrected. Prose that
# still looks free-shaped is listed ADVISORY so the set can be migrated
# deliberately instead of hiding behind a tighter regex.
# 🔴 NAME-LEVEL ONLY, AND IT SAYS SO: an address is where a cell STARTS, never
# how long it is, so a cell can extend up into a claim from below (TOKBUF's
# 612 B delta is 36 B free). Extent needs the machine -- evidence/ramfree_probe.py.
ram-claim-check:
	python3 tools/check_ram_claims.py --selftest
	python3 tools/check_ram_claims.py

# --- ram-map-check: the EXTENT half `ram-claim-check` says it cannot do -------
# 🔴 THE OTHER GATE'S OWN HEADER NAMES THIS GAP: *"an address is where a cell
# STARTS, never how long it is ... promoting the sweeper to a gate on deltas
# alone would have encoded exactly the error the filing warned about."* That is
# still true, so this gate does NOT police the runs. What it polices is the
# PRECONDITION for ever being able to: every cell whose extent is not
# machine-readable is pinned in tools/ram-width-allow.txt, the list may SHRINK
# and may never grow, and a pin that stops matching is equally an error.
# 🙋 FILED BY JOOST, 2026-09-21: *"I'm a bit worried that it takes you so much
# time to figure out ram usage. Don't you have a single RAM map?"* -- no, and
# this is the start of one. It also prints the CROSS-ROM OVERLAY table, which is
# the question a per-component map cannot answer: which of main's cells does
# disk.rom's sector buffer sit on top of (docs/archive/disk/disk-code-home.md §5).
ram-map-check:
	python3 tools/ram_map.py --selftest
	python3 tools/ram_map.py --check

# --- pin-check: D-BASICINT's fixed-address entries ($3297 / $6CF3 / $73AC) ---
# Joost 2026-10-15: "We have to be careful that we do not create growing holes by
# pinning addresses." Each pin sits behind a `ds PIN-$` pad that absorbs every
# size change of the code before it; this fails when a pin's bytes are wrong.
# Until 2026-10-20 it also failed when the total pad exceeded a 4 B budget; then
# Joost: "I don't think we have to fill holes before pins exactly every time, but
# we do need to consider them free space we probably want to use again
# eventually." So a pad is FREE SPACE, not a failure: `make basic-reloc` lists it
# per hole (`pin_plan.py --holes`) beside the tail walls, and a later slice
# refills it (`python3 tools/pin_plan.py` names the candidates).
pin-check: basic-reloc
	python3 tools/pin_plan.py --check

# --- rigstick: the host joystick openMSX does not have (ruling 4's rig) -------
# D-RIGBLOCK: openMSX 21.0 has NO key-joystick pluggable (0 occurrences of
# `keyjoystick` in its binary) and builds `joystick1` from SDL's HOST
# enumeration, so the only route to STICK/STRIG is a device the host reports.
# 🔴 DELIBERATELY NOT IN THE BATTERY, AND THIS IS THE REASON. It cannot create
# its device without the RESTRICTED entitlement
# com.apple.developer.hid.virtual.device, so every emulator-facing arm would be
# inert -- and a gate that cannot fail is worse than no gate. It also needs
# swiftc, which nothing else in this tree does. `rigstick-selftest` covers the
# parser and the report encoder, which is the part a probe's verdict rests on;
# run it by hand. When a provisioning profile exists, wire it in then and say so.
rigstick: | $(BUILD)
	swiftc -O -parse-as-library -o $(BUILD)/rigstick tools/rigstick.swift

rigstick-selftest: rigstick
	$(BUILD)/rigstick --selftest

# `--probe` reports which of the two refusals this machine gives: nil (the
# entitlement is absent) or a SIGKILL before main (it was claimed unsigned).
rigstick-probe: rigstick
	$(BUILD)/rigstick --probe

# --- ram-map-doc: regenerate docs/ram-map.md ----------------------------------
# 🙋 JOOST, 2026-09-21: *"what I was expecting is a table that says for each RAM
# address what its purpose(es) is (are)."* That is docs/ram-map.md -- one row per
# ADDRESS, the cell's own comment as its purpose, and the column that says which
# of the OTHER component's buffers the address falls inside. `ram-map-check`
# above refuses when the file has drifted from this generator, the same
# discipline docs/tier-status.md already runs under.
ram-map-doc:
	python3 tools/ram_map.py --doc

# --- pasmo-fork: build the pinned pasmo fork into its cache directory ---------
.PHONY: pasmo-fork
pasmo-fork:
	python3 tools/pasmo_fork.py

# --- D-DEFFN §4.5: an ALIGNMENT assert over a MOVING symbol is a landmine ------
# `ram-claim-check` polices FIGURES; this polices the
# `IF <cond> / db UNDEFINED_SYMBOL / ENDIF` asserts themselves. Two shapes look
# identical and behave completely differently: a BUDGET assert (`IF $ > $4000`)
# is tripped by your own edit with the usual remedy, while an ALIGNMENT assert
# (`high X != high (X+n)`) is tripped by a STRANGER's unrelated edit upstream and
# its diagnostic names no remedy.
# 🎯 The rule is the CONJUNCTION: alignment-shaped AND an operand that can move.
# USRTAB, the published $F39A, cannot, and an assert over a pinned literal is a PROOF.
# ⚠️ ENFORCEMENT IS DETECTED IN THE SOURCE, not acknowledged in a list: the check
# looks for the `IF (low $) > n / ds` pad before the label, so deleting the pad
# turns the row red by itself instead of an allowlist entry quietly going stale.
build-assert-check:
	python3 tools/check_build_asserts.py --selftest
	python3 tools/check_build_asserts.py

# --- D-TXTCEIL: a line store may not grow past the string-pool floor ----------
# The store used to compare against the CONSTANT TXTMAX ($$DB00), so
# `CLEAR n,himem` never reached it and the program grew PAST HIMEM into the
# string and variable area, silently. store_line (basic/linestore.asm) bounds it by STKTOP.
# 🎯 ZEROBAS-ONLY ON PURPOSE. `PRGEND <= HIMEM - POOLSIZE` is a claim about this
# machine's own map and needs no oracle. lnblank's crf-oom* rows compare FRE(0)
# against references that reserve 293 + 267*MAXFILES below HIMEM; zerobas reserves
# 267 B a channel too, FCB #0 included (D-FCBSHAPE), so those rows measure the
# free-memory figure and not this bound -- the wrong instrument here.
# 🔴 c.fits IS NOT DECORATION: a one-sided invariant is trivially satisfied by a
# machine that stores NOTHING, so a bound that over-refused would read green
# without it. ~4 boots.
txtceil-acceptance: machines
	python3 probes/basic/basic_probe_txtceil.py --gate $(if $(ONLY),--only '$(ONLY)',)

# --- HOOK-EQUATE AGREEMENT gate (D-DSKOHOOK) ---------------------------------
# The MSX hook equates live in TWO files: basic/sysvars.inc (the side that
# CONSULTS a cell) and disk/equates.inc (the side that CLAIMS it). `H_DSKO` was
# wrong in BOTH and therefore invisible -- our disk ROM claimed the address our
# BASIC consulted, so every gate read `ok`; only a FOREIGN disk ROM would have
# shown it. Fixing one file alone would be worse than the bug.
hook-equate-check:
	python3 tools/check_hook_equates.py

# --- GENERATED-FIXTURE DEPENDENCY gate (docs/archive/spec-probe-diskdep.md) -----------
# `disk/test720.dsk` is GENERATED by `make test-dsk`, not tracked -- `git ls-files`
# does not list it. A target that runs a probe needing it and does not depend on it
# works only because some earlier target happened to build it. Four slices found one
# each, one at a time (D-ARYSITE `inputary`, D-FILESIDE `namspc`, D-COLDROW
# `stmtpend`, D-DISKDEP the remaining 48), which is what a class looks like when
# nobody has written its enumerator.
#
# 🔴 THE FILED SPLIT WAS WRONG AND THE MEASUREMENT SAYS SO. D-COLDROW filed a static
# 19-LOUD / 16-SILENT classification and warned that the silent half could AGREE
# while measuring nothing. D-DISKDEP moved the image aside and ran all seventeen
# candidates: EVERY ONE REFUSED -- `omsx_preflight` rc 2 (6), an own guard rc 2 (3),
# a `shutil.copy` traceback rc 1 (5), the `<NO DISK FIXTURE>` sentinel rc 1 (1), and
# a child probe's own guard through the acceptance runner rc 1 (1). The regex behind
# the split keyed on the VARIABLE NAME (`TEST_DSK`), so every probe that spells it
# `SRC_DSK` or copies through a local read as silent. There is no silent half.
# `make diskdep-selftest` is the calibration; a green run of this gate is not
# believed without it.
diskdep-check:
	python3 tools/check_disk_deps.py $(if $(LIST),--list,)

diskdep-selftest:
	python3 tools/check_disk_deps.py --selftest

# --- The merged main ROM ---------------------------------------------------------
# The 32 KB slot-0 main ROM: one assembly of C-BIOS's source (cbios/) with BASIC included
# (cbios/src/main_msx1_eu.asm, tools/build_main.py).
CBIOS_SRC  := $(shell git ls-files cbios/src cbios/Makefile cbios/version.txt 2>/dev/null)
# Real file rule so `machines` (and every *-acceptance gate that depends on
# it) rebuilds the merged main ROM when any BASIC or C-BIOS source changes.
$(MAIN_ROM): $(SRC) $(DEPS) $(CBIOS_SRC) tools/build_main.py | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/build_main.py --main
# The ROMs of the test machines from MSX2 to turbo R: the same BASIC on C-BIOS's MSX2, MSX2+ and turbo R. After the MSX1's ROMs, whose
# disk ROM they share.
$(BUILD)/msx2/main.rom: $(MAIN_ROM) $(DISK_ROM) tools/build_main.py tools/gen_resident_abi.py
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/build_main.py --msx2
# The others that recipe writes, after main.rom. Without a rule `make -q` calls such a file up to date, and a probe would run an old one.
MSX2_UP_ROMS = $(addprefix $(BUILD)/,msx2/logo.rom msx2/cbios-sub.rom msx2+/main.rom msx2+/logo.rom msx2+/cbios-sub.rom msxtr/msxtr.rom)
$(MSX2_UP_ROMS): $(BUILD)/msx2/main.rom ;
# The product machine boots to the prompt and runs a statement.
boot-check: machines
	python3 probes/basic/basic_probe_boot.py

# --- RETIRED: the slot-0 page-1 BASIC patch (lean build/basic.rom into stock C-BIOS) ---
# zerobas-msx1.ips/.bps were the shipped BASIC deliverable until 2026-07-29. They carried
# the LEAN 16 KB build, which is retired (RETIRE THE LEAN 16 KB CART, S2 --
# docs/archive/spec-lean-retire-s2-switch.md); the merged main ROM replaced it. Both files are deleted from the tree. If a lean build is ever wanted
# again it gets CHERRY-PICKED from the finished zerobas build rather than co-maintained
# here (user direction, 2026-07-29), so there is nothing to keep alive.

# The release step: everything, the merged main ROM and the disk extension.
release: all $(MAIN_ROM) disk-ext

# The disk ROM as an openMSX extension cartridge (any MSX1 BIOS, C-BIOS included): the ROM and its config.
DISK_EXT_DIR := $(BUILD)/disk-ext
disk-ext: $(DISK_ROM) tools/make_disk_extension.py
	python3 tools/make_disk_extension.py $(DISK_ROM) $(DISK_EXT_DIR)

# --- openMSX machines (docs/variants.md) ----------------------------------------
# Every variant, one installer: zerobas_<GEN>[_<REGION>][_DISK] for the four generations and four regions, the CF-3300 rig
# and the three extensions. A stamp: it reinstalls when a ROM or the installer changes.
MACHINE_DISK   := zerobas_MSX1_EU_DISK
MACHINE_NODISK := zerobas_MSX1_EU
CBIOS_ROMS := $(addprefix cbios/derived/bin/,$(shell python3 -c "import sys; sys.path.insert(0, 'tools'); \
                import install_machines as m; print(' '.join(m.CBIOS_ROMS))"))
# after the main ROM: its build makes a file with C-BIOS's Makefile too, and two of those at once in a fresh tree read each
# other's half-written dependency files
$(BUILD)/cbios-roms.stamp: $(CBIOS_SRC) | $(BUILD) $(MAIN_ROM)
	python3 cbios/tools/kanji_font.py --selftest
	python3 cbios/tools/kanji_words.py --selftest
	$(MAKE) -C cbios PASMO="$(PASMO)" $(CBIOS_ROMS:cbios/%=%)
	@touch $@
machines: $(BUILD)/machines.stamp
$(BUILD)/machines.stamp: $(MAIN_ROM) $(DISK_ROM) $(DOS2_ROM) $(DOS2TR_ROM) $(BUILD)/msx2/main.rom $(BUILD)/cbios-roms.stamp tools/install_machines.py \
                         tools/check_isr_page0.py tools/openmsx_paths.py $(wildcard cbios/configs/openMSX/*.xml cbios/configs/openMSX/extensions/*.xml)
	python3 tools/check_isr_page0.py
	python3 tools/check_isr_page0.py --selftest
	python3 tools/install_machines.py
	@touch $@

# --- the openMSX download (Joost, 2026-10-13) -----------------------------------
# "the primary use is with openMSX": a package to unzip, with the ready-made ROMs and the machines the tests run
# (tools/install_machines.py), ROMs by relative path. `dist` writes build/dist/ and build/zerobas-openmsx.zip (GitHub puts
# the zip on the rolling `nightly` release); `install-openmsx` also copies it into openMSX's user folder.
DISK_TEST_DSK := disk/test720.dsk

# part of dos2-check (above): $4029, which stops the motors of every disk interface
dos2-check-motor: $(DOS2_ROM) $(DISK_TEST_DSK)
	python3 probes/dos2/dos2motor.py --rom $(DOS2_ROM)

DIST_ROMS = $(MAIN_ROM) $(DISK_ROM) $(DOS2_ROM) $(DOS2TR_ROM) $(BUILD)/msx2/main.rom $(BUILD)/cbios-roms.stamp $(DISK_TEST_DSK)
dist: all $(DIST_ROMS)
	python3 tools/make_dist.py

# The package unpacked into an empty openMSX folder: every machine in it starts.
dist-acceptance: machines dist $(DISK_TEST_DSK)
	python3 probes/basic/dist_probe.py

install-openmsx: all $(DIST_ROMS)
	python3 tools/make_dist.py --install

# Build everything portable, then install the openMSX machine configs.
install: all machines

# A 720 KB FAT12 test image with deterministic content, for disk integration
# tests (see disk/TODO.md). Reproducible from the Microsoft FAT spec generator.

$(DISK_TEST_DSK): tools/make_test_dsk.py
	python3 tools/make_test_dsk.py $(DISK_TEST_DSK)

# The EMPTY-directory fixture (D-DSKMSG, docs/archive/spec-basic-dskmsg.md §3): the same
# geometry with NO files, so a bare `FILES`/`LFILES` walk ends on its first
# directory entry. It is a MOUNTABLE, WRITABLE volume -- which is the whole point,
# because "the directory is empty", "no file matches the filespec" and "there is
# no disk" are three dispositions that all print nothing or an error and are
# otherwise indistinguishable.
DISK_EMPTY_DSK := disk/empty720.dsk

$(DISK_EMPTY_DSK): tools/make_test_dsk.py
	python3 tools/make_test_dsk.py --empty $(DISK_EMPTY_DSK)

test-dsk: $(DISK_TEST_DSK) $(DISK_EMPTY_DSK)

# Host-side unit tests: execute the real assembled Z80 against an embedded Z80
# core — no emulator. Each test assembles to /tmp itself, so this needs no other
# target. tests/run.py auto-discovers every tests/test_*.py. See tests/README.md.
unit-test:
	python3 tests/run.py

# Code-coverage report for the unit tests: monkeypatches the Z80 core's step()
# to log executed opcode addresses (no production change), then buckets them
# against the symbol table to report per-routine entry coverage. See
# tests/coverage.py.
coverage:
	python3 tests/coverage.py

# Heavy openMSX oracle probes (the reproduction half of the mission; see
# probes/README.md). Unlike unit-test these BOOT openMSX and need the installed
# machines (`make machines`) plus YOUR own reference ROMs (VG-8020,
# CF-3300) — those are never shipped. `probe` smoke-runs one probe per component.
# Both zerobas-side probes name their machine here rather than defaulting to one: no probe
# picks the build under test any more (docs/archive/spec-lean-retire-s1-explicit-machine.md).
#
# ⚠️ basic_probe_print.py used to run zerobas as `--cart build/basic.rom` on the SAME
# Philips VG-8020 as the reference, so the two sides differed only in the inserted
# cartridge. zerobas's build is a slot-0 32 KB main ROM, not a cartridge, so retiring
# lean (S2, docs/archive/spec-lean-retire-s2-switch.md) makes this a machine-to-machine
# comparison -- C-BIOS + TMS9929A vs the VG-8020 -- which is the same footing the other
# 61 probes in probes/basic/ already stand on, but IS a real reduction in control. This
# is a smoke target; the verb's locked coverage lives in tests/ and the acceptance gates.
probe: $(DISK_ROM) $(DISK_TEST_DSK) machines
	cp $(DISK_TEST_DSK) /tmp/zerobas-probe.dsk
	python3 probes/disk/disk_probe_dskio.py --dsk /tmp/zerobas-probe.dsk \
	        --our-machine $(MACHINE_DISK)
	python3 probes/basic/basic_probe_print.py --zb-machine $(MACHINE_DISK)
	python3 probes/tape/bios_probe_tapwrite.py --out /tmp/zerobas-tapwrite.rom
	@echo "probe smoke OK (disk + basic + tape)"

# Standing BDOS acceptance gate: replays the BDOSX/2/3/0 exercisers and asserts
# each still converges 0-byte-identical to the stock oracle (turns the one-shot
# M19-M26 differentials into a re-runnable regression gate). HEAVY + oracle-
# dependent like `probe` (needs `make machines` + your CF-3300 reference
# ROMs); NOT part of the emulator-free `unit-test`. `make bdos-acceptance ONLY=BDOSX3`
# scopes it to one exerciser.
# D-DISKCONTRACT gap 1 (2026-11-17): "ours" is the SHIPPED machine ($(MACHINE_DISK)): the
# probes' default host is our disk.rom under the CF-3300's own BIOS (omsx_session.py's
# OURS_MACHINE), so the C-BIOS seams were never compared. Measured first: 25 / 25 converge
# there (evidence/DKC_bdos_cbios.out@a5bdd1314). The CF-3300-host run stays as bdos-cfhost-acceptance
# (the disk ROM as a cartridge under a real MSX's BIOS).
bdos-acceptance: $(DISK_ROM) machines
	ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_bdos_acceptance.py $(if $(ONLY),--only '$(ONLY)',)

# --- phydioerr-acceptance: PHYDIO's DSKIO error paths and a write vs the CF-3300 (D-DISKCONTRACT gaps 2 / 3) ---
phydioerr-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/disk_probe_phydioerr.py

# --- bdosf37d-acceptance: the BDOS through $F37D (a ROM program's entry) vs the CF-3300 (D-DISKCONTRACT gap 4) ---
bdosf37d-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/bdosf37d_acceptance.py
	ZB_GEOMETRY=360 ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/bdosf37d_acceptance.py   # 1DD, media $F8 (gap 13)

bdos-cfhost-acceptance: $(DISK_ROM)
	python3 probes/disk/disk_bdos_acceptance.py $(if $(ONLY),--only '$(ONLY)',)

# D-DSKFMT / D-SIDEWRITE: DSKFMT formats as the CF-3300 (the BPB, both FATs, the root;
# the boot CODE is our own loader) and the disk it makes works -- MSX-DOS's BDOS writes
# a record to it and reads it back, both machines. CHOICES=1,4 for a short run (choice
# 4 takes the CF-3300 ~3 minutes).
dskfmt-acceptance: machines
	ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 probes/disk/dskfmt_acceptance.py $(if $(CHOICES),--choices '$(CHOICES)',)

# --- bdosunop-acceptance: FCLOSE / SEQREAD of an FCB never opened (D-BDOSUNOP) ---
# The CF-3300 closes only an FCB whose root index holds an entry with its NAME
# ($FF and nothing written otherwise); SEQREAD of a size-0 FCB is end of file;
# and no file is open for write after a cold boot. Ours zeroed AUTOEXEC.BAS's
# cluster and size when a never-opened FCB was closed. CF-3300 vs ours: every
# A, every FCB afterwards and root entries 0..1 of the disk.
bdosunop-acceptance: machines $(DISK_TEST_DSK)
	python3 -u probes/disk/bdosunop_acceptance.py

# --- fmtdos-acceptance: D-DSKFMT from MSX-DOS (D-FMTFILL) ---------------------
# Our loader (the code DSKFMT writes at $1E) boots MSX-DOS on the CF-3300 and on
# ours; MSX-DOS's `format` runs the $4025 dialogue and leaves the SAME image on
# both (outside the boot code): the BPB, FATs, root, logical 0..13 zeroed and
# every data sector $40. Needs the DOS disk (as bdos-acceptance); CHOICES=1,4
# by default. It is in tests/local-suites.txt: the local run runs it live.
fmtdos-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/fmtdos_acceptance.py $(if $(CHOICES),--choices '$(CHOICES)',)

# Standing Disk-BASIC acceptance gate: the BASIC-side counterpart of bdos-acceptance.
# Replays the self-asserting disk_probe_* differentials over the Disk-BASIC verb
# surface (FILES/OPEN/FIELD/GET/PUT/SAVE/LOAD/...) and asserts each still converges to
# the oracle. HEAVY + oracle-dependent (needs `make machines` + the seed image
# + your CF-3300 reference ROMs); NOT part of the emulator-free `unit-test`. Scope with
# `make diskbasic-acceptance ONLY=FIELD`. See docs/archive/disk/diskbasic-acceptance-spec.md.
#
# The machine is named here, not in the probes: every probe reads $ZEROBAS_BASIC_MACHINE and has no default.
# The runner refuses to start if the machine does not resolve or does not run this tree's main ROM.
#
# There is no BDOS twin: the BDOS gate exercises the disk ROM under the real CF-3300 BIOS.

# --- the diskless target ------------------------------------------------------
# $(MACHINE_NODISK) is the product without a disk ROM: the hardware shape of the Philips VG-8020
# reference, so `nodisk-acceptance` scores a diskless zerobas against the machine it is meant to match.
# D-PUGATE: the PRINT USING format-specifier surface, 67 rows with an oracle.
# ⚠️ THIS ONE SCORES ZEROBAS AGAINST PINNED REFERENCE ANSWERS rather than
# re-booting both references: with the refcache off that would be ~140 extra
# boots. `--refresh` re-measures and rewrites the pins, and the plain run still
# boots all three sides. docs/archive/spec-basic-pufloat.md §18.
# D-CATGATE: the concatenation / first-error-wins rows. BOTH of these already
# exited non-zero on DIFF -- they were never the "prints divergences and exits 0"
# class. They were the OTHER one: an honest rc that no battery collects, which is
# not an oracle. D-CATFIX (2026-09-01) is the fix they guard, and nothing in
# probes/ carries `"AB"+(0*(1/0)+1)` at all.
# D-NAMEORD's diskless side. The reorder moved DISKSLOT_OK ahead of the new-name
# evaluation, so the driveless build could have answered the no-disk error where a
# type error is due. It does not -- and this gate is what keeps that true, on the
# target whose oracle (VG-8020) has no drive either.
# D-NAMEGATE: the NAME operand rows, with their FACES pinned. $(DISK_TEST_DSK)
# because it drives a scratch copy of test720.dsk.
namegate-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_namegate.py

nameord-acceptance: machines
	python3 probes/basic/basic_probe_namend.py

# --- D-ASCIIDIGIT: the ASCII-digit evaluator gap, held on TWO verbs -----------
# A numeric constant after an ASCII-parsed `AS` survives the crunch as ASCII on
# BOTH machines (D-CRUNCHBYTES read the stored program bytes off each), the
# reference evaluates it, and zerobas's `eval` has no ASCII-digit factor path --
# so it answers Syntax error. `OPEN "TS.DAT" AS 1` is the member that matters:
# the `#` is OPTIONAL after OPEN's `AS` (our own oo_parse_as_chan says so), so
# this is idiomatic BASIC that works on the reference and fails here.
#
# 🎯 THE CONTROLS ARE WHAT MAKE THE FAILING COLUMN THE ASCII DIGIT AND NOTHING
# ELSE ABOUT OPEN: the same open with `#`, and the same open with a VARIABLE in
# that position, both agree. `FIELD`'s number comes BEFORE its `AS`, so it is
# predicted OUT of the class and carried as a row rather than as an argument.
#
# Both divergences are PINNED BY FACE: a fix that lands makes this gate RED and
# tells you to delete the pin, which is the only way a closed divergence cannot
# rot into a silently-carried one. ONE REFERENCE (Disk BASIC; a diskless VG-8020
# cannot express these verbs). Oracle-dependent.
asciidigit-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_asciidigit.py --gate

catterm-acceptance: machines
	python3 probes/basic/basic_probe_catterm.py

# ⚠️ $(DISK_TEST_DSK): catusr imports basic_probe_runtail, which names the image.
# diskdep-check found this the moment the probe became a make target -- as a
# scratchpad file the dependency was real and invisible.
catusr-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_catusr.py

pusing-acceptance: machines
	python3 probes/basic/basic_probe_pusing.py --gate

nodisk-acceptance: machines
	python3 probes/basic/basic_probe_nodisk.py --gate

# D-FOREIGNBASIC (2026-12-04): zerobas's disk ROM under the VG-8020's OWN BASIC, screen for screen against the
# VG-8020 + NMS 1200; OPEN rows are the item's remaining work (an XPASS goes red). The two composed machines are
# installed first (tools/install-foreign-machines.py). Spec: the script's docstring.
foreignbasic-acceptance: $(DISK_ROM) $(DISK_TEST_DSK)
	python3 tools/install-foreign-machines.py --disk-rom $(DISK_ROM)
	python3 probes/disk/foreignbasic_acceptance.py

# our disk ROM in originals of all four generations: the recorded BASIC programs and random tests that use files
foreigndisk-acceptance: $(DISK_ROM)
	python3 tools/install-foreign-machines.py --disk-rom $(DISK_ROM)
	python3 probes/disk/foreigndisk_acceptance.py $(ONLY)

# The Disk-BASIC verbs, every one but the two that boot the MSX-DOS disk; their CF-3300 answers are
# recorded in tests/recorded/, so this runs on GitHub. ONLY= picks verbs and then nothing is left out.
DISKBASIC_DOS_VERBS := GET(RDBLK),PUT(WRBLK)
diskbasic-acceptance: $(DISK_ROM) $(DISK_TEST_DSK) machines
	python3 probes/disk/diskbasic_acceptance.py \
	        --machine $(MACHINE_DISK) \
	        $(if $(ONLY),--only '$(ONLY)',--skip '$(DISKBASIC_DOS_VERBS)')

# The two Disk-BASIC verbs whose round trip boots the MSX-DOS disk (BDOS RDBLK / WRBLK), on both machines.
diskbasic-dos-acceptance: $(DISK_ROM) $(DISK_TEST_DSK) machines
	ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 probes/disk/diskbasic_acceptance.py \
	        --machine $(MACHINE_DISK) --only '$(DISKBASIC_DOS_VERBS)'

# --- FAT-primitive ERROR-disposition gate (the half diskbasic-acceptance misses) --
# The 34 verbs above are oracle differentials over the SUCCESS path. They stay
# 34/34 GREEN with the shim layer's error tail deliberately neutered
# (`scf` -> `or a` in fatprim_bounce, basic/fat.asm) -- proved by experiment on
# 2026-07-27 during the shim collapse. This gate measures the other disposition:
# seven verbs at a nonexistent filename, each of which must reach STATUS != 0 in
# the tenant and come back Cy=1. With the tail neutered, FOUR of the seven report
# NOTHING AT ALL, which is what makes them a real instrument rather than a
# restatement of the success path. Self-check against zerobas's own lowercase
# `load error` on purpose: that wording is a DOCUMENTED divergence from the
# reference's "File not found", so an oracle differential here would fail on the
# divergence instead of on the disposition under test.
fat-error-acceptance: $(DISK_ROM) machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_fat_error_disposition.py \
	        --machine $(MACHINE_DISK)

# --- One temp root, statically enforced --------------------------------------
# `probes/lib/probe_tmp.py` owns `/tmp/zerobas` and points `tempfile.tempdir` at
# it, so every bare `tempfile.*` in the tree lands under ONE directory and
# "clean up everything this project wrote" is `rm -rf /tmp/zerobas`. This gates
# the three rules that keep it true: a bare tempfile call must reach the root,
# only probe_tmp may set it, and the hardcoded `/tmp/...` literals that predate
# it are PINNED (tools/temp-root-allow.txt) so the set can shrink but not grow.
# 🔴 The tree already lost this once: `tests/_tmp.py` solved it for the unit
# tests and nobody carried it to the probes, which cost 1.1 GB of orphans and a
# stochastic gate flake. Emulator-free, <1 s.
temp-root-check:
	python3 tools/check_temp_root.py --selftest
	python3 tools/check_temp_root.py

# D-UNTRACKED (2026-10-17): every file the build reads -- each `include` of a
# tracked source -- is tracked by git. cdaff14a once registered a new build input without committing it: every local gate was green (they
# build the working tree) and CI, a fresh checkout, was red for eight commits.
tracked-inputs-check:
	python3 tools/check_tracked_inputs.py --selftest
	python3 tools/check_tracked_inputs.py

# --- shared-body-check: every `.inc` under basic/ and disk/ must be ASSEMBLED --
# D-TRUNCLOAD's follow-up sweep. `deadcode-check` reasons about labels in an
# assembled image, so an UNASSEMBLED source contributes none and is invisible to
# it -- and a dead COPY of a live routine is worse than dead code, because it
# reads as the live one while being free to drift from it. Which is exactly what
# `basic/lineedit-body.inc` did -- it was DELETED 2026-08-31 once this gate had
# surfaced it and its relink copy had DIVERGED from the live one; commit 136aee8
# keeps the historical content.
shared-body-check:
	python3 tools/check_shared_bodies.py

# --- probe-reach-check: which probes does no `make` target ever run? ---------
# D-WALLIT §3.1 asked for the COUNT and nobody had it: 204 probes, 89 invoked,
# 11 imported by an invoked one, 104 unreached. `basic_probe_cas_verbs` returned
# an honest rc=1 for MONTHS because nothing collected it. The 104 are PINNED as a
# ratchet (tools/probe-reach-allow.txt) so the number can only go down; which of
# them earn a battery slot is the runtime-budget call TODO.md marks NEEDS-JOOST.
probe-reach-check:
	python3 tools/check_probe_reach.py

# --- battery-membership-check: every suite is in a run --------------------------
# The three runs of the test apparatus are the pre-commit hook, GitHub CI (ci.yml) and the local run
# (tools/local_run.py: tests/local-suites.txt and the CI suites in verify mode). Every `*-acceptance` and `*-check`
# target is in one of them -- ci.yml, tests/local-suites.txt, the static tier of tools/run_gates.py -- or in
# tests/manual-suites.txt with a reason, so a suite nobody runs cannot go unnoticed. tests/test_local_run.py plants
# the gaps this must find.
battery-membership-check:
	python3 tools/local_run.py --check

# --- hostkill-check: no unit of a run kills what it did not start (D-PKILLGATE) --
# 🔴 2026-09-30: a gate built from a scratchpad rig ran `pkill -9 openmsx` and
# killed the pool's other emulators; kwtime read 32-51 rows HANG two units away.
# --- session-path-check: no tracked file points into an assistant session's
# private space -- zerobas is PUBLIC; four such paths were found 2026-10-11.
session-path-check:
	python3 tools/check_session_paths.py --selftest
	python3 tools/check_session_paths.py

hostkill-check:
	python3 tools/check_no_hostkill.py --selftest
	python3 tools/check_no_hostkill.py

# --- D-FIXTUREPOLL (docs/archive/spec-fixturepoll.md): the generated disk images -------
# disk/test720.dsk is UNTRACKED and generated. A probe wrote TS.DAT into the
# local copy; namspc-acceptance refused (nobody collected it) and D-FILESROT then
# re-measured two frozen constants against the polluted disk. `make test-dsk`
# cannot catch it -- make is timestamp-driven and a polluted image is NEWER than
# its generator, so the rule is satisfied. Regenerate and compare instead.
fixture-integrity-check:
	python3 tools/check_fixture_integrity.py --selftest
	python3 tools/check_fixture_integrity.py

# --- the disk ROM's free space (docs/archive/disk-rom-layout.md) ---------------------
# A COVERAGE REPORT, not a gate: prints where the pinned-address pads are and how
# much room each holds. The disk ROM's APPENDABLE tail is 2 B -- every usable
# byte is interior, and the only way to find it was to diff the image by hand,
# which produced two wrong answers in one session.
diskmap:
	python3 tools/disk_rom_map.py

# --- D-REFCACHE (docs/archive/spec-refcache.md): the reference-column store ---------
# 🔴 A CACHE IS ONE SLIP AWAY FROM "A PREDICTION COPIED INTO THE RESULT COLUMN",
# so its falsification suite is a GATE, not a script somebody remembers to run.
# 23 arms: every way a wrong hit could happen, planted and shown to miss, plus a
# green control for each and an end-to-end `verify` arm that tampers with a
# stored entry and requires the mismatch to be caught against a real machine.
refcache-check:
	python3 probes/lib/probe_refcache.py --selftest
	python3 probes/lib/probe_refcache.py --maintain

# --- D-KNIFEROM (docs/archive/spec-kniferom.md): a knife must prove its cut landed ----
# A knife writes a source file and rebuilds. If the rebuild does not happen, the
# probe measures the PREVIOUS machine and the runner reports "moved 0 row(s)" --
# indistinguishable from an arm that legitimately found nothing, which is the
# verdict specs quote as EVIDENCE. 36 of 41 runners already hashed the built
# images; this gate says so and refuses the next one that omits it.
knife-guard-check:
	python3 tools/check_knife_guard.py --selftest
	python3 tools/check_knife_guard.py

# --- D-KNIFEROM2 (docs/archive/spec-basic-kniferom2.md): every knife runner must ACT on
# its ROM hash, or say why it has none. A knife can be silently inert because the
# build did not happen, and it reports as "moved 0 rows" -- indistinguishable
# from an arm that legitimately found nothing.
.PHONY: knife-rom-guard-check
knife-rom-guard-check:
	python3 tools/check_knife_rom_guard.py --selftest
	python3 tools/check_knife_rom_guard.py

# --- D-SELFTEST (docs/archive/spec-selftest.md): collect the exit codes nobody read --
# A script outside the battery can be RED FOR MONTHS and nobody learns. Measured
# 2026-08-28: of 15 scripts advertising `--selftest`, THREE were red -- two
# genuinely (a known-answer set invalidated by the slice's own fix; a frozen
# `jp $429A` literal that every carve since had moved) and one a false positive
# of the first sweep. Same shape as D-WALLIT.
selftest-check:
	python3 tools/check_selftests.py --selftest
	python3 tools/check_selftests.py

# --- The missing-capture diagnosis, falsified (docs/archive/spec-probe-mark.md is not
# its home -- see probes/lib/omsx_missing_teeth.py). ⛔ DELIBERATELY IN NO RUN:
# two of its cases SIGKILL/SIGTERM `openmsx` BY NAME, which beside a parallel
# run would hit a neighbour, so it refuses to start while any
# openmsx is running. `omsx_repl._why_missing` is a failure-formatting branch --
# no healthy run ever executes it, so nothing else in the tree can notice it rot.
# Five cases: a GREEN control that must print NOTHING, and four forced failures
# (stall watchdog, abscap backstop, a CRASH, a graceful SIGTERM) that must each
# be named DIFFERENTLY. ~40 s, needs a quiet host.
omsx-diag-teeth: machines
	python3 probes/lib/omsx_missing_teeth.py

# --- Graphics G2 acceptance (PSET/PRESET/POINT VG-8020 differential) ----------
# The load-bearing gate for the pixel op (docs/archive/spec-basic-graphics-g2.md §8): draws
# PSET/PRESET on BOTH the VG-8020 reference and the merged zerobas build, reads the
# pattern AND colour planes back, and asserts byte-identical results -- the colour
# plane is where the 8-pixel colour clash lives (a pattern-only check would pass a
# wrong-attribute plot). Phase B differentials the clip/error/POINT/STEP behaviour.
# Oracle-dependent (boots openMSX; needs your VG-8020 reference ROM);
# NOT part of the emulator-free `unit-test`.
graphics-acceptance: machines
	python3 probes/basic/basic_probe_graphics.py

# --- dexp==5 bound-table acceptance (D-PINDATA) --------------------------------
# Numbers of five digits (32767, 32768, 65535, 65536) at every statement that turns a number into an integer: CIRCLE's
# coordinates and radius, POKE / VPOKE / OUT and CIRCLE's aspect, against the VG-8020. The other suites'
# coordinates stay below 100.
# docs/archive/spec-rom-region-promote-input.md §5.
dexp5-pin: machines
	python3 probes/basic/basic_probe_dexp5_pin.py

# --- Keyword-completeness SWEEP (the coverage denominator, NOT a pass/fail gate) ---
# Sweeps the whole MSX1 reserved-word set in two layers and reports which words are
# absent and what a program actually observes -- docs/archive/kwsweep-msx1-coverage.md.
# Deliberately NOT wired into any acceptance gate: its expected state is "34 words
# absent", so it exits 0 with findings rather than failing. What it IS good for is
# re-running after a keyword lands, to confirm the word moved out of the gap list on
# its own (TIME did exactly that between the 2026-07-26 runs).
# Two layers because neither is sufficient alone, and this repo owns both counter-
# examples: crunch-only would call INTERVAL missing (it is the compound INT+"ER"+VAL,
# and it works), while a carelessly written execute-only case called TAB( present --
# `PRINT TAB(99999)` raises ERR 6 on BOTH sides, for structurally different reasons.
# Non-zero exit means the APPARATUS failed (control group, or the ROMs changed
# mid-run), not that coverage regressed. Oracle-dependent (boots
# openMSX; needs your VG-8020 reference ROM); NOT part of `unit-test`.
# ⚠️ NEEDS $(DISK_TEST_DSK) since D-KWDISK (2026-09-12): the Disk-BASIC rows mount
# a WRITABLE PRIVATE COPY of the test image on BOTH sides, and `diskdep-check`
# refuses a target that names the image without declaring it -- it is generated,
# not tracked. Without it every disk verb measured an EMPTY drive, which is how
# `DSKF(0)` came to be filed as reading 0 "exactly like a stub".
kwsweep: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_kwsweep.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- kwtime: the T2/T5 row type (D-KWPROVEN, Joost 2026-09-24) -----------------
# Each keyword's kwsweep test program, TIMED on the VG-8020 and here between two
# program-written marks (emulated time, deterministic). T2 = completes within 10x
# the reference; T5 = the ratio, shown and never ticked. Writes build/kwtime.json,
# which tools/tier_table.py joins with kwsweep's pin. ~30 s. The --negative run
# FIRST pads zerobas's side with a delay loop and must read every row SLOW -- a
# live control that the ratio and the bar do what the sheet will claim.
kwtime: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_kwtime.py --negative --zb-machine $(MACHINE_DISK)
	python3 probes/basic/basic_probe_kwtime.py --zb-machine $(MACHINE_DISK)

# --- Logical-operator characterization + gate (AND/OR/XOR/EQV/IMP/NOT) ------------
# `logicops-characterize` is the MEASUREMENT run behind
# docs/archive/logicops-vg8020-characterization.md: semantics, precedence (every ordered
# pair, three measured lines each), associativity, the int16 operand domain, and the
# boundaries with the relational/arithmetic/NOT layers. Rows built only from the
# operators zerobas already implements run on BOTH machines as a CALIBRATION battery
# -- if that is red the apparatus is what is broken and no reading from the run is
# trustworthy.
#
# `logicops-acceptance` adds --gate, which promotes EQV/IMP to "implemented" and so
# turns EVERY row into a two-sided differential. That is the standing gate for the
# slice. It is falsifiable by construction: deleting the `cpl` from lg_eqv takes it
# from 156/156 to 115/156.
#
# Oracle-dependent (boots
# openMSX; needs your VG-8020 reference ROM); NOT part of `unit-test`.
logicops-characterize: machines
	python3 probes/basic/basic_probe_logicops.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

logicops-acceptance: machines
	python3 probes/basic/basic_probe_logicops.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- Cursor / PRINT-positioning characterization (CSRLIN, POS, TAB(, SPC() -------
# The measurement behind docs/archive/cursor-vg8020-characterization.md. Values via the
# bracket convention, POSITIONS via the SCREEN 0 grid (whitespace is invisible to
# a value readout), errors via the text after the echo. Every positional row pins
# `WIDTH 40` first: the two machines BOOT AT DIFFERENT WIDTHS (reference 37,
# zerobas 39, D-CUR-2), and comparing absolute columns across two text widths
# measures that instead of TAB(/SPC(.
#
# Oracle-dependent (boots openMSX; needs your VG-8020 reference
# ROM); NOT part of `unit-test`.
cursor-characterize: machines
	python3 probes/basic/basic_probe_cursor.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

cursor-acceptance: machines
	python3 probes/basic/basic_probe_cursor.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- D-CURGEO: the block cursor's NAME TABLE after a POKEd TXTNAM / T32NAM -------
# Measured 2026-11-04: POKE TXTNAM ($F3B3) to $1000 in SCREEN 0, or T32NAM ($F3BD)
# to $1400 in SCREEN 1, without a SCREEN statement, and the VG-8020 and the CF-3300
# both keep drawing the cursor (and PRINT) in the NAMBAS table -- the one on screen.
# Six rows x four sides (both references, the
# DISK and NODISK zerobas); the CF-3300 needs a FAT12 disk in A, as lvfix's does.
#   make curgeo-characterize ONLY=s0.poke SIDES=zb,vg8020
curgeo-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_curgeo.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

curgeo-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_curgeo.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# D-EXPWRAP (2026-11-04): an exponent whose digits run past 9999 (`1E65540`)
# is Overflow on the VG-8020; the tokeniser's x10 accumulator used to wrap.
expwrap-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_expwrap.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# D-INPQUOTE2 console half (2026-11-05): junk after a typed closing quote is ?Redo.
inpredo-acceptance: machines
	python3 probes/basic/basic_probe_inpredo.py

# D-INPQUOTE2 (2026-11-05): a STRING INPUT # field's quotes, and what it leaves.
inpquote-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_inpquote.py $(ONLY)

# D-LPTERRNL (2026-11-05): an error ends a partial printer line, trapped or not.
lpterrnl-acceptance: machines
	python3 probes/basic/basic_probe_lpterrnl.py --gate

# D-TRAPSTMT (2026-11-05): a trap is dispatched at a statement boundary.
trapstmt-acceptance: machines
	python3 probes/basic/basic_probe_trapstmt.py --gate

# D-INPQUOTE2 (2026-11-07): INPUT # from TAPE -- what follows a closing quote, an unclosed one.
casquote-acceptance: machines
	python3 probes/basic/basic_probe_casquote.py

# D-BLDS (2026-11-07): on tape `BLOAD "CAS:X",S` takes S as the offset expression.
blds-acceptance: machines
	python3 probes/basic/basic_probe_blds.py --gate

# D-SDSBOOT (2026-11-07): RDSLT / WRSLT / ENASLT leave the CF-3300's exit registers
# (rdslt-regs, now in C-BIOS); a disk's boot code reads them.
slotregs-acceptance: machines
	python3 probes/basic/basic_probe_slotregs.py --gate

# D-FNRAM (2026-11-07): what a DEF FN call costs in FRE(0) -- the body, a nested call,
# and the actuals parked while the rest are read -- is the VG-8020's.
fnram-acceptance: machines
	python3 probes/basic/basic_probe_fnram.py --gate

# D-BIOSRUNG (2026-11-12): ISCNTC / CKCNTC are the VG-8020's, not C-BIOS's stub --
# CTRL-STOP pending breaks, STOP pending waits for a second press, BASROM != 0 returns,
# A = INTFLG; and BASIC consumes INTFLG when it handles the key itself.
iscntc-acceptance: machines
	python3 probes/basic/basic_probe_iscntc.py --gate
	python3 -u evidence/brkcont_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU
	python3 -u evidence/stopwait_probe.py --check

# D-BIOSRUNG (2026-11-12): OUTDLP sends to the printer with TAB expanded to the next
# multiple of 8 of LPTPOS, as the VG-8020 (openMSX's printer logger as the readout).
outdlp-acceptance: machines
	python3 probes/basic/basic_probe_outdlp.py --gate

# D-BIOSRUNG (2026-11-12): PNTINI / SCANR / SCANL (C-BIOS's were bare `ret`s) as the
# VG-8020 -- the count, the skip count, the cursor, BDRATR and the painted VRAM, SCREEN 2
# and 3 (cbios/src/video_msx1.asm).
paintbios-acceptance: machines
	python3 probes/basic/basic_probe_paintbios.py --gate

# D-BIOSRUNG / STRTMS (2026-11-12): STRTMS starts what PUTQ queued only when PLYCNT >= 1
# (MUSICF := 7, PLYCNT - 1); PUTQ pre-increments; PLYCNT counts PLAY statements queued
# and not yet started -- all as the VG-8020.
strtms-acceptance: machines
	python3 probes/basic/basic_probe_strtms.py --gate

# D-CATALIAS (2026-11-13): V$=V$+<computed> reaches the VG-8020's string-space capacity
# (100 / 94 / 80, was 66) through an indirect variable slot -- with its safety rows.
catalias-acceptance: machines
	python3 probes/basic/basic_probe_catalias.py --gate

# D-SYNCHR (2026-11-07): RST 08h SYNCHR is the published entry, not C-BIOS's debug stub,
# and RST 10h CHRGTR leaves the reference's exact flags.
synchr-acceptance: machines
	python3 probes/basic/basic_probe_synchr.py --gate

# D-USRDEF (2026-11-04): an unset USR is Illegal function call (USRTAB = $475A).
usrdef-acceptance: machines
	python3 probes/basic/basic_probe_usrdef.py --gate

# D-TANBIG (2026-11-04): SIN / COS / TAN reduce the angle the VG-8020's way.
tanbig-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tanbig.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# D-POSDUMMY (2026-11-04): POS / LPOS take a dummy of either type (VG-8020).
posdummy-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_posdummy.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# D-NODISKERRTXT (2026-11-04): ERROR 60.. -- disk texts only with a disk ROM.
# (NOT nodiskerr-acceptance: that is D-DISKERR's, below -- a same-named target
# silently overrode it once, caught by the run's unit accounting.)
errtxt60-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_errtxt60.py --gate

# --- BIN$ / FRE characterization (the last two SILENT-GAP words) ---------------
# The measurement behind docs/archive/binfre-vg8020-characterization.md. BIN$ is a pure
# function, so it is calibrated against HEX$/OCT$ -- the family members already
# implemented on BOTH sides, which pin its whole argument and error contract with
# code that is not under test (and which turned up D-BF-1/D-BF-2 doing it).
#
# FRE reports MEMORY, and the two machines do not have the same memory. It is
# measured through RELATIONS, plus the one absolute `CLEAR n` makes comparable by
# PINNING the string pool -- the same move `WIDTH 40` is for the cursor cluster.
# Rows that measure the reference evaluator's own 6-byte-per-level stack frame,
# and absolute FRE values, are reported but NEVER gated.
#
# Oracle-dependent (boots openMSX; needs your VG-8020 reference
# ROM); NOT part of `unit-test`.
binfre-characterize: machines
	python3 probes/basic/basic_probe_binfre.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

binfre-acceptance: machines
	python3 probes/basic/basic_probe_binfre.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- MISSING class: LOCATE / SWAP / TRON / TROFF / MOTOR ----------------------
# The measurement behind docs/archive/missing-vg8020-characterization.md. With the
# SILENT-GAP class empty (2facfc0), these five statements are the whole of what
# remains of the keyword arc that is a SLICE rather than an arc -- `DEF FN`/`FN`
# is deliberately out of scope.
#
# The risk here is the INVERSE of the SILENT-GAP slices: zerobas raises an honest
# `syntax error`, so nothing is silently wrong; what is unknown is what the
# REFERENCE does. Four of the five have surfaces that are easy to guess wrong --
# LOCATE's omittable arguments and WIDTH-relative bound, SWAP's type-equality
# granularity, TRON's decoration format and scope, and MOTOR's accepted forms.
#
# TWO readouts are deliberately NOT the usual bracket span: trace rows read the
# WHOLE SCREEN (the reference's own TRON decoration is bracketed, so result_span
# would return a slice of the trace and call it the answer), and LOCATE rows read
# the screen GRID (CSRLIN/POS are the READ side of the state LOCATE WRITES, so a
# wrong pair could cancel -- they appear only in the declared `xchk` battery).
#
# MOTOR's effect is the cassette RELAY, which a name-table scrape cannot see: the
# `motor` battery measures the LANGUAGE SURFACE only and says so on every row.
#
# Oracle-dependent (boots openMSX; needs your VG-8020 reference
# ROM); NOT part of `unit-test`.
# BOOTPC=1 forces boot-per-case. The reference-only rows are the ones that need
# it: run_differential SELF-HEALS a disagreeing two-sided row by re-running it
# boot-per-case, so calibration verdicts already equal a boot-per-case run -- but
# a reference-only row is delivered BATCHED and nothing re-checks it. Every
# number the spec is built on was confirmed with BOOTPC=1.
missing-characterize: machines
	python3 probes/basic/basic_probe_missing.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BOOTPC),--boot-per-case,)

missing-acceptance: machines
	python3 probes/basic/basic_probe_missing.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BOOTPC),--boot-per-case,)

# --- Standing string-engine acceptance gate (string-engine arc S5; compare S3) -----
# The three-part proof of the Phase-3 string engine on the merged build. CRUNCH:
# the 8 string keywords (LEN/LEFT$/RIGHT$/MID$/CHR$/ASC/STR$/VAL) tokenise byte-for-byte
# like the VG-8020 reference AND match the §4 captured $FF-suffixes. EXECUTE: the verbs
# and `+` concatenation produce the right screen output live on the relocated build.
# COMPARE: the six relational operators on string operands (=/<>/</>/<=/>=) match the
# VG-8020 reference (reference-lock + zerobas==reference; spec-basic-string-compare.md).
# The lean build never tokenises these keywords (verbatim ASCII) and has no engine, so
# this gate boots zerobas_MSX1_EU_DISK (from machines).
# HEAVY + oracle-dependent like the other acceptance gates (boots openMSX; needs your
# VG-8020 reference ROM); NOT part of the emulator-free `unit-test`. `make string-acceptance
# FULL=1` also re-runs the whole crunch corpus on zerobas's build (relocated-kwtable proof).
string-acceptance: $(DISK_ROM) machines
	python3 probes/basic/string_acceptance.py $(if $(FULL),--full,)

# --- Standing console-INPUT acceptance gate (input slice S3) ------------------------
# Console INPUT / LINE INPUT (docs/archive/spec-basic-input.md). Its own gate rather than a half
# of string-acceptance: INPUT is I/O, not the string engine (spec §8 Q2). DRIVES THE
# KEYBOARD -- types a small program, RUNs it, then delivers the INPUT *response* as a
# separate keystroke burst after the prompt appears (spec §6 harness wrinkle). Two
# halves: reference-lock each case on the VG-8020 (numeric/string/multi-var/LINE INPUT/
# prompt separator/?redo/?extra), then assert zerobas==reference on zerobas's build.
# The ?redo/?extra wording is now the reference's verbatim `?Redo from start` /
# `?Extra ignored` (D-MSGEXACT withdrew the D-2 own-lowercase convention); these cases
# still differential the final VALUE rather than the message, which is what makes them
# robust -- basic_probe_msgexact.py is where the TEXT is asserted. This boots
# zerobas_MSX1_EU_DISK. HEAVY + oracle-dependent (needs your VG-8020 reference
# ROM); NOT part of the emulator-free `unit-test`. Scope with `make input-acceptance
# ONLY=numeric`.
input-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_input.py $(if $(ONLY),--only '$(ONLY)',)

# --- Input-devices acceptance gate (input devices, slice I1) ------------------
# STICK/STRIG differential vs the VG-8020 (docs/archive/spec-basic-input-devices.md §8):
# PHASE A grammar + error surface + the truncate-vs-round coercion
# discriminators, PHASE B idle values, PHASE C the LIVE key matrix -- the only
# phase with teeth, since with nothing plugged an idle read and a stubbed
# constant 0 are indistinguishable. Phase C drives openMSX's keymatrixdown (the
# REPL driver's KEYBUF injection bypasses the matrix that STICK/STRIG scan) and
# runs boot-per-case. HEAVY + oracle-dependent (needs your VG-8020
# reference ROM); NOT part of the emulator-free `unit-test`.
input-devices-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_input_devices.py $(if $(ONLY),--only '$(ONLY)',)
	python3 -u evidence/padport_probe.py --check

# --- Error-handling acceptance gate (error-handling arc, S1) -------------------
# Two differential families against the VG-8020 reference (docs/
# spec-basic-error-handling.md): FAMILY A -- untrapped-error ABORT semantics
# (the D-1 fix), observable-variable (10 A=1 / 20 <error> / 30 A=2 / RUN /
# PRINT A: A==1 iff the run aborted, ==2 iff it wrongly continued) across all ten
# fatal error types; FAMILY B -- run-mode " in <line>" reporting (the D-2 fix),
# structure asserted on both machines (wording stays house-style, D-2, so the
# text itself is NOT compared). HEAVY + oracle-dependent (boots
# openMSX per case; needs your VG-8020 reference ROM); NOT part of the
# emulator-free `unit-test`. Scope one case with `make error-acceptance ONLY=divzero`.
error-acceptance: $(DISK_ROM) machines
	python3 probes/basic/error_acceptance.py $(if $(ONLY),--only '$(ONLY)',)

# --- Error-handling trap/RESUME acceptance gate (error-handling arc, S2b) -----
# The RESUME-family DoD gate (docs/archive/spec-basic-error-handling-s2b-packet.md §10):
# trap fires + ERR/ERL; RESUME/RESUME 0/RESUME NEXT (incl. the scan_stmt_end
# quote-awareness case, a mid-':'-line error inside a string literal)/RESUME
# <line>; nested-error forced abort (inner message); ON ERROR GOTO 0 disable;
# ON ERROR GOTO <undefined>; RESUME without error (ERR 22); ERROR n regression;
# and the §7 reset-scope cases (UNVERIFIED pin -- straight differential, no
# hardcoded expectation). HEAVY + oracle-dependent, same shape as
# error-acceptance above. Scope one case with `make error-trap-acceptance
# ONLY=resume_next`.
# TABs in a listing, USING in a PRINT list, PRINT#n's comma: against the CF-3300.
prompt-acceptance: machines
	python3 probes/basic/basic_probe_prompt.py

drawings-acceptance: machines
	python3 probes/basic/basic_probe_drawings.py

idioms-acceptance: $(DISK_ROM) machines disk/empty720.dsk
	python3 probes/basic/basic_probe_idioms.py

tabs-acceptance: $(DISK_ROM) machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tabs.py

error-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_error_trap.py $(if $(ONLY),--only '$(ONLY)',)

# --- STOP interrupt-trap gate (interrupt-traps T1 -- docs/spec-traps-t1-stop-
# reslice.md §9.2/§12). VG-8020 differential of ON STOP GOSUB / STOP ON|OFF|STOP:
# a Ctrl-STOP TAP during a FOR delay must FIRE the handler (A), an armed-but-not-
# enabled or STOP-OFF trap must NOT (B/B2), all matching the reference bit-for-bit.
# The discriminating regime is a released TAP during a delay, not a held key in a
# tight loop (both break there). HEAVY + oracle-dependent (boots
# openMSX per case; needs the VG-8020 reference machine). The emulator-free fast
# layer is tests/test_traps.py under `unit-test`. Scope with `make stop-trap-
# acceptance ONLY=B2_stop_off`; `TRIALS=n` sets the robustness repeat count.
stop-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_stop_trap.py $(if $(ONLY),--only '$(ONLY)',) \
	  $(if $(TRIALS),--trials $(TRIALS),)

# --- STRIG interrupt-trap gate, slice T2 (docs/archive/spec-traps-t2-strig.md) --------
# VG-8020 differential for `ON STRIG GOSUB` / `STRIG(n) ON|OFF|STOP`. Trigger 0 is
# pressed through the keyboard matrix (row 8 bit 0 IS trigger 0); triggers 1..4 are
# driven by the PSG port-A-output + R14-latch injection (spec §7.3), which needs the
# zerobas machine's <ignorePortDirections>false</> (D-T2-6) -- so this target depends
# on machines like the rest. Scope with `make strig-trap-acceptance ONLY=B_`.
strig-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_strig_trap.py $(if $(ONLY),--only '$(ONLY)',)

# --- KEY interrupt-trap gate (docs/concepts/interrupts-and-traps.md) -----------
# VG-8020 differential for `ON KEY GOSUB` / `KEY(n) ON|OFF|STOP`. Function keys are
# pressed straight through the matrix (row 6 bits 5/6/7 = F1..F3, row 7 bits 0/1 =
# F4/F5, + row 6 bit 0 SHIFT for F6..F10). Needs zerobas's machine because the
# event source is C-BIOS's keyboard scan (FNKFLG / TRPTBL / ONGSBF,
# D-KEYTRAPREF: C-BIOS fff98e8 does it, the base since D-CBIOS032). Scope with `make key-trap-acceptance ONLY=A_`.
# `make key-trap-acceptance CALIBRATE=1` re-measures the two machines' loop rates,
# which is what the iteration-count observation windows are sized from -- the spec
# requires calibrating them rather than assuming (§1.0).
key-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_key_trap.py $(if $(ONLY),--only '$(ONLY)',) \
	  $(if $(CALIBRATE),--calibrate,)

# --- SPRITE interrupt-trap gate, slice T4 (docs/archive/spec-traps-t4-sprite.md §8) ---
# VG-8020 differential for `ON SPRITE GOSUB` / `SPRITE ON|OFF|STOP`, the last slice
# of the trap arc. THE ONLY GATE IN THE ARC THAT DRIVES NO INPUT DEVICE: the event
# is a VDP sprite collision the BASIC program causes itself, so every case is just
# `-machine <name>` plus a program -- no key matrix (T1/T3), no PSG injection (T2),
# no C-BIOS hook (T3).
# Fire COUNTS are asserted per machine, never across the two: a count is a function
# of how many frames fit in the window and the machines run BASIC ~7x apart. The
# cross-machine assertions are the error surface, the STATFL readings, and the
# emulator-counted cadence windows (spec 1.2.1: those windows are exactly as long on
# both machines BY CONSTRUCTION -- the emulator closes them after N ISR ticks -- so
# there the counts ARE comparable, and F_cadence_off's zero is asserted as an
# equality).
# Scope with `make sprite-trap-acceptance ONLY=cadence` (all three cadence cases);
# `REPORT=1` prints the raw
# readings without asserting (characterization mode). FRAMES=n sets the ISR ticks
# per cadence window (default 300; measured identical at 120/300/600).
sprite-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_sprite_trap.py $(if $(ONLY),--only '$(ONLY)',) \
	  $(if $(REPORT),--report,) $(if $(FRAMES),--frames $(FRAMES),)

# --- INTERVAL trap acceptance gate (traps T5, docs/archive/spec-traps-t5-interval.md) --
# VG-8020 differential. The arc's fifth and last trap slice, and the one whose
# every observable is a JIFFY COUNT -- so the PERIOD is measured BETWEEN TWO
# FIRES (the handler stamps JIFFY at fire #1 and fire #1+span) rather than counted
# over a window, which would carry +-1 frame of pure phase noise. Error codes,
# no-fire cases and latch-release counts are equality differentials; anything that
# is a period is a per-machine predicate with the span's own jitter as tolerance.
# `REPORT=1` prints readings without asserting; scope with ONLY=<substring>.
interval-trap-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_interval_trap.py \
	  $(if $(ONLY),--only '$(ONLY)',) $(if $(REPORT),--report,)

# --- THE CONTROL-FRAME POOL: three gates for one arc --------------------------
# TODO.md "ARC: CONTROL FRAMES BELONG IN ONE HIMEM-BOUNDED POOL, NOT THREE FIXED
# ARRAYS", out of D-TRAPSVC / D-TRAPDEPTH / D-STACKPOOL
# (docs/control-stack.md §1). All three were scratchpad probes with NO
# GATE until 2026-09-04 -- the D-CATGATE lesson: an honest rc no battery collects
# is not an oracle. Promoted together, and PINNED BY FACE rather than by row name
# (D-NAMEGATE: a row that still diverges, but to a DIFFERENT face, adjudicates as
# `known` and reads green).
#
# stackpool-acceptance  the ALLOCATION MODEL. A `CLEAR` ladder + a pinned-HIMEM
#   row. ⚠️ IT GATES A RELATION, NEVER AN ABSOLUTE DEPTH: the two machines have
#   different memory maps by construction, so what is asserted is sensitivity,
#   linearity, the ERR, and -- between the two REFERENCES, where it means
#   something -- that pinning HIMEM makes them agree exactly.
# trapdepth-acceptance  the LEAK RATE, plus the `d.selfarm` GUARD (a handler that
#   re-arms its own trap and RETURNs; spec §6 warns a fix must not break it).
# ctlcross-acceptance   the INTERLEAVE semantics -- what a `NEXT` does when a
#   GOSUB frame is in the way. 🔴 THREE ROWS DIVERGE TODAY and are pinned; a
#   single pool whose NEXT search stops at the first non-FOR frame closes all
#   three, so they are the arc's behavioural acceptance.
#
# Oracle-dependent. `make stackpool-acceptance ONLY=himem` to scope.
stackpool-acceptance: machines
	python3 probes/basic/basic_probe_stackpool.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

trapdepth-acceptance: machines
	python3 probes/basic/basic_probe_trapdepth.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

ctlcross-acceptance: machines
	python3 probes/basic/basic_probe_ctlcross.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- D-TRAPSVC: the trap-abandonment semantics, gated at last -----------------
# "Does leaving a trap handler WITHOUT its RETURN kill that trap?" -- YES, on all
# three machines, and that is FAITHFUL (docs/control-stack.md §4).
# `int.resnext` is what makes it a mechanism: the same program, same fault, same
# trap, ONE KEYWORD apart, and it keeps the trap alive on all three.
#
# 🔴 THIS SET HAD TWO DIVERGENT ROWS UNTIL D-CTLPOOL CLOSED THEM BY ACCIDENT.
# `int.six` read `6 18` and `gos.leak` `8 7` because zerobas had two fixed arrays
# (TRAPSTK_MAX = 6, GOSUB_DEPTH = 8) where the references have one HIMEM-bounded
# pool; §17 retired TRAPSTK outright and both caps went with it. Nothing was
# aiming at these rows, nothing was holding them, and the spec's §6 went on
# declining a fix for a data structure that no longer existed. Seven rows made
# green by a side effect are seven rows a gate has to own.
#
# The two references AGREE on every row, so ONE pin serves both and a side that
# leaves it is an ORACLE DRIFT, reported as such and never as a zerobas finding.
# ⚠️ The FIRST number of every two-window row is the arming guard, checked before
# any verdict: a row reading 0 because the trap never armed is a different fact
# from one reading 0 because the trap DIED. `--selftest` drives that arm, the
# typed-echo fence trap and the drift split with no emulator.
# Oracle-dependent. `make trapsvc-acceptance ONLY=resume` to scope.
trapsvc-acceptance: machines
	python3 probes/basic/basic_probe_trapsvc.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- ctllim: control frames never reach the variables -------------------------
# The pool's floor is STREND (docs/control-stack.md §6). A path that grew the
# variables without storing it would let frames land inside them, silently.
#
# 🎯 THE ROWS TEST THE CORRUPTION, NOT THE POINTER -- reading STREND back would
# assert the implementation against itself. Each row fills memory with a known
# pattern, drives the pool to its floor by recursing to `Out of memory`, and
# counts cells that changed; it must be 0, and the allocation must COST depth.
# Both a new scalar and a new array are exercised: they open room at different
# places.
# ⚠️ Slower than its siblings by design (~150 s): so the budget is 180 emulated seconds -- at 45 both bulk rows read
# blank on zerobas only, which looks exactly like the corruption this hunts.
# biosregs-acceptance  D-BIOSREGS (2026-10-16): what CALATR / CALPAT / LDIRMV / LDIRVM
#   / DCOMPR leave in A / BC / DE / HL (flags not compared). Demonia's call-by-call
#   comparison found four C-BIOS contracts that were not the VG-8020's (fixed in
#   C-BIOS since). VG-8020 differential, compared as text;
#   oracle-dependent.
biosregs-acceptance: machines
	python3 probes/basic/basic_probe_biosregs.py

# biosl-acceptance  D-BIOSLADDER (Joost 2026-11-10): our own ROM cartridges on the
#   main BIOS -- every rung in probes/bios/biosl/, VG-8020 against zerobas on the
#   NODISK row and VG-8020 + NMS 1200 against zerobas on the disk row; the capture
#   block and VRAM compared, excused bytes pinned to OUR value (biosl_run.py ALLOW).
#   Oracle-dependent.
# D-INITSLOT (2026-11-11): the cartridge search keeps the slot ID across a cartridge's INIT
# (initslot-keep, now in C-BIOS): with a ROM in slot 1 whose INIT returns and one in
# slot 2, both INITs run -- the VG-8020, the NMS 8250 and both zerobas machines; stock
# C-BIOS (the control) skips slot 2.
initslot-acceptance: machines
	python3 probes/bios/initslot_probe.py

biosl-acceptance: machines
	python3 -u probes/bios/biosl_run.py --all

# msx2stage-acceptance (D-MSX2STAGE): every MSX2 spec probe on the NMS 8250, HB-F900 and FS-A1WSX against C-BIOS
# built from cbios/ (our MSX2, MSX2+ and turbo R machines with a drive), each row's state (SAME / DIFFERS / no reading)
# pinned in tests/msx2stage-pin.txt. A fix in cbios/src turns its rows SAME: move them with `--update` in the same
# commit. References replay from tests/recorded/; ~20 s.
msx2stage-acceptance: machines
	python3 probes/bios/msx2stage_acceptance.py --selftest
	python3 probes/bios/msx2stage_acceptance.py $(if $(ONLY),--only '$(ONLY)',)
	python3 evidence/msx2calls_probe.py --check
	python3 evidence/copyscreen_probe.py zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK

# clock-acceptance (D-DISKCLOCK): the disk ROM's date and time calls, file stamps and start-up question with and without a clock
# chip, on zerobas's machines, against the MSX2 references' recorded answers (evidence/AE_xclkdos_msx2.out); a few seconds.
clock-acceptance: machines
	python3 probes/bios/clock_acceptance.py

ctllim-acceptance: machines
	python3 probes/basic/basic_probe_ctllim.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- TIME / TIME=n acceptance gate (docs/archive/spec-basic-time.md) -------------------
# VG-8020 differential, BOTH sides asserted against the SAME pinned reference
# values (spec §1 is all measurement, so those values ARE the comparison and the
# reference run re-validates the oracle in the same pass). Five groups: crunch
# ($CB + the TIMES/TIME$/ATIME/TI shadow cases), read, write (the address-domain
# conversion table), the error surface, and the clock.
#
# THE CLOCK GROUP IS A PER-MACHINE PROPERTY, NEVER AN EQUALITY: the tick rate
# belongs to the host BIOS/VDP and BASIC runs ~3x apart on the two machines
# (measured: 789 jiffies per 3000 iterations on zerobas's build vs 240 on the
# VG-8020). It asserts advances / monotonic / wraps, per machine.
#
# EVERY TIME-READING CASE IS PHASE-SHIFTED AND REDUCED. A single reading of TIME
# after an assignment is not a measurement: JIFFY ticks in between, and in a
# BATCHED run that phase is DETERMINISTIC, so repetition does not average it out.
# Scope with `make time-acceptance ONLY=w` (crwek groups); PHASES=n to widen.
time-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_time.py --mode differential \
	  $(if $(ONLY),--groups $(ONLY),) $(if $(PHASES),--phases $(PHASES),)

# --- D-F2-2 int-argument coercion gate (docs/archive/spec-basic-df2-2-intarg-coercion.md)
# VG-8020 differential: out-of-domain int args must raise the reference's Overflow
# (ERR 6) / Illegal function call (ERR 5), not silently coerce. ASSERTED cases gate
# the landed stages (A1 = OUT + address-domain regression guards); PENDING cases are
# reported as a straight differential until their stage (A2 PEEK/INP, B STRING$/
# SPACE$/ON/WIDTH/VPOKE-VRAM) lands. Oracle-dependent.
intarg-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_intarg.py $(if $(ONLY),--only '$(ONLY)',)

# --- D-CUR-D UNTRAPPED-abort gate (docs/archive/spec-basic-abort-depth.md §6) ---------
# The half `intarg-acceptance` above structurally cannot measure. raise_error has
# two branches: the TRAP branch resets SP and jumps to the handler, the ABORT
# branch prints and returns. All 36 asserted intarg rows arm `ON ERROR GOTO` and
# read ERR -- which selects the TRAP branch, i.e. the one that was always
# correct. They were ALL PASS on the build where `WIDTH 99999` typed at the
# prompt printed NO error at all and left the screen unusable.
#
# So: not one row here may arm a handler, every value row is bracket-delimited
# (the junk an aborted statement leaves can be WHITESPACE -- SPACE$(-1) built a
# five-space string and a right-stripped scrape read it as clean), and the whole
# matrix runs boot-per-case (the WIDTH rows leave the machine unusable). The
# probe's own docstring carries these rules; they are not style.
#
# FALSIFIED 2026-07-28, not asserted: commenting out `ld sp,(SAVSTK)` in
# fre_abort_low (basic/arrays.asm), rebuilding from clean and re-running takes it
# from 23/23 to 6/23. The 6 survivors are the right ones -- ctl_value, ctl_abort,
# boot_first, tenant_str, tenant_after and run_suffix all raise at the STATEMENT
# HANDLER's own depth, where the abort was always correct;
# oracle-dependent.
abort-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_abort_depth.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',)

# --- D-MISS-2 string-ARGUMENT-DOMAIN gate (docs/archive/spec-basic-str-domain.md §6) --
# CHR$/LEFT$/RIGHT$/MID$/INSTR accept out-of-range arguments silently and compute
# a wrong answer where the reference raises. 89 rows, six batteries.
#
# `ctl` is read FIRST and separately: LEN(A$) proves the readout, ASC("") proves
# an abort is reachable at EVALUATOR depth (far below statement-handler depth),
# and STRING$/SPACE$ are the family members that already check -- the working
# reference implementation of the two-stage rule. If a control diverges the probe
# exits non-zero and says so, because no other row is then readable as a finding.
#
# ⚠️ The 34 `in` rows are NOT padding. A domain check's failure mode is rejecting
# what it should ACCEPT, and a matrix of only out-of-range rows goes green on an
# implementation that raises `Illegal function call` for everything.
#
# ⚠️ NO ROW MAY ARM `ON ERROR` (same reason as abort-acceptance above), every
# value row is bracket-delimited, and `WIDTH 40` is pinned with the subject
# carried in A$ -- the two machines boot at different widths and a wrapped echo
# breaks the screen_tail readout SILENTLY. The probe's docstring carries these.
#
# Oracle-dependent. `make str-domain-acceptance ONLY=mid` to scope;
# BOOTPC=1 forces boot-per-case (the default already self-heals any disagreeing
# row boot-per-case, so the verdicts already equal a boot-per-case run).
str-domain-characterize: machines
	python3 probes/basic/basic_probe_str_domain.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BOOTPC),--boot-per-case,)

str-domain-acceptance: machines
	python3 probes/basic/basic_probe_str_domain.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BOOTPC),--boot-per-case,)

# --- WIDTH valid-domain gate (docs/archive/spec-basic-width-domain.md, D-WID; -----------
# --- docs/archive/spec-basic-evalchk.md, D-EVALCHK) -----------------------------------
# THREE-SIDED differential (VG-8020 + CF-3300 + zb) over `WIDTH n`'s DOMAIN:
# which n each screen mode accepts, which of four errors it raises otherwise, and
# which per-mode default it records. The last residue of the abort-depth slice --
# 4d35b6d fixed how `WIDTH 300` FAILS and left open what `WIDTH` should ACCEPT
# (spec-basic-abort-depth.md §7). Five divergences, every one of them a SILENT
# screen-destroyer: no bound at all (`WIDTH 0` and `WIDTH 41..255` accepted in
# every mode), the wrong per-mode slot in graphics modes, and no Type-mismatch /
# Missing-operand check.
#
# 🔴 D-EVALCHK ADDED THE SECOND REFERENCE AND THE `dfe`/`cl` BATTERIES. `WIDTH`
# is not Disk BASIC, so the CF-3300 can express every row here and a row the two
# machines answer DIFFERENTLY has NO ORACLE (printed, never scored). The new rows
# ask which of TWO PENDING errors the reference reports when the argument
# expression has already faulted AND the value it left is also out of int16 --
# the ordering the shared `eval_byte_checked`/`eval_int16_checked` helper has to
# keep. `cl-*` measure the SAME rule at `CLEAR`, the third verbatim copy of the
# same five instructions; `CLEAR`'s own DOMAIN stays with D-CLP.
#
# ⚠️ THE SUBJECT UNDER TEST MOVES THE INSTRUMENT. Every other probe here reads
# the SCREEN-0 name table at a fixed 40-byte stride; `WIDTH`'s whole job is to
# change that stride, after which the scrape shears and every readout -- echo
# anchor included -- silently stops meaning anything. So the subject runs inside
# a stored program, the outcome is captured into NUMERIC variables (trapped ERR
# plus LINLEN/LINL40/LINL32) while the screen is still wrong, the program then
# RESTORES SCREEN 0 + WIDTH 40, and only then prints. Readout is
# `[ ERR LINLEN LINL40 LINL32 ]`, width-independent by construction.
#
# ⚠️ THE INSTRUMENT IS PINNED ON EVERY ROW (lines 10-20 of the program). The
# machines boot at different text widths (VG-8020 37, zerobas 39); unpinned,
# three control rows that execute no WIDTH at all diverged on width alone while
# their ERR codes agreed. The pin also gives every reject row a KNOWN prior
# LINLEN, which is what makes "did the reject write anything anyway?" answerable.
#
# ⚠️ `CLEAR` CANNOT USE THAT FIXTURE: a CLEAR that SUCCEEDS wipes every variable,
# so the four captured numbers would read back as zeros. The `cl` rows use a
# trapped-ERR-only program, which is sound because CLEAR touches none of the
# three width sysvars. The `unt` battery stays VG-8020 + zb: it reads the raw
# screen tail, the one place the CF-3300's disk-boot banner is not pinned away.
#
# ⚠️ THESE BATTERIES ARM `ON ERROR` ON PURPOSE -- the opposite of the rule in
# abort-acceptance / str-domain-acceptance. Those measure the UNWIND, which a
# handler hides; this measures the DOMAIN, and a trapped ERR read is the only
# readout that survives a statement which has just destroyed the screen. The
# unwind stays gated by abort-acceptance; the `unt` battery is the seam.
#
# ⚠️ The in-domain rows are NOT padding, for the same reason str-domain's are not.
#
# Oracle-dependent. `make width-acceptance ONLY=dfe-` to scope one
# battery, `SIDES=cf3300,zb` to scope the machines. Boot-per-case always (a WIDTH
# row leaves the machine unusable by construction).
width-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_width.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(SIDES),--sides '$(SIDES)',)

width-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_width.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(SIDES),--sides '$(SIDES)',)

# --- CLEAR string-pool partition (docs/archive/spec-basic-clearpool.md, D-CLP) --------
# VG-8020 differential over the two-pool model. ✅ LANDED: `clearpool-acceptance`
# is the standing gate (52/52 gated rows, 5 reported-never-gated);
# `clearpool-characterize` is the same probe without --gate, for re-measuring.
# Before the slice this read 6/51 -- zerobas had ONE free gap where the reference
# has TWO POOLS, and CLEAR's <string-space> argument was evaluated and DISCARDED,
# so `CLEAR 500:PRINT FRE("")` answered ~15867 instead of 500.
#
# ⚠️ THE FIVE UNGATED ROWS ARE UNGATED FOR TWO DIFFERENT REASONS, and the
# batteries say which: `rep` (2) are FRE(0) absolutes, a property of each
# machine's memory map; `share` (3) are the body-OWNERSHIP divergence
# (S-CLP-5, signed off out of scope -- zerobas owns a body per variable, the
# reference decides per source). Neither is a silenced failure:
# oos-vs-oom, which used to carry the `arr` case as well, was SPLIT so the
# claim it makes ("out of string space is distinct from out of memory") is
# gated on a DIM both machines call an OOM.
#
# 🔴 THIS HEADER SAID 51/51 AND SIX-NEVER-GATED FOR TWO MONTHS, AND IT WAS A
# PREDICTION COPIED FORWARD, NOT A READING. The sixth was `arr` (1), the
# ARRAYS-arc `DIM Q(20000)` divergence this probe found in passing -- and it
# GRADUATED at 9a9a4c7, when zerobas learned to bound a dimension before it
# allocates. `oos-dim-huge` has been a scored, PASSING row ever since (both
# references and zerobas answer `Subscript out of range`), so the gate has read
# 52/52 with FIVE reported and never gated. Corrected 2026-08-09 by the TODO
# staleness sweep, which re-measured the same fact from the other end -- see
# docs/archive/todo-staleness-sweep-2026-08.md sections 3.5 and 7. Run the gate; do not
# grep this comment.
#
# ⚠️ `FRE("")` IS THE ONE MACHINE-INDEPENDENT MEMORY READOUT, which is what makes
# absolute rows legitimate here and nowhere else in this tree: FRE(0) answers
# with free VARIABLE space (a property of each machine's memory map, gateable
# only as a relation), but a pool sized by `CLEAR n` answers with a number the
# USER chose. The two `rep` rows are FRE(0) readings and are never gated.
#
# ⚠️ THE ORACLE IS CHECKED AGAINST ITS OWN RECORDED ANSWERS FIRST. Four rows are
# verbatim from docs/archive/binfre-vg8020-characterization.md §1; REPRO_EXPECT asserts
# them against the REFERENCE COLUMN ALONE, before any verdict is read as a
# finding. They are deliberately not controls: a control must be a row both
# machines are expected to pass today, and these are what zerobas must FAIL.
#
# ⚠️ NO LINE MAY REACH 40 CHARACTERS, and the probe enforces it BEFORE booting an
# emulator. Both readouts are echo-anchored and a longer echo WRAPS, after which
# it can never be matched -- the first run of this matrix had ELEVEN rows read
# <none> ON THE REFERENCE, several then scoring PASS against a zerobas <none>.
# Every case is a list of short lines with the PRINT last.
#
# Oracle-dependent. Boot-per-case by default: a case's CLEAR
# resizes the pool PERSISTENTLY, so it leaks into every follower, and the reset
# that would undo it is the very thing under measurement.
clearpool-characterize: machines
	python3 probes/basic/basic_probe_clearpool.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BATCH),--batch,)

clearpool-acceptance: machines
	python3 probes/basic/basic_probe_clearpool.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BATCH),--batch,)

# --- D-ARR-B: where the reference BOUNDS A DIMENSION (arrays arc, reopened) ----
# `CLEAR 100 : DIM Q(20000)` answers `Subscript out of range` on the reference and
# `Out of memory` here: the reference bounds a dimension BEFORE allocating,
# zerobas allocates until it runs out, so its error is right only by accident of
# size. Found as a D-CLP calibration row aimed at something else and kept there as
# `oos-dim-huge` (reported, never gated) so it could not be "discovered" later by
# a red gate.
#
# ⚠️ THE ARRAYS ARC ASKED THIS AND NEVER ANSWERED IT: docs/archive/spec-basic-arrays.md §4
# target #9 ("`Out of memory` onset") has no row in the §4.1 results table, while
# the other nine targets were all measured and pinned.
#
# ⚠️ EVERY ROW IS AN ERROR-CLASS ROW, NEVER A THRESHOLD. The two machines have
# different memory maps (~28.8 KB free vs ~15.7 KB) so the RAM-exhaustion point
# can never agree; each row is sized past BOTH machines' free space, and the only
# thing measured is WHICH error the machine picks.
#
# ⚠️ NO LINE MAY REACH 40 CHARACTERS (the wrapped-echo fault); the probe enforces
# it before an emulator boots.
#
# Oracle-dependent. Boot-per-case by default: a case that succeeds in
# dimensioning leaves the array behind, and a follower's own DIM then reports
# `Redimensioned array` instead of what it measures.
arrdim-characterize: machines
	python3 probes/basic/basic_probe_arrdim.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BATCH),--batch,)

arrdim-acceptance: machines
	python3 probes/basic/basic_probe_arrdim.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(BATCH),--batch,)

# --- D-LINEMAX: the input line AND the crunched line -------------------------
# docs/archive/spec-basic-linemax.md, measurement docs/archive/linemax-vg8020-characterization.md.
# Seven batteries: rem (input-line ceiling, byte-counted from the stored line),
# tok / lnum (crunch expansion, byte-for-byte), tokx / bnd (the refusal boundary,
# read off the screen and walked a byte at a time), corrupt + code (the DAMAGE).
# Scope with ONLY=rem,tok,...; --cas adds the 3 cassette rows (R-3, one tape and
# one boot each).
#
# ⚠️ THE tok AND lnum BATTERIES CANNOT GATE THIS ALONE, and a green run of them
# means less than it looks. Their verdict is "the two machines produced the same
# bytes", and every lnum row PASSED even when the defect was live -- both machines
# crunch an identical 174 bytes and only the one with a 96-byte buffer is harmed
# (characterization §2.2). AGREEMENT ON WHAT WAS PRODUCED IS NOT AGREEMENT ON
# WHETHER IT FIT. The `corrupt` rows, which read the damage rather than the output,
# are the ones with teeth; the byte batteries pin WHERE the boundary is.
#
# ⚠️ NO LINE MAY REACH THE MACHINE'S OWN LINLEN (37), not the screen's 40 -- an
# echo at or past it WRAPS and can never be matched, and both sides then read
# `<none>` and score PASS. The probe enforces this before an emulator boots.
#
# Oracle-dependent. Boot-per-case: the `corrupt` battery deliberately
# damages RAM, so a shared boot would carry that damage into every later row.
linemax-characterize: machines
	python3 probes/basic/basic_probe_linemax.py \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(CAS),--cas,)

linemax-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_linemax.py --gate \
	        --zb-machine $(MACHINE_DISK) $(if $(ONLY),--only '$(ONLY)',) \
	        $(if $(CAS),--cas,)
	python3 evidence/tokraw_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX1_EU_DISK
	python3 evidence/graphline_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP

# --- D-LNBLANK: a blank INSIDE a line number ---------------------------------
# docs/archive/spec-basic-lnblank.md, measurement docs/archive/lnblank-msx1-characterization.md.
# Four batteries: num (the leading line number, program.asm parse_lineno), ref
# (a line-number REFERENCE inside a statement, tokenise.asm tk_digit -- a
# DIFFERENT code path), lit (is the rule the line-number scan's, or the number
# scanner's?) and dec (D-DECBLANK, docs/archive/spec-basic-decblank.md: the DENOMINATOR
# of the decimal-literal scanner -- every internal seam of a literal, both other
# radices, and the rows that say a blank run which merely TRAILS a number is
# KEPT), exp (D-EXPBAD, a MALFORMED exponent marker) and nam (D-NAMBLANK,
# docs/archive/spec-basic-nameblank.md: a blank is COPIED but changes NO tokeniser state,
# so `20 A=B1 1` is the single identifier B11 -- the `&` the TODO filed this
# under turned out to be inert on every side) and dot (D-NAMDOT,
# docs/archive/spec-basic-namedot.md: a '.' behind a LIVE name state CONTINUES the
# identifier, and a '.' with the state DEAD leads a numeric constant WITHOUT
# needing a digit -- a bare '.' is the literal 0).
# Scope with ONLY=num,ref,lit,dec,exp,nam,dot.
#
# ⚠️ `nam` is a SUBSTRING of `lit-varname`, so ONLY=nam pulls that bounding
# control in for free; ONLY=nam,lit is what a knife on the blank rule wants,
# because `lit` carries the must-not-move cells (`lit-assign`: `20 A=1 0` is the
# SINGLE literal 10, D-DECBLANK).
#
# ⚠️ Likewise ONLY=dot selects the whole `dec-dot*` cohort and both `nam-dot`
# rows for free -- exactly the must-not-move cells of a '.'-led literal. A knife
# on the dot rule wants ONLY=dot,nam,lit,dec-dotlead; use SIDES=vg8020,zb to
# halve it (the two references agree on every row in this probe).
#
# ⚠️ --say rows are FILTERED OUT of this gate. Their payloads must PRINT BRACKETS
# (`result_span_after_echo` returns the span between the last '[' and its ']'):
# a bracketless payload reads `<none>` on every side and those compare EQUAL.
#
# ⚠️ TWO ORACLES. Every row is asked of the VG-8020 AND the CF-3300, because the
# whole slice rests on one filed row from one machine and a rule only one ROM
# shows is not a rule MSX-BASIC has. Affordable only because the readout is
# MEMORY (`("stored_line", TXTTAB)`), not the screen -- the CF-3300 boots Disk
# BASIC in SCREEN 1 and a screen readout would need chancost's geometry dance.
# SIDES= overrides the machine list; the characterize target defaults to the two
# references alone, which is what an ORACLE-LOCK pass is.
#
# ⚠️ REPEAT=2 IS MANDATORY ON A REFERENCE PASS and the reason is asymmetric: a
# dropped keystroke changes the stored bytes and looks exactly like a semantic
# divergence. In the differential direction that is a loud false FAIL; in the
# oracle-lock direction it is a false PASS FOREVER. Any row whose two boots
# disagree is UNSTABLE and fatal.
#
# `make lnblank-echo` runs the echo guard instead of the measurement. It does NOT
# squeeze whitespace the way the other probes' guards do -- blanks are the
# subject here -- so it measures the screen's left margin per capture instead.
#
# ⚠️ IT GOT SLOWER IN D-KWGAP4, ON PURPOSE, AND THE COST IS THE POINT. Until then
# `--echo` shared the measurement pass's SAY_ONLY filter, so it silently skipped
# every `--say` payload in the probe -- `err`/`dir`/`dotd`/`lnld`/`cnmd`/`lnrd`
# had NEVER been echo-guarded at all. They are guarded now, and say rows must
# boot per case (`err-ctl` reads ERRCODE state `err-over` leaves behind), so this
# target now pays ~40 extra boots per side. `run_side` splits the selection so
# only the say rows pay it; the other 518 stay batched.
lnblank-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lnblank.py \
	        $(if $(SIDES),--sides '$(SIDES)',) \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(REPEAT),--repeat $(REPEAT),)

lnblank-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lnblank.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) --repeat $(if $(REPEAT),$(REPEAT),1)

lnblank-echo: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lnblank.py --echo --repeat 1 \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',)

# --- the SAY surface, GATED (D-LNREF, docs/archive/spec-basic-lnref.md §6) -----------
#
# 🔴 `lnblank-acceptance` CANNOT SEE A SAY-MODE ROW. The probe drops every
# SAY_ONLY row from any non---say run, so the `lnrd` battery -- which carries
# `lnrd-erl`, the control that says arming ERL did not break `IF ERL=<n>`, and
# the `lnrd-return` pin -- would be measured by hand and gated by NOTHING. That
# is the shape TODO.md files under `dir-name` as "the row has never gated
# anything", and D-LNREF's load-bearing control was sitting in it.
#
# ⚠️ SCOPED TO `lnrd-,kwgd-` BY DEFAULT, AND THAT IS NOT TIMIDITY. The rest of
# the say surface (`err`/`dir`/`dotd`/`lnld`/`cnmd`) carries `dir-name`'s KNOWN,
# FILED divergence, so a whole-surface default would ship a red target. Widening
# the default is the fix for THAT item; `ONLY=` selects any subset today.
#
# D-KWGAP4 widened it once, from `lnrd-` to `lnrd-,kwgd-`: the two new pins
# (`kwgd-delete`, `kwgd-renum`) record that the four editor verbs still do
# NOTHING at run time now that their crunch is byte-exact, and a pin nobody runs
# is the `dir-name` defect itself.
#
# D-RETLN widened it again, to `lnrd-,kwgd-,lnrt-`: the 25-row `lnrt` battery is
# what `RETURN <line>` is gated by, and six of those rows gate the IMPLEMENTATION
# rather than the outcome -- `lnrt-nogosbad`/`lnrt-nogosund` pin that the
# empty-stack check runs BEFORE the argument, `lnrt-undefp`/`lnrt-varp` that both
# failure modes pop the frame first, and `lnrt-erlund`/`lnrt-erlvar` that the
# error is filed against the RETURN's own line. None of those can be seen by a
# row reading only where control went. It carries NO pins: D-RETLN retired the
# one it inherited (`lnrd-return`) instead of adding any.
#
# D-DELETE widened it to `lnrd-,kwgd-,lnrt-,dlt-`: the 33-row `dlt` walk is what
# `DELETE <range>` is gated by, and its two ROUND-2 cohorts are rows round 1
# could not have carried -- `dlt-hipast`/`dlt-hitop` separate "a line numbered
# exactly hi must EXIST" from the far weaker "hi must not be past the last line"
# (every round-1 failure agreed with both), and `dlt-varsbad`/`dlt-contbad` see
# the FAILURE path's reset, which every round-1 failure row hid behind its own
# RUN. It retires `kwgd-delete`'s pin and adds two: `dlt-dot`/`dlt-dotedit`, for
# the current-line `.` this slice measured and DECLINED (spec-basic-delete.md §6).
#
# D-DOTLINE widened it to add `cln-,cle-,clp-`: the 71-row `.` walk, which is
# what the current-line pseudo-line-number is gated by. 108 -> 179 rows, and it
# RETIRES FOUR PINS (`dlt-dot`, `dlt-dotedit`, `lst-dot`, `lse-dotedit`) while
# adding NONE -- the first cohort here to shrink the pin set rather than grow it.
# 🔴 The `clp-` third of it reads the PUBLISHED CELL (`DOT $F6B5`) by PEEK rather
# than reading `.`'s behaviour, and it is not redundant with the other two: on a
# cold machine, and after a `NEW`, the program is EMPTY, so `LIST .` prints
# nothing whatever the cell holds and the behavioural rows are STRUCTURALLY BLIND
# to both questions. Every `clp` row has a `cln`/`cle` twin, and the twins
# agreeing is what makes the PEEK evidence about `.` and not about a byte.
#
# ⚠️ `kwgz-` IS DELIBERATELY NOT HERE. Those rows are SIDE_LOCKed to zerobas
# (AUTO is interactive, LLIST drives an unplugged LPTOUT -- both hang a
# reference), so they carry no oracle lock and gate nothing. Read them with
#   python3 probes/basic/basic_probe_lnblank.py --say --only kwgz- --sides zb
# D-DOTGAPS widened it again, to add `cld-,csv-,dsk-,crf-`: the 23 rows that
# close the three questions D-DOTLINE answered by reasoning (an ASCII LOAD/MERGE
# writes `.`; the ASCII-SAVE reading on a SECOND reference and a second device; a
# REFUSED store writes it). 181 -> 204 rows, and it is the first cohort here to
# need HARDWARE: `cld`/`csv` mount or record a cassette, `dsk` needs a disk.
#
# 🔴 THE "~1.5-2 h ON TOP OF ~2 h" THAT USED TO BE WRITTEN HERE WAS WRONG BY ~25x.
# MEASURED 2026-08-04 (D-LASTINJ): the whole 204-row three-side walk, `machines`
# included, takes **8 min 58 s** -- 612 boot-per-case runs at ~0.9 s each, which is
# what an unthrottled `renderer none` openMSX costs.
# The old figure predates the harness dropping sleep-polling, and it
# was never re-measured. That is not harmless documentation: it is a standing
# argument for not running a gate, and it won that argument in D-LATCH, which
# skipped this suite on cost and filed the gap. Scope with ONLY= when iterating,
# but do not skip it -- it is nine minutes.
#
# 🔴 THE `dsk-` ROWS ARE CAPABILITY-LOCKED, NOT DROPPED. The VG-8020 has no disk,
# so those five rows are measured on cf3300 + zb and gate ACROSS THOSE, while the
# older `kwgz-` lock (AUTO/LLIST HANG a reference) still removes its rows from
# the run entirely. Two kinds, per row, with per-row reasons -- before D-DOTGAPS
# SIDE_LOCK held one global string, which is precisely why a cf3300-only reading
# had to live in a document instead of in a gate.
lnblank-say-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lnblank.py --gate --say \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        --only $(if $(ONLY),'$(ONLY)',lnrd-,kwgd-,lnrt-,dlt-,lst-,lse-,cln-,cle-,clp-,cld-,csv-,dsk-,crf-) --repeat $(if $(REPEAT),$(REPEAT),1)

# --- D-EDITVERB: RENUM / AUTO / LLIST (docs/archive/spec-basic-editverb.md) ----------
#
# The three editor verbs whose STATEMENT half TODO.md carried as open. 60 rows,
# three sides, three DIFFERENT readouts -- which is why this is its own probe
# and not more rows in basic_probe_lnblank.py:
#
#   `rnm-`  the screen, anchored on the RENUM command itself and NOT on the
#           trailing LIST. Anchoring on the LIST made the reading the listing
#           only, so `Undefined line N in M`, `Illegal function call` vs
#           `Syntax error`, and AUTO's whole session were outside the window --
#           a machine that printed no message at all would have passed.
#   `aut-`  the same readout, but the case presses Ctrl-STOP mid-way (`@BREAK`,
#           omsx_repl): an AUTO session cannot be left by typing, because
#           Ctrl-STOP is not a character and never rides KEYBUF.
#   `llt-`  🔴 the PRINTER LOG. `plug printerport logger` reports READY
#           unconditionally, so LLIST cannot block -- which is what refutes
#           D-KWGAP4's filed "LLIST hangs an unplugged LPTOUT, so SIDE_LOCK
#           refuses a reference". The reading is the byte stream the program
#           sent, CR/LF included.
#
# ⚠️ THE `aut-` AND `llt-` BATTERIES RUN BOOT-PER-CASE, FOR TWO DIFFERENT
# REASONS, AND BOTH WERE MEASURED RATHER THAN ASSUMED. AUTO is MODAL: batched,
# `aut-nocomma` read `0` on BOTH references (an AUTO prompt left over from the
# case before) and `aut-plain` read `<NO ECHO>`; alone, `aut-nocomma` is
# `Illegal function call` on all three sides. The printer log is TRUNCATED once
# per boot and accumulates within one, so a batched case's output is a delta --
# correct right up until run_differential self-heals one case boot-per-case,
# after which every later delta is silently wrong.
#
# ⚠️ AND THE RESET HAS TO BE CARRIED INTO EACH CASE on that path: run_cases
# IGNORES `reset` when batch=False, and the CF-3300's reset answers its boot
# date prompt and sets SCREEN 0. Without it every CF-3300 row read `<NO ECHO>`
# while the other two sides agreed -- an apparatus failure shaped exactly like
# one machine disagreeing.
editverb-acceptance: machines
	python3 probes/basic/basic_probe_editverb.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) --repeat $(if $(REPEAT),$(REPEAT),1)

# --- D-LPTVERB: the REST of the printer surface (LPRINT / LPOS / LFILES) -------
# docs/archive/lptverb-msx1-characterization.md. 38 rows in four batteries, and they do
# NOT share a readout or even a SIDE SET:
#   lpr-  the printer log      LPRINT   vg8020 + cf3300 + zb
#   lps-  the screen           LPOS     vg8020 + cf3300 + zb
#   scr-  the screen           the halves a printer-log row CANNOT see
#   lfl-  the printer log      LFILES   🔴 cf3300 + zb ONLY
#
# 🔴 LFILES IS TWO-SIDED BY CONSTRUCTION, NOT BY OMISSION. It is a Disk-BASIC
# word and the VG-8020 has no disk ROM, so that side would measure the absence of
# a disk interface rather than of a language feature. This is the half of the
# filed printer reason D-EDITVERB did NOT refute: basic_probe_kwsweep.py's
# `lfiles` row carries NEEDS-DISK *and* printer-bound, and only the second fell.
# The probe prints the side set rather than letting a reader infer it.
#
# ⚠️ EVERY BATTERY PLUGS A PRINTER, INCLUDING THE SCREEN ONES -- with none
# plugged the VG-8020's LSTOUT tight-polls port $90 forever and the machine hangs
# (D-EDITVERB hung a screen row on an LLIST exactly that way). A `logger`
# pluggable is READY unconditionally and changes no screen output.
#
# ⚠️ AND EVERY BATTERY BOOTS PER CASE. The printer log is truncated once per BOOT,
# so a batch makes each capture a delta -- fine until one case is re-run
# boot-per-case, after which every later delta is silently wrong. And the printer
# COLUMN survives a case, so a batched `lps-init` ("a fresh head is at 0") reads
# whatever the previous case left. Deterministic, so --repeat cannot catch it.
lptverb-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lptverb.py \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) --repeat $(if $(REPEAT),$(REPEAT),1)

# The GATED form. ✅ ALL FOUR BATTERIES, 39 ROWS, SINCE D-LFILES (2026-08-06,
# docs/archive/spec-basic-lfiles.md). This target used to carry `--only lpr-,lps-,scr-`
# because LFILES had a token equate and nothing else -- page 1 ended D-LPTVERB at
# 7 B and the verb did not fit -- and the probe PRINTED `NOT GATED: lfl- (LFILES)`
# with the reason on every run rather than dropping the battery silently, on the
# ground that a permanently red gate is one that gets ignored but a printed hole is
# not. The hole is closed: the verb is in, so the default `ONLY` is gone with it.
#
# ⚠️ THE `lfl-` BATTERY IS STILL TWO-SIDED, and that is scored per row, not by
# dropping it: a row is judged over the sides that CAN measure it, so LFILES's
# missing VG-8020 column prints `[not measurable on: vg8020]` instead of DIFF.
#
# ⚠️ BOTH DISK FIXTURES ARE PREREQUISITES SINCE D-DSKMSG. The `lfl-` battery
# mounts test720.dsk, and its empty-directory rows mount empty720.dsk; the probe
# answers `<NO DISK FIXTURE>` for a missing one, which the gate scores as a
# divergence rather than as agreement -- loud, but the loudness is a fallback,
# not the plan. `lptverb-acceptance` used to name neither.
lptverb-acceptance: machines $(DISK_TEST_DSK) $(DISK_EMPTY_DSK)
	python3 probes/basic/basic_probe_lptverb.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) \
	        --repeat $(if $(REPEAT),$(REPEAT),1)

# --- KILL's and NAME's no-match MESSAGE ---------------------------------------
# docs/archive/spec-basic-dskmsg.md (KILL, R-DK1) + docs/archive/spec-basic-dkname.md (NAME,
# R-DK2). The oracle differential D-LFILES's residual was blocked on. Two-sided
# by construction (cf3300, zb): KILL/NAME/FILES are Disk-BASIC words and a
# diskless MSX1 answers `Syntax error` to all three, so the VG-8020 would measure
# the absence of a disk interface. HEAVY + oracle-dependent (needs your CF-3300
# reference ROMs); NOT part of the emulator-free `unit-test`.
#
# ⚠️ Its subject rows all expect an ERROR MESSAGE, the disposition that passes a
# totally dead subject, so the probe runs a positive control PER GATED VERB in
# the same invocation and exits 2 -- not 1 -- when one fails: `dsk-ctl` (a named
# file is FOUND), `dsk-killhit` (a KILL that must SUCCEED) and `dsk-namehit` (a
# NAME that must SUCCEED), each asserted on the SURVIVORS as well as the
# casualty. One per verb is not belt-and-braces: knife K-NAMECTL measured a NAME
# that renames nothing scoring GREEN on both other controls, on `dsk-namenone`
# itself, and on all 8 rows of `fat-error-acceptance`
# (docs/archive/spec-basic-dkname.md §6.4).
dskmsg-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_dskmsg.py \
	        --sides $(if $(SIDES),'$(SIDES)',cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',)

dskmsg-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_dskmsg.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) \
	        --repeat $(if $(REPEAT),$(REPEAT),1)

# --- what a machine prints AFTER RUN"file" / LOAD"file",R ---------------------
# D-RUNTAIL: docs/archive/spec-basic-runtail.md, measured in
# docs/archive/runtail-msx1-characterization.md. Closes
# docs/archive/spec-fat-error-verb-control.md §8.6 -- `run-missing`'s SECOND screen row.
# Two-sided by construction (cf3300, zb): RUN"A:name" needs a disk interface and
# a diskless MSX1 answers `Syntax error`, so the probe REFUSES a vg8020 side
# rather than dropping it. HEAVY + oracle-dependent (needs your CF-3300 reference
# ROMs); NOT part of the emulator-free `unit-test`.
#
# ⚠️ Every row is a WHOLE-TAIL match, never a substring -- the subject IS an
# extra screen row, and a substring `want` is exactly why the divergence survived
# in `fat-error-acceptance` for the whole life of that battery. THREE rows expect
# `<nothing>` and TWO expect an error message, both of which a machine that runs
# no program at all produces for free, so three POSITIVE controls (`run-hit`,
# `bare-run`, `load-plain:listing`) require program output / a listing in the
# agreed reading and the probe exits 2 -- not 1 -- when one fails. Knife K-DONE
# (spec §5) is the build that proves they are load-bearing.
runtail-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_runtail.py \
	        --sides $(if $(SIDES),'$(SIDES)',cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',)

runtail-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_runtail.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) \
	        --repeat $(if $(REPEAT),$(REPEAT),1)

# --- `RUN <lineno>` AT THE PROMPT (D-RUNLINE2) --------------------------------
# A typed RUN with a line number starts at that line, not at the top.
# 🔴 THAT FIX WAS UNROWED until 2026-09-10. TODO.md's R2 still carried the defect
# as open and ⛔ BLOCKED; measuring it found all five rows already agreeing on
# all three machines. `namspc`'s denominator names DIRECT MODE as not covered, so
# no other battery would have caught a regression either.
# 🎯 The LETTERS are the reading (`ABC` / `BC` / `C`): an ERR column cannot tell
# "started at the top" from "started where it was asked".
# NO DISK, no cassette — five boots of the plain machine.
runline-acceptance: machines
	python3 probes/basic/basic_probe_runline.py

# --- KEY n,"str" / KEY LIST / the function-key defaults (D-KEYSTR) -------------
# Ten rows on the plain machine: the n domain (1..10, ERR 5 outside), the empty
# string, and KEY LIST after a cold boot / a plant / a 20-char store / an empty
# store. Expectations are the two references' measured faces (they agree on
# every row; F6 ships the VG-8020 value by the standing style ruling).
keystr-acceptance: machines
	python3 probes/basic/basic_probe_keystr.py

# --- what a machine prints AFTER RUN"CAS:x" / LOAD"CAS:x",R -------------------
# D-CASTAIL: docs/archive/spec-basic-castail.md, measured in
# docs/archive/castail-msx1-characterization.md. Closes docs/archive/spec-basic-runtail.md §9 --
# the TAPE TWINS of D-RUNTAIL's two defects, which that slice left unscored
# because it had no cassette instrument.
#
# 🟢 THREE-SIDED, and the VG-8020 is a full side here BY MEASUREMENT, not by
# habit: RUN"A:name" needs a disk interface (which is why runtail-acceptance
# REFUSES a vg8020 run), but RUN"CAS:x" needs a CASSETTE PORT, which every MSX1
# has. The two references agree row for row, which is what says these readings
# are the MSX1 rule rather than a property of one machine's Disk BASIC.
#
# ⚠️ Every row is a WHOLE-TAIL match, never a substring -- the subject IS an
# extra screen row. ONE row expects `<nothing>` and THREE expect an error
# message, all of which a machine that runs no program at all produces for free,
# so three POSITIVE controls (`cas-run-hit`, `bare-run`,
# `cas-load-plain:listing`) require program output / a listing in the agreed
# reading and the probe exits 2 -- not 1 -- when one fails. Knife K-ASC (spec §5)
# is the build that proves they are load-bearing.
#
# 📌 The tape-search progress rows (`Found:`/`Skip :`) are dropped from the six
# D-CASTAIL tails, where they are not the subject, and read UNFILTERED by the
# cas2-* rows, where they are. zerobas printed NEITHER until D-CASSEARCH
# (docs/archive/spec-basic-cassearch.md): it now prints both, for 57 B in SUB page 1, and
# `cas-load-plain:search` is RE-MEASURED and re-pinned rather than loosened. ONE
# pin remains and it is that one. A pin that moves FAILS the gate.
#
# ✅ D-CASOPEN (docs/archive/spec-basic-casopen.md) closed the other two, for 7 B in MAIN
# page 1: OPEN"CAS:name" FOR INPUT name-matches on both references and zerobas
# did not, so it opened the NEXT file and returned the WRONG FILE'S BYTES. All
# three sides now agree, so `cas2-open` / `cas2-open:echo` are RECLASSIFIED to
# scored rows with a ZQ9 control rather than re-pinned at a value all three share.
# That slice also adds the OPEN verb's own readings: the bare form (takes the next
# file), CASE SENSITIVITY (`OPEN"CAS:rt"` does not find `RT`), and — read off the
# TAPE THE MACHINE WROTE, because the screen cannot answer it — what FOR OUTPUT
# records in its $EA header. Those two rows use a `cassetteplayer new` recording
# and probes/lib/cas_decode.py; each needs its OWN boot, since `cassetteplayer
# new` is a prologue and truncates the file at every boot.
#
# ⚠️ Three fixtures, and the reference forces each one. LOAD/RUN/MERGE/OPEN get
# $EA ASCII tapes: those verbs search for an ASCII file and skip a tokenised
# ($D3) one past the end of the tape, where they wait forever
# (docs/archive/dotgaps-msx1-characterization.md §1.2), so a $D3 fixture would hang them
# and gate nothing. CLOAD is the exception and gets a $D3 tape, because it
# searches for a tokenised file and an ASCII tape would hang it instead. Two of
# the three hold TWO files, so the SKIP arm has something to step over -- a
# one-file tape can only ever produce a `Found:`. HEAVY + oracle-dependent (needs
# your CF-3300 reference ROMs); NOT part of the emulator-free `unit-test`.
# D-CASSAVE: docs/archive/spec-basic-cassave.md, measured in
# docs/archive/cassave-msx1-characterization.md. Closes the residual D-DOTGAPS filed
# (docs/archive/dotgaps-msx1-characterization.md §3.2) and pinned as `csv-tok`.
#
# 🔴 THE SCREEN IS NOT A WITNESS. Every cassette SAVE verb prints NOTHING,
# whatever format it writes -- which is why the divergence was found sideways, by
# a `.` reading, and had to be confirmed by decoding a tape. Each row here runs on
# a FRESH RECORDING TAPE (`cassetteplayer new`) and probes/lib/cas_decode.py turns
# the WAV back into bytes: the ten-byte id run, the 6-char name, and the printable
# runs of the data block.
#
# 🟢 THREE-SIDED, and `csave` is the CONTROL that keeps the claim narrow:
# SAVE"CAS:name" is the ASCII ($EA) write on an MSX1 -- `,A` or not -- and CSAVE
# is the tokenised ($D3) one. Without that row, "SAVE"CAS:" is ASCII" reads as
# "every cassette save is ASCII", which is measurably false.
#
# ⚠️ ONE ROW PER BOOT, one recording each: `cassetteplayer new` is a prologue and
# TRUNCATES the file at every boot, so two rows sharing a run would both read one
# recording. HEAVY + oracle-dependent (needs your CF-3300 reference ROMs); NOT
# part of the emulator-free `unit-test`.
cassave-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_cassave.py \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',)

cassave-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_cassave.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) \
	        --repeat $(if $(REPEAT),$(REPEAT),1)

castail-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_castail.py \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',)

# --- cas-ascii-acceptance: LOAD"CAS:" of ASCII tapes, 1 to 4 blocks (D-CAS4BLK) --
# 🔴 This probe existed since 2026-08-18 in NO make target, and its 4-block
# assertion went red unseen: the tape PLAYED ON while BASIC tokenised, until a
# block took longer than the next leader (the reader never stopped the motor).
# A gate is what keeps a fixed timing bug fixed.
cas-ascii-acceptance: machines
	python3 probes/basic/basic_probe_cas_ascii.py

# --- eofcas-acceptance: EOF() on a tape channel (D-EOFCAS, 2026-09-30) --------
# A CAS: channel opened FOR INPUT answers EOF on the CF-3300 (0 while data
# remains, -1 after the last line) and was ERR 5 here. Same program on both
# machines (AUTOEXEC.BAS + an $EA tape), RAM read back; three tapes, two of them
# putting the last LF on the tape buffer's LAST byte.
eofcas-acceptance: machines
	python3 probes/basic/basic_probe_eofcas.py

# --- casprdir-acceptance: a tape channel used against its direction (D-CASPRDIR) --
# PRINT# to a CAS: channel open FOR INPUT, INPUT# from one open FOR OUTPUT, and
# a LINE INPUT# control, under ON ERROR: the VG-8020 raises 52 in the line; ours
# printed `load error` (untrappable) for the first. Tape built by cas_encode.
casprdir-acceptance: machines
	python3 probes/basic/basic_probe_casprdir.py

# --- casbrk-acceptance: a tape search broken with Ctrl-STOP is 19 (D-CASBRK) -----
# LOAD typed (the message), and LOAD / CLOAD / RUN / OPEN FOR INPUT / MERGE "CAS:"
# under ON ERROR (19 in 20 on the VG-8020; ours ran on, or raised a stale 255).
casbrk-acceptance: machines
	python3 probes/basic/basic_probe_casbrk.py

# --- castype-acceptance: a tape search filters by file type (D-CASTYPE) ---------
# Tapes holding X twice (tokenised + ASCII, both orders, CSAVE-faithful): LOAD /
# RUN / MERGE / OPEN "CAS:" take the ASCII X, CLOAD the tokenised one, the other
# type stepped over silently; MERGE / OPEN of a lone tokenised X search on (19).
castype-acceptance: machines
	python3 probes/basic/basic_probe_castype.py

# --- casbin-acceptance: binary files in a tape search (D-CASBIN) ----------------
# BLOAD"CAS:X" searches by name and type (it took the FIRST file: a binary Y was
# loaded for X); LOAD / CLOAD step over a binary file; the diskless BLOAD"X".
casbin-acceptance: machines
	python3 probes/basic/basic_probe_casbin.py

# --- fcbhdr-acceptance: the FCB header a program PEEKs through VARPTR(#n) -------
# Mode +0, device +4, position +6 after OPEN, for CRT: / LPT: / CAS: (VG-8020)
# and disk OUTPUT / INPUT / APPEND / RANDOM (CF-3300) -- D-FCBHDR.
fcbhdr-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_fcbhdr.py

# --- readflt-acceptance: READ of a numeric DATA item (D-READFLT) --------------
# `DATA 1.5` / `2E3` / `40000` read as on the VG-8020 (they were Syntax error /
# -25536); Overflow, Syntax error, &H/&B, blanks, a refused item stays unread.
readflt-acceptance: machines
	python3 probes/basic/basic_probe_readflt.py

# --- recauto-acceptance: GET # / PUT # with no record number (D-RECAUTO) ------
# A bare GET/PUT takes the NEXT record (LOC + 1) on the CF-3300; zerobas always
# used record 1, so records written in order kept only the last.
recauto-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_recauto.py

# --- recbig-acceptance: GET # / PUT #'s record-number domain (D-RECBIG) ---------
# Truncated; 1..65535; -32767..-1 wrap to n + 65536; -32768.. Overflow; 0 Illegal
# function call; LOC unsigned -- as on the CF-3300. (65536 and up: the kept
# divergence, the record is 16-bit here; not a row.)
recbig-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_recbig.py

# --- ampb-acceptance: `&B` binary numbers read when the line runs (D-AMPB) ----
# `PRINT &B101` is 5 on the VG-8020 (the crunch keeps `&B…` as text there too);
# it was Syntax error here. Value, bare `&B`, stop at a non-binary byte, Overflow.
ampb-acceptance: machines
	python3 probes/basic/basic_probe_ampb.py

# --- pulong-acceptance: PRINT USING formats past 32 chars (D-PULONG, D-PUWIDE) --
# The format is read in place, as on the VG-8020 (it was copied into 32 B and cut),
# literal runs longer than the render window come out whole, and a numeric field
# over 24 wide is ERR 5 as there.
pulong-acceptance: machines
	python3 probes/basic/basic_probe_pulong.py

# --- rg7-acceptance: VDP register 7 after COLOR, per screen mode (D-RG7) ------
# SCREEN 0's background is register 7's low nibble: FORCLR*16+BAKCLR there, BDRCLR
# alone in SCREEN 1..3 (vdp-reg7, now in C-BIOS).
rg7-acceptance: machines
	python3 probes/basic/basic_probe_rg7.py

# --- bloadrtail-acceptance: the rest of the line after BLOAD"CAS:",R (D-BLOADRTAIL)
# `,R` CALLS the program; when it returns the line runs on (our own synthetic tapes).
bloadrtail-acceptance: machines
	python3 probes/basic/basic_probe_bloadrtail.py

# --- diskfre-acceptance: the disk machine's free RAM is the CF-3300's (D-DISKHIMEM) ---
# Joost's RAM priority 2 (2026-10-16). FRE(0) at boot / MAXFILES 0 and 2 / CLEAR 200,
# and HIMEM, on the CF-3300 and zerobas DISK; zerobas had 517 B more until its boot
# HIMEM stopped following TXTMAX (disk/kernel-rdblk.asm install_basic_hooks).
diskfre-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_diskfre.py

# --- deepexpr-acceptance: deep expressions at the memory edge (D-DEEPEXPR) ----------
# A canary array element last in memory, ~200 B left: 40 parens, 120 unary +, 20 nested
# LEFT$, a first-touch array inside parens -- the VG-8020 refuses (7) or completes with
# the canary intact; zerobas overwrote it or crashed until the 2026-10-20 guards.
deepexpr-acceptance: machines
	python3 probes/basic/basic_probe_deepexpr.py

# --- tapionlead-acceptance: TAPION called while data is playing (D-TAPLEAD) ------
# A machine-code loader re-calls TAPION before the previous file's data has ended;
# it must wait for a real leader (our own synthetic two-file tape + our own routine).
tapionlead-acceptance: machines
	python3 probes/basic/basic_probe_tapionlead.py

# --- basicint-acceptance: the undocumented BASIC entries games jump to (D-BASICINT)
# $73AC (RUN), $6CF3 (BLOAD,R's continuation), $3297 (pop hl / ret), at their FIXED
# addresses, driven by OUR OWN code on OUR OWN tape through BLOAD"CAS:",R. The pins'
# bytes and pads are `pin-check`'s; this is their behaviour against the VG-8020.
basicint-acceptance: machines
	python3 probes/basic/basic_probe_basicint.py

# --- wszero-acceptance: a load over $E98A-$F37F, then BASIC (D-WSZERO) ----------
# A program owns HIMEM..$F37F after CLEAR n,&Hxxxx; zerobas's own state there must
# go (TIER 1). Rows that still fail are PINNED and must keep failing until fixed.
wszero-acceptance: machines
	python3 probes/basic/basic_probe_wszero.py

# --- filesnl-acceptance: the cursor after FILES (D-FILESNL) --------------------
# The CF-3300 ends a FULL row of the listing at once, so a PRINT after FILES
# starts on its own row; a partly filled row keeps the cursor on it, on both.
filesnl-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_filesnl.py

# --- dskib-acceptance: the single drive's A:/B: swap prompt (D-DSKIB) ---------------
# One physical drive, two logical ones: addressing the other prints `Insert diskette
# for drive B:` / `and strike a key when ready` and waits for a key, as on the CF-3300.
dskib-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_dskib.py

# --- diskguard-acceptance: a foreign HIMEM claim of N bytes before the disk ROM (D-DISKROMHOST 4(d) scheme D) ---
# probes/disk/claimonce.asm claims N once; zerobas vs the CF-3300 at N = 0/16/300/439 (SAME: HIMEM at INIT,
# MSX-DOS, A> and Disk BASIC, $0006, FRE, DSKF, SLTWRK) and N = 440 (KNOWN: zerobas declines, the CF installs).
diskguard-acceptance: machines $(DISK_TEST_DSK)
	python3 -u probes/disk/disk_probe_guard.py

# --- boot5e10-acceptance: a boot code calling the disk ROM's fixed $5E10 (D-DISKRUN) ---
# mb.dsk's boot code does; the VG-8020 + NMS 1200 starts BASIC and runs AUTOEXEC.BAS
# with no date question (Joost 2026-10-27: match the NMS 1200). Our own disk, our own
# boot code `CALL $5E10` and AUTOEXEC.BAS; zerobas pins $5E10 to basent_body.
boot5e10-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_5e10.py

# --- namecase-acceptance: a disk name keeps its typed case for the open check (OPEN twice) ---
# The CF-3300 compares the TYPED name, case-sensitively, when OPEN / KILL / NAME / COPY
# ask whether a file is open; what reaches the disk is upper case (Joost 2026-10-27:
# an exact match, no more RAM than the reference).
namecase-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_namecase.py

# --- cloadverr-acceptance: a CLOAD? mismatch is ERROR 20 (the err_verify item) ---------
# `Verify error` and ERR = 20 afterwards, as on the VG-8020 (Joost 2026-10-27: measure
# first, then decide). Launches its own openMSX -- never pkill (a parallel battery).
cloadverr-acceptance: machines
	python3 probes/basic/basic_probe_cloadverr.py

# --- programs-acceptance: the program ladder (D-PROGLADDER) -----------------------
# Whole original 1980s-style BASIC programs (probes/programs/L<n>_*.bas) run from an
# ASCII tape on the VG-8020 and on both zerobas targets; the LPRINT checkpoints
# and the final screen must match, with no more frame-interrupt gaps than the
# reference (D-GCDI).
programs-acceptance: machines $(DISK_EMPTY_DSK)
	python3 -u probes/programs/run_programs.py --gaps

# --- sessions-acceptance: typed sessions (D-SESSIONS) -----------------------------
# Lines TYPED at the prompt one at a time (probes/sessions/S<n>_*.ses) -- AUTO,
# RENUM, DELETE, LIST, retyping a line, STOP / CONT -- on the VG-8020 and on both
# zerobas targets; the text screen after every step and the printer log must match.
sessions-acceptance: machines
	python3 -u probes/programs/run_sessions.py

# --- gcdi-acceptance: string work keeps the frame interrupt (D-GCDI) -------------
# A string GC with the interrupt off missed VBLANKs: TIME ran slow and typed
# keys were lost. JIFFY watchpoint gaps + a line typed during the churn, vs the VG-8020.
gcdi-acceptance: machines
	python3 -u probes/basic/basic_probe_gcdi.py

# --- catcopy-acceptance: INSTR does not copy an operand it only reads (D-CATCOPY) --
# A temp (`T$+" "`) or a variable as INSTR's argument with less free string space
# than its length: the VG-8020 searches it in place.
catcopy-acceptance: machines
	python3 -u probes/basic/basic_probe_catcopy.py

# --- nodev-acceptance: no disk, a name with a ':' is Bad file name (D-NODEV) --------
nodev-acceptance: machines
	python3 -u probes/basic/basic_probe_nodev.py

# --- savedev-acceptance: SAVE to LPT: / CRT: / GRP: (D-SAVEDEV) --------------------
# The run ends, then LPT: lists to the printer, CRT: to the screen; GRP: is 5 in 65535.
savedev-acceptance: machines $(DISK_TEST_DSK)
	python3 -u probes/basic/basic_probe_savedev.py

# --- pustardol-acceptance: PRINT USING "**$" floats the dollar (D-PUSTARDOL) --------
pustardol-acceptance: machines
	python3 -u probes/basic/basic_probe_pustardol.py

# --- putiny-acceptance: PRINT USING fixed fields with E-form values (D-PUTINY) -------
# A small value rounds into the places (COS(PI/2) is -0.00000); a large one is
# `% ` + PRINT's E text, whatever the field. Both targets vs the VG-8020.
putiny-acceptance: machines
	python3 -u probes/basic/basic_probe_putiny.py

# --- puneglead-acceptance: a sign with no room takes the `0` (D-PUNEGLEAD) -----------
# `#.##`;-.5 is `-.50`; `+.##` and `$$.##` are fields; after a leading `+` a
# trailing sign is a literal. Both targets vs the VG-8020.
puneglead-acceptance: machines
	python3 -u probes/basic/basic_probe_puneglead.py

# --- usrstr-acceptance: USR with a string argument (D-USRSTR) ------------------------
# DAC+2 = the string's own descriptor, VALTYP 3; a string result in a numeric
# place is 13. Both targets vs the VG-8020.
usrstr-acceptance: machines
	python3 -u probes/basic/basic_probe_usrstr.py

# --- fullclash-acceptance: the SCREEN 2 full-byte colour clash (D-FULLCLASH) ---------
# A pixel that would fill its 8-pixel byte in another colour becomes the byte's
# background; the others keep theirs. Both targets vs the VG-8020.
fullclash-acceptance: machines
	python3 -u probes/basic/basic_probe_fullclash.py

# --- playeq-acceptance: PLAY's =name; (D-PLAYEQ) ------------------------------------
# T V N O L S M R take a variable, cut as CINT cuts. Both targets vs the VG-8020.
playeq-acceptance: machines
	python3 -u probes/basic/basic_probe_playeq.py

# --- inputcont-acceptance: INPUT's ?? continuation and redo prompt (D-INPUTCONT) ------
# Too few values: `?? ` and the rest; a ?Redo re-runs the statement, prompt and
# all. Both targets vs the VG-8020.
inputcont-acceptance: machines
	python3 -u probes/basic/basic_probe_inputcont.py

# --- postty-acceptance: POS(0) is BASIC's print column (D-POSTTY) -------------------
# CLS and SCREEN home the cursor and keep POS(0); WIDTH resets it. Both targets
# vs the VG-8020.
postty-acceptance: machines
	python3 -u probes/basic/basic_probe_postty.py

# --- playarr-acceptance: PLAY's =name; with an array element (D-PLAYEQARR) ----------
# Subscripts are numbers or plain variables; 2 / 9 / 13 / 0 as on the VG-8020.
playarr-acceptance: machines
	python3 -u probes/basic/basic_probe_playarr.py

# --- prstr2x-acceptance: a PRINT string item with a relop after it is read once (D-PRSTR2X)
# INKEY$ / INPUT$(1) compared inline consume one key, not two; string relops,
# AND / OR and a plain numeric variable. Both targets vs the VG-8020.
prstr2x-acceptance: machines
	python3 -u probes/basic/basic_probe_prstr2x.py

# --- pustype-acceptance: PRINT USING with a value of the wrong type (D-PUSTYPE) ---
# Value kinds, field kinds and RESUME NEXT after an end-of-line error; vs the VG-8020.
pustype-acceptance: machines
	python3 -u probes/basic/basic_probe_pustype.py

# --- concat3-acceptance: the free string space a `+` chain needs (D-CONCAT3) ---
# The 3-term threshold and six chain shapes, both targets vs the VG-8020.
concat3-acceptance: machines
	python3 -u probes/basic/basic_probe_concat3.py

# --- playqueue-acceptance: PLAY appends, blocks when full, syncs voices (D-PLAYQUEUE)
# Queue bytes per MML element, a pending M across PLAY / BEEP, the block points'
# spacing and the sync. Both targets vs the VG-8020.
playqueue-acceptance: machines
	python3 -u probes/basic/basic_probe_playqueue.py

# --- relspace-acceptance: a space after <= / >= / <> before a string (D-RELSPACE) ---
# Seven comparisons, one per row, and an IF; both targets vs the VG-8020.
relspace-acceptance: machines
	python3 -u probes/basic/basic_probe_relspace.py

# --- argspace-acceptance: a space before a string function's string argument (D-ARGSPACE) ---
# STRING$ / LEFT$ / MID$ / RIGHT$ / SPRITE$= with a space after ( , or =; both
# targets vs the VG-8020.
argspace-acceptance: machines
	python3 -u probes/basic/basic_probe_argspace.py

# --- resnextend-acceptance: RESUME NEXT after the last statement ends the run (D-RESNEXTDIRECT)
# The last program line, and a direct line with ON ERROR still set. Both
# targets vs the VG-8020.
resnextend-acceptance: machines
	python3 -u probes/basic/basic_probe_resnextend.py

# --- prstrfn-acceptance: every string item prints as one (D-PRSTRFN) ------------
# INPUT$ / SPRITE$ as bare PRINT items; an operator after a string function is
# Type mismatch before anything prints. Both targets vs the VG-8020.
prstrfn-acceptance: machines
	python3 -u probes/basic/basic_probe_prstrfn.py

# --- keyrepaint-acceptance: KEY n,"..." repaints the shown key row (D-KEYREPAINT) --
# SCREEN 0 / 1 with the row on, KEY OFF, SCREEN 2 (no paint). Both targets vs
# the VG-8020.
keyrepaint-acceptance: machines
	python3 -u probes/basic/basic_probe_keyrepaint.py

# --- diskorder-acceptance: what a disk statement has done when it stops with an error
# `KILL "N"X` deletes nothing, `COPY "N" TO "M"X` copies nothing, `PUT #1X` writes nothing.
diskorder-acceptance: machines $(DISK_EMPTY_DSK)
	python3 probes/disk/disk_probe_order.py

# --- filesbare-acceptance: FILES with a blank or drive-only pattern (D-FILESBARE)
# `FILES " "` / `"A:"` / `"a:"` / `"A: "` list the disk on the CF-3300; `""` is
# 56 and `"Q:"` 62 there too.
filesbare-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_filesbare.py

# --- callsystem-acceptance: CALL SYSTEM, back to MSX-DOS (D-CALLSYSTEM) -------
# Illegal function call after a data-disk boot; after a DOS boot a WARM return to
# A> with the open files closed. Uses the BDOS gates' MSX-DOS disk (refuses
# without it, like bdos-acceptance).
callsystem-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_callsystem.py
	python3 evidence/systemswap_probe.py --check

# --- resnext-acceptance: RESUME NEXT past a statement holding numbers (D-RESNEXTOVF)
# The next-statement scan read a constant's value bytes as text ($00 = end of
# line, $3A = ':'); after `PRINT 1E62*9:PRINT "A"` it skipped A.
resnext-acceptance: machines
	python3 probes/basic/basic_probe_resnext.py

# --- readerl-acceptance: a refused DATA item's error names the DATA line (D-READERL)
# ERL, `Syntax error in <line>` and LIST . all name it on the VG-8020, in a program
# and from a READ typed at the prompt; RESUME NEXT still resumes after the READ.
readerl-acceptance: machines
	python3 probes/basic/basic_probe_readerl.py

# --- dosmode-acceptance: MODE 40 / MODE 32 at MSX-DOS's A> (D-DOSMODE40) ----
# COMMAND.COM calls INITXT/INIT32 through CALSLT; page 0 is DOS's RAM, so the
# call must page the BIOS in. Uses the BDOS gates' MSX-DOS disk.
dosmode-acceptance: machines
	python3 probes/disk/disk_probe_dosmode.py

# --- dossession-acceptance: MSX-DOS commands typed at A> (D-DOSSESSION) -------
# DIR, DIR /W, TYPE, COPY (and +), REN, DEL, VERIFY, DATE, an error, on the
# CF-3300 and zerobas: the screen after each, the disk's directory and files
# after the session. Found D-COPYDATE (COPY keeps the source's date: FCLOSE
# writes the FCB's date). Uses the BDOS gates' MSX-DOS disk.
dossession-acceptance: machines
	python3 probes/disk/disk_probe_dossession.py

# --- verifyread-acceptance: what VERIFY ON adds to a write -- the FDC's commands (D-DISKCONTRACT gap 12) ---
# Both read back every written sector, a call's sectors together after they are all written.
verifyread-acceptance: machines
	python3 probes/disk/disk_probe_verify.py

# --- dosctl-acceptance: Ctrl-C / Ctrl-P at A> against the CF-3300 (D-DISKCONTRACT gap 5; D-BUFINCTL fixed) ---
dosctl-acceptance: machines
	python3 probes/disk/disk_probe_dosctl.py

# --- f37dterm-acceptance: BDOS $00 through $F37D ends the BASIC program, as the CF-3300, the rest of the
# calling line included ---
f37dterm-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_f37dterm.py

# --- bufinctl-acceptance: every line-editing key's effect on a BDOS $0A line under MSX-DOS (D-BUFINCTL) ---
# BUFINX.COM's buffer and the printer log, one key between `AB` and `CD`, CF-3300 vs zerobas.
bufinctl-acceptance: machines
	python3 probes/disk/disk_probe_bufinctl.py

# --- cartclaim-acceptance: RAM a cartridge reserves through HIMEM or BOTTOM stays its own under BASIC ---
cartclaim-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_cartclaim.py

# --- endclose-acceptance: END closes open files, disk and CRT: ---
endclose-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_endclose.py

# --- dosall-acceptance: the typed MSX-DOS session on every machine with a drive, against the CF-3300 ---
# Four generations, four countries; one machine: `python3 -u probes/disk/disk_probe_dosall.py zerobas_MSX2_JP_DISK`.
dosall-acceptance: machines
	python3 -u probes/disk/disk_probe_dosall.py

# --- diskstart-acceptance: a machine with a drive comes to BASIC with no disk, a disk that does not start and one that goes to BASIC ---
diskstart-acceptance: machines
	python3 -u probes/disk/disk_probe_diskstart.py

# --- ram-atlas: the high-RAM atlas (D-RAMATLAS) ---------------------------------
# docs/ram-atlas.md: who writes each range of $D000-$FFFF, at which moment (boot,
# INIT, H.RUNC, MSX-DOS, BASIC), on the VG-8020, the VG-8020 + HBD-F1, the
# CF-3300 and zerobas (addresses and page@slot only -- clean room). This
# re-measures everything and renders the page; `python3 -u tools/ram_atlas.py
# --check` re-measures zerobas's three runs (~10 s) and says whether they differ
# from the stored JSON.
ram-atlas: machines
	python3 -u tools/ram_atlas.py --run
	python3 tools/ram_atlas.py --render

# --- bootkeys-acceptance: SHIFT held at power-on keeps Disk BASIC out (D-BOOTKEYS)
# The key is pressed from power-on in a Tcl prologue; DSKF(0) answers or is ERR 5.
bootkeys-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_bootkeys.py

# --- fcb0-acceptance: channel 0's FCB and the blocks' order (D-FCBSHAPE) -----
# VARPTR(#0) answers at every MAXFILES; the blocks sit table-#0-#1.. bottom-up,
# 265 apart. Every row is a RELATION: the machines' bases differ.
fcb0-acceptance: machines
	python3 probes/basic/basic_probe_fcb0.py

# --- prec-acceptance: arithmetic precedence and associativity (D-DIMRESERVE S2)
# The arithmetic levels are a precedence climber since 2026-10-10; same-level
# chains, ^ chains and mixed levels against the VG-8020.
prec-acceptance: machines
	python3 probes/basic/basic_probe_prec.py

# --- dimedge-acceptance: how close to the end of memory DIM and the line store
# reach (D-DIMRESERVE S3). STK_STORE_RESERVE puts the store's edge on the
# VG-8020's to the byte (store-13 stored, store-14 refused, both machines); the
# DIM edge is STK_EDGE_RESERVE, the floor zerobas's own stack sets, and its ~30 B
# residual against the reference is pinned (dim-120, dim-136 KNOWN_DIVERGE).
dimedge-acceptance: machines
	python3 probes/basic/basic_probe_dimedge.py

# --- loaddi-acceptance: the clock runs while LOAD reads the disk (D-LOADDI)
# disk.rom's LOAD hook arrives through CALSLT (which returns DI) and the FDC
# driver keeps the caller's state per sector, so the whole load ran masked:
# TIME stood still and the keyboard was not scanned. The CF-3300 keeps ~50 %.
loaddi-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_loaddi.py

# --- fdcdi-acceptance: keys typed during long disk work are kept (D-FDCDI)
# The wait for a sector's first byte opens interrupt windows (disk/fat.asm
# fdc_xfer, disk/kernel-dirsearch.asm xb_go); a line typed 3 / 5 / 8 s into a
# 4200 B PRINT# + CLOSE must arrive whole.
fdcdi-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_fdcdi.py

# --- geteject-acceptance: GET with the disk gone raises 70, as on the CF-3300
# (D-GETEJECT, D-LOADERRRET's GET site): the chain walk's failed read used to
# be taken for end-of-file and the record answered blank.
geteject-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/disk/disk_probe_geteject.py

# --- caswbrk-acceptance: a tape WRITE broken with Ctrl-STOP is 19 (D-CASWBRK) ----
# CSAVE typed (the message), and CSAVE / BSAVE / SAVE / PRINT # "CAS:" broken in
# their data under ON ERROR (19 in 15 on the VG-8020; ours wrote on to the end);
# a break in the header leader is no error on both; the key that broke the write
# does not also break the handler.
caswbrk-acceptance: machines
	python3 probes/basic/basic_probe_caswbrk.py

# --- casrbrk-acceptance: a tape READ broken with Ctrl-STOP is 19 (D-CASRBRK) -----
# BLOAD / LOAD / CLOAD / MERGE / LINE INPUT # "CAS:" broken in the header leader
# and in the data: 19 on the VG-8020 (LOAD / CLOAD / MERGE untrapped -- the
# program is gone); ours read on, or (BLOAD in its header) loaded to garbage.
casrbrk-acceptance: machines
	python3 probes/basic/basic_probe_casrbrk.py

# --- casdirect-acceptance: a numberless line in an ASCII program is 57 (D-CASDIRECT)
# LOAD / MERGE from tape (VG-8020) and disk (CF-3300), typed and under ON ERROR,
# and a BSAVE binary LOADed: `Direct statement in file`, no line, no handler.
casdirect-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_casdirect.py

# --- keyshift-acceptance: the key line shows F6..F10 while SHIFT is held, whenever
# BASIC asks the keyboard (D-KEYSHIFT, Joost's report): prompt, INPUT, LINE INPUT,
# INPUT$, INKEY$; not a busy loop; nothing under KEY OFF -- against the VG-8020.
keyshift-acceptance: machines
	python3 -u probes/basic/basic_probe_keyshift.py

# --- basicrom-acceptance: a BASIC-program cartridge runs at boot; $0D line pointers
# are followed (D-BASICROM, reported by Vampier). OUR OWN cartridges, built per run
# to the published header format -- never a third-party image (Joost, 2026-10-12).
basicrom-acceptance: machines
	python3 -u probes/basic/basic_probe_basicrom.py

# --- filecells-acceptance: PTRFIL and PRTFLG while a statement prints to or reads a file, and a read of one file inside
# a PRINT# or INPUT# of another, as the NMS 8250 and the CF-3300 answer -------
filecells-acceptance: machines
	python3 -u evidence/filecells_probe.py --check $(MACHINE_DISK)

# --- disksweep-acceptance: the disk image after each of 229 disk statements typed on an empty, a full, a fragmented disk and one with a full
# directory, on the test machines of the four generations, as six original machines leave it (evidence/disksweep_ref.out) -------
disksweep-acceptance: machines
	python3 -u evidence/disksweep.py --check

# --- twoformats-acceptance: files open on two drives at once with disks of different formats, on the MSX1 and the MSX2; both images are read
# back and checked to the byte (evidence/twoformats_probe.py) -------
twoformats-acceptance: machines
	python3 -u evidence/twoformats_probe.py

# --- screensweep-acceptance: the video memory, the video registers and the palette after each of 4400 graphics statements in every screen mode,
# on the test machines of the four generations, as six original machines leave them (evidence/screensweep_ref.out: checksums) ---
screensweep-acceptance: machines
	python3 -u evidence/screensweep.py --check

# --- biossweep-acceptance: the registers and the work area after about 250 BIOS calls on the test machines of the four generations, as six
# original machines leave them (evidence/biossweep_ref.out; `--record` measures those again) ---
biossweep-acceptance: machines
	python3 -u evidence/biossweep.py --check

# --- statesweep-acceptance: BASIC's work area after each of 300 statements and functions, on the test machines of the four generations and three without a drive, as six
# original machines leave it (evidence/statesweep_ref.out); the cells left out and why: evidence/statesweep_cases.py -------
statesweep-acceptance: machines
	python3 -u evidence/statesweep.py --check

# --- scrstmt2-acceptance: COLOR, SCREEN and WIDTH of the MSX2 and MSX2+ test machines, whose BASIC has them in C-BIOS's sub-ROM: the error, the
# work area, the VDP's registers and the palette after 227 lines, as the NMS 8250, FS-A1WSX and FS-A1GT answer -------
scrstmt2-acceptance: machines
	python3 -u evidence/scrstmt2_probe.py --check zerobas_MSX2_EU
	python3 -u evidence/scrstmt2_probe.py --check zerobas_MSX2P_JP

# --- yjkstmt2-acceptance: SCREEN 10 to 12 and SET SCROLL of the MSX2+ and turbo R test machines, and what WIDTH does to the scroll: the error, the work
# area, the VDP's registers and the picture after 186 lines, as the FS-A1WX, FS-A1WSX and FS-A1GT answer -------
yjkstmt2-acceptance: machines
	python3 -u evidence/yjkstmt2_probe.py --check zerobas_MSX2P_JP
	python3 -u evidence/yjkstmt2_probe.py --check zerobas_MSXTR_JP

# --- vdpstmt2-acceptance: VDP, BASE, VPOKE and VPEEK of the MSX2 and MSX2+ test machines, in C-BIOS's sub-ROM as well: the value or the error, the
# table of addresses, the registers and the bytes of VRAM after 339 lines, as the same three answer -------
vdpstmt2-acceptance: machines
	python3 -u evidence/vdpstmt2_probe.py --check zerobas_MSX2_EU
	python3 -u evidence/vdpstmt2_probe.py --check zerobas_MSX2P_JP

# --- setstmt2-acceptance: SET, GET DATE and GET TIME of the MSX2 test machine, in C-BIOS's sub-ROM: the string or the error, the clock
# chip's memory, the pages and the registers after 335 lines, as the NMS 8250, HB-F900, FS-A1WSX and FS-A1GT answer -------
setstmt2-acceptance: machines
	python3 -u evidence/setstmt2_probe.py --check zerobas_MSX2_EU
	python3 -u evidence/setstmt2_probe.py --check zerobas_MSX2P_JP
	python3 -u evidence/putkanji_probe.py --check zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP

# --- sprstmt2-acceptance: PUT SPRITE, COLOR SPRITE, COLOR SPRITE$ and SPRITE$ of the MSX2 test machine: the error or every changed
# byte of video memory and the registers after 247 lines, as the NMS 8250, FS-A1WSX and FS-A1GT answer -------
sprstmt2-acceptance: machines
	python3 -u evidence/sprstmt2_probe.py --check zerobas_MSX2_EU

# --- copystmt2-acceptance: COPY of the MSX2 test machine between the screen, arrays and disk files: the error, every changed byte of
# video memory or the array's words after 398 lines, as the NMS 8250, FS-A1WSX and FS-A1GT answer -------
copystmt2-acceptance: machines disk/empty720.dsk
	python3 -u evidence/copystmt2_probe.py --check zerobas_MSX2_EU
	python3 -u evidence/copydisk2_probe.py --check zerobas_MSX2_EU_DISK
	python3 -u evidence/copyfiletime_probe.py --check zerobas_MSX2_EU_DISK

# --- paintorder-acceptance: the order in which PAINT goes through a picture, call by call, and the free memory it needs, against the
# VG-8020's recorded answers.
paintorder-acceptance: machines
	python3 -u evidence/paintorder_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU
	python3 -u evidence/paintmem_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU

# --- startstate-acceptance: every launch starts with the same clock-chip memory and SRAM, whatever an earlier one stored.
startstate-acceptance: machines
	python3 probes/basic/basic_probe_startstate.py

# --- bootlogo-acceptance: the logo is shown at power-on and not after a jump to $0000, and the second screen page is left as the
# references leave it, against their recorded answers.
bootlogo-acceptance: machines
	python3 -u evidence/bootvram_probe.py --check

# --- dgetverb-acceptance: the word that tells the disk ROM's GET / PUT handler which of the two it is, and that both do their work ---
dgetverb-acceptance: machines $(DISK_EMPTY_DSK)
	python3 -u evidence/dgetverb_probe.py --check

# --- spritereg-acceptance: PUT SPRITE, VDP(n)=, BASE(n)= and SCREEN's sprite size: the error, the registers, the table of addresses and
# the sprite's bytes in video memory, against the VG-8020's and the NMS 8250's recorded answers.
spritereg-acceptance: machines
	python3 -u evidence/spritereg_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU

# --- basicrows-acceptance: short programs whose screen has to be the references'; rows that belong to no larger test.
basicrows-acceptance: machines
	python3 -u evidence/basicrows_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU

# --- answers-acceptance: whole BASIC programs whose printed answers have to be the six originals'.
answers-acceptance: machines
	python3 -u probes/basic/answers.py --check
	python3 -u probes/basic/answers.py --dos2

# --- random-acceptance: BASIC programs made with random numbers; each answer has to be one of an original of the same generation.
random-acceptance: machines $(DOS2_ROM) $(ZEROBAS_DOS_DSK)
	python3 -u probes/programs/random_programs.py --check
	python3 -u probes/programs/random_editing.py --check
	python3 -u probes/programs/random_direct.py --check
	python3 -u probes/programs/random_keys.py --check
	python3 -u probes/programs/random_kanji.py --check
# --- randomdisk-acceptance: the same for programs under MSX-DOS and with damaged disks.
randomdisk-acceptance: machines $(DOS2_ROM) $(ZEROBAS_DOS_DSK)
	python3 -u probes/programs/random_msxdos.py --check
	python3 -u probes/programs/random_msxdosb.py --check
	python3 -u probes/programs/random_msxdosb.py --one --check
	python3 -u probes/programs/random_msxdosb.py --swap --check
	python3 -u probes/programs/random_baddisk.py --check
	python3 -u probes/programs/random_baddos.py --check
	python3 -u probes/programs/random_baddos.py --two --check

# --- openfile-, filename-, saveerr-, blankname-, dos2names-, dskierr-, seqpos-, diskspeed-acceptance: KILL, NAME and COPY of an open file, what a file's name becomes, SAVE that fails (the file is closed again), a name that
# starts with a blank, names under the MSX-DOS 2 kernel, DSKI$ / DSKO$ on a protected, a damaged and no disk, and where the
# disk calls go when the FCB names a record at or past the file's end (and what a record never written holds), and how long Disk BASIC's statements take, against the references' recorded answers.
openfile-acceptance: machines
	python3 -u evidence/openfile_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 evidence/intstack_probe.py --check
	python3 evidence/callints_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/zerolink_probe.py --check
inplf-acceptance: machines
	python3 -u evidence/inplf_probe.py --check zerobas_MSX1_JP_DISK zerobas_MSX2_EU_DISK
filename-acceptance: machines
	python3 -u evidence/filename_probe.py --check zerobas_MSX1_EU zerobas_MSX1_EU_DISK zerobas_MSX2_EU zerobas_MSX2_EU_DISK
saveerr-acceptance: machines
	python3 -u evidence/saveerr_probe.py --check zerobas_MSX1_EU zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
blankname-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/fcbodd_probe.py --check
	python3 -u evidence/blankname_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
	python3 -u evidence/bloadcall_probe.py --check
	python3 -u evidence/stmtcall_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK zerobas_MSX2_EU+zerobas-dos2+zerobas-disk
dos2names-acceptance: machines
	python3 -u evidence/dos2names_probe.py --check zerobas_MSXTR_JP_DISK zerobas_MSX2_EU+zerobas-dos2+zerobas-disk
	python3 -u evidence/dos2nameerr_probe.py --check zerobas_MSXTR_JP_DISK zerobas_MSX2_EU+zerobas-dos2+zerobas-disk
diskspeed-acceptance: machines $(DISK_TEST_DSK)
	python3 -u evidence/diskstmtspeed_probe.py --check
keytrap-acceptance: machines
	python3 -u evidence/keytrap_probe.py --check
	python3 -u evidence/keysdown_probe.py --check
	python3 -u evidence/traporder_probe.py --check
	python3 -u evidence/keystates_probe.py --check
	python3 -u evidence/accentkey_probe.py --check
	python3 -u evidence/kanakey_probe.py --check
	python3 -u evidence/romaji_probe.py --check
	python3 -u evidence/cursorfont_probe.py --check
	python3 -u evidence/keyclick_probe.py --check
	python3 -u evidence/chips_probe.py --check
dskibuf-acceptance: machines
	python3 -u evidence/dskibuf_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
# --- hooksweep-acceptance: which hooks BASIC calls, and in which order, for 1142 typed lines on the four generations; the originals' lists are on record
hooksweep-acceptance: machines
	python3 -u evidence/hooksweep.py --check
dskierr-acceptance: machines
	python3 -u evidence/dskierr_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
# Ignore as the answer to a disk error under MSX-DOS
ignore-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/ignore_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
# file statements while the disk is out of the drive, or with a directory that cannot be read
diskout-acceptance: machines
	python3 -u evidence/diskout_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
seqpos-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/seqpos_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
	python3 -u evidence/unwritten_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
	python3 -u evidence/bdosprot_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/fcbcall_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 evidence/mixedfiles_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/conkeys_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/diskphys_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/drivehook_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/append_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/diskentry_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX1_EU+zerobas-disk zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK

# --- bootset-, bootorder-, hookorder-acceptance: what the start does with the title, the password and the screen the clock chip keeps; a
# cartridge that holds a BASIC program, without and with a disk ROM; and which of H.RUNC and H.STKE a typed line calls. Against the
# references' recorded answers.
bootset-acceptance: machines
	python3 -u evidence/bootset_probe.py --check zerobas_MSX2_EU zerobas_MSX2_EU_DISK
bootorder-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/bootorder_probe.py --check zerobas_MSX1_EU zerobas_MSX1_EU_DISK zerobas_MSX2_EU zerobas_MSX2_EU_DISK
	python3 -u evidence/startfree_probe.py --check
	python3 -u evidence/stkeboot_probe.py --check
hookorder-acceptance: machines
	python3 -u evidence/hookorder_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU

# --- mclread-, playwait-, rawnum-acceptance: how DRAW and PLAY read their strings, what a full queue does to PLAY, and a number that
# stands in a string or behind a word as plain text; against the recorded answers of the VG-8020 and the NMS 8250 -------
mclread-acceptance: machines
	python3 -u evidence/mclread_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/mclread_probe.py --check zerobas_MSX2_EU
playwait-acceptance: machines
	python3 -u evidence/playwait_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/playwait_probe.py --check zerobas_MSX2_EU
rawnum-acceptance: machines
	python3 -u evidence/rawnum_probe.py --check zerobas_MSX1_EU

# --- circcount-acceptance: the eight published cells that CIRCLE counts its dots in, after 126 circles, as the VG-8020 has them -------
circcount-acceptance: machines
	python3 -u evidence/circcount_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/circsum_probe.py --check

# --- circgrp1-acceptance: CIRCLE's radius lines, the last point LINE, DRAW, CIRCLE, PSET and PAINT leave, the default shape, and POINT in every
# mode, on MSX1: 79 lines as the VG-8020 answers -------
circgrp1-acceptance: machines
	python3 -u evidence/circgrp1_probe.py --check zerobas_MSX1_EU

# --- drawstmt2-acceptance: PSET, PRESET, POINT, LINE, PAINT, CIRCLE and DRAW of the MSX2 test machine in SCREEN 4 to 8: the error, every
# changed byte of video memory and the graphics cells after 440 lines, as the NMS 8250, FS-A1WSX and FS-A1GT answer -------
drawstmt2-acceptance: machines
	python3 -u evidence/drawstmt2_probe.py --check zerobas_MSX2_EU

# --- keystmt2-acceptance: CLS, KEY and BEEP of the MSX2 test machine in every screen: the error, every changed byte of video
# memory and the cells after 199 lines, as the NMS 8250, FS-A1WSX and FS-A1GT answer -------
keystmt2-acceptance: machines
	python3 -u evidence/keystmt2_probe.py --check zerobas_MSX2_EU

# --- keylist-acceptance: the characters KEY LIST prints and where the cursor ends, at six widths and with control codes in a
# key's text, as the VG-8020 -------
keylist-acceptance: machines
	python3 -u evidence/keylist_probe.py --check zerobas_MSX1_EU

# --- errbeep-acceptance: an error, STOP and a break beep, in front of the message on MSX1 and behind it on MSX2 -------
errbeep-acceptance: machines
	python3 -u evidence/errbeep_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/errbeep_probe.py --check zerobas_MSX2_EU

# --- soundreset-acceptance: BEEP, an error, STOP and a break reset the PSG and PLAY's settings; a trapped error, END, NEW, RUN and
# CLEAR do not, as the VG-8020 -------
soundreset-acceptance: machines
	python3 -u evidence/soundreset_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/soundreset_probe.py --check zerobas_MSX2_EU

# --- frames-acceptance: SAVSTK is the newest FOR or GOSUB frame, and the frames are the references': their token, the
# trap's entry, the line and the place in the text, a zero word at the end -------
frames-acceptance: machines
	python3 -u evidence/frames_probe.py --check $(MACHINE_DISK)

# --- frestack-acceptance: what an expression or a statement has on the stack when FRE(0) runs, against the VG-8020's and the NMS 8250's; what still
# differs is listed in the probe with its value -------
frestack-acceptance: machines
	python3 -u evidence/frestack_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/frestack_probe.py --check zerobas_MSX2_EU

# --- stmtend-acceptance: 135 statements with text behind them: which act first, and the error, as the VG-8020 and the NMS 8250 -------
stmtend-acceptance: machines
	python3 -u evidence/stmtend_probe.py --check zerobas_MSX1_EU

# --- freshline-acceptance: when an error or a break goes to a new line, as the VG-8020 and the NMS 8250 ---
freshline-acceptance: machines
	python3 evidence/freshline_probe.py --check zerobas_MSX1_EU
# --- tapeload-acceptance: CLOAD and CLOAD? at their edges, as the VG-8020 or the NMS 8250 ---
tapeload-acceptance: machines
	python3 -u evidence/tapeload_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/tapesilence_probe.py --check
	python3 -u evidence/typededit_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK
# --- errtext-acceptance: the text of each error code, what a handler at H.ERRP or H.ERRF may change, and when the text screen comes back
errtext-acceptance: machines
	python3 -u evidence/errtext_probe.py --check zerobas_MSX1_EU
	python3 -u evidence/errmode_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP

# --- inputtyped-acceptance: what a typed answer does in INPUT and LINE INPUT, and odd numbers and long items in a file, as on the VG-8020.
.PHONY: inputtyped-acceptance
inputtyped-acceptance: machines
	python3 -u evidence/inputtyped_probe.py --check

# --- tapecells-acceptance: a file on tape keeps its position, its buffer and a byte given back where MS-BASIC does, and
# reads LF, CR and zero bytes as the VG-8020, the CF-3300 and the NMS 8250 do -------
tapecells-acceptance: machines
	python3 -u evidence/tapecells_probe.py --check $(MACHINE_DISK)

# --- devcart-acceptance: a cartridge's DEVICE handler is called as the VG-8020 and the CF-3300 call it, and the
# statements that close open files close them (a cartridge's file shows it) ---
devcart-acceptance: machines
	python3 -u evidence/devcart_probe.py

# --- hreadmain-acceptance: H.READ and H.MAIN around every command that loads a program, as on the VG-8020 (tape) and
# the CF-3300 (disk) ---
hreadmain-acceptance: machines disk/empty720.dsk
	python3 -u evidence/hread_hmain_probe.py

# --- officialcell-acceptance: jobs kept in the OFFICIAL work-area cell (D-OFFICIAL)
# Joost's rule (2026-10-13): an invented RAM cell gives way to the official one
# for the same job. TRCFLG / MAXFIL against the VG-8020; DATPTR reported.
officialcell-acceptance: machines
	python3 -u probes/basic/basic_probe_officialcell.py

# --- instr128-acceptance: INSTR over strings of 128+ characters (D-INSTR128)
# max_start was sign-tested, so every haystack of 128+ read 0; 11 rows against
# the VG-8020 on both machines, incl. a 255-long no-match that must END.
instr128-acceptance: machines
	python3 -u probes/basic/basic_probe_instr128.py

# --- opengrp-acceptance: OPEN "GRP:" -- text on the graphics screen (D-OPENGRP,
# Joost's report). Against the VG-8020 on both machines: the cursor walk, the
# edges, codes 0..255, the CHR$(1) header, SCREEN 3, the comma zone, the
# channel's errors and header, and the dot-by-dot PSET comparison. The font is
# never compared across machines (zerobas draws C-BIOS's).
opengrp-acceptance: machines
	python3 -u probes/basic/basic_probe_opengrp.py

# (sub2-acceptance -- D-SUB2 b's four-island ping by injection and D-P0CB slice A's
# p0cb_selftest, probes/basic/basic_probe_sub2_ping.py / _p0cb.py -- is RETIRED with
# zerobas-sub2 by D-SUB2RETIRE step 2f, 2026-11-04: there is no 3-3 ROM to ping.)

# --- resetboot-acceptance: after a RESET the machine boots into BASIC and BASIC
# works (D-RESETBOOT, Joost's report). RAM survives a reset; a cell that said
# a ROM of ours was there once hung INIT. The VG-8020 is the control; both builds, idle and with a program.
resetboot-acceptance: machines
	python3 -u probes/basic/basic_probe_resetboot.py

# --- listflt-acceptance: LIST / ASCII SAVE spell a float literal as the references
# do (D-LISTFLT, reported by Vampier). 24 literals against the VG-8020, and a
# SAVE ,A / LOAD / LIST / RUN round trip on disk against the CF-3300.
listflt-acceptance: machines
	python3 -u probes/basic/basic_probe_listflt.py

# --- autorun-acceptance: openMSX's tape autorun runs every tape type (D-AUTORUN)
# It waits on H.READ then H.MAIN; zerobas called neither. ASCII, binary and
# tokenised tapes, the VG-8020 as the control, both builds.
autorun-acceptance: machines
	python3 -u probes/basic/basic_probe_autorun.py

# --- bootkey-acceptance: the first key after power-on is taken at once (D-BOOTSCAN)
# C-BIOS leaves the key-scan countdown SCNCNT at $FF; zerobas took its first key
# 2.5 s after the prompt. The VG-8020 row is the control.
bootkey-acceptance: machines
	python3 probes/basic/basic_probe_bootkey.py

# --- putdir-acceptance: a RANDOM file's entry changes at CLOSE, not per PUT ----
# PUT then no CLOSE leaves the on-disk entry at 0 on the CF-3300 (D-LOF §4c);
# ours stamped it at every PUT (D-PUTDIR). Read from the image.
putdir-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_putdir.py

# --- dosbasic-acceptance: A>BASIC reaches disk BASIC, the DOS date with it (D-DOSBASIC) ------
# zerobas had its own banner at $4022, the standard BASENT entry MSX-DOS's BASIC calls.
dosbasic-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_dosbasic.py

# --- strout-acceptance: BDOS $09 STROUT prints, as on the CF-3300 (D-STROUT) ----------
# RES_PRINT ($F1C9) lived below the RAMAD $FF gate, so the C-BIOS target never had it.
strout-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_strout.py

# --- lstout-acceptance: BDOS $05 LSTOUT reaches the printer (D-ENTRYTIERS, 2026-11-08) ---
# disk_probe_lstout_cbios.py boots MSX-DOS on zerobas's machine with an openMSX printer
# logger plugged in, runs LSTOUTX.COM from AUTOEXEC.BAT (5 x BDOS $05) and asserts the
# printer received exactly 'LP!\r\n'. It sat in the reach allowlist as "archived"; the
# entry table (tools/entry_table.py) therefore counted LSTOUT NOT MEASURED. Re-run green
# on 2026-11-08 (evidence/lstout_1108.out@a5bdd1314), now a gate.
lstout-acceptance: machines
	python3 probes/disk/disk_probe_lstout_cbios.py --machine $(MACHINE_DISK)

# --- dosdate-acceptance: DOS dates as the CF-3300 (D-CLOSESTAMP, D-DOSDATE) -----
# FCLOSE re-dating a WRRND-written file, and SDATE moving GDATE and the file stamp.
# In the battery since both landed (2026-10-01).
dosdate-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_dosdate.py

# --- p1dta-acceptance: an MSX-DOS program's RDBLK into a page-1 DTA (D-P1DOS) -----
# Our own .COM reads one record of our own file to $4000 under MSX-DOS; the RAM
# there must hold it on both machines (zerobas wrote into its disk ROM, 2026-10-22).
p1dta-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_p1dta.py

# --- p1multi-acceptance: a 2-sector DSKIO read from page 1 into page 2 (D-ROBOREG) ------
# Our own USR routine reads sectors S, S+1 into $7E00 through DSKIO: the second must be at
# $8000 on both machines. D-DSKFMT carve 16 sent it to the bounce buffer + 512 (2026-11-10).
p1multi-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_p1multi.py

# --- fdcmasked-acceptance: no FDC operation of a disk program starts masked (D-FDCMASKED) --
# A breakpoint at our fdc_di_save reads the CPU's IFF over every `# @DISK` program of
# probes/programs; any IFF 0 fails (hk_ochk / hk_srcfind lost their `ei` until D-FWDWIN:
# 9 masked in L5_files -- the knife, evidence/FM_knife.out@a5bdd1314). Zerobas only: the count
# is of OUR driver's entries.
fdcmasked-acceptance: machines $(DISK_EMPTY_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/disk_probe_fdcmasked.py

# --- seqmix-acceptance: a SEQWRITE file with another file read between (D-SEQMIX) -------
# Through BASIC's $F37D BDOS: FMAKE A, SEQWRITE, an RDBLK / SEQREAD of B, SEQWRITE,
# FCLOSE both, read back. Pinned to the CF-3300's readings (2026-11-14); the bug left
# B's sector in A (RDBLK) or A empty with B's entry overwritten (SEQREAD) -- the knife,
# evidence/SMX_knife.out@a5bdd1314.
seqmix-acceptance: machines disk/empty720.dsk
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/disk_probe_seqmix.py

# --- allocorder-acceptance: a file's next cluster on a FRAGMENTED disk (D-COPYSLOW step 3 S5 / Q4) ---
# The CF-3300 extends a file past its OWN last cluster (KILL B, APPEND C: C 11 -> 12 -> 13, B's freed 10 left
# behind); a first-free-from-2 order gives 11 -> 10. Pinned to the CF's chain (evidence/AE_m5_alloc.out@a5bdd1314).
allocorder-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/allocorder_acceptance.py

# --- station-check: cases that share one openMSX see nothing of each other, and one that goes wrong harms no other ---
.PHONY: station-check
station-check: machines
	python3 probes/lib/station_check.py

# --- msxrun-check: the launcher the tests share types what it is given, waits as long as it should and says what went wrong ---
.PHONY: msxrun-check
msxrun-check: machines
	python3 probes/lib/msxrun_check.py

# --- seqwmode-acceptance: SEQWRITE on an FOPEN'd FCB, at the FCB's record (D-COPYSLOW 2.4b-2 S4) ---
# Through BASIC's $F37D BDOS: the CF-3300 writes with no FMAKE, at EX * 128 + CR, keeping the size for a
# record inside the file. Pinned to its lines (evidence/AE_s4wrmode.out, 2026-11-30).
seqwmode-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/seqwmode_acceptance.py

# --- dosdrvbx-acceptance: DIR B: / DIR A: named at A> on a one-drive machine -- the swap prompts, against the CF-3300 (D-DOSDRVBX) ---
.PHONY: dosdrvbx-acceptance
dosdrvbx-acceptance: machines
	python3 -u probes/disk/disk_probe_dosdrvbx.py
	PASMO="$(PASMO)" python3 evidence/swapkey_probe.py --check

# --- ctlout-acceptance: Ctrl-C / Ctrl-S typed while MSX-DOS prints (`TYPE`), against the CF-3300 (D-CTLOUTPUT) ---
.PHONY: ctlout-acceptance
ctlout-acceptance: machines
	python3 -u probes/disk/disk_probe_ctlout.py

# --- command111-acceptance: the MSX-DOS session suites with COMMAND.COM 1.11 (D-COMMAND111) ---
# MSX-DOS 1.03 with Tim Paterson's COMMAND.COM 1.11, a 360 KB single-sided disk: the version MSX2 machines,
# external drives and zerobas-dos measure against. Microsoft's files: local only, like test.dsk, never in the repo.
# fmtdos formats the boot disk, so it takes the choices this medium is: 1 (1 side) and 3 (1 side, double track).
CMD111_DSK ?= $(HOME)/Documents/msx/msx/disks/msxdos103-cmd111tp.dsk
.PHONY: command111-acceptance
command111-acceptance: machines $(DISK_TEST_DSK)
	@test -f "$(CMD111_DSK)" || { echo "command111-acceptance: no COMMAND 1.11 disk at $(CMD111_DSK) (set CMD111_DSK)"; exit 2; }
	ZEROBAS_DOS_DISK="$(CMD111_DSK)" python3 -u probes/disk/disk_probe_dossession.py "$(CMD111_DSK)"
	ZEROBAS_DOS_DISK="$(CMD111_DSK)" python3 -u probes/disk/disk_probe_ctlout.py
	ZEROBAS_DOS_DISK="$(CMD111_DSK)" python3 -u probes/disk/disk_probe_dosdrvbx.py
	ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/fmtdos_acceptance.py --dos-disk "$(CMD111_DSK)" --choices 1,3

# --- zerobas-dos-acceptance: the MSX-DOS suites on zerobas-dos's boot disk, which holds no Microsoft code (D-DOSCI) ---
# zerobas-dos (https://github.com/andete/zerobas-dos, BSD-2-Clause) is an open-source MSXDOS.SYS and COMMAND.COM.
# build/zerobas-dos-720k.dsk is its release image, fetched and hash-checked against tools/zerobas-dos.pin. The six
# suites (the BDOS exercisers last) boot it on the CF-3300 and on zerobas; their CF-3300 answers on this disk are
# recorded in tests/recorded/, so
# CI runs them with ZEROBAS_RECORDED=replay. The same suites on Microsoft's MSX-DOS stay in tests/local-suites.txt.
# Re-record (CF-3300 needed): ZEROBAS_RECORDED=record make zerobas-dos-acceptance
.PHONY: zerobas-dos-disk zerobas-dos-acceptance
zerobas-dos-disk: $(ZEROBAS_DOS_DSK)
$(ZEROBAS_DOS_DSK): tools/zerobas-dos.pin tools/fetch_zerobas_dos.py
	python3 tools/fetch_zerobas_dos.py $@

# The differences that docs/known-differences.md names: ours against the recording, so that a repair takes its page along
knowndiff-acceptance: machines
	python3 evidence/knowndiff_probe.py --check

# --- msxtr-acceptance: C-BIOS's turbo R calls against the FS-A1GT (docs/turbor), and the machine's start-up ---
msxtr-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 probes/bios/msxtr_acceptance.py --selftest
	python3 probes/bios/msxtr_acceptance.py
	python3 evidence/chgcpuframe_probe.py --check zerobas_MSXTR_JP
	python3 evidence/turbor_calls_probe.py --check zerobas_MSXTR_JP
	python3 evidence/kernelyield_probe.py --check
# --- fmcart-acceptance: our FM music cartridge's registers and SRAM against an FM-PAC's recorded answers; the player in docs/concepts/fm-bios.md ---
fmcart-acceptance: machines
	python3 evidence/fmpac_probe.py check
	python3 evidence/fmexample_probe.py
# --- the keyword list beside the reference of each newer generation, whose answers are recorded: tests/recorded/kwsweep_<generation>.json ---
KWSWEEP_REF_msx2  := Philips_NMS_8250
KWSWEEP_REF_msx2p := Panasonic_FS-A1WSX
KWSWEEP_REF_msxtr := Panasonic_FS-A1GT
KWSWEEP_ZB_msx2   := zerobas_MSX2_EU_DISK
KWSWEEP_ZB_msx2p  := zerobas_MSX2P_JP_DISK
KWSWEEP_ZB_msxtr  := zerobas_MSXTR_JP_DISK
kwsweep-msx2-acceptance kwsweep-msx2p-acceptance kwsweep-msxtr-acceptance: kwsweep-%-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_RECORDED_SUITE=kwsweep_$* python3 probes/basic/basic_probe_kwsweep.py --machine $(KWSWEEP_REF_$*) \
	        --disk-machine $(KWSWEEP_REF_$*) --zb-machine $(KWSWEEP_ZB_$*)
# --- the 52 programs of probes/programs beside the same machines, on the machines of every country ---
PROGRAMS_REF_msx1   := National_CF-3300
PROGRAMS_ZB_msx1    := zerobas_MSX1_JP_DISK
PROGRAMS_ALSO_msx1  := zerobas_MSX1_DISK,zerobas_MSX1_BR_DISK Philips_NMS_8250
PROGRAMS_ALSO_msx2  := zerobas_MSX2_DISK,zerobas_MSX2_BR_DISK,zerobas_MSX2_JP_DISK Sony_HB-F1XD
PROGRAMS_ALSO_msx2p := zerobas_MSX2P_DISK,zerobas_MSX2P_EU_DISK,zerobas_MSX2P_BR_DISK Philips_NMS_8250
PROGRAMS_ALSO_msxtr := zerobas_MSXTR_DISK,zerobas_MSXTR_EU_DISK,zerobas_MSXTR_BR_DISK Philips_NMS_8250
programs-msx1-acceptance programs-msx2-acceptance programs-msx2p-acceptance programs-msxtr-acceptance: programs-%-acceptance: machines $(DISK_EMPTY_DSK)
	ZEROBAS_RECORDED_SUITE=programs_$* python3 -u probes/programs/run_programs.py --pair $(or $(PROGRAMS_REF_$*),$(KWSWEEP_REF_$*)) $(or $(PROGRAMS_ZB_$*),$(KWSWEEP_ZB_$*)) --also $(PROGRAMS_ALSO_$*)
# --- country-acceptance: what the country of a machine changes in BASIC, on all sixteen main ROMs, with and without a drive ---
country-acceptance: machines
	python3 evidence/country_probe.py --check
# --- trcall-acceptance: the turbo R's CALL PAUSE, PCMPLAY and PCMREC against the FS-A1GT's answers, the processor BASIC runs on, the ROM of CALL KANJI, its text screen and its statements for strings against the FS-A1WSX's answers ---
trcall-acceptance: machines
	python3 evidence/trcall_probe.py --check zerobas_MSXTR_JP_DISK
	python3 evidence/trbasiccpu.py --check zerobas_MSXTR_JP zerobas_MSXTR_JP_DISK
	python3 evidence/kanjidrv_probe.py --check zerobas_MSX2P_JP zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP zerobas_MSXTR_JP_DISK
	python3 evidence/kanjistr_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/kanjitext_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX2P_EU_DISK zerobas_MSXTR_BR
	python3 evidence/kanjikana_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/kanjiplace_probe.py
# --- fmmusic-acceptance: FM music in BASIC: the answers of its statements and what the chip is told, beside the recorded FS-A1WSX and NMS 8250 ---
.PHONY: fmmusic-acceptance
fmmusic-acceptance: machines
	python3 evidence/fmstmt_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX1_EU+zerobas-music zerobas_MSX2_EU+zerobas-music
	python3 evidence/fmsound_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX1_EU+zerobas-music zerobas_MSX2_EU+zerobas-music
# --- speedrest-acceptance: thirty statements timed on the four generations, each beside a real machine; ours may not be slower ---
speedrest-acceptance: machines
	python3 evidence/speedrest_probe.py
# --- cartentry-acceptance: what a cartridge gets from BASIC: the registers of its CALL statement and of USR, H.DIRD, IMULT ($3193), IDIV ($31E6); an extension's CMD, IPL, SET and ATTR$ ---
cartentry-acceptance: machines
	python3 evidence/enasltsub_probe.py --check zerobas_MSX1_EU_DISK+slotexpander zerobas_MSX2_EU_DISK+slotexpander zerobas_MSX2P_JP_DISK+slotexpander zerobas_MSXTR_JP_DISK
	python3 evidence/cartentry_probe.py --check
	python3 evidence/cartentry2_probe.py --check
	python3 evidence/crunchentry_probe.py --check
	python3 evidence/arrbracket_probe.py --check
	python3 evidence/initcells_probe.py --check
	python3 evidence/cartscan_probe.py --check
	python3 evidence/runclayout_probe.py --check
	python3 evidence/cartrunc_probe.py --check
	python3 evidence/handoverline_probe.py --check
	python3 evidence/startentry_probe.py --check
	python3 evidence/nlonly_probe.py --check
	python3 evidence/closeorder_probe.py --check
	python3 evidence/lsetown_probe.py --check
	python3 evidence/stkerestart_probe.py --check
	python3 evidence/initstack_probe.py --check
	python3 evidence/callregs_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/imult_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/idiv_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/idiv_probe.py --mod --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/dblentry_probe.py --check
	python3 evidence/dbldiv_probe.py --check
	python3 -u evidence/newsttcall_probe.py --check
	python3 evidence/savstk_probe.py --check
	python3 evidence/frcint_probe.py --check
	python3 evidence/chrgtrnum_probe.py --check
	python3 evidence/hookadd_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/hookregs_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 evidence/usrcall_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP
# --- ramdisk-acceptance: the RAM disk of the MSX2 and up, and names on a device in the disk's statements, against the recorded answers ---
.PHONY: ramdisk-acceptance
ramdisk-acceptance: machines
	python3 evidence/ramdiskplace_probe.py --check zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX2_EU_DISK
	python3 evidence/diskdevname_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK
# --- fardrive-acceptance: a second disk interface behind the disk ROM: C: and D:, against the recorded VG-8020 with an NMS 1200 --
.PHONY: fardrive-acceptance
fardrive-acceptance: machines
	PASMO=$(PASMO) python3 probes/disk/fardrive_acceptance.py
# --- laterdrive-acceptance: the disk ROM as the second disk interface, against a recorded VG-8020 with two makers' interfaces ---
.PHONY: laterdrive-acceptance
laterdrive-acceptance: machines
	python3 probes/disk/laterdrive_acceptance.py
# --- twodrives-acceptance: the disk ROM with two real drives and with one, its driver's cells, and a write error on the drive not in use, against the recorded FS-5500F2, FS-5500F1, NMS 8255 and CF-3300 ---
.PHONY: twodrives-acceptance
twodrives-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 probes/disk/twodrives_acceptance.py
	python3 evidence/heldsector_probe.py --check
	python3 evidence/fatwaits_probe.py --check
	python3 evidence/killmany_probe.py --check
# --- pad-acceptance: GTPAD with a scripted pen in an openMSX replay: no window, no mouse ---
pad-acceptance: machines
	python3 probes/bios/pad_replay.py
# --- these suites boot MSX-DOS from zerobas-dos's disk, on which the original machines' answers are recorded ---
DOS_SUITES := wrblkalt-acceptance dosdate-acceptance strout-acceptance lstout-acceptance \
              dosbasic-acceptance p1dta-acceptance p1vec-acceptance bootenv-acceptance \
              callsystem-acceptance diskguard-acceptance verifyread-acceptance dosctl-acceptance \
              dosmode-acceptance dosdrvbx-acceptance dosall-acceptance diskbasic-dos-acceptance
$(DOS_SUITES): $(ZEROBAS_DOS_DSK)
$(DOS_SUITES): export ZEROBAS_DOS_DISK := $(abspath $(ZEROBAS_DOS_DSK))
zerobas-dos-acceptance: machines $(ZEROBAS_DOS_DSK) $(DISK_TEST_DSK)
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) python3 -u probes/disk/disk_probe_dossession.py
	python3 -u evidence/dosbasic_name_probe.py --check $(ZEROBAS_DOS_DSK) zerobas_MSX1_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK zerobas_MSX1_DISK+zerobas-disk zerobas_MSX1_DISK+claim
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) python3 -u probes/disk/disk_probe_bufinctl.py
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) python3 -u probes/disk/disk_probe_ctlout.py
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/fmtdos_acceptance.py
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) python3 -u probes/disk/dskfmt_acceptance.py
	ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) ZEROBAS_OURS_MACHINE=$(MACHINE_DISK) ZEROBAS_RECORDED_SUITE=zerobas-dos-bdos python3 -u probes/disk/disk_bdos_acceptance.py

# --- biosvdp-acceptance: the VDP's own R0..R7 after the BIOS mode / screen entries (D-BIOSCONTRACT2) ---
# biosregs / biosmode compared only the RAM shadows; this reads the chip (openMSX `vdpreg`).
biosvdp-acceptance: machines
	python3 -u probes/basic/basic_probe_biosvdp.py

# --- biosq-acceptance: LFTQ / PUTQ / GETVCP / GETVC2 out of the idle state (D-BIOSCONTRACT2 gap 8) ---
biosq-acceptance: machines
	python3 -u probes/basic/basic_probe_biosq.py

# --- biosclr-acceptance: the VRAM INITXT / INIT32 / INIGRP / INIMLT and CLS leave (D-INITKEYS) ---
biosclr-acceptance: machines
	python3 -u probes/basic/basic_probe_biosclr.py

# --- grphed-acceptance: GRPHED ($FCA6) after the screen entries (D-GRPHEDCLS) ---
# the text-mode clear ends a pending CNVCHR graphic header on the VG-8020; nothing else does.
grphed-acceptance: machines
	python3 -u probes/basic/basic_probe_grphed.py

# --- casbaud-acceptance: the active cassette set after SCREEN ,,,n / CSAVE ,n (D-CASBAUD) ---
# The VG-8020 copies the whole 5-byte CS120 / CS240 set into $F406; zerobas ignored SCREEN's
# fourth argument and set CSAVE's LOW word alone (the knife: evidence/CB_knife.out@a5bdd1314).
casbaud-acceptance: machines
	python3 -u probes/basic/basic_probe_casbaud.py

# --- biosflags-acceptance: BIOS entries whose published OUTPUT is a flag (D-SCALXYF) ------
# DCOMPR / CHRGTR / GETYPR / CHSNS / BREAKX / LPTSTT / SCALXY, F masked to the documented
# bits, VG-8020 against zerobas (biosregs compares A / BC / DE / HL only).
biosflags-acceptance: machines
	python3 probes/basic/basic_probe_biosflags.py
	python3 -u probes/bios/biosl_run.py probes/bios/spec/xisflhk.asm --row both

# --- biosmode-acceptance: the screen-mode BIOS entries' WORK-AREA answer (D-GRPBASE) -------
# INITXT .. INIMLT, SETTXT .. SETMLT, CHGMOD 0..3: what each call changes in $F3B0..$F3E6,
# NAMBAS..ATRBAS, SCRMOD / OLDSCR, VG-8020 against zerobas (state already apart is listed).
biosmode-acceptance: machines
	python3 probes/basic/basic_probe_biosmode.py

# --- biostext-acceptance: the text-output BIOS entries' WORK-AREA answer (D-ENTRYTIERS) ----
# CHPUT (a character + six control codes), POSIT, CLS, ERAFNK, DSPFNK, KILBUF: what each call
# changes in the screen block, the key-buffer pointers and LINTTB (as zero / non-zero).
biostext-acceptance: machines
	python3 probes/basic/basic_probe_biostext.py

# --- clmlst-acceptance: CLMLST / CLIKSW as BASIC keeps them (D-CLMLST) -----------------
clmlst-acceptance: machines
	python3 probes/basic/basic_probe_clmlst.py

# --- biosvram-acceptance: BIOS entries that answer in VRAM (D-ENTRYTIERS step 3) ---------
# FILVRM / WRTVRM / LDIRVM / LDIRMV / CLRSPR / CHGCLR, the windows read back with our own
# port code, VG-8020 against zerobas.
biosvram-acceptance: machines
	python3 probes/basic/basic_probe_biosvram.py

# --- initio-acceptance: INITIO ($003B) called directly, its PSG / port $AA (D-INITIO) --------
# Both references write PSG 15 := $CF and 11 := $0B; GICINI ($0090) is the control.
initio-acceptance: machines
	python3 probes/basic/basic_probe_initio.py

# --- tapebios-acceptance: the six cassette BIOS entries called DIRECTLY (D-TAPEBIOS) ------
# TAPION / TAPIN / TAPIOF / TAPOON / TAPOUT / TAPOOF from our own machine code, the VG-8020
# against zerobas: a write decoded from the recording, a read of the VG-8020's recording,
# a .cas of our own read at openMSX's 3744 baud (the reference's fastest), and Ctrl-STOP
# during TAPION / TAPIN / TAPOUT (Cy, INTFLG, the key still down on return).
tapebios-acceptance: machines
	python3 probes/tape/bios_probe_tapdiff.py

# --- tapewave-acceptance: what CSAVE puts on the tape: the silences around a block and the tones, at 1200 and 2400 baud ---
tapewave-acceptance: machines
	python3 -u evidence/tapewave_probe.py --check

# --- tapecycle-acceptance: each half of a byte on the tape, and where the time between two bytes goes ---
tapecycle-acceptance: machines
	python3 -u evidence/tapecycle_probe.py --check

# --- tapeswap-acceptance: tapes that ours writes load on two originals, and on ours, at 1200 and 2400 baud ---
tapeswap-acceptance: machines
	python3 -u evidence/tapeswap_probe.py

# --- tapegap-acceptance: TAPIN across a silence or a long leader in the middle of the bytes ---
tapegap-acceptance: machines
	python3 -u evidence/tapegap_probe.py --check

# --- tapestart-acceptance: the registers of a BLOAD ,R from tape, the prompt after CLOAD in SCREEN 2, RUN "CAS:" with a file open ---
tapestart-acceptance: machines
	python3 -u evidence/tapestart_probe.py --check

# --- goneword-acceptance: H.GONE: which statements call it, and the word in the A it returns ---
goneword-acceptance: machines
	python3 -u evidence/goneword_probe.py --check

# --- devhook-acceptance: H.GEND (files on GRP:, CRT:, LPT:) and H.SCNE (RENUM): the calls, and an extension that takes them ---
devhook-acceptance: machines
	python3 -u evidence/devhook_probe.py --check zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP

# --- tapestop-acceptance: CTRL+STOP at 13 moments of a tape: in the silences, the leaders and the data ---
tapestop-acceptance: machines
	python3 -u evidence/tapestop_probe.py --check

# --- drvinf-acceptance: DRVINF ($FB21 / $FB22) as Disk BASIC reads it (D-DRVCOUNT) -------
# The drive count must be the CF-3300's: main's DISKSLOT_OK `inc` made it 3 (2026-11-13).
drvinf-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_drvinf.py

# --- p1vec-acceptance: a DOS program's page 1, and the page-0 slot entries (D-TPAP1) ----
# Our own .COM stores into page 1 and calls RDSLT / WRSLT / CALSLT / CALLF / ENASLT from
# the TPA; every answer must equal the CF-3300's (zerobas ran the TPA with the disk ROM
# in page 1 and died in CALLF, 2026-10-23).
p1vec-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_p1vec.py

# --- bootenv-acceptance: what a boot code gets at step 7, before MSXDOS.SYS (D-BOOTREGS) ---
# Our own boot sector records DE / HL at the step-7 call and CALLFs a page-0 target with
# slot $80 and $00; every answer must equal the CF-3300's (frayd1.dsk relies on both).
bootenv-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_bootenv.py

# --- savedate-acceptance: disk BASIC stamps the directory as the CF-3300 (D-WRBLKSEEK (b))
# Joost 2026-10-01 "Stamp as 3300": SAVE, SAVE ,A and OPEN FOR OUTPUT each stamp
# date 0821h (1984-01-01), time 0, at the same directory index as the CF-3300.
savedate-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_savedate.py

# --- diskfull-acceptance: a full disk is Disk full (ERR 66), as the CF-3300 (D-DISKFULL)
# CLOSE (the channel stays open, a second CLOSE frees it), SAVE and PRINT#, each
# on a fresh test720 copy with every free cluster marked used. PRINT# HUNG
# before the fix; the verdict is a summary line, so a hang fails by the window.
# PRINT#'s I is pinned at 12 on both sides: the CF-3300 fails at its first 256 B
# record write and ours writes the 256 B record too.
diskfull-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_diskfull.py

# --- asavechan-acceptance: a disk write beside an open OUTPUT channel (D-ASAVECHAN)
# SAVE ,A / BSAVE / SAVE between two PRINT#1s: P1.TXT must come back whole, as on the
# CF-3300. Main's SAVE ,A and the BSAVE tenant used to stream through the live
# channel's engine globals and silently emptied it.
asavechan-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_asavechan.py

# --- nohash-acceptance: the optional `#` of a file number (D-INPUTDNOHASH) ------
# INPUT$(n,1), INPUT$(n, #1), CLOSE 1, FIELD/GET/PUT 1, OPEN ... AS 1 (+ AS 1+1,
# AS 12 -> 52, AS 1 LEN=8): each against the CF-3300. `AS 1` stores the 1 as an
# ASCII digit, so its rows also gate the evaluator's ASCII-number arm (D-ASCIINUM).
nohash-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_nohash.py

# --- dout-acceptance: a disk file open FOR OUTPUT is disk.rom's (S10.B) ---------
# LOF/LOC across 256 B records, two OUTPUT channels alternating, OUTPUT beside
# APPEND and beside INPUT, OPEN/KILL/NAME of an open file (54/64/64), an empty
# file, exactly 256 B, truncation: each against the CF-3300.
dout-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_dout.py

# --- asavedev-acceptance: SAVE ,A's file is disk.rom's (S10 increment 3) -------
# SAVE"Q.BAS",A read back from the image, every byte against the CF-3300: a
# one-line program, ~2 KB over two clusters, and the save after a PRINT# to a
# CRT: channel (D-ASAVEDEV: the listing went to the screen, Q.BAS 0 B).
asavedev-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_asavedev.py

# --- savetail-acceptance: SAVE's bad option tail is a trappable 2 (D-SAVETAIL) --
# `SAVE "X.BAS",B` / `,A,1` (CF-3300) and `SAVE "CAS:X",B` / `,A,1` (VG-8020)
# read `2 in 30` under ON ERROR; ours aborted with `load error`. Plus the
# `,A` control (a SAVE inside a program returns to the prompt on both).
savetail-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_savetail.py

# --- loadtail-acceptance: LOAD / RUN's bad option tail is a trappable 2 (D-LOADTAIL)
# `LOAD "X.BAS",Q` / `,S` / `RUN "A",5` (CF-3300) and `LOAD "CAS:X",Q` /
# `RUN "CAS:X",5` (VG-8020) read `2 in 30` under ON ERROR; ours printed `load
# error` and ran on (and took `,S` as an option). Plus the `,R` 53 control.
loadtail-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_loadtail.py

# --- inputdn-acceptance: INPUT$'s count outside 1..255 is 5, at the read (D-INPUTDN)
# INPUT$(0) / (256) / (-1) on the console, (0,#1) / (256,#1) on an OPEN channel
# (CF-3300) and INPUT$(0) on the diskless VG-8020 read `5 in 30`; a CLOSED
# channel is 59 first, and INPUT$(2,#1) reads `AB` -- the two controls.
inputdn-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_inputdn.py

# --- bloadofs-acceptance: BLOAD's `,offset` (D-BLOADOFS) -----------------------
# A RAM load relocated by &H1000, `,R,&H1000` running the relocated exec, a 16-bit
# wrap, `,S,&H100` into VRAM, a decimal 61440 (an ADDRESS, not an int16), 70000
# (6), "A" (13), a missing file with a string offset (13: parsed first), `,Q`=0.
bloadofs-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_bloadofs.py

# --- nodiskopen-acceptance: a diskless OPEN is the cassette's (D-NODISKOPEN) -----
# On the VG-8020 with no disk a device-less name opens the cassette (a second
# cassette OPEN beside it is 52, as for "CAS:"), a drive name is 56, and the
# cassette refuses RANDOM and APPEND with 56 -- the last two on the CF-3300 too.
nodiskopen-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/basic/basic_probe_nodiskopen.py

# --- bsavevar-acceptance: BSAVE's exec is an expression (D-BSAVEVAR) -----------
# A variable exec (`,Q`) is its value on the CF-3300 and, to tape, on the
# diskless VG-8020; `,SX` is 2 -- an S there is always the VRAM flag -- and
# creates nothing; a literal exec is the control.
bsavevar-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_bsavevar.py

# --- tapetail-acceptance: the cassette save verbs' bad tails (D-TAPETAIL) ------
# On the diskless VG-8020: `SAVE "CAS:X" Q` 2, `CSAVE "X",3` 5, `CSAVE "X",1,2` 2;
# a tape BSAVE's 4th argument is the exec VARIABLE even when it is S (S=70000 is
# 6 on the VG-8020 and the CF-3300); a disk BSAVE's exec is typed (70000 6, "A"
# 13, the file not created). Ours printed `load error` for the tape ones.
tapetail-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/basic/basic_probe_tapetail.py

# --- nodiskverbs-acceptance: the file verbs on the diskless target (D-NODISKVERBS)
# VG-8020 with no disk: `SAVE "X"` / `SAVE "CAS:X"` save to tape and END the run,
# `BSAVE "X",..` saves; LOAD / MERGE / BLOAD / RUN / SAVE / BSAVE of `"A:X"` are 56;
# `KILL "A:X"` 5. Ours printed `load error` / 5 and ran on after a tape SAVE.
nodiskverbs-acceptance: machines
	python3 probes/basic/basic_probe_nodiskverbs.py

# --- jumpaddr-acceptance: a taken jump's line number becomes an address (D-LINEPTR) ---
.PHONY: jumpaddr-acceptance
jumpaddr-acceptance: machines
	python3 -u probes/basic/basic_probe_jumpaddr.py

# --- readref-acceptance: a READ string points at the program text (D-READREF) ---
# 9 x 40-char DATA rows READ into A$() / a scalar leave FRE("") at 200 (ours ran
# out of string space); MID$ copies such a string out before writing (the program
# is untouched, LIST shows it); its copy-out's no-room is 14 on the MID$ line;
# LSET/RSET on one are 5; an edit clears the variables. VG-8020, diskless.
readref-acceptance: machines
	python3 probes/basic/basic_probe_readref.py

# --- litref-acceptance: a program literal points at the program text (D-LITREF)
# 9 x 40-char literals into A$() / one into a scalar / A$=B$ with B$ READ from
# DATA leave FRE("") at 200; a DIRECT-mode literal and a computed string are still
# copied (197); MID$ on a literal-assigned string leaves the program line alone.
litref-acceptance: machines
	python3 probes/basic/basic_probe_litref.py

# --- clearhigh-acceptance: a CLEAR into the disk ROM's own memory: FRE(0) as on the originals, disk statements refused until a lower CLEAR --
.PHONY: clearhigh-acceptance
clearhigh-acceptance: machines
	python3 -u evidence/clearhigh_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSXTR_JP_DISK

# --- dosclock-acceptance: the time, the date and the free space asked from an MSX-DOS program, on machines with a clock chip ------
.PHONY: dosclock-acceptance
dosclock-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/dosclock_probe.py --check zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/clockset_probe.py --check zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK zerobas_MSX2_EU+zerobas-dos2+zerobas-disk

# --- kanjiprint-acceptance: what a printer gets in the kanji mode, from BASIC, LPTOUT and MSX-DOS, as from the four Panasonics --------
.PHONY: kanjiprint-acceptance
kanjiprint-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/kanjiprint_probe.py --check zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK

# --- kanjitype-acceptance: kana become kanji: the interface to the dictionary, letters to kana, every key of the input line, and the line while programs run
.PHONY: kanjitype-acceptance
kanjitype-acceptance: machines
	python3 -u evidence/msxje_probe.py --check zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK
	python3 -u evidence/kanjiroma_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 -u evidence/kanjiline_probe.py --check zerobas_MSX2P_JP zerobas_MSXTR_JP
	python3 -u evidence/kanjikeys_probe.py --check zerobas_MSXTR_JP

# --- kanjigraph-acceptance: PRINT on the graphics screens in the kanji mode, as on the FS-A1WSX, FS-A1FX and FS-A1GT ----------------
.PHONY: kanjigraph-acceptance
kanjigraph-acceptance: machines
	python3 -u evidence/kanjigraph_probe.py --check zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK

# --- dosmem-acceptance: memory reserved under BASIC (CALL KANJI, CALL MUSIC, a program's) stays whole in MSX-DOS --------------------
.PHONY: dosmem-acceptance
dosmem-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/dosmem_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK
# --- page1dta-acceptance: BDOS calls whose buffer lies in or across page 1, where the disk ROM is ----------------------------------
.PHONY: page1dta-acceptance
page1dta-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/page1dta_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK
# --- twodrivefiles-acceptance: files open on A: and B: at the same time: each GET from its own disk ------------------------------
.PHONY: twodrivefiles-acceptance
twodrivefiles-acceptance: machines
	python3 -u evidence/twodrivefiles_probe.py --check zerobas_MSX1_EU+zerobas-disk-2drives zerobas_MSX2_EU+zerobas-disk-2drives
# --- dosstandin-acceptance: an own program in the place of MSXDOS.SYS is started once, whatever it calls first ----------------------
.PHONY: dosstandin-acceptance
dosstandin-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/dosstandin_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK

# --- intnest-acceptance: a boot-sector program that lets interrupts in inside its timer hook ----------------------------------------
.PHONY: intnest-acceptance
intnest-acceptance: machines
	python3 -u evidence/intnest_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK

# --- page0basic-acceptance: the slot routines in page 0's RAM, used from BASIC -----------------------------------------------------
.PHONY: page0basic-acceptance
page0basic-acceptance: machines
	python3 -u evidence/page0basic_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK

# --- textload-acceptance: LOAD of a text program of every length around a record's edge, with and without a Ctrl-Z ---------------
.PHONY: textload-acceptance
textload-acceptance: machines
	python3 -u evidence/textload_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK

# --- subslot-acceptance: a program's value in the subslot register stays after the disk statements; page 0 has the RAM's subslot --
.PHONY: subslot-acceptance
subslot-acceptance: machines
	python3 -u evidence/subslot_probe.py --check zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSXTR_JP_DISK@2 zerobas_MSX2_EU+zerobas-dos2+zerobas-disk

# --- sharedslot-acceptance: MSX-DOS and Disk BASIC where the BIOS and the RAM are in one expanded slot ---
.PHONY: sharedslot-acceptance
sharedslot-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u probes/disk/sharedslot_probe.py
	python3 -u evidence/slot0calls_probe.py --check

# --- ctrltop-acceptance: CTRL held at the start, kept from MSX-DOS to BASIC and back; MSX-DOS's memory under the reserved top --
.PHONY: ctrltop-acceptance
ctrltop-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/ctrltop_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK zerobas_MSX2P_JP_DISK

# --- dateorder-acceptance: the date question at start-up, in the machine's order, and what 98 typed dates give --
.PHONY: dateorder-acceptance
dateorder-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/dateorder_probe.py --check
	python3 -u evidence/dosdateorder_probe.py --check

# --- startbeep-acceptance: the beep of a machine with a disk ROM as it starts, just after CTRL and SHIFT were looked at --
.PHONY: startbeep-acceptance
startbeep-acceptance: machines $(ZEROBAS_DOS_DSK)
	python3 -u evidence/startbeep_probe.py --check
	python3 evidence/shiftstart_probe.py --check
	python3 evidence/getspa_probe.py --check
	python3 evidence/modeframe_probe.py --check
	python3 evidence/oddcall_probe.py --check
	python3 evidence/bootcall_probe.py --check
	python3 evidence/initmoment_probe.py --check
	python3 evidence/screentime_probe.py --check
	python3 evidence/calsltflags_probe.py --check
	python3 evidence/bioscome_probe.py --check

# --- beeplength-acceptance: BEEP's four sounds last as long as on the FS-A1GT, with the Z80 and with the R800 --
.PHONY: beeplength-acceptance
beeplength-acceptance: machines
	python3 -u evidence/beeplength_probe.py --check

# --- clearclose-acceptance: an accepted CLEAR closes every file (D-CLEARCLOSE) --
# CLEAR 500 / bare CLEAR / CLEAR 200,&HE000 -> the next PRINT# is 59 and the file
# holds what was written plus its Ctrl-Z; a REJECTED CLEAR (ERR 5 / 7) leaves it
# open; a PARKED second channel closes whole. Each against the CF-3300.
clearclose-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_clearclose.py

# --- wrblkalt-acceptance: two FCBs, RS = 1, alternating WRBLK (D-WRBLKRS) ------
# The BDOSX RAM gate is BLIND to disk writes; this reads the persisted artifact.
# Our WRBLK positioned as if every record were 128 B, so RS = 1 -- MSX-DOS1's
# block-I/O idiom and step 10's channel shape -- built a 32-cluster chain for
# 256 B. Both files must come out byte-exact on ours AND the CF-3300.
# --read adds the READ side (D-RDBLKMULTI): both files reopened and read in turn
# with RS = 1 RDBLK, copied onto OUT.BIN -- ours read the last-FOUND file.
# --rnd adds RDRND (D-RDRNDMULTI), the same defect: record 2k of each, alternately.
# --seek adds a 32 KB file read whole in 256 B RDBLKs (D-RDBLKSEEK): 0 wrong blocks
# on both, and ours within T2's 10x of the CF-3300 (it was 147x, now ~3x), plus
# the FCB dumps compared byte for byte outside the named open set.
# --wseek adds a 32 KB file WRITTEN in 256 B WRBLKs (D-WRBLKSEEK): byte-exact on
# both, ours within 10x (it was 59x, now ~9x), its FCB compared outside the named set.
# --end 600: ours takes ~390 emulated s for the five phases, plus boot.
wrblkalt-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_wrblk_alt.py --read --rnd --seek --wseek --end 600

# --- wprotect-acceptance: disk WRITE errors reach BASIC (D-WPROTECT, D-SAVEOPEN) --
# 🔴 zerobas reported NO disk write error at all until 2026-09-28: the driver's
# `cp 0` cleared the carry on every failed write, so a write-protected disk
# answered OK where the CF-3300 raises 68 -- and SAVE with a file open wrote
# nothing and answered OK (its selector was overwritten by the gate's flush).
# kwsweep cannot hold these rows: it runs on ONE writable image, and write
# protect needs a read-only one per case. The probe makes a private read-only copy.
wprotect-acceptance: machines $(DISK_TEST_DSK)
	python3 -u probes/basic/basic_probe_wprotect.py

castail-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_castail.py --gate \
	        --sides $(if $(SIDES),'$(SIDES)',vg8020,cf3300,zb) \
	        $(if $(ONLY),--only '$(ONLY)',) \
	        --repeat $(if $(REPEAT),$(REPEAT),1)

# --- FILE-CHANNEL COST characterization (docs/archive/chancost-cf3300-characterization.md)
#
# What one open channel costs on a real disk-capable MSX1, measured out of the same
# FRE(0) pool programs live in. Oracle-dependent: needs your CF-3300 reference ROMs.
#
# ⚠️ This probe does NOT use omsx_repl, on purpose. omsx_repl scrapes the SCREEN 0
# name table ($0000/40col) and CF-3300 Disk BASIC boots to SCREEN 1 ($1800/32col) --
# that mismatch, not the machine, is why an earlier attempt read `<none>` on every
# row. This probe MEASURES scrmod out of RAM and picks the name table from it.
#
# ⚠️ FRE(0) is impure (counts down to SP, +6 per nesting level), so every row asks
# the byte-identical `PRINT FRE(0)` at identical depth. Boot-per-case both sides.
#
# ⚠️ EVERY ROW IS ECHO-GUARDED (docs/archive/chancost-cf3300-characterization.md §0.1). A
# typed line that is not on screen returns MANGLED, which is fatal and which
# SUPPRESSES the derived slope/ceiling/headline. A mangled line earns a
# COMPLETELY REAL `Syntax error` -- which is what `ctl_syntax` EXPECTS, so this
# probe's own harness control fails toward "pass" without the guard.
# `--line-delay` (default 4.5) exists so the guard can be shown to CUT: at 3.1 the
# CF-3300 turns `PRINT LOF(1)` into `RIT OF1)`, on BOTH machines at once.
chancost-characterize: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) \
	  python3 probes/disk/diskbasic_probe_chancost.py \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(SIDE),--side $(SIDE),) \
	        $(if $(V),-v,)

# --- LOF(#n) SIZE-FIELD characterization + gate (D-LOF) -----------------------
# docs/archive/spec-basic-lof-size-field.md, docs/archive/lof-cf3300-characterization.md.
#
# What LOF reports for EVERY way a channel can be opened -- INPUT / OUTPUT /
# APPEND / RANDOM, on an existing file and on a missing one -- because the filed
# TODO row walked ONE of those paths and three of them were broken. Oracle-
# dependent: needs your CF-3300 reference ROMs.
#
# TWO INSTRUMENTS: the LOF reading off the screen, and the on-disk FAT12
# DIRECTORY of the machine's own scratch image. Only the second could separate
# "the size field is zeroed at OPEN" from "LOF computes from the directory" --
# the reference prints 256 after a RANDOM PUT while its directory still holds 0.
#
# ⚠️ TYPED LINES GET MANGLED HERE and a mangled line earns a completely REAL
# `Syntax error`. At chancost's 4.5 s cadence the CF-3300 dropped whole chunks
# after any disk-busy line; at 9.0 zerobas doubled the first character instead.
# The cadence is 14.0 s AND every row is echo-guarded: a typed line that is not
# on screen returns MANGLED, which is fatal with or without --gate (two mangled
# sides would otherwise compare equal and print `agree`).
lof-characterize: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) \
	  python3 probes/disk/diskbasic_probe_lof.py \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(SIDE),--side $(SIDE),) \
	        $(if $(V),-v,)

# `lof-acceptance` adds --gate: oracle drift on the reference column, or any
# divergence not in the probe's KNOWN_DIVERGE allowlist, fails the run.
lof-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) \
	  python3 probes/disk/diskbasic_probe_lof.py --gate \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(V),-v,)

# --- LOC(#n): record number on a RANDOM channel, file size on a sequential one,
# PER CHANNEL (D-LOC). The rows are D-LOCSEM's CF-3300 measurements plus the
# two-channel row the shape exists for. Each row mounts its own fixture copy.
loc-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/diskbasic_probe_loc.py

# --- D-DSKIO: DSKI$ / DSKO$ direct sector access (docs/archive/spec-basic-dskio.md) ----
dskio-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/diskbasic_probe_dskio.py

# --- D-COPY: COPY "src" TO "dst" (docs/archive/spec-basic-copy.md) ------------------------
copy-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/diskbasic_probe_copy.py

# --- diskascii-acceptance: MERGE + ASCII LOAD + ASCII SAVE, the three verbs the
# --- battery could not see (docs/archive/disk/disk-code-home.md §6) -----
# 🔴 WHY THIS EXISTS. `diskbasic-acceptance` says 34/34 and has NO `MERGE` row --
# nor one for ASCII `LOAD` or `SAVE",A"`. The three probes that do cover them sat
# in NO make target at all, excused in tools/probe-reach-allow.txt as "archived
# and still re-provable when the code changes". That was a fair call while these
# paths lived entirely in main.
# 🔴 STEP 11 ENDED IT: since §6.6at, `MERGE` and ASCII `LOAD` open the file and
# read every byte of it THROUGH THE SLOT, so a disk.rom edit can break them and
# nothing says so -- and the re-proof only happens if whoever edits disk.rom
# remembers three probes no target runs. A suite's N/N is a claim about the rows
# it HAS.
# 🎯 ALL THREE RUN EVEN WHEN ONE IS RED, on purpose: `make` would stop at the
# first, and one failure hiding the other two is how a denominator goes missing.
# Each is a CF-3300 differential; D-REFCACHE keys on the ROM bytes, so the
# reference side is served from cache and a zerobas rebuild always misses.
# 🔴 THE PATHS ARE SPELLED OUT IN THE LOOP LIST ON PURPOSE. The first cut looped
# over bare NAMES and built `probes/disk/$$p.py` at runtime -- and
# `check_probe_reach.py` scans this file TEXTUALLY for `probes/.../name.py`, so
# it still reported all three as "no make target runs it". The target worked and
# the gate could not see it. A path a gate has to EXECUTE the Makefile to learn
# is a path that gate does not know about.
diskascii-acceptance: machines $(DISK_TEST_DSK)
	@rc=0; for p in probes/disk/disk_probe_merge.py \
	                probes/disk/disk_probe_load_ascii.py \
	                probes/disk/disk_probe_save_ascii.py; do \
	  echo "=== $$p ==="; \
	  ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 $$p || rc=1; \
	done; \
	if [ $$rc -ne 0 ]; then \
	  echo "🔴 diskascii-acceptance: at least one of MERGE / ASCII LOAD / ASCII SAVE is RED"; \
	else \
	  echo "✅ diskascii-acceptance: MERGE + ASCII LOAD + ASCII SAVE all converged with the CF-3300"; \
	fi; \
	exit $$rc

# --- ctrlkeys-acceptance: a CTRL key reads as its control code (D-CTRLKEYS) -------
# ctrl-keys, now in C-BIOS: CTRL-E read 101 (`e`) where the VG-8020 reads 5.
# Ten keys through INPUT$, plus CTRL over all 48 keys of matrix rows 0-5, against
# the VG-8020. Runs the DISKLESS machine (the keyboard is the same main ROM).
ctrlkeys-acceptance: machines
	python3 probes/basic/basic_probe_ctrlkeys.py

# --- prnumwrap-acceptance: a PRINT number that does not fit moves whole (D-PRNUMWRAP)
# basic/print.asm pnum_fit: ours split ` 601` at the line edge (`6`|`01`) where
# the VG-8020 moves it to the next line whole. Seven rows (n33 fits exactly; a
# string does NOT move), against the VG-8020, on the DISKLESS machine.
prnumwrap-acceptance: machines
	python3 probes/basic/basic_probe_prnumwrap.py

# --- D-SCREDIT: the screen editor's happy path (docs/archive/spec-basic-screditor.md) ------
screditor-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/basic/basic_probe_screditor.py

# --- D-PARENNEST: how deep may an ordinary expression nest? The TIER 1 stack
# defect's own gate -- green with nine faces PINNED, and D-SPMERGE flips them.
parennest-acceptance: machines
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/basic/basic_probe_parennest.py

# --- D-DISKERR: an empty drive is ERR 70 (docs/archive/spec-basic-diskerr.md) ---------------
# D-COPYSLOW step 1 (2026-11-28): a FAILING CLOSE then a second CLOSE -- write-protected and full disks,
# against the CF-3300 (the channel turns RANDOM; the second CLOSE writes the entry only).
closefail-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/disk_probe_closefail.py
	python3 evidence/savefail_probe.py --check zerobas_MSX1_EU_DISK zerobas_MSX2P_JP_DISK zerobas_MSX2_EU+zerobas-dos2+zerobas-disk

nodiskerr-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) python3 probes/disk/diskbasic_probe_nodiskerr.py

# --- D-BADFNUM: the REJECTED-channel-number grid ------------------------------
# docs/archive/spec-basic-badfnum-channel-class.md. 12 channel-taking verbs x 5 channel
# classes, SWEPT rather than sampled, plus 4 controls, 8 trappability rows and 10
# edge cells: 82 cases. The filed item named THREE of them.
# ⚠️ The sweep is the point. A first battery sampled the last three classes on
# three verbs, read a uniform rule, and would have shipped `OPEN … AS #256` wrong
# -- OPEN being the one verb that already followed a different rule at channel 0.
# Scope with `make badfnum-characterize ONLY=clo_c2,opn_c256`.
badfnum-characterize: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) \
	  python3 probes/disk/diskbasic_probe_badfnum.py \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(SIDE),--side $(SIDE),) \
	        $(if $(V),-v,)

# `--gate`: oracle drift on the reference column, any divergence not in the
# probe's (currently EMPTY, and asserted so) KNOWN_DIVERGE, a mangled row, or a
# case with no oracle lock at all -- any of them fails the run.
badfnum-acceptance: machines $(DISK_TEST_DSK)
	ZEROBAS_BASIC_MACHINE=$(MACHINE_DISK) \
	  python3 probes/disk/diskbasic_probe_badfnum.py --gate \
	        $(if $(ONLY),--only '$(ONLY)',) $(if $(V),-v,)

# --- ERROR-MESSAGE reference-exactness gate (docs/archive/spec-basic-msgexact.md) -----
# 55 rows: every error code the machine can reach, read back VERBATIM from all
# three sides. `--relock` re-measures the two references and rewrites the
# embedded REF_TEXT lock.
#
# 🔴 THIS TARGET EXISTS BECAUSE THE PROBE HAD NONE, AND THAT IS HOW D-DOTGAPS
# MEASURED A MACHINE WITH NO ROM BEHIND IT. `basic_probe_msgexact.py` is a named
# corpus member and was one of the 94 probes with no make target, so the corpus
# script ran it BY HAND after `rm -rf build && make basic-reloc` -- which builds
# build/basic-reloc.rom but NOT build/zerobas-main-eu.rom, the merged ROM the
# machine XML's absolute paths point at. All 55 rows read `<none>` and the gate
# reported 55 red INCLUDING ITS OWN CONTROLS (docs/archive/spec-basic-dotgaps.md §9.2).
# Depending on `machines` makes that ordering inexpressible here.
# ⚠️ A make target only fixes the path someone remembers to use; the preflight in
# probes/lib/omsx_preflight.py covers the one they type by hand.
msgexact-gate: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_msgexact.py --gate $(if $(V),--walk verify,)

msgexact-relock: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_msgexact.py --relock

# --- COVERAGE of the openMSX preflight (docs/archive/spec-probe-preflight.md §3.5) -----
# The denominator, not a smoke test: every subprocess spawn site in probes/,
# tools/ and tests/ is classified, and the only exemption is STRUCTURAL (a list
# literal that provably carries no `-machine`). Anything else -- a literal with
# `-machine`, a variable this checker cannot prove `-machine`-free, an expression
# it cannot see into -- must spawn `omsx_preflight.guarded(...)`.
# A new probe that builds its own openMSX command line fails this gate.
# `make preflight-check LIST=1` prints every site and its verdict.
preflight-check:
	python3 tools/check_probe_preflight.py $(if $(LIST),--list,)

# --- READ target surface, CHARACTERIZATION (docs/archive/spec-basic-readvar.md) -------
# 24 rows on three sides. `TODO.md` filed ONE face -- "zerobas has no string
# READ" -- but `ex_read` consumes a bare letter and stores through the
# SINGLE-LETTER int16 shim, while every other variable reference in the tree uses
# var_name_key (whole name + type suffix). Measured 2026-08-07: both references
# agree on all 24 rows, zerobas agrees on 2, so 22 divergences -- 21 refusals and
# ONE OVER-ACCEPTANCE (`DATA HELLO` / `READ A` is a Syntax error on both
# references; zerobas silently stores 0).
#
# ⚠️ THIS IS DELIBERATELY *NOT* AN ACCEPTANCE GATE YET. 22 of its 24 rows are red
# until the fix lands, and a row that can only ever be red is doc debt, not a
# gate. `readvar-acceptance` (the --gate form) ships WITH the fix; until then
# this target characterises and the table lives in
# docs/archive/readvar-msx1-characterization.md.
#   make readvar-characterize ONLY=b.trailsp,b.qspace   # scope to rows
readvar-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_readvar.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- READ target surface, ACCEPTANCE (docs/archive/spec-basic-readvar.md §7) ----------
# The same 24 rows, gated. Ships WITH the fix, which took 22 of them: `ex_read`
# now parses its target with var_str_type/var_name_key and stores through
# inp_store / buf_store: one loop with the typed INPUT.
#
# 22 OF 24, AND THE OTHER TWO ARE PRINTED. `a.ary` / `a.arystr` need ex_let's array
# lvalue path (ary_op0_resolve / ary_store_write), which basic/input.asm has no twin
# for, so they are DEFERRED: measured, printed as `....` with their reason, and
# excluded from the tally in BOTH directions. A row that can only ever be red is doc
# debt, not a gate (spec §9).
#
# 🟢 `a.one` (`READ A` <- `DATA 7`) is the POSITIVE CONTROL and its failure exits 2,
# not 1: every row here answers with a short bracketed span, and a machine that ran
# no program prints no bracket on ANY side -- three sides agreeing on nothing is
# perfect agreement about nothing (`make fat-error-acceptance` once scored 8/8
# against an all-$00 disk.rom). 24 cases x 3 sides.
readvar-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_readvar.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- startprogs-acceptance: small programs from a cartridge, a disk and the keyboard, against the recorded VG-8020 and CF-3300 ---
.PHONY: startprogs-acceptance
startprogs-acceptance: machines $(DISK_EMPTY_DSK)
	python3 probes/basic/basic_probe_startprogs.py $(ONLY)

# --- realdisk-acceptance: our BASIC with five makers' own disk ROMs, against MS-BASIC with one -----
# The BASIC addresses a disk ROM calls, and the stack words it uses. Needs reference ROMs: local.
realdisk-acceptance: machines
	python3 probes/disk/realdisk_acceptance.py $(ONLY)
	python3 evidence/fileflag_probe.py --check

# --- Does INPUT take an ARRAY ELEMENT target? (D-READVAR follow-up) -----------
# D-READVAR deferred `READ A(1)` / `READ A$(1)` and said in as many words that
# their PRICE depended on an unmeasured question: does `INPUT A(1)` diverge too?
# Measured 2026-08-08, 7 rows x 3 sides, both references agreeing on all 7:
# IT DOES, on all THREE of INPUT's target-parse arms -- `INPUT A(1)`,
# `INPUT A$(1)` and `LINE INPUT A$(1)` all read the value on both references and
# are Syntax error here. The unDIMmed row (`i.arynodim`) is what says the refusal
# is in the PARSE and not a complaint about a missing array: an MSX
# auto-dimensions to 10 on first reference, and both references read ` 7 ` there.
# Table: docs/archive/inputary-msx1-characterization.md.
#
# ✅ PROMOTED TO AN ACCEPTANCE GATE 2026-08-08 BY D-ARYLV. It was deliberately
# characterization-only while 4 of its 7 rows could only ever be red -- "a row
# that can only ever be red is doc debt, not a gate". The array-lvalue work
# landed (docs/archive/spec-basic-arylv.md) and all 7 now agree, so the condition that
# blocked the promotion is gone and the rows become a REGRESSION gate: they are
# the only ones in the tree that score `INPUT`'s three arms against an array
# target, and the unDIMmed row is the only one anywhere that scores auto-dim
# through a target parse.
# The 3 controls stay gating in the sense that matters -- their failure exits 2,
# because every row here needs a typed response to reach a blocked INPUT, and a
# response that never arrives makes all three sides agree about nothing.
#   make inputary-characterize ONLY=i.lineary   # scope to rows
# ⚠️ $(DISK_TEST_DSK) IS A REAL DEPENDENCY SINCE D-ARYSITE, not decoration: the
# four `i.oos*file*` rows read HI.TXT off it, and without the image they would
# read `<NO OUTPUT>` on every side and AGREE.
inputary-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_inputary.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

inputary-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_inputary.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-ARYLV CARVE SCOUT: how WIDE is the array-lvalue target surface? --------
# inputary-characterize established the CLASS (6 divergent rows, two verbs, four
# parse sites). Every one of those rows is the literal form `A(1)`, so they say
# nothing about the subscript FORM (`A(I)`, `A(1+1)`), the RANK (`A(1,2)`), the
# POSITION in the variable list (`READ A(1),B` vs `READ B,A(1)`), or the one row
# whose reference answer should be an ERROR rather than a value (`A(9)` against
# `DIM A(3)`) -- and a fix scoped to the rows that happened to be measured is a
# fix scoped to a hand-picked denominator.
#
# 🔴 IT ALSO ASKS ABOUT `FOR`, which no row in the class ever did. `ex_for`
# (basic/program.asm) still parses its loop variable with the SINGLE-LETTER shim
# `ex_read` stopped using at D-READVAR, so `FOR A(1)=`, `FOR AB=` and `FOR A%=`
# all fail to parse here. Whether they DIVERGE decides whether the array work has
# four parse sites or five -- and whether `FOR` is an array residual at all, or a
# re-run of D-READVAR's own name class in a verb nobody re-checked.
#
# ✅ IMPLEMENTED 2026-08-08 (docs/archive/spec-basic-arylv.md), so this now has an
# ACCEPTANCE form as well: 16 rows scored, 2 DEFERRED. The two deferrals are
# `f.two`/`f.pct` -- `ex_for`'s single-letter NAME shim, a different residual --
# and they are printed with their readings rather than deleted, because a
# deferral has to carry its evidence.
# 🔴 `f.ary` IS SCORED, as a NEGATIVE control: `FOR A(1)=1 TO 3` is Syntax error
# on BOTH references, so neither this slice nor the ex_for slice that clears the
# two deferrals may make it work.
# The 3 positive controls exit 2 on failure -- c.let (`A(1)=7`) in particular,
# because it is what says the element-address MACHINERY is present, so a red row
# is a missing PARSE and not a missing store.
# Table: docs/archive/arylv-msx1-scout.md.
#   make arylv-characterize ONLY=f.ary            # scope to rows
arylv-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_arylv.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

arylv-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_arylv.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- The four lvalue parse sites D-ARYLV did NOT measure ----------------------
# D-ARYLV closed READ/INPUT/LINE INPUT against an array-element target and
# recorded that its own "four parse sites" figure was a HAND-LIST: the count of
# sites MEASURED to diverge, not of sites that parse an lvalue. Walking
# var_name_key's callers outside vars.asm finds four more -- `INPUT #n`
# (files.asm), `FIELD` and `LSET`/`RSET` (field.asm), `MID$(...)=`
# (str-engine.asm, whose own header already says "array lvalues deferred").
#
# 🔴 SIX OF THE EIGHT ROWS HAVE ONE REFERENCE, NOT TWO. INPUT #n / FIELD / LSET
# are Disk BASIC, and a diskless VG-8020 answers Syntax error to all of them --
# it cannot express the question, so recording its answer would manufacture an
# agreement out of an absent disk controller. Those rows rest on the CF-3300
# alone, which is a WEAKER oracle than every row D-ARYLV measured, and the probe
# prints that per row rather than saying "both references agree".
#
# ⚠️ MEASUREMENT ONLY, not an acceptance gate: nothing is implemented for these
# four sites. Each site carries its own SCALAR positive control on the same
# fixture, because a red array row otherwise has two candidate causes -- the
# target parse, or a fixture that never mounted/opened/wrote. Controls exit 2.
# Table: docs/archive/lvsites-msx1-characterization.md.
#   make lvsites-characterize ONLY=d.ary          # scope to rows
lvsites-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lvsites.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-LVFIX: an ARRAY ELEMENT as a MID$(...)= / INPUT #n target --------------
# docs/archive/spec-basic-lvsites.md. The slice that ACTS on the measurement above --
# and it ships TWO of its four sites. `ex_mid_stmt` (str-engine.asm, the LOW
# region) and `inp_readvar` (files.asm, page 1) are +31 B of main page 1 and
# +3 B of the low region; `ex_field` and `lrset_common` are DECLINED WITH
# NUMBERS (spec §7) -- they need FLD_TAB to identify an ELEMENT and a
# FIELDed-READ hook on str_eval_arr, a third site nobody had listed, for ~+80 B
# against the 18 B that is left. Their two rows ride here as DEFERRED so a
# priced decline stays visible in a GATE, not only in a document.
#
# 🔴 THE ORACLE IS NOT UNIFORM. Only the MID$ rows have TWO references; INPUT #n
# / FIELD / LSET are Disk BASIC and a diskless VG-8020 cannot express them, so
# those rows rest on the CF-3300 alone. Carried forward, not upgraded.
# 🎯 m.arydrift / m.ctldrift exist because K-LV5 was DRAFTED BEFORE the row set
# was frozen: cutting the arrays-§13a correction reddens NO row without them.
#   make lvfix-characterize ONLY=m.ary SIDES=zb      # scope rows / sides
lvfix-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lvfix.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

lvfix-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lvfix.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-FLDARY: an ARRAY ELEMENT as a FIELD / LSET / RSET target ---------------
# docs/archive/spec-basic-fldary.md. The half D-LVFIX declined, re-priced against a
# design: THREE of its four reasons did not survive. FLD_TAB does NOT grow (the
# discriminator does not sit beside the name key -- it IS the key, and the two
# key spaces are disjoint by construction, spec §4.2), the price is +38 B of
# main page 1 rather than ~+80, and a carve IS available -- lrset_store
# gives 57 B back.
#
# 🔴 THREE SITES, and the third is the one nobody had listed: str_eval_arr's
# FIELDed-READ hook. Teaching only the two PARSE sites about subscripts turns
# `d.ary` green FOR THE WRONG REASON and leaves `s.fldary` red.
# 🔴 EVERY ROW HAS ONE REFERENCE (Disk BASIC; a diskless VG-8020 cannot express
# the question). Weaker than anything D-ARYLV rested on; not upgraded.
# 🎯 s.fldary2 / s.fldarymix exist because K-FA1 was DRAFTED BEFORE the row set
# was frozen: with ONE fielded element, a FIELD and an LSET that agree on the
# WRONG key still agree with each other, so the discriminator reddens no row.
# ⚠️ A CONTROL PER ARM (d.ctl for FIELD, s.fld for FIELDed LSET), not per site.
#   make fldary-characterize ONLY=s.fldary2 SIDES=zb    # scope rows / sides
fldary-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_fldary.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

fldary-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_fldary.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-LRVAR: LSET / RSET on a NON-FIELDed variable ---------------------------
# docs/archive/spec-basic-lrvar.md. The last open item of the lvalue/FIELD surface --
# lrset_notfld was a bare `jp stmt_error` commented "slice-1 limit", and the two
# rows it owned (s.ctl / s.ary) were the only ones still red in
# docs/archive/lvsites-msx1-characterization.md.
#
# 🔴 ONE DATA POINT IS NOT A RULE, and the filed residual had exactly one. The
# rule was MEASURED FIRST, over 21 rows: the target's CURRENT bytes are
# overwritten IN PLACE, its LENGTH never changes, an UNSET or EMPTY target is a
# NO-OP, and a longer source keeps its FIRST len(target) bytes for BOTH verbs --
# `RSET A$="HELLO"` on `A$="AB"` reads `HE`, not `LO`.
# 🎯 NO STORE ENGINE WAS WRITTEN: that rule is exactly what lrset_store_tenant
# already did, with the width set to the target's length and the destination to
# its own heap body. The slice is a destination generalisation, not a store.
# 🎯 n.fld2 / n.mix / n.arysep exist because K-LV2/K-LV1/K-LV6 were DRAFTED
# BEFORE the row set was frozen -- each of those three cuts reddened NO row
# against the obvious row set.
# 🔴 THE ERASE RESIDUAL IS CLOSED HERE AND IT WAS FORCED: this slice turns a
# stale element key from a LOUD `Syntax error` into a SILENT no-op, and the
# oracle (e.erase) says the reference KEEPS the field across ERASE -- which
# REFUTES the `fld_clear_ary` sweep D-FLDARY priced for it.
# 🔴 EVERY ROW HAS ONE REFERENCE (Disk BASIC; a diskless VG-8020 cannot express
# the question). Not upgraded.
# ⚠️ A CONTROL PER ARM: n.fldctl (FIELDed), n.ctl (non-FIELDed), e.ctl (ERASE).
#   make lrvar-characterize ONLY=n.arysep SIDES=zb      # scope rows / sides
lrvar-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lrvar.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-IFSEM: `IF`'s EXECUTION semantics (docs/archive/spec-basic-ifsem.md) ----------
# 🔴 THIS GATE EXISTS BECAUSE THE ARC NAME LIED. `IF` was listed as covered by
# "interp.asm core: lineerr + unit tests" -- but lineerr is LINE ENTRY, lnblank's
# ELSE rows are about CRUNCHING, and `IF` appears across dozens of probes as
# FIXTURE SCAFFOLDING. Its whole execution surface was ONE row in direct_ctrl,
# and the review found a real defect there (a false outer IF caught by a nested
# IF's ELSE). Rows: nesting depth 0/1/2, ELSE binding, the GOTO form, REM and `'`
# swallowing an ELSE, string-condition type errors, float truthiness.
ifsem-characterize: machines
	python3 probes/basic/basic_probe_ifsem.py $(if $(SIDES),$(SIDES),)

ifsem-acceptance: machines
	python3 probes/basic/basic_probe_ifsem.py --gate $(if $(SIDES),$(SIDES),)

# --- D-GICINI: the abort seam must STOP THE MUSIC (docs/archive/spec-basic-gicini.md) --
# Two halves, and the second is not belt-and-braces. Knife K-GI4 deleted the
# amplitude loop while keeping `ld (MUSICF),a` and moved ZERO of the 36 rows --
# the machine sustains the note forever and every row stays green, because every
# row reads MUSICF. `--gate` scores the rows AND the PSG amplitude trace, whose
# own control (a program that never aborts) must read NON-ZERO or the trace is
# not looking at music and its verdict says nothing.
gicini-acceptance: machines
	python3 probes/basic/basic_probe_gicini.py --gate $(if $(SIDES),--sides $(SIDES),)

lrvar-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lrvar.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-FORVAR: what a FOR/NEXT LOOP VARIABLE may be (docs/archive/spec-basic-forvar.md)
# `ex_for` parses its loop variable with the SINGLE-LETTER shim `ex_read`
# stopped using at D-READVAR, so `FOR AB=` / `FOR A%=` are Syntax error where
# both references read the loop. D-ARYLV measured three rows of that; three
# readings are not a rule, and FOR differs from READ in the one way that
# matters -- NEXT MATCHES ON THE STORED NAME, so widening the name moves the
# MATCH, the frame layout and the nesting DEPTH with it.
# 🔴 f.ary is a NEGATIVE control: `FOR A(1)=` is Syntax error on BOTH
# references and must STAY that way -- this is a NAME residual, not an array
# one.
# ⚠️ THREE positive controls, and each names a different thing that could
# break: c.for (the shape ex_for handles), c.next (the NAMED match, a separate
# parse), c.let (the 2-char name STORE a fix reuses).
#   make forvar-characterize ONLY=n.xtype SIDES=zb      # scope rows / sides
forvar-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_forvar.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

forvar-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_forvar.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-NXLIST: NEXT takes a LIST of loop variables (docs/archive/spec-basic-nxlist.md)
# `nx_end` runs `jp exec_stmt` once its frame is closed, so the `,` of
# `NEXT B,A` arrives in statement position and is Syntax error where both
# references read ` 3  3 `. D-FORVAR measured it and DEFERRED it, because
# `n.multi1` -- the same comma with the single-letter names `ex_for` already
# parsed -- proves it is a LIST rule and not a NAME rule.
# 🎯 m.count is the row for the path a fix is most likely to break: the
# loop-CONTINUES path (`nx_again`) must NOT see the comma, and only an inner
# body COUNT can say so.
# 🔴 n.nofor / n.barenofor are the CARVE's rows -- the funding merges
# nx_find's empty-stack test with nx_miss's, and no forvar row enters through
# nx_find's.
# 🔴 n.num is a NEGATIVE control: `NEXT 1` is Syntax error on BOTH references
# and must STAY so.
#   make nxlist-characterize ONLY=m.count SIDES=zb      # scope rows / sides
nxlist-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_nxlist.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

nxlist-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_nxlist.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-NXARY: a NEXT operand is a full variable REFERENCE (spec-basic-nxary.md)
# D-NXLIST measured three rows and DECLINED the fix with a price: `NEXT A(1)`
# is NEXT without FOR but `NEXT A(99)` is Subscript out of range, so the
# reference EVALUATES the subscript before matching anything and the cheap
# "a `(` makes the key unmatchable" fix answers the wrong error.
# 🎯 a.autodim is the row no DIRECT reading can take: whether the resolve
# creates an array is a side effect on a row that ERRORS, so it traps the error
# and then DIMs -- a created array reads `Redimensioned array`.
# 🎯 a.str / a.pct are the TWO-NAMESPACE rows: tgt_parse takes a MODE and
# for_name returns a TYPE CODE, and they are not the same number.
# 🔴 f.ary is a NEGATIVE control: `FOR A(1)=` is Syntax error on BOTH
# references, and the danger of teaching ex_next to resolve a subscript is that
# the same reach lands in ex_for.
#   make nxary-characterize ONLY=a.autodim SIDES=zb      # scope rows / sides
nxary-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_nxary.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

nxary-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_nxary.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-TGTSPC: a SPACE before the `(` (docs/archive/spec-basic-tgtspc.md) -------------
# D-NXARY measured ONE row (`NEXT A (1)`) and DEFERRED it -- NOT for space. The
# fix is one instruction in `tgt_parse`, which is the lvalue family's SHARED
# target parse, so it decides what a target MEANS at NINE statement surfaces:
# NEXT, READ, console INPUT (both arms), LINE INPUT, MID$()=, INPUT #n, FIELD
# and LSET/RSET. All nine are measured here, each with the CONTIGUOUS form of
# its own statement as its own positive control, on its own fixture.
# 🎯 t.ctl/t.spc read the STORED LINE BYTES through TXTTAB, not the screen: if
# the reference's CRUNCH stripped the space, a parser-side fix would spend every
# byte in the wrong file -- and both cases look identical on screen.
# 🎯 m.trail is the SCALAR path: `MID$(A$ ,1,2)="XY"` is XYLLO on both
# references, so the trailing-space consumption is a second FIX, not a caveat.
# 🔴 x.dollar / x.name are DEFERRED: a space inside the NAME or before the `$`
# suffix is var_name_key's rule, not tgt_parse's, and it is far wider.
# 🔴 z.for is a NEGATIVE control: `FOR A (1)=` is Syntax error on BOTH
# references and ex_for must not gain tgt_parse's reach.
# ⚠️ ORACLE STRENGTH IS NOT UNIFORM: the INPUT#n / FIELD / LSET rows are Disk
# BASIC and rest on the CF-3300 alone. The probe says so per row.
#   make tgtspc-characterize ONLY=m.trail SIDES=zb      # scope rows / sides
tgtspc-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tgtspc.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

tgtspc-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tgtspc.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-NAMSPC: a SPACE inside a variable NAME (docs/archive/spec-basic-namspc.md) -----
# D-TGTSPC closed the `(` position and DEFERRED two rows it could not reach.
# 🎯 THE RULE IS UNIVERSAL, NOT AN LVALUE ONE, AND `r.name` IS WHAT SAYS SO:
# `AB=7 : PRINT A B` reads ` 7 ` -- ONE value, the variable AB -- on BOTH
# references, and `PRINT` never touches tgt_parse. So the fix is one instruction
# in `is_ident_cont` (basic/vars.asm), the routine all three name-scan read
# points share, and it reaches all 11 var_name_key + 16 var_str_type call sites.
# 🎯 t.* read the STORED LINE BYTES: the $20 survives the crunch in every
# position INCLUDING before a digit (`1 A 1=1` -> 41 20 31 ...), which is what
# says the fix is the parser's and not the tokeniser's -- and the TKNAME hazard
# that could have moved this whole slice into basic/interp.asm is refuted there.
# 🔴 THE KEYWORD CONSTRAINT prices the design: this tokeniser matches keywords at
# every position mid-identifier, so `SC ORE` carries an `OR` token (t.kw) and
# `z.kw` is the negative control that says such a name must STAY refused.
# 🔴 z.miss is the other negative control: `FOR A=1 TO 2 : NEXT A B` is NEXT
# without FOR, because the joined name is a DIFFERENT variable, not junk.
# 🟢 w.* are green BEFORE and must stay green: the scan now eats a name's
# TRAILING spaces, and they are the only rows that can catch one delimiter too
# many. ⚠️ z.fldvar / z.fldstr are DEFERRED -- `ex_field` never type-checks its
# width, which z.fldstr measures with NO SPACE IN IT AT ALL.
#   make namspc-characterize ONLY=r.name SIDES=zb      # scope rows / sides
namspc-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_namspc.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# ⚠️ $(DISK_TEST_DSK) IS A REAL DEPENDENCY AND WAS MISSING UNTIL D-FILESIDE
# (2026-08-21). Every `f.*` row of kind `dsk`/`dskerr`/`dsklist` copies that image
# per case. The gap predates the listing rows -- it is the fourteen D-FNARG rows'
# dependency too -- and was fixed here because that slice is the one that noticed.
# 🔴 THE REASON D-FILESIDE GAVE FOR IT WAS WRONG AND IS CORRECTED HERE
# (D-COLDROW, 2026-08-21). It said the rows "would read `<NO OUTPUT>` on both
# disk sides and AGREE". They would not: this probe COPIES the image per case,
# so a missing image raises FileNotFoundError before openMSX is launched --
# measured by moving the file aside and running one row (rc 1, a traceback).
# The dependency is still right and still real; what is wrong is only the
# consequence claimed for its absence. The SILENT-agreement failure is real but
# belongs to the OTHER kind of probe, the kind that hands the path straight to
# openMSX (`inputary` is one, and its note is accurate). See TODO.md for the
# machine-produced split of all 35 probes that name that image.
namspc-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_namspc.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-STRPAREN: `(A$)` in every string context (docs/archive/spec-basic-strparen.md) --
# 🔴 THE RESIDUAL CAME WITH TWO DATA POINTS AND THIS IS THE DENOMINATOR.
# D-FNEXPR filed "`(A$)` is refused in EVERY string context" off `B$=(A$)` and
# `PRINT (A$)`, measured ad hoc and never committed. Eleven contexts + three
# controls, and NO DISK ANYWHERE -- so unlike the filename battery it grew out
# of, every row here has TWO references.
# ⚠️ The eleven divergent rows are DEFERRED (printed, never scored): a known
# divergence that gates turns the battery red forever instead of measuring. The
# three CONTROLS are gated, which is what makes the eleven a reading.
strparen-acceptance: machines
	python3 probes/basic/basic_probe_strparen.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- strpeak: an operation needs no more string space than on the VG-8020 -----
# 53 operations, each run with longer and longer strings in a pool of 200 bytes
# until it fails; the VG-8020's answers are recorded in evidence/strpeak_run.out.
strpeak-acceptance: machines
	python3 -u probes/basic/basic_probe_strpeak.py --gate $(ONLY)

# --- evalmix: expressions that mix strings and numbers give the VG-8020's value or its error -
# 516 rows (PRINT, V= and V$=), recorded in evidence/evalmix_run.out.
evalmix-acceptance: machines
	python3 -u probes/basic/basic_probe_evalmix.py --gate

# --- vartab: the table of variables and arrays is the VG-8020's, byte for byte -
# 57 programs that make, use and erase variables and arrays; the bytes from VARTAB
# to STREND are compared with the VG-8020's, recorded in evidence/vartab_run.out.
vartab-acceptance: machines
	python3 -u probes/basic/basic_probe_vartab.py --gate $(ONLY)

# --- D-FLDWIDTH: a FIELD width is a BYTE ARGUMENT (docs/archive/spec-basic-fldwidth.md)
# D-NAMSPC deferred two rows and filed them as a residual: `ex_field` never
# type-checked its width, so `FIELD#1,B$ AS A$` -- NO SPACE IN IT -- was `OK`
# here and `Type mismatch` on the CF-3300.
# 🎯 THE READING IS `LEN(A$)`, NOT `OK`: the whole subject lives between
# "accepted as 10" and "accepted as 0", and an [OK] fixture cannot tell those
# apart. Every accepting row reads the width BACK out of the field table.
# 🎯 d.big vs d.neg/d.256/d.257 NAME THE RULE: 70000 is `Overflow` and
# -1/256/257 are `Illegal function call`, which is exactly get_byte_arg's TWO
# STAGES -- code that already ships and is already the reference's rule -- so
# the whole domain fix is 3 bytes of `call`. And d.zero says 0 IS LEGAL,
# against this file's own header claim of "1..255".
# 🎯 m.trap says the check is PER ITEM with NO ROLLBACK (` 13  5 `: ERR 13, and
# the first field is still 5 wide), and o.dt ORDERS the checks (a bad-DOMAIN
# width with a numeric target is ERR 5, not ERR 13 -- o.wt CANNOT say that,
# both its faults are ERR 13).
# 🔴 t.noas / t.nonm are the NEGATIVE controls that bound the ERR-13 change:
# only ONE of ex_field's four exf_syn arms moves.
# ⏸ d.sum / d.sum1 are DEFERRED -- the RECORD-LENGTH rule (ERR 50) is a
# separate rule, priced at ~27 B against a 6 B wall and declined with numbers.
#   make fldwidth-characterize ONLY=d.big SIDES=zb      # scope rows / sides
fldwidth-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_fldwidth.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

fldwidth-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_fldwidth.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-ONERR0: ON ERROR GOTO 0 inside a handler RE-RAISES ---------------------
# (docs/archive/spec-basic-onerr0.md, measured in docs/archive/onerr0-msx1-characterization.md)
# D-NXARY filed this from ONE row that was measuring something else, and by the
# time anyone came back the row had ROTTED without the rule moving (D-NXARY's own
# auto-DIM turned its `[OK]` into `Redimensioned array`). So every program here
# is ARRAY-FREE: the error comes from `ERROR n`.
# 🎯 r.rearm is the SCOPE row and a negative control: `ON ERROR GOTO <n>` inside
# a handler RE-ARMS and runs on, all three sides. Disarming is special, so the
# fix is one test on the GOTO-0 arm and not a change to `ON ERROR`.
# 🎯 r.reexec is the row that REFUTED the 7-byte design. `PRINT"[X]";ASC("")`
# prints `[X]` ONCE on both references, so the reference restores context and
# aborts rather than handing the statement back to the run loop. Every OTHER row
# in the battery answers both designs identically.
# 🔴 r.line agrees on its error TEXT for the wrong reason -- zerobas used to run
# on and raise a FRESH error at the same line -- and only the `[RANON]` prefix
# separates them. Keep the reading as the screen TAIL, never a `[...]` span.
# ✅ d.instop / d.dirtrap WERE DEFERRED and priced at +7 B against a 0 B wall;
# D-LOCARG carved -29 B out of `loc_next` and spent 7 of it on `derive_directf`
# (basic/program.asm), so this gate is 24 rows / 24 SCORED and its DEFERRED dict
# is EMPTY. They failed in OPPOSITE directions, which is what said a constant
# would not do -- knife K-LA3 falsifies the constant live.
#   make onerr0-characterize ONLY=r.reexec SIDES=zb      # scope rows / sides
onerr0-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_onerr0.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

onerr0-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_onerr0.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-LOCARG: LOCATE's three arguments are CHECKED COERCIONS -----------------
# (docs/archive/spec-basic-locarg.md, measured in docs/archive/locarg-msx1-characterization.md)
# The denominator for the -29 B `loc_next` carve D-EVALCHK declined at
# docs/archive/spec-basic-evalchk.md §6.6 with four rows and no denominator.
# 🔴 THE OTHER HALF OF THAT DENOMINATOR ALREADY EXISTED: `missing-acceptance`
# (batteries locate/locerr/locrow/xchk, 214 recorded rows) covers every axis
# §6.6 listed as missing -- row/column, omitted arguments, the CON_LASTROW and
# LINLEN clamps, the CSRLIN/POS read-back. It is this gate's GREEN control set
# and is deliberately NOT duplicated here; run BOTH after touching LOCATE.
# 🎯 The subject is RANK: `70000+0*(1/0)` both faults (11) and overflows (6),
# and `70000+0*SQR(-1)` faults with a DIFFERENT code (5) and overflows the same
# way -- two codes, one shape, which is what makes it a rule about rank rather
# than about division. `256+0*(1/0)` is the negative control: a fault that does
# NOT overflow was already reported correctly and must stay so.
# 🎯 EVERY t.* row reads the CURSOR as well as ERR, because "the abort left the
# cursor alone" is exactly what `loc_next`'s parked-frame apparatus is for, and
# an error code alone is blind to it. The u.* battery is the apparatus test
# proper: untrapped, whole screen tail, so a SECOND message is visible.
# 💰 t.tmfp is DEFERRED: `LOCATE STR$(1/0),3` leaves a numeric AND a type fault
# pending, references report the numeric one, zerobas the type one -- before and
# after the carve alike. The order is `check_expr_errors`', shared with four
# other callers, and it does not move until each has a row of its own.
#   make locarg-characterize ONLY=t.c.ovdiv SIDES=zb     # scope rows / sides
locarg-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_locarg.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

locarg-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_locarg.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-TMFP: of two pending faults, the one that happened FIRST is reported ---
# (docs/archive/spec-basic-tmfp.md, docs/archive/tmfp-msx1-characterization.md.)
# A type fault (TMISMATCH) and a numeric fault (FPERR) can BOTH be pending at the
# statement boundary. Which one the reference reports is decided by nothing but
# WHICH HAPPENED FIRST -- because the reference raises EAGERLY, so the first
# fault aborts on the spot and the second never occurs:
#   WIDTH (A$<5)+0*(1/0)    type first     -> ERR 13
#   WIDTH 0*(1/0)+(A$<5)    numeric first  -> ERR 11
#   WIDTH 0*SQR(-1)+(A$<5)  numeric first  -> ERR  5
# 🎯 THE SQR PAIR IS WHAT MAKES IT ORDER AND NOT RANK: the winning code changes
# with the OPERAND, not the operator. D-EVALCHK §5.1 froze TMISMATCH-first on the
# first row and D-LOCARG measured the second; no STATIC test order satisfies
# both, which is why the filed `check_expr_errors` reorder is declined here.
# 🎯 The order is recorded where it is KNOWN -- type_mismatch_set is TMISMATCH's
# only writer and exec_stmt clears both flags together, so a non-zero FPERR at
# arming time means the numeric fault came first. One site, +5 B, and it moves
# all fourteen readers including the two hand-rolled copies of the ordering
# (check_expr_errors_popbc, ex_let_arr) that a check_expr_errors fix cannot
# reach, and the four readers that test TMISMATCH and never test FPERR.
# 💰 r.hex is DEFERRED: `Q2$=HEX$(0*(1/0)+(Q$<5))` was wrong before (13) and is
# wrong differently now (2). It EXPOSED two pre-existing defects TMISMATCH was
# masking -- the cursor does not reach `)`, and str_arg_empty then overwrites the
# pending FPERR with the deferred syntax error. +6 B for half of it, which is the
# low region's entire remaining budget; its own slice. See TODO.md.
#   make tmfp-characterize ONLY=o.w.fp SIDES=zb          # scope rows / sides
tmfp-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tmfp.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

tmfp-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_tmfp.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- penderr: of two faults in one statement, the first is the one reported ---
# Every order of every pair, including the two raised by `EXP` and `^`
# (docs/archive/spec-basic-penderr.md). 61 rows x 3 sides, ~9 min.
penderr-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_penderr.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-STMTPEND: a fault that already happened outranks the rest of the -------
# statement (docs/archive/spec-basic-stmtpend.md). D-PENDERR made every WRITER into the
# pending-error cell set-if-empty, so the FIRST fault is the one recorded. It did
# not make anything read the cell that was not already reading it -- and TWO
# places drop the recorded code on the floor:
#   exec_stmt   clears the cell unconditionally at the top of every statement,
#               so a fault raised by a driver that never calls
#               check_expr_errors is FORGOTTEN. `SCREEN 0*(1/0)` and
#               `DEFUSR=0*(1/0)` print nothing at all here and
#               `Division by zero` on both references.
#   stmt_error  raises ERR 2 over a live code, so a statement whose own
#               delimiter check fails reports `Syntax error` instead of the
#               fault that already happened.
# 🎯 The slice that found it was chasing D-TMFP's "defect 1", the token cursor
# stranded on the RHS operand after a string compare -- which is one ROUTE into
# both holes and not the rule. The cursor is measured (by freezing the machine
# and reading IX, docs/archive/stmtpend-msx1-characterization.md §3) and left alone.
# 🔴 THE b.* PAIR (D-COLDROW, 2026-08-21) IS THE ONLY THING IN THE TREE THAT
# BOOTS AND RUNS A PROGRAM WITHOUT TYPING `CLS` FIRST. Every other row in every
# battery resets through `CLS`, `CLS` is a statement, and a statement runs
# exec_stmt -- which READS the pending-error cell. So the cold-boot
# `ld (FPERR),a` in basic/interp.asm was covered by nothing at all, despite
# being loudly observable (knife K-VT1: `Unprintable error in 10`).
# `b.cold` resets with `NEW` only; `b.warm` is the same program off the normal
# reset and is a POSITIVE CONTROL.
# ⚠️ $(DISK_TEST_DSK) IS A REAL DEPENDENCY AND WAS MISSING UNTIL D-COLDROW: the
# cf3300 and zb sides both run `diska=True`, so EVERY row here copies that image
# per case. Absence is LOUD in this probe (`shutil.copy` raises) -- measured, not
# assumed, 2026-08-21 -- but a target that only builds its fixture by luck is a
# fixture that is not built.
# 60 rows x 3 sides (58 before D-COLDROW), ~15 min.
stmtpend-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_stmtpend.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

stmtpend-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_stmtpend.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-SCRERR: SCREEN's mode is a CHECKED BYTE, checked BEFORE it is applied --
# (docs/archive/spec-basic-screenerr.md.) D-STMTPEND filed two ex_screen divergences and
# could close neither, because SCREEN's ERROR surface had never been measured --
# `make missing-acceptance` and the graphics gates cover the MODES, not the
# REJECTS. This is that denominator, and it found four more:
#   the mode was `call eval` + two hand-rolled range rejects that `jp
#   stmt_error`, so `SCREEN -1` / `SCREEN 256` / `SCREEN (1<5)` answered Syntax
#   error for a DOMAIN fault, and `SCREEN 70000` answered nothing at all --
#   eval's silent flt_to_int16 zeroed DE, so an out-of-int16 mode SET SCREEN 0
#   where both references answer Overflow;
#   the range tests passed BEFORE CHGMOD but the pending-error read happened
#   after it, so `SCREEN 0*(1/0)` applied the mode and then reported;
#   an argument list that ENDS where a value was required is Missing operand
#   (ERR 24) on both references at all four of ex_screen's such slots, and was
#   a silent no-op here;
#   the sprite size has its own 0..3 domain (`SCREEN 1,99` -> ERR 5) where an
#   `and $03` silently accepted it, and every trailing argument is a checked
#   byte (`SCREEN 1,,300` -> ERR 5, `SCREEN 1,,70000` -> ERR 6).
# 🎯 THE SCREEN IS THE INSTRUMENT HERE, so trapped rows read `[ ERR , SCRMOD ]`
# -- the code AND the mode the statement left behind, captured in the handler
# over a `SCREEN 1` seed. Scraping the screen for a row whose subject IS the
# screen mode is how `u.scr.dz` came to be deferred rather than scored.
# 59 rows x 3 sides, ~17 min.
screenerr-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_screenerr.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

screenerr-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_screenerr.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-LINERR: WHERE in a graphics statement the wrong-mode refusal happens ---
# (docs/archive/spec-basic-lineerr.md.) D-STMTPEND filed `c.line.tm` as "LINE raises its
# OWN Illegal function call eagerly from inside its coordinate parse".
# 🔴 THAT DIAGNOSIS IS WRONG AND READING THE SITE REFUTES IT: there is no ERR 5
# anywhere in parse_coord. The refusal was `ex_line_gfx`'s own opening `cp 2`,
# three instructions in, and the filed row runs in the boot default SCREEN 0 --
# so zerobas answered ERR 5 to a statement whose coordinates it never looked at.
# The rule the 142 rows here measure is an ORDERING one, and it is not LINE's:
#   a graphics statement moves the WORK AREA to the point its MANDATORY
#   arguments resolve to, and refuses a wrong SCREEN mode IMMEDIATELY AFTER
#   THAT -- after every fault the mandatory arguments can raise, and BEFORE the
#   first OPTIONAL argument is looked at.
# 🔴 IT IS ONE RULE AT FIVE VERBS, and a NEGATIVE CONTROL is what said so:
# `n.pset0` was written as "the same question at a verb this slice claims
# nothing about" and diverged identically, so it became the v.* class and the
# fix became one shared leaf (gfx_point_gate) across PSET/PRESET/LINE/CIRCLE/
# PAINT rather than one edit at LINE. Two corollaries fell out, each refuting a
# shipped doc claim: a LINE/PSET colour is a 0..15 RANGE CHECK (`PSET(20,21),16`
# -> ERR 5 on both references), not spec-basic-graphics-g2.md §11.9's silent
# nibble mask; and PAINT's work-area write is NOT deferred past every field, as
# docs/archive/spec-basic-graphics-g5.md §6 had it.
# 🎯 THE WORK AREA IS THE INSTRUMENT, so trapped rows read `[ ERR , X , Y ]`
# over a `PSET(7,4)` seed -- the code AND how far the statement got: (7,4) = it
# moved nothing, (11,12) = the first endpoint was staged and it then died,
# (20,21) = it ran to completion. Every row changes the SCREEN mode, so a screen
# scrape would be blind to its own subject. The w.* rows read GXPOS/GYPOS
# instead of GRPACX/GRPACY and earned their place: after the first fix `m.s0.tm`
# was green while its GXPOS twin `w.s0.tm` was still red on the identical
# statement, because LINE's p1 staging wrote only the last-referenced point.
# 🎯 D-PAINTSEED (2026-08-11) closed the residual D-LINERR filed against this
# same gate: the p.* class (14 rows + 2 GXPOS twins) asks where PAINT's
# OFF-SCREEN-SEED ERR 5 stands relative to the work-area write, since it and the
# wrong-mode ERR 5 are the same code. The references write the work area FIRST
# -- `PAINT(300,100)` leaves GRPAC on the raw unclipped (300,100) before raising
# -- so the seed test moved BELOW `gfx_point_gate`. Net zero bytes; 13 of the 16
# new rows were red before it.
# 🎯 D-GIRDOM then measured the SAME LEAF at its two SILENT callers, which is
# where D-PAINTSEED's own residual pointed: the domain (0..255 x 0..191, edge
# (255,191) accepted) agrees at PSET/PRESET and POINT too -- but two rows nobody
# had ever read did not. `ev_f_point` marshalled POINT's target to the tenant
# through GXPOS/GYPOS, a BASIC-VISIBLE cell, so `V=POINT(20,21)` MOVED half the
# work area where both references move neither half. 🔴 `v.point0` could never
# have caught it: that row reads GRPAC, which POINT does not touch on any side.
# POINT now marshals through its own GFX_PTX/GFX_PTY; net zero bytes on BOTH
# sides of the slot boundary (rows g.* / w.pt.*, knives K-GD1..K-GD3).
# ⚠️ `c.32767`/`c.m32768` need a WIDER WINDOW, not a bug report: zerobas
# rasterises the true int16 span and masks per pixel (spec-basic-graphics-g3.md
# §3.4/§4.4) where the references clip first, so a 32767-pixel span really is
# walked. At step=12 it answers exactly what both references answer.
# 🎯 D-DRAWERR (2026-08-11) then closed D-LINERR's LAST residual, and the answer
# is a NEGATIVE one: `DRAW` refuses the mode BEFORE evaluating its string
# expression, so the five-verb rule does NOT extend to it and `ex_draw`'s
# opening `cp 2` was right all along. `DRAW 5` is ERR 5 in SCREEN 0 and ERR 13
# in SCREEN 2 on both references (d.tm0 / d.tm2). 🔴 The row DRAW had been
# excluded on could never have said so: `v.draw0` uses a string LITERAL, whose
# evaluation raises nothing, so it reads ERR 5 whichever side of `str_eval` the
# gate is on -- and the WORK-AREA half of the rule is vacuous at a verb whose
# mandatory argument is a string. 🔴 THE SWEEP FOUND TWO DEFECTS THE RESIDUAL
# WAS NOT ABOUT, both caught by rows written as CONTROLS: `ex_draw` had no
# `skip_spaces`, so `DRAW A$` was Type mismatch and DRAW took a string LITERAL
# and nothing else (n.drawvar); and the tenant ignored whitespace only BETWEEN
# commands, so `DRAW"R 10"` and every STR$ -- which emits a leading blank --
# refused (d.spc2 / d.sp.num). +3 B page 1, -3 B sub p0.
# ⚠️ d.lit2/d.def32k were DEFERRED here at D-DRAWERR and are UNDEFERRED and
# GREEN since D-DSCALE (2026-08-11, spec-basic-lineerr.md §12): DRAW's scale
# state has THREE values, not two -- never-set, explicit S4, explicit Sn -- and
# GFX_DSCALE now boots at the sentinel 0, which gdo_s can never write because it
# maps S0 to 4. 🔴 THAT SWEEP FOUND A SECOND DEFECT, in the arithmetic the
# residual called correct, and a row written as a CONTROL found it: the 16-bit
# product $8000 is +32768 on both references and was -32768 in gdrw_scale, so
# the sign boundary is $8001. Pinned at five (n,S) pairs reaching that product
# plus the $7FFC/$8004 neighbours. 🔴 And d.def8k, written as "the smallest
# count that separates the two states", lands on the ONE count where they
# COINCIDE -- the minimum is 8193.
# 210 rows x 3 sides. MEASURED 358 s (2026-08-11, D-DSCALE). The lineage,
# stated because the FIRST of these figures was carried forward unmeasured when
# the row set grew: 108 rows / 168 s at D-LINERR, 124 / 205 at D-PAINTSEED,
# 142 / 236 at D-GIRDOM, 189 / 309 at D-DRAWERR, 210 / 358 here -- real host
# wall time for three unthrottled boots, not emulated MSX time, and not
# reproducible to the second on a loaded machine.
# ⚠️ This comment previously read "~35 min", a figure NOBODY EVER MEASURED: it
# is the wall time of the WHOLE 52-target corpus (2014 s), inherited from an
# earlier session's estimate and misattributed to this one gate. An estimate
# copied forward is indistinguishable from a reading once it is in the tree --
# the same fault as a prediction copied into the result column.
lineerr-characterize: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lineerr.py \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- D-DEFFN: the last missing MSX1 reserved word ---------------------------
# 🔴 RED BY DESIGN UNTIL THE VERB SHIPS. `deffn-acceptance` gates the EIGHT
# POSITIVE CONTROLS (rows with no DEF FN in them) and the address CLAIMS, and
# reports the 69 subject rows as a recorded baseline -- so it is runnable in CI
# today and says something true.
# `SIDES=vg8020,cf3300` re-measures the reference column instead of trusting the
# banked one (docs/archive/deffn-design-2026-08-22.md).
# --strict (D-DEFFNVAR, 2026-10-23): --gate alone fails only on the controls; a
# divergent SUBJECT row printed DIFF and the target stayed green -- the "until the
# verb ships" setting, left on after DEF FN shipped (2026-08-23).
deffn-acceptance: machines
	python3 probes/basic/basic_probe_deffn.py --gate --strict \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# 🔬 MUTATION-TEST THE GATE. DEF FN is missing, so 67 of 69 rows are red no
# matter what the instrument does and a real run cannot show it would detect
# anything. This plants face tables instead -- a correct implementation, eight
# subtly wrong ones, a blank, a broken control -- and needs no emulator.
deffn-selftest:
	python3 probes/basic/basic_probe_deffn.py --selftest

# probe-sides-selftest: the machine facts must keep matching the arms that use them.
# ONE fact -- the VG-8020 has no disk drive -- produced three separate probe
# failures (compare against it, score it, mount to it), so it now lives in one
# module and the module is gated.
probe-sides-selftest:
	python3 probes/lib/probe_sides.py

# --- strtop-acceptance: where a string's bytes lie (VARPTR, FRETOP), against the VG-8020's
strtop-acceptance: machines
	python3 probes/basic/basic_probe_strtop.py

# --- memedge-acceptance: CLEAR and MAXFILES with memory nearly full, against the VG-8020's
memedge-acceptance: machines
	python3 probes/basic/basic_probe_memedge.py

# --- hrun-acceptance: lines, boxes, fills and DRAW over a drawing, VRAM against the VG-8020's
hrun-acceptance: machines
	python3 probes/basic/basic_probe_hrun.py

lineerr-acceptance: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_lineerr.py --gate \
	        $(if $(ONLY),--only $(ONLY),) $(if $(SIDES),--sides $(SIDES),)

# --- DELIVERY-RACE trigger gate (docs/archive/spec-probe-latch.md §5) -----------------
# Forces the batched-injection race onto its own trigger -- a CPU breakpoint on
# the ONE instruction boundary inside C-BIOS `chget` where a backwards GETPNT
# write is invisible to the machine -- and scores both injectors there.
#   row A  the frozen pre-D-LATCH injector -> must still MANGLE (the control)
#   row B  omsx_repl.key_proc              -> must DELIVER (the fix)
#   row C  key_proc on the three neighbouring, never-fatal boundaries
# Row A is why this cannot pass vacuously: once the race is fixed, the two
# delivery oracles have no live subject left, and cross-oracle disagreement --
# D-ECHO's only positive control -- goes silent forever. Nine boots, ~40 s.
# SUBJECT-ONLY (the reference is not driven, see the module docstring). Exits
# NON-ZERO if it cannot identify the trigger.
# 🔴 `machines` IS A PREREQUISITE, NOT A SENTENCE. This line used to read
# "Needs `make machines`" in prose with an EMPTY prerequisite list -- so a
# hand-rolled battery running it straight after `rm -rf build` got the preflight
# refusal ("a probe booted against this machine would report the absence of the
# ROM as the absence of the FEATURE") and `make` exited 2. Every other
# emulator-driving target self-heals through its own prerequisite; this was the
# only one where the rule lived in a comment. `run_gates.py` builds
# machines in its WARM set, so this adds no work to the run and
# cannot rebuild mid-run.
latch-check: machines
	python3 probes/lib/latch_check.py

# Every ROM in C-BIOS's own list builds from cbios/, at full size and with no
# address overrun (pasmo writes an empty ROM, exit 0, when a fixed-address pad
# goes negative). Builds in a fresh temporary copy; reads no built ROM.
cbios-build-check:
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/check_cbios_build.py

# --- DIRECT-MODE control-flow gate (docs/archive/spec-basic-direct-ctrl.md §8) --------
# VG-8020 differential for FOR/NEXT, GOSUB/RETURN, GOTO, IF-THEN-<line> and
# ON-GOTO typed AT THE PROMPT -- an execution mode that had zero coverage until
# 2026-07-26 (every earlier loop/trap/graphics gate runs its BASIC as a stored
# program + RUN). Six groups, 40 cases: direct / cross / stored / xfer / break /
# reset. Scope with `make direct-ctrl-acceptance ONLY=xfer,break`.
#
# THE PROBE IS BOOT-PER-CASE AND MUST STAY THAT WAY: half the defect it gates is
# COLD-BOOT STATE (the control stack was initialised only by run_prog), so in a batched
# run the first case that RUNs a stored program initialises it for the whole
# boot and every later direct-mode case passes -- a green gate over a live bug.
# Consequently this target is SLOW (80 openMSX boots);
# oracle-dependent (needs the VG-8020 reference machine).
direct-ctrl-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_direct_ctrl.py $(if $(ONLY),--groups $(ONLY),)

# --- SOUND acceptance gate (audio arc, Slice 1 — docs/archive/spec-basic-audio-play.md)
# VG-8020 differential, two halves: (1) the ERROR SURFACE — SOUND's register 0..13
# range + the D-F2-2 byte coercion (14..255 -> ERR 5, >int16 -> ERR 6); (2) the PSG
# REGISTER WRITE — `SOUND reg,value` then read the openMSX "PSG regs" debuggable and
# compare the written register's byte (register 7's top-2-bit I/O mask included).
# HEAVY + oracle-dependent (boots openMSX per case; needs your VG-8020
# reference ROM). The emulator-free fast layer is tests/test_sound.py under
# `unit-test`. Scope one case with `make sound-acceptance ONLY=r7_ff`.
sound-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_sound.py $(if $(ONLY),--only '$(ONLY)',)

# --- Standing PLAY acceptance gate (audio arc, Slice 2a) ----------------------
# docs/archive/spec-basic-audio-play-slice2a.md §8. Two halves: ERROR SURFACE (differential
# vs the VG-8020 -- the whole statement, and the '&'-unsupported /
# bare-comma-Syntax-error / numeric-Type-mismatch facts against the reference) plus a
# zerobas MUSICF integration self-check (present voices marked active, PLAY returns).
# HEAVY + oracle-dependent (boots openMSX per case; the differential half
# needs your VG-8020 reference ROM). The emulator-free fast layer is
# tests/test_mcl.py under `unit-test`. Scope one case with `make play-acceptance
# ONLY=badcmd`; pass `--no-ref` (edit the recipe) for the zerobas-only self-check.
play-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_play.py $(if $(ONLY),--only '$(ONLY)',)

# --- Standing PLAY live-servicer trace gate (audio arc, Slice 3) ---------------
# docs/archive/audio-slice3-characterization.md. Per-VBLANK PSG register trace differential
# vs the VG-8020 -- proves play_service (reached from the $0038 ISR via the H.TIMI
# seam) reproduces the reference's live drain: note tone periods (the black-box
# 96-note table), frame durations (12000//tl floor), rests (amp 0, period kept),
# dots, envelope (R11/12/13 + amp $10|vol), 3-voice independent drain, R7 never
# touched, and a DI-safety liveness case (PLAY then a tight SIN loop). 
# HEAVY + oracle-dependent (boots openMSX twice per case; needs your VG-8020 ROM).
# The arithmetic alone: tests/test_mcl.py under `unit-test`.
# Scope one case with `make play-trace-acceptance ONLY=env`.
play-trace-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_playtrace.py $(if $(ONLY),--only '$(ONLY)',)

# --- Standing BEEP acceptance gate (audio arc, close-out) ---------------------
# docs/archive/spec-basic-audio-beep.md §5. Per-VBLANK PSG-register trace differential vs the
# VG-8020: for `beep` and its edge cases, assert the (R0,R1,R7,R8) transient is
# byte-identical to the reference -- ON = tone-A period 85 / mixer $be / vol 7, OFF =
# amp 0 / mixer wiped to the default $b8. The `sound 7,190:beep` / `sound 8,10:beep`
# cases prove the restore is dynamic (not a hardcoded $b8) and R8 is zeroed not
# restored. HEAVY + oracle-dependent (boots openMSX per case; needs your
# VG-8020 reference ROM). Scope one case with `make beep-acceptance ONLY=r7dyn`.
beep-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_beep.py $(if $(ONLY),--only '$(ONLY)',)

# --- Standing float-pack acceptance gate (float arc, F1 S3 + F2 S2) -----------
# Three differential halves against the VG-8020 reference (docs/
# docs/concepts/numbers.md): LITERALS (basic_probe_floatlit.py -- the
# crunched $1D/$1F token bytes ARE the stored BCD representation, so this is
# both the classification and the encoder proof), FORMAT
# (basic_probe_float_fmt.py -- PRINT's fixed/E-notation output, spaces exact),
# and ARITH (basic_probe_float_arith.py -- + - * / relationals, promotion,
# rounding ties, overflow/underflow walls, signed \/MOD, the two float->int
# conversion domains, IF truthiness; ~150 cases, the F2 slice's gate).
# Grows a half per slice (F3 vars next). HEAVY +
# oracle-dependent (boots openMSX per case; needs your VG-8020 reference ROM);
# NOT part of the emulator-free `unit-test` (tests/test_float.py is the fast
# layer under it). Scope one case with `make float-acceptance ONLY=9999995`.
float-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_floatlit.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)
	python3 probes/basic/basic_probe_float_fmt.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)
	python3 probes/basic/basic_probe_float_arith.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)
	python3 probes/basic/basic_probe_float_vars.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)
	python3 probes/basic/basic_probe_var_reset.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)

# --- Standing math-pack acceptance gate (math pack slice 1a + SQR/1b) ----------
# ABS/SGN/INT/FIX/CINT/CSNG/CDBL/SQR (docs/archive/spec-basic-math-pack.md §9.4/§10.4):
# token crunch-byte-identity (vs MSX2 TH Table 2.20) + the value differential vs
# the VG-8020 reference (INT/FIX negative-operand divergence, CINT rounding +
# domain-overflow edges, FACTYP-leak, the ABS(-32768%) int-domain escape, SQR's
# correctly-rounded battery). HEAVY + oracle-dependent (boots openMSX; needs
# your VG-8020 reference ROM); NOT part of the emulator-free `unit-test`. Scope
# with `make math-acceptance ONLY=cint`.
math-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_math_conv.py --zb-machine zerobas_MSX1_EU_DISK $(if $(ONLY),--only '$(ONLY)',)

# --- Standing arrays acceptance gate (arrays arc, slice 1 -- numeric arrays) ---
# DIM + subscript rvalue/lvalue for numeric arrays (docs/keywords/DIM.md).
# Differential vs the VG-8020 across the semantics matrix PLUS the
# adversarial regression the literal-only first cut missed (variable/nested/FOR-
# loop subscripts -- the showstopper the review caught). HEAVY + oracle-dependent (boots
# openMSX; needs your VG-8020 reference ROM, reachable via OPENMSX=); NOT part of
# the emulator-free `unit-test` (tests/test_arrays.py is the fast layer under it).
array-acceptance: $(DISK_ROM) machines
	python3 probes/basic/basic_probe_arrays.py

# Standing C-BIOS self-consistency gate: closes the coverage gap that `bdos-acceptance`
# structurally can't reach. That gate is a DIFFERENTIAL, so it only runs on the CF-3300
# oracle (the only host with a stock disk ROM + MSX-DOS to diff against); the shipped
# C-BIOS DOS-boot path went unexercised until the $F340 cold-boot bug surfaced it. This
# re-captures the SAME BDOSX anchors on BOTH the CF-3300 and the C-BIOS target and asserts
# the buffers are byte-identical, proving the BDOS surface is BIOS-independent (so what
# bdos-acceptance proved against stock also holds on C-BIOS). HEAVY + oracle-dependent
# (boots openMSX on both hosts; needs `make machines` + the installed C-BIOS+disk
# machine). Scope with `make bdos-cbios-selfcheck ONLY=BDOSX3`. Spec:
# docs/archive/disk/tier2-cbios-bdos-selfcheck-spec.md.
bdos-cbios-selfcheck: $(DISK_ROM)
	python3 probes/disk/disk_bdos_cbios_selfcheck.py $(if $(ONLY),--only '$(ONLY)',)

# The mechanical half of the clean-room paper-trail audit: forbidden-source scan
# + per-file attestation + decoded-listing sweep (gating) and disk
# section-citation presence (advisory).
# Cheap (0.8 s), read-only, no emulator, no reference ROMs. It does NOT replace
# the human paper trail (the "is each probe black-box?" judgement); see
# docs/archive/clean-room-audit.md. `make audit-citations TARGET="disk"` scopes it.
#
# ⚠️ WHERE IT RUNS, AND WHY THAT IS WIRED RATHER THAN WRITTEN DOWN. This comment
# used to say "run it on demand / in CI", and D-CITEJUDGE (2026-08-06) measured
# both clauses false: ci.yml did not run it, and "on demand" left the gate RED for
# 268 of its first 761 commits -- including one unbroken 144-commit stretch --
# with every green return coming from a human happening to run it. A cadence
# written in a comment is a habit, and a habit is not a control. It is now a step
# of `basic-reloc` above (the target every slice runs, beside check_dead_code.py)
# and a step of .github/workflows/ci.yml. Spec: docs/archive/spec-audit-citations-gate.md.
#
# ⚠️ CHECK 5 IS REPO-WIDE AND IGNORES $(TARGET). D-DOCJUDGE (2026-08-06) measured
# that the forbidden-VOCABULARY scan is structurally blind to decoded-instruction
# listings -- 0 recall on every breach in the project's record -- and that the
# class lives in shipped asm comments as much as in prose. So the listing sweep
# runs over every first-party text file on every invocation, scoped or not.
# Allowlist: tools/citations-listing-allow.txt (digest-anchored; entries must KEEP
# matching, so a stale entry and a blind sweep are both exit 2).
# Spec: docs/archive/spec-audit-citations-docs.md.
audit-citations:
	python3 tools/audit_citations.py $(TARGET)

# A committed doc may not cite an `evidence/` path the repo does not contain --
# `evidence/` is tracked on purpose (knives, probes, characterisations), so a
# citation that dead-ends means that spec's evidence cannot be re-run by anybody.
# Same family as audit_citations.py check 4 (a citation dead-ending in the
# private workbench); where it dead-ends only changes the remedy, which is why
# the report splits GONE / IGNORED / UNTRACKED.
# ⚠️ LIKE audit-citations, IT RUNS AS A STEP OF `basic-reloc`, NOT ON DEMAND: a
# cadence written in a comment is a habit, and a habit is not a control
# (D-CITEJUDGE left audit-citations RED for 268 of its first 761 commits that
# way). This target is the standalone alias. <1 s, read-only, no emulator.
# Spec: docs/archive/spec-citation-paths-gate.md.
citation-check:
	python3 tools/check_citation_paths.py

# D-NOLINECITE (Joost 2026-12-05: "any line citation is a recipe for breakage"): no tracked file cites another
# file by `<file>.<ext>:<n>`. A citation names the file and a LABEL / def / heading, or is commit-pinned
# (`path@<sha>:<n>`). evidence/, todo/history/ and docs/archive/TODO-done.md are records and exempt. <1 s, read-only,
# no emulator. Spec: the header of tools/check_line_citations.py.
line-citation-check:
	python3 tools/check_line_citations.py --selftest
	python3 tools/check_line_citations.py

# D-DOCLINKS: every relative link in a tracked .md file (evidence/ excepted: frozen) resolves from the file's own
# directory, as GitHub renders it. `--fix` rewrites a link written from the repo root; tools/doc-links-allow.txt pins
# the few that stay broken. <2 s, read-only, no emulator. Spec: the header of tools/check_doc_links.py.
doc-link-check:
	python3 tools/check_doc_links.py --selftest
	python3 tools/check_doc_links.py

# Inputs are read-only (docs/roadmap.md, "Inputs are read-only"): openMSX writes a mounted image back, so the launcher
# (probes/lib/omsx_repl.py) mounts a per-launch copy. This unit proves it without an emulator: the selftest arms
# (a changed, vanished or added input is RED; the launcher mounts a copy and an image already in scratch space as it
# is), then every image present is run through the launcher's copy and written to. Around a real run, wrap it:
# `python3 tools/check_inputs_unchanged.py --run -- <command>` (watches disk/*.dsk, $TAPECORPUS_DIR, $ZB_WATCH_DIRS).
inputs-unchanged-check:
	python3 tools/check_inputs_unchanged.py --selftest
	python3 tools/check_inputs_unchanged.py --launcher-copy

# tiers: Joost's priority-tier table, compactly, whenever he asks (D-TIERS,
# 2026-09-10). Reads the 🎚️ tag on every open TODO item and the keyword
# denominator in basic/kwtable.inc plus the keywords filed as missing.
# `ARGS=--keywords` for the per-keyword view, `ARGS=--all` to include
# APPARATUS/BUDGET/STANDING/OTHER, `ARGS=--markdown` for the same table as a
# status page (the go-public form, Joost 2026-09-10). The per-keyword
# SCORED column is step (c) of that item and does not exist yet -- the tool
# says so in its footer rather than letting a blank read as verified.
tiers:
	python3 tools/tier_table.py $(ARGS)

# The same table as a FILE -- docs/tier-status.md, the page to open (or publish).
# Generated; regenerate after any TODO.md edit, never hand-edit.
# Every source a ROM includes is a prerequisite of that ROM, or an edit to it rebuilds nothing.
deps-check:
	python3 tools/check_deps.py --selftest
	python3 tools/check_deps.py

tiers-md:
# 🔴 WRITE TO A TEMP AND MOVE ON SUCCESS. `> docs/tier-status.md` truncates the
# target BEFORE the generator runs, so a non-zero exit leaves an EMPTY file and
# the failure is discovered later, as missing content rather than as an error.
# Not hypothetical: `tier_table.py` REFUSES while the knife pin is stale (which
# is correct of it, and happens on every ROM change), and that refusal emptied
# this file twice -- once to 2 lines, once to 0 -- each time needing a
# `git checkout` to notice and undo. The temp file is in the same directory so
# the move is atomic on the same filesystem.
	python3 tools/tier_table.py --keywords --markdown > docs/.tier-status.md.tmp \
	  && mv docs/.tier-status.md.tmp docs/tier-status.md \
	  || (rm -f docs/.tier-status.md.tmp; \
	      echo "tiers-md: generator FAILED -- docs/tier-status.md left UNCHANGED"; \
	      exit 1)

# D-TIERDOC (Joost, 2026-09-14: "maybe generate the updated tier markdown after
# each iteration before you run the suite?"). docs/tier-status.md is GENERATED and
# NOTHING NOTICED WHEN IT DRIFTED FROM ITS GENERATOR -- 128 green gates said
# nothing while its own header advertised a regenerate command that writes to
# stdout and therefore writes nothing at all. Same class as a fix that falsifies
# the paragraph above the code it adds: no gate reads prose.
# 🔴 IT PROVES THE DOC MATCHES THE GENERATOR, NOT THAT THE PIN IS CURRENT. The
# evidence columns come from build/kwsweep-verdicts.json, which only a kwsweep run
# refreshes; this check would pass on a doc generated from a month-old pin. Making
# the pin current is the WORKFLOW step -- `make kwsweep && make tiers-md` before
# staging -- and that is deliberately not a gate, because a gate that ran kwsweep
# would cost 120 s on every battery to re-derive what the battery already writes.
# ⚠️ IT IS IN `run_gates.POSTCHECKS` AND MUST STAY THERE — it runs SERIALLY AFTER
# THE POOL. `run_gates.main()` OPENS WITH `rm -rf {OUT} build` and puts the kept
# sweep pins back, so it reads them once the pool has finished with the tree.
# --- kwpack-check: basic/kwpack.inc is what tools/gen_kwtable.py makes of basic/kwtable.inc ---
# tests/test_kwtable.py runs the two routines that read it.
kwpack-check:
	python3 tools/gen_kwtable.py --check

# D-SPECMETHOD (2026-11-17): docs/bios/index.md -- every MSX1 BIOS call, its region, level and
# page state (docs/spec-method.md). Generated; the check keeps it from drifting.
bios-spec-index:
	python3 tools/bios_spec_index.py --write

bios-spec-index-check:
	python3 tools/bios_spec_index.py --check

# D-KWSPEC (2026-11-23): docs/keywords/spec-index.md -- every keyword page, its region and its spec state
# (docs/keywords/spec-plan.md). Generated; the check keeps it from drifting.
kw-spec-index:
	python3 tools/kw_spec_index.py --write

kw-spec-index-check:
	python3 tools/kw_spec_index.py --check

# docs/tools.md -- every top-level tools/*.py: its docstring's first sentence and who runs it (make targets,
# calling code). Generated from code, never from prose; the check also refuses a tool with no one-line
# description. <1 s, read-only.
tool-index:
	python3 tools/tool_index.py --write

# The disk ROM's shipped documentation (disk/docs/) links by relative path only inside disk/; everything else is
# a commit permalink, refused when its file has changed since the commit. About 15 s (one git history read per cited file), read-only.
disk-docs-links-check:
	python3 tools/disk_docs_links.py --check

tool-index-check:
	python3 tools/tool_index.py --selftest
	python3 tools/tool_index.py --check

# Assembler warnings: the build writes each image's pasmo output to build/<image>.asmlog and prints only
# the warnings tools/asm-warn-allow.txt does not accept; this fails on any such warning and on an entry that no
# longer warns, so the list only shrinks. Reads the logs of the last build. <1 s.
asm-warn-check: $(RELOC_SYM) $(DISK_ROM)
	python3 tools/asm_warnings.py --selftest
	python3 tools/asm_warnings.py --check

# docs/spec-method.md §3a: every page's EXECUTABLE RULES hold on the reference's own measured
# cases, and each page's rendered rule tables match their rules file. Reads committed evidence only.
# docs/spec-method.md §8 step 2 (2026-11-18): every BIOS spec page AS a gate. Re-runs each page's
# probes on zerobas only (the reference side stays the page's measured values) and requires that the
# rules zerobas fails are exactly the rules its "Differences from the reference" table names: a new
# failure is a REGRESSION, a listed rule that now holds a STALE PAGE. ~8 s (zerobas's boots only).
# SPEC_LIVE_MODS: only those rules modules (`make spec-live SPEC_LIVE_MODS=...`); empty = every page
spec-live: machines
	python3 -u tools/spec_live.py $(SPEC_LIVE_MODS)

spec-rules-check:
	@set -e; for f in probes/bios/spec/*_rules.py probes/basic/spec/*_rules.py; do python3 tools/spec_rules.py "$$f" --check > build/spec-rules.out || { cat build/spec-rules.out; exit 1; }; tail -1 build/spec-rules.out; done

tiers-md-check:
	@if ! python3 tools/tier_table.py --keywords --markdown > build/tier-status.check.md 2> build/tier-status.check.err; then \
	  if grep -q "REFUSING the knife pin" build/tier-status.check.err && grep -q "no longer exists" build/tier-status.check.err; then \
	    echo "⚠️ tiers-md-check: SKIPPED -- the knife pin describes other ROMs (the local run re-pins it when the ROMs change):"; \
	    cat build/tier-status.check.err; exit 0; \
	  fi; cat build/tier-status.check.err; exit 1; \
	fi; \
	if diff -u docs/tier-status.md build/tier-status.check.md; then \
	  echo "tiers-md-check: docs/tier-status.md matches its generator"; \
	else \
	  echo "🔴 tiers-md-check: docs/tier-status.md DIFFERS from its generator -- run \`make tiers-md\` (and \`make kwsweep kwtime\` first if the evidence columns are stale)"; \
	  exit 1; \
	fi

# D-KWCOVER: which of the 159 keywords does the collected battery actually TYPE?
# The capture rides on a normal battery run -- `omsx_repl.run_cases` appends every
# typed line, tagged with its suite -- and the report refuses without one, because
# three scans of the probe sources each returned a plausible wrong answer first.
# The capture rides on the local run's suites (it names each suite in ZEROBAS_KWCOVER_TAG), without the
# static tier, the knives and the slow sweeps. The CI suites run in verify mode there, which boots every
# machine for real, so they type every line. A run of only a few suites collects little and the report
# refuses it (tools/kwcover.py).
kwcover:
	ZEROBAS_KWCOVER=$(PWD)/build/kwcover.tsv python3 tools/local_run.py --no-static --no-knives --no-sweeps
	python3 tools/kwcover.py

kwcover-report:
	python3 tools/kwcover.py $(ARGS)

# D-MARKGATE. TODO.md's header states "EVERY OPEN ITEM CARRIES A PICK-UP MARKER"
# and until 2026-09-05 the only thing that could check it lived in scratchpad and
# NOTHING RAN IT -- so it had failed silently on 2026-08-27, on 2026-09-01 and
# again the day this target was written. 🔴 And the readout that caught those saw
# HALF of the last set: its rule was "a line in the block STARTS with a marker
# emoji", which scores prose ("🙋 NEEDS A DECISION -- the mechanism is Joost's
# call") as a marker and had put an unmarked item INSIDE the 🤖 tally the /loop
# picks from. This target requires the bucket NAME, correctly paired with its
# emoji; the 8 arms include two that go green under the old loose rule.
# <1 s, read-only, no emulator. A unit of the static tier, not a `basic-reloc` step:
# a stale queue marker does not gate ROM correctness.
todo-marker-check:
	python3 tools/check_todo_markers.py --selftest
	python3 tools/check_todo_markers.py

# ONE FILE PER ITEM (2026-11-23, tools/todo_items.py): every stub line in the
# TODO.md skeleton names an item file that exists, every todo/open|done/*.md has
# a stub, and each file's box matches its folder (`[ ]` in open/, `[x]` in done/).
# A stub without a file loses an item silently; a file without a stub is an item
# no tool reads. The pre-commit hook refuses the same on the STAGED tree
# (tools/precommit_generated.py); this is the check of record. <1 s, read-only.
todo-items-check:
	python3 tools/todo_items.py --check

# evidence/INDEX.tsv has a row for every tracked file in evidence/ and none for a file git does not track.
# Regenerate with `python3 tools/evidence_index.py --write`.
evidence-index-check:
	python3 tools/evidence_index.py --check

# D-DEFERPIN. A DEFERRED row is measured, printed and never scored -- so its
# stated REASON is the only thing saying why, and a reason is prose that nothing
# checks. 🔴 Five times now a filed FACE rotted while the row went on diverging,
# invisible to filed-row adjudication (which asks known/unfiled/no-longer-
# diverging, and a row that diverges to a DIFFERENT face is `known`). The face
# now lives in the probe as probe_report.Deferral(reason, side=face, ...), red on
# drift in either direction; this static gate is what stops the next deferral
# being added as a bare string again.
# <1 s, read-only, no emulator.
deferral-pin-check:
	python3 tools/check_deferral_pins.py

# D-PINGATE. `tools/filed-row-known.txt` -- the filed-row adjudication set -- had
# NO GATE, and the entry that owns it said so: "the rule is not carried by
# anything that runs: closing an item does not touch tools/filed-row-known.txt,
# and only --check-orphans notices, and only when someone runs it." It recorded
# that failing three times, once leaving `reqcomma_probe` pinned as outstanding
# correctness debt for a day after its rows had stopped diverging.
# 🎯 The CHECK is not new -- it is filed_row_sweep.check_orphans(), which found
# all three. What was missing was a caller in the battery, and this is it. The
# gate IMPORTS the sweep rather than reimplementing it, so there is one
# definition of "the corpus" and not two free to drift.
# ⚠️ It reads files only; it cannot tell a pin whose rows STOPPED diverging from
# one whose rows still diverge -- that is the sweep's own arm and costs a full
# serial run with the refcache off.
# <1 s, read-only, no emulator.
filed-pin-check:
	python3 tools/check_filed_pins.py

# D-DISKMOUNT. Booting a DISK machine without `diska=` makes
# `OPEN"TS.TXT"FOR OUTPUT AS #1` answer ERR 59 -- which is exactly what a
# channel-ceiling violation looks like, so THE APPARATUS FAULT READS AS A
# LANGUAGE RULE and the probe reports a BASIC finding that does not exist.
# 🎯 The library half was already built (`probe_sides.diska()` /
# `require_disk()`); what was missing was the DENOMINATOR. Measured 2026-09-10:
# of 558 scratch probes, 509 type no drive verb, 46 type one AND mount, 3 are
# excused with a reason, and **0 are unmounted**. The class is empty; this keeps
# it that way for the next probe written at 3am.
# ⚠️ It is a TEXTUAL shortlist and says so on every run: it parses with `ast` so
# docstring prose cannot trip it, and follows one level of imports so a probe
# that mounts through `basic_probe_fldwidth` is not a false hit -- both of which
# were false positives it actually produced before they were fixed.
# <1 s, read-only, no emulator.
disk-mount-check:
	python3 tools/check_disk_mount.py --selftest
	python3 tools/check_disk_mount.py

# Three items filed "and nothing checks it" and each proposed its own cheap
# checker. They are ONE property, not three subjects: a shared helper exists
# BECAUSE the obvious hand-written version was measured wrong, so writing the
# obvious version again re-introduces a defect that has a number attached.
#   PUBLISH  openmsx_paths.publish()      412/1200 concurrent reads torn
#   ROOT     dirname(dirname(__file__))   the tree had voted 190 to 25
#   READER   the echo fence               separated on 4/4 cases
# Every rule states its own denominator; exceptions are pinned WITH a reason in
# tools/chokepoint-allow.txt and may shrink, never grow (a stale pin is RED).
# Unlike citation-check, NOT a `basic-reloc` step:
# none of this gates ROM correctness, and 112 targets depend on that path.
# <1 s, read-only, no emulator. Spec: docs/archive/spec-chokepoint-gate.md.
chokepoint-check:
	python3 tools/check_chokepoints.py

# The boot banner is the one thing no other gate can see: every probe program in
# this tree opens with CLS, which wipes the startup header, so `show_title` could
# stop printing entirely and all 41 gates would stay green. D-MISSOP funded a 5 B
# fix by PROMOTING basic/title.asm out of page 1 -- the one thing that could
# plausibly break was the one thing nothing read. Runs no CLS and asserts the
# header is above the prompt, with the program's own marker as the control that
# separates "header gone" (RED) from "never booted" (rc 2).
# Knife: evidence/banner_knife.py. One boot, ~15 s.
banner-acceptance: machines
	python3 probes/basic/basic_probe_banner.py --gate

# clean removes the gitignored build artifacts only (and cbios/derived/).
clean:
	rm -rf $(BUILD) cbios/derived

.PHONY: all disk disk-ext machines install dist install-openmsx tiers \
        test-dsk unit-test coverage probe bdos-acceptance bdos-cfhost-acceptance diskbasic-acceptance \
        bdos-cbios-selfcheck audit-citations basic-reloc deadcode boot-check \
        string-acceptance time-acceptance \
        battery-membership-check fixture-integrity-check diskmap ram-claim-check \
        ram-map-check ram-map-doc pin-check \
        rigstick rigstick-selftest rigstick-probe \
        asciidigit-acceptance \
        build-assert-check \
        interval-trap-acceptance \
        stackpool-acceptance trapdepth-acceptance trapsvc-acceptance ctlcross-acceptance ctllim-acceptance \
        biosregs-acceptance txtceil-acceptance \
        input-acceptance error-acceptance tabs-acceptance idioms-acceptance prompt-acceptance drawings-acceptance error-trap-acceptance stop-trap-acceptance strig-trap-acceptance key-trap-acceptance sprite-trap-acceptance intarg-acceptance abort-acceptance direct-ctrl-acceptance sound-acceptance play-acceptance play-trace-acceptance beep-acceptance float-acceptance math-acceptance \
        \
        graphics-acceptance kwsweep kwtime fat-error-acceptance \
        logicops-characterize cursor-characterize cursor-acceptance \
        curgeo-characterize curgeo-acceptance expwrap-acceptance posdummy-acceptance errtxt60-acceptance \
        binfre-characterize binfre-acceptance \
        missing-characterize missing-acceptance \
        str-domain-characterize str-domain-acceptance \
        clearpool-characterize clearpool-acceptance \
        width-characterize width-acceptance \
        arrdim-characterize arrdim-acceptance \
        linemax-characterize linemax-acceptance chancost-characterize \
        lnblank-characterize lnblank-acceptance lnblank-echo lnblank-say-acceptance \
        editverb-acceptance lptverb-characterize lptverb-acceptance \
        dskmsg-characterize dskmsg-acceptance \
        runtail-characterize runtail-acceptance runline-acceptance \
        castail-characterize castail-acceptance cas-ascii-acceptance wprotect-acceptance \
        cassave-characterize cassave-acceptance \
        readvar-characterize readvar-acceptance \
        inputary-characterize inputary-acceptance \
        arylv-characterize arylv-acceptance lvsites-characterize \
        lvfix-characterize lvfix-acceptance \
        fldary-characterize fldary-acceptance \
        lrvar-characterize lrvar-acceptance \
        forvar-characterize forvar-acceptance \
        nxlist-characterize nxlist-acceptance \
        nxary-characterize nxary-acceptance \
        tgtspc-characterize tgtspc-acceptance \
        namspc-characterize namspc-acceptance \
        fldwidth-characterize fldwidth-acceptance \
        onerr0-characterize onerr0-acceptance \
        locarg-characterize locarg-acceptance \
        tmfp-characterize tmfp-acceptance \
        penderr-acceptance \
        stmtpend-characterize stmtpend-acceptance \
        screenerr-characterize screenerr-acceptance \
        lineerr-characterize lineerr-acceptance hrun-acceptance strtop-acceptance memedge-acceptance \
        lof-characterize lof-acceptance \
        badfnum-characterize badfnum-acceptance \
        deffn-acceptance deffn-selftest probe-sides-selftest cbios-build-check \
        msgexact-gate msgexact-relock preflight-check latch-check \
        omsx-diag-teeth temp-root-check tracked-inputs-check shared-body-check probe-reach-check citation-check line-citation-check inputs-unchanged-check todo-marker-check todo-items-check evidence-index-check deferral-pin-check filed-pin-check disk-mount-check \
        tool-index tool-index-check disk-docs-links-check asm-warn-check \
        chokepoint-check banner-acceptance hook-equate-check \
        tiers-md tiers-md-check gates-fast clean

# --- the three runs of the test apparatus --------------------------------------
# 1. the pre-commit hook (tools/precommit_bookkeeping.py), on every commit;
# 2. GitHub CI (.github/workflows/ci.yml), on every push: builds, unit tests, citations, the static tier and the
#    recorded suites replayed from tests/recorded/;
# 3. the local run (`make local`, below), on the author's Mac.
#
# `gates-fast` is the static tier of tools/run_gates.py, which GitHub runs on every push. A single suite is `make <name>`.
gates-fast:
	python3 tools/run_gates.py $(GATE_ARGS)

# The local run (tools/local_run.py), before a hand-over: the author's Mac checks what GitHub cannot -- the recorded reference
# answers against the reference machines, the MSX-DOS and other local suites, the knives and tape corpus when the
# ROM changed, kwtime when its pin is a day old. Report only; nothing is pushed.
#   make local LOCAL_ARGS="--only prec-acceptance --no-knives --no-sweeps"
local:
	python3 tools/local_run.py $(LOCAL_ARGS)

.PHONY: local
