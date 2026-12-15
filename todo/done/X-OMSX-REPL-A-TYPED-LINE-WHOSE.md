- [x] **omsx_repl: a typed line whose chunk ends on a backslash breaks the Tcl brace quoting**
      🎚️ APPARATUS —
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      `slot()` braces each chunk (`{text}`), and a chunk ending on a backslash escapes its own
      closing brace: the run dies at boot with "missing close-brace" and reads as MISSING.
      Whether a line hits it depends only on where MAX_DIRECT cuts; slotregs' SLOTCALC
      (`P\16`, `P\64`) is safe by its lengths today. Fix: split so no chunk ends on `\`
      (Tcl byte-identical for every line that does not).
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ FIXED (2026-12-15): any text ending on an odd run of backslashes broke, not only a cut chunk (`PRINT 17\4:REM \`
      as well). `slot()` now sends its last backslash as a `<BS>` placeholder through the same `string map` the CR lines
      use; the pair is added only when used, so every other line's Tcl is byte-identical. Checked on the emulator: that
      short line and a long one whose first chunk MAX_DIRECT cuts on `\` both arrive intact.
