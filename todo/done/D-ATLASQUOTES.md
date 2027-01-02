- [x] **D-ATLASQUOTES — The RAM atlas's file-statement keys were never typed: a bare " ends the Tcl string**
      🎚️ TIER 2 — docs/ram-atlas.md's "B" moment misses every disk statement on every machine.
      🤖 **AUTONOMOUS** — escape the quotes as evidence/sysvarwrites_probe.py@3934b4f4d does, re-run, read the diff.
      (Filed 2026-12-20 from D-FCACKANAST: the atlas's `basic` scenario never showed FILES writing $FCAC.)

      📍 tools/ram_atlas.py types each step as `type "..."`; FILEOPS (`OPEN"Y.TXT"FOR OUTPUT AS 1:...FILES`)
        holds quotes, so Tcl rejects the line and nothing is typed (the `dos` scenario's DIR / COPY have none and
        ran). Also: test720.dsk boots MSX-DOS, so `basic`'s keys land at a date prompt, not at Ok.
      ➡️ **TO DO:** escape the quotes, give `basic` an empty data disk (disk/empty720.dsk; Enter at the date
        prompt), re-run all machines (`--run`), `--render`, and read the new B rows: any cell the references
        leave alone that ours writes is a finding.
      ✅ **DONE (2026-12-20):** the keys are escaped; `basic` boots disk/empty720.dsk; and each disk run must leave
        Y.TXT on its disk or the tool refuses to write (a run whose typing failed can no longer pass). Two timing
        faults surfaced once the guard was in: the VG-8020 + HBD-F1 asks for the date with no MSX-DOS on the disk
        (from ~10.7 s; Enter moved to 12.5 s), and the CF-3300's COPY (VERIFY on) still runs at 32 s and ate
        "BASIC" (now typed at 40 s). All eight runs type every step.
      📏 **READ:** `dos`: the ours-only B rows (the hook table, the disk ROM's INIT cells, $F37D, P1_BLIT) are the
        BASIC-entry trampoline's rerun of the cartridge INITs, D-DISKROMHOST's "do better inside" design (the
        CF-3300 writes no hook after 30 s; ours 749, all at 40.42 s). `basic`: the file statements' per-call
        cells differ from both references' -> D-FILECELLS.
