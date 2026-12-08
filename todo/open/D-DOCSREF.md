- [ ] **D-DOCSREF — Split docs into reference (current behaviour) and history; reference pages stay terse**
      🎚️ OTHER — efficiency: D-TIGHTEN rank 3.
      🤖 **AUTONOMOUS** — gradual, like D-COMMENTSTYLE; filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 861 committed docs/*.md, about 235,000 lines; 351 spec pages. Many
      specs describe finished work and carry the same slice-by-slice history the comments had.
      Plan: mark each page reference or history; a reference page says what the code does now, terse, each fact
      once, evidence cited in a few words; a history page moves to an archive nothing reads by default. Start
      with the pages most often cited by source comments and items.
      Slice 1 (2026-12-08): docs/archive/ is the archive, with a README saying what it holds. First pages: the
      three lean-retire specs (S1-S3, landed 2026-07-29), cited 186 times from code and docs; every citation
      repointed, the relative links inside them fixed, the broken-link count of every touched page unchanged,
      the ROMs byte-identical. The current fact they carried for the unit tests -- `rom_base` has no default --
      is now in tests/README.md, whose first example had omitted it (it would raise a TypeError). Next, by
      citation count: docs/spec-basic-mathpack-slice2.md, docs/spec-diskcode-eviction.md (disk/docs),
      docs/spec-basic-nodisk.md. Found on the way: about 3,300 relative links in docs/TODO-done.md are written
      from the repository root and resolve from nowhere.
