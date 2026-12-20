- [ ] **D-ATLASQUOTES — The RAM atlas's file-statement keys were never typed: a bare " ends the Tcl string**
      🎚️ TIER 2 — docs/ram-atlas.md's "B" moment misses every disk statement on every machine.
      🤖 **AUTONOMOUS** — escape the quotes as evidence/sysvarwrites_probe.py does, re-run, read the diff.
      (Filed 2026-12-20 from D-FCACKANAST: the atlas's `basic` scenario never showed FILES writing $FCAC.)

      📍 tools/ram_atlas.py types each step as `type "..."`; FILEOPS (`OPEN"Y.TXT"FOR OUTPUT AS 1:...FILES`)
        holds quotes, so Tcl rejects the line and nothing is typed (the `dos` scenario's DIR / COPY have none and
        ran). Also: test720.dsk boots MSX-DOS, so `basic`'s keys land at a date prompt, not at Ok.
      ➡️ **TO DO:** escape the quotes, give `basic` an empty data disk (disk/empty720.dsk; Enter at the date
        prompt), re-run all machines (`--run`), `--render`, and read the new B rows: any cell the references
        leave alone that ours writes is a finding.
