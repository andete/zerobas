- [x] **D-DOCCELLS — Twelve hooks and 43 work-area cells are only in the generated memory map**
      🎚️ TIER 5 — finding what a hook or a cell is for.
      🤖 **AUTONOMOUS** — text only. Hooks: H.SETF H.MERG H.SAVE H.RSLF H.SAVD H.DEVN H.DSKC H.DOGR H.MAIN H.SNGF H.TRMN H.ISMI. Cells: mostly BASIC's own (`TEMP2`, `OLDTXT`, `SAVTXT`, `PRMFLG`, `FUNACT`, `MCLTAB`, …).
      Wanted: a line each on [extension-hooks.md](../../docs/concepts/extension-hooks.md) and [memory-map.md](../../docs/concepts/memory-map.md), with what ours does with it; a hook ours never calls says so.
      ✅ **CLOSED 2027-01-02**: the cells were not in the generated [list](../../docs/ram-map.md) either, which had only those with a note in BASIC's or the disk ROM's source. It now takes the others from C-BIOS's definitions, 560 addresses in all. The hooks are on [extension-hooks.md](../../docs/concepts/extension-hooks.md); H.DEVN and H.SNGF are called by nobody.
