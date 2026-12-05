- [x] **D-HEADERS — EVERY SOURCE FILE'S HEADER DESCRIBES THE CODE AS IT IS NOW**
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
      ✅ **DONE 2026-12-05.** All 142 headers in basic/ disk/ sub/ sub2/ tape/ were read against the code by two
        Sonnet drafters (basic/: 48 rewritten, 34 accurate; the rest: 26 rewritten, 34 accurate), every draft
        reviewed here. The review caught what the drafts still got wrong: the music player cited as `isr_music` /
        `play_service` in three basic/ headers (both gone since the C-BIOS 0.33 rebase handed the player to
        C-BIOS), `pg0_mainrom_*` placed in disk/runtime.asm, a pin address ($3297 for $3283), H.TIMI's target
        (htimi_guard, not htimi_service), "zerobas-sub2" as a ROM, and a false claim about DISKOP_A in
        sub/fatprim.asm. Also fixed while there: disk/pageenv.asm's step-6 block (the slot handlers are page-3
        bridges now, not page-1 code) and the p0_env_tab notes in pageenv.asm and kernel.asm. Every built image
        (the five ROMs, the two .bin, the two tape patches) byte-identical with the parent commit.
        ⚠️ A header's contents list was checked by a script (every quoted name must be a label or equ) and by sampled
        reading; a wrong-but-existing name or a wrong description of a real label passes both.
        Residuals: provenance lines that are now false are filed as D-PROVSTALE (Joost's call: they are
        provenance); orphan comment blocks inside files (biosfnk.asm's entries with no code here, playsvc.asm's
        player model, subromcall.asm's "traps poll, then PLAY") fall under D-COMMENTSTYLE's gradual cleanup.
