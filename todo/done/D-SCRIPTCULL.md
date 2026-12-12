- [x] **D-SCRIPTCULL — Most tracked scratchpad scripts were run once; keep what is cited or called**
      🎚️ OTHER — the apparatus: one-off scripts outnumber the tools 15 to 1 and hide the ones that matter.
      🤖 **AUTONOMOUS** — filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 1,659 tracked scratchpad/*.py -- about 700 probes, 270 knives, 640
      others. The gates call about a dozen. Same rule as run output (commit or delete): a script stays if a
      committed doc or source comment cites it as evidence, or make / a tool / the gates call it; the rest is
      deleted (git history keeps it; a later citation can pin `path@sha`). Before deleting, check whether the
      script is the only home of a measurement method worth keeping -- that goes to D-TOOLSET, not to the bin.
      Needs D-TOOLINDEX's map of who calls what. The citation checker must stay green.
      Same pass, same rule, for the committed non-script files: on 2026-12-05 about 7,300 run outputs (.out), 145
      notes, 93 BASIC files, 68 logs -- kept if cited, otherwise deleted. D-TIGHTEN rank 6.
      ✅ **DONE 2026-12-08:** 3,219 tracked scratchpad files deleted (about 2,750 run outputs, 334 scripts, 64 logs, the
      rest notes, BASIC and JSON); about 6,170 kept. A file stays if a tracked file outside scratchpad/ (docs, items,
      sources, Makefile, tools, probes, tests) or a kept scratchpad file names it -- by path, directory, a glob with a
      stem of 5+ characters, basename, or a Python import -- or the private memory notes name it. Rule globs
      (`scratchpad/*.py`) and .gitignore are not citations. tools/check_citation_paths.py was the oracle for range
      and brace citations (`run1..4.out`, `{1..7}`): what it or a review reported missing was restored. A read-only
      review of the deleted scripts found 13 methods with no other home; they are pinned in
      [D-TOOLSET](../open/D-TOOLSET.md). docs/TODO-done.md alone keeps about 2,100 files as cited evidence.
