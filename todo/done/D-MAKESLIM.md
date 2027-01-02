- [x] **D-MAKESLIM — The Makefile is about 5,000 lines and 430 targets; keep the ones something reaches**
      🎚️ OTHER — efficiency: D-TIGHTEN rank 8.
      🔁 **STANDING** — 🧭 JOOST 2026-12-08: "do the remainder gradually as we touch them"; D-FOREIGNBASIC is the focus, to land by 2026-12-13.
        Not picked by the loop: the Makefile prose is cleaned as gates are wired. Unblocked 2026-12-08: Joost accepted the D-COMMENTSTYLE test ("go"). The comment pass is
      this item's whole lever (measured below); it runs as D-COMMENTSTYLE reaches the Makefile. Filed on his
      go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 4,985 lines, 431 targets. Plan: list which targets the gates, tools,
      hooks or docs reach (D-TOOLINDEX's map helps); delete the rest; long comment blocks follow D-COMMENTSTYLE.
      Measured 2026-12-08: 5,019 lines, 3,284 of them comment (65 %), 454 blank. A reach survey (targets named
      by `make T` in any tracked file or the memory notes, by a quoted name in tool code or the gate unit lists,
      then closed over prerequisites and recipes) reaches 417 of 431 targets. The other 14 are reached after
      all: seven `*-characterize` targets are the scoped variants of their probes (ONLY= / SIDE= / V=),
      documented in the Makefile's own comments; ram-atlas generates docs/ram-atlas.md; tape-patches is the
      alias for the tape patches; layout-invariant (3) and rigstick-selftest run their tools. So there is
      nothing to delete: the size is the comment prose, which is D-COMMENTSTYLE's pass.
      ✅ **CLOSED 2027-01-02**: the Makefile has about 420 lines. The test suites are in tests/suites.txt, read by make (tools/suites.py writes
      build/suites.mk), by GitHub's jobs and by the local run. Left out: 39 `*-characterize` targets (run the script itself), the hand-written lists
      of source files (a ROM depends on its whole folder) and the targets that only started a script nobody runs by way of make.
