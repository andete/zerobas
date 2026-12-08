- [x] **D-TWOVARIANT — "Best with sub ROM" and "good without sub ROM": an idea, not a plan**
      (Joost's idea of 2026-10-21, not a plan.)
      🎚️ BUDGET — a possible future direction for ROM size.
      🙋 **NEEDS-JOOST** — *"It may even be interesting to eventually have two variants of
      zerobas: the "best with sub rom" and the "good without sub rom""*, after ruling
      that the fast string collector stays while the sub ROM exists. If it comes: build
      switches choosing the compact piece (a reference-shaped collector -- measured
      quadratic on the VG-8020, D-ROMSIZE (2) -- packed floats, fewer fast paths), on
      the diskless target's model (its own machine and gate), with the variant built
      and gated from day one: a switch nothing builds stops working
      (`make switch-build-check`'s history).
      ✅ **CLOSED 2026-12-08 (Joost):** "D-TWOVARIANT: close". The diskless target already covers the case that mattered.
