- [ ] **D-KNIFEPINSCOPE — The knife pin goes stale on any ROM change, so the tier table refuses after most commits**
      🎚️ APPARATUS — knife harness completeness
      🤖 **AUTONOMOUS** — mechanical; filed on Joost's "yes, file the lasting fix too" (2026-12-11).
      📏 WHAT HAPPENS: tools/tier_table.py refuses the knife pin (scratchpad/kwknife-connected.json) when its
        `rom_fingerprint` differs from the built ROMs, and the fingerprint covers four images (main, sub, disk and
        basic-reloc; tier_table's IMAGES must equal probes/lib/knife_guard.py's). Every change to any of them stales it, a disk-ROM change included, though no knife cuts the disk ROM.
        So docs/tier-status.md is not regenerated after most commits (the precommit says "tier-status refused"), and
        a re-run (`kwknife.py --all` and `--allfn`, ~250 rows each, an emulator run per row) is stale again by the
        next ROM change, usually the same day.
      ➡️ THE FIX: (1) fingerprint only what a knife result can depend on: the main ROM's statement / function
        dispatch tables and the handlers the cuts reach, or at least the main and sub images, not the disk ROM;
        (2) when the pin is older than the build, the tier table shows the knife data with the rev it was measured
        at ("measured at <rev>") instead of refusing, and refuses only past a bound (a cut keyword's handler or a
        table entry changed); (3) the precommit stops reporting tier-status as refused for a pin that is merely
        older. A knife that measures nothing (the row floor) still refuses.
      🏁 DONE WHEN: a disk-ROM-only or docs-only commit regenerates docs/tier-status.md without a knife re-run, a
        change to a cut keyword's handler still demands one, and the row-floor refusal is unchanged.
