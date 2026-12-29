- [ ] **D-STMTCALL — Disk statements called by machine code do not all come back**
      🎚️ TIER 2 — reason: a program that calls a statement of BASIC itself; one such game is known, and it uses `BLOAD`.
      🤖 **AUTONOMOUS** — `BLOAD` and `BSAVE` return to their caller now, as on the originals (evidence/bloadcall_probe.out). KILL, NAME, COPY, FILES, FIELD, DSKO$, LSET and
      RSET still end by setting the stack back and going on with the running program (`fb_stmt_end`, disk/kernel-console.asm). To do: call each through the table of
      statements at $392E from our own machine code, on the originals and on ours, and see which come back.
