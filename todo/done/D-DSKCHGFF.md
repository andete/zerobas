- [x] **D-DSKCHGFF — DSKCHG NEVER ANSWERS B $FF ("CHANGED"); THE REFERENCE DOES WHEN THE DISK'S MEDIA BYTE IS NOT C**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/disk/DSKCHG.md R-DC-READ (evidence/XDENT3_run1.out XE3 0): DSKCHG ($4013) with C $F8
      on the $F9 disk, at a call that reads: the VG-8020 + NMS 1200 answers B $FF (A $F9, the $F9 DPB, F $38);
      zerobas B 0. A DOS that trusts B 0 keeps its old FAT for a disk of another format. Fix in disk/ with
      D-DSKCHGREGS (compare the disk's media byte with C).
      🔨 **FIXED -- CLOSED (2026-12-03):** dc_unk (now in front of $7F7C, runtime.asm) answers DSKCHG's read with A = the
        disk's media byte, C as entered and B $FF when that byte differs from C, else B 0 (DE = the entry HL + 19 was
        dpb_copy's already). XDENT3 on the CF-3300 row: XE3 0 (C $F8 on the $F9 disk) A $F9, B $FF, C $F8, DE $A413 on
        both ([`XDENT3_cf3300_ff.out`](../../evidence/XDENT3_cf3300_ff.out); predicted: hit). Room: 38 B carved in the $782B..$7F7C region
        (evidence/carve_782b.py@75c35e018), 18 B used here (evidence/dskchgff_edit.py@75c35e018). F and HL stay D-DSKCHGREGS's.
