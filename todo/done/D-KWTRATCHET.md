- [x] **D-KWTRATCHET — A kwtime row that regresses from OK to SLOW or HANG fails no gate**
      🎚️ APPARATUS — the T2 rung (reasonable time) has no regression guard per ROW.
      🤖 **AUTONOMOUS** — design is the whole item.
      📏 `make kwtime` exits 0 on SLOW/HANG by design ("findings, reported, not gate
      failures"), and its pin is `build/kwtime.json` — an untracked build artifact, so
      a fresh clone has nothing to compare against. The tracked record,
      `docs/tier-status.md`, is PER KEYWORD: DSKF kept its T2 through D-DSKFSLOW
      because each form had another OK row, so reverting that fix would change no
      tracked byte and redden nothing. A ratchet wants a TRACKED per-row baseline
      (the OK set) and a failure when a baseline-OK row reads SLOW/HANG.
      ⚖️ **FLAKE RISK MEASURED LOW:** of 825 OK rows only 2 sit above 6× — `sqr`
      8.25×, `resumekw_b` 6.76× (build/kwtime.json, 2026-09-28) — so a 10× ratchet
      would rarely trip on noise; D-RUNT5NOISE's flip was a T5 ratio, not T2.
      ✅ DONE (2026-12-15): tests/kwtime-ok.txt is the tracked per-row baseline, seeded with the 878 rows that read OK
      in the morning run's pin. kwtime fails (rc 3) when a listed row reads SLOW or HANG, adds rows that read OK for
      the first time, drops rows the sweep no longer has; an --only run checks its rows and writes nothing;
      `--ratchet-from-pin` checks against the last pin without booting. Selftest arms K29/K30; a row planted SLOW in
      the pin turned it RED, the real pin GREEN. The morning run reports the file when a sweep moved it.
