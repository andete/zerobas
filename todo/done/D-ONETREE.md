- [x] **D-ONETREE — One source tree: BASIC assembles inside C-BIOS's build; the overlay merge is retired**
      🎚️ TIER 1 — Joost 2026-12-21, before D-MSX2STAGE (so MSX2 is not built on the overlay machinery).
      🤖 **AUTONOMOUS** — step by step, each step green before the next.
      🧭 **JOOST 2026-12-21** (asked whether the integrated build matched his picture): *"I had assumed we'd end up with
        a full single source tree. Porting fixes back to C-BIOS would perhaps be a bit more involved, but it'll simplify
        zerobas significantly"*; cleanup of the patch-era names: yes; variants: *"the same set of variants as C-BIOS"*;
        a new C-BIOS release *"should provide minimal if any changes as we use zerobas as the staging area"*.
      Today the main ROM is two assemblies stitched by bytes: C-BIOS built by its own Makefile and checked against a
      sha1 pin (tools/build_repacked_cbios.py), BASIC assembled alone against a generated ABI include
      (basic/cbios-abi.inc), then tools/split_islands.py and tools/build_mainrom.py lay BASIC over $2B51 up, put its
      overflow into C-BIOS's padding (islands) and patch vectors and slots (PATCH_SPEC).
      Plan (agreed 2026-12-21):
        1. Build guard: every ROM in C-BIOS's `ROMS` builds from cbios/ at full size, no "64KB limit passed"
           (tools/check_cbios_build.py, `make cbios-build-check`, in the static battery and so in CI). ✅ 2026-12-21.
        2. A build switch (`IF BASIC`) around zerobas's room-making edits in cbios/src (eu-drop-statements,
           eu-drop-dead-strings, dead-bodies-main, banner-in-logo, dadd-slot): with it off, cbios/ builds plain C-BIOS,
           so the whole cbios/ difference from upstream is something C-BIOS can take.
           ✅ 2026-12-21: `MERGED_BASIC`, defined only by two new variants (cbios/src/main_msx1_eu_basic.asm,
           logo_msx1_basic.asm; `make -C cbios merged`, outside `all` and `dist`). Switch on: byte-identical to the
           pinned ROMs (zerobas's machine unchanged). Switch off, with the three fixes and two neutral moves reverted
           in a scratch copy: byte-identical to C-BIOS 0.35 on every variant compared (MSX1 EU/JP/BR, MSX2 EU,
           MSX2+ JP, both logos, sub).
        3. basic/ stays at the top level; C-BIOS's main_*.asm includes it behind the switch. Fixed addresses by
           `org` / `ds $X - $`, each guarded so an overrun fails the build. Retires split_islands, build_mainrom's
           overlay and PATCH_SPEC, cbios-abi.inc / gen_cbios_abi and the basic-reloc image as a separate step.
        4. Move the tooling that reads the merged layout: the wall (`make basic-reloc`), kwknife, latch_check,
           symbol readers, z80flow's program_zerobas.py (its ISLAND_RANGES are stale already).
        5. Cleanup: the sha1 pin goes (the build check plus the recorded tests cover it); cbios-repack/ becomes a
           list of give-backs still in flight, under a plain name.
      📍 2026-12-21, step 3 groundwork: the 139 standard MSX names BASIC and C-BIOS both defined are C-BIOS's
        alone (Joost: no needless duplication): BASIC assembled alone and the sub-ROM include cbios/src/hardware.asm,
        systemvars.asm and hooks.asm; BASIC's notes on those cells stay as `; NAME: note` comments in basic/sysvars.inc,
        which tools/ram_map.py reads with C-BIOS's address (docs/ram-map.md keeps every row); BASIC's CAS_VERIFY cell is CASVFY (C-BIOS
        has a CAS_VERIFY constant); basic/cbios-labels.inc names C-BIOS's labels for the merged build. Found on the
        way: BASIC_ORG $2B51 overwrote 11 bytes of C-BIOS's vdp_bios table (print_error's VDP setup) since step 2 of
        D-CBIOSVENDOR; now $2B5C, ms_todbl moved before $4000 for room. A single assembly's guard catches this class.
      📍 2026-12-21, step 3a: the main ROM is ONE assembly (cbios/src/main_msx1_eu_basic.asm includes basic/main.asm
        after C-BIOS; tools/build_main.py), byte-identical to the two-step merge it replaces; build_mainrom.py and
        build_repacked_cbios.py (and the C-BIOS sha1 pins) are retired. BASIC assembled alone still feeds the layout
        tools (basic-reloc.rom / .sym) and is checked equal to the merged ROM from BASIC_ORG up. ⚠️ Until 3b, the
        islands and vector slots `org` back over C-BIOS's bytes with no check that they land on padding or on the
        slot bytes expected (build_mainrom's refusals): 3b makes each an include at its place in C-BIOS's source.
      📍 2026-12-21, step 3b: ✅ no byte is written twice. C-BIOS's vector table is upstream's again for the vectors
        whose bodies MERGED_BASIC leaves out (SYNCHR, CHRGTR, OUTDO, GETYPR, ISCNTC/CKCNTC, ISFLIO, CALBAS): BASIC's
        entries carry C-BIOS's names (bios_iscntc/isflio/calbas renamed). SETC / OUTDLP (C-BIOS calls its own bodies),
        dadd_slot ($269A, `jp ms_dadd`) and CHPUT's TTYPOS read are IFDEF lines in C-BIOS's source. The three islands
        are files (basic/island-font.asm, island-0160.asm, island-0b18.asm) that C-BIOS's padding sites expand through
        macros the variant defines (C-BIOS's dependency scan reads every literal include line, so C-BIOS's source names
        no zerobas path); an overrun turns C-BIOS's following `ds` negative, which the build refuses. BASIC's build
        switches moved to basic/switches.inc, included before C-BIOS (pasmo refuses an IF on a later symbol). ROM
        byte-identical. Left for step 4: BASIC assembled alone (basic-reloc, islands.asm's orgs and vector copies,
        split_islands, cbios-abi.inc) until the layout tools read the merged build; check_switch_builds flips the
        switches in that standalone build.
      📍 2026-12-21, step 4: ✅ the layout tools read the merged build. build_main writes build/basic-reloc.rom
        (the merged ROM from BASIC_ORG up), build/basic-reloc.sym (the merged symbol table: every BASIC name, same
        values, plus C-BIOS's 616 labels) and build/main.asmlog; no tool needed a change for the extra names (battery).
        asm_warnings takes C-BIOS's own unused names as C-BIOS's. Retired: split_islands.py, the standalone
        basic-reloc assembly. z80flow's program_zerobas.py: BASIC_ORG / island ranges corrected, and it refuses a build
        whose BASIC_ORG or pad_font moved. Still standalone: BASIC assembled alone is what the emulator-free unit tests
        (tests/) run, checked equal to the merged ROM's BASIC; it keeps basic/islands.asm's orgs, cbios-abi.inc /
        gen_cbios_abi and check_switch_builds' build. Moving the tests onto the merged ROM (real C-BIOS under them)
        retires those; that is step 5's first part.
      📍 2026-12-21, step 5a: ✅ BASIC is assembled only inside C-BIOS. The unit tests run the merged main ROM
        (tests/msxtest.py assemble_main, loaded at $0000: real C-BIOS under every routine; 110/110); the speed
        tests' older trees still build BASIC alone (msxtest.image_base). pin_plan, check_switch_builds and
        probes/disk/bas_tokenise assemble the merged ROM; check_dead_code walks it, BASIC's files only, and takes
        every BASIC label C-BIOS's source names as a root. Retired: basic/islands.asm, basic/cbios-abi.inc,
        basic/cbios-labels.inc, tools/gen_cbios_abi.py (and cbios-abi-check), build_main' standalone check.
        Found by check_switch_builds: with any switch off ms_dadd (under BASICINT_PINS) was missing for C-BIOS's
        dadd_slot; an ELSE arm defines it. Next, step 5b: cbios-repack/ goes (licence to the top level, the
        how-to into cbios/UPSTREAM, the edit table dropped, links repointed at the source); then patch-era names.
      📍 2026-12-21, step 5b: ✅ cbios-repack/ is gone (Joost: "why is this still needed at all?"). C-BIOS's
        licence is LICENSE.C-BIOS at the top (make_dist ships it); cbios/UPSTREAM says how to follow C-BIOS and give
        back, and that MERGED_BASIC marks the edits that only make room for BASIC; the edit table is dropped
        (`git diff` against the base is the list). Live mentions of retired patches say "now in C-BIOS" (every patch
        outside the carried set was retired because C-BIOS took it) or name the C-BIOS source of a carried edit.
        Left as history: dated specs, evidence scripts, done-item notes. Next, 5c: patch-era names.
      📍 2026-12-21, step 5c: ✅ tools/build_patches.py is tools/build_main.py (it builds no patches);
        docs/cbios-repack-provenance.md is docs/cbios-provenance.md. The make targets keep their names
        (repack-main, machines, ...): asked Joost.
      Disk ROM (Joost 2026-12-21, asked whether disk/ moves into cbios/src/disk): *"Disk has been made from scratch
        in zerobas. It makes sense it owns it."* So disk/ stays zerobas's own tree; C-BIOS keeps taking it by tag
        (cbios-disk-rom-N) into its src/disk, and cbios/ here leaves src/disk out.
      Variants: every C-BIOS variant builds from cbios/ (step 1); BASIC merges into MSX1 only. BASIC on MSX2 is a
      later item (D-MSX2STAGE's scope is BIOS calls, "basic comes later").
      ✅ **Step 6, the variants (Joost 2026-12-21, docs/variants.md):** one installer, tools/install_machines.py, one
        table: the product zerobas_MSX1_EU[_DISK], 24 C-BIOS staging machines zerobas_CBIOS_<GEN>[_<REGION>][_DISK]
        built from cbios/, the CF-3300 rig and the zerobas-disk extension; `make machines` installs them all. The
        three old installers, tools/cbios-nobasic.pin, the repack-* targets and the two probe-only machines are gone;
        docs/disk/port-readiness.md folded into cbios-integration.md. Leftover wording: D-LIVEDOCSWEEP.
      ✅ CLOSED 2026-12-22: every step is done, and the leftover wording went with D-LIVEDOCSWEEP.
