- [x] **D-ERRHOOKMODE — After an error in SCREEN 2, `H.STKE` and `H.ERRF` find our screen already in text**
      🎚️ TIER 6 — every edge: a program on one of these hooks that looks at the screen mode or draws.
      🤖 **AUTONOMOUS** — `SCRMOD` at both hooks after a syntax error in `SCREEN 2`: 2 on the VG-8020 and the CF-3300, 0 or 1 on ours, which goes back to text before `H.STKE`.
      Also different at `H.ERRF`: DE is the error's number on the originals; ours has only E.
      ✅ **CLOSED 2026-12-29**: on six originals the text screen comes back after `H.ERRF`, for an error and for a break, and `H.ERRP` gets A = 0, DE = the code and a stack two bytes higher than ours had; ours does all of that now ([errmode_probe.out](../../evidence/errmode_probe.out), 42 of 42 in four generations). The cartridge that led here shows a black screen on the originals as well.
