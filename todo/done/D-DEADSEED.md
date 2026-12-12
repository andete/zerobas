- [x] **D-DEADSEED — `check_dead_code` stayed green with `fat_io_append` uncalled (not traced)**
      (Found 2026-10-06 by S10.B increment 2.)
      🎚️ APPARATUS — a gate's blind spot, not a keyword defect.
      📏 After `oo_append` stopped calling it, main's `fat_io_append` (89 B of
      page 1, with `fia_walk`/`fia_walked`/`fia_empty`) had no caller anywhere
      in code -- grep found only its own label -- yet `make basic-reloc`'s
      sweep read `main: … -> 0 dead`. Not prose: `external_names` reads the
      code column only, and the disk-side comment that named it was reworded
      first with no change. It was deleted by hand.
      ➡️ **TRACE IT:** restore the block on a scratch build and ask the sweep
      which seed or edge reaches it (it has no `--why`; add one). A seed that
      keeps one dead routine alive keeps others.
      🤖 **AUTONOMOUS** — the sweep's own data settles it.
      ✅ **TRACED AND FIXED (2026-12-12):** on ed213e5c3^ with the last call removed, the sweep read 0 dead because
        `fatprim_bounce`'s span ended in `include "basic/fatiocreate-body.inc"`, whose whole body is
        `IF SUB_BUILD/DISK_BUILD ... ENDIF`: `_last_code` returned the `ENDIF`, `_is_terminator` said "falls through",
        and a phantom edge `fatprim_bounce -> fat_io_append` made the block and `fia_walk` / `fia_walked` /
        `fia_empty` live (main had no such body; its real tail was the `ret` before the includes). Fix 21 in
        tools/check_dead_code.py decides a trailing `ENDIF` by its arms and expands an include in place; an IF that
        opens in an earlier span keeps its edge. It exposed four pinned entries (`ms_ptrfil0`, `ms_crdonz`,
        `ms_namfil`, `ms_xora`) that were live only through phantom edges; `pad_pinned` now reads a pad under
        `IF BASICINT_PINS ... ENDIF`, so they are seeded as what they are. New `--why NAME` prints the chain from a
        seed. On the current tree the dead set is unchanged (0 in main, sub and disk); main's seeds 292 -> 296.
        Selftest `_selftest_conditional_tail` (each fix mutated: it fails).
