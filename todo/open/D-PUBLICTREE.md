- [ ] **D-PUBLICTREE — Prune scratchpad/, rename what stays, tidy the top level: the product first**
      🎚️ OTHER — the public face: 9,375 of 12,166 tracked files are scratchpad/ (measured 2026-12-05; the product
      code is 243 files in basic/ disk/ sub/ tape/).
      🤖 **AUTONOMOUS** — the direction is ruled; every move keeps the evidence links resolving (a resolver refuses
      a dangling link) and is gated by the citation / link checks.
      🧭 **JOOST 2026-12-05:** "3 yes c+a" -- (c) PRUNE scratchpad/ to what something CITES (items, todo/history/,
      docs/, tools, tests; every other file archived out of the tree), then (a) RENAME what stays to an honest name
      (e.g. `evidence/`) and mark it generated in `.gitattributes`; and tidy the top level.
      📏 FOUND 2026-12-05: the top level tracks `zerobas-main-eu.ips` / `.bps` (66 references outside scratchpad/,
      Makefile and CI among them -> e.g. `dist/`); five untracked `scrbaud_*` build logs at the root came from
      `scratchpad/scrbaud_knives.py` -> `knife_guard.build(tag)` writing into the current directory -- a temp-root
      leak `make temp-root-check` did not see (fix the writer, then extend the check).
      ➡️ STEPS: (1) the citation graph: which scratchpad/ files are referenced from anywhere tracked outside
        scratchpad/ (and transitively by those); (2) archive the rest (a tag or branch first, so history keeps them;
        Joost confirms the deletion list before it happens); (3) rename + rewrite every link + `.gitattributes`;
        (4) the top level: patches to dist/, the knife_guard leak.
      ⚠️ **THE SHIPPED DISK DOCS (2026-12-10):** disk/docs/ cites ~300 scratchpad/ logs as commit permalinks
        (`blob/<sha>/scratchpad/...`, tools/disk_docs_links.py). (a) Step (1)'s citation graph must count those
        URLs as citations, or the prune archives the logs the shipped pages rest on. (b) A permalink keeps
        resolving after the rename and the prune (its commit still holds the file), but disk_docs_links calls it
        stale once its path changes after the pinned commit, and `--refresh` then fails on the missing path: the
        check must accept a permalink whose file was later moved or archived (follow the rename, or treat it as
        frozen) before step (3) runs, or the gate goes red on all of them at once. The ~175 `Evidence:
        scratchpad/...` lines in disk/*.asm are rewritten by step (3) with the rest.
      ⚠️ scratchpad/ is where every probe and tool writes today -- the rename must move the WRITERS too, or the next
        probe recreates scratchpad/.
