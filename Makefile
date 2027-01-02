# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
#
# zerobas: build the ROMs, install them in openMSX, and test them.
#
#   make                 the main ROM of the MSX1 and the disk ROM, in build/
#   make machines        every ROM and every openMSX machine, installed in openMSX's user folder
#   make dist            the package for openMSX, in build/dist/
#   make NAME            one test suite of tests/suites.txt
#   make unit-test       the tests that need no emulator
#
# Needed: pasmo and python3. Start make in the folder of this file.

.DEFAULT_GOAL := all
# a ROM whose recipe failed is not left behind: the next make would take it for a good one
.DELETE_ON_ERROR:

BUILD := build

# --- pasmo ---
# zerobas's pasmo fork when `make pasmo-fork` has built it (the commit in tools/pasmo-fork.pin), else the pasmo on PATH. PASMO=... overrides both.
PASMO_FORK_PIN := $(shell cat tools/pasmo-fork.pin 2>/dev/null)
PASMO_FORK := $(wildcard $(or $(XDG_CACHE_HOME),$(HOME)/.cache)/zerobas/pasmo-$(PASMO_FORK_PIN)/pasmo)
PASMO ?= $(if $(PASMO_FORK),$(PASMO_FORK),pasmo)
# the fork refuses an address that is written twice; the ordinary pasmo does not have the option
PASMOFLAGS ?= $(if $(PASMO_FORK),--no-overwrite,)
# 0.5.3 is the version of the Linux distributions, and the sources have to assemble with it: no IFDEF, no --equ
PASMO_MIN := 0.5.3
PASMO_VERSION := $(shell $(PASMO) 2>&1 | sed -n 's/^Pasmo v\. *\([0-9][0-9.]*\).*/\1/p' | head -n1)
ifneq ($(PASMO_VERSION),)
ifneq ($(PASMO_MIN),$(firstword $(sort $(PASMO_MIN) $(PASMO_VERSION))))
$(error pasmo $(PASMO_VERSION) is too old: zerobas needs pasmo $(PASMO_MIN) or newer -- see QUICKSTART.md)
endif
endif

.PHONY: pasmo-fork
pasmo-fork:
	python3 tools/pasmo_fork.py

# --- the ROMs ---
# A ROM is built again when any source in its folder changed.
# The order: the main ROM first; the disk ROM includes a file of BASIC's RAM addresses that is made from the main ROM's symbols.
ABI_INC   := disk/basic-resident-abi.inc
BASIC_SRC := $(wildcard basic/*.asm basic/*.inc)
DISK_SRC  := $(filter-out $(ABI_INC),$(wildcard disk/*.asm disk/*.inc)) basic/fat-prim-body.inc basic/fat-delete-body.inc
DOS2_SRC  := $(wildcard disk2/*.asm disk2/*.inc) disk2/build.py
CBIOS_SRC := $(shell git ls-files cbios/src cbios/Makefile cbios/version.txt 2>/dev/null)

MAIN_ROM   := $(BUILD)/zerobas-main-eu.rom
DISK_ROM   := $(BUILD)/disk.rom
DISK_SYM   := $(BUILD)/disk.sym
DOS2_ROM   := $(BUILD)/dos2.rom
DOS2TR_ROM := $(BUILD)/dos2_msxtr.rom
# BASIC's part of the main ROM and its symbols, for the layout tools
RELOC_ROM  := $(BUILD)/basic-reloc.rom
RELOC_SYM  := $(BUILD)/basic-reloc.sym

.PHONY: all disk dos2
all: $(MAIN_ROM) $(DISK_ROM)
disk: $(DISK_ROM)
dos2: $(DOS2_ROM) $(DOS2TR_ROM)

$(BUILD):
	mkdir -p $(BUILD)

# the main ROM: C-BIOS's source (cbios/) with BASIC in it
$(MAIN_ROM): $(BASIC_SRC) basic/math-consts.inc basic/math-coeffs.inc $(CBIOS_SRC) tools/build_main.py | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/build_main.py --main
# build_main.py writes these two as well
$(RELOC_SYM): $(MAIN_ROM)
	@python3 tools/asm_warnings.py --show main $(BUILD)/main.asmlog
$(RELOC_ROM): $(MAIN_ROM)
	@:

# the constants of the math functions, which are our own fits
basic/math-consts.inc: tools/gen_math_coeffs.py
	python3 tools/gen_math_coeffs.py --emit
basic/math-coeffs.inc: basic/math-consts.inc ;

$(ABI_INC): $(RELOC_SYM) tools/gen_resident_abi.py
	python3 tools/gen_resident_abi.py $(RELOC_SYM) $(ABI_INC)

$(DISK_ROM): $(DISK_SRC) $(ABI_INC) | $(BUILD)
	$(PASMO) $(PASMOFLAGS) -I disk --bin disk/disk.asm $(DISK_ROM) $(DISK_SYM) > $(BUILD)/disk.asmlog 2>&1 || { cat $(BUILD)/disk.asmlog; exit 1; }
	@python3 tools/asm_warnings.py --show disk $(BUILD)/disk.asmlog
	python3 tools/pad_rom.py $(DISK_ROM) 16384

# the MSX-DOS 2 kernel: 2.20 for a cartridge, 2.31 for the turbo R
$(DOS2_ROM): $(DOS2_SRC) | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 disk2/build.py $(DOS2_ROM)
$(DOS2TR_ROM): $(DOS2_SRC) | $(BUILD)
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 disk2/build.py --kernel 231 $(DOS2TR_ROM)

# the ROMs of the MSX2, MSX2+ and turbo R; one recipe writes them all
$(BUILD)/msx2/main.rom: $(MAIN_ROM) $(DISK_ROM) tools/build_main.py tools/gen_resident_abi.py
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/build_main.py --msx2
# without a rule `make -q` calls such a file up to date, and a test would run an old one
MSX2_UP_ROMS = $(addprefix $(BUILD)/,msx2/logo.rom msx2/cbios-sub.rom msx2+/main.rom msx2+/logo.rom msx2+/cbios-sub.rom msxtr/msxtr.rom)
$(MSX2_UP_ROMS): $(BUILD)/msx2/main.rom ;

# C-BIOS's other ROMs. After the main ROM: two runs of C-BIOS's Makefile at once read each other's half-written files.
CBIOS_ROMS := $(addprefix cbios/derived/bin/,$(shell python3 -c "import sys; sys.path.insert(0, 'tools'); \
                import install_machines as m; print(' '.join(m.CBIOS_ROMS))"))
$(BUILD)/cbios-roms.stamp: $(CBIOS_SRC) | $(BUILD) $(MAIN_ROM)
	python3 cbios/tools/kanji_font.py --selftest
	python3 cbios/tools/kanji_words.py --selftest
	$(MAKE) -C cbios PASMO="$(PASMO)" $(CBIOS_ROMS:cbios/%=%)
	@touch $@

.PHONY: clean
clean:
	rm -rf $(BUILD) cbios/derived

# --- openMSX ---
# Every machine (docs/variants.md), installed again when a ROM or the installer changed.
MACHINE_DISK := zerobas_MSX1_EU_DISK
.PHONY: machines install dist install-openmsx disk-ext release
machines: $(BUILD)/machines.stamp
$(BUILD)/machines.stamp: $(MAIN_ROM) $(DISK_ROM) $(DOS2_ROM) $(DOS2TR_ROM) $(BUILD)/msx2/main.rom $(BUILD)/cbios-roms.stamp tools/install_machines.py \
                         tools/check_isr_page0.py tools/openmsx_paths.py $(wildcard cbios/configs/openMSX/*.xml cbios/configs/openMSX/extensions/*.xml)
	python3 tools/check_isr_page0.py
	python3 tools/check_isr_page0.py --selftest
	python3 tools/install_machines.py
	@touch $@
install: all machines

# the package: the ROMs and the machines, to unpack in openMSX's user folder; `install-openmsx` also does that
DIST_ROMS = $(MAIN_ROM) $(DISK_ROM) $(DOS2_ROM) $(DOS2TR_ROM) $(BUILD)/msx2/main.rom $(BUILD)/cbios-roms.stamp $(DISK_TEST_DSK)
dist: all $(DIST_ROMS)
	python3 tools/make_dist.py
install-openmsx: all $(DIST_ROMS)
	python3 tools/make_dist.py --install

# the disk ROM as an openMSX extension for any MSX1
disk-ext: $(DISK_ROM) tools/make_disk_extension.py
	python3 tools/make_disk_extension.py $(DISK_ROM) $(BUILD)/disk-ext
release: all disk-ext

# --- disks for the tests ---
DISK_TEST_DSK   := disk/test720.dsk
DISK_EMPTY_DSK  := disk/empty720.dsk
ZEROBAS_DOS_DSK := $(BUILD)/zerobas-dos-720k.dsk
# an MSX-DOS disk with COMMAND.COM 1.11, for command111-acceptance; it is Microsoft's, so name your own
CMD111_DSK ?= $(DISKCORPUS_DIR)/msxdos103-cmd111tp.dsk

.PHONY: test-dsk zerobas-dos-disk
test-dsk: $(DISK_TEST_DSK) $(DISK_EMPTY_DSK)
$(DISK_TEST_DSK): tools/make_test_dsk.py
	python3 tools/make_test_dsk.py $(DISK_TEST_DSK)
$(DISK_EMPTY_DSK): tools/make_test_dsk.py
	python3 tools/make_test_dsk.py --empty $(DISK_EMPTY_DSK)
# zerobas-dos's disk: the release that tools/zerobas-dos.pin names
zerobas-dos-disk: $(ZEROBAS_DOS_DSK)
$(ZEROBAS_DOS_DSK): tools/zerobas-dos.pin tools/fetch_zerobas_dos.py | $(BUILD)
	python3 tools/fetch_zerobas_dos.py $@

# --- tests ---
# The suites that start an emulator are in tests/suites.txt. GitHub runs most of them at every push.
.PHONY: unit-test coverage local gates-fast dos2-check
unit-test:
	python3 tests/run.py
# which routines the unit tests reach
coverage:
	python3 tests/coverage.py
# what GitHub cannot run: tools/local_run.py
local:
	python3 tools/local_run.py $(LOCAL_ARGS)
# the checks that start no emulator for a suite, as GitHub's static job runs them: tools/run_gates.py
gates-fast:
	python3 tools/run_gates.py $(GATE_ARGS)
# every test of the MSX-DOS 2 kernel. No -j: some run three emulators at a time themselves
dos2-check: $(shell python3 tools/suites.py kernel) dos2-check-tr dos2-check-second
	@echo "dos2-check: every part agrees with kernel 2.20"

$(BUILD)/suites.mk: tests/suites.txt tools/suites.py | $(BUILD)
	python3 tools/suites.py --mk > $@.$$$$ && mv $@.$$$$ $@
-include $(BUILD)/suites.mk

# --- checks of the ROMs ---
.PHONY: basic-reloc deadcode pin-check diskrom-abi-check diskrom-reach-check disk-standalone-check asm-warn-check redundant-load-check \
        cbios-build-check diskmap
# the layout of both ROMs: every part in its place, the room that is left, no code that nothing calls, and the sources of every claim
basic-reloc: $(RELOC_SYM) $(RELOC_ROM) $(DISK_ROM)
	python3 tools/check_reloc.py $(RELOC_ROM) $(RELOC_SYM)
	python3 tools/pin_plan.py --holes --rom $(RELOC_ROM)
	python3 tools/check_disk_walls.py $(DISK_ROM)
	python3 tools/gen_resident_abi.py --check $(RELOC_SYM) $(ABI_INC)
	python3 tools/check_dead_code.py $(RELOC_SYM) $(DISK_SYM)
	python3 tools/check_cbios_dead.py
	python3 tools/audit_citations.py
	python3 tools/check_citation_paths.py
# the same search for dead code as a report, for a routine that is written before its caller
deadcode: $(RELOC_SYM) $(DISK_ROM)
	python3 tools/check_dead_code.py --report $(RELOC_SYM) $(DISK_SYM)
# the fixed addresses hold what they should, and are on their page
pin-check: basic-reloc
	python3 tools/pin_plan.py --check
diskrom-abi-check: $(ABI_INC) $(RELOC_SYM)
	python3 tools/gen_resident_abi.py --check $(RELOC_SYM) $(ABI_INC)
# what the disk ROM calls in the main ROM does not lead into page 1, where the disk ROM is
diskrom-reach-check: machines
	python3 tools/check_diskrom_reach.py
# the disk ROM builds from disk/ alone, as in C-BIOS
disk-standalone-check: $(DISK_ROM)
	PASMO=$(PASMO) python3 tools/disk_standalone_check.py $(DISK_ROM) $(DISK_SRC) $(ABI_INC)
asm-warn-check: $(RELOC_SYM) $(DISK_ROM)
	python3 tools/asm_warnings.py --selftest
	python3 tools/asm_warnings.py --check
redundant-load-check: $(RELOC_SYM)
	python3 tools/redundant_load_sweep.py
# every ROM of C-BIOS's own Makefile, from a fresh copy
cbios-build-check:
	PASMO="$(PASMO)" PASMOFLAGS="$(PASMOFLAGS)" python3 tools/check_cbios_build.py
# where the disk ROM has room
diskmap:
	python3 tools/disk_rom_map.py

# --- checks of the sources ---
# Each script says at its top what it checks.
.PHONY: alias-order-check dead-alias-check build-assert-check hook-equate-check shared-body-check tracked-inputs-check deps-check \
        ram-claim-check ram-map-check ram-map-doc kwpack-check size-check
# an `equ` that stands for a later label is not used above its line: pasmo 0.5.3 takes it for 0
alias-order-check:
	python3 tools/check_alias_order.py --selftest
	python3 tools/check_alias_order.py
# no `equ` that nothing uses
dead-alias-check:
	python3 tools/check_dead_aliases.py --selftest
	python3 tools/check_dead_aliases.py
# an assertion about the place of a label that can move has its padding
build-assert-check:
	python3 tools/check_build_asserts.py --selftest
	python3 tools/check_build_asserts.py
# BASIC and the disk ROM have the same addresses for the hooks
hook-equate-check:
	python3 tools/check_hook_equates.py
# every .inc file is in a ROM
shared-body-check:
	python3 tools/check_shared_bodies.py
# every file that a ROM includes is in git
tracked-inputs-check:
	python3 tools/check_tracked_inputs.py --selftest
	python3 tools/check_tracked_inputs.py
# every file that a ROM includes makes that ROM again
deps-check:
	python3 tools/check_deps.py --selftest
	python3 tools/check_deps.py
# a comment that calls memory free gives its addresses as numbers
ram-claim-check:
	python3 tools/check_ram_claims.py --selftest
	python3 tools/check_ram_claims.py
# docs/ram-map.md is what the sources say; `ram-map-doc` writes it
ram-map-check:
	python3 tools/ram_map.py --selftest
	python3 tools/ram_map.py --check
ram-map-doc:
	python3 tools/ram_map.py --doc
# basic/kwpack.inc is made from basic/kwtable.inc
kwpack-check:
	python3 tools/gen_kwtable.py --check
# no large file, and no long source file without a reason
size-check:
	python3 tools/check_file_sizes.py --selftest
	python3 tools/check_file_sizes.py

# --- checks of the documents ---
.PHONY: audit-citations line-citation-check doc-link-check disk-docs-links-check session-path-check spec-rules-check spec-live \
        bios-spec-index bios-spec-index-check kw-spec-index kw-spec-index-check tool-index tool-index-check evidence-index-check \
        todo-items-check todo-marker-check
# every claim about an original names its source
audit-citations:
	python3 tools/audit_citations.py $(TARGET)
# no reference by line number
line-citation-check:
	python3 tools/check_line_citations.py --selftest
	python3 tools/check_line_citations.py
doc-link-check:
	python3 tools/check_doc_links.py --selftest
	python3 tools/check_doc_links.py
# the links of disk/docs, which also have to work outside this repository
disk-docs-links-check:
	python3 tools/disk_docs_links.py --check
# no path of a private folder
session-path-check:
	python3 tools/check_session_paths.py --selftest
	python3 tools/check_session_paths.py
# the rule tables in the pages of docs/bios, docs/bdos and docs/keywords are what their rules files say
spec-rules-check:
	@set -e; for f in probes/bios/spec/*_rules.py probes/basic/spec/*_rules.py; do python3 tools/spec_rules.py "$$f" --check > $(BUILD)/spec-rules.out || { cat $(BUILD)/spec-rules.out; exit 1; }; tail -1 $(BUILD)/spec-rules.out; done
# the same rules on today's ROMs
spec-live: machines
	python3 -u tools/spec_live.py $(SPEC_LIVE_MODS)
# the lists that are made from the pages and the tools, and whether they are up to date
bios-spec-index:
	python3 tools/bios_spec_index.py --write
bios-spec-index-check:
	python3 tools/bios_spec_index.py --check
kw-spec-index:
	python3 tools/kw_spec_index.py --write
kw-spec-index-check:
	python3 tools/kw_spec_index.py --check
tool-index:
	python3 tools/tool_index.py --write
tool-index-check:
	python3 tools/tool_index.py --selftest
	python3 tools/tool_index.py --check
evidence-index-check:
	python3 tools/evidence_index.py --check
# TODO.md and the items in todo/
todo-items-check:
	python3 tools/todo_items.py --check
todo-marker-check:
	python3 tools/check_todo_markers.py --selftest
	python3 tools/check_todo_markers.py

# --- checks of the tests ---
.PHONY: battery-membership-check selftest-check probe-reach-check preflight-check hostkill-check temp-root-check disk-mount-check diskdep-check \
        fixture-integrity-check inputs-unchanged-check chokepoint-check refcache-check latch-check deferral-pin-check filed-pin-check \
        knife-guard-check knife-rom-guard-check deffn-selftest probe-sides-selftest
# every check runs somewhere
battery-membership-check:
	python3 tools/local_run.py --check
# every script with a --selftest passes it
selftest-check:
	python3 tools/check_selftests.py --selftest
	python3 tools/check_selftests.py
# every test script is started by something
probe-reach-check:
	python3 tools/check_probe_reach.py
# every script starts openMSX by way of the shared launcher
preflight-check:
	python3 tools/check_probe_preflight.py
# no test stops an emulator that it did not start
hostkill-check:
	python3 tools/check_no_hostkill.py --selftest
	python3 tools/check_no_hostkill.py
# temporary files go to one folder
temp-root-check:
	python3 tools/check_temp_root.py --selftest
	python3 tools/check_temp_root.py
# a test that types a disk statement has a disk in the drive
disk-mount-check:
	python3 tools/check_disk_mount.py --selftest
	python3 tools/check_disk_mount.py
# a test that uses the test disk says so in tests/suites.txt
diskdep-check:
	python3 tools/check_disk_deps.py
# the test disks are as their generator makes them
fixture-integrity-check:
	python3 tools/check_fixture_integrity.py --selftest
	python3 tools/check_fixture_integrity.py
# a test works on a copy of its disk or tape
inputs-unchanged-check:
	python3 tools/check_inputs_unchanged.py --selftest
	python3 tools/check_inputs_unchanged.py --launcher-copy
# a shared helper is used, not copied
chokepoint-check:
	python3 tools/check_chokepoints.py
# the store of the originals' answers never gives an old answer
refcache-check:
	python3 probes/lib/probe_refcache.py --selftest
	python3 probes/lib/probe_refcache.py --maintain
# a key that a test presses arrives once
latch-check: machines
	python3 probes/lib/latch_check.py
# a row that is known to differ has its answer on record
deferral-pin-check:
	python3 tools/check_deferral_pins.py
filed-pin-check:
	python3 tools/check_filed_pins.py
# a script that takes code out of a ROM proves that the code is out
knife-guard-check:
	python3 tools/check_knife_guard.py --selftest
	python3 tools/check_knife_guard.py
knife-rom-guard-check:
	python3 tools/check_knife_rom_guard.py --selftest
	python3 tools/check_knife_rom_guard.py
deffn-selftest:
	python3 probes/basic/basic_probe_deffn.py --selftest
probe-sides-selftest:
	python3 probes/lib/probe_sides.py

# --- measurements ---
.PHONY: tiers tiers-md tiers-md-check kwtime kwcover
# the sheet of BASIC's words; the results of kwsweep and kwtime in build/ are its input
tiers:
	python3 tools/tier_table.py $(ARGS)
# by way of a temporary file: when the tool stops, the page stays as it was
tiers-md:
	python3 tools/tier_table.py --keywords --markdown > docs/.tier-status.md.tmp \
	  && mv docs/.tier-status.md.tmp docs/tier-status.md \
	  || (rm -f docs/.tier-status.md.tmp; \
	      echo "tiers-md: generator FAILED -- docs/tier-status.md left UNCHANGED"; \
	      exit 1)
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
# how fast each statement is, beside the originals
kwtime: machines $(DISK_TEST_DSK)
	python3 probes/basic/basic_probe_kwtime.py --negative --zb-machine $(MACHINE_DISK)
	python3 probes/basic/basic_probe_kwtime.py --zb-machine $(MACHINE_DISK)
# which statements the tests use
kwcover:
	ZEROBAS_KWCOVER=$(PWD)/build/kwcover.tsv python3 tools/local_run.py --no-static --no-knives --no-sweeps
	python3 tools/kwcover.py
