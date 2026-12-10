- [ ] **D-DOCGAPS — Gaps found while writing the disk docs: what no measurement covers yet**
      🎚️ TIER 6 — every edge; a line moves up when a program is found to depend on it.
      🤖 **AUTONOMOUS** — each line is a black-box measurement against the CF-3300 (and the NMS 1200 where it has a
        probe row), then a gated row, then the page's "Not yet measured" line goes.
      🧭 JOOST 2026-12-10: "Any gaps we find while documenting should be filed?" -- yes. D-DISKROMGUIDE writes a page's
        "Not yet measured" list only after checking the spec pages, the `bdos-acceptance` rows and the items (open
        and done); every line left on a page is a line here, by page. A page's list and this item must agree.
      **bdos/** (first batch, 2026-12-10):
        - [FMAKE](../../disk/docs/bdos/FMAKE.md): FMAKE over a file that holds data -- are its clusters freed? (Ours
          truncates.) An explicit drive byte in +0.
        - [FOPEN](../../disk/docs/bdos/FOPEN.md): over an FCB pre-filled with other bytes; a middle extent of a file of
          three extents or more.
        - [FCLOSE](../../disk/docs/bdos/FCLOSE.md): of a file never opened.
        - [SFIRST](../../disk/docs/bdos/SFIRST.md): volume labels, directories, other attributes.
        - [SNEXT](../../disk/docs/bdos/SNEXT.md): without SFIRST first; after the FCB changed; after another file
          call between them.
        - [FREN](../../disk/docs/bdos/FREN.md): a wildcard set refused part-way (what is left); a write-protected
          disk; an explicit drive byte.
        - [FDEL](../../disk/docs/bdos/FDEL.md): a write-protected disk; an explicit drive byte.
      **bdos/**, the record functions (2026-12-10):
        - [WRSEQ](../../disk/docs/bdos/WRSEQ.md): inside a file (overwriting); a record size other than 0 at +14.
        - [RDSEQ](../../disk/docs/bdos/RDSEQ.md): a partial last record (the DTA's tail); past the first extent.
        - [SETRND](../../disk/docs/bdos/SETRND.md): past the first extent.
        - [RDRND](../../disk/docs/bdos/RDRND.md): record numbers with +35 / +36 set.
        - [WRRND](../../disk/docs/bdos/WRRND.md): the cluster words after a write to a multi-cluster file; a
          write-protected disk.
        - [RDBLK](../../disk/docs/bdos/RDBLK.md): a read crossing from a held WRSEQ sector into the disk.
        - [WRBLK](../../disk/docs/bdos/WRBLK.md): a write refused part-way on a write-protected disk.
        - [WRZER](../../disk/docs/bdos/WRZER.md): a full disk; a write-protected disk.
      ➡️ Likely first: FREN / FDEL on a write-protected disk (the everyday error, as D-WPFILE was), with BDOSXW's
        handler; then FMAKE over a file with data (COPY onto an existing name does it).
