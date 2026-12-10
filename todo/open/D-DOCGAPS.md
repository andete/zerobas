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
        - [FSIZE](../../disk/docs/bdos/FSIZE.md): a size not a multiple of 128 (rounding); the record size at +14.
        - [FREN](../../disk/docs/bdos/FREN.md): a wildcard set refused part-way (what is left); a write-protected
          disk; an explicit drive byte.
        - [FDEL](../../disk/docs/bdos/FDEL.md): a write-protected disk; an explicit drive byte.
      ➡️ Likely first: FREN / FDEL on a write-protected disk (the everyday error, as D-WPFILE was), with BDOSXW's
        handler; then FMAKE over a file with data (COPY onto an existing name does it).
