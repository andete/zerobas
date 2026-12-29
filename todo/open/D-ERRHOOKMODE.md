- [ ] **D-ERRHOOKMODE — After an error in SCREEN 2, `H.STKE` and `H.ERRF` find our screen already in text**
      🎚️ TIER 6 — every edge: a program on one of these hooks that looks at the screen mode or draws.
      🤖 **AUTONOMOUS** — `SCRMOD` at both hooks after a syntax error in `SCREEN 2`: 2 on the VG-8020 and the CF-3300, 0 or 1 on ours, which goes back to text before `H.STKE`.
      Also different at `H.ERRF`: DE is the error's number on the originals; ours has only E.
