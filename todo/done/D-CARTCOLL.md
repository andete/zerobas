- [x] **D-CARTCOLL — A second cartridge collection: 2,958 images, start them on ours and on a real machine**
      🎚️ TIER 1 — happy path: a cartridge that does not start is the first thing a user notices.
      🤖 **AUTONOMOUS** — Joost has a new private collection (2026-12-29): 2,539 images for the MSX1 (269 of them hacks), 415 for the MSX2
      (36 hacks), 2 for the MSX2+ and 2 for the turbo R. Its place and the names in it stay out of the repository.
      📏 [`cartcorpus_run.py`](../../probes/programs/cartcorpus_run.py) does this: each image on our machine and on a real one, the screen
      read every three seconds; `CARTCORPUS_DIR` says where, `--set` which generation.
      First leave out what the earlier collection had and what is there twice (the same checksum). Then the originals, the hacks last.
      WORSE is ours to repair; a cartridge that fails through its own fault is noted, and that is acceptable, as for the disks (D-DISKRUN).
      It is a long run: in a copy of the tree, in parts, next to other work.
      📏 The run (2026-12-29): the images the earlier collection did not have, each on our machine and on an original. Worse on ours, by group:
      43 made from a BASIC program with one compiler (they end at our prompt); 44 with a BASIC error where the original goes on; 15 an empty
      or broken screen; 10 that start again and again; 4 a scrambled picture; 3 that bring a maker's Disk BASIC along; 30 only on a later
      generation.
      🔧 The 43 call addresses in the BASIC ROM. Built: `$629A` (`CLEAR` as `RUN` does it), `$7E6B` (`MAXFILES`), `$5F5D` (find a variable),
      `$401B`; `PLAY` lets the interrupts on again. Our answers are those of six originals:
      [cartentry_probe.out](../../evidence/cartentry_probe.out). 28 of the 43 are now as the original, or both run on.
      Of the 44, two stopped because of the start-up, repaired: one takes its entry in `SLTATR` from the stack when its INIT is called
      ([initstack_probe.out](../../evidence/initstack_probe.out)), the other calls `$0040` for `DISSCR`. Three more ran with `$5F5D`; two wait
      for `$7810` (which event a word names).
      🔧 Then the rest of the addresses: `$0BF2` / `$0B98`, `$26FA`, `$3425`, `$3426`, `$4D86`, `$7810` and the drawing addresses `$57F5`
      `$58FC` `$5912` `$58C1` `$59E3` `$5B19`: [cartentry2_probe.out](../../evidence/cartentry2_probe.out). None of the 43 is worse than on
      the original now: 29 images of the 48 looked at show the same screens, 16 run on both, 3 on neither. A number with zeros in front
      and an E format (`^^^^`) still gives another text through `$3426`; no cartridge asks for it.
      Five of them write text in `SCREEN 2`: their routine on `H.CHPU` comes back behind `CHPUT`'s test of the screen mode, five bytes on,
      and `POSIT` must go through `CHPUT` for it, as `ESC Y`. Both are so now, and the five show the original's screens.
      🔧 One cartridge clears with bit 7 of `NLONLY` set, which leaves all files open; `LOAD` and `RUN` with `,R` use the same bit. Built:
      [nlonly_probe.out](../../evidence/nlonly_probe.out). Files now also close from the highest number down, as on the originals.
      📏 Not a fault of ours: one game made for Japanese machines stops at `PRINT USING"@"` on the VG-8020 too; one leaves its interval trap
      on at the game-over screen and stops on the original as well, only later; one adds numbers to the BIOS's letter shapes and goes over 255
      with our own letters.
      ✋ One game looks for the slot of the BASIC ROM by the first three bytes of Microsoft's, at `$4000`, which its own code names. Joost
      (2026-12-29): we don't copy them; the game counts as broken.
      Still open: one that leaves its `SCREEN 2` picture after 18 seconds where the original stays, one whose music routine goes wrong, and
      the ones on later generations; then the whole set once more.
      ✅ **CLOSED 2026-12-29**: the run is done; what it left has items of its own: [D-CARTSCREEN2](../open/D-CARTSCREEN2.md), [D-CARTMUSIC](../open/D-CARTMUSIC.md), [D-CARTLATER](../open/D-CARTLATER.md).
      The next run is [D-COLLAGAIN](../open/D-COLLAGAIN.md).
