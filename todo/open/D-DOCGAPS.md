- [ ] **D-DOCGAPS — What the disk ROM's pages list as not yet measured**
      🎚️ TIER 6 — every edge.
      🤖 **AUTONOMOUS** — 67 pages in [disk/docs](../../disk/docs/README.md) have such a list, 84 lines together: 39 on the BDOS functions, 9 on the BIOS entries, 12 on the hooks, 14 on the fixed addresses, 10 on the overview pages. The page is the list; nothing is kept here.
      Measure on the CF-3300 and ours, then remove the line. Next what a program is likely to meet: `DSKFMT` on a disk with files; the volume label; `LOC` and `LOF` of a random file.
      A difference that comes out is an item of its own.
