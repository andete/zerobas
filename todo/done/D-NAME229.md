- [x] **D-NAME229 — A file whose name begins with character 229 (な) is lost as soon as it is closed**
      🎚️ TIER 5 — reason: the file's data is gone and its clusters stay taken, but only for names with that first character
      🤖 **AUTONOMOUS** —
      229 (`$E5`) in the first byte of a directory entry marks a deleted file. All six originals write 5 there for such a name; ours writes 229
      ([name229.out](../../evidence/name229.out)). Finding the file again works only on the HB-F700P: the other five read another file for it.
      Ours should do as the HB-F700P: 229 becomes 5 on the way to the disk and in a search, and 5 becomes 229 in what SFIRST and SNEXT give back.
      `name_set` (disk/kernel-basent.asm) sees every name that is searched and `FMAKE` writes from its buffer, so about 13 bytes there keep the file; FREN's old and new
      name and SFIRST's answer take about 12 more. `k5604_body` has the same test already. The disk ROM is full: room first (`tools/placer.py --need`).
      ✅ **CLOSED 2026-12-31**: done as the HB-F700P does it ([fcbname229.out](../../evidence/fcbname229.out)). The room came from one shared ending for the three places that take a new cluster.
