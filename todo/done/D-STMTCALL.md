- [x] **D-STMTCALL — Disk statements called by machine code do not all come back**
      🎚️ TIER 2 — reason: a program that calls a statement of BASIC itself; one such game is known, and it uses `BLOAD`.
      🤖 **AUTONOMOUS** — `BLOAD` and `BSAVE` return to their caller now, as on the originals (evidence/bloadcall_probe.out). KILL, NAME, COPY, FILES, FIELD, DSKO$, LSET and
      RSET still end by setting the stack back and going on with the running program (`fb_stmt_end`, disk/kernel-console.asm). To do: call each through the table of
      statements at $392E from our own machine code, on the originals and on ours, and see which come back.
      ✅ **CLOSED 2026-12-29**: on the originals KILL, NAME, COPY, FILES, LFILES, FIELD, LSET, RSET and DSKO$ all go back to their caller; ours do now too, in the disk ROM and in the MSX-DOS 2 ROM, where BLOAD and BSAVE did not either ([stmtcall_probe.out](../../evidence/stmtcall_probe.out)). The return address comes from the statement's own hook; the originals' table is not read.
