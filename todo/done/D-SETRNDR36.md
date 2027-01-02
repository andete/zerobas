- [x] **D-SETRNDR36 — SETRND CLEARS THE FCB'S +36; BOTH REFERENCES LEAVE IT**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/RECORDS.md R-BR-SETRND3 (evidence/XBREC3_run1.out, run2.out XR3 2 / 6): over $FF
      at +34 .. +36, SETRND through $F37D writes +33 .. +35 (1, 0, 0) and leaves +36 $FF on the VG-8020 + NMS 1200 and
      the CF-3300; zerobas writes +36 0 too. disk/ (bb_setrnd).
      📏 **Through $0005 too (2026-12-02):** BDOSXW `--op2 0x24:fcb2 --fcb2b36 0xFF` (new: the 2nd FCB's +36 preset, +33..35
        $FF): the CF-3300 leaves +36 $FF -- and so did zerobas there, MSX-DOS's own BDOS working on its copy of the FCB
        ([`AE_setrnd_dos.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_setrnd_dos.out); predicted "zerobas writes 0 there": MISS). Only the $F37D path showed the store.
      🔨 **FIXED:** setrnd_body (disk/kernel.asm) no longer stores +36 (3 B freed before $75A5). XBREC1..3 re-run on both
        rows: R-BR-SETRND3 14 -> 2 differing cases -- the two left are case 0, SETDTA's A (D-F37DREGS's) -- R-BR-WORK
        36 -> 30. RECORDS.md rendered, the D-SETRNDR36 row gone, R-BR-SETRND3's last cases under D-F37DREGS.
      ✅ **CLOSED 2026-12-02.**
