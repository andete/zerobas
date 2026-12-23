- [x] **D-FORCOMMA — FOR I=1 TO 2 STEP 1,2 raises one syntax error on the VG-8020, two on zerobas**
      (Found 2026-11-25 by D-KWSPEC's goldfish pass 1 over FOR / NEXT.)
      🎚️ TIER 6 — every error: the loop runs the same on both (2 runs, I 3); only the error COUNT differs.
      🤖 **AUTONOMOUS** — [`kfor.py`](../../probes/basic/spec/kfor.py) -> [`KFR_run1.out`](../../evidence/KFR_run1.out)
      KFR FY 16: the reference pushes the frame, then raises 2 once at the comma (RESUME NEXT goes on with the body);
      zerobas raises 2 twice (its count byte 2) -- where the second comes from is not measured yet (ERL would say).
      ✅ **FIXED 2026-12-23**: `FOR` and `NEXT` rewritten ([`basic/fat.asm`](../../basic/fat.asm), [`basic/program.asm`](../../basic/program.asm)): the body starts at the end of the FOR statement, so what does not belong there is one Syntax error (KFR FY 16).
