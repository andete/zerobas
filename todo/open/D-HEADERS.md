- [ ] **D-HEADERS — EVERY SOURCE FILE'S HEADER DESCRIBES THE CODE AS IT IS NOW**
      🎚️ OTHER — the documentation deliverable: a stale header is a correctness bug in the docs, and a reader who
      catches one trusts every other comment less.
      🤖 **AUTONOMOUS** — Sonnet may DRAFT each corrected header from reading the file; every draft is reviewed here
      before it lands (headers sit near the clean-room line: they state what the code does, never where an idea
      came from beyond what PROVENANCE.md allows). Comment-only edits: every built ROM byte-identical before / after.
      🧭 **JOOST 2026-12-05:** raised by an outside review (`basic/expr.asm`'s header); "I'll file #1 now either way" --
      filed with his yes to the comment-style rule (D-COMMENTSTYLE).
      📏 FOUND 2026-12-05: `basic/expr.asm` says "16-bit integer expression evaluator", "all arithmetic is unsigned
      16-bit", "a variable is a single upcased letter", and lists a grammar without most operators -- all false now.
      ➡️ STEPS: (1) list every basic/ disk/ sub/ tape/ *.asm / *.inc header; (2) per file, compare the header's claims
      with the code (types, grammar, entry points, what moved elsewhere); (3) rewrite the header in plain prose by
      D-COMMENTSTYLE's rule; (4) byte-identical ROM check per directory.
