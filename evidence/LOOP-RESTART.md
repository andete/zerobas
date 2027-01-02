# Loop restart

The page a fresh session reads to pick the work back up. It holds only what is true now and where the rest lives.

## Where things live

- [MISSION.md](../MISSION.md): what zerobas is and is not.
- [docs/roadmap.md](../docs/roadmap.md): tiers, queue markers, process rules and every standing ruling. A ruling that is not there or in
  its item is not in force.
- `todo/open/<ID>.md`: one file per open item; [TODO.md](../TODO.md) is the generated index. Read an item to its end, latest ruling last.
- [docs/dev-workflow.md](../docs/dev-workflow.md): build, per-feature checklist, knives, the probe harness.
- [docs/archive/spec-gateskip.md](../docs/archive/spec-gateskip.md): which tests run where.
- [PROVENANCE.md](../PROVENANCE.md): the clean-room rules and allowed sources.

## How an item runs

- Pick the lowest tier with an autonomous item. When nothing autonomous is left, say so and stop; do not invent work.
- While working, run the one test for the thing being changed (`make NAME-acceptance`).
- `python3 tools/ship.py -F message.txt FILE...` commits and pushes; GitHub runs the tests. A red run is repaired by the next commit.
- After a change of a ROM or a probe, `python3 tools/ship.py --local` in the background: the suites GitHub can't run.
- Two emulator runs at once go in separate copies: `tools/agent_wt.py NAME --fresh -- COMMAND`.

## The loop command

    /loop continue autonomously on zerobas: read evidence/LOOP-RESTART.md first and believe it over this prompt; follow docs/roadmap.md and the item's own file; stop and say so when nothing autonomous is left.
