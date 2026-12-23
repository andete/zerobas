- [x] **D-FORSTEP0 — FOR I=3 TO 1 STEP 0: the VG-8020 loops for ever, zerobas runs the body once**
      (Found 2026-11-25 by D-KWSPEC's flow region.)
      🎚️ TIER 6 — every edge: STEP 0 with the start already past the limit.
      🤖 **AUTONOMOUS** — [`kfor.py`](../../probes/basic/spec/kfor.py) -> [`KFR_run1.out`](../../evidence/KFR_run1.out)
      KFR FX 6 (the guard counts 21 there, 1 here); `FOR I=1 TO 3 STEP 0` loops for ever on both (FX 5). So the
      reference's end test with step 0 is not "past the limit in the step's direction" -- measure STEP 0 with start =
      limit and start below to pin its rule before changing NEXT's test.
      **Pinned 2026-11-25 (KFR FY 4): `FOR I=1 TO 1 STEP 0` also never ends on the reference** (21 runs; zerobas
      agrees there) -- so the law is "STEP 0 never ends", not Microsoft's sign compare (which ends at var = limit,
      the prediction that missed). zerobas's NEXT treats a zero step as a positive one; the fix is NEXT's test only.
      ✅ **FIXED 2026-12-23**: `FOR` and `NEXT` rewritten ([`basic/fat.asm`](../../basic/fat.asm), [`basic/program.asm`](../../basic/program.asm)): the frame keeps which comparison ends the loop; for STEP 0 it is none. All FOR rules hold (KFR FX 6, FY 4).
