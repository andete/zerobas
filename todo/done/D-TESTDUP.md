- [x] **D-TESTDUP — the test code: one launcher, programs from disk, no scripts that nothing runs**
      🎚️ TIER 5 — our own tools: no user sees a difference.
      🤖 **AUTONOMOUS** — the removal list goes to Joost first.
      Joost 2026-12-28: "maybe it is a good point to step back and reduce the amount of duplicate test code?", and on the plan: "yes. One thing to keep in
      mind though with this cleanup: running the tests _cannot_ get slower. If anything it should get faster."
      Counted that day: 389 scripts start openMSX with Tcl of their own (69 of them run by `make`), 245 also type with code of their own; 317 test scripts and
      about 1,240 in `evidence/` are used by nothing.
      Rules: one suite at a time; its time is measured before and after, and a slower one does not go in; the recorded answers stay the same; a merged test
      still catches the faults the old ones caught; the removal list goes to Joost before anything is removed.
      1. Everything that starts openMSX goes through one module; `probes/lib/basrun.py` is a layer on it. First the 69 that `make` runs.
         `probes/lib/msxrun.py`: `start` (a script) and `session` (typed lines, each as soon as the prompt is back; "!" for a command to openMSX).
         On it: `basrun`, `laterdrive` (3.4 -> 1.7 s of processor time), `diskdevname` (22.6 -> 9.2), `seqwmode` (1.8 -> 0.35), `twoformats` (11.6, the same),
         `allocorder` (0.65 -> 0.3), `dist_probe` (7.3 -> 4.3), `dgetverb` (1.4 -> 1.1), `dos2eight` (4.5 -> 3.7).
         `freshline` (2.2 -> 0.5, one start for its 11 cases), `errtext` (1.9 -> 1.5, two starts for nine), `goneword` (3.0 -> 2.7), `bootvram` (2.4 -> 2.3). `make msxrun-check` tests the launcher itself.
         No window and no sound is now a matter of `omsx_preflight.guarded`, for every run (Joost: it is his laptop). `set sound_driver null` made a long run a
         third slower on the Mac (on GitHub 0 to 10%), with the same registers and memory at every moment; it is out of 170 scripts. In a few scripts it stays, as the recorded answers are filed
         under the script's text: `eofcas`, `startprogs`, `autoexec`, `save_bas`, `vram_saveload`, `omsx_session`, `speedrest`.
      2. Programs come from disk instead of the keyboard, and from tape on a machine without a drive (Joost's idea). First the stored programs of the keyword sweep.
      3. Tests of the same thing are merged.
         Cases that do not disturb each other share one start (Joost's idea too): a start costs 0.6 to 0.8 s, 200 more statements in it 0.04 s. Each case starts
         from a known state (`NEW`, `CLEAR`, `SCREEN 0`) or from a saved one. Alone stay: what tests the start itself, what may hang or damage memory, and what
         measures free memory or time. A case that fails is run again alone, so that its message is its own. GitHub counts the starts per script in every run.
      4. Scripts that nothing runs are removed (the recorded results stay). Joost: yes, after seeing the list.
         Both lists seen 2026-12-28. A mention in a document or comment points to the last commit that has the script; there it runs with the code of its day.
         A measurement that is needed again on the current code is made anew with the current tools (`basrun`, the shared launcher), not brought back (Joost).
         Done: 906 scripts, 92,000 lines, named by the commit that has them. Used after all, though no file names them: everything in `probes/bios/spec` and
         `probes/basic/spec`, which `tools/spec_live.py` and `tools/spec_rules.py` find by pattern.
         The MSX2 BIOS tests (`probes/bios/biosl_run.py`, the most expensive script of the first half on GitHub): eight probes had the emulated Z80 fill and look
         through 128 KB of video memory for every case. The emulator fills it now and skips what did not change (`@hostvram`): 695 -> 365 s of processor time here,
         23 of 31 recorded answers byte for byte the same; in the other 8 only a sum changed that `xsc10` and `xyjk` had counted one byte late. `xyjk` is still the
         most expensive one.
         The driver (`probes/lib/omsx_repl.py`) let every typed line of a stored program wait as long as the program may run: with `step=60` a minute a line. A
         program line waits 1 s at most now (`LINE_GAP`). Processor time here: `mclread` 277 -> 26 s, `paintorder` 272 -> 56 s, `paintmem` 481 -> 55 s, same answers.
         `closefail` waited 30 s after every step, now until BASIC's prompt is back: 79 s of processor time on GitHub -> 1.4 s in all here.
         Compare processor time (`tools/launch_report.py`), not a job's minutes: those differ by a factor of two between GitHub's machines. recorded-a: 2,181 ->
         1,437 s with the 2 s lines.
         The driver typed by a timetable, whatever the machine was doing. On our own machines it now goes on as soon as BASIC waits for a key: direct mode (`CURLIN`
         $FFFF), an empty key buffer, no `PLAY` music sounding on (`MUSICF` $FB3F) and a call of `H.CHGE` ($FDC2) since the last key (`EARLY_TCL`). The timetable stays as the upper limit, for the originals, and for
         cases that hold a key, read their timings or have a clock of their own; `ZEROBAS_EARLY=0` gives it back everywhere. `idioms`: 219 -> 142 s, five small cases in
         one start 0.52 -> 0.14 s, the same answers.
         Compared on GitHub's own output, every suite, before and after: the same answers but for the sweep's `PLAY` rows, which were typed into the music of the row
         before; that is why `MUSICF` counts. The keyword sweep, four generations: 361 -> about 110 s
         of processor time on GitHub.
         Before its first start every script asks `make` whether each ROM of the machine is up to date, 95 ms a file. It asks once for all of them now
         (`omsx_preflight._all_fresh`), 73 ms a machine: the 190 BIOS tests 397 -> 306 s here, and every other script the same gain.
         On GitHub, every suite's output compared with the timetable's, the same answers: recorded-a 1,169 -> 873 s of processor time (this morning 2,181), recorded-b
         1,938 -> 1,092; the jobs take 4:34 and 5:47.
         The static job was the slowest then: `test_dacmath` in one process (now nine parts side by side), and the self-tests of `check_disk_deps` (66 -> 1.4 s, its
         cases stay in memory) and `tier_table` (42 -> 10 s), which ran alone before everything else and don't need to any more. 6:03 -> 3:45.
         `screensweep` wrote 128 KB of video memory to a file after each of 4,378 statements, 17 of the 33 ms a statement took. The emulator compresses it first
         (`zlib compress`) and keeps one file: 2.9 -> 1.1 s a group.
         One openMSX for many cases (`probes/lib/station.py`): going back to a saved state costs 2 to 4 ms, a start 80. `run_cases` uses it for our own machines, so
         every case still gets a fresh machine and no rows have to be merged. `idioms`, 503 starts here: 101 -> 45 s of processor time, 17.8 -> 6.7 s, the same
         answers. `make station-check` plants nothing itself; with the "go back" line taken out, four of its nine checks fail.
         At the end of a case `omsx_repl` listed the whole temp folder, 16,000 names here, to find its own files; each run has a folder of its own now.
         On GitHub the answers of both recorded jobs are the same (8,956 and 29,156 lines), on the older openMSX there too. That run got a computer 1.7 times slower:
         compare the scripts that did not change first (`tools/launch_report.py`'s table), never two job times.
         `msxrun.sessions` does the same for typed lines: several sessions from one saved first prompt, each with fresh disks. `devcart`: 246 starts -> 21,
         90 -> 10 s of processor time, the same output. `pad_replay` made an empty recording for each of 64 cases, 8 are enough: 75 -> 42 s.
         `run_cases` also shares now for the scripts that count how their cases ended (`deffn` 21 -> 4.5 s, `lineerr`) and for a disk machine without a disk.
         What is left, by cost on GitHub: `biosl_run` and `screensweep`. The other scripts that start openMSX themselves move when they are changed anyway.
         `biosl_run`: 0.45 s of processor time went to starting it for each of 98 MSX2 probes (Python, `git`, `make` for each machine). It takes several probes now,
         and `msx2stage_acceptance` gives it four at a time: 73 -> 66 s for a sixth of them, the same answers. What is left is the probes' own work, and in
         `screensweep` too: 4,378 statements, already a third of what it was.
      ✅ **CLOSED 2026-12-28**: the shared launchers are in use and GitHub is green with them, on the older openMSX there too. That one once stopped halfway through `devcart`; the launcher
         reports how openMSX ended and runs the missing sessions again, each with its own start. It has not happened since, so the cause is not known. A script that still starts openMSX
         itself moves when it is changed for another reason.
