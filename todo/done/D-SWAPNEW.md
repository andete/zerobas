- [x] **D-SWAPNEW — SWAP A,B with no B is error 5 on both, but zerobas has created B holding A's value**
      (Found 2026-11-24 by D-KWSPEC's operators unit.)
      🎚️ TIER 6 — after an error; a program that resumes (ON ERROR ... RESUME NEXT) then sees B = A.
      🤖 **AUTONOMOUS** — measured by [`klet.py`](../../probes/basic/spec/klet.py) ->
      [`KLT_run1.out`](../../evidence/KLT_run1.out); rule R-SWAP-NEW on [SWAP.md](../../docs/keywords/SWAP.md):
      KLT FX 38 (`A=1:SWAP A,B`) and FX 50 (`A=1:SWAP A,B,C`): ERR 5 and A 1 on both, B 0 there, 1 here.
      ✅ **FIXED 2026-12-23, and it was the other way round**: the VG-8020 creates B (0) and then raises 5; zerobas created
      nothing, VARPTR(B) failed and the probe read A's bytes ([`swapnew.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/swapnew.out)).
      ➡️ (As filed.) When picked up: SWAP must find the second variable WITHOUT creating it, and raise 5 before writing
      anything. The acceptance is R-SWAP-NEW and the control "the missing second created holding the first's value
      -- zerobas's" in [`klet_controls.py`](../../probes/basic/spec/klet_controls.py).
