- [x] **D-TIGHTEN — The tightening items, in order of how many tokens each saves**
      🎚️ OTHER — efficiency of the working process (Joost 2026-12-05: the project ran "loose" too long; tighten it
      "so it runs more efficient"; the items "should be prioritized on impact on the token efficiency of our
      work").
      🔁 **STANDING** — 🧭 JOOST 2026-12-08: "do the remainder gradually as we touch them"; D-FOREIGNBASIC is the focus, to land by 2026-12-13.
        Ranks 1 and 4-7 are done; 2, 3 and 8 are standing rules applied to what a task touches. The order
        below stays as the priority when a task has a choice. Rank = what gets read, times
      how often.
      1. D-STARTUPREAD -- read at the start of every session.
      2. D-COMMENTSTYLE -- every source file opened, every task; biggest files first (disk/kernel.asm);
         D-FILESIZE in the same pass -- a file is cleaned, then split under 1,000 lines.
         🧭 JOOST 2026-12-07: "do 2, but only on disk/kernel.asm as another test" -- done (D-FILESIZE). The comment
         pass on further files waits for his verdict on that test; what needs no comment pass goes on (the
         1,000-line ratchet; kwsweep's row table moved out, 2026-12-07). basic/sysvars.inc, next by size, is 79 %
         comment lines: its comment pass comes first, so it waits too.
         🧭 **JOOST 2026-12-08: "go"** -- the kernel test is accepted; the comment pass runs on, biggest files first (basic/sysvars.inc next).
      3. D-DOCSREF -- spec pages are read whenever their feature is worked on.
      4. D-ITEMTRIAGE, then D-TODOTITLES -- the index and item bodies are read at every pick.
      5. D-TOOLINDEX, then D-TOOLSET -- stops re-deriving tools and writing new one-off scripts. (both done 2026-12-08: docs/tools.md, the job map in docs/dev-workflow.md.)
      6. D-SCRIPTCULL -- every repo grep drags in scratchpad scripts and run outputs. (done 2026-12-08: 3,219 files.)
      7. D-ASMWARN -- noise in every build and gate log (its four odd-instruction warnings go first regardless). (done 2026-12-08.)
      8. D-MAKESLIM -- read only when wiring gates.
      Not an item: the eight stale branches besides main are Joost's call (no token impact).
      Close this when every rank is closed.
      ✅ **CLOSED 2027-01-02**: every rank is closed but the comments and the file sizes, which are items of their own (D-COMMENTSTYLE, D-FILESIZE).
