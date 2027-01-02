- [x] **D-DOCLINKS — About 3,400 relative links in docs/ and 900 in scratchpad/ markdown do not resolve**
      🎚️ TIER 6 — doc debt, no behaviour.
      🤖 **AUTONOMOUS** — mechanical rewrite plus a checker; nothing to ask. Measured 2026-11-23 with `python3 evidence/linkscan.py@a5bdd1314` (strips `:line`
      suffixes, skips code spans): of 5,906 broken links in tracked markdown, almost all in top-level docs/*.md (3,432)
      and scratchpad/*.md (893) are written FROM THE REPO ROOT (a docs/spec-*.md page naming a run file as scratchpad-slash-name), which a renderer
      resolves from the file's own directory -- 3,413 of the docs/ ones resolve from the root. The spec pages under
      docs/<area>/ (bios, keywords, concepts, msx2) already link relative to the file and resolve.
      Found while fixing two breakages of my own the same day (both fixed in the same commit as this item): the TODO
      split moved ~1,400 root-relative links two directories down (`tools/todo_items.py --fix-links`; `--check`, so the
      pre-commit hook, now refuses a root-relative link in an item file), and ~160 links in docs/msx2/ one `../` short.
      🔴 No gate caught either: `check_citation_paths.py` matches the TEXT `scratchpad/<name>` wherever it sits, so a
      link can be broken and still "resolve" there.
      To do: (1) decide with the next touch whether top-level docs/*.md links go file-relative (`../evidence/...`) --
      mechanical, like --fix-links; (2) a `doc-link-check` gate over docs/** (and todo/**) using linkscan's rule, with
      the pre-existing set pinned until (1) lands.
      ✅ **DONE (2026-12-12):** tools/check_doc_links.py checks every relative link in tracked markdown outside
        evidence/ (frozen) the way GitHub resolves it, from the file's directory; `doc-link-check` runs in precommit
        and the static gate. Measured: 1,412 broken in 1,467 files (docs 1,396, todo 15, sub 2). `--fix` rewrote the
        1,341 that resolve exactly one way; 16 links to moved items were re-pointed; 18 in records became commit
        permalinks at the last commit that had the file; 3 to untracked build outputs became code spans; 6 links to
        a MEMORY.md that was never in the repository became plain names. 28 remain, pinned with a reason in
        tools/doc-links-allow.txt (refused when stale): living-doc links to deleted files and three ambiguous ones.
