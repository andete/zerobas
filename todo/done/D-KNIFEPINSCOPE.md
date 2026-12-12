- [x] **D-KNIFEPINSCOPE — The knife pin goes stale on any ROM change, so the tier table refuses after most commits**
      🎚️ APPARATUS — knife harness completeness
      🤖 **AUTONOMOUS** — mechanical; filed on Joost's "yes, file the lasting fix too" (2026-12-11).
      📏 WHAT HAPPENS: tools/tier_table.py refuses the knife pin (evidence/kwknife-connected.json) when its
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
      ✅ **BUILT (2026-12-11):** probes/lib/knife_guard.py `scope()` hashes the rows (basic_probe_kwsweep.py), the cut
        rules (kwknife.py), kwtable.inc, stmt_table, ev_ff_argtab and expr.asm's `cp <X>_TOKEN` tests; kwknife.record
        writes it with `measured_rev`; tier_table accepts a pin from another build while the scope matches and says
        so above the rung table ("measured on an earlier build (<rev>)"), and refuses a changed or missing scope.
        Tried on a copy of the pin: the current scope is accepted, a changed one refused. Not tried on a real
        re-run yet: the pin has no scope until the next `kwknife.py --all` / `--allfn`.
      🏁 DONE WHEN: a disk-ROM-only or docs-only commit regenerates docs/tier-status.md without a knife re-run, a
        change to a cut keyword's handler still demands one, and the row-floor refusal is unchanged.
      ✅ **DONE (2026-12-12):** the scope hashes SCOPE_FILES as code (knife_guard.code_text: the Python syntax tree
        without docstrings, assembly without `;` comments), so a comment, docstring, layout edit or a move of a file
        leaves it standing; on 12-12 two commits forced a knife re-run for exactly that. Selftest arms S1-S4; on the
        real files a comment line in kwknife.py kept the scope, a changed kwtable.inc entry and a changed kwknife.py
        expression each changed it. Knives re-run under the new hash (verdicts unchanged). Against the real pin:
        same build accepted; a disk-ROM-only fingerprint change accepted with "measured on an earlier build"; a
        changed scope refused; a 5-row pin refused at the row floor. "A cut keyword's handler" is read as the
        dispatch entry the cut patches (stmt_table, ev_ff_argtab, the `cp <X>_TOKEN` tests): the cut disables the
        dispatch whole, so a handler's body does not decide a verdict.
