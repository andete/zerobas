# Loop restart

The page a fresh session reads to pick the work back up. It holds only what is true now and where the rest
lives; it carries no history (that is in git: `git log -p -- scratchpad/LOOP-RESTART.md`).

## Where things live

- [MISSION.md](../MISSION.md) -- what zerobas is and is not.
- [docs/roadmap.md](../docs/roadmap.md) -- tiers, queue markers, process rules and every standing ruling. A ruling
  that is not there or in its item is not in force.
- `todo/open/<ID>.md` -- one file per open item; [TODO.md](../TODO.md) is the generated index. Read an item to its
  end, latest ruling last, before acting on it.
- [docs/dev-workflow.md](../docs/dev-workflow.md) -- build, per-feature checklist, knives, the probe harness.
- [PROVENANCE.md](../PROVENANCE.md) -- the clean-room rules and allowed sources.

## What to pick (2026-12-09)

1. D-FOREIGNBASIC landed 2026-12-09 ([done](../todo/done/D-FOREIGNBASIC.md): foreignbasic 43 rows, none open).
   [D-MSX2STAGE](../todo/open/D-MSX2STAGE.md) is next by Joost's order but BLOCKED ("this can wait for later",
   2026-12-08; its design waits on his five questions). Autonomous meanwhile: [D-MOTORTIMI](../todo/open/D-MOTORTIMI.md)
   (measured, priced), then [D-IFACEVALID](../todo/open/D-IFACEVALID.md) phase B (zerobas main drives the MS chain).
   Joost 2026-12-09: "start on main's side" and "making sure the disk/docs are in tip top shape"; the gates "static
   now, full later": a FULL gate once main's side lands (the H_BAKU equate made the planner ask for FULL).
   Status 2026-12-09 evening: main's name hooks landed (PARD, NODE, MERG / SAVE); every remaining main-side
   item waits on a ❓ for Joost: GETP / SETF sites (D-IFACEVALID), main at $7D31 / $4173 (spec-main-mschain
   item 6), BSAVE's address checks (disk budget, D-FOREIGNCHAN), D-MOTORTIMI's RAM. INPUT #'s look-ahead
   (6 INDS / 2 BAKU vs 4 / 0) is a listed difference in the shared input layer, not picked alone.
2. The tightening items are standing rules now (Joost 2026-12-08, "do the remainder gradually as we touch
   them"): clean the comments, split or archive the spec, and tidy the Makefile prose of whatever a task opens.
   The loop does not pick them on their own.
3. When nothing autonomous is left: say so and stop; do not invent work.

## How a slice runs

- Implement; ROM changes keep every image building, and a comment-only change builds byte-identical.
- Commit with explicit paths (never `git add -A`), message in a file, `git commit -F`; the pre-commit bookkeeping
  must be green and its leftover report empty before the slice ends (commit cited evidence, delete the rest).
- The test apparatus is three runs (roadmap §4, [spec-gateskip.md](../docs/spec-gateskip.md)): the pre-commit hook, GitHub CI
  on every push, and `make morning` on work-day mornings (`TAPECORPUS_DIR=<the tape corpus> make morning`). While
  iterating: `make gates-fast` (the static tier), `make <suite>-acceptance` for one suite, `python3
  tools/run_gates.py --docs` for item / doc text. Predict the result; push on green, then read CI.
- Emulator runs in separate instances may run at once (measured identical, 2026-11-23): each
  `tools/agent_wt.py NAME --fresh` instance, the morning run in a linked worktree and the main checkout each have
  their own openMSX home. Never two in ONE
  instance, one gate at a time, and the two tape probes that kill every openMSX (`basic_probe_cas_verify.py`,
  `basic_probe_cas_match_cf3300.py`) run alone. Parallel agents' work is cherry-picked serially into main (briefs in
  [ISO-AGENT-BRIEF.md](ISO-AGENT-BRIEF.md)).

## The loop command

A loop prompt is fixed when it is armed, so it points here:

    /loop continue autonomously on zerobas: read scratchpad/LOOP-RESTART.md first and believe it over this prompt; pick per its "What to pick"; follow docs/roadmap.md and the item's own file; stop and say so when nothing autonomous is left.
