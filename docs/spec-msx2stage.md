# Spec — staging C-BIOS's MSX2 / MSX2+ BIOS-call fixes in zerobas (D-MSX2STAGE)

**Status: SUPERSEDED in its build half, to be rewritten under [D-MSX2STAGE](../todo/open/D-MSX2STAGE.md).** Since
the single tree ([docs/variants.md](variants.md)), zerobas builds every C-BIOS main ROM, MSX2 and MSX2+ included, from
its own cbios/ and installs each as `zerobas_CBIOS_<GEN>_<REGION>[_DISK]` (`make machines`): §2's steps 1-4 (a
generation parameter, patch directories, a pinned worktree, `--from-build`) are no longer needed, and the tools §1
names are gone. A fix to C-BIOS is an edit under cbios/src/. The measurement half (§2 steps 5-6, the open questions)
still stands.

Joost, 2026-12-03: *"the prime goal is be able to use zerobas as a staging area for fixes for the msx2 and higher
bios calls, basic comes later."* So this page designs a build that produces **C-BIOS's own MSX2 / MSX2+ ROMs with
zerobas's patches applied**, as openMSX machines the existing MSX2 spec rows can measure. No zerobas BASIC runs on
them yet.

## 1. What exists

- **MSX1 repack.** `tools/build_repacked_cbios.py` applies `cbios-repack/*.patch` to the pinned C-BIOS commit
  (`c0c0b31`) in a throwaway worktree. It builds `cbios_main_msx1_eu.rom`, checks both sha1 pins, and copies the
  ROM and its symbol table. `tools/build_mainrom.py` then splices BASIC and the tape into it. No C-BIOS byte
  lived in the repository then.
- **MSX2 / MSX2+ machines from a checkout.** `tools/install_cbios_msx2.py --cbios <checkout> --tag T` copies
  openMSX's bundled C-BIOS machine configs and points them at a checkout's `derived/bin` ROMs, under the name
  `CBIOS2_<T>_<VARIANT>`.
- **The measurements.** `probes/bios/biosl_run.py --row msx2eu|msx2jp|msx2p|msx2all` runs the BIOS-call rows
  against the Philips NMS 8250, the Sony HB-F900 and the Panasonic FS-A1WSX. The rows' pages are
  [docs/msx2/](msx2/index.md).
- **The work list.** [todo/open/D-CBIOSMSX2FIX.md](../todo/open/D-CBIOSMSX2FIX.md) lists every wrong result.
  Examples: REDCLK's block selection, the TRIGHT / TLEFTC / DSPFNK / DOGRPH / SCANR / SCANL no-ops, CHGCLR's
  masks, WRTVDP's register copies, SETPAG, and SCREEN 2 drawn as multicolour.
- **The precedent.** The MSX1 fixes were staged exactly this way: a patch in `cbios-repack/`, the result measured
  against the VG-8020 and CF-3300, then offered to C-BIOS. C-BIOS took every MSX1 behaviour fix by c0c0b31.
  `callf-frame.patch` (D-CBIOSCALLF) is the one still carried.

## 2. The split

1. **A generation parameter, `GEN`**, defaulting to `msx1`. `make` with no `GEN` builds exactly today's images; a
   gate checks their sha1s.
2. **One patch directory per generation:** `cbios-repack/` stays MSX1, and `cbios-repack/msx2/` holds the MSX2 /
   MSX2+ patches. The MSX2+ ROMs share most sources with MSX2 (the sub ROM's bodies), so a fix to a shared body is
   one patch serving both. A patch that only one generation needs is named for it.
3. **`build_repacked_cbios.py --gen msx2`** builds, in the same pinned worktree, the MSX2 EU / MSX2 JP / MSX2+ JP
   main and sub ROMs (the set `install_cbios_msx2.py` already knows), with `cbios-repack/msx2/*.patch` applied.
   It pins each ROM's sha1 as the MSX1 build does. Output: `build/msx2/<variant>/{main,sub,...}.rom`.
4. **`install_cbios_msx2.py --from-build build/msx2 --tag ZB`** installs them as `CBIOS2_ZB_<VARIANT>`. This is the
   same config surgery as today, with the ROM source being the patched build instead of a checkout.
5. **`biosl_run.py` gains rows `zbmsx2eu` / `zbmsx2jp` / `zbmsx2p`**: the same references against
   `CBIOS2_ZB_*`. A fix is done when its row turns SAME. Today's `msx2*` rows stay, measuring the unpatched
   checkout, so each patch's effect is a before / after pair.
6. **A gate, `msx2stage-acceptance`.** It runs the `zbmsx2*` rows, scored against a pin of the rows that agree.
   A row that newly agrees turns it red until the pin is updated, as `foreignbasic-acceptance` does with its
   OPEN set. Then the list in D-CBIOSMSX2FIX shrinks visibly.

Turbo R: C-BIOS has no turbo R build (its machine configs stop at MSX2+; `install_cbios_msx2.py` lists no turbo R
variant). D-TRSPEC measures the turbo R calls against the Panasonic FS-A1GT. Their fixes would need a C-BIOS
turbo R target first, so they are question 5 below, not part of the first build.

## 3. The order, once approved

1. The parameter and the MSX1 identity check, with no behaviour change.
2. `--gen msx2` builds with an EMPTY `cbios-repack/msx2/`. Its sha1s must equal the stock checkout's build at the
   pin: an empty patch set is an identity.
3. The ZB machines and rows. With no patches they must read exactly as today's `msx2*` rows: a row that differs
   is an instrument fault.
4. The first fix: the smallest row in D-CBIOSMSX2FIX (a no-op call, e.g. TRIGHT). Patch, re-measure, gate.
5. Then the list, one patch per fix, each offered to C-BIOS when it is SAME on all three references. Per the
   inbox HOLD, the C-BIOS session does not start on these first.

## 4. Questions for Joost

**Answered 2026-12-21.** (1) and (2) are settled by D-CBIOSVENDOR: zerobas holds one copy of C-BIOS's source,
based on 0.35 (fde59b7), and the IPS / BPS patches are retired. (3) Yes: the ZB machines carry zerobas's disk ROM.
(4) `msx2stage-acceptance` joins the gate battery once it has rows. (5) Turbo R alongside MSX2: the split plans a
turbo R C-BIOS machine from the start. The patch-set parts of §2 (`cbios-repack/msx2/*.patch`) become edits to the
copy. The questions as asked:

1. **The pin.** The MSX2 ROMs build from the same commit (`c0c0b31`) as MSX1, so one bump moves both. Or should
   MSX2 track C-BIOS's newer `prepare-0.33` head on its own pin?
2. **Shipping.** Is the staging build internal only, or does it ship MSX2 IPS / BPS patches the way the MSX1
   main ROM does?
3. **The disk ROM.** Should the ZB machines carry zerobas's disk ROM? D-DISKMSX2HOST already hosts it on C-BIOS
   MSX2 EU and MSX2+ EU, without BASIC. This would make the MSX2 rows also a disk-host check.
4. **The gate.** Should `msx2stage-acceptance` join the battery once it has rows, or stay a run-on-request
   suite? It boots three references, but the reference cache serves them after the first run.
5. **Turbo R.** Your 2026-12-03 request named turbo R too. C-BIOS has no turbo R target, so staging its fixes
   means building one: a new C-BIOS machine, not a patch. Should that wait until the MSX2 / MSX2+ list is done?
