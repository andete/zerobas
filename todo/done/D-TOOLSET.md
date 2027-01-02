- [x] **D-TOOLSET — A small set of reusable tools and libraries instead of a new script per question**
      🎚️ OTHER — the apparatus (Joost 2026-12-05: "we should really try to get to a small set of usable tools or
      utility libraries that can get used again and again").
      ⏫ D-TIGHTEN rank 5.
      🤖 **AUTONOMOUS** — the direction is Joost's; each consolidation step is a normal slice.
      Today a question gets a new script: ~700 probes and ~270 knives, much of it repeated setup (boot a machine,
      type a program, read the screen, plant a byte, compare two machines). probes/lib/ (21 modules: omsx_repl,
      omsx_run, probe_report, probe_sides, rigfw, ...) is the start of a library but is not what new scripts reach
      for first.
      Plan: (1) from D-TOOLINDEX and D-SCRIPTCULL, list the recurring jobs (run BASIC on both references and
      zerobas and diff; knife a ROM site and confirm the build changed; profile T-states; read work-area RAM);
      (2) one library entry or one command-line tool per job, documented in the index; (3) new probes and knives
      are written against it -- a new script that repeats library setup is the thing to fix; (4) existing
      callers move over as they are touched (gradual).
      Methods whose only home was a script D-SCRIPTCULL deleted (2026-12-08; read with `git show 5ef2571bc:<path>`):
        - `scratchpad/fullclash_knife.py@5ef2571bc` -- the knife-runner skeleton: hash the ROMs around the cut, refuse a cut that was not built (also usrres_knife.py, drawclamp_knife_run.py) -- a probes/lib knife module.
        - `scratchpad/namegate_blindness.py@5ef2571bc` -- mutation test that a pinned gate face goes red in both directions, incl. pin drift with the ROM asserted identical.
        - `scratchpad/irqlat_probe.py@5ef2571bc` -- frame-interrupt latency, VDP IRQ rise to the Z80 accepting it, PCs named from .sym.
        - `scratchpad/stackattr_probe.py@5ef2571bc` -- write watchpoint under the stack pointer recording the call chain at each new minimum SP.
        - `scratchpad/dosbasic_trace.py@5ef2571bc` -- a slot-qualified PC trace mapped to the nearest label by bisecting the .sym.
        - `scratchpad/prnflag_find.py@5ef2571bc` -- find an unknown RAM cell by snapshot diff minus idle noise (also verifycell_probe.py) -- extends tools/ram_atlas.py.
        - `scratchpad/ramfree_e5ac.py@5ef2571bc` -- "is this RAM range free?": write watchpoint, scripted workload, control POKE -- extends ram_atlas / ram_map.
        - `scratchpad/cb_aligncheck.py@5ef2571bc` -- label-aligned diff of two builds: every changed byte must be an operand pointing at a moved label.
        - `scratchpad/layout_prize.py@5ef2571bc` -- histogram of jp target distances (which jp could become jr) -- extends carve_scout; uses tools/ngram_sweep.py.
        - `scratchpad/carve_legality_sweep.py@5ef2571bc` -- per-label / per-file evictability sweep -- extends carve_scout.
        - `scratchpad/kwdrain_wavsplice.py@5ef2571bc` -- record a tape WAV, splice silence in, replay it on the reference (also kwdrain_wavlead2.py).
        - `scratchpad/repoint_deadlinks.py@5ef2571bc` -- repoint markdown links whose target file no longer exists.
        - `scratchpad/prose_pending_scan.py@5ef2571bc` -- find comments that still call something pending after it landed.
      Step 1 (2026-12-08), the recurring jobs and where each lives now. docs/tools.md lists probes/lib with
      its importers, so the library is in the index new scripts start from:
        - run BASIC on the references and zerobas, compare: omsx_repl + probe_sides + probe_report (exists);
        - boot headless, capture state, read work-area RAM: omsx_run, omsx_repl (exists);
        - tape images and WAVs: cas_encode, cas_decode (exists; the WAV splice method is pinned above);
        - knife a ROM site and prove the build changed: knife_guard (hashes, build, moved, report, an anchored
          cut) -- the line above first said "no library entry", which was wrong: 139 files import it. It lived in
          scratchpad/, outside the index; moved to probes/lib 2026-12-08, with a re-export left at the old path
          for the knives that import it from their own directory;
        - timing a program: omsx_repl's sentinel= stopwatch, the program-written mark in emulated time
          (docs/archive/spec-probe-mark.md), with probe_signal -- kwtime is built on it. "No library entry" was wrong
          here too; only frame-interrupt latency (irqlat_probe above) has no home;
        - is this RAM free / which cell holds X: tools/ram_atlas.py, tools/ram_map.py (exists; the watchpoint
          and snapshot-diff methods pinned above would extend them).
      probes/lib/probe_cart.py is imported and run by nothing, on purpose: it mints the harness's sentinel
      cartridge and is run by hand (tools/probe-reach-allow.txt says so). Keep it.
      Correction 2026-12-08: the knife_guard move's commit says its gate reran the knives; it did not --
      tools/gate_wt.py runs them only when a ROM tree changed, and a change to the knife harness alone
      (knife_key's files) never triggers them. Run by hand afterwards: kwknife --all and --allfn rc 0, the
      pin's content identical (only its timestamp moved). Fixed the same day: gate_wt now runs the
      knives when a knife_key harness file changes too (knife_harness_changed, three selftest arms).
      ✅ **DONE 2026-12-08:** every recurring job in the map has a library entry; the index lists them
      (docs/tools.md) and docs/dev-workflow.md maps job -> library, with the rule that a new script uses it.
      knife_guard moved into probes/lib. Step 4 (existing callers move as they are touched) is a practice,
      not a slice. The 13 pinned methods above stay as the record for when one of those jobs comes back.
