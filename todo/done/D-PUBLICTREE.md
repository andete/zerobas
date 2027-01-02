- [x] **D-PUBLICTREE — Prune scratchpad/, rename what stays, tidy the top level: the product first**
      🎚️ OTHER — the public face: 9,375 of 12,166 tracked files are scratchpad/ (measured 2026-12-05; the product
      code is 243 files in basic/ disk/ sub/ tape/).
      🤖 **AUTONOMOUS** — the direction is ruled; every move keeps the evidence links resolving (a resolver refuses
      a dangling link) and is gated by the citation / link checks.
      🧭 **JOOST 2026-12-05:** "3 yes c+a" -- (c) PRUNE scratchpad/ to what something CITES (items, todo/history/,
      docs/, tools, tests; every other file archived out of the tree), then (a) RENAME what stays to an honest name
      (e.g. `evidence/`) and mark it generated in `.gitattributes`; and tidy the top level.
      📏 FOUND 2026-12-05: the top level tracks `zerobas-main-eu.ips` / `.bps` (66 references outside scratchpad/,
      Makefile and CI among them -> e.g. `dist/`); five untracked `scrbaud_*` build logs at the root came from
      `evidence/scrbaud_knives.py@75c35e018` -> `knife_guard.build(tag)` writing into the current directory -- a temp-root
      leak `make temp-root-check` did not see (fix the writer, then extend the check).
      ➡️ STEPS: (1) the citation graph: which scratchpad/ files are referenced from anywhere tracked outside
        scratchpad/ (and transitively by those); (2) archive the rest (a tag or branch first, so history keeps them;
        Joost confirms the deletion list before it happens); (3) rename + rewrite every link + `.gitattributes`;
        (4) the top level: patches to dist/, the knife_guard leak.
        ✅ STEP (4) DONE 2026-12-12: the patches live in `dist/`; `knife_guard.build` puts a directory-less log under
        the temp root, and `make temp-root-check` has a rule for a library function that opens a bare name for a child's output.
        🧭 **STEP (3) ALSO NORMALIZES THE EVIDENCE (Joost 2026-12-11: "yes, file it in D-PUBLICTREE step 3"):**
        (a) a generated index beside the renamed directory (e.g. an `INDEX.tsv` inside it), one row per tracked evidence
        file: the commit that added it (`git log --diff-filter=A`), the producer (script or make target), the
        arguments, the machine, and a confidence of stated (the file says so) / inferred (its name or the citing
        line) / unknown. The files themselves are not edited: a header would move their last commit and stale the
        disk docs' permalinks, and they would no longer be the bytes that were cited. A check keeps the index
        covering every tracked evidence file. (b) The shared writers (probes/lib, the foreignbasic runner,
        xchanload.py, ...) stamp a header on every new output: the command and its arguments, `git describe
        --dirty`, the machine names, the ROM hashes. (c) A commit check refuses a newly cited output without that
        header. Measured for scale (2026-12-11, 4658 .out / .log): the producer is named in the file for ~9%,
        matched by the file's name for ~8%, by the citing line for ~34%; ~47% name it nowhere (unknown rows).
      ⚠️ **THE SHIPPED DISK DOCS (2026-12-10):** disk/docs/ cites ~300 scratchpad/ logs as commit permalinks
        (`blob/<sha>/scratchpad/...`, tools/disk_docs_links.py). (a) Step (1)'s citation graph must count those
        URLs as citations, or the prune archives the logs the shipped pages rest on. (b) A permalink keeps
        resolving after the rename and the prune (its commit still holds the file), but disk_docs_links calls it
        stale once its path changes after the pinned commit, and `--refresh` then fails on the missing path: the
        check must accept a permalink whose file was later moved or archived (follow the rename, or treat it as
        frozen) before step (3) runs, or the gate goes red on all of them at once. The ~175 `Evidence:
        scratchpad/...` lines in disk/*.asm are rewritten by step (3) with the rest.
      📏 **STEP 1 (2026-12-11):** tools/scratch_citations.py. Counting every citation, 17 of 6283 tracked files are
        cited by nothing ([`AE_scratch_citations.out`](../../evidence/AE_scratch_citations.out)). About 47% of the output
        files name no producer anywhere (not in the file, its name or the citing line): a record, not a recipe.
      🧭 **JOOST 2026-12-11: "having the permalinks in history is good enough".** The done list (docs/archive/TODO-done.md)
        and todo/history/ keep no file in the tree: their citations become commit permalinks, as disk/docs/ has.
        `--history-pins` gives the archive list: 1495 files, 11.8 MB (1209 .out, 251 .py, ...); 1460 of them are
        named by the history and get a permalink first, 35 are named by nothing
        ([`AE_scratch_archive.out`](../../evidence/AE_scratch_archive.out),
        [`scratch_archive.txt`](../../evidence/scratch_archive.txt)). ➡️ Joost confirms the list; then pin the
        history's citations of those files, tag, and remove them.
      ✅ **STEP 2 DONE (2026-12-11, Joost: "yes, go ahead"):** the history's 1497 path citations of those files are
        permalinks (`scratch_citations.py --pin-history`); tag `scratchpad-archive-2026-12-11` holds the tree before
        the removal; 1492 files (11.7 MB) are removed from the tree. Three of the first list's 1495 went back:
        copymulti_run2..4.out, cited by a probe as a range the first count did not expand (the tool does now).
        check_citation_paths.py now reads a commit permalink as a pin, as it reads `x.py@<sha>`.
        Next: step 3 (rename + the evidence index).
      ⚠️ scratchpad/ is where every probe and tool writes today -- the rename must move the WRITERS too, or the next
        probe recreates scratchpad/.
      🧭 **JOOST 2026-12-12: "yes, evidence/ and scratch/, use sonnet".** The cited files move to `evidence/`;
        every writer puts new output in a gitignored `scratch/`, and a file enters `evidence/` only when it is cited
        (moved there and committed). The mechanical parts run as Sonnet subagents, each diff reviewed before push.
      ✅ **STEP 3 LANDED (2026-12-12):** writers put new output in gitignored `scratch/` (3d5bbd28e, gate GREEN);
        `scratchpad/` is `evidence/` (62bf6fe9a): 4845 files moved, every reference outside follows except commit
        permalinks and `@sha` pins. The evidence files keep their exact bytes (paths inside them still say
        `scratchpad/`, which [`evidence/README.md`](../../evidence/README.md) explains); the gate's three live
        scripts there and one sweep pin were updated. (a) is done: [`evidence/INDEX.tsv@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/INDEX.tsv)
        from tools/evidence_index.py, `evidence-index-check` in precommit and the static gate. Of 3482 .out files:
        259 stated, 153 inferred by name, 485 by a citing line, 2585 unknown.
        ➡️ Left: (b) the header stamped by the shared writers; (c) the commit check for a newly cited output;
        moving the live scripts in evidence/ (kwknife.py, tapecorpus_run.py, filed_row_sweep.py, paint_stopwatch.py,
        ngram_sweep.py, diskcorpus_run.py, knife_guard.py) to tools/ or probes/; step 4.
      ✅ **REST LANDED (2026-12-12):** (b) the provenance header (probes/lib/provenance.py, stamped by omsx_repl's
        run_cases / run_batch / run_differential, biosl_run and the spec drivers' run files; d1b422075); (c)
        tools/check_new_evidence_header.py at commit time; the eight scripts the gate runs moved to probes/ and
        tools/ (1152ba576); records of the past say scratchpad/ again (3c187519a); step (4): the patches in dist/,
        knife_guard's logs under the temp root and a temp-root-check rule for that shape (33f47d012); evidence/
        marked generated in .gitattributes. All static gates GREEN.
        Not covered by the header: omsx_run.py --out, the tape and binary writers, probes that drive openMSX
        without omsx_repl. evidence/filesguard_knife.py@75c35e018 still names a relative scratchpad/ log path (frozen bytes).
