- [x] **D-PUTMSX2 — With our disk ROM in a real MSX2 or later, PUT reads instead of writing**
      🎚️ TIER 2 — a program loses its data; only with another maker's BASIC (zerobas's own is right).
      📏 **MEASURED** 2026-12-27 ([`dgetverb_probe.out`](../../evidence/dgetverb_probe.out)): on a Canon V-25 `PUT#1,1` gives Input past end. `ms_dget`
      (disk/fat.asm) takes the verb from C, which is $06 / $91 only on MSX1. On all five references the word above the text on the
      stack is $80xx for PUT and $00xx for GET, and since today in zerobas's BASIC too.
      TO DO: take bit 7 of that word (slot 2, `(ix-1)` after `chd_top`); then add the Canon V-25 with `zerobas-disk` to the probe's checked
      machines; the word goes in the table of disk/docs/hooks/H.DGET.md.
      ✅ **DONE** 2026-12-27: `ms_dget` goes by bit 7 of the word; the Canon V-25 is right and is judged in the probe's full run.
