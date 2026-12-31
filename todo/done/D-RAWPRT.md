- [x] **D-RAWPRT — With `$F418` set, OUTDLP still expands a TAB and moves LPTPOS**
      🎚️ TIER 4 — programs set it to send a printer their own bytes; a 9 among them comes out as spaces.
      🤖 **AUTONOMOUS** —
      Six originals: with the cell `$F418` (RAWPRT) not 0, `LPRINT` sends every byte as it is, a TAB too, whatever `$F417` says, and LPTPOS stays where it is. Ours doesn't look at the cell.
      ✅ **CLOSED 2026-12-31**: `bios_outdlp` looks at the cell; a CR still sets LPTPOS to 0, as on the six originals: probes/basic/answers/rawprt.bas.
