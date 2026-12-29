- [ ] **D-DOCGAPS — What the disk ROM's pages list as not yet measured**
      🎚️ TIER 6 — every edge.
      🤖 **AUTONOMOUS** — The pages in [disk/docs](../../disk/docs/README.md) have such a list, 66 lines together: 23 on the BDOS functions, 9 on the BIOS entries, 10 on the hooks, 14 on the fixed addresses, 10 on the overview pages. The page is the list; nothing is kept here.
      Measure on the CF-3300 and ours, then remove the line. Next what a program is likely to meet: `DSKFMT` on a disk with files; the keys Ctrl-S and Ctrl-P at the console functions; a buffer in page 1 at DSKIO.
      A difference that comes out is an item of its own.
