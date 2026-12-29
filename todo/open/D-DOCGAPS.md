- [ ] **D-DOCGAPS — What the disk ROM's pages list as not yet measured**
      🎚️ TIER 6 — every edge.
      🤖 **AUTONOMOUS** — 70 pages in [disk/docs](../../disk/docs/README.md) have such a list, 94 lines together: 47 on the BDOS functions, 9 on the BIOS entries, 14 on the hooks, 14 on the fixed addresses, 10 on the overview pages. The page is the list; nothing is kept here.
      Measure on the CF-3300 and ours, then remove the line. First what a program is likely to meet: `FDEL`, `FREN`, `WRRND`, `WRBLK` and `WRZER` on a write-protected disk; a drive number in the FCB for `FMAKE`, `FREN` and `FDEL`; `DSKFMT` on a disk with files.
      A difference that comes out is an item of its own.
