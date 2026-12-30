- [x] **D-CONOUTTAB — CONOUT from BASIC left the TAB in A instead of 0**
      🎚️ TIER 6 — reason: only a program that reads A after printing a TAB through `$F37D`.
      🤖 **AUTONOMOUS** — All six originals answer 0, under MSX-DOS and from BASIC; ours did so only under MSX-DOS.
      ✅ **CLOSED 2026-12-30**: `$F37D` uses `conout_body` ([disk/kernel-console.asm](../../disk/kernel-console.asm)) itself; check: [conout_edge.bas](../../probes/basic/answers/conout_edge.bas).
