- [ ] **D-FILESIZE — No source file over 1,000 lines**
      🎚️ OTHER — efficiency of the working process (D-TIGHTEN rank 2, with D-COMMENTSTYLE).
      🤖 **AUTONOMOUS** — the rule is in force; the splits go biggest first, one file per slice.
      🧭 **JOOST 2026-12-05:** "In general I think a source file with more then 1000 lines (comments included) is
        poor form." (Asked about disk/kernel.asm at 10,197 lines.)
      On 2026-12-05, outside scratchpad/: 24 .asm/.inc files over 1,000 lines (59,272 lines together; top:
      disk/kernel.asm, basic/sysvars.inc, sub/graphics.asm, basic/program.asm, overflow/strheap.asm) and 25 .py files
      (44,745 lines; top: tests/test_graphics.py, probes/basic/basic_probe_sysvarsweep.py,
      tools/check_tenant_closure.py). Recount, never quote.
      ➡️ 1. A ratchet in the pre-commit bookkeeping: no new file over 1,000 lines; the list of existing ones
           may only shrink (a reviewed list file, like tools/redundant-load-reviewed.txt).
      ✅ 1. done 2026-12-07: tools/check_file_sizes.py (the pre-commit hook on the staged set, `make size-check`
           on every tracked file) refuses a .asm / .inc / .py outside evidence/ over 1,000 lines unless
           tools/long-files-allow.txt names it, a named file grown past its `max=`, and a stale entry. Knifed:
           a lowered max=, a dropped entry and an entry for a short file each refused.
      ➡️ 2. Per file, biggest first: run the D-COMMENTSTYLE pass first (comment cuts alone bring some under), then
           split at the file's own section boundaries. ROM sources: every image byte-identical before / after;
           where the layout is pinned (the disk ROM) the pieces are consecutive and included in the same order.
           Python: split into a module plus helpers, reusing probes/lib and tools rather than new copies.
      ➡️ 3. disk/kernel.asm first: its sections already fall at about 830-3,000 lines; the 3,000-line
           FSIZE/WRBLK/random-read section needs a second cut.
      ✅ disk/kernel.asm done 2026-12-07: 13 consecutive pieces (disk/kernel*.asm), comment pass on each, every ROM
         byte-identical; a topic index in disk/disk.asm. Regrouping by topic is D-KERNELTOPIC.
      ✅ probes/basic/basic_probe_kwsweep.py, step 1 of 2 (2026-12-07): the SWEEP table (1,000 literal rows) moved into
         probes/basic/kwsweep_rows_1..6.py at its own section headers; the reassembled list equals the old one row for
         row. The probe is at 1,814 lines; its code is the second cut. tools/gate_wt.py keys the knife skip on the
         row files too.
      🧭 **JOOST 2026-12-08:** "I wonder if splitting should be postponed for now?" -- yes: basic/sysvars.inc
        gets its comment pass (D-COMMENTSTYLE), not a split. About 120 tools and probes name the file, and
        tools/check_switch_builds.py and tools/ram_map.py read it as one piece, so a split is its own slice, later.
      🧭 **JOOST 2026-12-08:** "when we split for the 1000 lines rule, it should be logical splits and the 1000 line
        is not a hard rule". A split follows the file's own topics; a cohesive file somewhat over 1,000 lines stays
        whole. The ratchet stays (a listed file may not grow).
      Close when every listed file is either split along its topics or judged cohesive as it is.
