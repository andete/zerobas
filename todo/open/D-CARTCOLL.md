- [ ] **D-CARTCOLL — A second cartridge collection: 2,958 images, start them on ours and on a real machine**
      🎚️ TIER 1 — happy path: a cartridge that does not start is the first thing a user notices.
      🤖 **AUTONOMOUS** — Joost has a new private collection (2026-12-29): 2,539 images for the MSX1 (269 of them hacks), 415 for the MSX2
      (36 hacks), 2 for the MSX2+ and 2 for the turbo R. Its place and the names in it stay out of the repository.
      📏 [`cartcorpus_run.py`](../../probes/programs/cartcorpus_run.py) does this: each image on our machine and on a real one, the screen
      read every three seconds; `CARTCORPUS_DIR` says where, `--set` which generation.
      First leave out what the earlier collection had and what is there twice (the same checksum). Then the originals, the hacks last.
      WORSE is ours to repair; a cartridge that fails through its own fault is noted, and that is acceptable, as for the disks (D-DISKRUN).
      It is a long run: in a copy of the tree, in parts, next to other work.
