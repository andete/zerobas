- [ ] **D-ASMWARN — A clean build prints about 1,060 assembler warnings; a real one drowns**
      🎚️ OTHER — efficiency: D-TIGHTEN rank 7. The first step is correctness, not noise: do it whenever.
      🤖 **AUTONOMOUS** — filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 1,054 "Var X is never used", 4 "looks like a non existent
      instruction", 3 "Switching to 3 pass mode". Plan: (1) read the four instruction warnings -- each is either
      a bug or a construct to rewrite; (2) unused labels: delete the dead ones, keep entry points and pins the
      dead-code check knows about; (3) end state: a clean build prints no warning, and a check keeps it so.
