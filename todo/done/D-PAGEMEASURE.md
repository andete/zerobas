- [x] **D-PAGEMEASURE — Readings the stale-comment sweep could not settle without an emulator run**
      🎚️ OTHER — docs: a comment or doc claim that only a measurement can confirm or correct
      🤖 **AUTONOMOUS** — each is one probe run on the VG-8020 and zerobas, then the edit the result calls for.
      ✅ **ALL MEASURED 2026-12-23** ([`pagemeasure.out`](../../evidence/pagemeasure.out)): `&O177777` is -1; an empty FOR runs its
      body once; RG1SAV is $E0-$E3 in SCREEN 1 and 2, $E8-$EB in SCREEN 3; COS beyond 1.57E14 is 0 on both; `EXP(-1E30)` is the
      documented R-EXP-HUGE; a program goes on after CSAVE and ends at SAVE "CAS:"; DSKF(0) on test720.dsk is 706 on both and a
      GET past the end is error 55 below and above 64 KB (CF-3300 the same); d.n4 closed with the FN blocks on the stack;
      txtceil-acceptance passes. No behaviour differs beyond the documented ones; the texts are corrected.
      Left from D-PAGEDEBT (2026-12-12):
      - `basic/PROVENANCE.md` ~558: `a=&o177777` reads 65535; `&H8000` and above read negative, so it is likely -1.
      - `FOR I=1 TO 0`: tools/kwforms.py's FOR note says the body runs once.
      - `DSKF(0)` on a fresh copy of disk/test720.dsk: 706 on both machines (kwdoc_dskf.out) vs 707 in the kwsweep
        `dskf` note (probes/basic/kwsweep_rows_4.py) and D-KWDISK / D-DSKFDRV: which image or which count differs.
      - probes/basic/basic_probe_editverb.py `screen_rows` docstring: column 2 vs 1, the broken "(, where"
        fragment, and "zerobas shows no function-key row" (KEY ON reserves the line now).
      - docs/archive/spec-basic-graphics-g7.md §5 vs g8 (evidence/g8_vdp_notes.md@a5bdd1314): RG1SAV's high bits for SCREEN 2,n.
      - A GET past the end of a random file over 64 KB (the old 1..255 record cap): blanks or error 55.
      - `EXP(-1E30)`: 6 on both (ngram14 §5) vs 0 below 1E-129 (D-EXPBAND).
      - `COS` beyond ~1.57E14: VG-8020 0, zerobas 1, with no item.
      - CSAVE inside a program: D-KWTAPE2 "ends it" vs tapetail's `csaveok`.
      - FN's `d.n4` error 7 (measured 2026-09-09, before D-SPMERGE).
      - Makefile `txtceil-acceptance`: whether `crf-oomsay` / `crf-oomlst` now agree with the reference.
      - disk/kernel-rdblk.asm ~592: "the 35 slots the CF-3300's disk ROM claims" next to 36 hookrow lines.
